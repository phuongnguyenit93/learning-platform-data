# Theo dõi quyền sở hữu tài nguyên và ghép cặp mở với đóng

## Mục tiêu học tập

Trong chương **Tài nguyên và giới hạn** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Nhận biết tài nguyên runtime và hiểu vì sao chúng cần được quản lý theo vòng đời.
2. Xác định ai tạo, ai sở hữu, ai mượn, ai chia sẻ và ai phải giải phóng một tài nguyên.
3. Ghép cặp thao tác acquire/open/create/register với release/close/destroy/unregister tương ứng.
4. Thiết kế đường cleanup cho cả trường hợp thành công, lỗi giữa chừng, timeout và cancellation.
5. Hiểu vì sao tài nguyên phụ thuộc nhau thường phải được giải phóng theo thứ tự ngược với lúc tạo.
6. Tránh resource leak, double close, use-after-close, stale handle và giải phóng khi thao tác bất đồng bộ vẫn đang sử dụng tài nguyên.
7. Phân biệt tài nguyên sở hữu trực tiếp với tài nguyên mượn, chia sẻ hoặc thuê từ pool.
8. Theo dõi giới hạn tài nguyên, chẩn đoán cạn tài nguyên và kiểm thử việc đóng/mở cân bằng.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Tài nguyên có thể do chương trình, thư viện, runtime, hệ điều hành, thiết bị hoặc dịch vụ bên ngoài cung cấp. Các ví dụ về file, socket, lock, timer, memory, GPU và session minh họa nguyên tắc chung; thao tác và semantics cụ thể phụ thuộc nền tảng.

## 1. Tài nguyên là gì?

Trong lúc chạy, chương trình sử dụng nhiều thứ hữu hạn hoặc có vòng đời riêng. Những thứ đó được gọi chung là **tài nguyên (resource)**.

Ví dụ:

- Bộ nhớ được cấp phát động.
- File, thư mục hoặc file descriptor.
- Socket và kết nối mạng.
- Lock, semaphore và synchronization primitive.
- Thread, worker, task hoặc timer.
- GPU context, buffer và command queue.
- Handle tới thiết bị hoặc đối tượng hệ điều hành.
- Transaction, session, lease hoặc subscription tới dịch vụ bên ngoài.
- Connection, buffer hoặc object được mượn từ pool.

Tài nguyên khác với dữ liệu thông thường ở chỗ việc tạo hoặc giữ nó thường tiêu tốn một giới hạn bên ngoài, tạo trạng thái ở hệ thống khác, hoặc yêu cầu một hành động kết thúc rõ ràng.

Ví dụ, một chuỗi ký tự có thể chỉ là dữ liệu trong memory. Nhưng một file đang mở còn chiếm một handle và duy trì trạng thái truy cập ở hệ điều hành. Một transaction có thể giữ lock hoặc snapshot ở database. Một subscription có thể khiến dịch vụ tiếp tục gửi event cho tới khi được hủy.

## 2. Vì sao phải theo dõi vòng đời tài nguyên?

Tài nguyên thường đi qua các giai đoạn:

1. Chưa tồn tại hoặc chưa được cấp.
2. Được tạo, mở hoặc acquire.
3. Được sử dụng.
4. Có thể được chuyển quyền sở hữu hoặc chia sẻ.
5. Được đóng, release, unregister hoặc destroy.
6. Không còn hợp lệ để sử dụng.

~~~mermaid
flowchart TD
    A["Chưa có tài nguyên"] --> B["Acquire / open / create"]
    B --> C["Đang được sở hữu hoặc mượn"]
    C --> D["Sử dụng"]
    D --> E["Release / close / destroy"]
    E --> F["Đã giải phóng"]
~~~

Nếu chương trình không theo dõi vòng đời, các vấn đề có thể xuất hiện:

- **Resource leak:** tài nguyên không được giải phóng khi không còn cần.
- **Double release:** cùng tài nguyên bị đóng hoặc giải phóng nhiều lần.
- **Use-after-close:** tiếp tục dùng handle sau khi đã đóng.
- **Use-after-free:** truy cập vùng nhớ sau khi đã giải phóng.
- **Stale handle:** dùng một handle cũ sau khi hệ thống đã tái sử dụng giá trị đó cho tài nguyên khác.
- **Premature release:** giải phóng khi thread, callback hoặc thiết bị vẫn đang sử dụng.
- **Resource exhaustion:** tài nguyên bị giữ lâu khiến hệ thống không thể cấp thêm.

Quản lý vòng đời không chỉ là gọi một hàm close ở cuối chương trình. Cần biết chính xác ai chịu trách nhiệm, lúc nào quyền sở hữu bắt đầu và điều kiện nào cho phép kết thúc.

## 3. Ghép cặp thao tác mở với đóng

Nhiều API có cặp thao tác tạo/cấp phát và giải phóng tương ứng:

| Khi bắt đầu | Khi kết thúc | Tài nguyên |
| --- | --- | --- |
| open | close | File hoặc resource handle |
| socket / connect | close / shutdown theo giao thức | Socket hoặc connection |
| allocate | free / deallocate | Vùng nhớ |
| create | destroy | Object hoặc context |
| lock / acquire lock | unlock | Lock |
| wait / acquire semaphore | post/release theo hợp đồng | Semaphore permit |
| register / subscribe | unregister / unsubscribe | Callback hoặc event subscription |
| start | stop / join | Worker hoặc service nội bộ |
| set_timer / schedule | cancel / destroy timer | Timer |
| begin transaction | commit hoặc rollback | Transaction |
| acquire from pool | return / release to pool | Tài nguyên mượn từ pool |
| map | unmap | Vùng nhớ ánh xạ |
| initialize device | shutdown/deinitialize | Device context |

Tên API có thể khác nhau và không phải mọi cặp đều là đối xứng hoàn toàn. Ví dụ, socket có thể cần shutdown để kết thúc luồng gửi/nhận trước khi close; transaction phải commit hoặc rollback; worker cần stop rồi join; callback cần unregister và có thể phải chờ callback đang chạy.

**Nguyên tắc:** Với mỗi thao tác làm phát sinh một nghĩa vụ cleanup, hãy ghi nhận thao tác kết thúc tương ứng và điều kiện được phép thực hiện nó.

### Không phải mọi lần gọi hàm đều tạo nghĩa vụ close

Một hàm có thể trả về borrowed pointer, handle dùng chung hoặc tham chiếu tới tài nguyên do caller sở hữu. Caller không được tự close tài nguyên đó chỉ vì đã nhận được nó.

Ngược lại, một hàm có thể trả về tài nguyên mới được tạo và chuyển ownership cho caller. Khi đó caller phải release theo hợp đồng.

Tên hàm như get, find hoặc open không đủ để suy ra ownership. Hãy đọc hợp đồng API.

## 4. Ownership: ai chịu trách nhiệm?

**Ownership (quyền sở hữu)** xác định thành phần chịu trách nhiệm bảo đảm tài nguyên được dùng đúng và được giải phóng đúng lúc.

Một hợp đồng ownership cần trả lời:

- Ai tạo tài nguyên?
- Ai là owner hiện tại?
- Ai được phép sử dụng hoặc thay đổi?
- Ai được phép đóng hoặc giải phóng?
- Quyền sở hữu có thể chuyển không?
- Tài nguyên được mượn trong bao lâu?
- Có nhiều owner cùng giữ lifetime không?
- Điều gì xảy ra nếu thao tác thất bại?

Các mô hình thường gặp:

| Mô hình | Ý nghĩa | Trách nhiệm kết thúc |
| --- | --- | --- |
| **Owned** | Thành phần sở hữu tài nguyên | Owner chịu trách nhiệm release |
| **Borrowed** | Chỉ được dùng tạm, không sở hữu | Borrower không tự release; owner phải giữ lifetime |
| **Ownership transfer** | Quyền sở hữu chuyển sang thành phần khác | Owner mới chịu trách nhiệm |
| **Shared ownership** | Nhiều bên cùng giữ quyền sử dụng/lifetime | Cơ chế chia sẻ xác định khi nào được release |
| **Pool lease** | Tạm mượn một tài nguyên từ pool | Trả lại pool thay vì destroy trực tiếp |
| **External ownership** | Tài nguyên do OS hoặc service khác quản lý | Gửi thao tác release/close theo protocol của bên cung cấp |

Không xác định rõ ownership là nguyên nhân phổ biến của double free, leak và use-after-close.

## 5. Tạo tài nguyên và chuyển quyền sở hữu

Giả sử một thư viện tạo file handle rồi trả cho caller:

~~~text
handle = library_open(path)
~~~

Có ít nhất hai hợp đồng có thể xảy ra:

**Hợp đồng A — caller sở hữu:**

~~~text
handle = library_open(path)
use(handle)
library_close(handle)
~~~

Caller chịu trách nhiệm close đúng một lần sau khi không còn sử dụng.

**Hợp đồng B — thư viện sở hữu:**

~~~text
client = library_create()
library_set_file(client, path)
use(client)
library_destroy(client)  // thư viện đóng file nội bộ
~~~

Trong hợp đồng B, caller không được tự close handle nội bộ mà thư viện không công bố quyền sở hữu.

### Ownership transfer

Một thao tác transfer có thể làm caller mất quyền release:

~~~text
resource = create_resource()
send_to_manager(resource)  // chuyển ownership

// Caller không còn được close resource.
manager_release(resource)
~~~

Transfer cần có thời điểm rõ ràng. Nếu thao tác gửi thất bại, phải biết ownership vẫn thuộc caller hay đã chuyển. API tốt không để hai bên cùng nghĩ mình là owner.

## 6. Borrowed resource và lifetime

Borrowed resource là tài nguyên được sử dụng tạm thời mà không chuyển ownership.

Ví dụ:

~~~text
file = open_file(path)
view = get_buffer_view(file)
process(view)
close_file(file)
~~~

Nếu view phụ thuộc vào file, nó có thể hết hiệu lực khi file bị đóng. Caller không được giữ view để sử dụng sau đó trừ khi API bảo đảm dữ liệu đã được copy hoặc lifetime độc lập.

### Borrowed không có nghĩa là an toàn vô thời hạn

Một borrowed pointer, handle hoặc reference chỉ hợp lệ trong thời gian được API quy định. Có thể là:

- Chỉ trong thời gian hàm đang chạy.
- Cho tới khi lần gọi API tiếp theo làm thay đổi buffer.
- Cho tới khi owner đóng resource.
- Cho tới khi callback completion được gọi.
- Cho tới khi transaction kết thúc.

Nếu lifetime không được mô tả, caller rất dễ giữ tài nguyên lâu hơn thời gian hợp lệ.

## 7. Shared ownership

Một tài nguyên có thể được nhiều thành phần cùng sử dụng. Shared ownership cần quy tắc xác định khi nào không còn ai cần tài nguyên.

Các cơ chế thường gặp:

- Reference count.
- Shared handle có close semantics được định nghĩa.
- Lease có thời hạn.
- Registry theo dõi subscriber.
- Owner trung tâm quản lý và các client chỉ gửi request.

### Reference count

Với reference count, mỗi bên giữ một reference hợp lệ. Khi một bên ngừng sử dụng, nó giảm count. Tài nguyên chỉ được destroy khi count đạt điều kiện kết thúc theo hợp đồng.

~~~text
create resource: ref_count = 1
share with B:    ref_count = 2
A releases:     ref_count = 1
B releases:     ref_count = 0
destroy resource
~~~

Reference count cần được cập nhật an toàn khi có nhiều thread. Ngoài ra, reference cycle có thể khiến count không bao giờ về 0. Shared ownership cũng không tự giải quyết việc một thread đóng resource trong khi thread khác đang sử dụng; lifetime và quyền truy cập vẫn cần phối hợp.

## 8. Mở nhiều tài nguyên: giải phóng theo thứ tự ngược

Nếu tài nguyên B phụ thuộc tài nguyên A, B thường phải được giải phóng trước A.

Ví dụ:

1. Mở file.
2. Tạo parser sử dụng file.
3. Tạo iterator sử dụng parser.

Thứ tự kết thúc hợp lý:

1. Hủy iterator.
2. Hủy parser.
3. Đóng file.

~~~mermaid
flowchart TD
    A["Open file"] --> B["Create parser using file"]
    B --> C["Create iterator using parser"]
    C --> D["Destroy iterator"]
    D --> E["Destroy parser"]
    E --> F["Close file"]
~~~

Đây là nguyên tắc **LIFO (last in, first out)** cho các tài nguyên có quan hệ phụ thuộc lồng nhau: giải phóng theo thứ tự ngược với thứ tự tạo.

Không phải mọi tài nguyên đều bắt buộc LIFO. Nếu hai tài nguyên độc lập, thứ tự có thể không quan trọng. Nếu có dependency graph phức tạp, cần đóng theo thứ tự topo ngược dựa trên quan hệ phụ thuộc.

## 9. Cleanup khi khởi tạo thất bại giữa chừng

Một hàm khởi tạo có thể tạo nhiều tài nguyên rồi thất bại ở bước cuối:

~~~text
initialize_service():
    open log file
    create worker queue
    start worker
    open network socket  // thất bại
~~~

Nếu hàm trả lỗi mà không dọn những tài nguyên đã tạo, mỗi lần thử khởi tạo lại có thể làm rò file handle, queue hoặc worker.

### Theo dõi từng bước đã thành công

~~~text
initialize_service():
    log = open_log()
    nếu log thất bại:
        return error

    queue = create_queue()
    nếu queue thất bại:
        close(log)
        return error

    worker = start_worker(queue)
    nếu worker thất bại:
        destroy(queue)
        close(log)
        return error

    socket = open_socket()
    nếu socket thất bại:
        stop_and_join(worker)
        destroy(queue)
        close(log)
        return error

    return service(log, queue, worker, socket)
~~~

Đây là mã giả. Ý chính là mỗi tài nguyên chỉ được cleanup nếu bước tạo tương ứng đã thành công, và cleanup theo thứ tự phụ thuộc.

### Initialization phải có trạng thái nhất quán

Sau khi thất bại, đối tượng nên ở một trạng thái được xác định, ví dụ:

- Chưa khởi tạo.
- Khởi tạo một phần nhưng đã cleanup.
- Đã khởi tạo đầy đủ.
- Đang shutdown.
- Đã destroy.

Không để caller nhận một object trông như đã sẵn sàng nhưng chỉ chứa một phần tài nguyên.

## 10. Cleanup khi có exception hoặc lỗi bất ngờ

Một thao tác có thể kết thúc theo nhiều đường:

- Thành công bình thường.
- Lỗi trả về.
- Exception hoặc fault.
- Timeout.
- Cancellation.
- Early return.
- Process/service shutdown.

Nếu cleanup chỉ nằm ở cuối đường thành công, các nhánh lỗi có thể bỏ quên tài nguyên.

Các cơ chế phổ biến ở nhiều môi trường:

- Structured cleanup hoặc scope guard.
- try/finally hoặc cơ chế tương đương.
- Context manager hoặc resource scope.
- Destructor/finalizer theo hợp đồng runtime.
- Defer/cleanup stack.
- Explicit close trong một khối cleanup duy nhất.

Tên và semantics phụ thuộc ngôn ngữ. Nguyên tắc chung là gắn nghĩa vụ release với phạm vi sở hữu, để mọi đường thoát hợp lệ đều thực hiện cleanup.

### Mẫu acquire-use-release

~~~text
resource = acquire()
try:
    use(resource)
finally:
    release(resource)
~~~

Nếu acquire thất bại thì không có resource hợp lệ để release. Nếu use thất bại thì cleanup vẫn chạy. Với nhiều resource lồng nhau, mỗi resource cần được đăng ký cleanup ngay sau khi acquire thành công.

## 11. Close có thể thất bại

Không phải thao tác release nào cũng luôn thành công.

Ví dụ:

- Flush hoặc close file có thể báo lỗi ghi dữ liệu.
- Commit transaction có thể thất bại.
- Shutdown socket có thể gặp lỗi trạng thái hoặc peer.
- Unregister subscription có thể timeout.
- Thiết bị có thể không hoàn tất lệnh deinitialize.

### Phân biệt cleanup và xác nhận dữ liệu bền vững

Đóng handle không nhất thiết đồng nghĩa dữ liệu đã được lưu bền vững theo yêu cầu ứng dụng. Với file, có thể cần flush/sync trước hoặc kiểm tra lỗi close theo API. Với database, commit và close connection là hai thao tác khác nhau.

Nếu cleanup thất bại:

- Ghi nhận lỗi và tài nguyên liên quan.
- Không âm thầm coi thao tác nghiệp vụ đã thành công.
- Giữ trạng thái đủ để thử cleanup lại nếu API cho phép.
- Không gọi release lặp mù quáng nếu lần đầu có thể đã giải phóng handle.
- Có thể cần đánh dấu resource là unusable hoặc chuyển cho recovery manager.

### Không được giả định close luôn idempotent

Một số API cho phép close nhiều lần hoặc bỏ qua handle đã đóng; một số API khác có thể báo lỗi hoặc gây hành vi nguy hiểm. Với file descriptor, giá trị handle có thể được hệ điều hành tái sử dụng cho tài nguyên mới. Đóng lặp một giá trị cũ có thể vô tình đóng nhầm tài nguyên mới nếu chương trình không quản lý trạng thái đúng.

Hãy bảo đảm mỗi ownership token có một đường release rõ ràng và tránh close cùng handle từ nhiều owner.

## 12. Resource state và handle validity

Một handle thường chỉ là định danh tới tài nguyên, không phải chính tài nguyên. Handle có thể hợp lệ trong một khoảng thời gian và trở nên stale sau khi close/release.

Một mô hình trạng thái:

~~~text
UNINITIALIZED
    -> OPEN
    -> CLOSING
    -> CLOSED
~~~

Các trạng thái bổ sung có thể gồm FAILED, TRANSFERRED hoặc INVALID.

API nên quy định:

- Có được gọi operation khi đang CLOSING không?
- Close có chờ operation đang chạy không?
- Handle có thể được mở lại và tái sử dụng không?
- Caller có thể phân biệt handle cũ với handle mới không?
- Nếu close thất bại, trạng thái còn lại là gì?

### Stale handle và handle reuse

Một số hệ thống dùng số nguyên hoặc giá trị nhỏ làm handle. Sau khi tài nguyên cũ đóng, cùng giá trị có thể được cấp lại cho tài nguyên mới. Nếu code cũ giữ giá trị đó và sử dụng muộn, nó có thể tác động nhầm tài nguyên mới.

Biện pháp có thể gồm:

- Xóa hoặc invalidate handle sau khi release.
- Bao handle trong object có trạng thái và ownership.
- Dùng generation/version nếu hệ thống tự quản lý handle.
- Đồng bộ close với các operation đang chạy.
- Không sao chép raw handle ra nhiều nơi mà không có hợp đồng.

## 13. Tài nguyên được mượn từ pool

Với pool, caller thường không mở hoặc destroy tài nguyên trực tiếp. Nó **acquire một lease** rồi trả lại:

~~~text
connection = pool.acquire()
try:
    use(connection)
finally:
    pool.release(connection)
~~~

release ở đây thường có nghĩa trả connection về pool, không phải đóng socket vật lý.

Pool quản lý:

- Số tài nguyên tối đa.
- Tài nguyên idle và đang được mượn.
- Queue chờ acquire.
- Acquire timeout.
- Health check và loại bỏ resource hỏng.
- Idle timeout và maximum lifetime.
- Shutdown và đóng toàn bộ tài nguyên.

### Đừng destroy resource của pool

Nếu caller nhận connection từ pool rồi tự close socket, pool có thể vẫn nghĩ connection còn dùng được. Lần acquire sau có thể nhận một connection đã hỏng.

Ngược lại, nếu caller không release lease, pool có thể cạn dù connection không còn được dùng.

Hãy dùng đúng thao tác release/return theo hợp đồng của pool.

## 14. Tài nguyên bất đồng bộ cần giữ sống tới completion

Một thao tác I/O bất đồng bộ có thể tiếp tục dùng buffer, socket hoặc request context sau khi hàm khởi tạo đã trả về.

Ví dụ:

~~~text
buffer = allocate()
start_async_write(socket, buffer, callback)

// Hàm trả về nhưng write có thể chưa hoàn tất.
~~~

Không được giải phóng buffer hoặc đóng socket ngay sau lời gọi nếu API yêu cầu chúng tồn tại tới completion.

Một vòng đời thường gặp:

1. Acquire tài nguyên.
2. Đăng ký thao tác bất đồng bộ.
3. Chờ completion, cancellation hoặc timeout theo semantics.
4. Xác nhận thao tác không còn truy cập tài nguyên.
5. Release buffer/handle/context.

### Cancellation không tự chứng minh đã dừng

Gửi yêu cầu cancel có thể chỉ yêu cầu hệ thống hủy thao tác. Completion callback vẫn có thể đến sau đó để báo cancelled, completed hoặc lỗi.

Phải biết API bảo đảm điều gì:

- Cancel đồng bộ và chờ I/O dừng?
- Cancel best-effort?
- Callback luôn được gọi dù đã cancel?
- Buffer còn được sử dụng cho tới callback hay tới một completion khác?

Chỉ release khi hợp đồng xác nhận không còn consumer nào sử dụng tài nguyên.

## 15. Concurrency: nhiều thread cùng sử dụng một tài nguyên

Khi nhiều thread dùng chung handle, việc đóng resource phải được phối hợp.

Một race nguy hiểm:

1. Thread A bắt đầu đọc từ socket.
2. Thread B đóng socket.
3. Thread A tiếp tục dùng handle.
4. Hành vi phụ thuộc API/OS; có thể nhận lỗi, truy cập trạng thái không hợp lệ hoặc tương tác với handle đã được tái sử dụng.

Các cách phối hợp:

- Một owner duy nhất chịu trách nhiệm close.
- Các thread khác dùng reference/lease được quản lý.
- Shutdown ngừng operation mới trước khi close.
- Đếm operation đang hoạt động và chờ chúng kết thúc.
- Dùng lock hoặc state machine để đồng bộ.
- Gửi yêu cầu đóng tới owner thread thay vì close trực tiếp.

Không nên giải quyết mọi vấn đề bằng một mutex bao quanh toàn bộ I/O. Lock dài có thể gây contention hoặc deadlock; cần chọn mô hình ownership và synchronization phù hợp.

## 16. Lock và tài nguyên cần release ngay cả khi lỗi

Lock là một loại tài nguyên đồng bộ. Sau khi acquire thành công, mọi đường thoát phải release đúng lock.

~~~text
lock(mutex)
try:
    update_shared_state()
finally:
    unlock(mutex)
~~~

Nếu một nhánh lỗi quên unlock, thread khác có thể chờ mãi. Nếu unlock khi chưa sở hữu hoặc unlock hai lần, chương trình vi phạm hợp đồng synchronization primitive.

### Lock có thứ tự phụ thuộc

Nếu code acquire nhiều lock, cần quy định thứ tự thống nhất để giảm deadlock. Nếu A luôn được acquire trước B, mọi đường code dùng cả hai nên tuân theo thứ tự đó; khi release thường nhả B trước A.

Resource tracking cho lock cần ghi nhận:

- Thread nào đang sở hữu.
- Lock có reentrant hay không.
- Thứ tự acquire.
- Thời gian giữ lock.
- Đường cleanup khi exception/cancellation xảy ra.

## 17. Subscription, callback và registration

Đăng ký callback hoặc subscription tạo ra một nghĩa vụ kết thúc:

~~~text
token = subscribe(event_source, handler)
...
unsubscribe(token)
~~~

Nếu không unsubscribe, event source có thể tiếp tục giữ reference tới handler hoặc user data, làm object không thể được giải phóng hoặc callback tiếp tục chạy sau khi caller nghĩ rằng đã dừng.

Một số API trả về registration token; hãy lưu token và dùng đúng token khi unregister.

### Unregister và callback đang chạy

Unregister có thể ngăn event mới được gửi nhưng không nhất thiết chờ callback đã bắt đầu. Trước khi release callback state:

- Xác định có callback đang chạy hoặc pending không.
- Chờ completion hoặc dùng barrier nếu API hỗ trợ.
- Ngăn callback đăng ký lại trong lúc shutdown.
- Bảo đảm callback không truy cập context đã destroy.

## 18. Transaction và session

Transaction và session là tài nguyên logic, dù không phải lúc nào cũng có một handle vật lý duy nhất.

Một transaction thường cần kết thúc bằng:

- Commit nếu các thay đổi cần được xác nhận.
- Rollback nếu thao tác thất bại hoặc bị hủy.

Không nên chỉ close connection rồi giả định transaction đã kết thúc theo ý muốn. Hãy theo hợp đồng của database hoặc service.

Session, lease và subscription có thể yêu cầu:

- Release tường minh.
- Renew định kỳ.
- Expire theo TTL.
- Revoke khi shutdown.

Nếu caller mất kết nối, tài nguyên phía server có thể vẫn tồn tại tới khi server phát hiện disconnect hoặc lease hết hạn. Recovery cần tính tới trạng thái từ xa, không chỉ state trong process.

## 19. Giới hạn tài nguyên và resource exhaustion

Tài nguyên thường có giới hạn:

- Số file handle hoặc socket tối đa.
- Số thread và giới hạn stack memory.
- Dung lượng heap hoặc memory limit của container.
- Số connection tối đa trong pool.
- Số request hoặc session mà service chấp nhận.
- Dung lượng GPU memory hoặc số context thiết bị.
- Số timer, subscription hoặc queue item.

Nếu chương trình mở tài nguyên nhanh hơn tốc độ đóng, số lượng tài nguyên đang giữ tăng dần:

~~~mermaid
flowchart TD
    A["Tạo/mở resource"] --> B["Resource đang được giữ"]
    B --> C{"Có release đúng lúc?"}
    C -->|Có| D["Trả tài nguyên về hệ thống/pool"]
    C -->|Không| E["Số resource đang dùng tăng"]
    E --> F["Chạm quota hoặc giới hạn"]
    F --> G["Acquire thất bại / latency tăng / service suy giảm"]
~~~

### Vì sao tăng giới hạn không phải lúc nào cũng là giải pháp?

Tăng quota có thể trì hoãn lỗi nhưng không xử lý leak hoặc vòng đời sai. Nếu mỗi request rò một handle, hệ thống cuối cùng vẫn cạn tài nguyên; chỉ mất nhiều thời gian hơn.

Trước khi tăng giới hạn, cần kiểm tra:

- Resource count có giảm sau khi request hoàn tất không?
- Có đường lỗi nào bỏ qua cleanup không?
- Pool có tài nguyên bị giữ quá lâu không?
- Có worker/callback không bao giờ kết thúc không?
- Tải hợp lệ có vượt capacity thiết kế không?

## 20. Resource budget và giới hạn concurrency

Một ứng dụng có thể chủ động giới hạn số tài nguyên đang sử dụng:

- Semaphore giới hạn số operation đồng thời.
- Connection pool giới hạn số kết nối.
- Worker pool giới hạn số thread.
- Bounded queue giới hạn công việc pending.
- Memory budget giới hạn buffer hoặc cache.

Resource budget giúp tránh việc mỗi request tự tạo tài nguyên không giới hạn.

Ví dụ, nếu mỗi request mở một connection mới và có hàng nghìn request đồng thời, số socket có thể tăng đột biến. Dùng connection pool và giới hạn concurrency giúp kiểm soát số tài nguyên thực tế.

Tuy nhiên, giới hạn quá thấp có thể gây queueing và timeout. Cần đo throughput, latency, utilization và thời gian giữ resource để chọn mức phù hợp.

## 21. Close, shutdown, release và destroy không đồng nghĩa

Tên gọi có thể gần nhau nhưng semantics khác nhau:

| Thao tác | Ý nghĩa thường gặp |
| --- | --- |
| **close** | Đóng handle hoặc kênh truy cập |
| **shutdown** | Yêu cầu thành phần ngừng hoạt động hoặc kết thúc một phần giao tiếp |
| **release** | Trả quyền sử dụng hoặc tài nguyên về owner/pool |
| **destroy** | Hủy object/context và giải phóng state nội bộ |
| **unregister** | Hủy đăng ký callback/subscription |
| **cancel** | Yêu cầu dừng công việc đang chờ hoặc đang chạy |
| **join/wait completion** | Chờ thread/task/callback hoàn tất |
| **commit/rollback** | Kết thúc transaction theo kết quả mong muốn |

Một lifecycle có thể cần nhiều bước:

~~~text
stop_accepting_new_work()
cancel_pending_operations()
wait_for_active_operations()
flush_or_commit_if_required()
close_handles()
destroy_context()
~~~

Không thay thế mọi bước bằng một lời gọi close nếu hợp đồng yêu cầu shutdown, drain, join hoặc destroy riêng.

## 22. Close theo thứ tự phụ thuộc

Một hệ thống có thể tạo dependency graph:

~~~text
Application context
    -> Worker pool
        -> Work queue
    -> Network client
        -> Connection pool
            -> Socket
    -> Callback registration
        -> User context
~~~

Trước khi destroy application context:

- Ngừng enqueue việc mới.
- Dừng và join worker.
- Đóng connection trong pool.
- Unregister callback và chờ callback không còn chạy.
- Chỉ sau đó mới giải phóng user context và state dùng chung.

Quy tắc tổng quát là giải phóng consumer trước provider: thành phần phụ thuộc vào tài nguyên phải dừng trước tài nguyên mà nó đang dùng.

## 23. Ghi nhận ownership bằng cấu trúc rõ ràng

Một cách thực hành là tạo bảng theo dõi resource:

| Resource | Được tạo/acquire ở đâu | Owner | Người dùng | Kết thúc bằng | Điều kiện release |
| --- | --- | --- | --- | --- | --- |
| File handle | load_config | Config loader | Parser | close | Parse xong |
| Socket | client_connect | Network client | I/O worker | shutdown + close | Không còn I/O |
| Buffer | allocate_request | Request context | Async writer | free | Completion đã xác nhận |
| Subscription | subscribe_events | Event manager | Callback | unsubscribe + wait | Không còn callback chạy |
| Pool connection | pool.acquire | Pool | Request scope | pool.release | Request không còn dùng |

Bảng này hữu ích khi review API hoặc điều tra leak. Với hệ thống lớn, có thể duy trì metadata tương đương trong code, tracing hoặc resource registry.

### Resource ledger

Một resource ledger là danh sách hoặc cơ chế quan sát các tài nguyên đang được giữ. Mỗi entry có thể lưu:

- Resource ID hoặc handle.
- Loại tài nguyên.
- Thời điểm acquire.
- Owner/context.
- Trạng thái hiện tại.
- Stack hoặc operation tạo ra nó nếu công cụ hỗ trợ.
- Thời điểm release.

Ledger giúp tìm resource tồn tại quá lâu, nhưng bản thân ledger cũng tiêu tốn memory và cần tránh giữ reference làm thay đổi lifetime của tài nguyên được theo dõi.

## 24. Đo lường và chẩn đoán

Nên theo dõi cả số lượng resource hiện tại và tốc độ tạo/giải phóng:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Open resource count** | Số handle/resource đang mở |
| **Acquire rate** | Tốc độ tạo hoặc lấy resource |
| **Release rate** | Tốc độ trả hoặc giải phóng resource |
| **Outstanding resource count** | Số resource chưa được release |
| **Resource age** | Thời gian resource đã được giữ |
| **Pool utilization** | Tỷ lệ resource đang được mượn |
| **Acquire wait / timeout** | Thời gian chờ và số lần acquire thất bại |
| **Close failure count** | Số lần cleanup báo lỗi |
| **Active callback/worker count** | Công việc còn giữ resource |
| **Shutdown duration** | Thời gian drain và cleanup |
| **Quota / limit headroom** | Khoảng cách tới giới hạn |

### Quy trình điều tra resource leak

1. Xác định loại resource đang tăng.
2. Đo số lượng trước và sau một chu kỳ thao tác.
3. Xác định nơi acquire/create và nơi release tương ứng.
4. Kiểm tra các nhánh lỗi, timeout, cancellation và early return.
5. Kiểm tra resource có bị giữ bởi pool, cache, callback hoặc worker không.
6. Kiểm tra nhiều owner có thể cùng close hoặc cùng giữ reference không.
7. Kiểm tra cleanup có thực sự hoàn tất hay chỉ gửi yêu cầu cancel.
8. So sánh resource age và outstanding count theo thời gian.
9. Dùng handle inspector, profiler, leak detector hoặc tracing phù hợp nền tảng.

Nếu acquire rate cao hơn release rate trong thời gian dài, số resource outstanding sẽ tăng. Nếu hai tốc độ cân bằng nhưng resource age tăng, có thể có một nhóm resource bị giữ quá lâu trong khi các resource khác vẫn được đóng bình thường.

## 25. Kiểm thử vòng đời tài nguyên

Một bài kiểm thử tốt cần xác minh không chỉ kết quả nghiệp vụ mà cả việc resource được release đúng.

Các trường hợp nên kiểm tra:

- Đường thành công bình thường.
- Lỗi ngay sau acquire đầu tiên.
- Lỗi sau khi đã tạo nhiều resource.
- Exception hoặc early return giữa chừng.
- Timeout và cancellation.
- Callback đến muộn sau khi unregister.
- Worker đang chạy trong lúc shutdown.
- Hai thread cùng yêu cầu close.
- Acquire từ pool rồi quên release.
- Close báo lỗi.
- Initialize được gọi đồng thời.
- Shutdown được gọi khi chưa initialize hoặc đã shutdown.

### Invariant hữu ích

- Mỗi resource owned được release đúng một lần theo hợp đồng.
- Borrowed resource không bị borrower tự ý close.
- Không operation mới bắt đầu sau khi context chuyển sang stopping.
- Không release buffer khi I/O vẫn còn dùng.
- Không destroy context khi worker/callback còn truy cập.
- Sau shutdown thành công, số resource do context sở hữu trở về mức dự kiến.
- Khi acquire thất bại giữa chừng, mọi resource đã tạo trước đó được cleanup.

Không nên chỉ kiểm tra số handle tại một thời điểm. Hãy kiểm tra sau nhiều chu kỳ và sau các nhánh lỗi để phát hiện leak tích lũy.

## 26. Ví dụ thực tế

### Ví dụ A — Mở file để phân tích

Ứng dụng mở file, tạo parser dùng file và tạo iterator dùng parser. Khi phân tích xong, iterator được hủy trước, parser được hủy sau, rồi file mới được đóng.

Nếu parser giữ view vào file buffer, đóng file trước parser có thể làm parser sử dụng dữ liệu không còn hợp lệ.

### Ví dụ B — Socket và thao tác I/O bất đồng bộ

Client tạo socket, gửi request bất đồng bộ và đăng ký completion callback. Socket và buffer phải sống tới khi completion/cancellation xác nhận thao tác đã dừng sử dụng chúng. Sau đó client mới close socket và giải phóng buffer theo ownership.

### Ví dụ C — Pool connection

Request acquire một connection từ pool, chạy truy vấn rồi release connection về pool. Caller không destroy connection. Nếu truy vấn làm connection hỏng, caller báo pool loại bỏ connection thay vì trả lại như connection khỏe.

### Ví dụ D — Subscription callback

Một service subscribe event và callback giữ reference tới context. Khi shutdown, service unsubscribe, chờ callback đang chạy hoàn tất, rồi mới destroy context. Nếu chỉ unsubscribe mà không đợi callback, callback pending có thể truy cập context đã giải phóng.

### Ví dụ E — Khởi tạo thất bại giữa chừng

Một service mở log, tạo queue và start worker nhưng không mở được socket. Nó phải stop/join worker, destroy queue rồi close log. Nếu chỉ trả lỗi, lần khởi tạo tiếp theo có thể tạo thêm worker và handle bị rò.

### Ví dụ F — Cạn file handle

Một server mở file cho mỗi request nhưng một nhánh parse lỗi trả về trước khi close. Sau nhiều request lỗi, open handle count tăng tới quota và request mới không mở được file.

Fix cần đặt cleanup ở phạm vi bảo đảm mọi đường thoát đều chạy, sau đó kiểm thử cả nhánh lỗi.

## 27. Nguyên tắc thực hành

1. **Xác định resource:** nhận diện thứ gì có vòng đời hoặc giới hạn riêng.
2. **Ghi rõ owner:** biết ai có quyền và nghĩa vụ release.
3. **Ghép cặp acquire/release:** lưu lại thao tác kết thúc tương ứng ngay khi tạo resource.
4. **Phân biệt owned và borrowed:** không close tài nguyên chỉ được mượn.
5. **Chuyển ownership tường minh:** sau transfer, chỉ owner mới release.
6. **Cleanup trên mọi đường thoát:** thành công, lỗi, timeout, cancellation và exception.
7. **Giải phóng theo dependency:** consumer dừng trước provider; thường theo thứ tự ngược lúc tạo.
8. **Không close mù quáng:** biết trạng thái và semantics của handle trước khi release.
9. **Chờ async completion:** giữ buffer, socket và context tới khi không còn thao tác sử dụng.
10. **Phối hợp thread:** không close khi thread khác còn dùng mà không có synchronization.
11. **Trả resource về đúng nơi:** pool lease phải release về pool, không tự destroy.
12. **Kiểm tra lỗi cleanup:** close/flush/commit cũng có thể thất bại.
13. **Giới hạn concurrency:** dùng pool, semaphore và bounded queue để kiểm soát resource budget.
14. **Đo outstanding resource:** theo dõi acquire/release rate, resource age và quota headroom.
15. **Kiểm thử nhánh lỗi:** đặc biệt partial initialization, callback muộn và shutdown đồng thời.

## 28. Bài tập tự kiểm tra

**Câu 1.** Vì sao một file đang mở được xem là tài nguyên chứ không chỉ là dữ liệu?

**Gợi ý trả lời:** Nó giữ một handle và trạng thái truy cập do hệ điều hành quản lý, tiêu thụ giới hạn và cần được đóng theo hợp đồng.

**Câu 2.** Borrowed resource khác owned resource như thế nào?

**Gợi ý trả lời:** Borrower chỉ được dùng tạm và không chịu trách nhiệm destroy; owner phải giữ lifetime và release đúng lúc.

**Câu 3.** Vì sao tài nguyên phụ thuộc nhau thường được giải phóng theo thứ tự ngược lúc tạo?

**Gợi ý trả lời:** Consumer cần tài nguyên provider để cleanup; giải phóng consumer trước giúp tránh provider biến mất khi còn được sử dụng.

**Câu 4.** Nếu khởi tạo tạo được ba tài nguyên rồi thất bại ở bước thứ tư, cần làm gì?

**Gợi ý trả lời:** Cleanup các tài nguyên đã tạo thành công theo thứ tự phụ thuộc và đưa object về trạng thái nhất quán.

**Câu 5.** Close có luôn an toàn nếu gọi hai lần không?

**Gợi ý trả lời:** Không. Semantics phụ thuộc API; handle có thể được tái sử dụng, nên cần theo dõi trạng thái và bảo đảm mỗi owner release đúng một lần.

**Câu 6.** Vì sao không được giải phóng buffer ngay sau khi khởi chạy async I/O?

**Gợi ý trả lời:** I/O có thể vẫn đang đọc buffer; phải giữ lifetime tới khi completion/cancellation xác nhận không còn sử dụng.

**Câu 7.** Release một connection mượn từ pool có giống close socket không?

**Gợi ý trả lời:** Không. Release thường trả connection về pool; pool quyết định tái sử dụng hay đóng nó.

**Câu 8.** Vì sao unsubscribe chưa chắc cho phép destroy callback context ngay?

**Gợi ý trả lời:** Callback có thể đã pending hoặc đang chạy; cần chờ completion theo semantics của API.

**Câu 9.** Khi open handle count tăng liên tục, nên kiểm tra gì trước khi tăng quota?

**Gợi ý trả lời:** Kiểm tra acquire/release pairing, các nhánh lỗi, resource age, callback/worker giữ handle và pool/cache có giữ tài nguyên có chủ đích không.

## 29. Ghi nhớ

Tài nguyên runtime có vòng đời và giới hạn: cần xác định **ai tạo, ai sở hữu, ai mượn, ai sử dụng và ai giải phóng**. Mỗi thao tác acquire/open/create/register cần có đường kết thúc phù hợp như release, close, destroy, unregister, cancel, join, commit hoặc rollback. Những thao tác này không thay thế lẫn nhau; hãy dùng đúng semantics của API.

Cleanup phải chạy trên mọi đường thoát, kể cả lỗi giữa chừng, timeout và cancellation. Giải phóng consumer trước provider, giữ tài nguyên sống tới khi mọi thao tác bất đồng bộ kết thúc, và phối hợp các thread trước khi close. **Theo dõi resource count, tuổi tài nguyên và quota headroom** để phát hiện leak hoặc cạn tài nguyên trước khi hệ thống suy giảm. Tăng giới hạn không thay thế việc sửa ownership và cleanup sai.
