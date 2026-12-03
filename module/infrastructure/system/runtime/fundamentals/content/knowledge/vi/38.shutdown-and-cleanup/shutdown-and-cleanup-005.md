# Thứ tự đóng phụ thuộc, luồng, kết nối và tài nguyên bên ngoài

## Mục tiêu học tập

Trong chương **Dừng và dọn dẹp** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Xác định quan hệ phụ thuộc giữa các thành phần và tài nguyên trong lúc chương trình chạy.
2. Sắp xếp thứ tự shutdown sao cho consumer dừng trước provider mà nó đang sử dụng.
3. Phân biệt stop, drain, cancel, join, close, release và destroy.
4. Dừng thread, worker, timer, callback và tác vụ bất đồng bộ mà không giải phóng dữ liệu quá sớm.
5. Đóng server, connection pool, socket và dependency bên ngoài theo đúng vòng đời.
6. Quản lý transaction, lease, subscription và child process khi ứng dụng kết thúc.
7. Thiết kế graceful shutdown có deadline và xử lý khi cleanup thất bại.
8. Bảo đảm shutdown an toàn khi được gọi nhiều lần hoặc từ nhiều nguồn.
9. Kiểm thử thứ tự teardown, phát hiện resource leak và tránh mất dữ liệu.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho process, service, worker, ứng dụng desktop, chương trình nhúng và hệ thống phân tán. Tên API cụ thể phụ thuộc ngôn ngữ, runtime, hệ điều hành, thư viện và giao thức của tài nguyên bên ngoài.

## 1. Shutdown là một quy trình có thứ tự

Khi một chương trình kết thúc, không phải chỉ cần dừng process là mọi thứ tự động được thu hồi đúng cách. Trong lúc chạy, chương trình có thể đang:

- Nhận request hoặc message mới.
- Có request đang xử lý.
- Có thread hoặc worker đang đọc dữ liệu.
- Có callback hoặc timer sắp được gọi.
- Có I/O bất đồng bộ chưa hoàn tất.
- Giữ connection tới database hoặc dịch vụ mạng.
- Giữ lock, lease, transaction hoặc subscription.
- Có child process hoặc thiết bị đang hoạt động.
- Có dữ liệu trong buffer chưa flush hoặc checkpoint.

Nếu đóng một tài nguyên khi thành phần khác vẫn sử dụng nó, có thể phát sinh lỗi. Nếu dừng process mà bỏ qua cleanup, hệ thống bên ngoài có thể giữ connection, lease, lock hoặc công việc dang dở.

**Shutdown đúng là quá trình ngừng tạo công việc mới, hoàn tất hoặc hủy công việc đang chạy, rồi giải phóng các tài nguyên theo quan hệ phụ thuộc.**

~~~mermaid
flowchart TD
    A["Nhận yêu cầu shutdown"] --> B["Ngừng nhận công việc mới"]
    B --> C["Drain hoặc cancel công việc đang chờ"]
    C --> D["Chờ thread, callback và I/O hoàn tất"]
    D --> E["Đóng consumer và thành phần phụ thuộc"]
    E --> F["Release kết nối và tài nguyên bên ngoài"]
    F --> G["Destroy context và tài nguyên nền"]
    G --> H["Process kết thúc"]
~~~

Đây là trình tự khái quát. Một hệ thống thực tế có thể cần xen kẽ một số bước, chẳng hạn vẫn giữ connection mở trong lúc worker drain để các request đang chạy hoàn tất. Hãy dựa vào dependency và hợp đồng của từng API.

## 2. Consumer và provider

Để xác định thứ tự shutdown, hãy phân biệt:

- **Provider:** thành phần cung cấp tài nguyên hoặc dịch vụ cho thành phần khác.
- **Consumer:** thành phần sử dụng tài nguyên hoặc dịch vụ đó.

Ví dụ:

| Consumer | Provider |
| --- | --- |
| Request handler | Database connection pool |
| Worker | Work queue |
| Callback | User context |
| Timer callback | Timer service và object được callback truy cập |
| HTTP client | DNS/TLS/network subsystem theo hợp đồng runtime |
| Parser | File hoặc input buffer |
| Child process controller | Process handle và IPC channel |
| Device operation | Device context và driver |

Nếu provider bị destroy trong khi consumer còn hoạt động, consumer có thể truy cập resource không hợp lệ hoặc không thể hoàn tất.

**Quy tắc cơ bản:** dừng consumer trước, sau đó mới giải phóng provider mà nó phụ thuộc.

## 3. Dependency graph và thứ tự teardown

Một chương trình có thể có nhiều quan hệ phụ thuộc lồng nhau:

~~~text
Application context
  -> Request server
      -> Request handlers
          -> Database pool
          -> Cache
  -> Worker pool
      -> Work queue
          -> Shared state
  -> Timer service
      -> Timer callbacks
          -> Application context
  -> Event subscription
      -> Callback context
~~~

Mũi tên trong sơ đồ trên biểu thị thành phần phía trước sử dụng thành phần phía sau. Khi shutdown, cần ngừng và giải phóng các consumer trước provider.

~~~mermaid
flowchart TD
    A["Application context"] --> B["Request server"]
    B --> C["Request handlers"]
    C --> D["Database pool"]
    A --> E["Worker pool"]
    E --> F["Work queue"]
    A --> G["Timer service"]
    G --> H["Timer callbacks"]
    A --> I["Event subscription"]
    I --> J["Callback context"]
~~~

Với dependency lồng nhau không có vòng, có thể dùng thứ tự topo ngược của đồ thị phụ thuộc để lên kế hoạch teardown. Với các resource độc lập, có thể đóng song song nếu API an toàn và không có dependency ẩn.

### Dependency cycle

Nếu A cần B để shutdown nhưng B lại cần A, hệ thống có vòng phụ thuộc. Không thể giải quyết chỉ bằng đảo thứ tự. Cần thiết kế giao thức shutdown riêng, chẳng hạn:

- Tách một control channel tồn tại lâu hơn hai thành phần.
- Chia shutdown thành phase: ngừng nhận việc, drain, rồi release.
- Chuyển quyền điều phối cho owner trung tâm.
- Phá vòng bằng cách tách state hoặc interface.

Hãy phát hiện vòng phụ thuộc từ lúc thiết kế, không đợi tới khi shutdown bị deadlock.

## 4. Phân biệt stop, drain, cancel, join, close và destroy

Các thao tác này thường xuất hiện cùng nhau nhưng có ý nghĩa khác nhau:

| Thao tác | Ý nghĩa |
| --- | --- |
| **Stop** | Yêu cầu thành phần ngừng nhận hoặc tạo công việc mới |
| **Drain** | Cho công việc đã nhận hoàn tất theo policy |
| **Cancel** | Yêu cầu hủy công việc đang chờ hoặc đang chạy |
| **Join / wait** | Chờ thread, worker hoặc task kết thúc |
| **Close** | Đóng handle hoặc kênh truy cập |
| **Release** | Trả resource/lease về owner hoặc pool |
| **Unregister** | Hủy đăng ký callback, event hoặc subscription |
| **Destroy** | Hủy object/context và giải phóng state nội bộ |
| **Flush** | Đẩy dữ liệu đang buffer tới tầng tiếp theo |
| **Commit / rollback** | Kết thúc transaction theo kết quả được chọn |

Một lời gọi stop có thể chỉ đổi state; nó không nhất thiết chờ worker kết thúc. Một lời gọi cancel có thể chỉ gửi yêu cầu hủy; operation vẫn có thể sử dụng buffer cho tới completion. Một lời gọi close không nhất thiết chờ mọi consumer dừng.

Hãy đọc semantics của API thay vì suy ra từ tên hàm.

## 5. Các phase của graceful shutdown

Một thiết kế phổ biến chia shutdown thành các phase:

1. **Quiesce:** thông báo hệ thống bắt đầu dừng và ngừng nhận công việc mới.
2. **Drain:** cho công việc đang xử lý hoàn tất trong thời gian cho phép.
3. **Cancel:** yêu cầu hủy công việc còn lại khi hết thời gian drain hoặc theo policy.
4. **Join:** chờ thread, worker và callback đang hoạt động kết thúc.
5. **Release:** đóng kết nối, subscription, transaction và resource bên ngoài.
6. **Destroy:** giải phóng context, queue, allocator hoặc state nội bộ.
7. **Exit:** ghi nhận kết quả và kết thúc process.

~~~mermaid
stateDiagram-v2
    [*] --> Running
    Running --> Quiescing: shutdown requested
    Quiescing --> Draining: stop accepting work
    Draining --> Cancelling: deadline / policy
    Draining --> Joining: work completed
    Cancelling --> Joining: cancellation requested
    Joining --> Releasing: workers stopped
    Releasing --> Destroying: external resources released
    Destroying --> Stopped
    Stopped --> [*]
~~~

Không phải ứng dụng nào cũng cần mọi phase. Một CLI ngắn hạn có thể chỉ cần flush và close file. Một service có nhiều worker và request đang chạy cần quy trình đầy đủ hơn.

## 6. Ngừng nhận công việc mới trước khi dọn resource

Nếu hệ thống tiếp tục nhận request trong khi đang đóng dependency, có thể xuất hiện race giữa request mới và shutdown.

Ví dụ:

1. Shutdown bắt đầu đóng database pool.
2. Server vẫn nhận request.
3. Request handler cố acquire connection.
4. Pool đã ở trạng thái closing và từ chối hoặc trả lỗi.

Một trình tự an toàn thường là:

- Đánh dấu service đang stopping.
- Ngừng accept connection hoặc request mới.
- Gỡ instance khỏi service discovery/load balancer nếu có.
- Từ chối hoặc queue công việc mới theo policy.
- Sau đó mới drain các request đã được nhận.

### Readiness và liveness

Một service có thể báo không còn ready trước khi process dừng hẳn. Điều đó cho hệ thống điều phối thời gian ngừng route request mới trong khi các request hiện tại vẫn hoàn tất.

Liveness và readiness có ý nghĩa khác nhau. Không nên dùng một trạng thái duy nhất để vừa báo service không nhận việc mới vừa kết luận process đã chết.

## 7. Drain request và message đang xử lý

Drain là cho công việc đã nhận có cơ hội hoàn tất.

Với HTTP server:

- Ngừng accept request mới.
- Cho request đang xử lý hoàn tất trong grace period.
- Đóng hoặc từ chối keep-alive connection mới theo policy.
- Khi hết deadline, cancel hoặc đóng các request còn lại.

Với message worker:

- Ngừng lấy message mới.
- Hoàn tất message đang xử lý.
- Acknowledge chỉ sau khi side effect đã đạt trạng thái cần thiết theo hợp đồng.
- Nếu không thể hoàn tất, để message được retry/redeliver theo semantics của broker.

Không acknowledge message chỉ vì process sắp thoát. Điều đó có thể làm mất công việc chưa hoàn tất.

### Drain có giới hạn

Nếu một request hoặc message có thể chạy vô hạn, drain không thể chờ mãi. Cần deadline và policy:

- Cho hoàn tất nếu còn trong thời gian.
- Cancel khi hết grace period.
- Ghi nhận công việc bị hủy.
- Dùng idempotency/checkpoint để lần chạy tiếp theo có thể phục hồi.

## 8. Dừng thread và worker

Thread hoặc worker có thể đang:

- Đọc queue.
- Thực hiện I/O.
- Giữ lock.
- Truy cập shared state.
- Chờ timer hoặc condition.
- Gọi callback hoặc dependency bên ngoài.

Một cách shutdown worker pool thường gồm:

1. Đặt trạng thái stopping.
2. Ngăn enqueue công việc mới.
3. Đánh thức worker đang chờ.
4. Drain hoặc cancel queue theo policy.
5. Cho worker kết thúc vòng lặp.
6. Join từng worker.
7. Sau khi worker dừng, destroy queue và shared state.

~~~text
stop_accepting_jobs()
signal_workers_to_stop()
wait_for_queued_jobs_until(deadline)
cancel_remaining_jobs_if_required()
join_all_workers()
destroy_work_queue()
destroy_shared_worker_state()
~~~

Đây là mã giả. Tên thao tác và semantics phụ thuộc thread API hoặc worker framework.

### Vì sao phải join trước khi destroy shared state?

Join xác nhận thread đã kết thúc theo hợp đồng của API. Nếu destroy queue hoặc shared state trước khi worker ngừng truy cập, worker có thể đọc vùng nhớ đã giải phóng hoặc dùng handle đã đóng.

Không chỉ gửi stop flag rồi lập tức free mọi thứ. Stop request và worker termination là hai thời điểm khác nhau.

## 9. Thread đang block và cách đánh thức

Worker có thể không kiểm tra stop flag vì đang block trong:

- Queue wait.
- Condition variable.
- Semaphore wait.
- Socket read.
- File I/O.
- Sleep hoặc timer.
- API thiết bị.

Chỉ đổi một biến boolean không bảo đảm worker sẽ tỉnh dậy để đọc biến đó.

Các cách thường dùng:

- Gửi sentinel hoặc shutdown message vào queue.
- Signal condition/semaphore theo hợp đồng.
- Dùng cancellation token hoặc event.
- Dùng timeout hữu hạn để worker kiểm tra trạng thái.
- Hủy I/O hoặc đóng channel nếu API quy định điều đó đánh thức waiter an toàn.
- Dùng cơ chế wakeup riêng của event loop.

Không đóng một handle dùng chung chỉ để đánh thức thread nếu API không bảo đảm thao tác đó an toàn. Một thread có thể đang dùng cùng handle ở một operation khác.

## 10. Timer, callback và event subscription

Timer và subscription tạo ra callback có thể được gọi sau thời điểm shutdown bắt đầu.

Một trình tự thường cần:

1. Ngừng schedule timer mới.
2. Cancel timer đang chờ.
3. Unregister subscription để ngăn event mới.
4. Xác định callback đã bắt đầu hoặc đang pending.
5. Chờ callback hoàn tất hoặc dùng barrier theo API.
6. Chỉ sau đó mới destroy callback context và object được callback truy cập.

### Cancel timer không luôn hủy callback đang chạy

Một timer có thể đã được dispatch sang worker trước khi cancel. Tùy API, cancel có thể chỉ ngăn lần kích hoạt tiếp theo. Callback đang chạy vẫn cần được chờ hoặc phối hợp.

Tương tự, unregister callback có thể ngăn event mới nhưng không nhất thiết chờ callback đang thực thi.

### Callback context lifetime

Nếu callback giữ reference tới object, object phải sống tới khi callback cuối cùng không còn chạy. Có thể dùng:

- Reference counting.
- Join/barrier.
- Callback completion counter.
- Owner thread.
- Explicit shutdown handshake.

Hãy dùng cơ chế phù hợp với callback model và tránh giải phóng context dựa trên giả định rằng unregister luôn đồng bộ.

## 11. Asynchronous I/O và operation đang pending

I/O bất đồng bộ có thể tiếp tục dùng buffer, request context và connection sau khi hàm khởi tạo đã trả về.

Shutdown cần xác định:

- Có ngừng submit I/O mới không?
- Có cancel operation đang pending không?
- Completion callback có luôn được gọi sau cancel không?
- Buffer còn được giữ tới thời điểm nào?
- Ai chịu trách nhiệm close handle?
- Có cần drain completion queue hoặc event loop không?

~~~text
stop_submitting_new_io()
request_cancel_for_pending_io()
continue_processing_completions()
wait_until_no_operation_uses_buffers()
close_io_handle()
release_buffers_and_contexts()
~~~

Nếu đóng event loop trước khi nhận completion cuối, callback có thể không được xử lý và resource vẫn bị giữ. Nếu giải phóng buffer trước completion, operation có thể truy cập vùng nhớ không còn hợp lệ.

## 12. Event loop và scheduler

Một event loop thường quản lý:

- Socket readiness.
- Timer.
- Callback.
- Task/coroutine scheduling.
- Completion event.
- Queue nội bộ.

Shutdown event loop cần bảo đảm không còn thành phần nào cần loop để hoàn tất cleanup.

Một cách tiếp cận:

1. Ngừng đăng ký event mới.
2. Ngừng nhận I/O hoặc task mới.
3. Cho callback đang chạy hoàn tất.
4. Hủy timer và event subscription.
5. Xử lý completion đang chờ.
6. Đóng handle đăng ký với loop.
7. Dừng loop và join thread sở hữu loop.
8. Destroy loop context.

Nếu loop là nơi duy nhất thực hiện callback close connection, không dừng loop trước khi những callback đó hoàn tất.

## 13. Đóng server và listener

Server thường có listener và nhiều connection/client đang hoạt động.

Một quy trình graceful shutdown:

- Báo service không còn nhận request mới.
- Ngừng accept connection mới.
- Ngừng mở session hoặc stream mới.
- Drain request đang chạy.
- Hoàn tất response hoặc đóng connection theo protocol.
- Cancel request quá deadline.
- Đóng connection còn lại.
- Giải phóng listener và server context.

Đóng listener chỉ ngăn hoặc kết thúc khả năng accept mới theo semantics của hệ điều hành; nó không tự bảo đảm mọi request đã được xử lý xong.

### Keep-alive và connection đang idle

Connection keep-alive có thể tồn tại dù không có request đang chạy. Chính sách shutdown cần xác định:

- Cho connection idle tiếp tục trong grace period hay đóng ngay?
- Có gửi protocol-level shutdown/GOAWAY không?
- Có chờ stream đang hoạt động không?
- Có giới hạn thời gian cho client chậm không?

Chi tiết phụ thuộc protocol, ví dụ HTTP/1.1, HTTP/2, WebSocket hoặc giao thức riêng.

## 14. Connection pool và client tới dependency

Connection pool là provider cho request handler hoặc worker. Không nên destroy pool khi consumer vẫn đang acquire hoặc dùng connection.

Một trình tự có thể là:

1. Ngừng request/worker mới.
2. Chờ request đang dùng connection hoàn tất.
3. Ngăn acquire mới từ pool.
4. Trả các lease còn hợp lệ.
5. Đóng connection idle và connection còn lại theo policy.
6. Destroy pool context.

Nếu một request cần database để hoàn tất, hãy giữ database pool mở trong phase drain. Chỉ bắt đầu close pool sau khi không còn request cần nó.

### Lease và connection đang hỏng

Connection mượn từ pool phải được trả theo đúng hợp đồng. Nếu connection hỏng, đánh dấu để pool loại bỏ thay vì trả như resource khỏe.

Không để caller tự close socket bên trong pool nếu API yêu cầu release lease. Cũng không destroy pool khi lease chưa được thu hồi.

## 15. Transaction, buffer và dữ liệu cần flush

Shutdown có thể xảy ra khi dữ liệu vẫn còn trong buffer:

- File output chưa flush.
- Log chưa ghi hết.
- Message chưa publish.
- Database transaction chưa commit/rollback.
- Checkpoint chưa lưu.
- Data replication chưa hoàn tất.

Cần phân biệt:

- **Flush:** đẩy dữ liệu từ buffer của một tầng sang tầng tiếp theo.
- **Sync/durable write:** yêu cầu dữ liệu được lưu bền vững theo semantics của storage.
- **Commit:** xác nhận transaction theo semantics của database/service.
- **Close:** kết thúc handle hoặc channel.

Một lời gọi close không phải lúc nào cũng bảo đảm dữ liệu đã bền vững. Hãy theo hợp đồng storage và kiểm tra lỗi flush/sync/commit.

### Transaction đang mở

Khi shutdown:

- Cho transaction hoàn tất nếu còn trong grace period và nghiệp vụ cho phép.
- Commit nếu toàn bộ operation đã thành công.
- Rollback nếu operation thất bại hoặc bị hủy.
- Không để transaction mở vô thời hạn.
- Ghi nhận trạng thái nếu kết quả commit không xác định do mất kết nối.

Nếu không biết server đã commit hay chưa, lần chạy sau cần tra cứu operation ID hoặc trạng thái nghiệp vụ trước khi retry.

## 16. Tài nguyên bên ngoài: lease, lock và session

Một số tài nguyên tồn tại ngoài process:

- Distributed lock.
- Lease trên service.
- Session đăng nhập.
- Subscription trên message broker.
- Reservation hoặc claim.
- Temporary object trên cloud storage.
- Device ownership.

Khi process kết thúc bất thường, cleanup code có thể không chạy. Do đó, tài nguyên bên ngoài cần có cơ chế recovery:

- Lease expiration/TTL.
- Heartbeat.
- Fencing token.
- Session timeout.
- Server-side cleanup.
- Idempotent release.

### Release tường minh và expiry

Release tường minh giúp tài nguyên được trả sớm. Expiry là lớp dự phòng khi process crash hoặc mất kết nối. Không nên dựa vào expiry nếu tài nguyên cần được giải phóng ngay để hệ thống khác tiếp tục hoạt động.

Với distributed lock, chỉ release khi owner token vẫn khớp. Một client cũ không nên giải phóng lock đã được cấp lại cho owner mới.

## 17. Child process và IPC

Process cha có thể tạo child process, pipe, socket pair hoặc IPC channel.

Shutdown cần xác định:

- Ngừng gửi command mới cho child.
- Gửi yêu cầu shutdown theo protocol nếu có.
- Đóng pipe phía không còn dùng.
- Chờ child exit.
- Thu thập exit status.
- Nếu quá deadline, gửi terminate/kill theo policy.
- Reap child process và giải phóng process handle.

Không chỉ đóng handle trong process cha rồi giả định child đã kết thúc. Child có thể tiếp tục chạy và giữ file, socket hoặc resource khác.

Nếu IPC channel là cách child gửi kết quả cuối, hãy giữ channel đủ lâu để nhận completion hoặc exit status cần thiết.

## 18. Device, driver và tài nguyên phần cứng

Ứng dụng có thể giữ:

- Device context.
- GPU command queue.
- Buffer được map vào thiết bị.
- DMA operation.
- Camera/audio stream.
- Handle tới thiết bị.

Shutdown cần theo đúng thứ tự của API:

1. Ngừng submit command mới.
2. Yêu cầu thiết bị dừng hoặc drain công việc.
3. Chờ fence/completion theo semantics.
4. Unmap hoặc release buffer sau khi thiết bị không còn truy cập.
5. Destroy context và close device handle.

Không giả định một lời gọi destroy context sẽ chờ mọi DMA hoặc GPU operation hoàn tất nếu API không bảo đảm điều đó.

## 19. Deadline và grace period

Graceful shutdown không thể chờ vô hạn. Cần một deadline tổng và có thể chia ngân sách cho từng phase.

Ví dụ minh họa:

~~~text
Total shutdown budget: 30 seconds
  Stop accepting work: 2 seconds
  Drain active requests: 15 seconds
  Cancel and join workers: 8 seconds
  Release external resources: 3 seconds
  Final flush and exit: 2 seconds
~~~

Đây chỉ là ví dụ phân bổ. Giá trị thực tế phụ thuộc workload, service manager/orchestrator và SLA.

### Tránh mỗi thành phần có timeout độc lập không giới hạn

Nếu 10 thành phần lần lượt chờ 30 giây, shutdown tổng có thể kéo dài nhiều phút. Nên truyền một deadline chung hoặc remaining time để các phase không vượt ngân sách tổng.

Khi hết deadline:

- Ngừng chờ những công việc không thể hoàn tất.
- Gửi cancellation/termination theo policy.
- Ghi nhận tài nguyên hoặc operation chưa cleanup.
- Cho phép supervisor thực hiện forced termination nếu cần.

Không giả vờ shutdown thành công nếu worker vẫn còn chạy hoặc resource vẫn bị giữ.

## 20. Graceful shutdown và forced termination

**Graceful shutdown** cho chương trình cơ hội dừng có trật tự. **Forced termination** kết thúc process sau khi deadline hoặc policy yêu cầu, có thể bỏ qua cleanup trong process.

Một hệ thống bền vững cần chuẩn bị cho cả hai:

- Ghi state/checkpoint đủ thường xuyên.
- Dùng transaction và idempotency cho side effect.
- Dùng lease/TTL cho resource bên ngoài.
- Không dựa duy nhất vào destructor hoặc cleanup cuối process.
- Có startup recovery cho công việc dang dở.
- Phân biệt shutdown bình thường với crash/kill trong telemetry.

Forced termination có thể cần thiết khi process deadlock hoặc không phản hồi. Nhưng nếu xảy ra thường xuyên, cần điều tra vì graceful shutdown đang bị kẹt ở phase nào.

## 21. Shutdown có thể được gọi nhiều lần

Shutdown request có thể đến từ:

- Người dùng bấm Exit.
- Service manager gửi stop signal.
- Health supervisor yêu cầu restart.
- Một thành phần phát hiện lỗi nghiêm trọng.
- Deadline hoặc cancellation từ orchestrator.

Hai nguồn có thể yêu cầu shutdown gần như đồng thời. Nếu cleanup chạy song song không kiểm soát, có thể double close hoặc destroy object trong khi thread khác đang cleanup.

### Idempotent shutdown

Thiết kế shutdown nên xử lý được lời gọi lặp:

- Chỉ một caller trở thành owner của quá trình teardown.
- Caller khác chờ cùng completion hoặc nhận trạng thái đang dừng.
- State transition được đồng bộ.
- Mỗi resource được release theo hợp đồng đúng số lần.
- Lỗi cleanup được ghi lại và không làm state quay ngược tùy tiện.

~~~text
request_shutdown():
    lock(state)
    if state == STOPPED:
        unlock(state)
        return
    if state == STOPPING:
        wait_for_shutdown_completion()
        return
    state = STOPPING
    unlock(state)

    perform_ordered_cleanup()
    state = STOPPED
~~~

Đây là mã giả. Việc chờ completion không nên giữ lock mà cleanup cần dùng; state transition và wait primitive phải được thiết kế để tránh deadlock.

## 22. Cleanup thất bại và lỗi thứ cấp

Một bước cleanup có thể thất bại:

- Flush file báo lỗi.
- Commit transaction không rõ kết quả.
- Unsubscribe timeout.
- Worker không kết thúc.
- Connection close báo lỗi.
- Device không hoàn tất shutdown.
- Child process không thoát.

Nếu dừng toàn bộ cleanup ngay ở lỗi đầu tiên, các resource độc lập phía sau có thể bị rò.

### Thu thập nhiều lỗi cleanup

Một chiến lược:

1. Ghi nhận lỗi đầu tiên và context.
2. Tiếp tục cleanup các resource độc lập có thể an toàn.
3. Không giải phóng provider nếu consumer còn hoạt động.
4. Đánh dấu resource chưa cleanup để recovery.
5. Trả shutdown result có trạng thái và danh sách lỗi.

Không retry release mù quáng nếu lần đầu có thể đã thành công ở phía server nhưng response bị mất. Cần semantics idempotent hoặc kiểm tra trạng thái trước khi thử lại.

### Preserve primary error

Nếu ứng dụng đang shutdown do một lỗi nghiệp vụ hoặc crash trigger, lỗi cleanup không nên che mất nguyên nhân ban đầu. Hãy lưu primary error và ghi riêng cleanup errors.

## 23. Resource ownership trong shutdown

Trước khi teardown, cần biết owner của từng resource:

| Resource | Owner điển hình | Điều kiện trước khi release |
| --- | --- | --- |
| Worker thread | Worker pool | Worker đã dừng và được join |
| Work queue | Worker manager | Không còn worker truy cập |
| Timer callback context | Thành phần đăng ký callback | Timer đã cancel và callback không còn chạy |
| Database pool | Application/service | Request và worker không còn dùng connection |
| Connection lease | Request/worker | Operation đã kết thúc hoặc lease được thu hồi |
| Event subscription | Event consumer | Event mới đã ngừng và callback đang chạy đã kết thúc |
| Async buffer | Operation owner | Completion xác nhận không còn I/O dùng buffer |
| Child process handle | Process supervisor | Child đã exit và được reap |
| Device buffer | Device context owner | Device operation đã hoàn tất |

Không giao cùng một resource cho nhiều owner độc lập mà không có shared ownership protocol. Khi chuyển ownership, shutdown phải biết owner hiện tại là ai.

## 24. Quan sát và log shutdown

Shutdown thường diễn ra lúc hệ thống đang gặp áp lực hoặc đang triển khai release. Log cần cho biết phase nào đã hoàn tất và phase nào bị kẹt.

Nên ghi:

- Shutdown reason và nguồn yêu cầu.
- Thời điểm bắt đầu và deadline.
- Service/process identity.
- Số request, message và worker đang hoạt động.
- Số operation đang pending.
- Phase transition và duration.
- Số resource đã release/chưa release.
- Cancellation và timeout count.
- Cleanup error cùng resource liên quan.
- Exit status cuối cùng.

### Tránh log quá nhiều

Một log cho mỗi resource trong hệ thống lớn có thể tạo burst lớn đúng lúc shutdown. Có thể ghi summary theo loại resource và log chi tiết cho lỗi hoặc resource tồn tại quá deadline.

Không ghi credential, payload nhạy cảm hoặc raw secret trong log shutdown.

## 25. Kiểm thử thứ tự shutdown

Test cần xác minh thứ tự và điều kiện, không chỉ kiểm tra process có exit hay không.

Các tình huống nên có:

- Shutdown khi không có request.
- Shutdown khi request đang chạy.
- Shutdown khi queue còn công việc.
- Worker đang block chờ queue.
- Callback đang chạy khi unregister.
- Timer fire đồng thời với shutdown.
- Async I/O đang pending.
- Connection pool còn lease.
- Transaction chưa commit.
- Child process chưa exit.
- Device operation chưa hoàn tất.
- Hai caller cùng yêu cầu shutdown.
- Cleanup bước đầu thất bại.
- Deadline hết trước khi drain xong.
- Forced termination rồi startup recovery.

### Kiểm tra invariant

- Không nhận công việc mới sau khi chuyển sang stopping.
- Consumer không truy cập provider sau khi provider destroy.
- Worker được join trước khi destroy shared queue/state.
- Callback context còn sống tới callback cuối cùng.
- Buffer còn sống tới I/O completion.
- Connection pool chỉ đóng sau khi lease được thu hồi hoặc xử lý theo policy.
- Mỗi resource được release theo đúng ownership contract.
- Shutdown lặp không gây double close.
- Hết deadline được báo là incomplete/forced, không báo graceful success.

Có thể dùng fake resource ghi lại event sequence để kiểm tra thứ tự. Với hệ thống thật, cần thêm integration test vì mock không mô phỏng đầy đủ semantics của OS, network hoặc driver.

## 26. Ví dụ thực tế

### Ví dụ A — HTTP service có worker và database pool

Service nhận stop request. Nó báo không ready, ngừng accept connection mới và chờ request đang chạy. Worker xử lý nốt job đã nhận. Sau khi handler và worker không còn dùng database, service đóng pool, flush log và destroy application context.

Nếu đóng database pool trước khi drain request, các handler đang chạy có thể thất bại khi acquire hoặc sử dụng connection.

### Ví dụ B — Worker pool bị block trên queue

Worker đang chờ queue rỗng. Shutdown chỉ đặt stop flag nhưng không đánh thức condition wait, khiến join chờ mãi. Cách sửa là phát tín hiệu shutdown hoặc enqueue sentinel theo hợp đồng, rồi join worker trước khi destroy queue.

### Ví dụ C — Async socket và buffer

Client gửi write bất đồng bộ. Shutdown gọi cancel nhưng giải phóng buffer ngay. Completion callback sau đó truy cập buffer đã hết lifetime. Cần chờ completion/cancel acknowledgement rồi mới release buffer và close socket theo API.

### Ví dụ D — Timer callback giữ application context

Timer đã dispatch callback sang worker. Shutdown cancel timer rồi destroy application context ngay. Callback vẫn đang chạy và truy cập context đã destroy. Cần ngăn dispatch mới, cancel timer, chờ callback đang chạy và sau đó mới destroy context.

### Ví dụ E — Distributed lock

Worker giữ distributed lease khi xử lý job. Process bị kill trước khi release. Lease expiry giúp hệ thống thu hồi sau TTL; fencing token giúp ngăn owner cũ tiếp tục ghi sau khi lease đã được cấp cho owner mới.

### Ví dụ F — Child process

Ứng dụng cha đóng IPC pipe rồi exit nhưng child vẫn chạy và tiếp tục ghi file. Supervisor cần gửi shutdown request, chờ child exit, thu exit status và chỉ terminate cưỡng bức khi hết deadline.

## 27. Quy trình thiết kế shutdown

1. Liệt kê process, thread, worker, callback, connection và tài nguyên ngoài.
2. Xác định owner và consumer của từng resource.
3. Vẽ dependency graph, đánh dấu cycle và dependency ẩn.
4. Chọn state machine: running, quiescing, draining, stopping, stopped.
5. Xác định cách ngừng nhận công việc mới ở mỗi entry point.
6. Định nghĩa drain/cancel policy cho từng loại công việc.
7. Xác định điều kiện join/completion trước khi release.
8. Sắp xếp release theo dependency.
9. Đặt deadline tổng và grace period.
10. Định nghĩa xử lý cleanup failure và forced termination.
11. Thiết kế idempotent shutdown cho nhiều caller.
12. Ghi telemetry cho từng phase và resource chưa cleanup.
13. Kiểm thử race, timeout, repeated shutdown và crash recovery.

## 28. Nguyên tắc thực hành

1. **Vẽ dependency graph:** xác định ai dùng tài nguyên nào.
2. **Dừng consumer trước provider:** không destroy dependency khi consumer còn hoạt động.
3. **Ngừng nhận việc mới trước:** tránh request mới đi vào lúc teardown.
4. **Drain có deadline:** cho công việc hiện tại hoàn tất trong ngân sách xác định.
5. **Cancel rồi chờ completion:** cancel request không đồng nghĩa operation đã dừng.
6. **Join trước khi destroy shared state:** bảo đảm thread/worker không còn truy cập.
7. **Xử lý callback và timer:** ngăn callback mới và chờ callback đang chạy.
8. **Giữ event loop đủ lâu:** completion cần được xử lý trước khi loop dừng.
9. **Đóng pool sau khi thu hồi lease:** request đang chạy có thể còn cần dependency.
10. **Flush/commit theo semantics:** close không tự bảo đảm dữ liệu đã bền vững.
11. **Dùng TTL và recovery cho resource ngoài process:** cleanup code có thể không chạy khi crash.
12. **Shutdown idempotent:** nhiều yêu cầu dừng không tạo double release.
13. **Giữ primary error:** ghi riêng lỗi cleanup để không che nguyên nhân chính.
14. **Chuẩn bị forced termination:** checkpoint, idempotency và recovery cho trạng thái dang dở.
15. **Kiểm thử thứ tự và invariant:** xác minh consumer đã dừng trước provider.

## 29. Bài tập tự kiểm tra

**Câu 1.** Vì sao shutdown phải xét dependency graph?

**Gợi ý trả lời:** Vì một thành phần có thể còn sử dụng tài nguyên do thành phần khác cung cấp; đóng provider quá sớm gây use-after-close, lỗi operation hoặc mất khả năng cleanup.

**Câu 2.** Stop khác join như thế nào?

**Gợi ý trả lời:** Stop yêu cầu thành phần ngừng nhận hoặc tạo việc mới; join chờ thread/worker thực sự kết thúc.

**Câu 3.** Vì sao cần ngừng nhận request mới trước khi đóng database pool?

**Gợi ý trả lời:** Request handler mới có thể cần connection; ngừng admission rồi drain request hiện tại giúp pool chỉ đóng khi không còn consumer.

**Câu 4.** Cancel async I/O có cho phép giải phóng buffer ngay không?

**Gợi ý trả lời:** Không nhất thiết. Phải chờ completion hoặc xác nhận theo hợp đồng rằng operation không còn truy cập buffer.

**Câu 5.** Vì sao phải join worker trước khi destroy queue?

**Gợi ý trả lời:** Worker có thể vẫn đang đọc queue; join xác nhận worker đã kết thúc trước khi provider bị destroy.

**Câu 6.** Unregister callback có bảo đảm callback đang chạy đã kết thúc không?

**Gợi ý trả lời:** Không phải API nào cũng bảo đảm; cần barrier, completion hoặc cơ chế chờ riêng.

**Câu 7.** Vì sao resource bên ngoài cần TTL hoặc lease expiry?

**Gợi ý trả lời:** Process có thể crash hoặc bị kill trước khi cleanup chạy; expiry giúp thu hồi resource bị bỏ lại.

**Câu 8.** Idempotent shutdown giúp gì khi hai nguồn cùng gửi stop request?

**Gợi ý trả lời:** Chỉ một teardown owner thực hiện cleanup; caller khác chờ completion hoặc nhận trạng thái, tránh double close.

**Câu 9.** Khi hết grace period mà worker chưa dừng, nên làm gì?

**Gợi ý trả lời:** Theo policy gửi cancellation/termination, ghi nhận công việc chưa hoàn tất và dùng checkpoint/recovery; không báo graceful shutdown thành công.

## 30. Ghi nhớ

Shutdown an toàn bắt đầu bằng việc ngừng nhận công việc mới, sau đó drain hoặc cancel công việc đang chạy, chờ thread/callback/I/O thực sự kết thúc và cuối cùng mới giải phóng tài nguyên. **Consumer phải dừng trước provider**: join worker trước khi destroy queue, chờ callback trước khi destroy context, hoàn tất I/O trước khi release buffer và thu hồi lease trước khi đóng pool.

Stop, drain, cancel, join, close, release và destroy có semantics khác nhau. Hãy dùng dependency graph để xác định thứ tự, deadline để giới hạn graceful shutdown, state machine để xử lý nhiều yêu cầu dừng và telemetry để biết phase nào thất bại. Với tài nguyên bên ngoài process, cần lease/TTL và recovery vì cleanup không luôn chạy sau crash. **Một lần shutdown chỉ được coi là hoàn tất khi các consumer đã dừng và mọi resource đã được release hoặc được ghi nhận rõ cho recovery.**
