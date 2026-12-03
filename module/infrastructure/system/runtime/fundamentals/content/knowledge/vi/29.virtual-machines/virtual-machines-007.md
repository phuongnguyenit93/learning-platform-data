# Ranh giới giữa bộ nhớ được quản lý và tài nguyên bên ngoài

## 1. Một object trong bộ nhớ không phải là tài nguyên mà nó đại diện

Runtime có thể tự quản lý vòng đời của object trong heap: cấp phát vùng nhớ, theo dõi tham chiếu, thu hồi vùng nhớ không còn được sử dụng hoặc chuyển object qua các vùng lưu trữ khác. Nhưng một object có thể chỉ là **đại diện** cho tài nguyên nằm ngoài heap, chẳng hạn file đang mở, socket, kết nối database, GPU buffer, memory mapping hoặc handle do hệ điều hành cấp.

Khi object wrapper không còn được tham chiếu, runtime có thể thu hồi bộ nhớ của wrapper. Điều đó không nhất thiết đóng file, giải phóng GPU allocation, trả connection về pool hoặc unmap vùng nhớ. Bộ nhớ và tài nguyên bên ngoài có vòng đời, cơ chế sở hữu và quy tắc giải phóng riêng.

Đây là ranh giới quan trọng trong mọi runtime phần mềm, độc lập với ngôn ngữ lập trình:

- **Managed memory:** vùng nhớ mà runtime quản lý allocation/lifetime theo mô hình của nó.
- **External resource:** tài nguyên được quản lý bởi OS, thiết bị, thư viện native hoặc dịch vụ bên ngoài.
- **Wrapper/handle object:** object trong managed memory đại diện hoặc giữ quyền truy cập tới external resource.
- **Deterministic release:** giải phóng tài nguyên tại thời điểm được chương trình chủ động xác định.

Bài học thuộc chương **Máy ảo** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, không gắn với một ngôn ngữ cụ thể. Nội dung tập trung vào cách phối hợp vòng đời object với vòng đời tài nguyên bên ngoài, vì sao garbage collection không thay thế việc đóng tài nguyên, và cách thiết kế ownership an toàn.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Managed memory** | Bộ nhớ được runtime theo dõi và quản lý vòng đời |
| **Native/unmanaged memory** | Bộ nhớ được cấp phát ngoài cơ chế quản lý heap thông thường của runtime |
| **External resource** | Tài nguyên nằm ngoài managed heap, có cơ chế quản lý riêng |
| **Handle** | Định danh/đại diện dùng để thao tác với tài nguyên |
| **Wrapper** | Object bao quanh handle hoặc tài nguyên native |
| **Dispose/close/release** | Thao tác kết thúc sử dụng và trả tài nguyên |
| **Finalizer** | Cơ chế cleanup được runtime gọi khi object đạt điều kiện finalization |
| **Ownership** | Trách nhiệm quyết định lifetime và giải phóng tài nguyên |
| **Borrowed reference** | Quyền sử dụng tài nguyên mà không sở hữu trách nhiệm giải phóng |
| **Reference counting** | Theo dõi số chủ thể đang giữ quyền tham chiếu/sở hữu |
| **Lease** | Quyền sử dụng tài nguyên trong một khoảng thời gian hoặc tới một điều kiện hết hạn |
| **Resource leak** | Tài nguyên không còn cần thiết nhưng chưa được trả lại |

## 2. Managed memory và external resource khác nhau ở đâu?

### 2.1. Managed memory

Managed memory thường là vùng nhớ mà runtime có thể:

- Cấp phát object và quản lý heap.
- Theo dõi reference hoặc metadata về object.
- Thu hồi object không còn reachable theo chính sách runtime.
- Di chuyển object khi compact heap nếu GC/runtime hỗ trợ.
- Áp dụng giới hạn heap hoặc memory budget.
- Cung cấp thông tin về memory usage cho profiler/diagnostics.

Runtime biết những object nào còn được tham chiếu theo mô hình quản lý của nó. Nhưng runtime không tự động biết mọi tác động bên ngoài mà object đã tạo ra.

### 2.2. External resource

External resource có thể là:

- File descriptor hoặc file handle.
- Socket, connection hoặc pipe.
- Database connection, transaction hoặc cursor.
- GPU memory, command queue hoặc device context.
- Native heap allocation.
- Memory-mapped file hoặc shared-memory segment.
- Lock, semaphore, event handle hoặc kernel object.
- Process, thread hoặc child process.
- Subscription tới một service/event source.
- Tài nguyên cloud như reservation, lease hoặc remote session.

Các tài nguyên này thường bị giới hạn bởi OS, driver, server, quota hoặc thiết bị. Chúng có thể cần được giải phóng ngay cả khi wrapper object vẫn còn tồn tại.

### 2.3. Bảng so sánh

| Thuộc tính | Managed memory | External resource |
|---|---|---|
| Đơn vị quản lý | Object/heap allocation | Handle, allocation native, session hoặc resource ID |
| Cơ chế thu hồi | GC, reference tracking hoặc runtime allocator | Close, release, unmap, free, disconnect hoặc API chuyên dụng |
| Thời điểm thu hồi | Có thể không xác định trước nếu dùng GC | Nên được xác định rõ theo ownership/lifecycle |
| Giới hạn | Heap/runtime memory budget | OS limit, device memory, connection quota, server quota |
| Di chuyển/compact | Có thể xảy ra trong managed heap | Thường không thể tùy tiện di chuyển tài nguyên bên ngoài |
| Sau khi wrapper mất reference | Wrapper có thể được thu hồi | Resource có thể vẫn tồn tại nếu chưa release |
| Hậu quả leak | Heap tăng, GC pressure | Hết handle, connection, device memory hoặc quota |

Một ứng dụng có thể dùng ít managed memory nhưng vẫn cạn file descriptor hoặc connection. Ngược lại, wrapper object có thể còn sống trong heap nhưng external resource đã bị đóng bởi một thành phần khác.

## 3. Wrapper object chỉ là đại diện cho tài nguyên

Một wrapper có thể chứa handle:

~~~text
class FileWrapper:
    managed_fields:
        path
        metadata
        closed_flag

    external_state:
        operating_system_file_handle
~~~

Object `FileWrapper` nằm trong managed heap. File handle được OS quản lý. Khi wrapper được thu hồi, heap memory của wrapper có thể được tái sử dụng; handle vẫn cần được đóng theo API file.

~~~mermaid
flowchart TD
    A["Managed heap"] --> B["FileWrapper object"]
    B --> C["Handle value / native pointer"]
    C --> D["Operating system"]
    D --> E["Open file / kernel resource"]
    B -. "GC quản lý object" .-> A
    D -. "close/release quản lý handle" .-> E
~~~

Ranh giới này xuất hiện trong mọi runtime có wrapper cho tài nguyên OS/native, kể cả runtime có GC, reference counting hoặc cơ chế quản lý object khác.

## 4. Vì sao garbage collection không thay thế close/release?

### 4.1. GC quan tâm tới khả năng truy cập object

Garbage collector thường xác định object có còn reachable từ root hay không. Nếu wrapper không còn reachable, runtime có thể thu hồi memory của wrapper. GC không nhất thiết theo dõi chính xác lúc nào file, socket hoặc connection không còn cần thiết về mặt nghiệp vụ.

Ví dụ:

~~~text
file = open_file("report.bin")
read_some_data(file)
file = null
// Wrapper có thể trở thành unreachable.
// Thời điểm GC chạy không được bảo đảm ngay tại đây.
~~~

Nếu không có cleanup tường minh, file handle có thể tiếp tục mở trong một khoảng thời gian không xác định. Khi nhiều file như vậy tích lũy, process có thể chạm giới hạn descriptor dù heap vẫn còn nhiều bộ nhớ.

### 4.2. GC chạy theo nhu cầu memory, không theo quota mọi tài nguyên

GC thường được kích hoạt bởi heap allocation pressure hoặc chính sách runtime. Một chương trình có thể mở hàng nghìn socket trong khi wrapper object rất nhỏ. Heap chưa đủ áp lực để GC chạy, nhưng socket quota đã gần cạn.

### 4.3. Finalizer không phải thời điểm cleanup xác định

Finalizer hoặc cleanup hook do GC kích hoạt có thể được gọi muộn, theo thứ tự không dự đoán được hoặc không chạy trong một số tình huống kết thúc process/crash. Nó phù hợp làm lớp dự phòng cho một số tài nguyên, không phải cơ chế chính để bảo đảm release đúng hạn.

### 4.4. Cleanup có thể cần thread/context phù hợp

Một số tài nguyên cần đóng trên thread sở hữu, event loop hoặc device context cụ thể. Finalizer chạy trên context do runtime quản lý có thể không đáp ứng điều kiện đó. Việc release cũng có thể block, gọi callback hoặc phát sinh lỗi mà không phù hợp trong finalizer.

### 4.5. GC và finalization có thể làm tăng độ trễ

Finalizer queue hoặc cleanup workload có thể tồn đọng. Nếu mỗi object finalizable giữ external resource, resource có thể tiếp tục bị giữ trong khi finalization chờ xử lý. Điều này tạo áp lực tài nguyên độc lập với heap usage.

## 5. Deterministic release: giải phóng khi biết đã dùng xong

### 5.1. Explicit close/dispose/release

Một API tài nguyên nên cung cấp thao tác kết thúc rõ ràng:

~~~text
resource = acquire_resource()
try:
    use(resource)
finally:
    release(resource)
~~~

Đây là giả mã tổng quát. Runtime/ngôn ngữ có thể cung cấp `close`, `dispose`, `release`, scope guard, `defer`, `finally` hoặc cơ chế tương đương.

Điều quan trọng là release được thực hiện trên mọi đường ra: thành công, lỗi, timeout và cancellation.

### 5.2. Scope-based cleanup

Một số môi trường hỗ trợ gắn lifetime tài nguyên với lexical scope hoặc block. Khi rời scope, cleanup được thực hiện theo contract, kể cả khi control flow rời block do lỗi. Cách này giúp giới hạn khoảng thời gian resource được giữ.

~~~text
with open_resource() as resource:
    use(resource)
// Scope exits: resource is released
~~~

Đây là mô hình minh họa; không phải mọi API hay runtime đều có cú pháp `with`.

### 5.3. Cleanup phải được thực hiện đúng một lần

Gọi release hai lần có thể gây double-close, double-free hoặc trả một connection về pool hai lần. Không release lần nào gây leak. Wrapper nên có state rõ ràng như `OPEN`, `CLOSING`, `CLOSED`, và thao tác close phải có semantics idempotent nếu API hỗ trợ.

### 5.4. Close có thể thất bại

Một số API phát hiện lỗi trễ khi flush/close. Chương trình cần quyết định:

- Có thể retry close không?
- Resource đã đóng một phần hay chưa?
- Lỗi close có ảnh hưởng dữ liệu đã ghi không?
- Ai chịu trách nhiệm ghi log/đưa ra kết quả lỗi?

Không nên bỏ qua lỗi cleanup nếu nó có thể làm mất dữ liệu hoặc che giấu trạng thái không nhất quán.

## 6. Ownership: ai chịu trách nhiệm giải phóng?

Mỗi resource cần có quy tắc ownership rõ ràng. Một số mô hình thường gặp:

### 6.1. Owned resource

Thành phần tạo hoặc nhận ownership chịu trách nhiệm release. Caller có thể dùng resource nhưng không được tự ý giải phóng nếu ownership chưa chuyển.

### 6.2. Borrowed resource

Thành phần chỉ mượn quyền sử dụng trong một khoảng thời gian. Nó không được đóng hoặc giải phóng resource thuộc caller. Borrowed handle không được giữ lại quá lifetime đã thỏa thuận.

### 6.3. Shared ownership

Nhiều thành phần cùng giữ quyền sử dụng. Resource chỉ được release khi không còn owner hợp lệ theo policy, thường thông qua reference counting, shared handle hoặc một manager trung tâm.

### 6.4. Ownership transfer

Một API có thể chuyển ownership cho caller hoặc subsystem khác. Sau khi chuyển, bên cũ không được tiếp tục release hoặc sử dụng như owner, trừ khi contract cho phép.

| Mô hình | Ai được sử dụng? | Ai release? | Rủi ro chính |
|---|---|---|---|
| **Owned** | Owner và borrower hợp lệ | Owner | Leak nếu owner quên release |
| **Borrowed** | Bên mượn trong lifetime quy định | Owner gốc | Use-after-close nếu borrower giữ quá lâu |
| **Shared** | Nhiều owner | Khi ownership cuối cùng kết thúc | Race và chu kỳ reference |
| **Transferred** | Bên nhận sau chuyển giao | Bên nhận | Double release nếu bên giao vẫn giữ quyền |

## 7. Reference counting, lease và resource manager

### 7.1. Reference counting

Reference counting theo dõi số chủ thể giữ tham chiếu. Khi count về 0, resource có thể được release. Cơ chế này giúp thời điểm cleanup dễ xác định hơn GC tracing trong một số trường hợp, nhưng có chi phí cập nhật count và vấn đề chu kỳ tham chiếu.

Reference count của wrapper object cũng không tự động bằng số owner của external resource. Hai khái niệm cần được liên kết bằng contract rõ ràng.

### 7.2. Lease

Lease cấp quyền sử dụng resource trong một khoảng thời gian hoặc tới khi hết hạn/renewal. Ví dụ, một distributed lock hoặc cloud reservation có thể tự hết hạn nếu owner không gia hạn.

Lease giúp tránh giữ tài nguyên vô hạn khi process crash, nhưng tạo yêu cầu xử lý expiration, clock/timeout, fencing token và stale owner. Một process bị pause lâu có thể tưởng lease vẫn còn trong khi resource đã được cấp cho owner khác.

### 7.3. Resource manager/pool

Một manager có thể sở hữu resource thật và cấp lease/borrowed handle cho caller:

~~~text
ConnectionPool owns connections
    |
    +-- acquire() -> borrowed connection lease
    |
    +-- caller uses connection
    |
    +-- return/dispose lease -> pool regains connection
~~~

Caller không đóng socket vật lý của pool; caller trả lease để pool tái sử dụng hoặc loại bỏ connection nếu nó hỏng.

## 8. Các loại external resource phổ biến

| Resource | Thao tác kết thúc thường gặp | Điều cần chú ý |
|---|---|---|
| File handle | Close | Buffered write, flush error, descriptor limit |
| Socket | Shutdown/close | In-flight data, half-close, peer notification |
| Database connection | Return to pool/close | Transaction/cursor còn mở, connection state |
| Database transaction | Commit/rollback | Không giữ transaction lâu, xử lý kết quả không chắc chắn |
| Cursor/result set | Close/dispose | Có thể giữ server-side memory hoặc connection |
| GPU buffer/context | Release/free/destroy | Device synchronization và context/thread affinity |
| Native allocation | Free theo allocator tương ứng | Không trộn allocator giữa module |
| Memory mapping | Unmap | Pointer/view không còn hợp lệ sau unmap |
| Lock/semaphore | Unlock/release | Phải release đúng owner và đúng số lần |
| Child process | Wait/terminate/close handle | Tránh zombie process hoặc process chạy mồ côi |
| Event subscription | Unsubscribe/dispose token | Pending callback và handler lifetime |
| Remote lease/session | Release/renew/expire | Network failure và expiration semantics |

## 9. Memory leak và resource leak là hai vấn đề khác nhau

### 9.1. Memory leak

Memory leak xảy ra khi vùng nhớ không còn cần thiết nhưng vẫn reachable hoặc allocator không thể tái sử dụng. Trong runtime có GC, object bị giữ bởi reference ngoài ý muốn vẫn không được thu hồi.

### 9.2. Resource leak

Resource leak xảy ra khi tài nguyên bên ngoài vẫn được giữ sau khi chương trình không còn cần dùng. Wrapper object có thể vẫn sống hoặc đã mất reference; cả hai trường hợp đều có thể xảy ra.

### 9.3. Bốn trạng thái có thể gặp

| Wrapper object | External resource | Diễn giải |
|---|---|---|
| Còn sống | Còn mở | Trạng thái bình thường khi đang sử dụng |
| Còn sống | Đã đóng | Wrapper stale/invalid; cần state check hoặc ownership protocol |
| Không còn reachable | Còn mở | Resource leak tiềm ẩn chờ finalizer hoặc bị rò rỉ |
| Không còn reachable | Đã release | Trạng thái kết thúc mong muốn |

### 9.4. Resource leak có thể xảy ra dù memory ổn định

Một process có thể giữ số lượng object ổn định nhưng tăng dần open socket, database cursor hoặc GPU allocation. Heap profiler không nhất thiết phát hiện vấn đề này. Cần theo dõi metric riêng cho từng loại resource.

## 10. Giới hạn tài nguyên và exhaustion

External resources thường có quota hữu hạn:

- Số file descriptor/handle trên mỗi process.
- Số socket và connection.
- Số connection database trên server/pool.
- GPU memory và số context.
- Kernel memory, pinned pages và locked memory.
- Số process/thread hoặc kernel object.
- Số subscription, lease hoặc session remote.

Khi resource leak tích lũy, hệ thống có thể gặp:

- `EMFILE`/handle limit hoặc lỗi tương đương.
- Không tạo được socket/connection mới.
- Database từ chối kết nối.
- GPU allocation thất bại.
- Không tạo được thread/process.
- Latency tăng do pool cạn và caller phải chờ.

Không nên chỉ tăng quota để che leak. Cần đo acquisition/release, lifetime, peak concurrency và xác định resource có được trả đúng lúc hay không.

## 11. Pooling và backpressure

Pool tái sử dụng resource đắt đỏ như database connection, thread, GPU context hoặc network connection. Pool thường có:

- Capacity tối đa.
- Acquire timeout.
- Idle timeout và lifetime.
- Validation/health check.
- Chính sách loại bỏ resource hỏng.
- Metrics về active/idle/waiting.

### 11.1. Pool không loại bỏ trách nhiệm release

Caller vẫn phải trả lease/connection về pool. Nếu quên trả, pool cạn dù các connection vẫn hoạt động. Đây là resource leak ở tầng pool.

### 11.2. Pool quá lớn cũng nguy hiểm

Một pool lớn có thể làm database hoặc service downstream quá tải. Capacity nên dựa trên giới hạn thực của dependency, số worker và latency, không chỉ dựa vào số thread của ứng dụng.

### 11.3. Backpressure khi pool cạn

Khi không còn resource, hệ thống có thể:

- Chờ tới acquire deadline.
- Từ chối request mới.
- Giảm concurrency upstream.
- Dùng queue bounded.
- Ưu tiên workload quan trọng.

Tạo resource mới vô hạn khi pool cạn có thể biến một bottleneck thành exhaustion ở tầng thấp hơn.

## 12. External memory và native allocation

Managed heap không phải toàn bộ memory mà process tiêu thụ. Một ứng dụng có thể dùng native allocation qua thư viện, GPU memory, memory mapping, shared memory hoặc direct buffer.

### 12.1. Native allocation

Thư viện native có thể cấp phát memory ngoài managed heap. Runtime có thể chỉ giữ một wrapper nhỏ chứa pointer. GC nhìn thấy wrapper nhưng không nhất thiết nhìn thấy toàn bộ native allocation mà pointer đại diện.

Nếu wrapper bị thu hồi mà native memory chưa được free, memory leak xảy ra ngoài heap. Nếu native memory được free trong khi wrapper/view vẫn được dùng, có thể xảy ra use-after-free.

### 12.2. External memory accounting

Một số runtime cho phép báo cho GC biết wrapper đang giữ lượng external memory đáng kể, để GC tính tới áp lực tổng thể. Cơ chế cụ thể phụ thuộc runtime. Việc báo accounting không thay thế release tường minh; nó chỉ giúp runtime hiểu gần đúng memory pressure.

### 12.3. Direct/off-heap buffer

Direct buffer có thể giảm một số lần copy giữa managed memory và native I/O buffer. Nhưng allocation và lifetime của nó có thể nằm ngoài heap thông thường. Cần theo dõi cả heap usage lẫn native/off-heap usage, và biết khi nào buffer được giải phóng.

## 13. Pinning, zero-copy và memory mapping

### 13.1. Pinning

Pinning giữ một vùng managed memory tại địa chỉ ổn định để native code hoặc thiết bị có thể truy cập. Điều này có thể cần cho DMA, FFI hoặc I/O API yêu cầu pointer ổn định.

Pinning quá lâu có thể cản trở GC compact/move object, làm tăng fragmentation hoặc giảm hiệu quả quản lý heap. Cần giới hạn thời gian pin và vùng nhớ được pin.

### 13.2. Zero-copy

Zero-copy cố gắng giảm số lần sao chép dữ liệu giữa user space, kernel, device hoặc process. Nó có thể cải thiện throughput và CPU usage, nhưng thường làm ownership/lifetime phức tạp hơn:

- Buffer phải còn hợp lệ khi I/O đang diễn ra.
- Không được tái sử dụng hoặc sửa buffer trước completion nếu API cấm.
- Resource có thể bị giữ lâu hơn vì downstream chưa hoàn tất.
- Cancellation cần xác định ai chịu trách nhiệm release.

### 13.3. Memory mapping

Memory-mapped file ánh xạ vùng file vào address space. Pointer/view tới vùng mapping chỉ hợp lệ trong lifetime mapping. Khi unmap hoặc đóng resource theo semantics nền tảng, mọi access tiếp theo qua view có thể lỗi hoặc không còn hợp lệ.

File mapping cũng có thể giữ file handle, mapping object hoặc page cache resources. Cần release view và mapping theo đúng thứ tự API yêu cầu.

## 14. FFI và allocator boundary

Khi managed runtime gọi thư viện native, hai bên phải thống nhất:

- Ai cấp phát memory?
- Ai giải phóng?
- Allocator nào được dùng?
- Pointer hợp lệ trong bao lâu?
- Buffer có được giữ lại sau khi hàm trả về không?
- Callback có thể chạy sau khi caller đã kết thúc không?
- Exception/error được chuyển qua boundary thế nào?
- Resource native có cần thread/context cụ thể để release không?

### 14.1. Không free bằng allocator khác

Memory được cấp phát bởi allocator A không nên được giải phóng bởi allocator B trừ khi contract cho phép. Hai runtime có thể dùng heap, metadata và quy tắc alignment khác nhau.

### 14.2. API create/destroy theo cùng module

Một pattern an toàn là module tạo object cung cấp luôn hàm destroy:

~~~text
handle = native_create(options)
if handle is valid:
    native_use(handle)
    native_destroy(handle)
~~~

Caller không tự giải phóng pointer bằng allocator riêng. Module sở hữu allocation thực hiện cleanup theo đúng cách nó đã tạo.

### 14.3. Callback lifetime

Nếu native library giữ callback pointer và context sau khi hàm đăng ký trả về, managed object giữ context phải sống tới lúc unregister/completion. Unsubscribe không nhất thiết hủy callback đang chạy hoặc callback đã được queue; cần contract rõ.

## 15. Concurrency và race khi đóng tài nguyên

Một resource có thể được nhiều task/thread sử dụng. Nếu một thread close trong khi thread khác đang I/O, có thể xảy ra:

- Operation đang chạy thất bại vì handle đã đóng.
- Handle bị tái sử dụng cho resource khác và stale code thao tác nhầm.
- Buffer bị giải phóng khi I/O chưa hoàn tất.
- Hai thread cùng close/release.
- Lock hoặc permit bị release hai lần.

### 15.1. State machine cho resource

Một wrapper có thể quản lý trạng thái:

~~~text
OPEN
  |
  v
CLOSING
  |
  +--> wait/cancel in-flight operations
  |
  v
CLOSED
~~~

Không nên cho operation mới bắt đầu khi resource đã chuyển sang CLOSING. Cần synchronization để state transition và kiểm tra handle diễn ra nhất quán.

### 15.2. In-flight operation

Close có thể:

- Chờ mọi operation đang chạy hoàn tất.
- Yêu cầu cancellation rồi chờ completion.
- Đóng ngay và để operation nhận lỗi.
- Chuyển ownership sang một task quản lý shutdown.

Lựa chọn phụ thuộc API và yêu cầu latency. Điều quan trọng là không giải phóng buffer/context trong khi native/OS vẫn có thể truy cập.

### 15.3. Idempotent release

Nếu nhiều đường code có thể cùng yêu cầu close, wrapper nên bảo đảm chỉ một đường thực hiện release thật. Các đường còn lại nhận trạng thái đã đóng hoặc kết quả phù hợp, tránh double-free/double-close.

## 16. Async I/O và lifetime của buffer/resource

Với asynchronous I/O, hàm submit có thể trả về trước khi OS/device hoàn tất. Resource và buffer phải còn hợp lệ trong suốt thời gian operation in-flight.

~~~text
buffer = allocate_buffer()
operation = submit_async_read(handle, buffer)

// Không được tự ý free/reuse buffer ở đây
await operation

process_result(buffer)
release_buffer(buffer)
~~~

Đây là giả mã. Một API có thể copy dữ liệu khi submit, API khác giữ pointer cho tới completion. Cần đọc contract để biết ownership/lifetime.

### 16.1. Cancellation không tự giải phóng mọi thứ

Hủy task đang chờ không nhất thiết hủy I/O ở kernel hoặc thiết bị. Operation có thể vẫn hoàn tất và ghi vào buffer. Caller cần chờ cancellation/completion theo API trước khi release buffer.

### 16.2. Completion và release

Một completion event thường là mốc an toàn để tái sử dụng hoặc giải phóng một số buffer. Tuy nhiên, handle chính có thể còn sống cho operation khác. Phải phân biệt lifetime của operation, buffer, handle và wrapper.

## 17. Process exit và crash

Khi process kết thúc bình thường, OS thường thu hồi nhiều tài nguyên process-scoped như file descriptor, address space và một số kernel object. Nhưng điều đó không có nghĩa mọi external effect được hoàn tác:

- Transaction đã commit vẫn tồn tại.
- Request đã gửi tới server có thể vẫn được xử lý.
- Remote lease có thể còn hiệu lực tới khi expire.
- Child process có thể tiếp tục chạy nếu không được quản lý.
- GPU/device work có thể có semantics riêng.
- File data chưa flush/sync có thể chưa đạt durability yêu cầu.

Crash hoặc kill đột ngột có thể bỏ qua cleanup code, finalizer và shutdown handler. Hệ thống cần dựa vào OS reclamation, timeout/lease ở phía remote, transaction recovery và startup cleanup thay vì chỉ trông chờ destructor.

### 17.1. Cleanup lúc shutdown là best effort

Shutdown handler giúp đóng connection, flush log và trả resource khi có thời gian. Nhưng nó không chạy được trong mọi failure mode, chẳng hạn mất điện, kernel panic hoặc kill không cho cleanup. Resource bên ngoài cần có timeout, lease expiry hoặc recovery protocol.

### 17.2. Startup reconciliation

Ứng dụng có thể kiểm tra và dọn resource mồ côi khi khởi động lại, ví dụ temp file cũ, stale lock, session hết hạn hoặc job chưa hoàn tất. Việc dọn cần xác minh ownership/version để không xóa nhầm resource của instance khác còn hoạt động.

## 18. Thiết kế API resource-safe

Một API tốt nên công bố rõ:

1. Ai tạo resource và ai sở hữu sau khi hàm trả về?
2. Return value là owned hay borrowed?
3. Ai gọi close/destroy/release?
4. Release có idempotent không?
5. Resource có thể dùng đồng thời không?
6. Có thread affinity hoặc execution context requirement không?
7. Operation bất đồng bộ giữ buffer/handle tới completion nào?
8. Close chờ, cancel hay abort in-flight work?
9. Error khi close được trả ở đâu?
10. Resource có thể được trả về pool thay vì đóng thật không?
11. Có quota, timeout hoặc lease expiry không?
12. Wrapper có finalizer dự phòng không và nó bảo đảm điều gì?

### 18.1. Tách ownership khỏi access

Một thành phần có thể được phép đọc/ghi resource mà không có quyền đóng nó. API nên biểu diễn rõ borrowed view hoặc capability thay vì đưa một handle không phân biệt ownership cho mọi caller.

### 18.2. Opaque handle

Opaque handle giữ chi tiết native bên trong module sở hữu. Caller chỉ dùng API được công bố, không đọc layout hoặc tự giải phóng memory. Cách này giúp thay đổi implementation và allocator mà ít ảnh hưởng consumer.

### 18.3. Scope ngắn, lifetime rõ

Giữ resource trong phạm vi nhỏ nhất có thể. Không giữ connection, cursor, lock hoặc pin qua những đoạn code không cần thiết. Lifetime ngắn giúp giảm peak usage và đơn giản hóa cleanup.

## 19. Quan sát và chẩn đoán external resource

Heap size không đủ để chẩn đoán resource usage. Cần theo dõi riêng:

| Chỉ số | Ý nghĩa |
|---|---|
| **Open file handles** | Số file/descriptor đang mở |
| **Active/idle connections** | Kết nối đang dùng và đang nằm trong pool |
| **Pool waiters / acquire latency** | Số caller chờ và thời gian chờ resource |
| **Native/off-heap memory** | Bộ nhớ ngoài managed heap |
| **GPU memory/context count** | Bộ nhớ và context thiết bị |
| **Pinned memory** | Vùng memory đang bị pin |
| **Active mappings** | Số vùng memory mapping |
| **In-flight I/O** | Operation chưa hoàn tất và buffer đang được giữ |
| **Resource lifetime** | Thời gian từ acquire tới release |
| **Acquire/release balance** | Chênh lệch số lần tạo và trả resource |
| **Cleanup failures** | Số lỗi khi close/free/unmap |

### 19.1. Một số dấu hiệu

- Heap ổn định nhưng open handle tăng: nghi resource leak.
- GC chạy nhiều nhưng connection pool vẫn cạn: wrapper được thu hồi không đồng nghĩa lease được trả.
- Native memory tăng trong khi managed heap thấp: kiểm tra native allocation/direct buffer/GPU.
- Process close rồi nhưng remote session còn sống: kiểm tra lease/timeout và protocol shutdown.
- Async I/O crash ngẫu nhiên: kiểm tra buffer lifetime và cancellation race.
- Handle stale hoặc double-close: kiểm tra ownership transfer và concurrent release.

### 19.2. Resource ledger

Với resource quan trọng, có thể ghi nhận:

~~~text
resource_id
resource_type
owner/component
acquired_at
last_used_at
released_at
close_result
correlation_id
~~~

Không log secret hoặc raw credential. Ledger giúp tìm resource giữ quá lâu, owner không rõ hoặc acquire/release không cân bằng.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “GC thu hồi wrapper thì file/socket tự đóng ngay.” | Managed object và OS resource có lifetime riêng; cần close/release tường minh. |
| “Finalizer bảo đảm cleanup đúng lúc.” | Finalization có thể trễ, không xác định hoặc không chạy trong một số failure mode. |
| “Heap thấp nghĩa process không thiếu memory/resource.” | Native memory, handle, GPU và connection có giới hạn riêng. |
| “Borrowed handle có thể được close khi dùng xong.” | Chỉ owner mới có quyền release theo ownership contract. |
| “Reference count của object là reference count của resource.” | Hai cơ chế chỉ tương ứng nếu wrapper/API thiết kế như vậy. |
| “Close hai lần luôn an toàn.” | Có API idempotent, có API gây lỗi hoặc double-free; phải theo contract. |
| “Hủy async task nghĩa I/O đã dừng.” | I/O có thể vẫn in-flight và còn truy cập buffer. |
| “Process exit hoàn tác mọi external effect.” | Remote request, committed transaction và lease có thể vẫn tồn tại. |
| “Pool quản lý resource nên caller không cần release.” | Caller phải trả lease/connection về pool. |
| “Tăng pool size luôn giải quyết cạn connection.” | Pool lớn có thể làm dependency quá tải; cần tìm leak và giới hạn hợp lý. |
| “Zero-copy làm lifetime đơn giản hơn.” | Buffer thường phải sống lâu hơn và có quy tắc ownership chặt hơn. |
| “Unmap chỉ giải phóng wrapper.” | Unmap kết thúc mapping; view/pointer liên quan không còn hợp lệ. |
| “Allocator nào cũng có thể free pointer.” | Allocation phải được giải phóng theo allocator/module contract tương ứng. |
| “Shutdown handler luôn chạy.” | Crash, power loss hoặc forced termination có thể bỏ qua cleanup code. |

## 21. Cách tư duy về managed memory và external resource

~~~text
             PROGRAM USES RESOURCE
                      |
              ACQUIRE EXTERNAL RESOURCE
                      |
             CREATE MANAGED WRAPPER
                      |
              USE THROUGH HANDLE
                      |
             +--------+---------+
             |                  |
        OBJECT LIFETIME     RESOURCE LIFETIME
             |                  |
       GC / RUNTIME         CLOSE / RELEASE
       MEMORY RECLAIM       OS / DEVICE / SERVICE
             |                  |
             +--------+---------+
                      |
              VERIFY CLEANUP RESULT
                      |
             RESOURCE AVAILABLE AGAIN
~~~

Managed memory và external resource là hai lớp lifetime khác nhau. Runtime có thể thu hồi wrapper object theo khả năng reachability, nhưng file handle, socket, native allocation, GPU buffer hoặc remote lease cần được release theo contract riêng. GC/finalizer chỉ có thể đóng vai trò dự phòng; ownership và deterministic cleanup mới là cơ chế chính để kiểm soát tài nguyên.

Khi thiết kế một runtime hoặc ứng dụng, hãy xác định **resource nằm ở đâu, wrapper có sở hữu hay chỉ mượn, ai được phép release, operation bất đồng bộ giữ buffer tới khi nào, close có thể lỗi hoặc chạy đồng thời không, quota nằm ở tầng nào và điều gì xảy ra nếu process crash**. Làm rõ ranh giới này giúp tránh resource leak, use-after-close, double-free và exhaustion trong mọi loại runtime phần mềm, độc lập với một ngôn ngữ lập trình cụ thể.
