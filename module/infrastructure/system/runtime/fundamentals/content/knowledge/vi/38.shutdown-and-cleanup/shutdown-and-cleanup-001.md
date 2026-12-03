# Điều kiện dừng chủ động và yêu cầu dừng từ môi trường

Một chương trình không chỉ cần biết cách bắt đầu và thực hiện công việc; nó còn phải biết khi nào nên ngừng, ai có quyền yêu cầu ngừng và phải hoàn tất những gì trước khi kết thúc. Một worker có thể dừng khi hàng đợi đã xử lý hết. Một service có thể nhận yêu cầu shutdown từ service manager. Một container có thể được yêu cầu kết thúc trong lúc triển khai phiên bản mới. Một process có thể phải dừng vì lỗi không thể phục hồi, hết deadline hoặc tài nguyên hệ thống bị thu hồi.

Cần phân biệt **điều kiện dừng (stop condition)** với **yêu cầu dừng (stop request)**. Điều kiện dừng là trạng thái hoặc tiêu chí khiến chương trình quyết định không tiếp tục một hoạt động hay vòng đời hiện tại. Yêu cầu dừng là thông điệp hoặc tín hiệu yêu cầu chương trình chuyển sang trạng thái dừng. Một yêu cầu có thể đến từ chính logic ứng dụng hoặc từ môi trường bên ngoài; chương trình cần kiểm tra, truyền đạt và thực thi nó theo policy đã định.

Dừng cũng không đồng nghĩa với kết thúc process ngay lập tức. Một hệ thống có thể ngừng nhận công việc mới, cho công việc đang chạy hoàn tất, lưu state, đóng tài nguyên rồi mới thoát. Nếu hết thời gian cho phép, môi trường có thể buộc process kết thúc. Cơ chế này cần được thiết kế rõ để tránh mất dữ liệu, treo shutdown hoặc để lại tài nguyên không được giải phóng.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các nguyên tắc áp dụng cho process, service, worker, event loop, ứng dụng desktop, container và hệ thống phân tán; cơ chế cụ thể phụ thuộc OS, runtime, supervisor và loại workload.

## 1. Dừng chủ động, yêu cầu dừng và kết thúc process

Ba khái niệm cần tách biệt:

- **Stop condition:** điều kiện được đánh giá là đã thỏa mãn, ví dụ hoàn tất batch, đạt giới hạn thời gian hoặc không còn việc cần xử lý.
- **Stop request:** yêu cầu chuyển sang quá trình dừng, ví dụ người vận hành nhấn Stop, service manager gửi tín hiệu hoặc ứng dụng gọi cancellation.
- **Process termination:** process thực sự kết thúc và OS thu hồi tài nguyên thuộc process.

Một stop request có thể được chấp nhận nhưng chưa thực thi ngay. Chương trình có thể cần đi qua giai đoạn quiesce, drain và cleanup. Một stop condition có thể chỉ dừng một operation, một worker hoặc một subsystem mà không kết thúc toàn process.

Ví dụ, khi một worker xử lý xong một batch, điều kiện “không còn item trong batch” khiến worker kết thúc vòng lặp. Trong khi đó, một service nhận tín hiệu từ môi trường có thể cần ngừng nhận request mới nhưng tiếp tục xử lý request đang chạy.

## 2. Các phạm vi dừng khác nhau

Từ “stop” có thể chỉ nhiều phạm vi:

- **Operation cancellation:** hủy một request, query hoặc task.
- **Worker stop:** ngừng một worker hoặc consumer.
- **Subsystem shutdown:** dừng một pool, scheduler, listener hoặc module.
- **Application shutdown:** dừng toàn bộ ứng dụng một cách có trật tự.
- **Process termination:** kết thúc process ở cấp OS.
- **Machine/container shutdown:** môi trường dừng container, VM hoặc máy chủ.

Một yêu cầu dừng ở phạm vi nhỏ không nên tự động lan thành dừng toàn hệ thống nếu không có policy. Ví dụ, một request bị client hủy không có nghĩa service phải shutdown; một worker lỗi có thể được supervisor thay thế mà không dừng các worker khác.

## 3. Điều kiện dừng do chương trình chủ động xác định

Chương trình có thể tự quyết định dừng khi một điều kiện nghiệp vụ hoặc vận hành đã thỏa mãn:

- Batch đã xử lý hết dữ liệu.
- Đã đạt số lượng operation hoặc giới hạn thời gian.
- Đã hoàn tất một workflow.
- Không còn consumer hoặc nguồn công việc.
- Đã đến giờ đóng cửa hoặc maintenance window.
- State không còn hợp lệ để tiếp tục.
- Lỗi fatal khiến kết quả tiếp tục không đáng tin cậy.
- Đã đạt giới hạn tài nguyên hoặc policy nội bộ.
- Người dùng yêu cầu thoát qua giao diện hoặc API quản trị.

Điều kiện nên được kiểm tra ở vị trí có thể đảm bảo invariant. Ví dụ, không dừng giữa transaction nếu dữ liệu cần commit/rollback trước. Với batch, có thể chỉ kiểm tra stop condition giữa hai item hoặc sau khi checkpoint hoàn tất.

## 4. Yêu cầu dừng đến từ môi trường

Môi trường có thể yêu cầu process dừng vì nhiều lý do:

- Người dùng đóng ứng dụng hoặc yêu cầu thoát.
- Service manager thực hiện stop/restart.
- Container orchestrator thay thế instance trong rollout.
- OS gửi termination signal hoặc thông báo session kết thúc.
- Scheduler kết thúc job khi hết thời gian.
- Supervisor yêu cầu dừng process con.
- Quản trị viên dừng service để bảo trì.
- Thiết bị hoặc runtime host thu hồi một resource cần thiết.
- Nền tảng serverless kết thúc execution environment.
- Hệ thống phát hiện instance không còn được phép phục vụ.

Môi trường chỉ có thể gửi yêu cầu theo cơ chế nền tảng hỗ trợ. Ứng dụng cần chuyển yêu cầu đó vào shutdown policy nội bộ thay vì giả định mọi nguồn đều có cùng semantics.

## 5. Stop request không phải lúc nào cũng là điều kiện bắt buộc dừng ngay

Một yêu cầu dừng có thể mang nhiều mức độ:

- **Advisory:** thông báo rằng nên dừng khi an toàn.
- **Graceful termination request:** yêu cầu bắt đầu shutdown có trật tự.
- **Cancellation:** yêu cầu hủy một operation hoặc nhóm công việc.
- **Deadline:** chỉ ra thời điểm sau đó công việc không còn được phép tiếp tục.
- **Forced termination:** môi trường kết thúc process mà không chờ cleanup.
- **Resource revocation:** một resource bị thu hồi, khiến công việc phụ thuộc vào nó không thể tiếp tục.

Chương trình cần biết yêu cầu nào có thể trì hoãn, yêu cầu nào phải tuân thủ ngay và yêu cầu nào không có cơ hội xử lý trong process. Không nên diễn giải một notification có tính advisory thành lệnh kill tức thời.

## 6. State machine cho quá trình dừng

Một shutdown có trật tự thường đi qua nhiều trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Running
    Running --> StopRequested: Stop condition / request
    StopRequested --> Quiescing: Chấp nhận yêu cầu
    Quiescing --> Draining: Ngừng nhận việc mới
    Draining --> Cleaning: In-flight work đã kết thúc
    Draining --> Forced: Hết deadline
    Cleaning --> Stopped: Cleanup hoàn tất
    Cleaning --> Forced: Hết deadline
    Forced --> [*]
    Stopped --> [*]
~~~

Ý nghĩa khái quát:

- **Running:** hoạt động bình thường.
- **StopRequested:** đã ghi nhận yêu cầu dừng.
- **Quiescing:** ngừng nhận hoặc khởi tạo công việc mới.
- **Draining:** chờ công việc đang chạy, queue hoặc transaction hoàn tất theo policy.
- **Cleaning:** đóng tài nguyên, lưu state và giải phóng subsystem.
- **Stopped:** đã kết thúc có trật tự.
- **Forced:** không thể hoàn tất graceful shutdown trước deadline hoặc bị môi trường cưỡng bức.

Không phải mọi chương trình đều cần state machine đầy đủ, nhưng tên trạng thái giúp làm rõ trách nhiệm và thứ tự.

## 7. Cooperative stop và điểm kiểm tra an toàn

Trong cooperative shutdown, thành phần nhận yêu cầu dừng và tự kiểm tra tại các điểm an toàn (safe points/checkpoints). Nó không bị ngắt tùy ý giữa một thao tác không thể đảo ngược.

Ví dụ khái niệm:

~~~text
while work_available():
    if stop_requested():
        save_checkpoint_if_needed()
        break

    item = take_next_item()
    process(item)
    commit_or_record_progress()
~~~

Safe point có thể là:

- Giữa hai item của batch.
- Sau khi transaction commit hoặc rollback.
- Sau khi hoàn tất một message.
- Trước khi bắt đầu operation mới.
- Khi event loop quay lại vòng lặp chính.
- Sau khi một callback hoặc critical section kết thúc.

Nếu safe point quá thưa, stop latency có thể dài. Nếu kiểm tra quá dày, chi phí polling hoặc synchronization có thể tăng. Cần chọn điểm phù hợp với tính nhất quán và thời gian phản hồi mong muốn.

## 8. Stop token, flag và cancellation signal nội bộ

Một chương trình có thể biểu diễn stop request bằng:

- Atomic boolean hoặc flag.
- Event/semaphore/condition variable.
- Cancellation token được truyền tới task.
- Message trên control queue.
- Event loop notification.
- Deadline hoặc cancellation context.
- Handle do supervisor quản lý.

Một flag đơn giản phù hợp với vòng lặp polling, nhưng không tự đánh thức thread đang block vô hạn trên I/O hoặc condition. Khi đó cần kết hợp cancellation-aware wait, timeout, close channel/socket theo contract hoặc gửi wake-up event.

Stop token nên có semantics rõ: một lần set có giữ trạng thái vĩnh viễn không, có reset được không, nhiều caller có thể request đồng thời không và child task có kế thừa token hay không.

## 9. Truyền yêu cầu dừng qua các thành phần

Một service có thể có listener, request handler, worker pool, scheduler, connection pool và background task. Yêu cầu dừng cần truyền tới những thành phần liên quan theo thứ tự.

~~~mermaid
flowchart TD
    E["External stop request"]
    C["Application shutdown coordinator"]
    L["Stop admission / listener"]
    W["Worker and task groups"]
    Q["Drain queues / in-flight work"]
    R["Release resources"]
    P["Process exits"]
    E --> C --> L
    C --> W
    L --> Q
    W --> Q
    Q --> R --> P
~~~

Coordinator hoặc supervisor nội bộ giúp tránh mỗi subsystem tự phản ứng theo cách khác nhau. Nó có thể quản lý deadline chung, thứ tự dừng và tổng hợp lỗi cleanup.

Không nên chỉ set một global flag rồi kỳ vọng mọi thread tự biết cách dừng nếu các thành phần không có cơ chế wake-up hoặc propagation.

## 10. Race giữa nhiều nguồn yêu cầu dừng

Một process có thể nhận nhiều yêu cầu gần như đồng thời:

- Người dùng yêu cầu thoát.
- Service manager gửi termination.
- Một worker báo fatal error.
- Deadline của job hết hạn.
- Health monitor đánh dấu instance cần thay thế.
- Resource quan trọng bị thu hồi.

Cần quy định cách hợp nhất:

- Lần request đầu tiên chuyển state từ Running sang StopRequested.
- Request sau có thể bổ sung reason hoặc nâng mức urgency.
- Deadline mới có thể sớm hơn deadline cũ, nhưng không nên vô tình kéo dài thời gian đã cam kết với môi trường.
- Fatal condition có thể yêu cầu bỏ qua một số bước drain.
- Forced termination không chờ coordinator hoàn tất.

State transition nên atomic hoặc được serialize qua event loop/lock phù hợp. Nếu nhiều thread cùng khởi động cleanup, tài nguyên có thể bị đóng hai lần hoặc thứ tự cleanup bị đảo.

## 11. Idempotency của stop request

Stop request nên idempotent: gửi một lần hay nhiều lần không làm hệ thống thực hiện cleanup lặp lại gây hỏng state.

Ví dụ:

- Lần đầu chuyển Running → StopRequested.
- Request tiếp theo chỉ ghi nhận reason bổ sung hoặc trả về “đã đang dừng”.
- Cleanup task chỉ được khởi chạy một lần.
- Release resource kiểm tra ownership/state trước khi close.
- Shutdown coordinator có một kết quả cuối cùng được chia sẻ cho các caller.

Idempotency đặc biệt quan trọng vì signal, control message hoặc API request có thể bị lặp, retry hoặc đến từ nhiều supervisor. Không nên giả định stop request luôn được gửi đúng một lần.

## 12. Ngừng nhận công việc mới (quiescing)

Quiescing là bước ngừng admission trước khi drain. Mục tiêu là không để hệ thống nhận thêm công việc mới trong khi đang giảm dần số operation còn lại.

Có thể cần:

- Gỡ instance khỏi load balancer/service discovery.
- Đặt readiness thành false.
- Ngừng accept connection mới.
- Từ chối request mới bằng response phù hợp.
- Dừng consumer nhận message mới.
- Ngừng scheduler tạo job.
- Ngừng phát sinh callback hoặc timer mới.
- Chặn enqueue vào worker pool.

Nếu chỉ dừng worker nhưng listener vẫn nhận request, queue có thể tiếp tục tăng và shutdown không bao giờ hoàn tất. Quiescing cần bao phủ mọi đường admission.

## 13. Drain công việc đang chạy

Sau khi ngừng nhận việc mới, hệ thống có thể chờ các operation hiện tại hoàn tất.

Drain policy cần xác định:

- Có chờ tất cả operation hay chỉ operation quan trọng?
- Request nào được phép hoàn tất?
- Operation nào có thể cancel?
- Queue hiện tại được xử lý hết hay bỏ phần còn lại?
- Message đã nhận nhưng chưa commit được xử lý ra sao?
- Có cần flush response hoặc acknowledgment không?
- Deadline tổng là bao lâu?

Drain không nhất thiết là “chờ mọi thứ vô hạn”. Một request bị treo hoặc downstream không phản hồi có thể giữ shutdown mãi. Mỗi operation nên có deadline riêng và shutdown coordinator cần một deadline tổng.

## 14. Dừng queue consumer và xử lý message chưa hoàn tất

Với message queue hoặc stream consumer, dừng an toàn cần phân biệt:

- Message chưa được nhận.
- Message đã nhận nhưng chưa xử lý.
- Message đang xử lý.
- Message đã xử lý nhưng chưa commit/ack.
- Message đã commit/ack.

Nếu process dừng sau khi xử lý nhưng trước ack, message có thể được giao lại. Handler cần idempotent hoặc dùng transaction/ack semantics phù hợp để tránh side effect lặp.

Một chiến lược phổ biến là ngừng poll message mới, hoàn tất hoặc cancel message đang xử lý theo deadline, commit offset/ack sau khi kết quả bền vững, rồi đóng consumer. Chi tiết phụ thuộc delivery guarantee của broker.

## 15. Deadline và grace period

Grace period là khoảng thời gian môi trường cho phép process dừng có trật tự trước khi cưỡng bức kết thúc. Deadline nên được truyền từ ngoài vào và giảm dần qua các bước shutdown.

Ví dụ:

~~~text
shutdown_deadline = now + grace_period

stop_admission()
remaining = shutdown_deadline - now
drain_in_flight(remaining)

remaining = shutdown_deadline - now
cleanup_resources(remaining)

if now >= shutdown_deadline:
    report_incomplete_shutdown()
~~~

Mỗi subsystem không nên tự bắt đầu một timeout đầy đủ mới, vì tổng thời gian có thể vượt grace period. Hãy dùng một deadline chung và tính thời gian còn lại.

Cần dành headroom cho scheduler delay, log flush và process exit. Nếu grace period của ứng dụng dài hơn thời gian môi trường cho phép, ứng dụng có thể bị kill trước khi cleanup hoàn tất.

## 16. Signal và control notification từ OS

Một số OS cung cấp signal hoặc cơ chế control notification để báo process cần dừng, reload hoặc xử lý một sự kiện khác.

Trên các hệ Unix-like, signal như SIGTERM thường được dùng để yêu cầu kết thúc có trật tự; SIGINT thường gắn với yêu cầu ngắt từ terminal; SIGKILL là dạng kết thúc cưỡng bức mà process không thể bắt hoặc trì hoãn. Trên Windows, console control event và service control notification có semantics riêng.

Không nên giả định mọi OS có cùng signal, cùng khả năng xử lý hoặc cùng thứ tự. Handler trong signal context bị giới hạn về thao tác an toàn; thường chỉ nên ghi nhận cờ hoặc gửi notification tới control loop, rồi thực hiện cleanup trong context bình thường.

## 17. Service manager và supervisor

Service manager hoặc process supervisor có thể quản lý start, stop, restart và health của process. Nó có thể gửi graceful stop request, chờ trong một khoảng thời gian rồi force terminate nếu process không thoát.

Ứng dụng cần biết:

- Cơ chế nhận stop notification.
- Grace period và deadline.
- Có được restart tự động không.
- Process có được chạy như daemon/service không.
- Working directory, identity và environment khi shutdown.
- Có hook pre-stop hoặc post-stop không.
- Log và exit status được thu thập thế nào.

Restart policy của supervisor không thay thế shutdown correctness. Nếu process thoát với lỗi, supervisor có thể khởi chạy lại; nếu shutdown bị treo, nó có thể force kill. Cần tránh restart loop do shutdown hoặc cleanup luôn thất bại.

## 18. Container orchestrator và deployment termination

Trong môi trường container/orchestrator, instance có thể được yêu cầu kết thúc khi rollout, scale down, reschedule hoặc node drain.

Một chu trình thường có:

1. Instance bị đánh dấu không nhận traffic mới.
2. Lifecycle hook hoặc stop notification được gửi.
3. Process bắt đầu quiesce và drain.
4. Hết termination grace period thì runtime có thể gửi force kill.
5. Container được đánh dấu kết thúc và resource được thu hồi.

Readiness và endpoint removal có thể không xảy ra tức thời ở mọi thành phần. Có thể tồn tại propagation delay giữa control plane, load balancer và service discovery. Ứng dụng cần xử lý request đến muộn trong giai đoạn drain.

Không nên dựa hoàn toàn vào pre-stop hook; process vẫn cần phản ứng với termination signal và có deadline dự phòng.

## 19. User request và giao diện ứng dụng

Ứng dụng desktop, CLI hoặc interactive tool có thể nhận yêu cầu dừng từ người dùng:

- Đóng cửa sổ.
- Chọn Exit/Quit.
- Nhấn Ctrl+C.
- Chọn Cancel cho một operation.
- Gửi lệnh stop qua admin interface.

Cần phân biệt đóng một view với kết thúc toàn application. Một cửa sổ đóng có thể chỉ dừng một subsystem; CLI nhận Ctrl+C có thể yêu cầu dừng toàn process hoặc chỉ hủy command hiện tại tùy contract.

Nếu cần xác nhận trước khi thoát vì có dữ liệu chưa lưu, UI có thể hỏi người dùng. Nhưng service không tương tác thường không thể chờ một dialog; nó cần policy tự động như flush, checkpoint hoặc abort theo deadline.

## 20. Stop condition nội bộ và ưu tiên an toàn dữ liệu

Điều kiện dừng có thể phát sinh từ state nghiệp vụ:

- Đạt quota hoặc giới hạn operation.
- Không còn dữ liệu.
- Phát hiện invariant bị vi phạm.
- Kết quả không thể đảm bảo consistency.
- Transaction cần rollback.
- Credential hết hạn hoặc quyền bị thu hồi.
- Dependency quan trọng mất kết nối quá lâu.

Không phải mọi lỗi đều yêu cầu kết thúc process. Có lỗi chỉ nên fail một request; lỗi khác có thể disable một feature; lỗi nghiêm trọng có thể yêu cầu fail-fast toàn process.

Policy nên phân loại lỗi theo phạm vi ảnh hưởng và khả năng phục hồi. Tiếp tục chạy sau một lỗi làm hỏng invariant có thể nguy hiểm hơn shutdown có kiểm soát.

## 21. Cancellation của operation khác với shutdown của process

Cancellation thường nhắm tới một operation cụ thể. Shutdown nhắm tới vòng đời của một thành phần hoặc toàn application.

Một request bị client cancel có thể dừng query hoặc computation tương ứng, nhưng không nên đóng connection pool dùng chung. Một job hết deadline có thể bị cancel trong khi worker tiếp tục nhận job khác.

Cancellation propagation cần xác định:

- Child operation có nhận token/deadline của parent không?
- Có thể cancel sau khi commit đã bắt đầu không?
- Operation có thể rollback không?
- Cancellation có được coi là lỗi không?
- Có cleanup/finally action nào vẫn phải chạy?
- Resource được release trước khi báo operation đã canceled chưa?

Cancellation thường là cooperative; nếu operation đang ở API block không hỗ trợ cancel, cần timeout, interrupt hoặc đóng resource theo contract.

## 22. Dừng thread, task và event loop

Thread hoặc task cần một cách nhận stop request và thoát khỏi wait. Chỉ đặt cờ dừng không đủ nếu thread đang chờ vô hạn trên socket, queue hoặc condition variable.

Các cách đánh thức:

- Cancellation-aware wait.
- Timeout hữu hạn rồi kiểm tra token.
- Enqueue sentinel/poison message.
- Signal condition/event.
- Đóng channel hoặc socket nếu contract cho phép.
- Gửi wake-up event cho event loop.
- Hủy timer và ngăn callback mới.

Với event loop, shutdown cần ngừng đăng ký event mới, quyết định xử lý hay bỏ event đang queue, chờ callback in-flight và đóng selector/handle. Không nên dừng event loop trước khi các task cleanup phụ thuộc vào nó hoàn tất.

## 23. Child process và process tree

Process cha có thể tạo child process, helper hoặc subprocess. Khi cha shutdown, cần quyết định child sẽ:

- Tiếp tục độc lập.
- Nhận stop request.
- Bị chờ hoàn tất.
- Bị terminate khi hết deadline.
- Được chuyển giao cho supervisor khác.

Không phải mọi child tự động kết thúc khi parent thoát; hành vi phụ thuộc OS, process group/job object, handle và supervisor. Nếu child giữ pipe hoặc file handle, parent có thể chờ EOF không bao giờ tới.

Cần quản lý process group/tree, thu hồi handle, đọc hết stdout/stderr cần thiết và tránh để zombie/orphan process theo semantics nền tảng.

## 24. Cleanup và thứ tự giải phóng tài nguyên

Cleanup cần diễn ra theo dependency order. Thành phần tạo hoặc phụ thuộc vào resource thường phải dừng trước khi resource nền bị đóng.

Một trình tự khái niệm:

1. Ngừng admission và nguồn tạo công việc mới.
2. Dừng scheduler, timer và producer.
3. Drain request/task/message đang chạy.
4. Dừng worker và callback source.
5. Flush log, telemetry và buffered output.
6. Commit/rollback transaction hoặc lưu checkpoint.
7. Đóng pool, connection, file và device handle.
8. Release runtime resources và module.
9. Ghi shutdown result và thoát process.

Thứ tự thật phụ thuộc dependency graph. Ví dụ logger cần sống tới sau khi các subsystem khác ghi log; event loop có thể cần sống để chạy cleanup callback; database connection cần được giữ tới khi transaction cuối cùng hoàn tất.

## 25. Cleanup phải có giới hạn và xử lý lỗi

Cleanup cũng có thể thất bại hoặc bị treo:

- Network close chờ peer.
- Flush log block vì disk/network.
- Callback cleanup ném exception.
- Resource đã bị đóng trước đó.
- Một subsystem phụ thuộc vào subsystem đã dừng.
- Lock bị giữ bởi thread không còn tiến triển.

Cần quy định cleanup nào best-effort, cleanup nào bắt buộc và lỗi nào làm thay đổi exit status. Mỗi bước cần timeout phù hợp; lỗi ở một bước không nên vô tình bỏ qua mọi cleanup còn lại nếu vẫn an toàn để tiếp tục.

Cleanup nên idempotent và ghi nhận kết quả. Không nên che giấu tất cả lỗi bằng một catch-all rỗng; cũng không nên để một lỗi phụ ngăn việc release các tài nguyên quan trọng khác.

## 26. Force termination và giới hạn của cleanup

Force termination kết thúc process mà không chờ cooperative cleanup. Điều này có thể xảy ra khi:

- Grace period hết.
- OS hoặc supervisor buộc kết thúc.
- Process bị kill bởi operator.
- Runtime gặp fatal condition không thể phục hồi.
- Host hoặc máy bị tắt đột ngột.
- Process bị OOM killer hoặc cơ chế resource enforcement kết thúc.

Trong trường hợp đó, finally handler, destructor, atexit hook hoặc shutdown callback có thể không chạy. Không được dựa vào cleanup lúc thoát để bảo đảm dữ liệu quan trọng được ghi bền vững.

Thiết kế cần dùng transaction, write-ahead log, atomic file replacement, checkpoint, idempotent message handling và recovery khi startup để chịu được process chết đột ngột.

## 27. Repeated stop request và escalation

Một supervisor có thể gửi stop request nhiều lần hoặc nâng mức cưỡng chế khi process không thoát.

Một policy có thể là:

- Request đầu tiên bắt đầu graceful shutdown.
- Request tiếp theo nhắc deadline hoặc nâng urgency.
- Gần hết grace period, coordinator bỏ các công việc không thiết yếu.
- Hết deadline, môi trường force terminate.
- Sau restart, hệ thống phục hồi từ checkpoint hoặc durable state.

Ứng dụng nên tránh reset shutdown deadline mỗi khi nhận request lặp. Nếu mỗi request lại gia hạn timeout, process có thể không bao giờ thoát. Nếu request mới nghiêm trọng hơn, policy cần cho phép escalation có kiểm soát.

## 28. Exit status và shutdown reason

Khi process kết thúc, OS hoặc supervisor thường nhận exit status hoặc termination reason. Giá trị này giúp phân biệt:

- Hoàn tất bình thường.
- Người dùng yêu cầu dừng.
- Service manager yêu cầu shutdown.
- Hết deadline.
- Lỗi cấu hình hoặc dependency.
- Fatal error.
- Cleanup thất bại.
- Bị force-kill hoặc crash.

Exit code có giới hạn và semantics khác nhau theo nền tảng. Không nên cố mã hóa mọi chi tiết vào một số nguyên; có thể ghi shutdown reason, correlation ID và cleanup summary vào log/telemetry trước khi thoát.

Không nên trả exit success nếu công việc chưa được lưu bền vững hoặc shutdown thất bại ở một bước bắt buộc. Ngược lại, một stop request bình thường từ supervisor không nhất thiết là lỗi ứng dụng.

## 29. Observability cho stop và shutdown

Để điều tra shutdown chậm hoặc không hoàn tất, nên ghi:

- Nguồn stop request.
- Reason và timestamp nhận request.
- State transition.
- Deadline/grace period còn lại.
- Thời điểm ngừng admission.
- Số operation đang chạy và queue còn lại.
- Task/worker nào chưa kết thúc.
- Cleanup step đang chạy hoặc thất bại.
- Resource được release và resource còn outstanding.
- Exit status hoặc force-termination reason.

Metric hữu ích gồm shutdown duration, drain duration, in-flight count khi bắt đầu dừng, pending queue count, cleanup failure count và số lần forced termination. Không ghi secret hoặc payload nhạy cảm vào shutdown log.

## 30. Kiểm thử điều kiện dừng và stop request

Cần kiểm thử nhiều nguồn và nhiều thời điểm:

- Stop khi process idle.
- Stop khi đang xử lý request.
- Stop giữa batch nhưng sau checkpoint.
- Stop khi transaction đang commit/rollback.
- Nhiều stop request gần như đồng thời.
- Request đến khi shutdown đã bắt đầu.
- Deadline hết trong lúc drain.
- Cleanup step bị treo hoặc lỗi.
- Worker đang block trên queue/socket.
- Child process chưa kết thúc.
- Queue còn message chưa ack.
- Force termination trước khi cleanup hoàn tất.
- Restart và recovery sau khi process bị kill.
- Rolling deployment nhiều instance cùng lúc.

Kiểm tra cả tính đúng dữ liệu, thời gian thoát, resource leak và khả năng nhận traffic sau rollout. Test graceful shutdown đơn giản khi process rảnh không chứng minh shutdown an toàn dưới tải.

## 31. Quy trình thiết kế stop policy

1. Xác định phạm vi cần dừng: operation, worker, subsystem, application hay process.
2. Liệt kê stop condition nội bộ và stop request từ từng nguồn môi trường.
3. Phân loại advisory, graceful, cancellation, deadline và forced termination.
4. Định nghĩa state machine và transition hợp lệ.
5. Chọn stop token/event và cách đánh thức thành phần đang block.
6. Xác định safe point cho từng loại công việc.
7. Ngừng admission trước khi drain.
8. Quy định queue/message/transaction được hoàn tất, hủy hay checkpoint thế nào.
9. Truyền một deadline chung qua các bước shutdown.
10. Định nghĩa thứ tự cleanup theo dependency graph.
11. Làm stop request và cleanup idempotent.
12. Xác định policy khi cleanup lỗi hoặc hết deadline.
13. Quản lý child process, thread, task và callback.
14. Ghi shutdown reason, duration và outstanding work.
15. Kiểm thử graceful, repeated request, timeout, force kill và recovery.

## 32. Những nhầm lẫn cần tránh

**“Stop request nghĩa là process phải thoát ngay.”** Không. Nó có thể khởi động quiesce, drain và cleanup trước khi process kết thúc.

**“Điều kiện dừng và yêu cầu dừng là một.”** Không. Điều kiện là tiêu chí; request là tín hiệu/yêu cầu khiến thành phần xem xét chuyển trạng thái.

**“Set cờ stop là đủ.”** Không. Thread đang block cần được đánh thức; task con và subsystem cần nhận propagation.

**“Dừng worker đồng nghĩa service đã ngừng nhận việc.”** Không. Listener, scheduler hoặc consumer có thể tiếp tục tạo công việc.

**“Drain có thể chờ vô hạn.”** Không. Cần deadline và policy cho operation bị treo.

**“Signal nào cũng có thể xử lý giống nhau.”** Không. OS và signal/control mechanism có semantics, khả năng handler và giới hạn khác nhau.

**“Cleanup luôn chạy khi process kết thúc.”** Không. Force termination, crash hoặc mất điện có thể bỏ qua cleanup handler.

**“Một stop request chỉ đến một lần.”** Không. Request có thể lặp hoặc đến đồng thời từ nhiều nguồn; cần idempotency và escalation policy.

**“Đóng connection pool trước khi drain là an toàn.”** Không. Operation đang chạy có thể còn cần connection để hoàn tất hoặc rollback.

**“Exit code success chứng minh mọi dữ liệu đã được lưu.”** Không. Cần durability/recovery semantics và shutdown evidence.

**“Container termination chỉ là chuyện của orchestrator.”** Không. Ứng dụng phải phản ứng với request, readiness, deadline và force termination.

## 33. Ghi nhớ

Dừng chủ động và yêu cầu dừng từ môi trường là hai phần của cùng một lifecycle policy. Chương trình cần biết điều kiện nào khiến nó ngừng công việc, nguồn nào có thể yêu cầu dừng và cách hoàn tất an toàn trong thời gian cho phép.

Hãy nhớ:

1. **Phân biệt condition và request:** một bên là tiêu chí, một bên là tín hiệu/yêu cầu.
2. **Xác định phạm vi:** cancel operation, stop worker, shutdown subsystem hay kết thúc process.
3. **Dùng cooperative stop:** ghi nhận yêu cầu và kiểm tra tại safe point.
4. **Truyền request đầy đủ:** đánh thức thread/task đang block và ngừng admission ở mọi đường vào.
5. **Thiết kế state machine:** quiesce, drain, cleanup, stopped hoặc forced.
6. **Idempotent và xử lý race:** nhiều nguồn có thể gửi request lặp hoặc đồng thời.
7. **Dùng deadline chung:** grace period phải bao trùm drain và cleanup.
8. **Chịu được force termination:** dữ liệu quan trọng cần transaction, checkpoint và recovery, không phụ thuộc cleanup hook.
9. **Quan sát và kiểm thử:** ghi reason, transition, outstanding work, cleanup result và exit status.

Một runtime có khả năng dừng đáng tin cậy phải chuyển được từ hoạt động bình thường sang trạng thái kết thúc có kiểm soát, đồng thời biết giới hạn khi môi trường không còn chờ. Khi điều kiện, nguồn yêu cầu, deadline và trách nhiệm cleanup được định nghĩa rõ, chương trình có thể kết thúc an toàn hơn dù chạy độc lập, dưới supervisor, trong container hay trên hệ thống phân tán, không phụ thuộc ngôn ngữ lập trình.
