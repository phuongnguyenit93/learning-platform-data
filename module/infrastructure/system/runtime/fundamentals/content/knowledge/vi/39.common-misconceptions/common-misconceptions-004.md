# GC không bảo đảm loại bỏ mọi dạng rò rỉ tài nguyên

## 1. Vì sao có Garbage Collection mà chương trình vẫn rò rỉ tài nguyên?

Garbage Collection (GC, cơ chế thu gom rác) giúp runtime thu hồi bộ nhớ được quản lý khi đối tượng không còn có thể được chương trình truy cập theo quy tắc của runtime. Điều đó rất hữu ích, nhưng không có nghĩa GC tự động giải phóng mọi thứ mà chương trình đã mở, cấp phát hoặc đăng ký.

Một đối tượng có thể vẫn còn được tham chiếu dù ứng dụng không còn cần nó. Khi đó GC phải xem đối tượng là còn sống và không thể thu hồi. Ngược lại, một object wrapper có thể bị thu gom trong khi tài nguyên native hoặc tài nguyên bên ngoài mà nó đại diện cần một thao tác giải phóng riêng. File descriptor, socket, connection, transaction, lock, timer, subscription và GPU resource đều có vòng đời riêng.

Ví dụ, một service mở connection tới database rồi quên trả connection về pool. Object đại diện connection vẫn được giữ trong một collection hoặc callback. GC nhìn thấy object còn reachable nên không thu hồi. Dù object wrapper cuối cùng trở thành unreachable, thời điểm GC chạy và thời điểm finalizer được gọi cũng không phải một cam kết cleanup đúng hạn.

Vì vậy, cần phân biệt **thu hồi bộ nhớ managed**, **giải phóng tài nguyên ngoài heap** và **kết thúc quyền sở hữu tài nguyên**. GC hỗ trợ phần thứ nhất; chương trình và runtime vẫn cần thiết kế ownership, cleanup và giới hạn tài nguyên cho các phần còn lại.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này giải thích giới hạn của GC trong việc xử lý memory leak và resource leak, áp dụng cho service, process, worker, thư viện, ứng dụng desktop, hệ thống nhúng và phần mềm phân tán.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích GC thu hồi loại bộ nhớ nào và điều kiện nào khiến một object được xem là garbage.
2. Phân biệt managed memory leak, native memory leak và resource leak.
3. Hiểu vì sao object còn reachable có thể giữ tài nguyên vô thời hạn.
4. Hiểu vì sao finalizer hoặc cleanup dựa vào GC không bảo đảm giải phóng đúng thời điểm.
5. Nhận diện leak của file, socket, connection, lock, timer, subscription và device resource.
6. Thiết kế ownership và deterministic cleanup.
7. Phân biệt leak với cache, pool và resource retention có chủ đích.
8. Theo dõi tài nguyên bằng metric, ownership, timeout và stress test.

## 2. GC thực sự làm gì?

GC là một cơ chế quản lý bộ nhớ tự động. Tùy runtime, collector có thể xác định object còn được sử dụng thông qua reachability, reference count, tracing hoặc sự kết hợp của nhiều kỹ thuật.

Với tracing GC phổ biến, collector bắt đầu từ các **GC roots** rồi lần theo các tham chiếu để tìm object còn reachable. Object không được đánh dấu là reachable có thể được thu hồi ở một chu kỳ phù hợp.

~~~text
GC roots
   |
   +----> Object A ----> Object B
   |
   +----> Object C

Object D ----> Object E

A, B, C: reachable từ roots
D, E: không reachable từ roots
~~~

Sơ đồ chỉ mô tả ý tưởng tracing. Các runtime có thể dùng thuật toán và cấu trúc khác nhau.

### 2.1. GC quản lý vùng bộ nhớ do runtime quản lý

GC thường quản lý managed heap hoặc những vùng cấp phát thuộc phạm vi collector. Nó không tự động quản lý mọi byte mà process sử dụng.

### 2.2. GC roots

Roots có thể bao gồm stack đang hoạt động, register được runtime nhận diện, global/static reference, handle do runtime giữ và các vùng tham chiếu đặc biệt. Nếu một object còn đường đi từ root, collector thường phải xem nó là reachable.

### 2.3. Reachable không đồng nghĩa còn hữu ích

Một object có thể còn được tham chiếu bởi cache, event listener, global registry hoặc closure dù nghiệp vụ đã kết thúc. GC không biết object đó còn hữu ích về mặt nghiệp vụ hay không.

### 2.4. Unreachable không đồng nghĩa được giải phóng ngay

Object không còn reachable có thể đợi tới chu kỳ GC phù hợp. Collector có thể trì hoãn để giảm chi phí, tối ưu throughput hoặc chờ memory pressure.

### 2.5. GC không hiểu ownership nghiệp vụ

Collector không biết connection cần được trả về pool sau request nào, file cần đóng sau thao tác nào hoặc subscription cần hủy khi component nào ngừng hoạt động. Những quy tắc đó phải được biểu diễn trong thiết kế chương trình.

## 3. Phân biệt memory leak và resource leak

Hai khái niệm liên quan nhưng không đồng nghĩa.

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| Managed memory leak | Object không còn cần nhưng vẫn reachable | Cache giữ object cũ vô thời hạn |
| Native memory leak | Bộ nhớ ngoài managed heap không được giải phóng | Thư viện native cấp phát buffer rồi mất pointer để giải phóng |
| OS resource leak | Handle/tài nguyên hệ điều hành không được đóng | File descriptor hoặc socket bị giữ |
| External resource leak | Tài nguyên do service khác quản lý không được trả hoặc kết thúc | Database connection hoặc transaction còn mở |
| Logical retention | Tài nguyên vẫn được giữ do policy hoặc ownership không rõ | Subscription còn đăng ký sau khi component đóng |

### 3.1. Memory leak có thể không làm RSS tăng ngay

Allocator có thể giữ vùng nhớ đã dùng để tái sử dụng, hoặc collector chưa thu gom ngay. Vì vậy, RSS không nhất thiết giảm ngay sau khi object được giải phóng.

### 3.2. Resource leak có thể xảy ra khi heap ổn định

Một process có thể giữ số lượng socket, file handle hoặc connection tăng dần trong khi managed heap gần như không đổi.

### 3.3. Memory leak có thể gây resource leak gián tiếp

Nếu object wrapper giữ connection hoặc file handle, việc object bị giữ reachable có thể khiến tài nguyên ngoài heap cũng bị giữ.

### 3.4. Resource leak có thể không phải memory leak

Một transaction mở lâu có thể giữ lock ở database nhưng chỉ chiếm ít bộ nhớ trong process. Tác động có thể là contention hoặc cạn connection pool chứ không phải heap exhaustion.

## 4. Ngộ nhận: “Object không dùng nữa thì GC sẽ thu gom”

GC không thể biết ý định của người viết chương trình. Nó chỉ dựa vào quy tắc quản lý bộ nhớ của runtime.

### 4.1. Object còn trong global collection

Một registry toàn cục giữ reference tới object sẽ làm object reachable. Dù ứng dụng không còn dùng object đó, GC vẫn không được phép thu gom theo reachability.

### 4.2. Object còn trong cache

Cache không có capacity, TTL hoặc eviction policy có thể giữ mọi object đã từng được thêm vào. Đây là retention do thiết kế cache, không phải GC bị lỗi.

### 4.3. Object còn trong event listener

Một publisher giữ callback, callback giữ object của component. Nếu component không unsubscribe, cả object graph có thể còn reachable.

### 4.4. Object còn trong timer hoặc scheduler queue

Timer chưa hủy có thể giữ callback và state liên quan. Một tác vụ được lên lịch lặp lại nhưng không còn cần thiết vẫn có thể giữ object sống.

### 4.5. Object còn trong thread-local hoặc task context

Thread-local storage, execution context hoặc continuation có thể giữ reference lâu hơn vòng đời request nếu không xóa hoặc kết thúc đúng cách.

## 5. Ngộ nhận: “GC sẽ tự đóng file, socket và connection”

GC thu hồi bộ nhớ managed. Tài nguyên ngoài heap cần được đóng hoặc trả theo API và contract của tài nguyên đó.

### 5.1. File handle

Đóng file giúp flush dữ liệu, giải phóng handle và cho phép tiến trình khác truy cập hoặc thay thế file theo semantics của hệ điều hành. Chỉ bỏ reference tới wrapper không phải cách đóng file đáng tin cậy.

### 5.2. Socket

Socket có trạng thái giao thức, buffer và tài nguyên kernel. Cần đóng socket hoặc thực hiện shutdown theo contract để giải phóng tài nguyên và kết thúc giao tiếp đúng cách.

### 5.3. Database connection

Connection thường cần được trả về pool hoặc đóng. Nếu bỏ quên, pool có thể cạn dù request đã kết thúc và object nghiệp vụ không còn cần thiết.

### 5.4. Transaction

Transaction mở lâu có thể giữ lock, snapshot hoặc resource ở database. Cần commit hoặc rollback theo contract; GC không thể quyết định kết quả nghiệp vụ thay ứng dụng.

### 5.5. File lock và semaphore

Lock hoặc permit cần được release theo ownership. Một số cơ chế có thể tự giải phóng khi process chết, nhưng không nên dựa vào điều đó để quản lý vòng đời bình thường.

## 6. Ngộ nhận: “Finalizer chạy thì mọi resource sẽ được giải phóng”

Một số runtime hỗ trợ finalizer, destructor được gọi bởi collector, cleanup callback hoặc cơ chế tương tự. Đây là cơ chế dự phòng có giới hạn, không phải thay thế cho cleanup xác định thời điểm.

### 6.1. Thời điểm finalizer không xác định

Collector có thể chạy sau một khoảng thời gian không dự đoán được. Finalizer cũng có thể được xử lý trên hàng đợi riêng, sau khi object đã được phát hiện unreachable.

### 6.2. Finalizer có thể chạy rất muộn

Nếu process còn nhiều memory headroom, GC có thể không chạy sớm. Một số resource như file handle hoặc connection pool có thể cạn trước khi collector quyết định thu gom object wrapper.

### 6.3. Finalizer có thể không chạy

Process có thể bị terminate, crash hoặc tắt máy trước khi cleanup callback được thực thi. Runtime cũng có thể có shutdown policy không bảo đảm finalizer chạy cho mọi object.

### 6.4. Finalizer có thể bị lỗi hoặc treo

Finalizer làm công việc chậm, block hoặc phát sinh exception có thể trì hoãn cleanup của object khác hoặc gây hành vi khó dự đoán. Không nên đặt logic nghiệp vụ quan trọng trong finalizer.

### 6.5. Finalizer không biết thời điểm nghiệp vụ kết thúc

Một connection cần trả ngay sau request, một transaction cần kết thúc trước khi trả response hoặc một file cần flush trước khi báo thành công. Finalizer không có đủ ngữ cảnh để quyết định các mốc này.

### 6.6. Dùng finalizer như safety net

Nếu runtime cung cấp cơ chế fallback cleanup, nó có thể giúp giảm hậu quả khi code quên giải phóng. Nhưng ứng dụng vẫn phải gọi cleanup tường minh và theo dõi resource leak.

## 7. Ngộ nhận: “GC sẽ thu gom object cycle nên không thể leak”

Khả năng xử lý cycle phụ thuộc cơ chế quản lý bộ nhớ, nhưng ngay cả tracing GC thu gom được cycle cũng không loại bỏ mọi leak.

### 7.1. Cycle không tự động là leak

Trong tracing GC, hai object tham chiếu lẫn nhau nhưng không còn đường tới GC root vẫn có thể được thu gom.

### 7.2. Cycle vẫn có thể reachable

Nếu một object trong cycle được giữ bởi global registry, event publisher hoặc cache, cả cycle có thể vẫn reachable.

### 7.3. Reference counting có đặc điểm khác

Một số hệ thống quản lý bộ nhớ dựa trên reference counting có thể gặp vấn đề với cycle nếu không có cơ chế bổ sung. Không nên áp dụng giả định của tracing GC cho mọi runtime.

### 7.4. External resource vẫn cần cleanup

Ngay cả khi collector thu gom được cycle, thời điểm thu gom không phải mốc giải phóng resource xác định. Cycle không phải vấn đề duy nhất cần giải quyết.

## 8. Native memory nằm ngoài phạm vi GC

Một process có thể dùng memory thông qua allocator native, thư viện hệ thống, driver, memory mapping hoặc API thiết bị.

### 8.1. Native allocation

Thư viện có thể cấp phát buffer ở native heap. Object managed chỉ giữ một pointer hoặc handle tới vùng nhớ đó. Nếu native allocation không được giải phóng, GC có thể không biết lượng memory ngoài heap đang bị giữ.

### 8.2. Wrapper object

Wrapper managed có thể đại diện một native object. Thu gom wrapper không tự động bảo đảm native resource được release đúng lúc, trừ khi runtime/API có cơ chế ownership và cleanup được định nghĩa rõ.

### 8.3. Memory mapping

Mapped file hoặc shared memory có thể chiếm address space và tài nguyên hệ điều hành. Cần unmap/detach theo API tương ứng.

### 8.4. GPU và accelerator

GPU buffer, command queue, device context hoặc accelerator handle có thể được quản lý ngoài managed heap. Cần release theo API của thiết bị và chú ý đồng bộ với công việc đang chạy.

### 8.5. Đo native memory riêng

Nếu RSS tăng nhưng managed heap ổn định, cần xem native allocation, mapping, thread stack, library cache và memory accounting của process/container.

## 9. Rò rỉ file, socket và handle

File descriptor hoặc handle thường là tài nguyên hữu hạn. Không đóng đúng lúc có thể khiến những thao tác mở mới thất bại.

### 9.1. File descriptor leak

Mỗi lần mở file mà không đóng có thể giữ một descriptor. Khi chạm giới hạn process, thao tác mở file, pipe hoặc socket mới có thể thất bại.

### 9.2. Socket leak

Socket không được đóng có thể giữ kernel state, buffer và connection ở trạng thái không mong muốn. Đầu bên kia cũng có thể tiếp tục giữ tài nguyên.

### 9.3. Handle leak

Trên hệ điều hành có handle model, process có thể giữ handle tới file, process, event, registry object hoặc thiết bị. Theo dõi số handle và nơi tạo/đóng.

### 9.4. Close đúng cả error path

Cleanup phải chạy khi thao tác thành công, thất bại, timeout hoặc bị cancel. Chỉ đóng ở cuối nhánh thành công sẽ để rò rỉ trong error path.

### 9.5. Close không nhất thiết đồng nghĩa dữ liệu đã bền vững

Với file hoặc storage, cần phân biệt đóng handle, flush buffer và durability. Nếu contract yêu cầu dữ liệu bền vững, phải dùng thao tác đồng bộ phù hợp trước khi báo hoàn tất.

## 10. Rò rỉ connection, transaction và resource từ service ngoài

Tài nguyên do database, broker hoặc remote service quản lý có thể tồn tại độc lập với object trong process.

### 10.1. Connection pool exhaustion

Nếu caller mượn connection nhưng không trả, số connection available giảm. Request mới phải chờ hoặc timeout dù process vẫn còn memory.

### 10.2. Transaction mở lâu

Transaction có thể giữ lock, version snapshot hoặc log resource. Một transaction không được commit/rollback có thể ảnh hưởng workload khác.

### 10.3. Message lease

Consumer nhận lease hoặc visibility timeout nhưng không acknowledge hoặc release đúng lúc có thể khiến message bị giữ, giao lại hoặc xử lý lặp.

### 10.4. Remote session

Session ở service ngoài có thể giữ state cho tới khi close, logout hoặc hết TTL. Mất reference phía client không tự gửi thông điệp kết thúc session.

### 10.5. Timeout không tự giải phóng mọi resource

Caller timeout chỉ kết thúc việc chờ ở một lớp. Operation ở lớp dưới có thể vẫn chạy và giữ connection/socket/transaction. Cần truyền cancellation và cleanup xuyên qua các tầng.

## 11. Rò rỉ thread, timer và subscription

Không chỉ memory và file handle mới có thể rò rỉ. Các đăng ký và hoạt động nền cũng có vòng đời.

### 11.1. Thread leak

Thread được tạo nhưng không kết thúc có thể giữ stack, thread-local data, handle và execution context. Số thread tăng dần làm tăng memory và scheduler overhead.

### 11.2. Timer leak

Timer hoặc scheduled task lặp lại có thể giữ callback và object graph. Nếu component bị hủy nhưng timer không bị cancel, callback vẫn có thể chạy hoặc giữ reference.

### 11.3. Event subscription leak

Publisher sống lâu giữ subscriber qua callback. Subscriber tưởng đã hết vòng đời nhưng không unsubscribe, khiến cả object graph còn reachable.

### 11.4. Callback và continuation

Task queue hoặc future có thể giữ continuation chưa được giải quyết. Nếu event không bao giờ đến hoặc cancellation không xóa continuation, state liên quan có thể bị giữ lâu.

### 11.5. Listener registration

Đăng ký handler nhiều lần nhưng chỉ gỡ một lần có thể tạo duplicate callback, giữ object và tăng công việc xử lý.

## 12. Vì sao GC không biết tài nguyên đã hết hạn về mặt nghiệp vụ?

GC đánh giá khả năng truy cập bộ nhớ, không đánh giá tính hợp lệ của quyền sở hữu tài nguyên.

### 12.1. Request đã kết thúc nhưng object còn trong cache

Object request có thể đã hết ý nghĩa nhưng cache giữ nó để tái sử dụng. GC không thể tự quyết định cache entry đã hết TTL hoặc nên eviction.

### 12.2. Component đã đóng nhưng publisher còn giữ callback

Component đã bị remove khỏi giao diện, nhưng event publisher vẫn giữ callback. GC nhìn thấy reference và giữ object.

### 12.3. Transaction không còn được caller chờ

Caller đã timeout nhưng transaction ở server vẫn mở. GC của client không thể kết thúc transaction trên server nếu không gửi protocol cleanup.

### 12.4. Lock không có vòng đời object đơn giản

Lock hoặc lease có thể thuộc một hệ thống khác. Mất object wrapper không thay thế thao tác unlock/release theo contract.

### 12.5. Resource có thể cần cleanup trước khi object mất reference

File cần flush trước khi ứng dụng báo thành công. Connection cần trả pool trước khi request hoàn tất. Những yêu cầu này đòi hỏi cleanup tường minh tại đúng ranh giới.

## 13. Deterministic cleanup: giải phóng tài nguyên đúng thời điểm

Deterministic cleanup là thiết kế sao cho tài nguyên được release tại một mốc rõ ràng trong luồng điều khiển, thay vì chờ collector quyết định.

### 13.1. Acquire và release theo cặp

Mỗi thao tác acquire resource cần một đường release tương ứng. Nên xác định rõ component nào sở hữu tài nguyên và ai chịu trách nhiệm kết thúc ownership.

### 13.2. Scope-bound lifetime

Nếu có thể, giới hạn tài nguyên trong một scope: bắt đầu khi vào scope và được release khi rời scope, kể cả khi có lỗi hoặc cancellation.

### 13.3. Cleanup trong mọi đường thoát

Cleanup phải xử lý success, error, timeout, cancellation và exception. Có thể dùng finally, defer, RAII, context manager hoặc cơ chế tương đương tùy runtime/platform.

### 13.4. Cleanup idempotent

Gọi cleanup nhiều lần không nên làm hỏng trạng thái. Một thao tác close/release idempotent giúp xử lý nhiều đường shutdown hoặc error an toàn hơn, nếu API hỗ trợ.

### 13.5. Ownership transfer

Nếu resource được chuyển từ component A sang B, phải xác định thời điểm chuyển quyền sở hữu. Sau transfer, A không nên tiếp tục close resource mà B đang dùng.

### 13.6. Cleanup có deadline

Đóng network hoặc dependency có thể bị block. Cần có timeout và policy rõ để cleanup không giữ process shutdown vô hạn.

## 14. Mẫu quản lý resource theo scope

Một mẫu khái niệm:

~~~text
resource = acquire()
try:
    use(resource)
finally:
    release(resource)
~~~

Tên hàm chỉ là pseudocode, không gắn với ngôn ngữ cụ thể.

### 14.1. Vì sao cần finally hoặc cơ chế tương đương?

Nếu use(resource) phát sinh lỗi, luồng điều khiển vẫn phải đi qua cleanup. Nếu chỉ release ở cuối nhánh thành công, lỗi giữa chừng sẽ làm rò rỉ.

### 14.2. Nhiều resource

Nếu mở nhiều resource liên tiếp, cần cleanup theo thứ tự phù hợp, thường là reverse acquisition order khi dependency lồng nhau.

### 14.3. Cleanup có thể phát sinh lỗi

Không để lỗi cleanup che mất lỗi chính mà không ghi nhận. Có thể lưu lỗi chính và lỗi cleanup riêng, tùy contract.

### 14.4. Async cleanup

Một số resource cần thao tác đóng bất đồng bộ. Phải chờ cleanup hoàn tất hoặc có cơ chế đảm bảo ownership vẫn được giữ cho tới khi close kết thúc.

### 14.5. Process shutdown

Shutdown có kiểm soát nên ngừng nhận công việc mới, drain/cancel công việc đang chạy, release resource theo thứ tự và chỉ sau đó kết thúc process.

## 15. Ownership: ai chịu trách nhiệm giải phóng?

Resource leak thường xuất hiện khi quyền sở hữu không rõ hoặc bị chia sẻ mà không có contract.

### 15.1. Single owner

Một component sở hữu resource và chịu trách nhiệm close. Component khác chỉ mượn hoặc sử dụng trong thời gian được cho phép.

### 15.2. Borrowed reference

Component mượn resource không được tự ý giải phóng nếu ownership vẫn thuộc caller. Contract cần nói rõ resource có còn hợp lệ sau khi hàm trả về hay không.

### 15.3. Shared ownership

Nếu nhiều component cùng dùng resource, cần quy tắc reference counting, lease, owner coordinator hoặc shared lifetime. Không nên để mọi component tự đoán lúc nào được close.

### 15.4. Ownership transfer

API nhận resource có thể tiếp nhận ownership hoặc chỉ mượn. Tên hàm và tài liệu cần làm rõ để tránh caller và callee cùng close hoặc cùng nghĩ bên kia sẽ close.

### 15.5. Ownership của external resource

Connection pool có thể sở hữu physical connection, còn request chỉ sở hữu lease tạm thời. Request cần trả lease, không tự đóng physical connection nếu contract yêu cầu return-to-pool.

## 16. Connection pool và resource pool không tự loại bỏ leak

Pool tái sử dụng tài nguyên để giảm chi phí tạo/hủy, nhưng pool cần quản lý lease và capacity.

### 16.1. Borrow/return

Mỗi lần borrow cần return đúng một lần. Nếu caller quên return, pool mất capacity dù physical connection vẫn mở.

### 16.2. Pool size không phải số resource đang dùng

Cần phân biệt tổng resource trong pool, active lease, idle resource, pending borrower và resource đang được tạo hoặc hủy.

### 16.3. Leak detection

Pool có thể ghi nhận lease duration và cảnh báo borrower giữ lâu bất thường. Cần kết hợp stack/operation ID để tìm nơi mượn không trả.

### 16.4. Pool có thể che giấu leak

Nếu pool tự tạo thêm connection khi borrower không trả, leak có thể biểu hiện thành connection count tăng thay vì pool exhaustion ngay lập tức. Giới hạn pool và theo dõi active count giúp phát hiện.

### 16.5. Eviction và idle timeout

Pool có thể đóng resource idle quá lâu, nhưng eviction không thể thu hồi một lease đang được đánh dấu active nếu ownership chưa được xử lý an toàn.

## 17. Cache và object retention

Cache giữ object reachable có chủ đích, nhưng cần policy để tránh tăng không giới hạn.

### 17.1. Capacity

Đặt giới hạn theo số entry, byte ước lượng hoặc chi phí resource. Chỉ giới hạn số entry có thể chưa đủ nếu kích thước mỗi entry khác nhau nhiều.

### 17.2. TTL

Time-to-live xác định thời gian entry được xem là hợp lệ. Cần biết TTL được kiểm tra khi đọc, eviction nền hay cả hai.

### 17.3. Eviction

Eviction loại entry theo policy như LRU, LFU hoặc policy riêng. Cần cân bằng memory, hit rate và chi phí tái tạo.

### 17.4. Weak reference

Weak reference có thể cho phép object bị GC thu gom khi không còn strong reference khác. Đây là công cụ hữu ích cho một số cache/registry, nhưng không thay thế capacity, TTL hoặc cleanup external resource.

### 17.5. Weak reference không bảo đảm resource được release ngay

Object có thể bị thu gom ở thời điểm không xác định. Nếu object sở hữu file, socket hoặc connection, vẫn cần deterministic cleanup.

### 17.6. Key cardinality

Cache key được tạo từ user ID, URL hoặc input không giới hạn có thể tăng cardinality vô hạn. Theo dõi số key mới và phân bố tuổi entry.

## 18. Cancellation, timeout và cleanup

Timeout và cancellation chỉ có hiệu lực nếu các tầng thực thi hợp tác xử lý chúng.

### 18.1. Caller timeout không tự dừng operation

Caller có thể ngừng chờ nhưng worker hoặc remote service vẫn tiếp tục. Cần truyền cancellation token, cancel message hoặc protocol tương ứng.

### 18.2. Cancellation cần đi qua dependency

Nếu task đang chờ database hoặc network, cancellation cần đóng/cancel operation phù hợp và release connection/lease. Chỉ đánh dấu task cancelled trong bộ nhớ có thể chưa đủ.

### 18.3. Cleanup khi cancel

Khi cancellation xảy ra, release lock, permit, buffer, subscription và temporary file theo contract. Không giải phóng resource khi operation con vẫn đang truy cập nó.

### 18.4. Timeout và lease

Lease có thời hạn giúp resource tự quay lại trạng thái có thể cấp phát khi owner mất liên lạc. Tuy nhiên, owner cũ có thể vẫn chạy; cần fencing token hoặc generation để ngăn thao tác stale.

### 18.5. Retry không thay cleanup

Retry một operation mà không release tài nguyên của attempt trước có thể nhân đôi connection, buffer hoặc transaction. Mỗi attempt cần vòng đời riêng.

## 19. GC pause, memory pressure và resource leak là ba vấn đề khác nhau

GC và resource leak có thể ảnh hưởng nhau nhưng không nên gộp thành một khái niệm.

### 19.1. GC pause

Collector tạm dừng hoặc làm chậm một phần execution để quản lý heap. Dấu hiệu có thể là pause time, allocation stall hoặc latency spike.

### 19.2. Memory pressure

Hệ điều hành hoặc runtime chịu sức ép bộ nhớ, dẫn tới reclaim, paging, GC thường xuyên hoặc allocation failure.

### 19.3. Resource leak

Resource leak là tài nguyên không được release đúng vòng đời. Nó có thể tồn tại dù GC pause rất thấp.

### 19.4. GC có thể làm lộ resource leak

Khi object wrapper bị giữ lâu hoặc finalizer backlog tăng, resource bên ngoài có thể tích tụ. Nhưng tăng tần suất GC không giải quyết được nguyên nhân ownership hoặc cleanup sai.

### 19.5. Ép GC không phải cách sửa leak

Buộc chạy GC có thể làm heap giảm nếu có garbage, nhưng không thể thu gom object còn reachable và không thể thay thao tác close/rollback/unsubscribe. Dùng forced GC như biện pháp khắc phục thường chỉ che triệu chứng.

## 20. Dấu hiệu nhận biết resource leak

Một số xu hướng đáng điều tra:

- File descriptor/handle count tăng theo thời gian.
- Connection active tăng nhưng số request đang chạy không tăng tương ứng.
- Pool pending borrower tăng và connection không được trả.
- Thread/timer/subscription count tăng sau mỗi lần tạo và hủy component.
- Native memory/RSS tăng dù managed heap ổn định.
- Transaction hoặc lock age tăng bất thường.
- Resource usage không giảm sau khi workload hoặc component đã kết thúc.

### 20.1. So sánh với baseline

Ghi nhận resource usage lúc idle, sau startup, dưới tải ổn định và sau khi tải kết thúc. Baseline giúp phân biệt pool/cache bình thường với mức tích lũy bất thường.

### 20.2. Đo creation và release

Nếu có thể, đếm số lần resource được tạo, acquire, release và close. Chênh lệch tăng dần giữa acquire và release là manh mối trực tiếp.

### 20.3. Đo tuổi resource

Resource tồn tại lâu có thể hợp lệ, ví dụ connection pool idle. Cần phân loại theo state và lease duration thay vì chỉ cảnh báo theo tuổi tuyệt đối.

### 20.4. Correlate với workload

So sánh resource count với request rate, active job, cache entries, process uptime và deployment event.

## 21. Công cụ quan sát và điều tra

Mỗi loại resource cần metric hoặc công cụ phù hợp.

| Resource | Quan sát | Bằng chứng sâu hơn |
| --- | --- | --- |
| Managed heap | Heap size, allocation rate, GC activity | Heap snapshot, object retention path |
| Native memory | RSS, private bytes, allocator statistics | Native allocation profile, memory map |
| File/handle | Open descriptor/handle count | Handle inventory, open/close trace |
| Socket | Connection state/count, socket age | Network socket table, connection trace |
| Database connection | Active/idle/pending, lease duration | Pool diagnostics, borrower stack |
| Thread | Thread count, creation rate, state | Thread dump, creation stack |
| Timer/subscription | Registered/active count | Registration ownership and lifecycle logs |
| Transaction/lock | Active count, age, waiters | Database/session diagnostics, lock graph |
| GPU/device resource | Device memory and active handles | Device/runtime profiler |

### 21.1. Heap snapshot

Heap snapshot giúp tìm object type tăng và đường reference giữ object. Nó không tự giải thích native allocation hoặc resource ở server bên ngoài.

### 21.2. Native memory profile

Native profiler hoặc allocator statistics giúp xác định allocation site ngoài managed heap. Cần khớp symbol và build tương ứng.

### 21.3. Open-handle inventory

Danh sách file/socket/handle đang mở có thể giúp nhận diện pattern lặp lại hoặc file không được đóng.

### 21.4. Ownership tracing

Ghi operation ID, owner ID, acquire time và release time giúp tìm component giữ resource quá lâu.

### 21.5. Telemetry overhead

Instrumentation quá chi tiết có thể tạo thêm allocation, lock hoặc I/O. Chọn sampling và cardinality phù hợp.

## 22. Thiết kế API để khó quên cleanup

API tốt làm rõ ownership và giúp người gọi sử dụng resource an toàn.

### 22.1. Resource scope rõ ràng

API có thể trả về scope hoặc lease mà caller phải kết thúc. Tài liệu cần nêu rõ resource được close hay return-to-pool khi scope kết thúc.

### 22.2. Naming rõ nghĩa

Tên như acquire/borrow/open và release/return/close nên phản ánh semantics. Close physical connection khác return pooled connection.

### 22.3. Không ẩn ownership

Hàm nhận resource cần ghi rõ nó tiếp nhận ownership, mượn tạm hay tạo bản sao. Ambiguous ownership thường dẫn tới double-close hoặc leak.

### 22.4. Structured concurrency

Nhóm task con trong một scope giúp parent biết khi nào công việc hoàn tất hoặc bị cancel. Khi scope kết thúc, task con cần được join/cancel theo policy trước khi resource liên quan được giải phóng.

### 22.5. Cleanup tự động theo scope

Context manager, RAII, defer hoặc structured resource scope có thể tự động chạy cleanup khi rời phạm vi. Đây là cleanup xác định theo luồng điều khiển, khác với chờ GC.

## 23. Khi nào có thể dựa vào GC?

GC phù hợp với managed memory của object không cần một hành động release có thời điểm nghiệp vụ cụ thể.

### 23.1. Object dữ liệu thuần

Object chứa dữ liệu ứng dụng và không sở hữu resource ngoài heap thường phù hợp với quản lý bộ nhớ tự động.

### 23.2. Object graph ngắn hạn

Object tạm thời chỉ được dùng trong một computation và không giữ reference lâu có thể được GC thu hồi khi không còn reachable.

### 23.3. GC không thay ownership cho object có resource

Nếu object sở hữu file, socket, native buffer hoặc external session, cần xác định cleanup explicit. GC chỉ là lớp quản lý memory bổ sung.

### 23.4. Finalizer chỉ là fallback

Nếu runtime có finalizer hoặc cleanup fallback, dùng nó để bảo vệ trong một số tình huống quên cleanup, không dùng làm đường chính.

### 23.5. Đọc contract của runtime/API

Không phải runtime nào cũng có cùng semantics về finalizer, weak reference, deterministic disposal hoặc shutdown. Cần dựa vào contract cụ thể của nền tảng.

## 24. Quy trình điều tra một resource leak

Một quy trình có thể áp dụng:

1. Xác định loại tài nguyên đang tăng hoặc bị cạn.
2. Ghi baseline và giới hạn của tài nguyên.
3. Đo creation/acquire và release/close.
4. Tái hiện với workload xác định.
5. Chờ workload kết thúc và quan sát resource có trở về baseline không.
6. Phân loại resource do managed heap, native allocator, OS hay external service quản lý.
7. Tìm owner, allocation site hoặc reference path.
8. Kiểm tra error, timeout, cancellation và shutdown path.
9. Xác định API/contract release đúng.
10. Sửa ownership hoặc cleanup.
11. Chạy lại nhiều chu kỳ và kiểm tra xu hướng.
12. Thêm metric/alert để phát hiện tái diễn.

### 24.1. Không chỉ tăng giới hạn

Tăng file descriptor limit hoặc connection pool size có thể giảm lỗi tức thời nhưng không sửa leak. Chỉ tăng capacity khi workload hợp lệ thực sự cần thêm tài nguyên.

### 24.2. Không chỉ gọi GC thường xuyên hơn

Nếu object còn reachable hoặc resource cần close tường minh, ép GC không xử lý được. Tập trung vào ownership và release.

### 24.3. Không chỉ restart định kỳ

Restart giải phóng nhiều tài nguyên theo process lifetime nhưng có thể che giấu leak và làm mất công việc. Cần xác định nguyên nhân và recovery semantics.

## 25. Ví dụ: file handle bị rò rỉ

Một worker đọc nhiều file nhưng chỉ đóng file khi xử lý thành công.

### 25.1. Triệu chứng

Sau nhiều batch, open handle count tăng. Một số thao tác mở file mới thất bại dù managed heap không tăng đáng kể.

### 25.2. Vì sao GC không giải quyết?

File wrapper có thể còn reachable trong error collection hoặc cleanup phụ thuộc finalizer. Ngay cả khi wrapper unreachable, finalizer không bảo đảm chạy trước khi handle limit bị chạm.

### 25.3. Sửa

Đặt file trong resource scope và bảo đảm close ở cả success, error và cancellation. Nếu cần durability, flush theo contract trước khi báo hoàn tất.

### 25.4. Xác minh

Chạy workload gồm cả file hợp lệ và file lỗi. Open handle count phải trở về baseline sau khi batch kết thúc và không tăng theo số lần lặp.

## 26. Ví dụ: database connection bị giữ lâu

Một service mượn connection từ pool cho mỗi request nhưng một nhánh exception quên return lease.

### 26.1. Triệu chứng

Active connection tăng, idle connection giảm, pending borrower và request latency tăng. Process vẫn sống và heap có thể ổn định.

### 26.2. Vì sao GC không giải quyết?

Pool có thể giữ connection và lease state; request wrapper còn reachable qua task hoặc log context. Nếu object bị thu gom, return-to-pool cũng không nhất thiết xảy ra đúng lúc.

### 26.3. Sửa

Quản lý lease theo scope, return trong mọi đường thoát, giới hạn lease duration và log borrower identity. Phân biệt return-to-pool với đóng physical connection.

### 26.4. Xác minh

Gây lỗi ở giữa request, kiểm tra active/idle/pending sau mỗi lần. Pool phải phục hồi capacity sau error và cancellation.

## 27. Ví dụ: event subscription giữ object sống

Một component đăng ký callback với publisher sống lâu. Component bị đóng nhưng không unsubscribe.

### 27.1. Triệu chứng

Số callback tăng, component cũ tiếp tục nhận event hoặc object count không giảm sau nhiều lần mở/đóng màn hình.

### 27.2. Vì sao GC không giải quyết?

Publisher giữ callback; callback giữ component. Object graph vẫn reachable từ publisher nên GC không được thu gom.

### 27.3. Sửa

Lưu registration handle và unsubscribe khi component kết thúc. Nếu subscription thuộc scope, scope disposal cần tự hủy đăng ký.

### 27.4. Xác minh

Lặp nhiều chu kỳ tạo/hủy component. Subscriber count và object retention phải trở về baseline; không còn callback của component đã đóng.

## 28. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Có GC thì không thể memory leak.”**  
Object không còn cần nhưng vẫn reachable có thể bị giữ vô thời hạn.

**Nhầm lẫn 2 — “GC sẽ đóng mọi file và socket.”**  
File/socket cần cleanup theo API; thu hồi wrapper không phải cách đóng đúng thời điểm.

**Nhầm lẫn 3 — “Finalizer luôn chạy trước khi process kết thúc.”**  
Crash, forced termination và shutdown policy có thể khiến cleanup không chạy.

**Nhầm lẫn 4 — “Object unreachable thì resource được release ngay.”**  
GC và finalizer có thể bị trì hoãn; resource có thể cạn trước khi cleanup xảy ra.

**Nhầm lẫn 5 — “Heap ổn định nghĩa là không có leak.”**  
Native memory, handle, socket, thread và external resource có thể rò rỉ ngoài managed heap.

**Nhầm lẫn 6 — “Tracing GC không thu gom được object cycle.”**  
Tracing GC có thể thu gom cycle không reachable; cycle vẫn leak nếu còn đường tới root.

**Nhầm lẫn 7 — “Weak reference giải quyết mọi cache leak.”**  
Weak reference không thay capacity, TTL, eviction và deterministic resource cleanup.

**Nhầm lẫn 8 — “Caller timeout nghĩa là operation đã dừng.”**  
Worker hoặc remote service có thể vẫn chạy và giữ resource nếu cancellation không lan tới.

**Nhầm lẫn 9 — “Connection pool tự xử lý mọi connection leak.”**  
Pool không thể tự thu hồi an toàn mọi lease đang được coi là active; cần ownership và leak detection.

**Nhầm lẫn 10 — “Tăng giới hạn resource là sửa leak.”**  
Tăng limit chỉ trì hoãn thời điểm cạn tài nguyên nếu resource vẫn tiếp tục tích lũy.

**Nhầm lẫn 11 — “Gọi GC thường xuyên hơn sẽ sửa resource leak.”**  
GC không giải phóng object còn reachable và không thay thao tác close/rollback/unsubscribe.

**Nhầm lẫn 12 — “Restart định kỳ là đủ.”**  
Restart có thể che leak nhưng không sửa ownership; nó còn có thể làm gián đoạn công việc.

## 29. Tự kiểm tra kiến thức

### Tình huống A: heap ổn định, file handle tăng

Một process có heap gần như ổn định nhưng số file descriptor tăng theo mỗi batch. Có thể GC giải quyết không?

**Gợi ý:** không nên dựa vào GC. Tìm open/close pair, error path và resource scope của file.

### Tình huống B: object không còn dùng nhưng cache giữ

Object không được sử dụng nữa nhưng vẫn nằm trong global cache. GC có thể thu gom không?

**Gợi ý:** không nếu object vẫn reachable. Cần capacity, TTL hoặc eviction phù hợp.

### Tình huống C: finalizer chạy muộn

Một wrapper socket unreachable nhưng socket count đã chạm giới hạn trước khi finalizer chạy. Bài học là gì?

**Gợi ý:** finalizer không bảo đảm cleanup đúng hạn; đóng socket tường minh tại ranh giới ownership.

### Tình huống D: native memory tăng

Managed heap không tăng nhưng RSS tăng đều. Nên kiểm tra gì?

**Gợi ý:** native allocation, memory mapping, buffer, thread stack, driver hoặc memory accounting ngoài heap.

### Tình huống E: connection pool cạn

Request timeout, active lease tăng và idle connection giảm. Process vẫn live. Nguyên nhân có thể là gì?

**Gợi ý:** connection lease không được return, transaction mở lâu hoặc dependency không hoàn tất. Kiểm tra acquire/release và borrower age.

### Tình huống F: event subscriber tăng

Mỗi lần mở component tạo một subscriber mới; khi đóng component, count không giảm. Điều gì đang bị giữ?

**Gợi ý:** publisher giữ callback và object graph. Unsubscribe khi component kết thúc.

### Tình huống G: timeout nhưng worker còn chạy

Caller timeout nhưng operation phía dưới vẫn chạy. Resource cần xử lý thế nào?

**Gợi ý:** truyền cancellation tới dependency, chờ hoặc xác nhận operation dừng rồi cleanup resource theo ownership.

### Tình huống H: pool tự tăng capacity

Pool tăng số physical connection để đáp ứng borrower không trả lease. Có thể coi đây là hoạt động bình thường không?

**Gợi ý:** không nếu active lease tăng bất thường. Pool có thể che leak; cần giới hạn capacity và theo dõi lease duration.

## 30. Ghi nhớ cốt lõi

**GC quản lý bộ nhớ theo quy tắc của runtime; nó không hiểu mọi vòng đời tài nguyên và không thay thế ownership hoặc cleanup tường minh.**

- GC thường thu hồi managed object khi object không còn reachable; object còn được tham chiếu dù không còn hữu ích vẫn có thể bị giữ.
- Unreachable không có nghĩa được thu gom ngay; thời điểm GC phụ thuộc runtime và memory pressure.
- Managed memory leak, native memory leak, OS resource leak và external resource leak là các vấn đề khác nhau.
- File, socket, connection, transaction, lock, timer, subscription và device resource cần release theo contract riêng.
- Finalizer hoặc cleanup callback dựa vào GC không bảo đảm chạy đúng thời điểm, chạy thành công hoặc chạy trước khi process bị kết thúc.
- Tracing GC có thể thu gom cycle không reachable, nhưng cycle vẫn bị giữ nếu có đường tham chiếu tới root.
- Native memory và resource ngoài heap cần công cụ quan sát riêng.
- Deterministic cleanup dùng ownership rõ, acquire/release theo cặp, scope, finally/RAII/defer hoặc cơ chế tương đương.
- Connection pool, cache, weak reference, timeout và cancellation đều cần policy; không cơ chế nào tự loại bỏ mọi leak.
- Theo dõi resource creation/release, count, age, owner và xu hướng sau workload để xác định leak.
- GC pause, memory pressure và resource leak có liên quan nhưng không đồng nghĩa.
- Restart hoặc tăng limit có thể giảm tác động tạm thời, nhưng cần sửa nguyên nhân ownership và cleanup.

Thiết kế runtime đáng tin cậy cần trả lời được **ai sở hữu tài nguyên, khi nào quyền sở hữu kết thúc và thao tác nào giải phóng tài nguyên**. GC hỗ trợ quản lý bộ nhớ, còn chương trình phải quản lý vòng đời các tài nguyên khác theo contract của chúng. Nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
