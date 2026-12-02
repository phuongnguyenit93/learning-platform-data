# `MemorySegment` và `Arena` của FFM chính thức từ Java 22

Foreign Function & Memory API (FFM) cho phép Java truy cập vùng nhớ ngoài heap và tương tác với dữ liệu hoặc hàm nằm ngoài JVM. Hai khái niệm cốt lõi của phần memory access là **`MemorySegment`**, mô tả một vùng nhớ liên tục có giới hạn, và **`Arena`**, quản lý vòng đời của vùng nhớ native được cấp phát.

FFM API đã trở thành API chính thức từ **Java 22 theo JEP 454**. Trên Java 22 trở lên, dùng package `java.lang.foreign`; không cần bật preview. Bài này tập trung vào API ổn định hiện hành, cách chọn Arena, đọc/ghi dữ liệu an toàn, layout, slicing và các giới hạn quan trọng khi làm việc với native memory.

## 1. Trạng thái theo phiên bản Java

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 19 | JEP 424 | Incubator API. |
| Java 20 | JEP 434 | Incubator API lần hai. |
| Java 21 | JEP 442 | Preview lần ba. |
| Java 22 | JEP 454 | FFM API chính thức, không còn preview. |
| Java 23 trở lên | `java.lang.foreign` | Dùng API chuẩn; không cần `--enable-preview`. |

Khi đọc mã cũ, có thể gặp package `jdk.incubator.foreign` cùng các tên `ResourceScope`, `MemoryAddress`, `MemoryAccess` hoặc `CLinker`. Đây là các tên từ những giai đoạn incubator/preview trước khi API được hoàn thiện. Mã mới nên dùng `MemorySegment`, `Arena`, `Linker`, `AddressLayout` và các kiểu trong `java.lang.foreign`.

## 2. `MemorySegment` là gì?

`MemorySegment` mô tả một vùng nhớ liên tục với địa chỉ, kích thước và scope. Segment có thể đại diện cho dữ liệu nằm trong Java heap hoặc ngoài heap:

| Loại segment | Nơi lưu dữ liệu | Cách tạo thường gặp | Vòng đời |
| --- | --- | --- | --- |
| Heap segment | Trong Java heap | `MemorySegment.ofArray(...)` | Gắn với vùng nhớ của array; được GC quản lý. |
| Native segment | Ngoài Java heap | `arena.allocate(...)` | Do Arena kiểm soát; phụ thuộc scope của Arena. |
| Mapped segment | Vùng file được ánh xạ vào bộ nhớ | `FileChannel.map(..., arena)` | Scope gắn với Arena dùng khi map. |

Ví dụ tạo heap segment từ một mảng `int`:

```java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

int[] values = {10, 20, 30, 40};
MemorySegment segment = MemorySegment.ofArray(values);

int third = segment.getAtIndex(ValueLayout.JAVA_INT, 2);
segment.setAtIndex(ValueLayout.JAVA_INT, 1, 99);

System.out.println(third);    // 30
System.out.println(values[1]); // 99
```

Heap segment truy cập trực tiếp vùng nhớ backing array. Thay đổi qua segment được phản ánh trong array và ngược lại. Heap segment không cần Arena để quản lý native memory.

## 3. Ba lớp bảo vệ của `MemorySegment`

MemorySegment giúp giảm rủi ro khi truy cập bộ nhớ bằng các kiểm tra được thực hiện ở thời điểm truy cập:

1. **Spatial safety – giới hạn không gian:** thao tác đọc/ghi không được vượt khỏi kích thước segment.
2. **Temporal safety – giới hạn thời gian:** thao tác không được thực hiện sau khi scope của segment đã hết hiệu lực, ví dụ Arena đã đóng.
3. **Thread-access checks – giới hạn thread:** native segment phải được truy cập phù hợp với loại Arena tạo ra nó.

Vì vậy, một lần truy cập hợp lệ phải nằm trong giới hạn của segment, diễn ra khi scope còn sống và từ thread được phép truy cập. Các kiểm tra này giúp ngăn lỗi out-of-bounds và use-after-free thường gặp khi làm việc với con trỏ native.

`MemorySegment` không tự đồng bộ dữ liệu. Segment được truy cập từ nhiều thread vẫn có thể xảy ra data race nếu các thread đọc/ghi cùng vùng nhớ mà không có cơ chế phối hợp.

## 4. `Arena` quản lý vòng đời native memory

Native memory không được GC quản lý như object Java thông thường. `Arena` gom các allocation vào một scope và xác định khi nào vùng nhớ được giải phóng. Arena cũng xác định các thread nào có thể truy cập segment được cấp phát từ nó.

Có bốn cách tạo Arena chính:

| Arena | Vòng đời | Đóng thủ công | Truy cập đa thread | Trường hợp phù hợp |
| --- | --- | --- | --- | --- |
| `Arena.ofConfined()` | Có giới hạn | Có | Không; chỉ owner thread | Mặc định tốt cho công việc đồng bộ trong một thread. |
| `Arena.ofShared()` | Có giới hạn | Có | Có | Khi nhiều thread cần truy cập cùng segment. |
| `Arena.ofAuto()` | Có giới hạn, GC quản lý | Không | Có | Khi không thể xác định điểm đóng rõ ràng; giải phóng không xác định thời điểm. |
| `Arena.global()` | Không giới hạn | Không | Có | Dữ liệu cần sống suốt thời gian chạy; phải chấp nhận không giải phóng native memory. |

Với allocation có phạm vi rõ ràng, ưu tiên `Arena.ofConfined()` cùng try-with-resources:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(4 * ValueLayout.JAVA_INT.byteSize());

    segment.setAtIndex(ValueLayout.JAVA_INT, 0, 100);
    segment.setAtIndex(ValueLayout.JAVA_INT, 1, 200);
    segment.setAtIndex(ValueLayout.JAVA_INT, 2, 300);
    segment.setAtIndex(ValueLayout.JAVA_INT, 3, 400);

    System.out.println(segment.getAtIndex(ValueLayout.JAVA_INT, 2)); // 300
} // Arena đóng và native memory được giải phóng tại đây.
```

Khi Arena đóng thành công, scope của nó hết hiệu lực và mọi segment được cấp phát từ Arena đó không thể truy cập nữa. Nếu cố đọc/ghi sau thời điểm đóng, API ném `IllegalStateException`.

Không giữ segment ra ngoài phạm vi sở hữu của Arena nếu mã bên ngoài có thể sử dụng nó sau khi Arena đã đóng. Quyền sở hữu vòng đời nên rõ ràng: nơi tạo Arena chịu trách nhiệm đóng nó sau khi mọi thao tác dùng segment hoàn tất.

## 5. Chọn đúng loại Arena

### Confined: lựa chọn mặc định cho một thread

`Arena.ofConfined()` gắn Arena với thread tạo ra nó. Chỉ owner thread được cấp phát, truy cập segment và đóng Arena. Nếu thread khác truy cập hoặc đóng, API ném `WrongThreadException`.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(128);
    // Sử dụng segment trong thread hiện tại.
}
```

Thread confinement giúp kiểm soát quyền truy cập đơn giản và tránh đồng bộ không cần thiết. Dùng nó khi toàn bộ công việc native memory diễn ra trong một luồng xử lý.

### Shared: khi nhiều thread cần cùng vùng nhớ

`Arena.ofShared()` không có owner thread. Các thread có thể truy cập segment được cấp phát từ Arena và bất kỳ thread nào cũng có thể đóng Arena. Việc đóng được bảo vệ để không tạo truy cập hợp lệ sau khi scope đã hết hiệu lực.

```java
try (Arena arena = Arena.ofShared()) {
    MemorySegment segment = arena.allocate(1024);
    // Có thể chuyển segment cho các thread khác trong thời gian Arena còn mở.
    // Ứng dụng vẫn phải đồng bộ nếu các thread cùng đọc/ghi vùng nhớ giao nhau.
}
```

Shared chỉ giải quyết quyền truy cập theo thread và vòng đời; nó không tự biến dữ liệu thành thread-safe. Nếu các thread làm việc trên những slice không chồng lấn, việc phối hợp thường đơn giản hơn. Nếu cùng sửa một vùng, cần lock, atomic/VarHandle phù hợp hoặc một giao thức đồng bộ khác.

### Auto và global: chỉ dùng khi vòng đời thủ công không phù hợp

`Arena.ofAuto()` cho phép segment được truy cập từ nhiều thread và để GC quyết định thời điểm giải phóng khi Arena cùng các segment không còn reachable. Thời điểm giải phóng không xác định; không dùng nó khi cần giải phóng tài nguyên ngay sau một thao tác.

`Arena.global()` có vòng đời không giới hạn và không thể đóng. Mọi segment được cấp phát từ global Arena tồn tại đến hết vòng đời process. Tránh dùng global cho allocation lớn, lặp lại hoặc gắn với request vì native memory sẽ không được thu hồi trong thời gian chạy.

## 6. `MemoryLayout` mô tả cấu trúc dữ liệu

Khi chỉ cần một dãy byte, có thể cấp phát theo số byte. Nhưng với dữ liệu có cấu trúc, `MemoryLayout` mô tả kích thước, alignment, byte order và quan hệ giữa các thành phần.

Các layout phổ biến:

| Layout | Ý nghĩa |
| --- | --- |
| `ValueLayout` | Một giá trị đơn như `JAVA_INT`, `JAVA_LONG`, `JAVA_DOUBLE`. |
| `SequenceLayout` | Một dãy phần tử cùng layout. |
| `StructLayout` | Các trường được đặt tuần tự theo layout. |
| `UnionLayout` | Nhiều trường dùng chung một vùng nhớ. |
| `PaddingLayout` | Vùng đệm phục vụ alignment hoặc biểu diễn ABI. |

Ví dụ cấp phát một mảng 10 số nguyên bằng sequence layout:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

MemoryLayout numbersLayout =
    MemoryLayout.sequenceLayout(10, ValueLayout.JAVA_INT);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment numbers = arena.allocate(numbersLayout);

    for (long i = 0; i < 10; i++) {
        numbers.setAtIndex(ValueLayout.JAVA_INT, i, (int) (i * 10));
    }

    for (long i = 0; i < 10; i++) {
        System.out.println(numbers.getAtIndex(ValueLayout.JAVA_INT, i));
    }
}
```

`arena.allocate(numbersLayout)` tự lấy kích thước và alignment từ layout. Đây là cách ít lỗi hơn so với tự tính số byte và offset bằng các hằng số rải rác.

## 7. Đọc/ghi một struct bằng `VarHandle`

Một struct native thường chứa nhiều trường với offset và alignment cụ thể. Có thể mô tả cấu trúc bằng `structLayout`, đặt tên trường rồi tạo `VarHandle` theo layout path:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

MemoryLayout pointLayout = MemoryLayout.structLayout(
    ValueLayout.JAVA_INT.withName("x"),
    ValueLayout.JAVA_INT.withName("y")
);

VarHandle xHandle = pointLayout.varHandle(
    MemoryLayout.PathElement.groupElement("x")
);
VarHandle yHandle = pointLayout.varHandle(
    MemoryLayout.PathElement.groupElement("y")
);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment point = arena.allocate(pointLayout);

    xHandle.set(point, 0L, 5);
    yHandle.set(point, 0L, 8);

    int x = (int) xHandle.get(point, 0L);
    int y = (int) yHandle.get(point, 0L);
    System.out.println("(" + x + ", " + y + ")"); // (5, 8)
}
```

Với layout path trỏ vào trường trong struct, VarHandle nhận segment và base offset; kiểu giá trị được kiểm tra theo layout. Khi làm việc với struct của C, phải mô tả đúng padding, alignment, byte order và quy tắc ABI của nền tảng. Không giả định layout Java mặc định tự động khớp mọi struct C.

## 8. Alignment và byte order

Một access operation cần layout tương thích với địa chỉ và alignment của vùng nhớ. `ValueLayout.JAVA_INT` mô tả một `int` với kích thước và alignment phù hợp với Java primitive, đồng thời sử dụng native byte order.

Nếu dữ liệu được ghi theo một byte order xác định, chỉ định rõ order:

```java
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

var bigEndianInt = ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);
int value = segment.get(bigEndianInt, 0);
```

Khi đọc file format hoặc network protocol, không nên mặc định byte order của dữ liệu giống byte order của máy đang chạy. Hãy dùng layout có byte order theo đặc tả định dạng.

Alignment không đúng có thể khiến access operation thất bại. Nếu dữ liệu có bố cục packed hoặc unaligned, hãy mô tả alignment phù hợp bằng layout được điều chỉnh, thay vì giả định mọi trường đều căn hàng tự nhiên.

## 9. Slice: chia vùng nhớ thành các phần có giới hạn chặt hơn

`asSlice(offset, size)` tạo segment mới dùng chung vùng nhớ backing với segment gốc nhưng có spatial bounds nhỏ hơn:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment all = arena.allocate(8 * ValueLayout.JAVA_INT.byteSize());

    for (long i = 0; i < 8; i++) {
        all.setAtIndex(ValueLayout.JAVA_INT, i, (int) i);
    }

    long offset = 2 * ValueLayout.JAVA_INT.byteSize();
    long size = 3 * ValueLayout.JAVA_INT.byteSize();
    MemorySegment middle = all.asSlice(offset, size);

    System.out.println(middle.getAtIndex(ValueLayout.JAVA_INT, 0)); // 2
    System.out.println(middle.getAtIndex(ValueLayout.JAVA_INT, 2)); // 4
}
```

Slice không copy dữ liệu. Ghi vào slice làm thay đổi vùng nhớ tương ứng trong segment gốc. Slice kế thừa scope của segment gốc, vì vậy khi Arena đóng, cả segment gốc và mọi slice đều mất hiệu lực.

Slice hữu ích khi chia buffer cho các thành phần hoặc thread xử lý các vùng riêng biệt. Luôn xác định offset và size bằng đơn vị byte; khi thao tác theo phần tử, nhân chỉ số với `layout.byteSize()` hoặc dùng `getAtIndex`/`setAtIndex` để tránh nhầm đơn vị.

## 10. Copy dữ liệu và chuyển đổi giữa heap/off-heap

Không phải mọi dữ liệu đều cần off-heap. Nếu dữ liệu chỉ phục vụ tính toán Java, array hoặc collection thường đơn giản hơn. `MemorySegment` có thể bao bọc array hiện có khi cần dùng cùng một API access:

```java
int[] heapValues = {1, 2, 3, 4};
MemorySegment heapSegment = MemorySegment.ofArray(heapValues);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment nativeCopy = arena.allocate(heapSegment.byteSize(), ValueLayout.JAVA_INT.byteAlignment());
    MemorySegment.copy(heapSegment, 0, nativeCopy, 0, heapSegment.byteSize());

    System.out.println(nativeCopy.getAtIndex(ValueLayout.JAVA_INT, 3)); // 4
}
```

Ở đây native segment chứa bản sao dữ liệu. Thay đổi một bên không tự cập nhật bên còn lại. Hãy phân biệt rõ segment nào là nguồn, segment nào là bản sao và bên nào sở hữu vòng đời.

## 11. Ánh xạ một vùng file thành `MemorySegment`

Với dữ liệu file lớn hoặc định dạng có cấu trúc, `FileChannel.map(..., arena)` có thể ánh xạ một vùng file thành memory segment. Scope của segment gắn với Arena truyền vào:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (FileChannel channel = FileChannel.open(
         Path.of("data.bin"),
         StandardOpenOption.READ);
     Arena arena = Arena.ofConfined()) {

    MemorySegment mapped = channel.map(
        FileChannel.MapMode.READ_ONLY,
        0,
        channel.size(),
        arena
    );

    System.out.println("Mapped bytes: " + mapped.byteSize());
}
```

Mapped segment vẫn có bounds và lifetime. Khi Arena đóng, segment không còn truy cập được. Với file có thể bị thay đổi đồng thời bởi tiến trình khác, ứng dụng phải xác định rõ chính sách đồng bộ và tính nhất quán của dữ liệu.

## 12. Các lỗi thường gặp và cách tránh

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `IndexOutOfBoundsException` | Offset hoặc index vượt khỏi segment. | Kiểm tra `byteSize()`, dùng layout và slice có kích thước rõ ràng. |
| `IllegalStateException` | Truy cập segment sau khi Arena đóng. | Giữ thao tác trong phạm vi sở hữu Arena; không trả segment ra ngoài lifetime. |
| `WrongThreadException` | Thread khác truy cập confined segment hoặc đóng confined Arena. | Dùng cùng owner thread hoặc chọn shared Arena khi thật sự cần đa thread. |
| `IllegalArgumentException` do alignment | Layout yêu cầu alignment không phù hợp offset/địa chỉ. | Mô tả alignment đúng với dữ liệu hoặc dùng layout unaligned khi định dạng cho phép. |
| Native memory tăng liên tục | Dùng global/auto Arena cho allocation có vòng đời ngắn hoặc quên đóng Arena. | Dùng confined/shared Arena có `try`-with-resources. |
| Data race | Nhiều thread cùng sửa vùng nhớ mà không phối hợp. | Chia slice không chồng lấn hoặc dùng cơ chế đồng bộ phù hợp. |
| Sai dữ liệu struct | Layout không khớp padding, alignment hoặc byte order của ABI/file. | Đối chiếu đặc tả native và mô tả layout đầy đủ. |

### Không giữ segment sau khi đóng Arena

```java
MemorySegment escaped;
try (Arena arena = Arena.ofConfined()) {
    escaped = arena.allocate(8);
}

// Sai: scope đã đóng, segment không còn truy cập được.
// escaped.get(ValueLayout.JAVA_BYTE, 0);
```

Hãy trả dữ liệu Java đã copy ra khỏi phạm vi Arena nếu caller cần giữ lâu hơn, hoặc chuyển quyền sở hữu Arena/segment theo một hợp đồng lifetime rõ ràng.

## 13. Restricted methods và native access

FFM có một số restricted methods thao tác với địa chỉ native không đủ thông tin về kích thước hoặc lifetime. Ví dụ, `MemorySegment.reinterpret(...)` có thể gắn bounds và scope do caller cung cấp vào một địa chỉ; nếu thông tin sai, thao tác có thể dẫn đến memory corruption hoặc crash JVM.

Không dùng `reinterpret`, địa chỉ thô hoặc thao tác pointer không có bounds như một cách tiện lợi để bỏ qua mô hình an toàn của segment. Chỉ dùng restricted methods khi đang triển khai lớp tích hợp native cấp thấp, đã xác minh hợp đồng ownership, kích thước, alignment và lifetime từ phía native.

Các restricted methods và lời gọi foreign function chịu chính sách native access của JDK. Khi module thực sự cần các thao tác đó, bật native access cho đúng module (hoặc `ALL-UNNAMED` với ứng dụng classpath) theo hướng dẫn của JDK đang triển khai, ví dụ:

```bash
java --enable-native-access=ALL-UNNAMED -cp out com.example.NativeApp
```

Không cần cờ này chỉ để dùng các thao tác MemorySegment/Arena thông thường như cấp phát, đọc, ghi và slicing. Hạn chế quyền native access ở phạm vi nhỏ nhất cần thiết; không bật toàn cục cho ứng dụng nếu chỉ một module thực hiện tích hợp native.

## 14. Khi nào nên dùng FFM thay cho giải pháp khác?

- Dùng **array/collection Java** khi dữ liệu nhỏ, thuộc vòng đời Java thông thường và không cần chia sẻ với native code. Đây thường là lựa chọn đơn giản nhất.
- Dùng **`MemorySegment` và `Arena`** khi cần vùng nhớ ngoài heap có bounds, lifetime và thread-access checks rõ ràng; hoặc khi cần biểu diễn dữ liệu native/file mapping.
- Dùng **MemoryLayout/VarHandle** khi cần đọc/ghi struct, sequence hoặc dữ liệu theo ABI mà không tự rải offset và phép tính byte.
- Dùng **FFM Linker** khi cần gọi hàm native hoặc tạo upcall stub. Đây là phần foreign-function của FFM; cần tuân thủ native-access policy và ABI của thư viện.
- Tránh đưa raw address hoặc segment có lifetime không rõ ràng vào API công khai. Nếu cần trả dữ liệu cho caller, cân nhắc copy sang object Java hoặc thiết kế một đối tượng sở hữu Arena và đóng được rõ ràng.

## 15. Checklist khi làm việc với native memory

- [ ] Chọn heap segment nếu dữ liệu vẫn thuộc vòng đời array/object Java.
- [ ] Chọn Arena có vòng đời ngắn và xác định được điểm đóng.
- [ ] Ưu tiên `Arena.ofConfined()` nếu chỉ một thread truy cập.
- [ ] Chỉ dùng `Arena.ofShared()` khi có nhu cầu truy cập đa thread thực sự.
- [ ] Không dùng `Arena.global()` cho allocation cần thu hồi.
- [ ] Dùng `MemoryLayout` để mô tả kích thước, alignment, byte order và cấu trúc dữ liệu.
- [ ] Kiểm tra lifetime trước khi chia sẻ segment ra ngoài phạm vi Arena.
- [ ] Đồng bộ các thao tác đọc/ghi dùng chung; thread-safe Arena không đồng nghĩa dữ liệu tự thread-safe.
- [ ] Tránh restricted methods nếu API an toàn thông thường đã đáp ứng nhu cầu.
- [ ] Kiểm thử với ABI và nền tảng native thực tế mà ứng dụng hỗ trợ.

## Tài liệu tham khảo

- [JEP 454 – Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM API chính thức trong Java 22.
- [Java SE 25 API – `MemorySegment`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/MemorySegment.html): heap/native/mapped segments, bounds, access, slicing và restricted methods.
- [Java SE 25 API – `Arena`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/Arena.html): vòng đời, confined/shared/auto/global arenas và quản lý native memory.
- [Java SE 25 API – `MemoryLayout`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/MemoryLayout.html): value, sequence, struct, union, alignment và layout paths.
- [Oracle Java 25 – Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/25/core/memory-segments-and-arenas.html): hướng dẫn sử dụng segment và arena.
- [Oracle Java 25 – Memory Layouts and Structured Access](https://docs.oracle.com/en/java/javase/25/core/memory-layouts-and-structured-access.html): struct layout, sequence layout và VarHandle.
- [Oracle Java 25 – Foreign Function and Memory API](https://docs.oracle.com/en/java/javase/25/core/foreign-function-and-memory-api.html): tổng quan FFM, memory access, native calls, mapped files và restricted methods.
