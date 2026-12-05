# Rủi ro dùng bộ nhớ sau khi giải phóng và giải phóng hai lần

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Với bộ nhớ off-heap và tài nguyên native, việc quản lý vòng đời đặc biệt quan trọng vì nhiều API cho phép giải phóng bộ nhớ một cách tường minh. Nếu một thành phần tiếp tục truy cập vùng nhớ sau khi vùng đó đã được giải phóng, hoặc giải phóng cùng vùng nhớ nhiều lần, ứng dụng có thể gặp lỗi dữ liệu, crash hoặc lỗ hổng an toàn bộ nhớ.

Hai lỗi trọng tâm của bài học là **use-after-free** (sử dụng sau khi giải phóng) và **double-free** (giải phóng hai lần). Chúng thường xuất hiện khi quyền sở hữu không rõ ràng, nhiều thành phần giữ alias đến cùng vùng nhớ, buffer được trả về pool khi vẫn còn người dùng, hoặc một thread đóng tài nguyên trong khi thread khác đang truy cập. Cách phòng ngừa bắt đầu từ việc xác định ai sở hữu bộ nhớ, ai chỉ mượn, thời điểm hết hiệu lực và cơ chế đồng bộ khi nhiều thread cùng sử dụng.

## 1. Off-heap và tài nguyên native có vòng đời riêng

### Bộ nhớ heap và off-heap

Object Java thông thường được cấp phát trên heap và được garbage collector thu hồi khi không còn reachable từ GC root. **Off-heap memory** là bộ nhớ nằm ngoài Java heap, thường được cấp phát hoặc quản lý qua JVM, thư viện native hay hệ điều hành. Các ví dụ gồm:

- Direct `ByteBuffer` dùng vùng nhớ native để phục vụ I/O hoặc trao đổi dữ liệu.
- Bộ nhớ được cấp phát bằng `malloc`, `calloc`, `new` hoặc allocator của thư viện C/C++.
- Vùng nhớ do JNI cấp phát hoặc nhận từ thư viện native.
- Memory-mapped file và vùng nhớ ánh xạ từ file.
- Buffer pool của framework mạng, database driver hoặc thư viện xử lý dữ liệu.
- Bộ nhớ được quản lý qua Java Foreign Function & Memory API (FFM).

Off-heap không được quản lý giống object heap thông thường. Một Java wrapper có thể còn tồn tại trong heap trong khi vùng nhớ native mà nó trỏ tới đã bị giải phóng; ngược lại, wrapper đã unreachable nhưng native allocation có thể chưa được thu hồi ngay. Cần tách vòng đời của object Java khỏi vòng đời của vùng nhớ native.

### Native resource không chỉ là bộ nhớ

Tài nguyên native còn có thể là file descriptor, socket, handle hệ điều hành, GPU buffer, lock hoặc context do thư viện native quản lý. Một số tài nguyên cần gọi hàm release/close riêng; không thể trông chờ GC tự thu hồi đúng thời điểm.

Một tài nguyên có thể có nhiều lớp wrapper:

\[
Java\ object \rightarrow Native\ handle/pointer \rightarrow Native\ allocation
\]

Mỗi lớp có thể có quy tắc lifetime khác nhau. Đóng wrapper không nhất thiết đóng vùng nhớ native nếu wrapper chỉ mượn pointer; giải phóng native pointer cũng không tự làm mọi Java alias mất hiệu lực.

## 2. Use-after-free là gì?

**Use-after-free (UAF)** xảy ra khi chương trình truy cập vùng nhớ sau khi vùng đó đã được giải phóng hoặc trả lại allocator/pool. Pointer hoặc view cũ trở thành dangling reference: địa chỉ vẫn còn trong biến, nhưng vùng nhớ tại địa chỉ đó không còn thuộc quyền sử dụng của đối tượng cũ.

Ví dụ C đơn giản:

```c
#include <stdlib.h>

int main(void) {
    int *value = malloc(sizeof(*value));
    if (value == NULL) return 1;

    *value = 42;
    free(value);

    /* LỖI: value không còn trỏ tới vùng nhớ hợp lệ để truy cập. */
    int copy = *value;
    (void)copy;
    return 0;
}
```

Sau `free(value)`, chương trình không còn quyền đọc hoặc ghi qua pointer đó. Hành vi truy cập tiếp theo là undefined behavior trong C. Chương trình có thể crash ngay, trả về dữ liệu cũ, đọc dữ liệu đã được allocator cấp cho đối tượng khác hoặc biểu hiện lỗi không ổn định chỉ dưới một số điều kiện tải.

### Vì sao UAF khó tái hiện?

Allocator thường tái sử dụng vùng nhớ đã giải phóng. Nếu block chưa bị cấp lại, truy cập sai có thể tình cờ đọc được dữ liệu cũ và có vẻ vẫn chạy. Khi tải tăng, thread khác cấp phát object mới vào cùng địa chỉ, pointer cũ có thể đọc/ghi dữ liệu của object mới. Thay đổi phiên bản compiler, allocator, kích thước batch hoặc lịch chạy thread cũng có thể làm lỗi xuất hiện hoặc biến mất.

UAF không nhất thiết gây crash ngay tại vị trí truy cập sai. Bộ nhớ bị ghi hỏng có thể chỉ gây lỗi ở một thao tác khác sau đó, khiến stack trace tại thời điểm crash không chỉ ra đúng nơi lifetime bị vi phạm.

### UAF có thể gây hậu quả gì?

- Đọc dữ liệu đã được giải phóng hoặc dữ liệu của một object khác.
- Ghi đè cấu trúc allocator, metadata hoặc dữ liệu nghiệp vụ.
- Làm sai kết quả tính toán, checksum, request hoặc transaction.
- Gây crash trong code native hoặc trong JVM process.
- Làm lộ dữ liệu nếu vùng nhớ đã được tái sử dụng cho nội dung nhạy cảm.
- Tạo rủi ro bảo mật do truy cập hoặc sửa vùng nhớ ngoài lifetime dự kiến.

Trong code native, UAF thường là undefined behavior. Không được dựa vào việc một lần chạy thử “vẫn đúng” để kết luận code an toàn.

## 3. Double-free là gì?

**Double-free** xảy ra khi cùng một allocation được giải phóng nhiều lần. Ví dụ:

```c
#include <stdlib.h>

int main(void) {
    char *buffer = malloc(256);
    if (buffer == NULL) return 1;

    free(buffer);

    /* LỖI: cùng allocation đã bị free lần thứ hai. */
    free(buffer);
    return 0;
}
```

Sau lần `free` đầu tiên, ownership của allocation đã kết thúc. Lần `free` tiếp theo trên cùng allocation là undefined behavior. Một số allocator phát hiện và dừng chương trình; một số trường hợp có thể làm hỏng metadata hoặc trạng thái quản lý vùng nhớ trước khi lỗi được phát hiện.

### Những nguyên nhân thường gặp

- Hai nhánh xử lý lỗi cùng nghĩ mình phải giải phóng một pointer.
- Caller và callee cùng nhận rằng mình sở hữu tài nguyên.
- Cleanup ở `finally`/destructor chạy sau khi một nhánh khác đã release.
- Hai thread cùng gọi `close()` hoặc `release()` mà không có đồng bộ.
- Một buffer được trả về pool hai lần.
- Reference count bị giảm quá số lần acquire/retain.
- Wrapper và delegate cùng đóng một native handle dù wrapper không sở hữu delegate.

### Vì sao đặt pointer về `NULL` chưa đủ?

Trong C, `free(NULL)` là thao tác không có hiệu lực. Vì vậy, đặt pointer sở hữu về `NULL` sau khi free có thể giúp tránh lặp lại trên chính biến đó:

```c
free(buffer);
buffer = NULL;
```

Nhưng mọi alias khác vẫn giữ địa chỉ cũ. Nếu một struct, callback hoặc thread khác có bản sao pointer, chúng không tự được đặt thành `NULL`. Cách này cũng không giải quyết race condition khi thread khác đang đọc biến pointer đồng thời. Biện pháp gốc vẫn là ownership rõ ràng và đồng bộ vòng đời.

## 4. Alias, slice và view có thể sống lâu hơn vùng nhớ gốc

Một vùng nhớ native có thể được tham chiếu từ nhiều biến hoặc wrapper. Các tham chiếu đó thường được gọi là alias. Việc một alias được tạo ra không đồng nghĩa nó nhận ownership độc lập.

Ví dụ khái niệm:

```text
Owner ───────┐
             ├──> Native allocation A
View 1 ──────┤
View 2 ──────┘
```

Nếu owner giải phóng allocation A trong khi View 1 hoặc View 2 vẫn được sử dụng, các view đó trở thành dangling view. Nếu cả ba đối tượng đều tự giải phóng A, có nguy cơ double-free.

### Slice và duplicate của buffer

`ByteBuffer.slice()` và `duplicate()` tạo view có position/limit riêng nhưng chia sẻ nội dung backing memory với buffer gốc. Việc tạo view không đồng nghĩa đã sao chép byte sang vùng nhớ độc lập. Nếu backing memory do một API native quản lý tường minh, mọi view phải tuân thủ lifetime của vùng nhớ gốc.

Với `ByteBuffer.allocateDirect()`, Java quản lý vòng đời direct memory thông qua cơ chế nội bộ/JVM; API `ByteBuffer` tiêu chuẩn không cung cấp một `close()` công khai để người gọi tự giải phóng. Không được tự ý gọi API nội bộ hoặc giải phóng backing memory trong khi buffer/view còn được dùng. Nếu cần lifetime native tường minh, cân nhắc FFM `MemorySegment` và `Arena` ở JDK hỗ trợ.

### Buffer pool và use-after-release

Buffer pool thường tái sử dụng cùng vùng nhớ để giảm chi phí cấp phát. Khi borrower gọi `release()`, vùng nhớ có thể được trả lại pool và cấp cho một borrower khác. Nếu borrower cũ vẫn giữ alias và tiếp tục đọc/ghi, nó có thể làm hỏng dữ liệu của borrower mới.

Đây là lỗi use-after-release dù vùng nhớ vật lý chưa được trả cho hệ điều hành. “Đã release” có nghĩa borrower cũ mất quyền sử dụng theo hợp đồng pool, không có nghĩa byte lập tức biến mất.

## 5. Ownership là nền tảng phòng tránh

Mỗi allocation cần một quy tắc rõ ràng về owner và borrower:

| Vai trò | Trách nhiệm | Quyền giải phóng |
|---|---|---|
| Owner | Cấp phát hoặc nhận ownership; quản lý lifetime; kết thúc tài nguyên đúng lúc | Có quyền và trách nhiệm release đúng một lần |
| Borrower | Sử dụng trong khoảng thời gian được cho phép | Không giải phóng allocation gốc, trừ khi hợp đồng chuyển ownership |
| Shared owner/refcount manager | Điều phối nhiều consumer cùng sử dụng | Giải phóng khi điều kiện lifetime/refcount cho phép |
| Pool | Quản lý allocation và tái sử dụng | Nhận buffer đã release và quyết định cấp lại |

Một quy tắc hữu ích: **mỗi allocation có một đường kết thúc lifetime được xác định; mọi alias phải hết sử dụng trước thời điểm đó**.

API cần nói rõ:

- Hàm trả về pointer/segment/buffer mới có chuyển ownership cho caller không?
- Tham số pointer được truyền vào là borrowed hay ownership transfer?
- `close()`, `free()`, `release()` có giải phóng vùng nhớ hay chỉ trả về pool?
- View/slice có chia sẻ backing memory và reference count không?
- Sau khi release, những thao tác nào bị cấm?
- Nếu thao tác khởi tạo thất bại giữa chừng, ai chịu trách nhiệm dọn tài nguyên?

Không dựa vào tên biến như `buffer`, `sharedBuffer` hoặc `nativeHandle` để suy ra ownership nếu hợp đồng không rõ.

## 6. RAII và smart pointer trong C++

Trong C++, **RAII (Resource Acquisition Is Initialization)** gắn lifetime tài nguyên với lifetime của object quản lý. Khi object owner rời scope hoặc bị hủy, destructor giải phóng tài nguyên. Cách này giúp tránh nhiều nhánh cleanup thủ công.

Ví dụ dùng `std::unique_ptr` để có một owner:

```cpp
#include <memory>

struct NativeState {
    int value;
};

void process() {
    auto state = std::make_unique<NativeState>();
    state->value = 42;
    // Khi state rời scope, allocation được giải phóng tự động.
}
```

`unique_ptr` biểu diễn ownership độc quyền. Không copy owner; có thể chuyển ownership bằng `std::move`. Raw pointer lấy từ `get()` chỉ nên được xem là borrowed pointer trong phạm vi lifetime của owner.

Với tài nguyên không được giải phóng bằng `delete`, có thể dùng custom deleter:

```cpp
#include <memory>

struct NativeHandle {};
NativeHandle* create_native_handle();
void close_native_handle(NativeHandle* handle);

using HandlePtr = std::unique_ptr<NativeHandle,
                                  decltype(&close_native_handle)>;

HandlePtr open_handle() {
    return HandlePtr(create_native_handle(), &close_native_handle);
}
```

Đoạn mã minh họa cần có hàm `create_native_handle()` trả về handle hợp lệ hoặc `nullptr`. Custom deleter giúp gắn đúng hàm release với owner và tránh dùng nhầm `delete` cho tài nguyên cần API đóng riêng.

### `shared_ptr` không xóa được mọi rủi ro

`std::shared_ptr` quản lý lifetime thông qua reference count của control block. Khi owner cuối cùng bị hủy, deleter được gọi. Tuy nhiên:

- Raw pointer lấy từ `shared_ptr.get()` không tự giữ reference count.
- Nếu raw pointer được dùng sau khi mọi `shared_ptr` đã hết lifetime, vẫn có UAF.
- Chu kỳ tham chiếu giữa các `shared_ptr` có thể giữ object mãi; dùng `weak_ptr` khi cần tham chiếu không sở hữu.
- `shared_ptr` không tự làm cho dữ liệu bên trong thread-safe.

Smart pointer giúp biểu đạt ownership, nhưng borrower vẫn phải giữ owner sống trong suốt thời gian truy cập và đồng bộ truy cập dữ liệu dùng chung.

## 7. Java direct buffer và JNI

### Direct ByteBuffer do Java cấp phát

`ByteBuffer.allocateDirect(size)` tạo direct buffer có backing memory ngoài heap. JVM quản lý việc thu hồi vùng nhớ này; object buffer và các view liên quan cần được quản lý theo lifetime mà API quy định. Không nên giả định gọi `clear()` hoặc `flip()` sẽ giải phóng memory: các method đó chỉ thay đổi trạng thái đọc/ghi của buffer.

Các thao tác sau không phải giải phóng native memory:

- `buffer.clear()` đặt lại position/limit.
- `buffer.flip()` chuyển từ chế độ ghi sang đọc.
- `buffer.compact()` giữ phần dữ liệu còn lại và chuẩn bị ghi tiếp.
- Gán biến Java sang `null` chỉ bỏ một reference; không đảm bảo native memory được thu hồi ngay.

Không dùng reflection hoặc API nội bộ như `Unsafe` để ép giải phóng direct buffer trong khi alias có thể còn tồn tại. Với nhu cầu release xác định theo scope, xem FFM ở phần sau.

### Direct ByteBuffer do JNI tạo

JNI có thể dùng `NewDirectByteBuffer(address, capacity)` để tạo Java `ByteBuffer` trỏ đến vùng nhớ native. Việc tạo wrapper không tự động chuyển ownership của allocation native cho Java. Native code phải bảo đảm vùng nhớ còn hợp lệ trong suốt thời gian Java có thể truy cập buffer.

Ví dụ lỗi về mặt lifetime:

```c
#include <jni.h>
#include <stdlib.h>

jobject create_buffer_view(JNIEnv *env) {
    void *memory = malloc(4096);
    if (memory == NULL) return NULL;

    jobject buffer = (*env)->NewDirectByteBuffer(env, memory, 4096);
    if (buffer == NULL) {
        free(memory);
        return NULL;
    }

    free(memory); /* LỖI nếu Java còn giữ hoặc sử dụng buffer. */
    /* Java buffer vẫn có thể tồn tại nhưng backing memory đã hết lifetime. */
    return buffer;
}
```

Ví dụ trên chỉ minh họa lỗi. Thiết kế đúng cần có owner native sống đủ lâu, hoặc một API close/lease rõ ràng để Java báo khi không còn sử dụng. Nếu Java có thể giữ buffer bất đồng bộ, native code không được free chỉ vì method JNI ban đầu đã return.

### Thiết kế JNI an toàn hơn

- Gắn native allocation với một handle/object owner có phương thức release rõ ràng.
- Không để pointer thô thoát khỏi phạm vi lifetime đã thỏa thuận.
- Đồng bộ việc close với mọi thao tác Java/native đang sử dụng vùng nhớ.
- Nếu có nhiều borrower, dùng lease/reference count có hợp đồng rõ ràng hoặc copy dữ liệu sang vùng nhớ độc lập.
- Sau khi close, đánh dấu handle hết hiệu lực và từ chối truy cập tiếp.
- Không để Java và native code cùng tưởng rằng mình là owner duy nhất.

JNI local reference cũng có lifetime riêng của JNI frame; giữ global reference không làm backing native memory tự sống lâu hơn. Lifetime của Java reference và lifetime của vùng nhớ native là hai vấn đề cần quản lý riêng.

## 8. Java Foreign Function & Memory API

Từ JDK 22, Foreign Function & Memory API được chuẩn hóa để làm việc với native memory và native function theo mô hình segment/arena. `MemorySegment` biểu diễn vùng nhớ; `Arena` quản lý lifetime và giải phóng vùng nhớ được cấp phát trong arena.

Ví dụ dùng arena có lifetime theo block:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public int calculate() {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment segment = arena.allocate(4);
        segment.set(ValueLayout.JAVA_INT, 0, 42);
        return segment.get(ValueLayout.JAVA_INT, 0);
    } // Arena đóng và giải phóng allocation thuộc arena.
}
```

`Arena.ofConfined()` tạo arena gắn với thread tạo nó; truy cập segment từ thread không được phép sẽ bị API kiểm tra và từ chối. Khi arena đóng, segment thuộc arena không còn hợp lệ; truy cập sau đó sẽ thất bại bằng exception kiểm tra lifetime thay vì cho phép code tiếp tục đọc vùng nhớ đã giải phóng.

### Chọn arena phù hợp

- `Arena.ofConfined()`: phù hợp khi một thread sở hữu và sử dụng vùng nhớ trong một scope.
- `Arena.ofShared()`: dùng khi segment cần được truy cập từ nhiều thread; vẫn phải điều phối để không đóng arena khi thread khác còn đang sử dụng.
- `Arena.global()`: lifetime gắn với tiến trình/JVM và không đóng theo scope thông thường; chỉ dùng khi lifetime dài là chủ đích.
- `Arena.ofAuto()`: arena có lifetime được quản lý tự động; không phù hợp khi cần thời điểm giải phóng xác định.

Không chọn shared arena chỉ để bỏ qua thiết kế ownership. Việc nhiều thread có thể truy cập không có nghĩa dữ liệu được bảo vệ khỏi race hoặc arena an toàn để đóng bất cứ lúc nào.

### Quy tắc khi dùng MemorySegment

- Giữ `Arena` sống trong toàn bộ khoảng thời gian segment được truy cập.
- Không trả segment ra ngoài scope nếu owner sẽ đóng arena trước khi caller hoàn tất.
- Với asynchronous task, chỉ submit segment khi arena được giữ sống đến khi task kết thúc.
- Không gọi `close()` đồng thời với hoạt động đọc/ghi đang diễn ra; dùng lifecycle coordinator để drain borrower trước.
- Chỉ chuyển segment giữa thread theo loại arena và hợp đồng API phù hợp.
- Đưa việc cấp phát và close vào `try-with-resources` để cleanup cả khi exception.

## 9. Reference counting và buffer pool

Một số thư viện dùng reference count để quản lý vùng nhớ chia sẻ. Mỗi lần acquire/retain làm tăng số quyền sử dụng; mỗi lần release làm giảm. Khi count về 0, tài nguyên được giải phóng hoặc trả về pool.

Mô hình khái niệm:

\[
refCount_{new} = refCount_{old} + retainCount - releaseCount
\]

Nếu release nhiều hơn retain/acquire, count có thể về 0 quá sớm hoặc xuống giá trị không hợp lệ. Nếu retain nhiều hơn release, allocation có thể không bao giờ được thu hồi.

### Netty ByteBuf

Trong Netty, `ByteBuf` có thể là reference-counted. `release()` giảm reference count; khi count về 0, buffer được giải phóng hoặc trả lại allocator/pool. Các view như `slice()` và `duplicate()` chia sẻ nội dung và không tự động tăng reference count; các biến thể `retainedSlice()` hoặc `retainedDuplicate()` được dùng khi cần giữ thêm một reference theo hợp đồng của API.

Ví dụ minh họa quy tắc chuyển giao:

```java
ByteBuf message = receiveMessage();
try {
    process(message);
} finally {
    message.release(); // consumer này kết thúc lease của mình
}
```

Đoạn mã chỉ đúng nếu method hiện tại nhận ownership của reference được giao. Nếu chuyển `message` cho một async consumer, cần retain/chuyển giao theo đúng quy tắc Netty và chỉ release ở nơi kết thúc lease tương ứng. Không release trong producer rồi để consumer tiếp tục sử dụng cùng reference.

### Quy tắc cân bằng

- Mỗi acquire/retain phải có một release tương ứng.
- Không release một reference mà component khác đang sở hữu.
- Nếu tạo retained view, release đúng view/reference đó theo hợp đồng thư viện.
- Không truy cập buffer sau khi release cuối cùng.
- Không giả định mọi method `close()`/`release()` đều idempotent.
- Dùng leak detection của thư viện trong môi trường kiểm thử nếu có.

Reference count không tự giải quyết race khi một thread đang lấy reference mới trong lúc thread khác release reference cuối. Cần cơ chế bảo đảm việc acquire mới chỉ xảy ra khi owner/reference còn hợp lệ, ví dụ lock, ownership transfer qua queue hoặc API lease an toàn.

## 10. Race condition: một thread dùng, thread khác giải phóng

Một tình huống điển hình:

```text
Thread A                         Thread B
--------                         --------
đọc pointer P
                                 free(P)
đọc/ghi qua P  ---> UAF
```

Việc pointer được đọc trước khi free không bảo đảm vùng nhớ còn sống đến lúc truy cập xong. Nếu thread B đóng resource trong khi thread A vẫn đang xử lý, lifetime đã bị kết thúc quá sớm.

### Vì sao atomic reference count đơn giản có thể chưa đủ?

Một atomic counter bảo đảm thao tác tăng/giảm count là atomic, nhưng không tự bảo đảm thread A có thể tăng count an toàn nếu thread B đã giảm về 0 và giải phóng vùng nhớ trước khi A lấy reference. Cần một cơ chế đồng bộ cho cả bước “lấy quyền sử dụng” và bước “kết thúc lifetime”.

Các mẫu an toàn thường gặp:

- **Lock bảo vệ lifetime:** thread lấy lock trước khi truy cập; close lấy cùng lock và chỉ giải phóng sau khi không còn borrower.
- **Ownership transfer:** chuyển resource qua queue/channel; sau khi chuyển, producer không tiếp tục dùng reference đã chuyển.
- **Lease/reference counting có đồng bộ:** acquire chỉ thành công khi resource còn mở; close đợi borrower về 0 trước khi free.
- **Read-copy-update/epoch/hazard pointer:** dùng trong hệ thống native phức tạp để trì hoãn reclamation cho đến khi không còn reader có thể giữ pointer cũ.
- **Copy dữ liệu:** nếu vùng chia sẻ nhỏ, sao chép sang buffer do consumer sở hữu có thể đơn giản và an toàn hơn quản lý alias.

Chọn cơ chế theo độ phức tạp và chi phí. Không tự triển khai lock-free reclamation nếu mô hình ownership đơn giản hoặc thư viện đã cung cấp primitive an toàn.

## 11. Những lỗi lifetime dễ bỏ sót

### Callback chạy sau khi owner đã đóng

Một component đăng ký callback để xử lý native buffer sau này. Component bị shutdown và giải phóng buffer, nhưng callback vẫn nằm trong executor/queue. Khi callback chạy, nó sử dụng vùng nhớ đã hết lifetime. Cần hủy callback, drain queue hoặc giữ lease đến khi callback hoàn tất.

### Timeout không hủy công việc thật sự

Request timeout có thể chỉ làm caller ngừng chờ, trong khi native operation vẫn tiếp tục chạy. Nếu code timeout giải phóng buffer ngay, native worker vẫn đang truy cập buffer và có thể gây UAF. Phải xác nhận operation đã dừng hoặc có cơ chế cancel/quiescence trước khi release.

### Reuse buffer quá sớm

Producer gửi buffer cho consumer rồi ngay lập tức trả buffer về pool. Consumer chưa xử lý xong thì producer hoặc tác vụ khác ghi dữ liệu mới vào cùng vùng nhớ. Dùng lease/ownership transfer để chỉ trả pool khi consumer cuối cùng hoàn tất.

### Exception path giải phóng nhiều lần

Một nhánh xử lý lỗi gọi release rồi exception tiếp tục lan ra ngoài, nơi `finally` cũng release cùng resource. Đặt cleanup tại một owner duy nhất hoặc dùng wrapper có trạng thái lifecycle rõ ràng; không để nhiều lớp cùng tự quyết định giải phóng.

### Close khi object khác còn giữ view

Owner đóng arena hoặc native handle trong khi view/slice vẫn được lưu ở cache hoặc field của component khác. Cần giới hạn lifetime của view trong scope owner hoặc chuyển ownership/lease rõ ràng.

## 12. Thiết kế API để giảm lỗi

API tốt nên làm cho lifetime dễ nhìn và khó sử dụng sai:

- Ưu tiên trả về object quản lý resource thay vì raw pointer/địa chỉ trần.
- Đặt tên rõ như `borrow`, `retain`, `release`, `takeOwnership`, `close` và mô tả semantics.
- Phân biệt method trả borrowed view với method tạo allocation mới.
- Dùng scope/arena/RAII để giới hạn lifetime theo block.
- Không lưu borrowed pointer vào field có lifetime dài hơn owner.
- Khi chuyển resource sang async task, chuyển ownership hoặc tạo lease có thời hạn.
- Làm cho thao tác close/release được điều phối tại một điểm lifecycle rõ ràng.
- Nếu API có thể được gọi đồng thời, mô tả rõ thread-safety và quy tắc close khi đang dùng.
- Với pool, có thể cung cấp wrapper/handle kiểm tra trạng thái released để phát hiện dùng sai sớm trong môi trường debug.

Không nên chỉ thêm cờ `closed` vào một wrapper rồi coi vấn đề đã được giải quyết. Cờ có thể chặn lần close thứ hai qua wrapper đó, nhưng không vô hiệu hóa raw pointer alias, không ngăn thread khác đang dùng và không bảo vệ pointer bị copy ra ngoài.

## 13. Phát hiện UAF và double-free

### AddressSanitizer

AddressSanitizer (ASan) là công cụ instrumentation phổ biến để phát hiện một số lỗi truy cập bộ nhớ như heap use-after-free, heap buffer overflow và double-free trong native code. Cần build code với sanitizer và chạy workload/test đại diện.

Ví dụ với Clang trên môi trường hỗ trợ:

```bash
clang -O1 -g -fsanitize=address -fno-omit-frame-pointer \
  native_module.c -o native_module_asan
```

ASan có overhead về CPU và memory; phù hợp với test, staging hoặc canary có kiểm soát. Không giả định binary production chưa được instrument sẽ cung cấp cùng mức phát hiện.

### UndefinedBehaviorSanitizer và ThreadSanitizer

- **UBSan** phát hiện một số dạng undefined behavior trong native code, ví dụ lỗi alignment hoặc arithmetic theo cấu hình instrumentation.
- **TSan** phát hiện data race giữa các thread; race có thể là nguyên nhân khiến close/free xảy ra trong khi reader còn hoạt động.
- ASan và TSan thường cần build/configuration riêng; không phải mọi sanitizer đều có thể kết hợp trong cùng một binary hoặc nền tảng.

### Valgrind Memcheck

Memcheck có thể phát hiện invalid read/write, use-after-free, double-free và một số leak trong native program. Công cụ thường làm chương trình chạy chậm đáng kể, nên dùng trong môi trường kiểm thử phù hợp.

### Công cụ JVM và native

- **JFR:** theo dõi allocation, GC, thread và hoạt động JVM; hữu ích để tìm áp lực cấp phát nhưng không thay thế sanitizer cho native UAF.
- **Native Memory Tracking:** theo dõi một số nhóm native memory do HotSpot quản lý; không bao phủ toàn bộ allocation của mọi thư viện JNI.
- **BufferPoolMXBean:** theo dõi số lượng/capacity/memory của direct buffer pool được JVM công bố.
- **Core dump + debugger:** phân tích crash native, stack trace và trạng thái pointer tại thời điểm lỗi.
- **Leak detection của framework:** ví dụ Netty có chế độ phát hiện buffer chưa release trong môi trường kiểm thử.

Không một công cụ riêng lẻ chứng minh lifetime hoàn toàn an toàn. Kết hợp static review ownership, test có sanitizer, stress/concurrency test và metric runtime.

## 14. Metric và cảnh báo cho off-heap/native memory

Nên theo dõi các chỉ số sau theo process, pool hoặc component sở hữu:

| Nhóm | Metric | Dấu hiệu cần điều tra |
|---|---|---|
| Native allocation | Bytes allocated, bytes freed, outstanding bytes | Outstanding tăng theo thời gian và không trở về baseline |
| Allocation count | Số allocation/free, allocation failure | Số allocation và free mất cân bằng hoặc lỗi cấp phát tăng |
| Buffer pool | Active, idle, pooled, in-use, released count | Buffer in-use tăng sau khi workload kết thúc |
| Reference count | Retain/release, số buffer còn outstanding | Count không về trạng thái mong đợi hoặc release lỗi |
| Direct buffer | Count, memory used, total capacity | Direct memory tăng trong khi heap ổn định |
| Native process/container | RSS, cgroup memory current/max, OOM events | Memory container tăng mà heap không giải thích được |
| Error | Invalid access, allocator abort, double-release, leak warning | Lỗi xuất hiện theo tải đồng thời hoặc shutdown |

Metric tự xây dựng cần có đơn vị và semantics rõ. `allocated bytes` tích lũy không thể so trực tiếp với `outstanding bytes`; cần đo cả cấp phát và giải phóng hoặc số byte còn sống tại thời điểm đo. Tránh nhãn metric có cardinality cao như pointer address hoặc buffer ID.

Với direct buffer do JVM quản lý, có thể đọc `BufferPoolMXBean` để quan sát pool `direct`/`mapped` tùy JVM. Với native library riêng, cần instrument allocator/owner của thư viện vì NMT có thể không nhìn thấy mọi allocation ngoài HotSpot.

## 15. Quy trình điều tra khi nghi ngờ UAF hoặc double-free

1. **Xác định resource và owner:** native allocation, direct buffer, JNI pointer, pooled buffer, segment hay handle; xác định component chịu trách nhiệm release.
2. **Vẽ lifetime:** thời điểm allocate/acquire, publish/transfer, borrower bắt đầu/kết thúc, close/release và thời điểm memory có thể được tái sử dụng.
3. **Liệt kê alias:** raw pointer, Java wrapper, slice/duplicate, callback, closure, task async và reference được lưu trong field/cache.
4. **Kiểm tra mọi nhánh kết thúc:** success, exception, timeout, cancellation, retry, shutdown và partial initialization.
5. **Kiểm tra concurrency:** close có thể chạy đồng thời với read/write không; acquire có được đồng bộ với release cuối không; queue có còn task giữ buffer không.
6. **Tái hiện trong test có instrumentation:** chạy ASan/TSan/UBSan hoặc Memcheck phù hợp, tăng concurrency và lặp lại lifecycle.
7. **Phân tích crash/allocator report:** xác định allocation/free stack và truy cập sai nếu công cụ cung cấp.
8. **Sửa ownership contract:** chuyển về một owner, scoped lifetime, lease/refcount an toàn hoặc copy; xóa alias không còn hợp lệ.
9. **Stress test và soak test:** kiểm tra cả tải bình thường, burst, timeout, cancellation và shutdown.
10. **Theo dõi sau sửa:** outstanding native bytes, buffer pool, direct memory, crash rate và memory trend.

Nếu chỉ thêm null check hoặc catch exception quanh native call, lỗi lifetime có thể vẫn tồn tại. UAF/double-free là vấn đề quyền truy cập và quyền giải phóng; cần sửa đường sở hữu và đồng bộ, không chỉ che triệu chứng.

## 16. Ví dụ tổng hợp: buffer native dùng trong pipeline bất đồng bộ

Một service nhận payload, copy vào native buffer để thư viện nén xử lý, rồi gửi buffer đã nén sang thread ghi socket. Thiết kế ban đầu có ba thành phần:

- `CompressionService` cấp phát buffer.
- `CompressionWorker` ghi dữ liệu nén vào buffer.
- `NetworkWorker` gửi buffer qua socket.

Lỗi xảy ra khi `CompressionService` release buffer ngay sau khi submit task cho `NetworkWorker`. Network worker vẫn giữ view và đọc vùng nhớ đã được trả về pool. Đây là use-after-release; nếu worker cũ release thêm lần nữa, pool có thể gặp double-release hoặc trạng thái reference count sai.

Một thiết kế an toàn hơn:

1. `CompressionService` tạo resource và giữ ownership ban đầu.
2. Khi chuyển cho `CompressionWorker`, ownership hoặc một lease được chuyển giao rõ ràng.
3. Sau khi nén xong, worker chuyển buffer cùng lease sang `NetworkWorker`; không còn sử dụng buffer sau khi chuyển.
4. `NetworkWorker` gửi xong hoặc thất bại thì kết thúc lease của mình.
5. Chỉ khi không còn borrower, owner/pool mới giải phóng hoặc tái sử dụng buffer.
6. Khi shutdown, ngừng nhận task mới và drain/cancel các task còn giữ lease trước khi đóng allocator/pool.

Nếu thư viện buffer hỗ trợ reference count, mỗi lần chuyển sang consumer mới cần tuân theo hợp đồng retain/release của thư viện. Nếu dùng FFM, arena phải còn sống đến khi cả hai worker hoàn tất và không được đóng trước thời điểm đó. Nếu không thể bảo đảm lifetime qua nhiều thread, copy payload sang buffer do consumer sở hữu có thể là phương án đơn giản hơn.

## 17. Checklist review lifetime

Khi review code có `free`, `delete`, `close`, `release`, `retain`, `Arena.close()` hoặc JNI pointer, hãy kiểm tra:

1. Ai cấp phát và ai là owner cuối cùng?
2. Hàm trả về resource owned hay borrowed?
3. Có alias, slice, duplicate, callback hoặc task async giữ địa chỉ/vùng nhớ không?
4. Owner có thể giải phóng trước khi borrower hoàn tất không?
5. Có nhánh exception/timeout/cancel nào release hai lần hoặc không release không?
6. Có cặp allocator/deallocator đúng không (`malloc/free`, `new/delete`, `new[]/delete[]` hoặc custom API tương ứng)?
7. Reference count có cân bằng và thao tác acquire cuối có được đồng bộ với release cuối không?
8. Buffer pool có thể tái sử dụng memory trong khi alias cũ còn sống không?
9. Shutdown có drain borrower và task đang chạy trước khi đóng allocator/client không?
10. Có sanitizer, stress test và metric để phát hiện invalid access hoặc outstanding resource không?

## 18. Những điểm cần ghi nhớ

- **Use-after-free** là truy cập vùng nhớ sau khi lifetime đã kết thúc; **double-free** là giải phóng cùng allocation nhiều lần.
- UAF có thể đọc/ghi dữ liệu đã tái sử dụng, gây corruption hoặc crash; double-free có thể làm hỏng trạng thái allocator. Trong native code, cả hai thường là undefined behavior.
- Alias, slice, duplicate, JNI wrapper và pooled buffer có thể chia sẻ backing memory; tạo view không đồng nghĩa nhận ownership độc lập.
- Mỗi allocation cần một owner rõ ràng; borrower phải ngừng sử dụng trước khi owner release.
- RAII/`unique_ptr`, FFM `Arena`/`MemorySegment`, lease và reference counting giúp biểu diễn lifetime, nhưng vẫn cần xử lý alias và concurrency đúng.
- Atomic reference count đơn giản không tự giải quyết race giữa acquire và release cuối; cần lock, transfer, lease an toàn hoặc cơ chế reclamation phù hợp.
- JNI `NewDirectByteBuffer` tạo wrapper cho vùng nhớ native; native owner phải giữ vùng nhớ hợp lệ trong suốt thời gian Java có thể truy cập.
- Netty `ByteBuf` có quy tắc retain/release riêng; view thông thường và retained view có semantics khác nhau.
- ASan, TSan, UBSan, Valgrind, JFR, NMT và công cụ leak detection hỗ trợ các góc quan sát khác nhau; cần kết hợp nhiều cách kiểm chứng.
- Khi shutdown, phải ngừng nhận việc mới, drain borrower/task và chỉ giải phóng native memory sau khi không còn truy cập hợp lệ.

Quản lý lifetime và ownership rõ ràng giúp ngăn truy cập vùng nhớ đã hết hiệu lực, tránh giải phóng lặp và giảm lỗi khó tái hiện trong ứng dụng dùng off-heap/native resource. Hãy thiết kế để mọi alias đều hết sử dụng trước khi allocation được thu hồi, và để chỉ đúng owner thực hiện thao tác giải phóng cuối cùng.
