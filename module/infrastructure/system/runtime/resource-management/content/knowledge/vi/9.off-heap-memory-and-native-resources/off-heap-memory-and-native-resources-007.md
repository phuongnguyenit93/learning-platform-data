# Arena, phạm vi sống và ownership của MemorySegment

Bộ nhớ native nằm ngoài Java heap nhưng vẫn thuộc trách nhiệm quản lý của ứng dụng. Nếu cấp phát native memory mà không có quy tắc sở hữu và thu hồi rõ ràng, tiến trình có thể tăng RSS, chạm giới hạn memory của container hoặc giữ vùng nhớ lâu hơn vòng đời công việc. Garbage collector quản lý các object Java, nhưng không cung cấp thời điểm giải phóng xác định cho mọi vùng nhớ native.

Foreign Function & Memory API (FFM) cung cấp `Arena` và `MemorySegment` để quản lý bộ nhớ ngoài heap theo phạm vi sống rõ ràng. `Arena` là nơi cấp phát và kiểm soát vòng đời của một nhóm segment. `MemorySegment` là handle mô tả một vùng nhớ, cung cấp thao tác đọc/ghi có kiểm tra kích thước, alignment, thread access và lifetime. Thiết kế đúng cần xác định ai sở hữu arena, segment được mượn trong bao lâu và thời điểm nào mọi thao tác sử dụng đã kết thúc để có thể đóng arena an toàn.

## 1. MemorySegment và Arena giải quyết vấn đề gì?

Trước FFM, ứng dụng Java thường dùng direct `ByteBuffer`, JNI hoặc các API native riêng để làm việc với bộ nhớ ngoài heap. Những cách này có thể hiệu quả nhưng dễ dẫn đến khó khăn về ownership, giới hạn truy cập, quản lý pointer và thời điểm giải phóng.

FFM đưa ra hai abstraction chính:

- **`MemorySegment`:** biểu diễn một vùng nhớ liên tục, có kích thước và phạm vi truy cập xác định. Segment có thể đại diện cho native memory hoặc một số vùng nhớ heap như Java array.
- **`Arena`:** cấp phát các native segment và quản lý lifetime của chúng. Khi arena được đóng, các segment được cấp từ arena đó không còn hợp lệ.

Arena triển khai `SegmentAllocator` và `AutoCloseable`, vì vậy có thể cấp phát nhiều vùng nhớ trong cùng một scope rồi thu hồi chúng cùng lúc. Điều này phù hợp với request, batch, tác vụ native hoặc một giai đoạn xử lý có vòng đời hữu hạn.

### 1.1. Phân biệt vùng nhớ với handle Java

Khi gọi `arena.allocate(...)`, JVM trả về một object `MemorySegment` trên heap để mô tả vùng native memory. Object Java này không phải toàn bộ vùng nhớ được cấp phát. Native memory có thể lớn hơn nhiều kích thước wrapper object.

```text
Java heap                              Native memory
---------                              -------------
Arena object ------------------------> Arena scope / allocator
MemorySegment object ----------------> vùng nhớ liên tục
                                      [ byte ][ byte ][ byte ] ...
```

Một segment có thể được chia thành nhiều slice hoặc view. Các view này vẫn tham chiếu đến cùng vùng nhớ và cùng lifetime; tạo thêm slice không đồng nghĩa cấp phát thêm một bản sao native memory.

### 1.2. Arena không phải bộ quản lý mọi tài nguyên runtime

Arena quản lý lifetime của các allocation thuộc arena. Nó không tự động đóng file, socket, JDBC connection hoặc executor chỉ vì chúng được dùng cùng một request. Những tài nguyên đó vẫn cần owner và API cleanup riêng như `close()`, `shutdown()` hoặc trả lease về pool.

`MemorySegment.ofArray(...)` tạo segment mô tả Java array; vùng nhớ nền vẫn do GC quản lý. Không phải mọi `MemorySegment` đều là native allocation thuộc một arena.

## 2. Cấp phát và truy cập MemorySegment

Trong FFM API đã được chuẩn hóa từ JDK 22, có thể tạo arena và cấp phát native memory như sau:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class SegmentExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(16, 8);

            segment.set(ValueLayout.JAVA_INT, 0, 42);
            int value = segment.get(ValueLayout.JAVA_INT, 0);

            System.out.println(value);
        }
    }
}
```

`arena.allocate(16, 8)` cấp một vùng native memory có kích thước 16 byte và alignment 8 byte. `ValueLayout.JAVA_INT` mô tả cách đọc/ghi giá trị `int`; offset 0 phù hợp với alignment của layout. Khi thoát khối `try`, arena được đóng và allocation thuộc arena được thu hồi theo hợp đồng của FFM.

### 2.1. Kiểm tra kích thước, alignment và lifetime

MemorySegment cung cấp các kiểm tra giúp hạn chế lỗi truy cập bộ nhớ:

- **Bounds:** thao tác đọc/ghi phải nằm trong phạm vi kích thước segment.
- **Alignment:** offset và layout phải đáp ứng yêu cầu alignment của thao tác.
- **Lifetime:** segment phải còn sống; segment thuộc arena đã đóng không còn được truy cập.
- **Thread access:** segment phải được truy cập từ thread được phép theo loại arena.

Các kiểm tra này giúp phát hiện nhiều lỗi sớm hơn so với thao tác raw pointer. Tuy vậy, chúng không tự bảo đảm dữ liệu đúng định dạng, không thay thế validation đầu vào và không tự đồng bộ dữ liệu giữa các thread.

### 2.2. Slice và view dùng chung lifetime

`asSlice(offset, size)` tạo một segment con trỏ đến một phần của vùng nhớ gốc. `asReadOnly()` tạo view chỉ đọc. Các view này không sở hữu allocation độc lập; chúng dùng chung scope với segment gốc.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment whole = arena.allocate(128, 8);
    MemorySegment header = whole.asSlice(0, 16);
    MemorySegment payload = whole.asSlice(16, 112);

    MemorySegment readOnlyHeader = header.asReadOnly();
    // Các view hợp lệ trong thời gian arena còn mở.
}
```

Khi arena đóng, `whole`, `header`, `payload` và `readOnlyHeader` đều không còn hợp lệ. Giữ một slice trong field sống lâu không kéo dài lifetime của vùng native memory sau khi arena đã đóng.

## 3. Ownership: ai sở hữu Arena và MemorySegment?

Nguyên tắc quan trọng là mỗi arena có một owner chịu trách nhiệm vòng đời. Owner quyết định khi nào cấp phát, khi nào ngừng cấp phát, khi nào mọi borrower đã hoàn tất và lúc nào đóng arena.

`MemorySegment` thường là capability để truy cập vùng nhớ trong phạm vi arena. Việc truyền segment cho một phương thức hoặc task thường là cho mượn quyền truy cập; nó không tự động chuyển ownership của arena.

| Thành phần | Vai trò ownership | Trách nhiệm |
| --- | --- | --- |
| Arena owner | Sở hữu scope và các allocation trong arena | Đóng arena sau khi mọi thao tác sử dụng kết thúc |
| Segment borrower | Mượn quyền truy cập vùng nhớ | Không dùng sau khi scope hết hạn, không tự đóng arena nếu không sở hữu |
| Slice/view holder | Giữ một góc nhìn vào vùng nhớ gốc | Tuân thủ cùng lifetime và thread access của segment gốc |
| Native callee | Có thể mượn pointer trong lời gọi native | Không giữ pointer sau khi hợp đồng cho phép nếu arena sẽ đóng |
| Async task | Mượn segment trong thời gian task chạy | Hoàn tất hoặc dừng truy cập trước khi owner đóng arena |

### 3.1. Một owner đóng toàn bộ allocation

Đóng arena thu hồi tất cả allocation thuộc arena, không cần gọi `free()` riêng cho từng segment. Vì vậy, arena nên nhóm những allocation có vòng đời tương đồng.

Ví dụ, một request có thể cần ba vùng native: input buffer, scratch buffer và output buffer. Nếu cả ba chỉ dùng trong request, một arena theo request cho phép đóng chúng cùng lúc khi request hoàn tất.

Ngược lại, không nên đặt một buffer cần sống suốt vòng đời ứng dụng và một buffer tạm chỉ dùng vài mili giây vào cùng một arena nếu điều đó khiến vùng tạm phải được giữ lại quá lâu.

### 3.2. Không trả segment ra ngoài scope đã đóng

Mẫu sau có lỗi lifetime:

```java
MemorySegment createBuffer() {
    try (Arena arena = Arena.ofConfined()) {
        return arena.allocate(1024);
    }
}
```

Phương thức trả về sau khi `try` kết thúc, nên arena đã đóng trước khi caller nhận segment. Segment trả về không còn hợp lệ. Đây là lỗi ownership dù biến `MemorySegment` vẫn tồn tại trên Java heap.

Có hai hướng thiết kế an toàn:

1. Caller truyền arena vào và giữ quyền kiểm soát lifetime.
2. Component trả về một object owner đóng gói cả arena và segment, cung cấp một phương thức `close()` để caller kết thúc toàn bộ scope.

Không nên trả một segment mà lifetime phụ thuộc vào arena cục bộ đã bị đóng.

## 4. Các loại Arena và phạm vi sống

FFM cung cấp các kiểu arena phù hợp với nhiều mô hình lifetime. Chọn sai loại có thể gây lỗi thread access hoặc giữ native memory lâu hơn cần thiết.

### 4.1. `Arena.ofConfined()`

Confined arena gắn với thread tạo ra nó. Các segment được cấp từ arena chỉ có thể được truy cập từ thread sở hữu; arena phải được đóng từ thread sở hữu đó.

Đây là lựa chọn phù hợp cho công việc đồng bộ có vòng đời rõ ràng trong một thread, chẳng hạn xử lý một request đồng bộ, parse một block dữ liệu hoặc gọi native function đồng bộ.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment scratch = arena.allocate(64 * 1024);
    processSynchronously(scratch);
}
```

Sau khi `processSynchronously` kết thúc, owner đóng arena. Không chuyển `scratch` sang worker thread khác trong khi arena còn confined.

### 4.2. `Arena.ofShared()`

Shared arena cho phép các thread khác nhau truy cập segment được cấp từ arena. Arena có thể được đóng từ thread khác với thread tạo ra nó.

Shared arena phù hợp khi một vùng nhớ cần được dùng bởi nhiều task hoặc nhiều thread trong cùng một giai đoạn. Tuy nhiên, shared arena chỉ cho phép chia sẻ quyền truy cập theo lifetime; nó không tự cung cấp lock, transaction hay bảo đảm dữ liệu không bị ghi đồng thời.

```java
try (Arena arena = Arena.ofShared()) {
    MemorySegment segment = arena.allocate(4096, 8);
    CompletableFuture<Void> task = CompletableFuture.runAsync(
            () -> processOnWorker(segment), executor);

    task.join(); // Chờ task kết thúc trước khi arena đóng.
}
```

Trong ví dụ, `task.join()` chờ tác vụ hoàn tất hoặc kết thúc exceptional trước khi khối `try` đóng arena. Nếu nhiều task cùng dùng segment, owner phải chờ tất cả task hoàn tất. Khi có cancellation hoặc shutdown, cần bảo đảm task thực sự dừng truy cập trước khi đóng arena; chỉ gửi tín hiệu cancel không luôn đồng nghĩa native access đã kết thúc.

### 4.3. `Arena.ofAuto()`

Automatic arena dùng cơ chế quản lý lifetime tự động gắn với reachability và garbage collection. Nó có thể phù hợp với một số dữ liệu native có thể tái tạo và không cần thời điểm giải phóng xác định.

Đổi lại, ứng dụng không kiểm soát chính xác thời điểm native allocation được thu hồi. Nếu segment hoặc arena còn reachable, vùng nhớ có thể tiếp tục được giữ. Dùng automatic arena cho buffer lớn, allocation nhiều hoặc workload có memory budget chặt có thể khiến native footprint khó dự đoán.

Không dùng `ofAuto()` để thay thế `try-with-resources` cho request cần giải phóng native memory ngay khi hoàn tất. Với tài nguyên cần thời điểm đóng rõ ràng, confined hoặc shared arena thường phù hợp hơn.

### 4.4. `Arena.global()`

Global arena có lifetime gắn với toàn bộ vòng đời JVM và không được đóng theo một scope ứng dụng thông thường. Segment cấp từ global arena tồn tại trong suốt thời gian process chạy.

Chỉ cân nhắc global arena cho dữ liệu nhỏ, cố định, có giới hạn rõ và thực sự cần sống suốt process. Không dùng nó cho request buffer, batch buffer hoặc dữ liệu tăng theo tải; allocation trong global arena không được thu hồi theo từng công việc.

### 4.5. So sánh các loại Arena

| Arena | Thread access | Lifetime | Trường hợp phù hợp |
| --- | --- | --- | --- |
| `ofConfined()` | Chỉ thread sở hữu | Đóng tường minh bởi thread sở hữu | Scope đồng bộ, request/task đơn thread |
| `ofShared()` | Nhiều thread | Đóng tường minh, có thể từ thread khác | Task song song hoặc chia sẻ vùng nhớ |
| `ofAuto()` | Có thể chia sẻ | GC quản lý, không xác định chính xác thời điểm | Dữ liệu native có thể tái tạo, không cần release xác định |
| `global()` | Nhiều thread | Toàn bộ vòng đời JVM | Dữ liệu process-lifetime nhỏ và cố định |

FFM API được chuẩn hóa trong JDK 22. Các bản JDK 19–21 từng cung cấp FFM ở dạng preview với API và cờ chạy khác; hãy dùng tài liệu đúng phiên bản JDK thay vì sao chép code giữa các thế hệ API.

## 5. Lifetime của segment và các lỗi thường gặp

Lifetime của segment được ràng buộc bởi scope của arena tạo ra nó. Khi arena bị đóng, mọi segment và view phụ thuộc vào scope đó đều hết hiệu lực.

### 5.1. Dùng segment sau khi arena đóng

```java
MemorySegment segment;
try (Arena arena = Arena.ofConfined()) {
    segment = arena.allocate(128);
}

// Truy cập segment ở đây: scope đã đóng.
byte first = segment.get(ValueLayout.JAVA_BYTE, 0);
```

Thao tác đọc/ghi sau khi arena đóng sẽ thất bại do segment không còn sống. Không được dùng việc object segment vẫn còn reference làm bằng chứng vùng native memory còn hợp lệ.

### 5.2. Slice không kéo dài lifetime

Một slice chỉ giới hạn phạm vi truy cập. Nó không tạo owner mới, không copy dữ liệu và không kéo dài lifetime của arena. Nếu API trả slice cho caller, tài liệu cần nói rõ caller chỉ được dùng nó trong thời gian arena còn mở.

### 5.3. Đóng arena khi native code còn giữ pointer

Một native function có thể lưu pointer được truyền vào để dùng sau khi lời gọi trả về. Java không tự biết native code đã giữ pointer đó trong global state, callback hoặc worker riêng.

Nếu arena đóng trước khi native code kết thúc, native code có thể truy cập vùng nhớ đã được giải phóng. Đây là lỗi use-after-free ở ranh giới Java/native và có thể gây crash hoặc hỏng dữ liệu.

Hợp đồng với native API cần xác định một trong hai kiểu:

- **Borrow trong lời gọi:** native function chỉ dùng pointer trong thời gian call và không giữ lại sau khi return. Arena có thể đóng sau khi call hoàn tất.
- **Retain bất đồng bộ:** native function giữ pointer để dùng sau. Owner phải giữ arena sống cho đến khi có tín hiệu hoàn tất rõ ràng và không còn native access.

Nếu native library lưu pointer, hãy có API unregister/release hoặc callback hoàn tất để owner biết khi nào có thể đóng arena. Không suy đoán lifetime từ thời điểm Java method trả về.

### 5.4. Không dùng một arena cho nhiều lifetime không liên quan

Một arena sống lâu có thể giữ cả những allocation vốn chỉ cần tồn tại ngắn. Một arena quá ngắn có thể bị đóng khi task khác vẫn đang sử dụng segment. Chia arena theo ranh giới ownership và lifetime giúp kiểm soát cả hai vấn đề.

## 6. Chọn confined hay shared cho công việc đồng thời

Quyết định phụ thuộc vào nơi segment được truy cập và ai chịu trách nhiệm đóng.

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Một thread parse và xử lý dữ liệu đồng bộ | Confined | Owner và borrower cùng thread, đóng tại cuối scope |
| Một request chia buffer cho nhiều worker | Shared | Cho phép cross-thread access; owner chờ tất cả worker |
| Batch được chia thành nhiều partition độc lập | Nhiều confined arena hoặc shared theo thiết kế | Mỗi partition có lifetime/owner riêng hoặc có scope chia sẻ rõ |
| Buffer native dùng xuyên suốt ứng dụng | Tránh dùng arena tạm; cân nhắc global chỉ khi thật sự cố định | Lifetime dài cần ngân sách và ownership rõ |
| Dữ liệu tạm có thể tái tạo và không cần release xác định | Có thể cân nhắc automatic | Đổi lại không kiểm soát thời điểm thu hồi |

### 6.1. Shared không có nghĩa thread-safe về dữ liệu

Shared arena cho phép nhiều thread truy cập cùng segment. Nếu hai thread ghi cùng vùng nhớ, ứng dụng vẫn cần đồng bộ để tránh data race hoặc dữ liệu không nhất quán.

Có thể phân vùng segment thành các slice không chồng lấn cho từng worker. Nếu nhiều worker cần đọc/ghi vùng chung, dùng lock, synchronization primitive hoặc cơ chế atomic phù hợp với layout và memory ordering.

Không nên cho nhiều thread ghi cùng offset chỉ vì arena là shared. Quyền truy cập bộ nhớ và tính đúng đắn của thuật toán đồng thời là hai vấn đề riêng.

### 6.2. Không đóng arena trước khi task hoàn tất

Owner cần quản lý tập task đang mượn segment. Chỉ đóng arena sau khi tất cả task đã hoàn tất hoặc đã được xác nhận không còn truy cập. Khi task lỗi, bị cancel hoặc executor shutdown, phải có đường đi bảo đảm không còn native access trước cleanup.

Với API async, có thể đóng gói arena trong một resource owner hoàn tất cùng `CompletionStage` hoặc scope quản lý task. Cần xác định rõ ai chịu trách nhiệm nếu task không được submit, bị từ chối hoặc không bao giờ phát tín hiệu hoàn tất.

## 7. Ownership khi thiết kế API

Một API nhận hoặc trả `MemorySegment` cần mô tả lifetime và quyền truy cập. Kiểu dữ liệu tự nó không nói hết caller có được giữ segment sau khi phương thức trả về hay không.

### 7.1. Caller truyền Arena vào

Nếu caller cần kiểm soát lifetime, có thể truyền `Arena` vào phương thức cấp phát:

```java
static MemorySegment encode(Arena arena, byte[] source) {
    MemorySegment target = arena.allocate(source.length, 1);
    for (int i = 0; i < source.length; i++) {
        target.set(ValueLayout.JAVA_BYTE, i, source[i]);
    }
    return target;
}

try (Arena arena = Arena.ofConfined()) {
    MemorySegment encoded = encode(arena, inputBytes);
    consume(encoded);
}
```

Hợp đồng của `encode` cần nói rằng segment trả về thuộc arena do caller truyền vào. Phương thức không đóng arena và caller không được dùng kết quả sau khi arena kết thúc.

### 7.2. Component sở hữu Arena và trả về handle đóng được

Nếu component tự tạo arena, nó nên đóng gói arena cùng segment trong một abstraction có `close()`. Caller nhận ownership của wrapper và đóng wrapper khi xong. Wrapper phải ngăn việc truy cập segment sau khi đóng và không để caller vô tình giữ view rồi dùng ngoài lifetime.

Thiết kế có thể cung cấp phương thức `withSegment(...)` để chỉ cho caller sử dụng trong callback, hoặc trả về một `AutoCloseable` owner handle. Chọn cách nào phụ thuộc việc caller cần giữ segment lâu hay chỉ thao tác trong một scope ngắn.

### 7.3. Mượn segment trong callback

Callback API có thể giữ ownership ở bên trong:

```java
static <T> T withScratchMemory(
        long size,
        Function<MemorySegment, T> action) {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment scratch = arena.allocate(size);
        return action.apply(scratch);
    }
}
```

Caller chỉ được sử dụng segment trong thời gian callback. Không được lưu segment vào field, trả nó ra ngoài hoặc chuyển sang task bất đồng bộ tiếp tục chạy sau callback. Nếu cần async, API phải giữ arena mở đến khi tác vụ hoàn tất.

Ví dụ trên dùng `Function` để minh họa callback đồng bộ; nếu thao tác có checked exception, có thể định nghĩa functional interface riêng để biểu đạt exception contract.

## 8. Ranh giới Java/native và pointer lifetime

FFM cho phép Java gọi native function thông qua Linker và truyền `MemorySegment` như một vùng nhớ được mô tả rõ. Việc gọi native không làm thay đổi ownership của arena.

Trước khi truyền segment qua native boundary, cần biết:

- Native function chỉ đọc hay có thể ghi vùng nhớ.
- Kích thước vùng nhớ được truyền riêng hay được suy ra từ API.
- Native function có giữ pointer sau khi trả về không.
- Có callback hoặc worker native sử dụng vùng nhớ bất đồng bộ không.
- Native function có thể gọi lại Java trong khi arena còn mở không.
- Có cơ chế báo hoàn tất và giải phóng native-side reference không.

### 8.1. Borrow pointer đồng bộ

Nếu native function chỉ dùng pointer trong thời gian downcall, owner có thể giữ arena mở quanh lời gọi:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment input = arena.allocate(inputSize, 8);
    fillInput(input);

    callNativeSynchronously(input, inputSize);
}
```

`callNativeSynchronously` đại diện cho lời gọi native đã được liên kết bằng FFM. Hợp đồng native phải bảo đảm không giữ pointer sau khi trả về. Arena chỉ được đóng sau khi downcall hoàn tất.

### 8.2. Native code giữ pointer bất đồng bộ

Nếu native code đưa pointer vào một queue nội bộ hoặc đăng ký callback chạy sau, arena phải sống đến khi native operation kết thúc. Có thể dùng shared arena nếu native callback hoặc thread khác cần truy cập, nhưng owner vẫn cần cơ chế hoàn tất để biết khi nào đóng.

Không giải quyết vấn đề bằng cách chuyển sang global arena. Điều đó chỉ kéo dài lifetime vô hạn và có thể biến một lỗi ownership thành native memory leak.

### 8.3. Kích thước và cấu trúc dữ liệu

Native code thường nhận pointer cùng kích thước, count hoặc struct layout. Java và native cần thống nhất:

- Kiểu số và độ rộng trường.
- Byte order.
- Alignment và padding của struct.
- Kích thước mảng và đơn vị đo.
- Quy tắc null/optional pointer.
- Ai cấp phát và ai giải phóng vùng nhớ.

FFM `MemoryLayout` và `ValueLayout` giúp mô tả layout dữ liệu, nhưng layout phải khớp ABI và header của native library. Không tự giả định struct Java có cùng padding với struct C.

## 9. Arena và ngân sách native memory

Arena giúp nhóm lifetime, nhưng bản thân arena không tự áp giới hạn tổng byte cho ứng dụng. Một arena có thể cấp phát nhiều segment và tiếp tục tăng dung lượng nếu code không kiểm soát. Vì vậy, cần một ngân sách riêng cho native allocation.

### 9.1. Ước lượng bộ nhớ đang hoạt động

Một mô hình đơn giản cho các arena theo request:

\[
M_{active} \approx N_{concurrent} \times M_{per\ request}
\]

Nếu có 80 request đồng thời và mỗi request có thể giữ tối đa 2 MiB native memory, phần ngân sách riêng cho nhóm request đó có thể lên tới khoảng 160 MiB. Con số này chưa bao gồm arena sống lâu, direct buffer, native library, thread stack, metaspace và các allocation khác.

Với nhiều loại công việc:

\[
M_{native,total} = \sum_i N_i \times M_i + M_{long-lived} + M_{other}
\]

Trong đó `N_i` là số tác vụ đồng thời của loại `i`, `M_i` là giới hạn allocation cho mỗi tác vụ, `M_long-lived` là native memory sống lâu và `M_other` là phần bộ nhớ native khác.

Đây là ngân sách ước lượng, không phải phép đo chính xác RSS. Cần cộng thêm allocator overhead, alignment/padding và các allocation do thư viện native tạo ra nếu chúng thuộc cùng tiến trình.

### 9.2. Giới hạn theo tác vụ và toàn tiến trình

Một thiết kế tốt thường có:

- Giới hạn byte cho mỗi request hoặc batch.
- Giới hạn số tác vụ có thể giữ native buffer đồng thời.
- Giới hạn tổng native memory của service.
- Chính sách từ chối hoặc backpressure khi không còn ngân sách.
- Timeout/deadline để task không giữ arena vô thời hạn.
- Metric cho allocation, close, active arena và thời gian sống.

Vì `Arena` không mặc định là budget manager, có thể đặt một lớp allocator/wrapper theo dõi tổng byte đã cấp và từ chối allocation vượt ngưỡng. Lớp này cần tính cả việc cấp phát thất bại, close và các allocation alignment; không tính slice như một allocation mới.

### 9.3. Không nhầm heap limit với native memory limit

`-Xmx` giới hạn Java heap, không phải toàn bộ memory của tiến trình. Native memory do Arena cấp phát nằm ngoài Java heap và vẫn góp vào RSS/container memory. Tăng `-Xmx` không làm tăng khả năng an toàn cho native allocation; ngược lại có thể làm tổng footprint vượt memory limit.

Không giả định `-XX:MaxDirectMemorySize` kiểm soát mọi allocation từ FFM Arena. Cờ này liên quan đến cơ chế direct buffer của JVM; phạm vi quản lý FFM/native allocation phụ thuộc JDK và đường cấp phát. Hãy đo và kiểm chứng trên runtime đang dùng, đồng thời duy trì budget ở cấp ứng dụng/container.

## 10. Theo dõi và chẩn đoán native memory

Heap metrics không cho thấy đầy đủ native memory. Khi dùng Arena, cần kết hợp số liệu ở cấp ứng dụng, JVM và hệ điều hành.

| Nguồn đo | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Application metrics | Tổng byte arena đã cấp, số arena active, lifetime, close count | Theo dõi ngân sách và vòng đời do ứng dụng quản lý |
| Process/container | RSS, working set, cgroup memory current/limit | Tổng áp lực bộ nhớ mà tiến trình/container chịu |
| JVM | Heap used/committed, thread count, metaspace, code cache | Phân biệt heap và một số thành phần runtime |
| Native Memory Tracking | Các nhóm native memory JVM theo phạm vi hỗ trợ | Hỗ trợ điều tra native allocation do JVM theo dõi |
| JFR/profiler | Allocation Java, thread và một số sự kiện runtime | Tìm wrapper object, call site và chi phí liên quan |
| BufferPoolMXBean | Direct/mapped buffer count và memory used | Theo dõi các buffer pool được JVM công bố; không đại diện mọi FFM allocation |

### 10.1. Native Memory Tracking

Trên HotSpot, Native Memory Tracking (NMT) có thể được bật lúc khởi động, ví dụ:

```text
-XX:NativeMemoryTracking=summary
```

Sau đó có thể dùng `jcmd` để xem summary:

```text
jcmd <pid> VM.native_memory summary
```

NMT có overhead và phạm vi theo dõi phụ thuộc các đường cấp phát mà JVM ghi nhận. Không xem NMT là bản kê đầy đủ mọi native allocation từ thư viện bên thứ ba hoặc mọi đường FFM. Hãy đối chiếu với RSS, container memory và metric allocation do ứng dụng tự ghi.

### 10.2. Phân biệt leak với memory được giữ có chủ đích

Nếu số arena active tăng liên tục hoặc arena không được đóng sau khi task hoàn tất, có thể có lỗi lifecycle. Nếu arena active ổn định nhưng RSS cao, có thể là workload đang giữ buffer hợp lệ, native allocator giữ page để tái sử dụng hoặc có allocation từ thành phần khác.

Để điều tra:

1. Ghi nhận mỗi arena được tạo ở đâu, owner là ai và mục đích lifetime.
2. Ghi tổng byte đã cấp và số segment/arena active.
3. Ghi thời điểm task bắt đầu, kết thúc và arena đóng.
4. So sánh active allocation sau khi tải giảm.
5. Đối chiếu native budget với RSS và container memory.
6. Kiểm tra native library có giữ pointer sau khi Java scope kết thúc không.

Không kết luận leak chỉ vì RSS không giảm ngay sau `Arena.close()`. Native allocator và hệ điều hành có thể giữ vùng nhớ để tái sử dụng; điều quan trọng là allocation thuộc arena đã được giải phóng theo hợp đồng và active native usage có xu hướng trở về mức nền.

## 11. Lỗi thường gặp khi quản lý Arena

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Trả segment sau khi arena cục bộ đóng | Segment hết lifetime ngay khi caller nhận | Caller truyền arena hoặc trả owner handle đóng được |
| Dùng confined segment từ worker khác | Thread access thất bại | Dùng shared arena hoặc thực hiện toàn bộ trong owner thread |
| Đóng shared arena khi task còn chạy | Task có thể truy cập vùng nhớ đã hết lifetime | Chờ mọi borrower/native operation hoàn tất trước close |
| Dùng global arena cho request buffer | Native memory sống đến khi JVM dừng | Dùng arena theo request/batch có close xác định |
| Dùng automatic arena cho allocation lớn cần release ngay | Thời điểm thu hồi khó dự đoán | Dùng confined/shared arena và try-with-resources |
| Cho rằng slice tạo bản sao | Đánh giá sai ngân sách hoặc ownership | Nhớ slice là view dùng chung vùng nhớ và scope |
| Cho rằng shared arena tự đồng bộ dữ liệu | Data race hoặc dữ liệu hỏng | Dùng lock, atomic hoặc partition vùng nhớ |
| Native code giữ pointer sau khi arena đóng | Use-after-free, crash hoặc corruption | Quy định borrow/retain và có tín hiệu hoàn tất |
| Chỉ theo dõi Java heap | Bỏ sót native memory pressure | Theo dõi RSS, cgroup, NMT và application metrics |
| Coi Arena là giới hạn bộ nhớ | Allocation vẫn tăng không giới hạn | Bổ sung budget theo request và toàn tiến trình |

## 12. Quy trình thiết kế vòng đời Arena

Khi đưa `Arena` và `MemorySegment` vào một service, có thể đi theo trình tự:

1. **Xác định loại bộ nhớ:** native allocation, heap segment hay view của vùng nhớ khác.
2. **Xác định owner:** component nào tạo arena và chịu trách nhiệm đóng?
3. **Xác định lifetime:** method, request, batch, application hay async task?
4. **Chọn loại arena:** confined cho một thread, shared cho cross-thread, automatic/global chỉ khi lifetime tương ứng.
5. **Định nghĩa borrower:** segment được truyền cho method, callback, worker hay native library nào?
6. **Xác định điểm hoàn tất:** điều kiện nào chứng minh không còn Java/native access?
7. **Đóng theo scope:** dùng try-with-resources hoặc owner handle để giải phóng xác định.
8. **Đặt budget:** giới hạn byte theo task, concurrency và toàn tiến trình.
9. **Đo lường:** ghi active arena, allocation, close, RSS và container memory.
10. **Kiểm thử lỗi:** exception, timeout, cancellation, rejection và shutdown đều phải có đường cleanup.

### 12.1. Kiểm thử lifetime

Các kiểm thử hữu ích gồm:

- Segment truy cập được trước khi arena đóng.
- Segment và mọi slice không còn truy cập được sau khi arena đóng.
- Confined arena từ chối truy cập không hợp lệ từ thread khác.
- Shared arena cho phép truy cập cross-thread nhưng test vẫn kiểm tra synchronization của dữ liệu.
- Arena không đóng trước khi task bất đồng bộ hoàn tất.
- Native callback không tiếp tục dùng pointer sau khi owner đóng.
- Exception trong xử lý vẫn đi qua cleanup.
- Tổng allocation được trả về budget sau khi scope kết thúc.

Không dùng `System.gc()` để kiểm thử thời điểm đóng arena. Với confined/shared arena, kiểm thử phải xác nhận việc đóng tường minh và hiệu lực lifetime, không phụ thuộc GC.

### 12.2. Shutdown của service

Nếu arena sống ở component scope, shutdown cần ngừng nhận công việc mới, chờ task đang dùng segment hoàn tất, kết thúc native operation, rồi đóng arena. Không đóng arena trước khi native callback hoặc worker còn có thể đọc/ghi vùng nhớ.

Với nhiều arena, lưu registry hoặc owner handle để theo dõi active scope và phát hiện scope bị bỏ quên. Registry không được tự giữ arena vô thời hạn; cần loại entry khi close và có metric cho arena quá tuổi.

## 13. Ví dụ tổng hợp: xử lý request với native scratch memory

Một service cần cấp scratch buffer để chuyển đổi payload trước khi gọi native library đồng bộ. Buffer chỉ cần sống trong request hiện tại:

```java
Result handle(byte[] payload) {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment scratch = arena.allocate(payload.length, 8);
        copyPayload(payload, scratch);

        return invokeNativeSynchronously(scratch, payload.length);
    }
}
```

Thiết kế này có các đặc điểm:

- Mỗi lần gọi có arena riêng.
- Arena confined vì toàn bộ thao tác diễn ra trong cùng thread.
- Scratch segment không thoát khỏi scope.
- Native function chỉ được phép mượn pointer trong thời gian gọi đồng bộ.
- Arena được đóng khi method kết thúc, kể cả khi copy hoặc native call ném exception.

Nếu native function giữ pointer để xử lý nền, thiết kế này không còn hợp lệ. Khi đó cần shared arena hoặc owner handle có lifetime kéo dài đến callback hoàn tất, cùng với giới hạn thời gian và budget cho native memory đang chờ.

## 14. Nguyên tắc thực hành

- Xem `Arena` là owner của một nhóm allocation và `MemorySegment` là handle truy cập vùng nhớ trong scope đó.
- Nhóm allocation theo lifetime tương đồng để có thể thu hồi cùng lúc.
- Dùng `Arena.ofConfined()` cho công việc đồng bộ trong một thread và `Arena.ofShared()` khi cần cross-thread access.
- Chỉ dùng `ofAuto()` khi chấp nhận lifetime do GC quản lý; tránh dùng cho native memory cần release đúng thời điểm.
- Chỉ dùng `global()` cho allocation nhỏ, cố định và thực sự cần sống suốt process.
- Không trả segment ra ngoài scope đã đóng; dùng caller-owned arena hoặc owner handle.
- Nhớ slice và read-only view dùng chung lifetime với segment gốc.
- Chờ mọi Java task và native operation hoàn tất trước khi đóng arena.
- Shared arena không thay thế đồng bộ dữ liệu; bảo vệ vùng nhớ dùng chung bằng cơ chế phù hợp.
- Không coi Arena là memory budget manager; đặt giới hạn allocation và concurrency ở cấp ứng dụng.
- Theo dõi RSS, container memory, active arena và native allocation; không chỉ nhìn Java heap.
- Dùng try-with-resources và kiểm thử cả exception, cancellation, rejection cùng shutdown.

Arena và MemorySegment giúp quản lý native memory theo scope có thể kiểm tra, nhưng chỉ an toàn khi ownership và lifetime được thiết kế rõ. Owner đóng arena; borrower chỉ truy cập segment trong thời gian hợp lệ; mọi slice và native pointer phải ngừng sử dụng trước khi scope kết thúc. Kết hợp confined/shared arena phù hợp, cleanup xác định, ngân sách allocation và quan sát native memory giúp giảm nguy cơ use-after-free, rò rỉ và OOM ở cấp tiến trình hoặc container.
