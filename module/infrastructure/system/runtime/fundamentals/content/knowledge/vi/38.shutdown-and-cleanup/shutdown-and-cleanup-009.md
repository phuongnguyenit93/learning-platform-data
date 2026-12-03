# Dừng cưỡng bức, sự cố nghiêm trọng và tài nguyên còn sót

## 1. Khi process không có cơ hội tự dọn dẹp

Trong graceful shutdown, chương trình nhận yêu cầu dừng, ngừng nhận việc mới, drain công việc đang chạy rồi đóng dependency và giải phóng tài nguyên theo thứ tự. Nhưng process cũng có thể biến mất đột ngột: bị hệ điều hành kết thúc do hết bộ nhớ, bị watchdog kill, gặp lỗi nghiêm trọng, bị quản trị viên force stop, mất máy hoặc mất điện.

**Forced termination (dừng cưỡng bức)** là việc kết thúc process mà không bảo đảm quy trình shutdown do ứng dụng điều khiển được chạy đầy đủ. Khi đó, `finally`, destructor, cleanup callback, log flush hoặc transaction cleanup ở phía client có thể không được thực thi.

Điều này không có nghĩa mọi tài nguyên đều bị bỏ lại. Hệ điều hành thường thu hồi tài nguyên gắn riêng với process khi process kết thúc. Nhưng những thay đổi đã ghi ra bên ngoài, file tạm, child process độc lập, lease, lock từ xa, transaction chưa rõ kết quả và công việc đã gửi sang service khác có thể tiếp tục tồn tại hoặc ở trạng thái không xác định.

Bài học thuộc chương **Dừng và dọn dẹp** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là hiểu điều gì xảy ra khi cleanup không chạy, phân loại tài nguyên theo owner và boundary, rồi thiết kế recovery để process mới có thể tiếp tục an toàn.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Forced termination** | Kết thúc process mà không bảo đảm application cleanup |
| **Fatal failure** | Lỗi nghiêm trọng khiến process không thể tiếp tục hoạt động bình thường |
| **Crash** | Process dừng ngoài luồng kết thúc bình thường |
| **Orphan process** | Process con vẫn chạy sau khi process cha kết thúc |
| **Zombie process** | Trên một số hệ Unix-like, child đã kết thúc nhưng trạng thái exit chưa được parent thu thập |
| **Stale resource** | Resource hoặc metadata còn sót nhưng owner/lifecycle hợp lệ đã kết thúc |
| **Recovery** | Quy trình đưa hệ thống về trạng thái nhất quán sau lỗi |
| **Reconciliation** | Đối chiếu trạng thái mong muốn với trạng thái thực tế và sửa sai lệch |
| **Idempotency** | Lặp lại operation không tạo thêm side effect ngoài dự kiến |
| **Fencing token** | Giá trị thế hệ/sequence giúp từ chối owner cũ đã mất lease |
| **Durability** | Khả năng dữ liệu đã xác nhận ghi vẫn tồn tại sau sự cố |

## 2. Graceful shutdown và forced termination khác nhau thế nào?

| Khía cạnh | Graceful shutdown | Forced termination |
|---|---|---|
| Admission | Có thời gian đóng gate và ngừng nhận việc | Có thể không kịp đóng gate |
| In-flight work | Có thể drain, cancel hoặc checkpoint | Có thể bị ngắt giữa chừng |
| Cleanup code | Có cơ hội chạy theo thứ tự | Không được bảo đảm chạy |
| Log/telemetry | Có thể flush có timeout | Buffer ở user space có thể mất |
| Resource local | Được ứng dụng đóng chủ động rồi OS thu hồi phần còn lại | OS/runtime thu hồi resource thuộc process khi process thực sự kết thúc |
| External state | Có thể commit/rollback/release theo protocol | Có thể còn lease, transaction hoặc operation chưa rõ kết quả |
| Recovery | Thường ít cần sửa trạng thái dở dang hơn | Cần phát hiện và phục hồi trạng thái dở dang |

### 2.1. Forced termination không phải một loại lỗi duy nhất

Process có thể bị kết thúc bởi:

- Operator hoặc supervisor yêu cầu kill ngay.
- Grace period hết và orchestrator chuyển từ graceful stop sang force kill.
- Out-of-memory killer hoặc container memory limit.
- Watchdog phát hiện process không phản hồi.
- Fatal signal hoặc unhandled fatal exception.
- Runtime abort do invariant bị vi phạm.
- Host shutdown, kernel failure hoặc mất nguồn điện.

Các nguyên nhân này khác nhau về lượng bằng chứng còn lại, khả năng chạy crash handler và phạm vi tài nguyên bị ảnh hưởng.

### 2.2. Process dừng không đồng nghĩa hệ thống đã phục hồi

Process exit chỉ là một sự kiện ở một boundary. Queue, database, remote service, filesystem và child process có lifecycle riêng. Hệ thống cần kiểm tra các boundary đó trước khi cho instance mới nhận việc.

## 3. Các cách process có thể kết thúc đột ngột

### 3.1. Force kill từ bên ngoài

Supervisor hoặc operator có thể gửi yêu cầu kết thúc không cho application chạy handler. Trên Unix-like systems, `SIGKILL` không thể bị bắt, chặn hoặc bỏ qua. Trên Windows, một process có thể bị terminate qua API quản trị tương ứng. Các chi tiết khác nhau theo OS, nhưng điểm chung là application không có cơ hội chạy cleanup thông thường.

### 3.2. Fatal signal hoặc unhandled exception

Một lỗi như truy cập bộ nhớ không hợp lệ, illegal instruction hoặc stack overflow có thể khiến runtime/OS kết thúc process. Một số runtime tạo exception report hoặc core dump; một số tình huống khiến crash handler không an toàn hoặc không thể chạy.

### 3.3. Out-of-memory termination

Khi process vượt memory limit hoặc hệ thống không thể đáp ứng áp lực bộ nhớ, OS/container manager có thể kill process. Application có thể không nhận được cơ hội giải phóng cache hoặc ghi shutdown log. Cần dựa vào exit status, kernel/container events và metrics để xác định nguyên nhân.

### 3.4. Watchdog hoặc health manager

Watchdog có thể kill process khi heartbeat ngừng, event loop bị block hoặc health check thất bại. Nhưng một timeout không tự chứng minh process đã chết; đôi khi process chỉ chậm. Policy watchdog cần tránh kill nhầm trong lúc overload hoặc pause dài.

### 3.5. Host hoặc power failure

Nếu máy mất điện hoặc kernel crash, process không thể chạy cleanup. Kernel cũng có thể không kịp flush dữ liệu đã buffer. Khi máy khởi động lại, recovery phải dựa vào filesystem/database journal, transaction log, checkpoint và cơ chế reconciliation.

## 4. Cleanup handler không phải bảo đảm cuối cùng

Các cơ chế như `finally`, destructor, scope guard, `defer`, shutdown callback hoặc signal handler hữu ích cho đường kết thúc có kiểm soát. Chúng không bảo đảm chạy trong mọi kiểu process termination.

### 4.1. Khi nào cleanup code có thể không chạy?

- Process bị force kill.
- Host mất điện hoặc kernel crash.
- Runtime abort ngay trong trạng thái memory corruption.
- Stack overflow khiến handler không đủ stack để chạy.
- Process bị OOM-kill trước khi nhận được cơ hội xử lý.
- Fatal error làm runtime không còn ở trạng thái an toàn.

### 4.2. Signal handler có giới hạn

Trên một số hệ thống, signal handler chỉ được gọi với một tập thao tác an toàn rất hạn chế. Không nên thực hiện tùy tiện allocation, lock, logging phức tạp, network call hoặc gọi runtime API không async-signal-safe trong handler. Một handler sai có thể deadlock hoặc làm hỏng thêm trạng thái process.

### 4.3. Crash handler nên làm ít việc

Nếu platform hỗ trợ crash handler, mục tiêu thường là ghi lại thông tin tối thiểu và chuyển quyền xử lý cho cơ chế crash reporting của hệ thống. Không nên dựa vào crash handler để hoàn tất transaction, upload log lớn hoặc dọn mọi resource.

### 4.4. Cleanup cần có lớp phục hồi bên ngoài

Những việc quan trọng như hoàn tất transaction, thu hồi lease, xóa file tạm và xác định operation đã commit hay chưa cần được thiết kế để một process khác hoặc service quản trị có thể xử lý sau crash.

## 5. Điều gì được hệ điều hành tự thu hồi?

Khi process thực sự kết thúc, OS thường thu hồi resource thuộc riêng process:

- Address space và memory mapping của process.
- OS thread thuộc process.
- File descriptor/handle do process giữ.
- Một số kernel object reference khi handle cuối cùng được đóng.
- Socket handle và trạng thái kết nối thuộc process.
- Một số quota/accounting gắn với process.

Việc thu hồi này có semantics theo OS và loại resource. Nếu resource được chia sẻ hoặc có reference từ process khác, nó có thể tiếp tục tồn tại.

### 5.1. Memory của process

Address space riêng của process được thu hồi khi process exit. Tuy nhiên dữ liệu mà process đã ghi ra file, shared memory, database hoặc remote service không tự động bị hoàn tác.

### 5.2. File descriptor và handle

OS đóng handle thuộc process khi process kết thúc. Nhưng nếu handle đã được duplicate, inherit hoặc chuyển cho process khác, resource nền có thể vẫn được giữ bởi reference còn sống.

### 5.3. Socket và peer ở xa

Local socket handle được OS xử lý khi process exit. Peer có thể nhận disconnect/reset hoặc chỉ phát hiện sau timeout tùy protocol và trạng thái mạng. Việc đóng socket không đồng nghĩa remote operation đã được rollback.

### 5.4. Thread

Thread thuộc process không tiếp tục chạy độc lập sau khi process kết thúc. Nhưng process con được tạo riêng là process khác và có thể tiếp tục tồn tại nếu không có policy quản lý process tree.

## 6. Tài nguyên local có thể còn sót dưới dạng file và metadata

OS thu hồi handle không có nghĩa nó xóa mọi file mà process từng tạo. Các artifact trên filesystem có thể tồn tại:

- Temporary file.
- PID file.
- Lock file do ứng dụng tự tạo.
- Partial download hoặc partial output.
- File log chưa rotate.
- Checkpoint chưa hoàn tất.
- Directory được tạo cho một job.
- File staging trước khi publish.

### 6.1. File handle được đóng, file vẫn còn

Một file được tạo trên disk là dữ liệu có lifecycle riêng. Khi process chết, descriptor được đóng nhưng file không tự bị xóa. Nếu ứng dụng dùng file đó làm marker “đang chạy”, lần khởi động sau có thể nhầm marker cũ là process còn sống.

### 6.2. PID file có thể stale

PID file chỉ là metadata ghi lại process ID. Sau crash, file có thể còn trong khi process đã chết. PID cũng có thể được OS tái sử dụng cho process khác. Không được chỉ thấy PID tồn tại là kết luận đó vẫn là process cũ; cần xác minh identity/generation hoặc cơ chế lock phù hợp.

### 6.3. Lock file khác kernel lock

Một file tên `service.lock` có thể chỉ là marker do ứng dụng tự tạo; nó không tự biến thành lock kernel. Một số advisory/file lock được kernel tự giải phóng khi descriptor/process đóng, nhưng file marker vẫn còn. Cần phân biệt file chứa metadata với lock primitive thực sự.

### 6.4. Partial output

Nếu process ghi trực tiếp lên file đích rồi crash giữa chừng, file có thể chứa dữ liệu một phần. Cách an toàn hơn là ghi vào file staging riêng, flush theo durability requirement, xác minh rồi publish bằng thao tác atomic phù hợp filesystem. Directory metadata và crash durability vẫn cần được xét theo OS/filesystem.

## 7. Dữ liệu đã ghi và tính bền vững

Process có thể kết thúc sau khi gọi write nhưng trước khi dữ liệu được lưu bền vững. Cần phân biệt:

- Dữ liệu còn trong application buffer.
- Dữ liệu đã được chuyển cho kernel.
- Dữ liệu đang nằm trong page cache hoặc filesystem cache.
- Dữ liệu đã được flush theo contract.
- Dữ liệu đã được xác nhận bền vững bởi storage.

### 7.1. Write thành công chưa luôn đồng nghĩa durable

Một API write thành công thường cho biết dữ liệu đã được chấp nhận ở một tầng nào đó, không phải lúc nào cũng chứng minh dữ liệu đã nằm bền vững trên thiết bị. Với dữ liệu quan trọng, cần hiểu semantics của flush/fsync/barrier và storage stack.

### 7.2. Atomicity và durability là hai thuộc tính khác nhau

Atomic rename hoặc atomic pointer swap có thể tránh trạng thái nhìn thấy một phần ở mức namespace/concurrency, nhưng không tự bảo đảm dữ liệu bền vững sau power loss. Cần xem cả atomicity lẫn durability.

### 7.3. Journal và write-ahead log

Database/filesystem có thể dùng journal hoặc write-ahead log để khôi phục cấu trúc sau crash. Ứng dụng cũng có thể dùng log/checkpoint để replay hoặc xác định operation đã hoàn tất tới đâu.

## 8. Shared memory, IPC và kernel object

Không phải mọi resource đều có lifecycle gắn duy nhất với process tạo ra nó:

- Shared memory segment.
- Named semaphore/event.
- Named pipe hoặc IPC endpoint.
- Memory-mapped file.
- Message queue.
- Device context hoặc accelerator resource.
- Handle được truyền cho process khác.

### 8.1. Shared memory có thể sống lâu hơn process

Một process chết không nhất thiết xóa shared memory nếu resource được tạo với semantics tồn tại độc lập hoặc vẫn còn process khác attach. Một số API yêu cầu unlink/delete rõ ràng; một số object tồn tại tới khi reference cuối cùng đóng.

### 8.2. Named object

Named semaphore, event hoặc IPC object có thể tồn tại theo namespace và policy của platform. Cần biết object được thu hồi theo process exit, handle count, explicit unlink hay system reboot.

### 8.3. Device resource

Driver có thể thu hồi một số context khi file/device handle đóng, nhưng công việc đã submit hoặc trạng thái thiết bị có thể có semantics riêng. GPU, accelerator và thiết bị ngoại vi cần recovery theo API/driver; không nên giả định mọi command đã bị hủy ngay khi client process chết.

## 9. Child process và process tree

Một process có thể tạo process con để chạy worker, shell command, encoder hoặc helper. Khi parent chết, child không nhất thiết tự kết thúc.

### 9.1. Orphan process

Orphan là child vẫn chạy sau khi parent kết thúc. Trên một số hệ Unix-like, child có thể được reparent cho một process quản lý như init/subreaper. Việc reparent không tự động có nghĩa child bị kill.

### 9.2. Zombie process

Trên Unix-like systems, zombie là child đã kết thúc nhưng exit status chưa được parent thu thập bằng wait/reap. Nếu parent đã chết, process quản lý mới có thể nhận trách nhiệm reap theo cơ chế hệ thống. Zombie không phải process đang chạy và thường không giữ address space như process sống.

### 9.3. Quản lý process group hoặc job object

Nếu một workload gồm parent và nhiều child, cần quản lý chúng như một đơn vị:

- Unix-like: process group/session hoặc supervisor phù hợp.
- Windows: Job Object với policy quản lý child process.
- Container/orchestrator: PID namespace và runtime process policy.

Chi tiết phụ thuộc platform. Không nên chỉ lưu PID của parent rồi giả định mọi child sẽ biến mất khi parent exit.

### 9.4. Child có thể giữ port, file hoặc lease

Orphan child vẫn có thể giữ socket, descriptor, lock hoặc credential. Instance mới có thể không bind được port hoặc có hai worker cùng xử lý một job nếu process tree cũ chưa được dừng.

## 10. Network connection và remote operation còn sót

Process chết làm local connection handle được đóng theo OS, nhưng remote system có thể chưa biết ngay hoặc đã nhận request trước khi kết nối bị ngắt.

### 10.1. Client disconnect không chứng minh server đã dừng

Một HTTP/RPC request có thể đã tới server và đang chạy. Client process chết không đảm bảo server hủy operation. Server có thể hoàn tất side effect dù caller không nhận được response.

### 10.2. Kết quả operation có thể không rõ

Ví dụ client gửi yêu cầu thanh toán, server commit giao dịch rồi response bị mất. Khi client khởi động lại, nó không biết operation đã commit hay chưa. Gửi lại mù quáng có thể tạo giao dịch trùng.

### 10.3. Idempotency key và operation status

Với operation có side effect, dùng request ID/idempotency key và API tra cứu trạng thái giúp process mới xác định operation đã được xử lý hay chưa. Server cần lưu kết quả theo key với thời hạn và semantics rõ.

### 10.4. Socket state không phải application state

TCP close, reset hoặc TIME_WAIT mô tả trạng thái transport. Nó không cho biết transaction nghiệp vụ đã commit, job đã hoàn tất hay remote resource đã được release.

## 11. Database transaction và connection bị bỏ dở

Khi client process chết, database có thể phát hiện connection mất và rollback transaction chưa commit theo semantics của database. Nhưng không thể giả định mọi transaction đều chắc chắn rollback trong mọi thời điểm.

### 11.1. Commit và mất response

Nếu server đã commit nhưng client chết trước khi nhận acknowledgment, kết quả ở phía client là ambiguous. Transaction đã commit không được tự động hoàn tác chỉ vì caller biến mất.

### 11.2. Transaction đang mở

Database có thể giữ transaction/session cho tới khi phát hiện connection đóng hoặc timeout. Trong thời gian đó, lock và resource server-side có thể vẫn tồn tại.

### 11.3. Connection pool sau restart

Pool thuộc process cũ mất cùng process. Server cần phát hiện connection cũ đã đóng; process mới tạo pool mới. Nếu server-side session cleanup chậm, capacity có thể tạm thời bị chiếm.

### 11.4. Recovery theo business operation

Dùng transaction log, idempotency key, operation table, outbox/inbox hoặc reconciliation để xác định side effect đã xảy ra. Không dựa vào giả định “client crash thì database rollback hết”.

## 12. Distributed lock, lease và ownership từ xa

Một process có thể giữ distributed lock hoặc lease ở database, cache, coordinator hay cloud service. Process chết không có nghĩa remote service nhận được thông báo release ngay.

### 12.1. Lease expiry

Lease có thời hạn có thể tự hết hạn nếu owner không renew. Điều này giúp phục hồi sau crash, nhưng thời hạn cần cân bằng giữa recovery nhanh và tránh owner hợp lệ bị xem là chết do network pause.

### 12.2. Fencing token

Sau khi lease được cấp lại, owner mới cần token/generation lớn hơn. Resource server phải từ chối thao tác từ token cũ. Nếu chỉ dựa vào TTL, process cũ có thể tỉnh lại sau pause và tiếp tục ghi song song với owner mới.

### 12.3. Local cleanup không thay thế remote lease protocol

Process có thể cố release lock trong graceful shutdown, nhưng crash path không thể dựa vào callback đó. Lease expiry, fencing và reconciliation phải bảo vệ hệ thống khi release không xảy ra.

## 13. Message queue và công việc đã gửi đi

Process có thể chết ở nhiều điểm trong message lifecycle:

1. Trước khi publish.
2. Sau khi gửi nhưng trước khi nhận broker acknowledgment.
3. Sau khi broker nhận nhưng trước khi caller ghi nhận thành công.
4. Sau khi consumer nhận message nhưng trước khi xử lý xong.
5. Sau khi xử lý side effect nhưng trước khi acknowledge.

Mỗi điểm có thể tạo duplicate hoặc mất work nếu semantics không rõ.

### 13.1. Publish outcome ambiguous

Nếu producer không nhận được ack, message có thể đã được broker nhận. Retry publish có thể tạo duplicate. Producer cần idempotency/deduplication hoặc transactional messaging phù hợp.

### 13.2. Consumer crash trước acknowledgment

Broker có thể redeliver message sau visibility timeout/lease expiry. Consumer cần idempotent processing hoặc transactional handoff để side effect không bị lặp ngoài ý muốn.

### 13.3. Consumer crash sau acknowledgment quá sớm

Nếu ack trước khi side effect bền vững, message có thể mất dù công việc chưa hoàn tất. Ack timing phải theo delivery contract và durable outcome.

## 14. Resource trong container và orchestrator

Container/orchestrator có thể dừng process theo nhiều bước: gửi graceful termination signal, chờ grace period rồi force kill. Nếu process không kết thúc trước deadline, orchestrator tiếp tục theo policy của platform.

### 14.1. Grace period không phải vô hạn

Grace period cần đủ để drain bình thường nhưng vẫn phải có giới hạn. Nếu shutdown bị treo, orchestrator có thể force terminate. Ứng dụng phải thiết kế recovery cho trường hợp này.

### 14.2. OOM kill

Container có thể bị kill do vượt memory limit dù host còn memory. Khi đó cleanup callback có thể không chạy. Cần thu thập container termination reason, memory metrics và kernel events từ bên ngoài process.

### 14.3. Restart không xóa external state

Container mới có filesystem layer riêng nhưng persistent volume, database, queue, network service và remote lease có thể tiếp tục tồn tại. Restart container không đồng nghĩa reset toàn bộ hệ thống.

### 14.4. Ephemeral storage

File trong writable layer hoặc ephemeral volume có thể mất khi container bị xóa; persistent volume có thể còn. Cần biết dữ liệu nào là scratch và dữ liệu nào phải survive restart.

## 15. Recovery khi process khởi động lại

Recovery là quá trình xác định trạng thái còn lại sau sự cố và đưa hệ thống về một trạng thái hợp lệ trước khi nhận việc mới.

Một trình tự tổng quát:

1. Xác định lý do và thế hệ process trước.
2. Kiểm tra persistent journal/checkpoint.
3. Phát hiện file tạm, marker và resource stale.
4. Kiểm tra child process hoặc worker cũ còn sống.
5. Kiểm tra lease/lock và fencing generation.
6. Tra cứu operation có kết quả ambiguous.
7. Reconcile queue, database và external service.
8. Khôi phục hoặc loại bỏ work dở dang theo policy.
9. Chỉ mở admission sau khi recovery hoàn tất.

### 15.1. Recovery phải hoàn tất trước khi nhận work mới nếu state chưa an toàn

Nếu instance mới nhận request trong khi chưa biết transaction cũ đã commit hay chưa, có thể tạo duplicate side effect hoặc đọc state không nhất quán. Startup có thể cần trạng thái `RECOVERING` trước `READY`.

### 15.2. Recovery cần có deadline và quan sát

Recovery cũng có thể lỗi hoặc kéo dài. Cần log phase, số item cần xử lý, số item phục hồi, lỗi và thời gian. Nếu recovery không hoàn tất, policy có thể giữ instance unready để operator can thiệp.

## 16. Journal, checkpoint và write-ahead log

Một process không nên chỉ giữ thông tin quan trọng trong memory nếu cần phục hồi sau crash.

### 16.1. Write-ahead log

WAL ghi ý định/thay đổi vào log bền vững trước khi áp dụng hoặc xác nhận dữ liệu theo protocol. Sau crash, recovery đọc log để replay hoặc rollback phần chưa hoàn tất.

### 16.2. Checkpoint

Checkpoint lưu trạng thái tiến độ tại một điểm có thể phục hồi. Với job dài, checkpoint giúp worker mới tiếp tục từ phần đã hoàn tất thay vì bắt đầu lại toàn bộ.

### 16.3. Atomic publish

Một pattern phổ biến là ghi dữ liệu mới vào staging file, kiểm tra/flush theo durability requirement rồi publish bằng rename/manifest/version pointer phù hợp. Reader chỉ nhìn thấy version đã publish.

### 16.4. Checkpoint cần version và validation

Checkpoint cũ có thể không tương thích với version mới của chương trình hoặc schema. Cần metadata về format version, source job, generation và checksum, cùng migration/compatibility policy.

## 17. Idempotency và exactly-once expectations

Crash khiến caller không biết operation đã xảy ra tới đâu. Idempotency giúp retry an toàn:

- Gắn logical operation với stable ID.
- Server lưu trạng thái/result theo ID.
- Duplicate request trả lại kết quả đã biết hoặc không lặp side effect.
- Có thời hạn lưu key phù hợp với retry/recovery window.
- Kiểm tra payload consistency khi cùng ID được dùng lại.

### 17.1. Exactly-once thường là semantics ở phạm vi hẹp

Trong hệ thống phân tán, network failure có thể làm caller không biết operation đã được thực hiện hay chưa. Nhiều hệ thống đạt effectively-once bằng idempotency, deduplication, transaction hoặc outbox/inbox trong một boundary xác định, chứ không phải bảo đảm tuyệt đối rằng không bao giờ có duplicate ở mọi tầng.

### 17.2. At-least-once và at-most-once

- **At-least-once:** retry để giảm nguy cơ mất work; duplicate có thể xảy ra.
- **At-most-once:** tránh thực hiện lặp; work có thể bị mất nếu failure xảy ra trước completion.
- **Effectively-once:** kết hợp retry với deduplication/idempotent side effect trong một phạm vi được xác định.

### 17.3. Outbox/inbox

Outbox ghi business change và event cần publish trong cùng transaction của database; publisher gửi event sau đó. Inbox/deduplication ở consumer giúp xử lý duplicate. Pattern này giảm cửa sổ mất đồng bộ giữa database commit và message publish.

## 18. Phát hiện và dọn tài nguyên stale an toàn

Recovery có thể cần dọn file tạm, PID file, lock marker, orphan job hoặc remote lease. Dọn quá sớm có thể xóa resource của owner còn sống; dọn quá muộn có thể gây cạn dung lượng hoặc xung đột.

### 18.1. Xác minh owner/generation

Không chỉ dựa vào tên file hoặc PID. Có thể cần:

- Process identity và start time.
- Instance ID hoặc boot ID.
- Generation/fencing token.
- Lease expiry và coordinator state.
- Lock primitive thực tế.
- Job ID và trạng thái durable.

### 18.2. Không xóa chỉ vì file cũ

File lâu không sửa có thể là artifact hợp lệ. Trước khi xóa, cần xác minh không còn owner hợp lệ, không có process đang dùng và retention policy cho phép.

### 18.3. Cleanup phải idempotent

Recovery có thể bị crash lần nữa. Mỗi bước cleanup nên có thể chạy lại mà không phá dữ liệu đã hợp lệ, ví dụ chỉ xóa staging artifact thuộc generation cũ sau khi xác minh output mới đã được publish.

### 18.4. Quarantine trước khi delete

Với dữ liệu không chắc chắn, có thể chuyển vào quarantine hoặc đánh dấu cần review trước khi xóa vĩnh viễn. Cách này hữu ích khi forensic hoặc phục hồi dữ liệu quan trọng.

## 19. Crash diagnostics và bằng chứng sau sự cố

Khi process chết, thông tin hữu ích có thể nằm ngoài process:

- Exit code hoặc termination signal.
- OS event log/kernel log.
- Container termination reason và cgroup events.
- Core dump/minidump nếu được cấu hình.
- Supervisor/watchdog log.
- Application logs đã flush trước đó.
- Metrics và traces từ hệ thống giám sát.
- Database/queue audit log.
- Deployment version, build ID và configuration revision.

### 19.1. Core dump

Core dump có thể chứa memory và thread state tại thời điểm crash. Nó hỗ trợ phân tích nhưng có thể lớn và chứa secret hoặc dữ liệu người dùng. Cần kiểm soát quyền truy cập, retention, encryption và redaction phù hợp.

### 19.2. Crash log không thay thế durable audit

Log còn trong user-space buffer có thể mất khi force kill. Sự kiện quan trọng cần được ghi bền vững hoặc ghi ở service ngoài process theo contract. Tuy nhiên, ghi đồng bộ mọi event cũng có chi phí và cần cân bằng.

### 19.3. Correlation ID và operation ID

Correlation ID giúp nối log/traces giữa process trước, process mới và downstream service. Operation ID/idempotency key giúp tra cứu side effect khi caller chết giữa chừng.

## 20. Recovery của service có nhiều instance

Khi một replica chết, orchestrator có thể tạo replica mới. Nhưng hệ thống cần tránh hai instance cùng nghĩ rằng chúng sở hữu một công việc hoặc cùng ghi vào một resource.

Các cơ chế hữu ích:

- Lease có expiry.
- Fencing token tăng theo generation.
- Durable queue với visibility timeout.
- Checkpoint và job ownership record.
- Idempotent operation.
- Startup reconciliation.
- Health/readiness giữ false cho tới khi recovery xong.

Một replica mới không nên chỉ dựa vào việc “replica cũ không còn trong service discovery” để kết luận replica cũ đã dừng mọi operation. Network partition hoặc orphan process có thể làm hai owner cùng hoạt động.

## 21. Ví dụ: process chết sau khi gửi yêu cầu nhưng trước khi nhận response

Giả sử service A gửi yêu cầu tạo invoice tới service B:

~~~text
1. A gửi create_invoice(operation_id=INV-42)
2. B tạo invoice và commit database transaction
3. B gửi response
4. A bị kill trước khi nhận response
5. A khởi động lại và không biết invoice đã tồn tại chưa
~~~

Nếu A gửi lại với operation ID mới, B có thể tạo invoice thứ hai. Nếu A dùng lại cùng operation ID và B hỗ trợ idempotency, B có thể trả lại kết quả đã commit.

Điểm quan trọng: process A chết không hoàn tác transaction đã commit ở B. Recovery phải tra cứu hoặc retry theo protocol idempotent.

## 22. Ví dụ: stale PID file và orphan child

Một supervisor khởi chạy process chính; process chính tạo child encoder. Sau đó parent bị force kill:

- PID file của parent còn trên disk.
- Child encoder vẫn chạy và giữ file/socket.
- Instance mới đọc PID file và tưởng process cũ còn sống.
- Nếu chỉ xóa PID file rồi khởi chạy worker mới, có thể có hai encoder cùng làm việc.

Recovery an toàn cần xác minh process identity/generation, quản lý process group/job object hoặc supervisor ownership, xác định child cũ còn chạy không, rồi mới xóa marker và cấp job cho instance mới.

## 23. Ví dụ: crash khi ghi file output

Một worker ghi kết quả vào file đích trực tiếp rồi crash giữa chừng. File tồn tại nhưng không đầy đủ; process mới không thể chỉ dựa vào việc file có mặt để coi job hoàn tất.

Một thiết kế tốt hơn:

1. Ghi output vào path staging có job ID/generation.
2. Flush và xác minh nội dung theo durability requirement.
3. Ghi manifest/checkpoint cho biết output đã hoàn tất.
4. Publish bằng atomic rename hoặc version pointer phù hợp filesystem.
5. Khi restart, kiểm tra manifest và checksum.
6. Dọn staging artifact của generation cũ sau khi xác minh không còn owner.

Reader chỉ coi output đã publish là kết quả hợp lệ.

## 24. Kiểm thử forced termination và recovery

Không nên chỉ kiểm thử graceful shutdown. Cần mô phỏng process chết tại các điểm quan trọng:

- Sau khi tạo file tạm nhưng trước khi publish.
- Sau khi gửi remote request nhưng trước response.
- Sau khi database commit nhưng trước acknowledgment.
- Sau khi consumer nhận message nhưng trước ack.
- Trong lúc giữ distributed lease.
- Khi child process đang chạy.
- Khi transaction hoặc file write đang diễn ra.
- Khi memory limit bị vượt.
- Khi shutdown grace period hết.
- Khi cleanup/recovery đang chạy thì process mới lại chết.

### 24.1. Xác minh invariant sau restart

Sau mỗi failure injection, kiểm tra:

- Không có side effect trùng ngoài policy.
- Không mất công việc đã được xác nhận durable.
- Không có hai owner cùng thao tác resource độc quyền.
- Không có child process ngoài ý muốn.
- Stale file/marker được xử lý an toàn.
- Queue message được redeliver hoặc hoàn tất đúng semantics.
- Instance không nhận việc mới trước khi recovery cần thiết hoàn tất.

### 24.2. Kiểm tra cả đường phục hồi lặp

Recovery có thể bị gián đoạn. Chạy lại recovery nhiều lần để xác minh cleanup và reconciliation idempotent, không xóa dữ liệu hợp lệ hoặc tạo duplicate side effect.

## 25. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Process chết thì mọi resource tự biến mất.” | OS thu hồi nhiều resource process-owned; file, remote lease, child và external state có thể còn. |
| “Destructor/finally luôn chạy khi process kết thúc.” | Force kill, power loss và một số fatal failure bỏ qua application cleanup. |
| “OS tự xóa file tạm.” | Descriptor được đóng nhưng file/marker thường vẫn tồn tại. |
| “PID file còn nghĩa process còn sống.” | PID file có thể stale và PID có thể được tái sử dụng. |
| “Parent chết thì child cũng chết.” | Child có thể tiếp tục như orphan tùy platform/process policy. |
| “Zombie là process vẫn đang chạy.” | Zombie đã exit; chỉ còn trạng thái chờ được reap trên một số OS. |
| “Client crash làm remote transaction rollback.” | Server có thể đã commit trước khi client mất response. |
| “Socket đóng nghĩa remote operation bị hủy.” | Peer có thể đã nhận và tiếp tục xử lý request. |
| “Lease sẽ được release bởi cleanup callback.” | Crash path cần expiry/fencing; callback không được bảo đảm chạy. |
| “Message chưa nhận ack chắc chắn chưa được broker nhận.” | Publish/ack outcome có thể ambiguous; retry có thể tạo duplicate. |
| “File tồn tại nghĩa output hoàn tất.” | File có thể là partial artifact; cần manifest/checkpoint/validation. |
| “Restart container xóa toàn bộ state.” | Volume, database, queue và remote resource có thể vẫn tồn tại. |
| “Core dump luôn có và luôn an toàn để chia sẻ.” | Dump cần cấu hình và có thể chứa dữ liệu nhạy cảm. |
| “Recovery chỉ cần dọn file cũ.” | Cần reconcile database, queue, child, lease và external side effect. |
| “Exactly-once là bảo đảm tự nhiên của queue.” | Cần xác định boundary và dùng idempotency/deduplication/transaction phù hợp. |

## 26. Cách tư duy về forced termination và tài nguyên còn sót

~~~text
             FATAL FAILURE / FORCE KILL
                       |
             APPLICATION CLEANUP SKIPPED
                       |
             PROCESS TERMINATES
                       |
          OS RECLAIMS PROCESS-OWNED STATE
                       |
          EXTERNAL / DURABLE STATE REMAINS?
                 /             \
               NO               YES / UNKNOWN
               |                    |
          START CLEANLY        RECOVERY / RECONCILE
                                    |
                         VERIFY OWNER / GENERATION
                                    |
                         IDEMPOTENT CLEANUP / REPLAY
                                    |
                         RESTORE CONSISTENT STATE
                                    |
                             OPEN ADMISSION
~~~

Forced termination có thể bỏ qua mọi cleanup code của ứng dụng. Hệ điều hành vẫn thường thu hồi address space, thread, handle và socket thuộc process khi process thực sự kết thúc; nhưng file, child process, shared resource, transaction đã commit, remote operation, lease và message state có lifecycle riêng. Vì vậy không thể suy ra “process chết” đồng nghĩa “mọi thứ đã được hoàn tác” hoặc “mọi tài nguyên đã được xóa”.

Khi thiết kế runtime có khả năng phục hồi, hãy xác định **resource nào thuộc riêng process và được OS thu hồi, resource nào có thể được chia sẻ hoặc tồn tại bên ngoài, side effect nào có kết quả ambiguous, child/lease nào cần fencing, dữ liệu nào cần WAL/checkpoint, artifact nào có thể stale và recovery phải hoàn tất trước khi mở admission ở thời điểm nào**. Idempotency, durability, reconciliation và failure-injection testing giúp hệ thống tiếp tục an toàn sau crash trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
