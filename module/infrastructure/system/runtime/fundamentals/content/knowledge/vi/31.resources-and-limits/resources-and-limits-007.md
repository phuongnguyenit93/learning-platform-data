# Rò rỉ handle, luồng hoặc kết nối dù bộ nhớ vẫn còn đủ

## 1. Vì sao chương trình vẫn có thể hết tài nguyên khi RAM còn trống?

Một process có thể còn nhiều bộ nhớ khả dụng nhưng vẫn không mở được file, tạo được thread hoặc lấy được database connection. Nguyên nhân là bộ nhớ và các tài nguyên vận hành khác có quota, giới hạn và vòng đời riêng. Runtime có thể thu hồi object trong heap nhưng không tự động trả mọi file handle, socket, thread, connection, lock hoặc session mà chương trình đã tạo.

**Resource leak (rò rỉ tài nguyên)** xảy ra khi một thành phần tiếp tục giữ tài nguyên sau khi không còn cần dùng, hoặc không trả tài nguyên về owner/pool theo contract. Tài nguyên bị giữ có thể không chiếm nhiều RAM, nhưng số lượng hữu hạn của nó giảm dần cho tới khi một thao tác mới thất bại.

Ví dụ:

- Mỗi request mở một file nhưng một nhánh lỗi quên đóng file handle.
- Một task tạo thread mới nhưng không bao giờ kết thúc hoặc không được quản lý.
- Caller lấy connection từ pool rồi quên trả lại sau timeout.
- Socket được tạo cho request đã hủy nhưng operation nền vẫn giữ nó.
- Child process kết thúc nhưng parent không thu thập trạng thái theo yêu cầu của hệ điều hành.

Bài học thuộc chương **Tài nguyên và giới hạn** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình. Trọng tâm là phân biệt memory leak với resource leak, hiểu giới hạn handle/thread/connection và thiết kế vòng đời tài nguyên có thể kiểm soát.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Resource** | Tài nguyên hữu hạn mà process hoặc dịch vụ sử dụng |
| **Handle / descriptor** | Định danh dùng để truy cập một tài nguyên do OS hoặc runtime quản lý |
| **Resource leak** | Tài nguyên không còn cần thiết nhưng vẫn bị giữ hoặc chưa được trả |
| **Memory leak** | Bộ nhớ không còn cần thiết nhưng không được thu hồi/tái sử dụng |
| **Thread leak** | Thread được tạo nhưng không kết thúc hoặc không được quản lý đúng |
| **Connection leak** | Kết nối được lấy/mở nhưng không được đóng hoặc trả về pool |
| **Quota / limit** | Giới hạn số lượng hoặc dung lượng tài nguyên |
| **Ownership** | Trách nhiệm quản lý lifetime và giải phóng tài nguyên |
| **Pool** | Bộ quản lý tái sử dụng một tập tài nguyên có giới hạn |
| **Backpressure** | Cơ chế làm chậm/từ chối producer khi consumer hoặc tài nguyên không theo kịp |

## 2. Memory leak và resource leak là hai vấn đề khác nhau

### 2.1. Memory leak

Memory leak xảy ra khi bộ nhớ đã không còn cần thiết nhưng vẫn bị giữ, hoặc allocator không thể tái sử dụng vùng nhớ. Trong runtime có garbage collection, object có thể tiếp tục reachable do reference ngoài ý muốn; trong runtime quản lý thủ công, code có thể quên free allocation.

Triệu chứng thường gặp:

- Heap hoặc native memory tăng theo thời gian.
- GC chạy thường xuyên hơn hoặc pause tăng.
- Working set/RSS tăng.
- Allocation thất bại hoặc process bị hệ điều hành kết thúc do memory pressure.

### 2.2. Resource leak

Resource leak liên quan tới tài nguyên ngoài heap hoặc quota riêng. Wrapper object có thể rất nhỏ, nhưng tài nguyên mà nó đại diện có thể khan hiếm.

Ví dụ, một object chỉ chứa một integer file descriptor nhưng mỗi descriptor giữ một open file description, kernel metadata và reference tới file/socket. Nếu chương trình tạo hàng nghìn descriptor mà không đóng, heap có thể gần như ổn định trong khi open-handle count tăng.

### 2.3. Có thể có leak này mà không có leak kia

| Memory | External resource | Diễn giải |
|---|---|---|
| Ổn định | Ổn định | Có thể là trạng thái bình thường |
| Tăng | Ổn định | Có thể là memory leak hoặc cache tăng |
| Ổn định | Tăng | Dấu hiệu resource leak điển hình |
| Tăng | Tăng | Có thể đồng thời leak object và tài nguyên |

Không nên kết luận process khỏe chỉ từ heap usage. Cần theo dõi cả resource count, quota, pool wait và thời gian giữ tài nguyên.

## 3. Những tài nguyên có thể bị rò rỉ

Một process hoặc service có thể sử dụng nhiều loại tài nguyên với giới hạn khác nhau:

| Nhóm | Ví dụ | Giới hạn có thể gặp |
|---|---|---|
| File/device handle | File, directory, device, pipe | Per-process handle/descriptor limit |
| Network | Socket, connection, listening endpoint | Socket/port/resource limit, backlog |
| Threading | OS thread, native thread, worker | Process/system thread limit, stack memory |
| Process | Child process, process handle | Process quota, zombie/reaping rules |
| Database | Connection, cursor, transaction | Pool capacity, server connection limit |
| Synchronization | Mutex, semaphore, event, lock | Kernel object hoặc application quota |
| Memory ngoài heap | Native allocation, mapping, pinned page | Address space, locked-memory hoặc device limit |
| Accelerator | GPU context, buffer, command queue | GPU memory/context quota |
| Messaging | Subscription, consumer, broker session | Broker quota, subscription limit |
| Remote service | Lease, reservation, API session | Service quota và expiration policy |

Một resource có thể được giới hạn ở nhiều tầng. Ví dụ socket có thể bị giới hạn bởi process descriptor quota, kernel socket memory, ephemeral port availability, NAT table hoặc quota của service ở đầu bên kia.

## 4. Handle và file descriptor

### 4.1. Handle là gì?

Handle là một định danh mà process dùng để yêu cầu OS hoặc runtime thao tác với tài nguyên. Trên Unix-like systems, file descriptor thường là một số nguyên nhỏ trong bảng descriptor của process. Trên Windows, handle là giá trị opaque do hệ điều hành quản lý. Các API khác có thể dùng object reference hoặc token riêng.

Handle không phải chính tài nguyên. Nó là capability/định danh truy cập tới tài nguyên và có lifetime riêng.

### 4.2. File handle không chỉ đại diện cho file trên đĩa

Descriptor/handle có thể đại diện cho:

- File thường hoặc directory.
- Socket và pipe.
- Device.
- Event, process hoặc một số kernel object.
- Anonymous pipe hoặc channel IPC.

Vì vậy leak handle có thể làm hỏng nhiều chức năng khác nhau, không chỉ thao tác file.

### 4.3. Descriptor có thể được nhân bản hoặc kế thừa

Một handle có thể được duplicate, inherit qua process hoặc được chia sẻ qua cơ chế IPC. Đóng một descriptor không nhất thiết đóng underlying resource nếu vẫn còn reference khác. Ngược lại, đóng một handle quá sớm có thể làm thành phần khác mất quyền truy cập nếu ownership không rõ.

### 4.4. Vì sao leak handle gây lỗi đột ngột?

Khi số handle đạt giới hạn, thao tác tạo file/socket/pipe hoặc resource mới có thể thất bại. Lỗi thường xuất hiện ở một nơi khác với nơi gây leak: một request không thể mở file log, health check không tạo được socket hoặc server không accept được kết nối mới.

## 5. Nguyên nhân thường gặp của handle leak

Các nguyên nhân phổ biến:

- Chỉ đóng handle trên đường thành công, quên đường exception/error.
- Return sớm trước lệnh close.
- Callback hoặc task giữ handle lâu hơn dự kiến.
- Duplicate/inherit handle mà không đóng bản sao.
- Mở file/socket trong vòng lặp nhưng không giới hạn số lượng.
- Hủy request nhưng không hủy hoặc chờ operation nền kết thúc.
- Đóng wrapper nhưng wrapper không thực sự sở hữu underlying handle.
- Error khi flush/close bị bỏ qua khiến cleanup không hoàn tất.

### 5.1. Ví dụ thiếu cleanup

~~~text
function process_request(path):
    handle = open_file(path)
    if not validate(path):
        return ERROR       // handle bị bỏ quên
    read_data(handle)
    close(handle)
~~~

Nếu validation thất bại, hàm rời đi mà không đóng handle.

### 5.2. Cleanup trên mọi đường ra

~~~text
function process_request(path):
    handle = open_file(path)
    try:
        if not validate(path):
            return ERROR
        read_data(handle)
        return SUCCESS
    finally:
        close(handle)
~~~

Đây là giả mã. Runtime/ngôn ngữ có thể cung cấp `finally`, scope guard, `defer`, RAII hoặc API tương đương. Mục tiêu là gắn cleanup với lifetime của scope để đường thành công và thất bại đều trả tài nguyên.

### 5.3. Không phải mọi close đều hoàn tất thành công

Một số API có thể báo lỗi khi close do dữ liệu buffered hoặc lỗi I/O được phát hiện muộn. Chương trình cần kiểm tra kết quả close khi tính đúng đắn dữ liệu phụ thuộc vào nó. Tuy nhiên, nếu close thất bại, không nên tự ý lặp lại một thao tác không idempotent khi contract không cho phép.

## 6. Thread leak: khi số luồng tăng mà không giảm

### 6.1. Thread tiêu thụ những gì?

OS thread thường cần:

- Kernel thread object và scheduler bookkeeping.
- Stack hoặc vùng địa chỉ dành cho stack.
- Thread-local storage và runtime metadata.
- Tài nguyên đồng bộ.
- CPU time khi được chạy và chi phí context switch.

Stack có thể được reserve lớn nhưng chỉ commit một phần; chi phí thực tế tùy OS/runtime. Dù RAM vẫn còn, giới hạn số thread, kernel resource hoặc scheduler overhead vẫn có thể đạt ngưỡng.

### 6.2. Thread leak khác task backlog

Một runtime có thể chạy nhiều task/fiber/coroutine trên một số lượng OS thread nhỏ. Task tăng không nhất thiết đồng nghĩa OS thread tăng. Cần phân biệt:

- **Thread leak:** OS/native thread tồn tại ngoài ý muốn hoặc không kết thúc.
- **Task leak:** task/coroutine không hoàn tất, bị giữ reference hoặc không được cancel.
- **Queue backlog:** công việc chờ xử lý tăng vì producer nhanh hơn consumer.
- **Blocked thread:** thread còn tồn tại nhưng chờ lock, I/O hoặc điều kiện khác.

Các tình trạng này có thể cùng xuất hiện nhưng cần chẩn đoán riêng.

### 6.3. Nguyên nhân thread leak

- Tạo một thread mới cho mỗi request nhưng không dừng đúng lúc.
- Worker chờ vô hạn trên queue hoặc condition không còn được signal.
- Thread bị block trên I/O không có timeout/cancellation.
- Thread pool tạo worker không giới hạn.
- Thread kết thúc nhưng runtime/native API yêu cầu join/reap mà caller không thực hiện.
- Callback giữ thread hoặc event loop bị mắc trong vòng lặp.

### 6.4. Join, detach và lifecycle

Một số OS/runtime yêu cầu thread đã kết thúc phải được join hoặc detach để thu hồi một phần bookkeeping. Quy tắc khác nhau theo API. Thread detach không có nghĩa thread tự kết thúc; nó chỉ thay đổi cách thu hồi trạng thái sau khi thread kết thúc. Cần xác định ai yêu cầu stop, ai chờ completion và ai sở hữu handle của thread.

## 7. Connection leak: kết nối được mở nhưng không được trả

### 7.1. Connection có thể giữ nhiều tài nguyên

Một connection database hoặc network có thể giữ:

- Socket và kernel buffer.
- Server-side session.
- Authentication/session state.
- Transaction hoặc cursor.
- Memory và worker ở server.
- Slot trong connection pool.

Một connection leak vì vậy có thể làm cạn tài nguyên ở cả client lẫn server.

### 7.2. Connection leak trong pool

Pool thường cấp một connection/lease cho caller. Khi caller dùng xong, nó phải trả connection về pool hoặc đóng theo contract. Nếu caller quên release, pool xem connection vẫn đang được mượn, dù code nghiệp vụ đã kết thúc.

~~~text
connection = pool.acquire()
execute_query(connection)
// Quên pool.release(connection)
~~~

Sau một số request, pool không còn connection idle. Request mới phải chờ hoặc timeout, dù database và application process vẫn còn RAM.

### 7.3. Connection leak và connection không khỏe

Không phải connection nào không được trả cũng là leak. Connection có thể đang thực hiện query lâu, chờ transaction, bị network partition hoặc được pool giữ idle có chủ đích. Cần phân biệt:

- Active connection đang phục vụ request.
- Borrowed connection chưa được trả.
- Idle connection thuộc pool.
- Stale/broken connection cần loại bỏ.
- Connection bị giữ bởi transaction/cursor chưa đóng.

### 7.4. Cursor và transaction cũng có lifetime riêng

Đóng connection mà không xử lý cursor/transaction có thể gây rollback, lỗi hoặc giữ server-side resource tùy API. Nên đóng cursor/result set và commit/rollback transaction theo contract trước khi trả connection về pool.

## 8. Vì sao leak thường chỉ lộ ra dưới tải?

Một ứng dụng nhỏ hoặc chạy thử ít request có thể không bao giờ chạm quota. Khi tải tăng, mỗi request giữ một resource lâu hơn hoặc quên release một phần nhỏ; số lượng tích lũy dần cho tới giới hạn.

Ví dụ, nếu mỗi request rò rỉ một descriptor và xử lý 5 request/giây, sau 10 phút có thể tăng khoảng 3.000 descriptor. Heap của mỗi wrapper chỉ vài byte hoặc vài chục byte, nên memory chart gần như không đổi.

### 8.1. Leak tuyến tính

Nếu mỗi operation tạo \(a\) resource và chỉ release \(r\), mức tăng ròng là:

\[
\Delta R = a-r
\]

Sau \(N\) operation, nếu không có cơ chế thu hồi khác:

\[
R_N = R_0 + N(a-r)
\]

Chỉ cần \(a-r\) dương nhỏ, resource count vẫn tăng không giới hạn theo số operation.

### 8.2. Leak theo thời gian giữ

Ngay cả khi không leak vĩnh viễn, giữ resource lâu hơn mức cần thiết làm tăng số resource đồng thời. Theo định luật Little ở trạng thái ổn định, số resource đang được giữ gần bằng arrival rate nhân với thời gian giữ trung bình:

\[
L \approx \lambda W
\]

Trong đó \(L\) là số resource trung bình đang được sử dụng, \(\lambda\) là tốc độ yêu cầu/giây và \(W\) là thời gian giữ resource. Nếu connection được giữ qua công việc không cần database, \(W\) tăng và pool có thể cạn dù mọi connection cuối cùng đều được trả.

### 8.3. Resource leak tạo failure cascade

Một dạng diễn tiến:

~~~mermaid
flowchart TD
    A["Resource không được release"] --> B["Số resource khả dụng giảm"]
    B --> C["Acquire/open bắt đầu chờ"]
    C --> D["Request latency tăng"]
    D --> E["Request timeout và retry"]
    E --> F["Concurrency và queue tăng"]
    F --> G["Resource bị giữ lâu hơn"]
    G --> B
~~~

Retry và queueing có thể khuếch đại vấn đề. Một leak ban đầu nhỏ có thể biến thành outage khi hệ thống giữ nhiều request đang chờ tài nguyên.

## 9. Resource limit nằm ở nhiều tầng

RAM còn trống không có nghĩa mọi quota đều còn:

| Tầng | Ví dụ giới hạn |
|---|---|
| Process | File descriptor, handle, thread, address space |
| OS/kernel | Tổng socket, process, kernel object, locked memory |
| Container/cgroup | PID/thread quota, memory/CPU quota, file limit tùy cấu hình |
| Runtime | Thread pool, worker, task queue, native allocation budget |
| Application | Connection pool, semaphore, bounded queue |
| Database/service | Max connections, cursor, session, concurrent request |
| Device | GPU context, buffer, command queue |
| Remote platform | API quota, lease, session, reservation |

Một thao tác có thể thất bại vì bất kỳ tầng nào. Ví dụ tạo thread cần tài nguyên process, OS, container và runtime; connection cần slot trong pool, socket ở client và slot/session ở database.

### 9.1. Giới hạn theo process và toàn hệ thống

Một process có thể chạm per-process handle limit trong khi OS còn nhiều handle tổng. Ngược lại, từng process có thể ở dưới giới hạn riêng nhưng tổng hệ thống đã cạn kernel resource.

### 9.2. Giới hạn động

Quota có thể thay đổi theo cấu hình container, policy quản trị, server load hoặc autoscaling. Không nên hard-code giả định rằng một máy luôn cho phép cùng số thread/connection.

## 10. File descriptor và socket exhaustion

### 10.1. Socket cũng chiếm handle

Mỗi socket thường cần một descriptor/handle cùng kernel state và buffer. Nếu chương trình mở kết nối outbound nhưng không đóng, số socket tăng. Điều này có thể làm:

- Không tạo được socket mới.
- Không accept được connection mới.
- Cạn ephemeral ports trong một số pattern kết nối.
- Tăng kernel memory và connection tracking state.
- Giữ trạng thái connection ở peer hoặc NAT lâu hơn.

### 10.2. TIME_WAIT không đồng nghĩa socket leak

Sau khi TCP connection đóng, hệ thống có thể giữ trạng thái TIME_WAIT trong một khoảng thời gian theo protocol để xử lý packet trễ và bảo đảm an toàn sequence. TIME_WAIT là trạng thái mạng có chủ đích, không tự động chứng minh application quên close. Cần phân biệt socket còn thuộc process với TCP state do kernel duy trì sau khi close.

### 10.3. Connection pooling và keep-alive

Connection pool hoặc HTTP keep-alive có thể giữ socket idle có chủ đích để tái sử dụng. Đó không phải leak nếu có capacity, idle timeout, maximum lifetime và shutdown policy. Leak xảy ra khi resource bị giữ ngoài chính sách hoặc không thể quay về pool.

## 11. Pool exhaustion và backpressure

Pool hữu hạn cần quy định hành vi khi không còn resource:

- Chờ tới acquire timeout.
- Từ chối request mới.
- Giảm concurrency ở producer.
- Dùng queue có giới hạn.
- Ưu tiên công việc quan trọng.
- Mở rộng capacity chỉ khi downstream cho phép.

Không nên tạo connection/thread vô hạn để né pool exhaustion. Làm vậy chỉ chuyển bottleneck sang database, OS hoặc scheduler.

### 11.1. Capacity không đồng nghĩa với số request đồng thời tối đa

Nếu mỗi request chỉ cần connection trong một phần nhỏ thời gian, pool có thể phục vụ nhiều request hơn số connection theo thời gian. Nhưng nếu caller giữ connection trong toàn bộ request, thời gian giữ tăng và throughput giảm.

### 11.2. Giữ resource trong phạm vi ngắn

Không giữ database connection trong khi:

- Chờ người dùng nhập dữ liệu.
- Gọi một API bên ngoài không liên quan.
- Serialize response lớn.
- Chờ một tác vụ CPU dài.
- Đợi một timer hoặc queue khác.

Chỉ acquire resource gần thời điểm cần dùng và release ngay sau khi hoàn tất thao tác phụ thuộc vào nó.

### 11.3. Timeout cần có ở mọi bước chờ

Acquire pool, connect, read/write, lock wait và shutdown đều cần timeout hoặc cancellation policy phù hợp. Chờ vô hạn có thể biến một resource leak thành thread/task leak vì worker bị giữ trong trạng thái chờ.

## 12. Ownership và cleanup trên mọi đường điều khiển

### 12.1. Xác định owner

Với mỗi resource, cần trả lời:

1. Ai tạo hoặc acquire?
2. Ownership có chuyển sang caller không?
3. Ai được phép close/release?
4. Ai chịu trách nhiệm khi operation lỗi hoặc bị hủy?
5. Resource được đóng thật hay trả về pool?
6. Có thể release nhiều lần không?

### 12.2. Scope-based cleanup

Một mô hình tổng quát:

~~~text
resource = acquire()
try:
    perform_work(resource)
finally:
    release(resource)
~~~

Các cơ chế RAII, `using`, `defer`, `finally` hoặc scope guard có thể tự động hóa việc cleanup khi rời scope. Chúng giúp bao phủ early return và exception, nhưng vẫn cần xác định ownership đúng.

### 12.3. Finalizer chỉ là lớp dự phòng

Finalizer/GC không bảo đảm chạy ngay khi wrapper không còn được dùng. Nếu quota handle nhỏ hơn nhiều so với heap budget, chương trình có thể cạn handle trước khi GC quyết định thu hồi wrapper. Cleanup tường minh vẫn là cơ chế chính.

### 12.4. Cleanup phải idempotent khi có nhiều đường gọi

Nếu timeout handler và normal completion cùng cố release một resource, cần bảo đảm chỉ một đường thực hiện release thật. Có thể dùng state machine hoặc ownership token để tránh double-close/double-return.

## 13. Cancellation, timeout và async operation

### 13.1. Cancel task không đồng nghĩa resource đã được trả

Một task bị cancel có thể vẫn còn I/O operation ở OS, callback đang chờ hoặc native code đang sử dụng buffer. Nếu release handle/buffer quá sớm, có thể gây use-after-close hoặc corruption.

### 13.2. Chờ completion/cancellation acknowledgment

Với async I/O, cần theo contract:

1. Gửi yêu cầu cancel nếu API hỗ trợ.
2. Chờ completion hoặc cancellation result.
3. Xác định operation không còn truy cập buffer/handle.
4. Release resource.

Một số API đóng handle sẽ tự hủy operation; API khác yêu cầu đợi completion. Không được suy đoán hành vi.

### 13.3. Timeout và kết quả không chắc chắn

Timeout ở caller không chứng minh server đã ngừng xử lý. Một database query có thể vẫn chạy hoặc transaction có thể đã commit. Cần cancellation protocol, query timeout ở server, request ID và kiểm tra trạng thái nếu side effect quan trọng.

## 14. Thread pool, worker pool và task backlog

Thread pool giới hạn số OS thread và tái sử dụng chúng. Nhưng pool không tự ngăn task backlog:

- Nếu worker bị block lâu, queue có thể tăng.
- Nếu queue không bounded, memory tăng và latency tăng.
- Nếu worker chờ resource đang bị giữ bởi task khác, deadlock hoặc starvation có thể xảy ra.
- Nếu pool tự tăng thread không giới hạn, thread exhaustion vẫn xảy ra.

### 14.1. Bounded worker pool

Một worker pool cần quy định:

- Số worker tối đa.
- Queue capacity.
- Hành vi khi queue đầy.
- Shutdown/drain policy.
- Task timeout/cancellation.
- Error handling và worker replacement.

### 14.2. Thread starvation

Thread starvation xảy ra khi các worker hiện có bị chiếm bởi tác vụ chờ hoặc blocking, khiến công việc cần chạy không có thread. Đây không nhất thiết là thread leak, nhưng triệu chứng có thể giống: request mới không tiến triển dù số thread không tăng.

### 14.3. Không block worker chờ chính pool của mình

Nếu mọi worker đều chờ một task khác được enqueue vào cùng pool, không còn worker nào thực thi task đó. Đây là một dạng thread-pool starvation/deadlock. Cần tránh nested blocking wait hoặc tách executor phù hợp.

## 15. Process, child process và thread lifecycle

Process có thể tạo child process để chạy công cụ hoặc worker. Parent cần quản lý:

- Thời điểm child kết thúc.
- Exit status.
- Handle/process descriptor.
- Standard input/output/error pipe.
- Timeout và terminate policy.
- Wait/reap theo quy tắc OS.

Trên một số hệ Unix-like, child process đã kết thúc nhưng parent chưa wait có thể giữ trạng thái zombie để parent thu thập exit status. Trên hệ khác, cơ chế handle/process object khác nhau. Không nên giả định chỉ đóng process handle là đã kết thúc child hoặc đã thu hồi mọi tài nguyên liên quan.

## 16. Phát hiện resource leak bằng metrics

Một số metric hữu ích:

| Metric | Điều cần quan sát |
|---|---|
| **Open handles/descriptors** | Số handle đang mở theo process và loại |
| **Socket states** | Established, listening, closing, TIME_WAIT và socket thuộc process |
| **Thread count** | Số OS thread theo thời gian |
| **Thread states** | Running, runnable, blocked, waiting |
| **Worker pool active/idle** | Worker đang dùng và còn sẵn sàng |
| **Task queue depth** | Công việc đang chờ |
| **Connection pool active/idle** | Connection đang mượn và đang rảnh |
| **Pool waiters/acquire latency** | Số caller chờ và thời gian acquire |
| **Connection age/borrow duration** | Thời gian giữ connection |
| **Cursor/transaction count** | Resource database đang mở |
| **Resource acquire/release rate** | Tốc độ tạo và trả tài nguyên |
| **Cleanup failure count** | Số lần close/release thất bại |
| **Quota utilization** | Mức dùng so với limit |

### 16.1. Đếm theo thời gian quan trọng hơn một snapshot

Một snapshot chỉ cho biết hiện tại có bao nhiêu handle. Một chuỗi time series cho biết số lượng đang ổn định, tăng tuyến tính, tăng theo burst hay giảm sau khi tải kết thúc. Leak thường thể hiện qua baseline không quay về sau mỗi đợt tải.

### 16.2. Theo dõi lifetime

Ghi thời điểm acquire, owner/component, loại resource và thời điểm release. Resource giữ lâu bất thường có thể được phát hiện bằng histogram/percentile của lifetime.

### 16.3. Correlate với workload

So sánh resource count với request rate, concurrency, queue depth, error rate và deployment events. Nếu mỗi request làm handle count tăng một đơn vị và không giảm sau request, đó là dấu hiệu mạnh của leak.

## 17. Công cụ chẩn đoán theo nền tảng

Tên công cụ và đường dẫn phụ thuộc hệ điều hành, nhưng có thể tìm thông tin theo các nhóm:

- **Process handles:** danh sách descriptor/handle đang mở và target của chúng.
- **Threads:** danh sách thread, trạng thái, stack và wait reason.
- **Sockets:** socket thuộc process, trạng thái TCP, local/remote endpoint.
- **Database:** session, connection pool, transaction và cursor đang mở.
- **Runtime:** thread pool, task queue, native memory và resource counters.
- **Container/OS:** PID limit, descriptor limit, cgroup quota và kernel resource pressure.

Ví dụ trên môi trường Unix-like có thể dùng `/proc/<pid>/fd`, `lsof`, `ps`, `ss` hoặc `ulimit` để quan sát một số trạng thái. Trên Windows có thể dùng Process Explorer, Resource Monitor, Performance Monitor hoặc công cụ handle/process phù hợp. Đây là ví dụ theo nền tảng; quyền truy cập và cách diễn giải khác nhau.

Không nên chỉ nhìn tổng số socket toàn máy để kết luận process cụ thể bị leak. Cần lọc theo PID, owner, endpoint và thời gian tồn tại.

## 18. Kiểm thử leak bằng load test và soak test

### 18.1. Load test

Load test tạo tải có kiểm soát để kiểm tra resource count ở các mức concurrency khác nhau. Cần theo dõi:

- Resource count trước, trong và sau tải.
- Peak usage và quota utilization.
- Acquire/release balance.
- Error rate khi tải tăng.
- Latency của acquire và request.

### 18.2. Soak test

Soak test giữ tải ổn định trong thời gian dài. Nó hữu ích để phát hiện leak chậm mà test ngắn không thấy. Sau mỗi chu kỳ tải, resource count nên trở về baseline hoặc một mức idle pool được giải thích rõ.

### 18.3. Failure injection

Thử các đường lỗi:

- Validation fail sau khi acquire.
- Exception giữa thao tác.
- Timeout khi đang giữ connection.
- Cancellation trong lúc I/O.
- Downstream reset connection.
- Pool hết capacity.
- Shutdown khi còn task in-flight.
- Cleanup/close báo lỗi.

### 18.4. Kiểm tra baseline sau khi idle

Sau khi dừng tải và chờ hệ thống drain theo policy, đo lại resource count. Nếu số handle/thread/borrowed connection tiếp tục tăng qua nhiều chu kỳ giống nhau, cần điều tra lifetime và cleanup.

## 19. Thiết kế để tránh resource leak

Một số nguyên tắc thực tế:

1. Mỗi resource có owner rõ ràng.
2. Acquire và release gần nhau về cấu trúc code.
3. Cleanup chạy trên mọi đường success/error/cancel.
4. Dùng scope-based cleanup khi runtime hỗ trợ.
5. Giới hạn số thread, connection và queue.
6. Đặt timeout cho acquire và operation có thể block.
7. Trả connection lease về pool thay vì đóng sai owner.
8. Không tạo thread/connection vô hạn theo request.
9. Đợi async operation kết thúc trước khi release buffer/handle cần thiết.
10. Theo dõi resource count và lifetime bằng metrics.
11. Kiểm thử failure path và soak test.
12. Dùng lease/expiration cho resource remote khi phù hợp.

### 19.1. Resource budget

Một service có thể định nghĩa budget theo loại:

~~~text
max_open_files
max_outbound_sockets
max_database_connections
max_worker_threads
max_inflight_tasks
max_gpu_contexts
max_pending_subscriptions
~~~

Budget cần thấp hơn hoặc bằng quota thực tế sau khi dành phần dự phòng cho logging, monitoring, health check và hoạt động quản trị. Không nên cho từng subsystem dùng hết toàn bộ process limit một cách độc lập.

### 19.2. Admission control

Trước khi nhận thêm việc, service có thể kiểm tra capacity hoặc dùng semaphore/bounded pool. Khi đã đạt budget, từ chối nhanh hoặc backpressure giúp bảo vệ hệ thống khỏi việc tiếp tục nhận công việc mà không có tài nguyên thực thi.

### 19.3. Graceful shutdown

Shutdown có trật tự nên:

- Ngừng nhận request mới.
- Ngừng producer/timer tạo công việc mới.
- Drain hoặc cancel task đang chạy theo policy.
- Chờ I/O completion cần thiết.
- Trả connection và handle.
- Đóng pool và worker.
- Ghi nhận cleanup failure.

Forced termination vẫn có thể bỏ qua cleanup; tài nguyên remote cần timeout, lease expiry hoặc cơ chế reconciliation.

## 20. Ví dụ: connection pool cạn dù heap ổn định

Giả sử một service có pool 20 connection. Mỗi request lấy một connection, truy vấn database rồi trả lại. Một nhánh xử lý lỗi quên trả connection:

~~~text
connection = pool.acquire()
try:
    result = query(connection)
    if invalid_result(result):
        return ERROR
    return SUCCESS
finally:
    pool.release(connection)
~~~

Nếu thiếu `finally` hoặc scope cleanup tương đương, các request đi qua nhánh lỗi làm số connection borrowed tăng. Sau 20 lần như vậy, pool không còn connection idle.

Triệu chứng:

- Heap và GC ổn định.
- Database vẫn có thể chưa đạt giới hạn toàn server.
- Pool active/borrowed đạt 20/20.
- Pool waiters và acquire latency tăng.
- Request timeout rồi retry làm tải tăng thêm.

Điều tra nên xem connection borrow duration, stack trace/owner của borrower lâu nhất, transaction/cursor còn mở và đường lỗi không release. Tăng pool size chỉ trì hoãn lỗi nếu leak vẫn tiếp diễn.

## 21. Ví dụ: thread count tăng nhưng memory không tăng rõ rệt

Một server tạo thread mới cho mỗi kết nối dài hạn:

~~~text
on_connection(socket):
    thread = create_thread(handle_connection, socket)
    // Không có giới hạn concurrency hoặc stop policy
~~~

Nếu connection đến nhiều và một số handler chờ vô hạn, thread count tăng. Mỗi thread có stack reservation, kernel metadata và scheduler cost. Heap object của ứng dụng có thể nhỏ nên memory chart không cho thấy xu hướng rõ ràng.

Giải pháp có thể gồm:

- Dùng bounded worker pool hoặc event-driven I/O nếu phù hợp.
- Đặt idle/read timeout.
- Giới hạn số connection đồng thời.
- Propagate cancellation khi client disconnect.
- Theo dõi thread state và stack/wait reason.
- Đảm bảo worker có lifecycle và shutdown rõ ràng.

## 22. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “RAM còn nhiều thì process vẫn còn tài nguyên.” | Handle, thread, connection và quota khác có thể đã cạn. |
| “Resource leak luôn làm heap tăng.” | Wrapper có thể rất nhỏ trong khi resource count tăng. |
| “GC sẽ đóng file/socket ngay khi wrapper mất reference.” | GC không bảo đảm release external resource đúng thời điểm. |
| “Thread leak và task backlog là một.” | Task có thể chạy trên worker pool cố định; thread và task cần metrics riêng. |
| “Thread kết thúc nghĩa mọi bookkeeping đã được thu hồi.” | Một số API yêu cầu join/detach/reap theo contract. |
| “Connection idle trong pool là leak.” | Idle connection có thể được giữ có chủ đích để tái sử dụng. |
| “Connection timeout nghĩa server đã hủy query.” | Client timeout không chứng minh server-side operation đã dừng. |
| “TIME_WAIT chứng minh ứng dụng quên close socket.” | TIME_WAIT có thể là TCP state bình thường sau khi close. |
| “Tăng pool size là cách sửa connection leak.” | Nó chỉ tăng quota tạm thời; leak vẫn tích lũy. |
| “Đóng wrapper luôn đóng underlying handle.” | Chỉ đúng nếu wrapper sở hữu resource theo contract. |
| “Cancel task sẽ giải phóng mọi resource ngay.” | Async operation có thể vẫn in-flight; phải chờ completion/cancel semantics. |
| “Tăng OS limit luôn an toàn.” | Có thể che leak và làm tăng áp lực lên kernel/dependency. |
| “Một snapshot resource count đủ để kết luận.” | Cần time series, lifetime và quan hệ với workload. |
| “Process exit hoàn tác mọi external resource.” | Remote session, lease, transaction và child process có thể còn tồn tại. |

## 23. Cách tư duy về resource leak

~~~text
          ACQUIRE RESOURCE
                 |
           USE RESOURCE
                 |
       SUCCESS / ERROR / CANCEL
                 |
          RELEASE / RETURN
                 |
       VERIFY RESOURCE COUNT
                 |
      +----------+-----------+
      |                      |
  COUNT STABLE           COUNT GROWS
      |                      |
  HEALTHY LIFECYCLE      INVESTIGATE LEAK
                             |
              OWNERSHIP / CLEANUP / QUOTA
                             |
              BOUND / BACKPRESSURE / RECOVER
~~~

Resource leak không cần làm RAM tăng. Một handle, thread hoặc connection nhỏ có thể giữ một tài nguyên hữu hạn ở OS, runtime, database hoặc service bên ngoài. Khi số lượng hoặc thời gian giữ vượt capacity, thao tác mới thất bại; retry và queueing còn có thể khuếch đại sự cố.

Khi thiết kế runtime hoặc ứng dụng, hãy xác định **resource nào được acquire, quota nằm ở tầng nào, owner nào phải release, mọi đường lỗi/cancel có cleanup không, async operation còn giữ tài nguyên tới completion nào, pool/worker có giới hạn không và metrics nào chứng minh resource count trở về baseline**. Quản lý ownership, lifetime, timeout và backpressure rõ ràng giúp tránh cạn handle, thread hoặc connection ngay cả khi bộ nhớ vẫn còn đủ, trong runtime phần mềm nói chung và độc lập với một ngôn ngữ lập trình cụ thể.
