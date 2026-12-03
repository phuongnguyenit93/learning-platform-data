# Phân biệt dọn dẹp của ứng dụng với thu hồi tài nguyên bởi hệ điều hành

## 1. Vì sao cần phân biệt hai loại cleanup?

Khi process kết thúc, hệ điều hành thường thu hồi nhiều tài nguyên mà process đang sở hữu: address space, kernel thread, file descriptor, socket handle và các kernel object gắn với handle đã đóng. Điều đó giúp tránh việc mọi tài nguyên của process bị giữ lại vô thời hạn.

Tuy nhiên, process exit không có nghĩa mọi công việc mà ứng dụng đã bắt đầu đều được hoàn tất đúng về mặt nghiệp vụ. OS không thể tự biết một file cần được flush theo định dạng nào, một transaction cần commit hay rollback, một message cần ack hay requeue, hoặc một remote lease cần được trả lại.

Bài học thuộc chương **Dừng và dọn dẹp** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong module này là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào.

**Ý chính:** OS cleanup chủ yếu thu hồi tài nguyên thuộc quyền quản lý của kernel khi process hoặc handle kết thúc. Application cleanup hoàn tất protocol, dữ liệu, transaction, thông báo, lease và các nghĩa vụ mà chỉ ứng dụng mới hiểu. Hai lớp bổ sung cho nhau; không thể dựa vào process exit để thay thế mọi cleanup của ứng dụng.

## 2. Hai tầng trách nhiệm

Có thể chia trách nhiệm thành hai nhóm:

- **Application-level cleanup:** ứng dụng hoặc runtime gọi API để flush, commit/rollback, ack/nack, unsubscribe, release lease, đóng pool, ghi checkpoint hoặc báo cho peer.
- **OS-level resource reclamation:** kernel thu hồi address space, thread state, handle table entry, socket descriptor, memory mapping và các tài nguyên process-owned theo semantics của hệ điều hành.

Một thao tác application cleanup có thể yêu cầu OS thực hiện công việc. Ví dụ, ứng dụng gọi close trên file descriptor; kernel đóng descriptor và giảm reference tới open file description. Nhưng việc gọi close không đồng nghĩa ứng dụng đã bảo đảm dữ liệu bền vững trên storage.

## 3. Process exit không phải một transaction nghiệp vụ

OS nhìn process như một execution entity. Nó biết process có memory, thread, handle và quyền truy cập nào; OS không biết ý nghĩa của các thao tác nghiệp vụ mà process đang thực hiện.

Ví dụ, khi process dừng giữa thao tác chuyển tiền:

- Kernel có thể thu hồi thread và socket của process.
- Database có thể rollback transaction chưa commit theo semantics của nó.
- Nếu commit đã được database thực hiện nhưng response chưa về, kết quả có thể chưa rõ với client.
- Một message đã được publish nhưng chưa nhận xác nhận có thể vẫn tồn tại ở broker.
- Một dịch vụ ngoài có thể đã thực hiện side effect trước khi client bị dừng.

Process exit chỉ cho biết process đã kết thúc. Nó không cho biết toàn bộ side effect bên ngoài đã commit, rollback hoặc được bù trừ.

## 4. Phân loại tài nguyên theo nơi sở hữu

| Nhóm | Ví dụ | Chủ thể cleanup chính |
| --- | --- | --- |
| Process-local memory | Heap, stack, address mapping riêng | OS thu hồi khi process kết thúc; runtime có thể cleanup trước đó |
| Kernel handles | File descriptor, socket handle, event handle | Ứng dụng đóng chủ động; OS đóng khi process/handle owner kết thúc theo contract |
| Application buffers | Buffer chưa flush, serialization state | Ứng dụng/runtime |
| Persistent data | File, database row, checkpoint | Ứng dụng và storage/database contract |
| Remote state | Session, lease, subscription, transaction | Ứng dụng gửi lệnh release/close; peer có timeout/recovery riêng |
| Child execution | Child process, job, worker bên ngoài | Supervisor/process manager và ứng dụng |
| Shared/named resources | Shared memory, named semaphore, temp file | Owner phải unlink/remove theo semantics; OS có thể chỉ thu hồi mapping/handle |

Một tài nguyên có thể thuộc nhiều tầng. Ví dụ, database connection có socket do OS quản lý, wrapper do runtime quản lý và session do database server quản lý.

## 5. Những gì OS thường thu hồi khi process kết thúc

Tùy OS và loại tài nguyên, khi process kết thúc kernel thường:

- Hủy execution context và thu hồi kernel thread của process.
- Thu hồi address space riêng và mapping gắn với process.
- Đóng các file descriptor/handle thuộc process handle table.
- Giảm reference tới kernel object mà process đang giữ.
- Giải phóng một số process-owned IPC/resource object theo semantics nền tảng.
- Thu hồi accounting và quota usage của process.
- Ghi nhận exit status và thông báo cho parent/supervisor.

Đây là cơ chế bảo vệ nền tảng quan trọng. Tuy vậy, một số object được chia sẻ, có tên hoặc có lifetime độc lập với process có thể tiếp tục tồn tại sau khi handle của process đã đóng.

## 6. Address space, heap và stack

Khi process kết thúc, OS có thể thu hồi virtual address space và các page mapping thuộc process. Điều này không yêu cầu ứng dụng phải tự giải phóng từng object trước khi exit để tránh giữ RAM mãi mãi.

Nhưng có ba điều cần phân biệt:

1. **Memory reclamation:** OS thu hồi vùng nhớ process không còn sở hữu.
2. **Application cleanup:** ứng dụng giải phóng object hoặc native resource sớm để phục vụ vòng đời bình thường.
3. **Secure erasure:** xóa dữ liệu nhạy cảm khỏi các bản sao bộ nhớ theo yêu cầu bảo mật.

OS reclaim address space không bảo đảm secret đã bị xóa an toàn khỏi mọi bản sao, swap, dump, log hoặc vùng memory khác. Nếu cần zeroization, ứng dụng phải dùng cơ chế phù hợp và hiểu giới hạn của compiler, allocator và OS.

## 7. Managed heap và garbage collection

GC thu hồi object không còn reachable theo memory model của runtime. Đây là cleanup ở tầng runtime, thường xảy ra trong lúc process vẫn chạy.

Khi process kết thúc, OS thu hồi address space của process dù GC chưa chạy hết hoặc object vẫn còn reachable. Vì vậy, không cần chạy full GC chỉ để trả toàn bộ process memory cho OS trước exit.

Tuy nhiên, GC không thay thế cleanup của tài nguyên có side effect hoặc lifetime cần xác định:

- File và socket.
- Database connection.
- Native memory và GPU resource.
- Transaction và remote lease.
- Subscription và timer.
- Process con.

Nếu chương trình cần tiếp tục chạy ổn định trước khi shutdown, các tài nguyên này cần được đóng theo contract, không chờ process exit.

## 8. File descriptor và OS handle

Trên Unix-like OS, process có bảng file descriptor. Khi process kết thúc, kernel đóng các descriptor còn lại. Trên Windows, các handle thuộc process handle table được đóng khi process kết thúc.

Điều này giúp tránh handle process-local tồn tại mãi. Nhưng cần hiểu:

- Descriptor có thể là socket, pipe, file hoặc loại object khác.
- Handle có thể được duplicate hoặc chia sẻ với process khác.
- Kernel object có thể còn sống khi process khác vẫn giữ reference.
- Đóng handle không nhất thiết xóa object được đặt tên.
- Đóng handle không đồng nghĩa hoàn tất application protocol.

Do đó, OS cleanup thu hồi reference thuộc process; lifetime của object có thể dài hơn process.

## 9. File close và file durability

Ứng dụng thường dùng buffered writer hoặc runtime stream. Dữ liệu có thể còn trong buffer của ứng dụng khi process kết thúc bất thường.

Khi ứng dụng gọi flush/close theo đúng API:

- Buffer của ứng dụng được đẩy xuống tầng dưới theo contract.
- Runtime có thể hoàn tất encoding, compression hoặc framing.
- OS nhận dữ liệu ghi qua system call.
- Kernel có thể giữ dữ liệu trong page cache trước khi ghi xuống thiết bị.

Vì vậy, close thành công không phải lúc nào cũng bảo đảm dữ liệu đã nằm bền vững trên thiết bị lưu trữ. Yêu cầu durability có thể cần fsync/fdatasync hoặc API tương đương và phải xét filesystem, storage controller cùng thiết bị.

## 10. OS đóng file descriptor không tự xóa file

Khi process exit, kernel đóng descriptor nhưng file có tên trên filesystem thường vẫn tồn tại.

Ứng dụng cần tự quyết định:

- File là dữ liệu lâu dài hay file tạm?
- Có cần rename atomically sau khi ghi xong không?
- Có cần xóa file tạm khi thất bại không?
- Có cần fsync file và directory để bảo đảm metadata không?
- File có được process khác dùng chung không?

OS không thể suy ra file nào là tạm và file nào là dữ liệu cần giữ. Việc cleanup tên file, checkpoint hoặc artifact thuộc về application policy và filesystem API.

## 11. Temporary file và file đã unlink

Temporary file có thể được tạo với tên trong filesystem hoặc dùng cơ chế anonymous/unlinked file tùy nền tảng.

- File tạm có tên thường còn tồn tại sau process exit nếu ứng dụng chưa xóa.
- File đã unlink có thể vẫn được truy cập qua descriptor đang mở trên một số filesystem semantics; dung lượng chỉ được thu hồi khi reference cuối cùng đóng.
- Temp directory có thể được dọn bởi ứng dụng, OS service hoặc job quản trị riêng, nhưng không nên mặc định mọi temp file sẽ tự biến mất ngay khi process kết thúc.

Ứng dụng nên quản lý temp file theo owner, prefix/path riêng, thời hạn và quy tắc recovery sau crash.

## 12. Buffered output, log và dữ liệu chưa flush

Ứng dụng có thể buffer log trong memory, batch nhiều event hoặc gửi log qua queue. Nếu process bị kill trước khi flush:

- Log còn trong application buffer có thể mất.
- Event đã enqueue nhưng chưa được exporter gửi có thể mất nếu queue chỉ ở memory.
- OS chỉ có thể ghi những byte đã được gửi xuống kernel; nó không biết cách hoàn tất batch hoặc protocol của logger.

Một logger có thể có flush-on-shutdown và bounded flush timeout. Nhưng nếu deadline hết hoặc process bị force kill, không thể bảo đảm mọi log cuối cùng đều được chuyển tới backend.

## 13. Socket handle và TCP connection

Khi process exit, OS đóng socket descriptor/handle thuộc process. Kernel xử lý phần transport state theo TCP/socket semantics, có thể gửi FIN, reset hoặc thực hiện close behavior tùy trạng thái, cấu hình và thời điểm.

Điều này khác với application-level session:

- HTTP keep-alive state.
- WebSocket close handshake.
- Database session.
- RPC stream.
- Subscription hoặc application heartbeat.

OS biết socket state; nó không biết ứng dụng cần gửi close frame, unsubscribe hay thông báo hoàn tất workflow nào.

## 14. Remote peer có thể vẫn giữ trạng thái

Đóng socket phía client không có nghĩa remote application đã lập tức xóa session hoặc hiểu operation cuối cùng đã hoàn tất.

Remote peer có thể:

- Nhận FIN hoặc reset rồi đóng transport.
- Phát hiện mất kết nối sau timeout.
- Giữ session tới idle timeout.
- Giữ request đang chạy nếu server không nhận được cancellation.
- Đã commit side effect trước khi connection mất.

Nếu protocol hỗ trợ graceful close, ứng dụng nên gửi thông điệp kết thúc phù hợp trước khi đóng transport. Nếu không thể, hệ thống cần timeout, lease expiry hoặc reconciliation.

## 15. Database connection và server-side session

Database connection thường có ít nhất ba lớp:

1. Application/runtime wrapper hoặc pool entry.
2. Socket và transport state do OS quản lý.
3. Session/connection state do database server quản lý.

Process exit thường khiến client socket được đóng, nhưng database server có thể cần thời gian phát hiện disconnect và cleanup session. Một proxy hoặc pooler có thể giữ connection khác với connection mà application nhìn thấy.

Ứng dụng nên đóng pool khi shutdown bình thường, ngừng cấp lease mới và chờ transaction/request đang dùng connection kết thúc. OS đóng socket khi process chết là lớp dự phòng nếu cleanup không chạy.

## 16. Transaction: OS không biết commit hay rollback

Transaction là trạng thái nghiệp vụ do database hoặc transaction coordinator quản lý. Kernel không biết transaction đang ở phase nào.

Trong graceful shutdown, ứng dụng nên:

- Ngừng bắt đầu transaction mới.
- Chờ transaction có thể hoàn tất trong budget.
- Commit khi thao tác đã hoàn thành và contract yêu cầu commit.
- Rollback transaction còn mở khi có thể xác định an toàn.
- Ghi nhận transaction outcome chưa rõ để reconcile.

Nếu process bị kill, database có thể rollback transaction chưa commit khi phát hiện connection mất. Nhưng nếu commit đã được xử lý mà acknowledgment chưa về, client không thể kết luận chỉ từ việc socket đóng.

## 17. Unknown outcome và idempotency

Một tình huống quan trọng:

1. Ứng dụng gửi lệnh commit hoặc request tạo side effect.
2. Server thực hiện thành công.
3. Response bị mất hoặc process chết trước khi nhận.
4. Client không biết thao tác đã thành công hay chưa.

Đây là unknown outcome. OS cleanup socket không giải quyết được sự mơ hồ nghiệp vụ.

Biện pháp:

- Dùng transaction ID hoặc operation ID.
- Dùng idempotency key/deduplication.
- Query trạng thái sau khi khởi động lại.
- Reconcile với hệ thống ngoài.
- Thiết kế retry theo semantics thay vì gửi lại mù quáng.

## 18. Message broker và acknowledgment

Message broker giữ trạng thái message ở phía broker. Consumer process có thể giữ delivery/lease trong lúc xử lý.

Khi consumer exit:

- Broker có thể phát hiện connection mất.
- Message chưa ack có thể được redeliver sau visibility timeout hoặc lease expiry.
- Message đã ack thường không được gửi lại theo semantics broker.
- Side effect có thể đã xảy ra trước khi ack được gửi.

OS chỉ đóng socket hoặc IPC handle. Nó không tự gửi nack, ack hoặc requeue theo ý nghĩa ứng dụng. Consumer cần dừng poll, xử lý message hiện tại, ack sau khi side effect đạt durability contract hoặc để broker redeliver.

## 19. Process con không nhất thiết tự dừng cùng process cha

Parent process exit không có semantics chung rằng mọi child process phải bị terminate ngay lập tức. Trên nhiều hệ thống, child có thể được reparent cho init/service manager hoặc tiếp tục chạy.

Nếu ứng dụng tạo child process, cần xác định:

- Ai sở hữu vòng đời child?
- Child có được phép sống độc lập không?
- Ai chờ/reap exit status?
- Có process group/job object để terminate cùng nhau không?
- Supervisor sẽ xử lý orphan process thế nào?

OS quản lý process tree và parent relationship theo semantics riêng, nhưng application/supervisor phải đặt policy cho child lifecycle.

## 20. Process group, job object và supervisor

Một số nền tảng có cơ chế gom process để quản lý cùng nhau:

- Process group/session trên Unix-like OS.
- Job Objects trên Windows.
- Cgroup hoặc container workload grouping trên Linux.
- Service manager hoặc container orchestrator.

Các cơ chế này có thể hỗ trợ giới hạn tài nguyên, gửi signal, terminate nhóm hoặc thu thập trạng thái. Tuy nhiên, việc process con có bị dừng cùng cha phụ thuộc cấu hình và API được dùng.

Nếu child cần kết thúc cùng workload, hãy cấu hình group/job/supervisor rõ ràng thay vì giả định parent exit tự động dừng child.

## 21. Shared memory và mapping

Khi process exit, OS thường unmap vùng shared memory khỏi address space của process và thu hồi mapping riêng. Nhưng shared memory object có thể tiếp tục tồn tại nếu còn process khác hoặc tên/object reference còn được giữ.

Ví dụ trên Unix-like OS:

- POSIX shared memory object có thể tồn tại theo tên tới khi unlink.
- System V shared memory segment có thể tồn tại tới khi được đánh dấu xóa và các attachment được tháo theo semantics.
- File-backed mapping vẫn gắn với file bên dưới.

OS thu hồi mapping của process; application/owner cần unlink hoặc remove named object khi không còn consumer.

## 22. Named semaphore, event và IPC object

Một số synchronization/IPC object có tên hoặc lifetime độc lập với process mở handle:

- Named semaphore.
- Named shared memory.
- Named pipe.
- Event hoặc synchronization object.
- Message queue.

Đóng handle có thể chỉ giảm reference. Object có tên có thể vẫn tồn tại cho process khác mở lại. Quy tắc xóa phụ thuộc OS/API.

Ứng dụng cần xác định creator/owner, quyền truy cập, quy tắc unlink/remove và cách xử lý object còn sót sau crash. Không nên xóa object chỉ vì tên giống của mình nếu instance khác có thể đang dùng.

## 23. Lock và khóa file

Lock có nhiều loại:

- Mutex hoặc semaphore trong process.
- Kernel synchronization object.
- Advisory file lock.
- Mandatory lock theo nền tảng/cấu hình.
- Distributed lock do service bên ngoài quản lý.

Khi process kết thúc, OS thường giải phóng một số lock gắn với process hoặc open handle theo semantics cụ thể. Nhưng không thể khái quát rằng mọi lock đều tự release giống nhau.

Distributed lock hoặc lease ở service ngoài có thể còn hiệu lực đến khi client gửi release hoặc lease hết hạn. Ứng dụng cần dùng owner token, fencing token hoặc expiry để tránh client cũ tiếp tục thao tác sau khi quyền sở hữu đã đổi.

## 24. Timer và event registration

Timer runtime có thể chỉ là entry trong event loop hoặc có thể bọc OS timer handle. Event registration có thể giữ callback reference hoặc kernel resource.

Khi process exit, OS thu hồi kernel object process-owned. Nhưng trong vòng đời bình thường, ứng dụng cần cancel timer, unsubscribe event và tháo I/O registration để:

- Tránh callback chạy sau khi owner đã bị hủy.
- Không giữ object graph hoặc buffer lâu hơn cần thiết.
- Không làm tăng handle/registration count.
- Không để component khác chờ event không còn được phát.

OS không biết callback nào đã hết ý nghĩa về mặt nghiệp vụ.

## 25. Device handle và công việc đang chạy ở thiết bị

Process có thể giữ handle tới GPU, camera, audio device, accelerator hoặc thiết bị chuyên dụng. Khi handle đóng hoặc process exit, driver/OS có thể thu hồi context và mapping theo contract của driver.

Nhưng một command đã submit có thể:

- Hoàn tất bất đồng bộ sau khi caller đã gửi.
- Bị cancel hoặc reset theo khả năng driver.
- Để lại output chưa đồng bộ về host.
- Cần fence/event để biết đã hoàn tất.

Ứng dụng nên chờ completion/fence hoặc dùng API cleanup của thiết bị khi cần bảo toàn kết quả. Không nên giải phóng buffer mà device vẫn có thể đọc/ghi.

## 26. Native library và callback registration

Native library có thể tạo thread, register callback, mở handle hoặc cấp phát memory ngoài runtime heap.

Nếu ứng dụng chỉ bỏ reference tới wrapper:

- Native allocation có thể chưa được free.
- Callback có thể còn được đăng ký.
- Thread native có thể tiếp tục chạy.
- Handle có thể vẫn được giữ trong library.

Process exit thường giúp OS thu hồi tài nguyên process-owned, nhưng trong lúc process còn sống, cần gọi đúng API unregister/close/free. Nếu library tạo thread hoặc process ngoài, cần hiểu contract shutdown của library.

## 27. Runtime finalizer không thay thế application cleanup

Finalizer hoặc destructor có thể chạy khi runtime thu hồi object, nhưng thời điểm thường không xác định và có thể không chạy trước force termination.

Không nên dựa vào finalizer để:

- Commit transaction.
- Ack message.
- Gửi protocol close bắt buộc.
- Trả distributed lease.
- Flush dữ liệu cần durability.
- Dừng process con.

Các thao tác này cần được gọi tường minh trong lifecycle của ứng dụng. Finalizer có thể là lớp dự phòng cho một số resource wrapper, không phải kế hoạch cleanup chính.

## 28. Crash, force kill và graceful exit

Ba đường kết thúc có đặc tính khác nhau:

| Đường kết thúc | Application cleanup | OS reclamation |
| --- | --- | --- |
| Graceful exit | Có cơ hội chạy shutdown hooks, flush, close và transaction handling | Thu hồi tài nguyên process-owned sau exit |
| Crash/abnormal termination | Có thể không chạy hoặc chỉ chạy một phần | OS thường thu hồi tài nguyên process-owned |
| Force kill | Không nên kỳ vọng cleanup code chạy | OS thu hồi sau khi process bị terminate |

Không nên coi crash handler hoặc shutdown hook là bảo đảm tuyệt đối. Process có thể chết do lỗi kernel, mất điện, kill cưỡng bức hoặc host failure khiến cleanup code không có cơ hội chạy.

## 29. OS cleanup không đồng nghĩa durable write

Kernel có thể nhận dữ liệu ghi và đưa vào page cache. Khi process exit, descriptor được đóng, nhưng durability trên storage có thể phụ thuộc:

- Filesystem semantics.
- Writeback behavior.
- Flush/barrier.
- Storage controller cache.
- Thiết bị và power-loss protection.
- API durability được ứng dụng yêu cầu.

Nếu dữ liệu phải tồn tại sau crash/power loss, ứng dụng cần dùng đúng durability protocol, chẳng hạn fsync hoặc API tương đương, và kiểm tra lỗi. Chỉ dựa vào việc OS đóng file descriptor là không đủ.

## 30. OS cleanup không xóa side effect từ xa

Một process có thể đã:

- Gửi email.
- Ghi dữ liệu vào database.
- Tạo cloud resource.
- Publish message.
- Tạo remote session.
- Đăng ký webhook/subscription.
- Giữ lease hoặc distributed lock.

Khi process chết, OS chỉ thu hồi tài nguyên local mà nó quản lý. Side effect từ xa cần API release/delete/compensate, timeout hoặc reconciliation riêng.

Một số remote state có TTL nên tự hết hạn; TTL là cơ chế của service ngoài, không phải OS cleanup.

## 31. Cleanup theo ownership và lifetime

Mỗi resource cần có owner rõ:

- Thành phần nào tạo?
- Ai được sử dụng?
- Ai có trách nhiệm close/release?
- Resource có được share hoặc transfer không?
- Nếu owner crash thì ai khôi phục?
- Có TTL, lease expiry hoặc orphan cleanup không?

Ownership giúp tránh hai lỗi:

- **Leak:** không ai chịu trách nhiệm release.
- **Premature cleanup:** một consumer đóng tài nguyên trong khi consumer khác vẫn sử dụng.

OS reclamation khi process exit là safety net cho tài nguyên process-owned, không thay thế ownership contract khi process còn hoạt động.

## 32. Thứ tự cleanup trong ứng dụng

Thứ tự cleanup nên theo dependency graph:

1. Ngừng nhận công việc mới.
2. Dừng producer/scheduler tạo thêm việc.
3. Drain hoặc persist công việc đang chạy.
4. Hoàn tất/cancel I/O, transaction và message handling.
5. Đóng application stream/wrapper.
6. Đóng connection pool, broker client và remote session.
7. Unregister callback, timer và event.
8. Dừng worker/thread native và child process.
9. Flush log/telemetry cần giữ.
10. Thoát process để OS thu hồi phần tài nguyên còn lại.

Thứ tự thực tế phụ thuộc dependency. Không đóng database pool trước khi request còn cần nó; không giải phóng buffer khi I/O vẫn tham chiếu buffer.

## 33. Cleanup phải an toàn khi gọi lặp

Shutdown có thể được kích hoạt nhiều lần hoặc cleanup có thể chạy sau một phần lỗi. Một API cleanup nên có semantics rõ khi được gọi lặp:

- Close đã đóng có an toàn không?
- Release lease đã hết hạn trả kết quả gì?
- Unsubscribe hai lần có được chấp nhận không?
- Rollback sau commit trả trạng thái nào?
- Cleanup có thể chạy đồng thời với completion callback không?

Idempotent cleanup giảm rủi ro double-close và race. Nhưng không nên tự giả định mọi API đều idempotent; cần theo contract và bảo vệ state transition.

## 34. Recovery sau crash

Vì application cleanup có thể không chạy, hệ thống cần recovery:

- Scan và xóa temp file mồ côi theo quy tắc owner/age.
- Reconcile transaction có outcome chưa rõ.
- Requeue message chưa ack.
- Khôi phục job từ checkpoint.
- Chờ lease hết hạn hoặc thu hồi bằng owner token.
- Phát hiện child process mồ côi qua supervisor.
- Dọn named IPC object đã hết owner.
- Kiểm tra trạng thái remote resource trước khi tạo lại.

Recovery phải an toàn khi chạy nhiều lần và không xóa nhầm tài nguyên còn được instance khác sử dụng.

## 35. Orphan resource và garbage collection ngoài process

Một số tài nguyên có thể tồn tại sau khi owner process chết:

- Temp file có tên.
- Shared memory object có tên.
- Named semaphore.
- Remote session hoặc lease.
- Child process được reparent.
- Cloud resource hoặc subscription.
- Database session trước khi server phát hiện disconnect.

Có thể cần một janitor/reaper/background controller để tìm và dọn tài nguyên mồ côi. Cơ chế này cần ownership metadata, TTL, heartbeat hoặc generation ID để tránh xóa tài nguyên còn sống.

## 36. Bảo mật khi cleanup

Cleanup cũng có thể tạo rủi ro bảo mật:

- Temp file chứa secret còn tồn tại.
- Core dump chứa credential hoặc dữ liệu người dùng.
- Shared memory còn dữ liệu nhạy cảm.
- Log cuối ghi payload hoặc token.
- Socket/IPC endpoint có quyền rộng còn được giữ.
- Remote lease không được release khiến quyền truy cập kéo dài.

Nên áp dụng:

- Quyền file tối thiểu và directory riêng.
- Xóa hoặc zeroize dữ liệu nhạy cảm theo yêu cầu và khả năng nền tảng.
- Hạn chế core dump và dump access.
- Redact secret trong log.
- TTL/lease ngắn phù hợp.
- Kiểm tra orphan resource sau crash.

OS reclaim memory không đồng nghĩa secure erase; xóa file cũng không nhất thiết bảo đảm mọi bản sao trên storage đã bị ghi đè.

## 37. Quan sát kết quả cleanup

Một hệ thống nên ghi nhận:

- Cleanup phase bắt đầu/kết thúc.
- Resource count trước và sau shutdown.
- Close/flush/commit/rollback result.
- Child process còn tồn tại không.
- Message ack/requeue status.
- Remote session/lease release result.
- Unknown outcome cần reconciliation.
- Temp/named resource còn lại.
- OS exit code và termination reason.

Không nên chỉ ghi “shutdown complete” nếu vẫn còn operation chưa xác định kết quả. Có thể phân loại clean exit, exit with pending recovery và forced termination.

## 38. Ví dụ tổng hợp: service xử lý file và ghi database

Một service nhận file, lưu file tạm, xử lý nội dung và ghi metadata vào database.

| Tài nguyên/side effect | Application cleanup | OS cleanup khi process exit |
| --- | --- | --- |
| Managed objects | Bỏ reference/đóng lifecycle cần thiết | Thu hồi process address space |
| File stream | Flush/close theo contract | Đóng descriptor/handle còn lại |
| Temp file có tên | Xóa hoặc giữ theo recovery policy | Thường không tự xóa chỉ vì process exit |
| Database transaction | Commit/rollback/reconcile | Đóng socket local; DB xử lý session/transaction theo semantics |
| Database pool | Ngừng acquire, drain và close | Thu hồi socket handle còn sót |
| Message delivery | Ack/nack/requeue theo durability | Đóng connection; broker xử lý lease/redelivery |
| Child converter process | Chờ/terminate/reap theo policy | Không mặc định mọi child tự dừng cùng parent |
| Log buffer | Flush trong budget | Thu hồi memory; byte chưa gửi có thể mất |

Nếu process bị force kill giữa lúc database commit và response, file tạm có thể còn lại, transaction outcome có thể chưa rõ và message có thể được redeliver. Recovery cần operation ID, idempotency, checkpoint và cleanup temp file có kiểm soát.

## 39. Quy trình thiết kế và kiểm tra cleanup

1. **Liệt kê tài nguyên:** memory, handle, file, socket, process, lock, IPC, device và remote state.
2. **Xác định owner:** application, runtime, OS, driver hay service ngoài?
3. **Xác định lifetime:** khi nào được tạo, hết hiệu lực và phải release?
4. **Phân loại persistence:** process-local, kernel object, named object, durable data hay remote state?
5. **Định nghĩa cleanup API:** close, flush, commit, rollback, ack, release, unlink hoặc terminate.
6. **Đặt thứ tự:** theo dependency graph và ownership.
7. **Đặt deadline:** không để cleanup block vô hạn.
8. **Thiết kế crash recovery:** xử lý resource mồ côi và unknown outcome.
9. **Kiểm thử từng đường thoát:** normal exit, exception, cancellation, crash và force kill.
10. **Quan sát kết quả:** xác nhận resource local được thu hồi và side effect bên ngoài được reconcile.

## 40. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “OS thu hồi mọi thứ khi process exit.” | OS thu hồi tài nguyên process-owned; file, remote state, named object và side effect có thể còn tồn tại. |
| “GC chạy hoặc process exit là đủ cleanup.” | Transaction, message, lease, protocol close và durable write cần application semantics. |
| “Đóng file descriptor nghĩa dữ liệu đã bền vững.” | Close không nhất thiết flush dữ liệu tới storage ổn định; durability cần API phù hợp. |
| “OS đóng socket nghĩa server đã xóa session.” | Remote peer có thể cần timeout hoặc application close protocol. |
| “Parent exit luôn dừng child process.” | Child có thể tiếp tục hoặc được reparent; cần supervisor/process group policy. |
| “Shared memory biến mất khi một process exit.” | Mapping của process được tháo, nhưng named/shared object có thể còn owner khác hoặc cần unlink. |
| “Mọi lock tự release giống nhau.” | Semantics phụ thuộc loại lock, OS và remote lock service. |
| “Transaction chưa nhận response chắc chắn đã rollback.” | Commit có thể đã xảy ra; cần reconcile unknown outcome. |
| “Message chưa ack sẽ bị mất khi consumer chết.” | Broker thường có redelivery/lease semantics, nhưng phải hiểu cấu hình và durability contract. |
| “Temporary file tự biến mất khi process đóng.” | File có tên thường còn lại nếu ứng dụng hoặc janitor không xóa. |
| “Finalizer là cơ chế cleanup đáng tin cậy.” | Finalizer có thể chạy trễ hoặc không chạy trước force termination. |
| “Xóa file nghĩa dữ liệu đã bị xóa an toàn.” | Filesystem/storage có thể giữ bản sao, journal, snapshot hoặc block chưa overwrite. |

## 41. Tự kiểm tra

**Câu 1.** OS thường thu hồi những tài nguyên process-owned nào khi process exit?

**Câu 2.** Vì sao OS không thể tự commit hoặc rollback mọi transaction của ứng dụng?

**Câu 3.** Đóng file descriptor khác bảo đảm durability của file như thế nào?

**Câu 4.** Vì sao remote session có thể còn tồn tại sau khi client process chết?

**Câu 5.** Vì sao parent process exit không bảo đảm child process đã dừng?

**Câu 6.** Shared memory mapping và named shared memory object khác nhau ra sao?

**Câu 7.** Khi consumer chết trước khi ack message, broker có thể xử lý thế nào?

**Câu 8.** Vì sao transaction commit có unknown outcome cần idempotency hoặc reconciliation?

**Câu 9.** Những loại tài nguyên nào cần explicit application cleanup dù OS có cơ chế reclaim?

**Câu 10.** Một hệ thống cần kiểm tra gì sau crash để dọn orphan resource an toàn?

### Gợi ý đáp án

1. OS thường thu hồi address space, kernel thread, handle/descriptor và các resource process-owned theo semantics nền tảng.
2. Kernel không biết ý nghĩa nghiệp vụ hoặc trạng thái transaction; database/coordinator mới quản lý commit/rollback.
3. Close giải phóng descriptor và chuyển dữ liệu đã gửi xuống kernel theo contract; durability có thể cần fsync hoặc API tương đương.
4. Server có thể chưa nhận biết disconnect, đang giữ session tới idle timeout hoặc đã xử lý side effect trước khi kết nối mất.
5. Child có thể tiếp tục chạy hoặc được reparent; cần process group/job/supervisor quản lý.
6. Mapping là vùng được gắn vào address space process; named shared object có lifetime riêng và có thể tồn tại sau khi mapping cuối cùng được tháo cho tới khi unlink/remove.
7. Broker có thể redeliver sau visibility timeout/lease expiry; consumer cần idempotency để xử lý duplicate.
8. Server có thể commit trước khi response mất; retry mù quáng có thể tạo side effect trùng.
9. File/temp file, transaction, message ack, remote session/lease, subscription, child process, device operation, native resource và log flush.
10. Kiểm tra owner metadata, age/TTL, generation/heartbeat, process liveness, remote state và dependency trước khi xóa; recovery phải idempotent.

## 42. Ghi nhớ

Khi phân tích cleanup, hãy hỏi:

1. **Ai quản lý tài nguyên?** Application, runtime, kernel, driver hay service bên ngoài?
2. **Process exit thu hồi được gì?** Address space, thread, descriptor và handle nào thuộc riêng process?
3. **Điều gì có thể tồn tại sau exit?** File có tên, shared object, child process, remote session, transaction outcome hoặc message?
4. **Có nghĩa vụ nghiệp vụ nào chưa hoàn tất?** Flush, commit/rollback, ack/requeue, unsubscribe, release lease hay protocol close?
5. **Dữ liệu có cần durable hoặc secure erase không?** Close/unmap/reclaim có đáp ứng yêu cầu không?
6. **Ai là owner và thứ tự cleanup ra sao?** Có consumer nào còn sử dụng resource không?
7. **Nếu cleanup không chạy thì recovery thế nào?** TTL, janitor, checkpoint, idempotency và reconciliation đã có chưa?
8. **Đã kiểm thử crash path chưa?** Force kill, mất host, unknown outcome và orphan resource có được xử lý không?

OS thường thu hồi memory mapping, thread, descriptor và handle thuộc process khi process kết thúc. Nhưng OS không hiểu ý nghĩa của file tạm, transaction, message, remote session, lease, subscription hay child workload; các trạng thái này có thể còn tồn tại hoặc có kết quả chưa xác định. Application cleanup phải hoàn tất protocol và side effect theo contract, còn OS reclamation là lớp thu hồi tài nguyên local và safety net. Thiết kế đúng cần ownership rõ, cleanup có thứ tự, deadline, idempotency và recovery sau crash.

Đối với **runtime của chương trình và phần mềm nói chung**, phân biệt dọn dẹp của ứng dụng với thu hồi của hệ điều hành giúp tránh mất dữ liệu, orphan resource, duplicate side effect và giả định sai về những gì đã được giải phóng khi process exit.
