# Chờ công việc đang chạy hoàn thành trong ngân sách thời gian

## 1. Vì sao shutdown cần chờ công việc đang chạy?

Khi một chương trình dừng, công việc có thể vẫn đang diễn ra: request đang xử lý, transaction chưa commit, file đang flush, message đã nhận nhưng chưa ack, I/O chưa hoàn tất hoặc worker đang giữ tài nguyên. Kết thúc process ngay lập tức có thể làm mất kết quả, để lại trạng thái dở dang hoặc khiến hệ thống bên ngoài không biết operation đã thành công hay chưa.

**Graceful shutdown** là quá trình ngừng nhận công việc mới, cho công việc đang chạy cơ hội hoàn tất trong một khoảng thời gian được giới hạn, rồi đóng các tài nguyên theo thứ tự có kiểm soát. Nếu không thể hoàn tất trước deadline, chương trình cần chuyển sang cancellation, persist/requeue công việc hoặc force termination theo policy.

Bài học thuộc chương **Dừng và dọn dẹp** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong module này là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào.

**Ý chính:** shutdown phải có deadline chung. Mọi phase và operation con cần dùng phần ngân sách còn lại của deadline đó; không tự cấp lại toàn bộ timeout ở mỗi tầng. Chờ vô hạn có thể khiến process không bao giờ dừng, còn dừng quá sớm có thể làm mất công việc.

## 2. Graceful shutdown là gì?

Graceful shutdown là quy trình kết thúc có trật tự, trong đó chương trình:

- Ngừng nhận công việc mới.
- Cho công việc đang chạy hoàn tất trong giới hạn thời gian.
- Xử lý hoặc lưu trạng thái của công việc chưa hoàn tất.
- Đóng kết nối và tài nguyên đang sở hữu.
- Dừng worker, scheduler và background activity.
- Báo trạng thái kết thúc cho supervisor hoặc hệ điều hành.

Graceful không có nghĩa mọi công việc chắc chắn hoàn thành. Nó có nghĩa chương trình có chính sách rõ cho cả trường hợp hoàn tất lẫn trường hợp không đủ thời gian.

## 3. Phân biệt shutdown, cleanup, cancellation và termination

| Khái niệm | Ý nghĩa |
| --- | --- |
| Shutdown | Quy trình đưa chương trình hoặc subsystem vào trạng thái dừng |
| Drain | Ngừng nhận việc mới và chờ việc đang xử lý đi tới trạng thái kết thúc |
| Cleanup | Giải phóng tài nguyên, flush dữ liệu và đóng dependency |
| Cancellation | Yêu cầu một công việc đang chạy dừng theo cơ chế hợp tác |
| Timeout | Giới hạn thời gian chờ cho một operation hoặc phase |
| Termination | Kết thúc process hoặc execution context |
| Force termination | Kết thúc cưỡng bức khi graceful path không hoàn tất |

Các khái niệm liên quan nhưng không thay thế nhau. Ví dụ, gửi cancellation không bảo đảm task đã dừng; đóng listener không có nghĩa request đang xử lý đã hoàn tất.

## 4. Vòng đời shutdown theo trạng thái

Một service có thể mô hình hóa shutdown bằng các trạng thái:

~~~text
RUNNING
   |
   v
QUIESCING
   |  stop accepting new work
   v
DRAINING
   |  wait for in-flight work
   v
CLEANING
   |  close resources and dependencies
   v
STOPPED

If deadline expires:
   DRAINING or CLEANING
          |
          v
      CANCELLING
          |
          v
      FORCING STOP
~~~

Tên trạng thái cụ thể tùy hệ thống. Điều quan trọng là mỗi trạng thái có điều kiện vào/ra và hành động rõ ràng.

## 5. Ngân sách thời gian shutdown

**Shutdown time budget** là tổng thời gian tối đa mà chương trình được phép dùng để dừng một cách có trật tự.

Ví dụ, supervisor cho process 30 giây trước khi force terminate. Process phải hoàn thành stop admission, drain, cleanup và báo kết thúc trong khoảng thời gian đó.

Ngân sách cần bao gồm:

- Thời gian phát hiện và xử lý tín hiệu dừng.
- Thời gian ngừng nhận việc mới.
- Thời gian drain công việc đang chạy.
- Thời gian cancellation và cleanup.
- Thời gian flush log/telemetry cần thiết.
- Một khoảng dự phòng để process thoát trước hard deadline.

Không nên dùng toàn bộ ngân sách cho drain rồi mới bắt đầu cleanup. Nếu drain hết 30 giây, process có thể bị supervisor kill trước khi đóng tài nguyên.

## 6. Deadline khác timeout tương đối

Timeout tương đối là khoảng thời gian một operation được phép chờ, ví dụ 5 giây. Deadline là thời điểm cuối cùng mà operation phải kết thúc.

Nếu mỗi phase tự bắt đầu một timeout 5 giây, bốn phase tuần tự có thể kéo dài gần 20 giây. Nếu tất cả dùng một deadline chung, tổng thời gian vẫn bị chặn bởi ngân sách ban đầu.

~~~text
shutdown deadline = shutdown start + total budget

remaining budget = deadline - current monotonic time
~~~

Deadline giúp các phase phối hợp và tránh cộng dồn timeout ngoài dự kiến.

## 7. Dùng monotonic clock để tính thời gian còn lại

Deadline shutdown nên dựa trên monotonic clock, tức đồng hồ đo thời gian trôi qua không bị điều chỉnh lùi/tiến như wall clock.

Wall clock cần cho timestamp lịch hoặc log có ngày giờ. Monotonic clock phù hợp để tính elapsed time, timeout và remaining budget.

Nếu dùng wall clock, đồng hồ hệ thống có thể được đồng bộ hoặc điều chỉnh trong lúc shutdown, khiến phép tính timeout kéo dài hoặc hết hạn sớm bất ngờ.

Không nên lưu monotonic timestamp như một thời điểm lịch để dùng qua reboot hoặc trên máy khác. Nó chỉ có ý nghĩa trong clock domain mà runtime/OS định nghĩa.

## 8. Truyền ngân sách còn lại xuống operation con

Mỗi phase hoặc dependency nên nhận deadline chung hoặc remaining budget, không tự tạo timeout đầy đủ mới.

Ví dụ:

~~~text
total shutdown budget: 30 s
elapsed before drain:   4 s
remaining at drain:   26 s

drain uses at most remaining budget
cleanup receives the new remaining budget
~~~

Nếu drain dùng 18 giây, cleanup chỉ còn 8 giây. Database close, telemetry flush và worker join phải chia phần còn lại theo policy.

### Quy tắc

- Truyền deadline hoặc cancellation context xuyên qua call chain.
- Tính lại remaining budget ngay trước mỗi operation.
- Không chuyển timeout âm thành một thời gian chờ mặc định vô hạn.
- Đặt giới hạn tối đa riêng cho từng operation nếu cần.
- Giữ reserve cho bước kết thúc process và supervisor handoff.

## 9. Chia ngân sách theo phase

Ngân sách có thể được chia thành các khoảng dự kiến:

| Phase | Mục tiêu | Ví dụ với tổng 30 giây |
| --- | --- | ---: |
| Stop admission | Ngừng nhận việc mới | 2 giây |
| Drain | Chờ công việc đang chạy | 18 giây |
| Cancel and cleanup | Hủy phần còn lại, đóng tài nguyên | 6 giây |
| Final flush/exit | Flush tối thiểu và thoát | 2 giây |
| Reserve | Dự phòng scheduler/supervisor | 2 giây |

Đây chỉ là ví dụ. Tỷ lệ thực tế cần dựa trên workload, SLO, dependency và hành vi của supervisor.

Một số phase có thể chạy song song nếu không phụ thuộc nhau. Khi chạy song song, tổng thời gian được quyết định bởi nhánh chậm nhất nhưng mỗi nhánh vẫn phải tuân theo deadline chung.

## 10. Ngừng nhận công việc mới trước khi drain

Drain chỉ có ý nghĩa nếu hệ thống ngừng tạo thêm công việc mới. Nếu tiếp tục nhận request trong lúc chờ, số việc cần drain có thể không bao giờ về 0.

Stop admission có thể gồm:

- Đánh dấu instance không còn nhận request.
- Ngừng accept kết nối mới.
- Ngừng poll message mới.
- Từ chối job mới hoặc đưa chúng về queue.
- Tắt scheduler tạo công việc định kỳ.
- Ngăn producer nội bộ enqueue task mới.

Các nguồn tạo việc phải được đóng đồng bộ. Chỉ ngừng HTTP listener nhưng để cron scheduler tiếp tục tạo job vẫn có thể làm shutdown không kết thúc.

## 11. Readiness và routing trong quá trình shutdown

Trong hệ thống có load balancer hoặc service discovery, instance cần báo rằng nó không còn sẵn sàng nhận traffic mới.

Một quy trình thường gặp:

1. Chuyển readiness sang not-ready hoặc deregister instance.
2. Chờ control plane/load balancer cập nhật routing trong giới hạn thời gian.
3. Ngừng accept request mới tại listener.
4. Giữ các request đã được nhận để drain.

Readiness propagation có thể có độ trễ. Vì vậy, ứng dụng vẫn cần xử lý request mới đến trong khoảng chuyển tiếp bằng cách từ chối có kiểm soát hoặc đóng kết nối phù hợp.

Không nên giả định thay readiness thành false làm mọi client lập tức ngừng gửi request.

## 12. Xác định thế nào là công việc đang chạy

Trước khi drain, cần định nghĩa một đơn vị công việc và điều kiện hoàn tất:

- Request đã được nhận nhưng chưa gửi response.
- Message đã được lấy khỏi broker nhưng chưa ack.
- Job đã bắt đầu nhưng chưa persist kết quả.
- Transaction đã mở nhưng chưa commit/rollback.
- I/O đã submit nhưng completion chưa được xử lý.
- Task đang chạy hoặc đang chờ continuation.
- Background job đang thực hiện side effect.

Không phải mọi task trong runtime đều là công việc cần chờ. Một số task chỉ phục vụ telemetry, cache refresh hoặc housekeeping và có thể dừng sớm. Cần phân loại theo mức độ quan trọng và khả năng khôi phục.

## 13. Theo dõi in-flight work

Một service có thể duy trì bộ đếm hoặc registry cho công việc đang hoạt động:

- Tăng khi nhận hoặc bắt đầu một đơn vị công việc.
- Giảm khi operation hoàn tất hoặc đã được chuyển giao an toàn.
- Ghi nhận trạng thái cancellation và cleanup.
- Không giảm chỉ vì caller timeout nếu operation nền vẫn đang chạy.

Điều kiện drain hoàn tất thường là không còn work item thuộc nhóm phải hoàn thành, hoặc mọi item còn lại đã được persist/requeue theo contract.

Counter cần cập nhật an toàn khi nhiều thread/task hoàn tất đồng thời. Nếu tăng/giảm sai ở exception hoặc cancellation path, shutdown có thể chờ mãi hoặc kết thúc quá sớm.

## 14. Chờ task hoàn thành

Runtime có thể cung cấp cơ chế chờ task group, future, worker pool hoặc completion signal. Cơ chế nào cũng cần hỗ trợ deadline.

Một mẫu tổng quát:

~~~text
stop accepting work
signal workers to finish current items
wait until:
    all required work completes
    OR shared shutdown deadline expires
~~~

Không nên join từng worker với timeout đầy đủ lặp lại. Nếu có 10 worker, mỗi worker chờ 10 giây nối tiếp có thể làm tổng thời gian vượt xa ngân sách.

Có thể chờ đồng thời một nhóm worker bằng cùng deadline, sau đó xử lý những worker chưa dừng.

## 15. Queue drain và chính sách công việc chưa xử lý

Khi dừng consumer, queue có thể còn công việc chưa bắt đầu. Cần chọn chính sách:

- Để nguyên trong durable queue cho instance khác xử lý.
- Nack/requeue message đã nhận nhưng chưa hoàn tất.
- Persist job state và checkpoint.
- Chuyển công việc sang dead-letter queue nếu không thể xử lý.
- Từ chối enqueue mới ngay khi bắt đầu shutdown.
- Hủy công việc ephemeral nếu contract cho phép mất.

Không nên xóa queue hoặc discard mọi item chỉ để shutdown nhanh nếu công việc có yêu cầu durability.

## 16. Worker pool và background scheduler

Worker pool thường cần hai bước:

1. Ngừng cấp task mới cho worker.
2. Chờ task hiện tại hoàn tất hoặc đạt deadline.

Background scheduler cần ngừng tạo lần chạy tiếp theo. Với job định kỳ đang chạy, policy có thể:

- Chờ hoàn tất.
- Yêu cầu cancellation hợp tác.
- Lưu checkpoint để tiếp tục sau restart.
- Đánh dấu job interrupted để hệ thống điều phối xử lý lại.

Nếu scheduler dừng sau worker pool, nó có thể enqueue thêm việc trong lúc drain. Thứ tự shutdown phải ngăn nguồn tạo việc trước khi chờ consumer.

## 17. Cancellation hợp tác

Cancellation thường là tín hiệu yêu cầu task dừng tại điểm an toàn, không phải lệnh buộc CPU lập tức ngừng chạy task.

Task cần:

- Kiểm tra cancellation tại các điểm phù hợp.
- Không bắt đầu side effect mới sau khi đã nhận tín hiệu dừng.
- Hoàn tất hoặc rollback phần trạng thái đang thay đổi.
- Giải phóng tài nguyên cục bộ.
- Báo trạng thái kết thúc cho owner.

Task không kiểm tra cancellation có thể tiếp tục chạy quá deadline. Một operation native hoặc blocking call có thể không hỗ trợ cancellation; khi đó cần timeout, close handle, process isolation hoặc cơ chế interrupt phù hợp.

## 18. Cancellation khác timeout

Timeout giới hạn thời gian chờ. Cancellation yêu cầu operation dừng. Hai việc có thể xảy ra cùng lúc nhưng không đồng nghĩa:

- Caller hết timeout trong khi operation vẫn chạy.
- Cancellation được gửi nhưng task chỉ quan sát ở điểm kiểm tra sau đó.
- I/O request được cancel nhưng completion event vẫn đến.
- Operation đã commit side effect trước khi cancellation được xử lý.

Khi shutdown, cần phân biệt task đã nhận cancellation với task đã thực sự hoàn tất cleanup.

## 19. Deadline của request và deadline shutdown

Một request đang xử lý có thể đã có deadline riêng. Khi shutdown bắt đầu, request chỉ còn được phép chạy trong phần nhỏ hơn giữa request deadline và shutdown deadline.

~~~text
effective deadline =
    min(request deadline, shutdown deadline)
~~~

Nếu request deadline đến trước, request kết thúc theo policy bình thường. Nếu shutdown deadline đến trước, process cần dừng operation hoặc lưu trạng thái theo shutdown policy.

Không nên gia hạn request vô hạn chỉ vì process đang drain. Ngược lại, cũng không nên hủy mọi request ngay lập tức nếu ngân sách còn đủ và việc hoàn tất an toàn có giá trị.

## 20. Nested operations và timeout bị cộng dồn

Một request có thể gọi database, service ngoài, storage và message broker. Nếu mỗi dependency tự dùng timeout 10 giây, một request có thể mất nhiều lần 10 giây trong khi shutdown chỉ còn 8 giây.

Deadline phải được truyền xuống:

- Pool acquire.
- DNS lookup.
- Connect/handshake.
- Database query.
- Remote procedure call.
- File flush.
- Message publish/ack.

Mỗi operation cần dừng chờ khi remaining budget hết, nhưng phải xử lý rõ trạng thái side effect nếu timeout không thể hủy operation bên dưới.

## 21. Dừng network server và listener

Với server TCP/HTTP, shutdown thường cần:

- Đánh dấu instance không nhận traffic mới.
- Ngừng accept connection mới.
- Quy định xử lý connection đã mở.
- Chờ request in-flight hoàn tất.
- Đóng keep-alive/idle connection theo policy.
- Kết thúc WebSocket hoặc streaming session có thông báo nếu protocol hỗ trợ.
- Đóng listener và socket đúng thứ tự.

Một connection đã mở có thể chưa có request đang chạy. Cần phân biệt connection idle, request in-flight, stream dài hạn và connection đang handshake.

## 22. Long-lived connection và streaming

WebSocket, streaming response, subscription hoặc tunnel có thể sống lâu hơn shutdown budget.

Chính sách có thể gồm:

- Gửi close frame hoặc shutdown notice.
- Ngừng nhận message mới.
- Cho message đang xử lý hoàn tất.
- Persist cursor/offset hoặc subscription state.
- Đóng connection trước deadline.

Không nên chờ vô hạn một client không phản hồi. Cần deadline và fallback đóng connection.

## 23. Message broker và acknowledgment

Với message consumer, cần xác định trạng thái message khi shutdown:

- Đã nhận nhưng chưa bắt đầu.
- Đang xử lý.
- Side effect đã hoàn tất nhưng chưa ack.
- Đã ack.
- Đang retry hoặc requeue.

Nếu consumer dừng trước khi ack, broker có thể giao lại message sau visibility timeout hoặc lease expiration. Điều này có thể tạo duplicate delivery.

### Quy tắc an toàn

- Ngừng poll message mới.
- Chờ xử lý message hiện tại trong budget.
- Ack chỉ sau khi side effect đạt trạng thái được contract yêu cầu.
- Nack/requeue hoặc để lease hết hạn khi chưa hoàn tất.
- Dùng idempotency/deduplication để chịu được redelivery.

Không nên ack sớm chỉ để giảm shutdown time nếu việc đó có thể làm mất message khi process chết.

## 24. Transaction và tính nhất quán dữ liệu

Shutdown có thể xảy ra khi transaction đang mở. Cần có policy:

- Chờ commit nếu operation đã sẵn sàng và còn budget.
- Rollback nếu transaction chưa thể hoàn tất an toàn.
- Để database tự rollback khi connection bị đóng nếu semantics bảo đảm.
- Persist workflow state để tiếp tục hoặc reconcile sau restart.

Không nên giả định đóng process đồng nghĩa transaction ở mọi dependency đều rollback tức thì. Một request có thể đã gửi lệnh commit nhưng chưa nhận response; kết quả commit có thể chưa rõ với client.

### Unknown outcome

Nếu timeout xảy ra sau khi gửi commit nhưng trước khi nhận xác nhận, hệ thống cần query/reconcile bằng transaction ID hoặc idempotency key. Gửi lại thao tác mù quáng có thể tạo duplicate side effect.

## 25. Persist, checkpoint và resume

Với công việc dài, không phải lúc nào cũng có thể hoàn tất trong shutdown budget. Thay vì giữ process đến vô hạn, có thể:

- Lưu checkpoint định kỳ.
- Persist tiến độ và input đã nhận.
- Lưu cursor/offset.
- Ghi trạng thái job interrupted.
- Requeue công việc chưa hoàn tất.
- Dùng idempotency key cho side effect có thể lặp.

Checkpoint cần có version và consistency contract. Không nên chỉ serialize một phần state trong khi operation đang thay đổi dữ liệu liên quan.

## 26. Dependency shutdown và thứ tự đóng

Các thành phần có quan hệ phụ thuộc. Ví dụ request handler dùng database pool; worker dùng queue; logger gửi log tới remote collector.

Nguyên tắc chung:

- Ngừng producer trước consumer.
- Ngừng admission trước drain.
- Drain công việc trước khi đóng dependency mà nó cần.
- Đóng client connection sau khi operation dùng nó hoàn tất.
- Flush telemetry/log trước khi đóng transport tương ứng.
- Dừng scheduler trước khi dừng worker nhận job từ scheduler.

Thứ tự cụ thể phụ thuộc dependency graph. Đóng database pool trước khi request hoàn tất có thể làm request thất bại; dừng logger quá sớm có thể làm mất thông tin shutdown.

## 27. Cleanup tài nguyên sau drain

Sau khi work đã hoàn tất hoặc được chuyển giao an toàn, có thể cleanup:

- File và socket handle.
- Database/message broker connection.
- Timer và event registration.
- Worker/thread pool.
- Temporary file và memory mapping.
- Native memory và device resource.
- Shared memory hoặc IPC endpoint.
- Child process.
- Runtime subsystem và module.

Cleanup cần có owner rõ ràng và idempotent nếu API hỗ trợ. Không nên giải phóng buffer hoặc native handle khi operation bất đồng bộ vẫn có thể sử dụng chúng.

## 28. Flush log, telemetry và buffered output

Log hoặc telemetry có thể đang nằm trong buffer hoặc queue. Shutdown có thể:

- Ngừng nhận event mới.
- Flush phần dữ liệu cần giữ.
- Chờ exporter/transport trong budget.
- Drop dữ liệu không quan trọng khi deadline gần hết theo policy.
- Ghi một thông báo cuối cùng qua kênh còn hoạt động.

Không nên để telemetry flush chiếm toàn bộ shutdown budget. Có thể dành một giới hạn riêng và giữ reserve để process thoát.

Nếu logger phụ thuộc vào worker pool, cần bảo đảm worker vẫn chạy trong lúc flush. Nếu logger phụ thuộc network, cần quyết định xử lý khi network không phản hồi.

## 29. Runtime shutdown hooks và finalizers

Runtime có thể cung cấp shutdown hook, exit callback, finalizer hoặc cleanup hook. Chúng hữu ích nhưng không phải lúc nào cũng bảo đảm:

- Thứ tự giữa các hook có thể không được xác định.
- Hook có thể chạy đồng thời.
- Hook có thể bị cắt khi process bị force terminate.
- Finalizer có thể chạy trễ hoặc không chạy trước process exit.
- Một hook bị block có thể làm các hook sau không được gọi.

Không nên dựa vào finalizer để hoàn tất transaction hoặc đóng tài nguyên có deadline nghiêm ngặt. Tài nguyên quan trọng cần explicit lifecycle và owner quản lý.

## 30. Signal và yêu cầu dừng từ supervisor

OS hoặc supervisor có thể yêu cầu process dừng bằng signal, control event, service API hoặc container lifecycle event.

Handler nhận yêu cầu dừng nên thực hiện công việc tối thiểu:

- Ghi nhận shutdown requested.
- Đánh thức main loop hoặc coordinator.
- Ngừng nhận công việc mới theo quy trình an toàn.
- Bắt đầu shutdown state machine.

Không nên thực hiện cleanup phức tạp trực tiếp trong signal handler nếu API/OS không bảo đảm các thao tác đó an toàn tại ngữ cảnh handler. Nên chuyển tín hiệu thành event cho thread điều phối xử lý.

## 31. Orchestrator và grace period

Container orchestrator hoặc service manager thường có một khoảng grace period trước khi gửi force termination.

Ứng dụng cần biết:

- Tín hiệu bắt đầu shutdown.
- Tổng grace period hiệu lực.
- Thời gian propagation readiness/routing.
- Deadline để hoàn tất drain.
- Thời gian dành cho cleanup và exit.

Grace period của ứng dụng không nên dài hơn thời gian supervisor thực sự cho phép. Nếu supervisor có hard deadline 30 giây, app nên đặt deadline nội bộ ngắn hơn để có thời gian dự phòng.

## 32. Escalation khi hết ngân sách

Khi remaining budget gần bằng 0, shutdown coordinator cần chuyển trạng thái theo policy:

1. Ngừng mọi admission còn sót.
2. Gửi cancellation cho công việc chưa hoàn tất.
3. Yêu cầu worker và dependency dừng.
4. Persist/requeue công việc còn có thể khôi phục.
5. Đóng tài nguyên còn lại theo thứ tự an toàn nhất có thể.
6. Ghi nhận những operation chưa xác định kết quả.
7. Thoát trước hard deadline hoặc để supervisor force terminate.

Không nên bắt đầu một cleanup operation mới có thể block vô hạn khi deadline đã hết.

## 33. Force termination và giới hạn bảo đảm

Force termination có thể kết thúc process mà không chạy cleanup code. OS thường thu hồi process-owned resources như memory và handle, nhưng không thể tự rollback mọi side effect bên ngoài.

Hệ quả có thể gồm:

- Transaction đã commit nhưng response chưa gửi.
- Message đã xử lý nhưng chưa ack.
- File tạm hoặc dữ liệu chưa flush.
- Remote lease vẫn tồn tại tới khi hết hạn.
- Request client không biết kết quả.
- Child process có thể cần supervisor riêng quản lý.

Vì vậy, hệ thống cần crash recovery, idempotency, durable queue và reconciliation cho operation có side effect.

## 34. Shutdown phải idempotent và chịu được gọi lặp

Shutdown có thể được kích hoạt nhiều lần: signal lặp, admin request, health manager hoặc lỗi nội bộ.

Một implementation tốt nên:

- Chuyển state một cách atomic.
- Chỉ khởi chạy coordinator một lần hoặc hợp nhất các yêu cầu.
- Lần gọi sau không tạo thêm worker/cleanup flow.
- Không close tài nguyên đã được chuyển ownership hoặc đóng.
- Có policy khi lần gọi sau yêu cầu deadline ngắn hơn.

Idempotent shutdown giúp tránh double-close, race và cleanup chạy song song không kiểm soát.

## 35. Shutdown đồng thời và dependency graph

Không phải mọi subsystem đều phải dừng tuần tự. Có thể chia thành các nhóm:

- Nhóm producer cần dừng trước.
- Nhóm worker cần drain.
- Nhóm dependency chỉ được đóng sau khi consumer kết thúc.
- Nhóm telemetry cần flush gần cuối.
- Nhóm resource độc lập có thể cleanup song song.

Một dependency graph giúp xác định thứ tự:

~~~text
Stop schedulers and admission
          |
          v
Drain request and job workers
          |
          v
Finish transactions and I/O
          |
          v
Close database / broker clients
          |
          v
Flush telemetry and logs
          |
          v
Stop runtime workers and exit
~~~

Đồ thị thực tế có thể có nhánh chạy song song. Không được đóng một node khi còn consumer phụ thuộc vào nó.

## 36. Race giữa shutdown và công việc mới

Một race thường gặp:

1. Thread A kiểm tra service đang RUNNING.
2. Thread B chuyển service sang SHUTTING_DOWN.
3. Thread A enqueue một request mới.

Kết quả là công việc mới xuất hiện sau khi drain đã bắt đầu.

### Cách tránh

- Dùng admission gate có đồng bộ.
- Việc kiểm tra state và đăng ký in-flight work phải là một thao tác logic nguyên tử.
- Khi chuyển sang QUIESCING, từ chối mọi admission mới.
- Drain chỉ bắt đầu sau khi admission gate đóng và các producer đã được dừng.

Chỉ đọc một boolean state rồi tăng counter riêng rẽ có thể không đủ nếu hai thao tác race.

## 37. Shutdown khi có operation không thể hủy

Một số operation native, system call hoặc remote operation không hỗ trợ cancellation tức thời. Khi đó:

- Dùng timeout ở API nếu có.
- Đóng channel/socket để làm I/O thức dậy nếu contract hỗ trợ.
- Chạy operation trong process riêng nếu cần giới hạn tác động.
- Để operation hoàn tất nhưng không chờ vượt deadline.
- Persist trạng thái và reconcile sau restart.

Không nên giải phóng memory hoặc handle mà operation chưa hủy vẫn có thể truy cập. Nếu operation không thể bị dừng an toàn, process-level isolation có thể là ranh giới phù hợp hơn.

## 38. Observability trong shutdown

Một shutdown có thể quan sát được nên ghi nhận:

- Shutdown reason và trigger.
- Start time, deadline và remaining budget.
- State transition và duration từng phase.
- In-flight work count.
- Queue depth và worker state.
- Task bị cancel hoặc timeout.
- Connection/handle còn giữ.
- Dependency close/flush result.
- Operation có unknown outcome.
- Final exit status và force termination nếu xảy ra.

Không log secret hoặc payload nhạy cảm. Log shutdown nên ngắn gọn và có correlation ID để liên kết với request/job đang được drain.

### Metrics gợi ý

- shutdown_total theo reason/result.
- shutdown_phase_duration.
- shutdown_remaining_budget.
- shutdown_inflight_work.
- shutdown_cancelled_work.
- shutdown_timeout_count.
- shutdown_cleanup_failure_count.
- shutdown_forced_exit_count.

Metric label cần có cardinality thấp; request ID cụ thể nên nằm trong log/trace.

## 39. Kiểm thử shutdown

Shutdown cần được kiểm thử như một luồng điều khiển chính thức:

### Normal drain

- Không có request đang chạy.
- Có một request ngắn.
- Có nhiều request hoàn tất ở các thời điểm khác nhau.
- Có message/job đang xử lý.

### Deadline và timeout

- Công việc hoàn tất trước deadline.
- Công việc kéo dài quá deadline.
- Dependency không phản hồi.
- Cleanup tiêu thụ gần hết budget.
- Supervisor hard deadline ngắn hơn cấu hình app.

### Failure và race

- Shutdown được gọi nhiều lần.
- Admission race với state transition.
- Cancellation đến cùng lúc completion.
- Commit result không rõ.
- Worker crash trong lúc drain.
- Process bị force terminate.

### Recovery

- Message được redeliver.
- Job được resume từ checkpoint.
- Transaction được reconcile.
- Temporary resource được cleanup sau restart.

Nên đo thời gian thực tế và xác nhận process luôn thoát trước hard deadline trong các trường hợp được thiết kế.

## 40. Ví dụ tổng hợp: service có HTTP, worker và database

Giả sử service có HTTP listener, worker xử lý job và database pool. Supervisor cho 30 giây grace period.

Một policy minh họa:

| Thời điểm tương đối | Hành động |
| --- | --- |
| 0 giây | Nhận shutdown signal, tạo deadline 27 giây nội bộ |
| 0–2 giây | Readiness false, deregister và ngừng nhận request/job mới |
| 2–20 giây | Drain HTTP request, worker job và transaction đang chạy |
| 20–24 giây | Cancel/requeue phần còn lại, persist checkpoint nếu cần |
| 24–26 giây | Đóng database pool, broker client và listener |
| 26–27 giây | Flush log/telemetry tối thiểu, dừng runtime worker và exit |
| 27–30 giây | Reserve cho OS/supervisor; nếu app chưa thoát thì force termination |

Các phase có thể chạy song song theo dependency graph. Bảng này là một lịch mẫu, không phải tỷ lệ bắt buộc cho mọi service.

### Điều cần bảo đảm

- Không nhận việc mới sau khi admission gate đóng.
- Request/job đã nhận có trạng thái cuối rõ.
- Transaction và message ack tuân theo durability contract.
- Connection chỉ đóng sau khi consumer đã hoàn tất hoặc bị cancel an toàn.
- Mọi phase dùng chung deadline.
- Process thoát trước grace period của supervisor.

## 41. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Graceful shutdown nghĩa là mọi công việc phải hoàn tất.” | Chỉ công việc có thể hoàn tất trong budget; phần còn lại cần cancel, persist, requeue hoặc xử lý theo policy. |
| “Chỉ cần đóng listener là đã drain.” | Worker, scheduler, queue consumer và producer nội bộ vẫn có thể tạo việc mới. |
| “Mỗi phase có thể dùng timeout đầy đủ.” | Timeout cộng dồn có thể vượt grace period; cần deadline chung. |
| “Timeout nghĩa operation đã dừng.” | Operation có thể tiếp tục nếu không hỗ trợ cancellation. |
| “Gửi cancellation là task đã cleanup.” | Cần chờ task quan sát cancellation và hoàn tất cleanup. |
| “Process bị kill thì transaction luôn rollback.” | Side effect bên ngoài có thể đã commit hoặc có kết quả chưa xác định. |
| “Ack message sớm giúp shutdown an toàn.” | Ack trước khi side effect bền vững có thể làm mất message. |
| “Đóng dependency theo thứ tự tùy ý.” | Cần đóng producer trước, drain consumer rồi mới đóng dependency nó sử dụng. |
| “Finalizer sẽ giải phóng mọi thứ.” | Finalizer có thể trễ hoặc không chạy trước force termination. |
| “Shutdown signal chỉ đến một lần.” | Có thể có trigger lặp hoặc nhiều nguồn yêu cầu dừng đồng thời. |
| “Một counter in-flight bằng 0 chứng minh không còn việc.” | Counter sai hoặc producer chưa bị khóa có thể làm số đếm không phản ánh thực tế. |
| “Có thể chờ vô hạn để tránh mất dữ liệu.” | Chờ vô hạn có thể khiến supervisor kill process và làm mất cơ hội cleanup. |

## 42. Tự kiểm tra

**Câu 1.** Vì sao phải ngừng nhận việc mới trước khi drain?

**Câu 2.** Deadline khác timeout tương đối như thế nào?

**Câu 3.** Vì sao các phase cần dùng chung shutdown budget?

**Câu 4.** Vì sao nên dùng monotonic clock để tính remaining budget?

**Câu 5.** Làm sao xác định một operation thực sự đã hoàn tất sau cancellation?

**Câu 6.** Vì sao timeout của caller không chứng minh remote operation đã dừng?

**Câu 7.** Consumer message nên xử lý ack/requeue thế nào khi shutdown?

**Câu 8.** Vì sao cần idempotency khi transaction outcome chưa rõ?

**Câu 9.** Thứ tự đóng producer, worker và dependency nên được xác định ra sao?

**Câu 10.** Khi hết shutdown budget mà vẫn còn công việc, cần làm gì?

### Gợi ý đáp án

1. Nếu producer tiếp tục tạo việc, số in-flight có thể không về 0 và drain không kết thúc.
2. Timeout là khoảng chờ cho một operation; deadline là thời điểm cuối cùng chung mà nhiều phase phải tuân theo.
3. Để tổng thời gian dừng bị giới hạn, không bị cộng dồn timeout ở từng tầng.
4. Monotonic clock đo elapsed time ổn định trước việc wall clock bị chỉnh.
5. Cần chờ task báo trạng thái kết thúc và cleanup hoàn tất; cancellation requested không đủ.
6. Caller có thể ngừng chờ trong khi remote service hoặc I/O vẫn đang xử lý side effect.
7. Ngừng poll mới; ack sau khi side effect đạt durability contract; requeue/nack hoặc để lease hết hạn nếu chưa hoàn tất.
8. Retry/reconcile có thể lặp operation; idempotency key hoặc deduplication ngăn duplicate side effect.
9. Dừng producer/admission trước, drain worker/consumer, hoàn tất I/O/transaction rồi mới đóng dependency mà chúng dùng.
10. Gửi cancellation, persist/requeue phần có thể khôi phục, cleanup an toàn trong phần budget còn lại và thoát trước hard deadline hoặc để supervisor force terminate.

## 43. Ghi nhớ

Khi thiết kế shutdown, hãy hỏi:

1. **Deadline cứng là khi nào?** Supervisor cho bao nhiêu thời gian và app giữ lại bao nhiêu reserve?
2. **Nguồn tạo việc mới đã dừng chưa?** Listener, scheduler, producer và consumer poll có được đóng admission không?
3. **In-flight work được định nghĩa ra sao?** Request, task, transaction, message, I/O hay background job nào phải drain?
4. **Mỗi operation còn bao nhiêu thời gian?** Deadline chung đã được truyền xuống dependency và task con chưa?
5. **Nếu không hoàn tất thì sao?** Cancellation, checkpoint, requeue, rollback hoặc reconciliation có rõ không?
6. **Thứ tự cleanup có đúng dependency graph không?** Consumer đã dừng trước khi dependency bị đóng chưa?
7. **Có biết shutdown đang kẹt ở đâu không?** Phase duration, remaining budget, in-flight count và cleanup error có được ghi nhận không?
8. **Đã kiểm thử deadline và force path chưa?** Race, repeated signal, dependency hang và process kill có được mô phỏng không?

Chờ công việc đang chạy hoàn thành cần một shutdown deadline chung và ngân sách được chia cho stop admission, drain, cancellation, cleanup và exit. Mọi operation con phải nhận remaining budget; nếu mỗi tầng tự dùng timeout đầy đủ, tổng thời gian có thể vượt grace period. Drain chỉ bắt đầu sau khi các nguồn việc mới đã ngừng; công việc không kịp hoàn tất cần được cancel, checkpoint, requeue hoặc reconcile theo durability contract. Sau đó mới đóng dependency và tài nguyên theo thứ tự, giữ reserve cho process thoát.

Đối với **runtime của chương trình và phần mềm nói chung**, một quy trình shutdown có deadline, state transition, ownership và observability rõ ràng giúp giảm mất dữ liệu, tránh process treo khi dừng, bảo toàn side effect và phối hợp đúng với supervisor hoặc hệ điều hành.
