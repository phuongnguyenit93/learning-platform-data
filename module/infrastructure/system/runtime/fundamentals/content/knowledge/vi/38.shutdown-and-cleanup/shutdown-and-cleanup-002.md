# Ngừng nhận công việc mới và đánh dấu trạng thái đang kết thúc

## 1. Shutdown bắt đầu trước khi process dừng

Một chương trình không nên chuyển trực tiếp từ trạng thái đang phục vụ sang trạng thái đã kết thúc mà bỏ qua những công việc đang diễn ra. Khi nhận yêu cầu dừng, runtime thường cần bước đầu tiên: **ngừng nhận công việc mới và công bố rằng instance đang kết thúc**. Sau đó hệ thống mới drain công việc đã nhận, dừng worker và giải phóng tài nguyên theo thứ tự.

Trạng thái này thường được gọi là **Draining** hoặc **Shutting down**. Process vẫn còn sống và có thể tiếp tục hoàn thành request, job hoặc I/O đang thực hiện, nhưng không nên nhận thêm công việc mới thuộc phạm vi đang đóng.

Điểm chuyển trạng thái phải được định nghĩa rõ. Nếu chỉ đổi một biến `isShuttingDown` mà các ingress, queue consumer hoặc background scheduler không kiểm tra biến đó, hệ thống vẫn có thể nhận thêm việc. Nếu công bố trạng thái quá muộn, load balancer hoặc orchestrator có thể tiếp tục gửi traffic tới instance đang chuẩn bị dừng.

Bài học thuộc chương **Dừng và dọn dẹp** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là đóng admission gate, đánh dấu lifecycle state, phối hợp với hệ thống điều phối và giữ đủ thời gian để công việc đang chạy kết thúc an toàn.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Shutdown request** | Yêu cầu bắt đầu quá trình dừng một process hoặc instance |
| **Draining** | Ngừng nhận việc mới nhưng cho công việc đã nhận có cơ hội hoàn tất |
| **Shutting down** | Trạng thái instance đang thực hiện quy trình kết thúc |
| **Admission control** | Cơ chế quyết định công việc mới có được nhận vào hay không |
| **Admission gate** | Điểm kiểm soát cho phép hoặc từ chối công việc mới |
| **Readiness** | Tín hiệu cho biết instance có nên nhận traffic/công việc mới hay không |
| **Liveness** | Tín hiệu cho biết process còn sống và có khả năng tiếp tục hoạt động hay không |
| **In-flight work** | Công việc đã được nhận nhưng chưa hoàn tất |
| **Drain** | Cho công việc đang tồn tại tiến tới hoàn tất hoặc trạng thái kết thúc có kiểm soát |
| **Grace period** | Khoảng thời gian được cấp để shutdown hoàn tất trước khi bị buộc dừng |
| **Termination** | Trạng thái process/instance đã kết thúc |

## 2. Các trạng thái trong vòng đời shutdown

Một state machine đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Running
    Running --> Draining: shutdown requested
    Draining --> Stopping: in-flight work drained or deadline reached
    Stopping --> Terminated: resources released
    Draining --> ForcedTermination: grace period exhausted
    Stopping --> ForcedTermination: hard deadline / fatal failure
    ForcedTermination --> Terminated
~~~

Các trạng thái có ý nghĩa khác nhau:

- **Running:** instance sẵn sàng nhận công việc theo policy.
- **Draining:** đã đóng admission gate; công việc đã nhận được tiếp tục xử lý theo policy.
- **Stopping:** ngừng các subsystem còn lại, đóng dependency và giải phóng tài nguyên.
- **Terminated:** process đã kết thúc.
- **Forced termination:** không hoàn tất graceful shutdown trong giới hạn cho phép và bị dừng cưỡng bức.

Tên state có thể khác giữa runtime và orchestrator. Điều quan trọng là contract chuyển trạng thái và hành vi của từng thành phần phải nhất quán.

### 2.1. Draining không có nghĩa process đã ngừng chạy

Trong Draining, process vẫn có thể dùng CPU, trả response, ghi log, hoàn tất transaction hoặc acknowledge message. Chỉ có admission cho công việc mới bị đóng theo phạm vi đã xác định.

### 2.2. Shutting down là trạng thái có thể quan sát

Instance nên công bố lifecycle state qua health/status endpoint, metrics, log hoặc control plane. Thành phần điều phối cần biết instance đang drain để ngừng gửi traffic mới và không xem nó như một replica sẵn sàng.

### 2.3. Trạng thái phải đơn điệu theo vòng đời

Thông thường lifecycle tiến theo một chiều: Running → Draining → Stopping → Terminated. Không nên tự chuyển ngược về Running sau khi đã bắt đầu đóng tài nguyên, trừ khi hệ thống có một quy trình cancel-shutdown được thiết kế rõ và mọi subsystem có thể khôi phục an toàn.

## 3. Đóng admission gate trước khi drain

Admission gate là điểm quyết định một đơn vị công việc mới có được nhận vào instance hay không. Khi shutdown bắt đầu, gate chuyển từ open sang closed.

~~~text
RUNNING:
    admission_gate = OPEN
    accept_new_work = true

SHUTDOWN REQUEST:
    admission_gate = CLOSED
    accept_new_work = false
    lifecycle_state = DRAINING
~~~

Gate cần được kiểm tra ở mọi đường nhận việc:

- HTTP/RPC ingress.
- Message broker consumer.
- Job queue worker.
- Scheduled task hoặc cron trigger.
- Internal dispatcher.
- Plugin callback hoặc subsystem tạo work.
- Admin/API operation có thể khởi tạo công việc mới.

Chỉ đóng listener mạng là chưa đủ nếu process vẫn có thể nhận job từ queue hoặc timer.

### 3.1. Đóng gate tại boundary có thẩm quyền

Nếu nhiều module tự kiểm tra các biến riêng, một module có thể tiếp tục nhận việc sau khi module khác đã dừng. Nên có một lifecycle/admission controller dùng chung hoặc một contract rõ ràng để mọi ingress tham chiếu cùng trạng thái.

### 3.2. Phân biệt công việc mới và phần tiếp nối của công việc cũ

Một request đã được nhận có thể tiếp tục tạo các bước nội bộ cần thiết để hoàn tất chính request đó. Nếu gate chặn mọi hoạt động mới ở mọi tầng, request đang drain có thể không hoàn tất được. Cần phân biệt:

- Công việc độc lập mới được gửi từ bên ngoài.
- Công việc con cần thiết để hoàn thành một operation đã được nhận.
- Retry của operation cũ.
- Background work không liên quan tới request đang drain.

Policy phải nêu rõ loại nào được tiếp tục, loại nào bị từ chối hoặc hủy.

## 4. Xử lý race giữa nhận việc và shutdown

Một lỗi thường gặp là request kiểm tra trạng thái Running, sau đó shutdown đóng gate, rồi request vẫn được đăng ký là in-flight. Nếu không có quy tắc thứ tự, runtime không biết request đó thuộc phía trước hay phía sau thời điểm shutdown.

### 4.1. Check và register phải có một điểm tuyến tính hóa

Quyết định “được nhận” và thao tác tăng in-flight count cần được phối hợp nguyên tử hoặc bằng cơ chế đồng bộ tương đương. Về logic:

~~~text
try_admit(work):
    atomically:
        if lifecycle_state != RUNNING:
            return REJECT
        in_flight += 1
        register(work)
        return ACCEPT
~~~

Khi shutdown:

~~~text
begin_shutdown():
    atomically:
        lifecycle_state = DRAINING
        admission_gate = CLOSED
~~~

Sau điểm chuyển trạng thái, mọi lần `try_admit` mới phải bị từ chối. Một operation đã được admit trước điểm đó được tính là in-flight và thuộc phạm vi drain.

### 4.2. Không chỉ dùng một lần đọc boolean

Nếu code kiểm tra `isShuttingDown == false` rồi mới tăng counter ở một bước riêng, shutdown có thể xảy ra giữa hai thao tác. Cần lock, atomic state transition, admission token hoặc cơ chế tương đương để bảo đảm invariant.

### 4.3. Release in-flight đúng một lần

Mỗi operation được admit phải giảm in-flight count đúng một lần khi hoàn tất, bị hủy hoặc chuyển sang terminal outcome. Double decrement có thể làm drain kết thúc quá sớm; quên decrement có thể khiến shutdown chờ vô hạn.

### 4.4. Nested work cần gắn với operation gốc

Nếu request đang chạy tạo một task con cần thiết để hoàn tất, task con phải thuộc lifecycle của operation gốc hoặc được theo dõi riêng. Nếu task con không được tính vào drain, runtime có thể đóng dependency khi task vẫn đang dùng chúng.

## 5. Readiness và liveness

Hai tín hiệu health thường bị nhầm:

- **Readiness:** instance có nên nhận traffic hoặc công việc mới không?
- **Liveness:** process có còn sống và có thể tiếp tục vận hành không?

Khi bắt đầu shutdown:

- Readiness thường chuyển sang `false` để hệ thống điều phối ngừng gửi việc mới.
- Liveness có thể tiếp tục `true` trong thời gian drain vì process vẫn sống và đang hoàn tất công việc.
- Khi process thực sự không còn hoạt động, health endpoint cũng biến mất hoặc chuyển sang trạng thái kết thúc.

### 5.1. Không dùng liveness để báo draining

Nếu liveness chuyển `false` ngay khi shutdown bắt đầu, orchestrator có thể xem instance là hỏng và kill/restart nó trước khi drain hoàn tất. Draining là một lifecycle transition có chủ đích, không nhất thiết là lỗi liveness.

### 5.2. Readiness cần truyền tới nơi gửi traffic

Đổi readiness nội bộ không có nghĩa load balancer hoặc service discovery ngừng gửi request ngay lập tức. Có thể cần thời gian propagation, health-check interval hoặc endpoint deregistration. Runtime cần giữ admission gate đóng trong toàn bộ khoảng trễ đó.

### 5.3. Readiness không thay thế admission gate

Một request có thể đã được load balancer gửi trước khi readiness thay đổi hoặc được gửi từ client giữ connection lâu. Server vẫn phải kiểm tra lifecycle state khi nhận request.

## 6. Ngừng nhận traffic mới ở ingress

Khi shutdown bắt đầu, server có thể:

1. Đánh dấu readiness không còn sẵn sàng.
2. Ngừng accept connection mới hoặc ngừng dispatch request mới.
3. Giữ các connection hiện có trong thời gian policy cho phép.
4. Cho request đã được admit hoàn tất.
5. Từ chối request mới tới sau khi gate đóng.

### 6.1. Connection hiện có và request mới là hai khái niệm khác nhau

Một TCP connection có thể tồn tại lâu và gửi nhiều request. Ngừng accept connection mới không tự động ngăn request mới trên connection đã mở. Với protocol multiplexed, một connection có thể mang nhiều stream đồng thời.

### 6.2. Keep-alive và long-lived connection

HTTP keep-alive, WebSocket, streaming RPC hoặc subscription có thể giữ connection lâu. Runtime cần policy riêng:

- Ngừng tạo stream/request mới trên connection hiện có.
- Gửi tín hiệu close/drain theo protocol nếu có.
- Cho phép stream hiện tại hoàn tất trong giới hạn.
- Đóng connection sau deadline.

Không nên giữ connection vô thời hạn chỉ vì nó đã được mở trước shutdown.

### 6.3. Từ chối request mới

Response có thể dùng status/protocol code phù hợp để client biết instance đang drain và có thể retry ở nơi khác. Không nên trả lỗi tạm thời theo cách khiến mọi client retry đồng loạt ngay lập tức; cần retry-after/backoff và idempotency khi phù hợp.

## 7. Ngừng nhận công việc từ queue và message broker

Worker tiêu thụ message cần dừng lấy message mới khi chuyển sang Draining:

- Pause consumer hoặc ngừng poll/fetch.
- Không bắt đầu job mới từ queue nội bộ.
- Giữ message chưa được nhận ở broker/queue theo semantics.
- Hoàn tất hoặc xử lý an toàn message đã nhận.
- Acknowledge chỉ khi công việc đạt trạng thái mà contract yêu cầu.

### 7.1. Message đã nhận nhưng chưa xử lý xong

Nếu worker đã lấy message nhưng chưa hoàn tất, message thường được xem là in-flight. Khi shutdown:

- Có thể drain tới completion rồi acknowledge.
- Có thể cancel và negative-ack/release để worker khác nhận lại.
- Có thể persist checkpoint nếu công việc hỗ trợ resume.

Chọn policy theo semantics của queue và khả năng idempotent của consumer.

### 7.2. Không acknowledge quá sớm

Nếu acknowledge ngay khi nhận message rồi process bị dừng giữa chừng, broker có thể không gửi lại và công việc bị mất. Acknowledge cần tuân theo delivery contract, không chỉ theo thời điểm dequeue.

### 7.3. Không fetch thêm trong khi drain

Một số consumer prefetch nhiều message trước khi xử lý. Khi shutdown, cần ngừng prefetch và tính toàn bộ message đã nhận vào in-flight count, kể cả message đang nằm trong buffer local.

## 8. Dừng scheduler, timer và nguồn tạo việc nền

Ngoài ingress bên ngoài, process có thể tự tạo công việc:

- Cron hoặc scheduled job.
- Periodic timer.
- Retry scheduler.
- Background polling.
- Cache refresh.
- Housekeeping/maintenance.
- Subscription callback.
- Internal event producer.

Nếu các nguồn này vẫn tiếp tục phát việc trong lúc drain, in-flight count có thể không bao giờ về zero.

### 8.1. Dừng producer trước khi chờ consumer

Thông thường cần ngừng các producer tạo công việc mới trước, rồi mới chờ worker hoàn thành queue hiện có. Nếu dừng worker trước nhưng producer vẫn enqueue, queue có thể tích tụ hoặc work bị bỏ lại.

### 8.2. Timer đang chờ

Timer đã được schedule có thể cần cancel. Callback timer đã bắt đầu chạy được tính là in-flight; callback chưa bắt đầu có thể bị loại bỏ theo policy.

### 8.3. Retry scheduler

Không nên tiếp tục tạo retry mới vô hạn khi instance đang drain. Có thể chuyển retry về durable queue, để instance khác xử lý, hoặc dừng retry không thiết yếu. Operation quan trọng cần bảo đảm không bị mất trạng thái.

## 9. Đánh dấu trạng thái Shutting down

Runtime nên có một nguồn lifecycle state có thẩm quyền và công bố state này cho các thành phần liên quan.

Ví dụ state:

~~~text
RUNNING
    ready = true
    accepting_work = true

DRAINING
    ready = false
    accepting_work = false
    completing_in_flight = true

STOPPING
    ready = false
    accepting_work = false
    completing_in_flight = false
    closing_resources = true

TERMINATED
    process_exists = false
~~~

### 9.1. Internal state

Các ingress, worker và scheduler cần đọc cùng lifecycle state hoặc nhận transition event. Nếu mỗi subsystem giữ một bản state không đồng bộ, một phần có thể tiếp tục nhận việc.

### 9.2. External status

Status có thể được công bố qua health endpoint, control plane, orchestration API, service registry hoặc lifecycle event. External status giúp hệ thống khác điều phối traffic và không lên lịch việc mới cho instance.

### 9.3. Status phải có timestamp/version

Trong hệ thống phân tán, thông báo status có thể tới trễ hoặc bị lặp. Version/sequence hoặc timestamp phù hợp giúp consumer nhận biết update cũ. Không nên để một status `RUNNING` cũ ghi đè `DRAINING` mới.

### 9.4. Status bên ngoài không thay thế state nội bộ

Nếu control plane chưa nhận được status update, process vẫn phải tự đóng admission gate. Local safety không nên phụ thuộc hoàn toàn vào network call để báo trạng thái ra ngoài.

## 10. Graceful shutdown và thời hạn drain

Graceful shutdown cho công việc đã nhận một khoảng thời gian để hoàn tất. Thời gian đó có giới hạn vì process không thể giữ tài nguyên vô thời hạn.

Một timeline khái quát:

~~~text
T0  shutdown requested
    close admission gate
    readiness = false
    stop producers / consumers from fetching new work

T1  drain in-flight work
    finish requests / jobs / transactions
    track remaining work

T2  drain deadline approaching
    stop optional work
    cancel work that cannot finish within policy

T3  grace period exhausted
    force termination according to platform policy
~~~

### 10.1. Grace period phải nhỏ hơn hard termination deadline

Orchestrator hoặc OS có thể có hard timeout sau đó gửi force-kill. Runtime nên dành một phần thời gian cho drain, một phần cho cleanup và một phần dự phòng. Nếu bắt đầu cleanup đúng lúc hard deadline đã tới, process có thể bị kill giữa chừng.

### 10.2. Deadline cần được truyền tới operation

Một request còn 2 giây grace period không nên bắt đầu một dependency call có timeout 30 giây nếu operation đó không thể được tiếp tục sau shutdown. Deadline chung giúp các tầng biết còn bao nhiêu thời gian.

### 10.3. Ưu tiên công việc

Khi thời gian có hạn, hệ thống có thể ưu tiên:

- Request đã gần hoàn tất.
- Transaction cần commit/rollback.
- Công việc có thể persist checkpoint.
- Operation quan trọng theo business policy.

Việc ưu tiên không được làm sai tính đúng đắn dữ liệu hoặc bỏ qua cleanup bắt buộc.

## 11. Công việc in-flight và chính sách drain

Không phải mọi công việc đều nên được xử lý giống nhau:

| Loại công việc | Chính sách có thể chọn |
|---|---|
| Request ngắn đã được nhận | Cho hoàn tất |
| Request vượt deadline | Cancel hoặc trả lỗi theo protocol |
| Transaction đang chạy | Commit/rollback theo tính đúng đắn |
| Message đã nhận | Hoàn tất rồi ack hoặc release để redelivery |
| Job dài có checkpoint | Lưu checkpoint rồi nhường cho worker khác |
| Job không thể resume | Drain tới deadline hoặc dừng theo business policy |
| Background refresh không thiết yếu | Cancel |
| Timer chưa chạy | Cancel |
| Child process | Yêu cầu dừng, chờ rồi terminate theo deadline |

### 11.1. In-flight count phải phản ánh công việc thật

Chỉ đếm HTTP request có thể bỏ sót async task, message, child process hoặc callback tiếp tục sau khi response đã trả. Mỗi loại work cần có lifecycle owner và được tính vào điều kiện drain nếu nó còn sử dụng tài nguyên mà shutdown sẽ đóng.

### 11.2. Work đã persist có thể không cần giữ process

Nếu job state và checkpoint đã được lưu bền vững, process có thể nhường job cho instance khác rồi kết thúc. Nếu chỉ có state trong memory, dừng process có thể làm mất tiến độ.

### 11.3. Không đợi công việc không có khả năng hoàn tất

Một operation có thể bị kẹt vô hạn vì dependency hoặc lock. Drain cần deadline, timeout và cancellation path; không thể chỉ chờ in-flight count về zero mà không có giới hạn.

## 12. Shutdown trong hệ thống nhiều replica

Một service có nhiều instance có thể rolling restart hoặc scale-in từng replica. Khi một instance bắt đầu drain:

1. Nó công bố readiness false.
2. Load balancer/service discovery ngừng chọn instance cho request mới sau khi update lan truyền.
3. Instance tự đóng admission gate để chặn request đến muộn.
4. Các replica khác tiếp tục nhận traffic.
5. Instance đang drain hoàn tất work của nó.
6. Orchestrator chờ instance kết thúc hoặc hết grace period.

### 12.1. Deregistration có độ trễ

DNS, load balancer, service mesh hoặc client-side discovery có thể cache endpoint. Vì vậy readiness change không loại bỏ ngay mọi request mới. Admission gate tại process vẫn là lớp bảo vệ cuối.

### 12.2. Không drain tất cả replica cùng lúc nếu cần availability

Rolling deployment thường giới hạn số replica unavailable đồng thời. Nếu tất cả instance cùng đóng admission, service có thể mất capacity hoặc ngừng phục vụ. Đây là policy orchestration ở cấp hệ thống.

### 12.3. Capacity còn lại phải đủ nhận tải

Khi một replica rời pool, traffic chuyển sang replica khác. Nếu capacity còn lại không đủ, queue và latency có thể tăng. Shutdown strategy cần phối hợp với autoscaling, rollout surge và load balancing.

## 13. Shutdown và dependency ordering

Khi drain, một số dependency phải tiếp tục sống để công việc đang chạy hoàn tất. Ví dụ, không nên đóng database pool trước khi các request còn lại hoàn tất query/transaction; không nên dừng logging trước khi ghi xong shutdown report.

Một thứ tự khái quát:

1. Đóng admission gate và công bố readiness false.
2. Ngừng ingress/producer tạo work mới.
3. Ngừng consumer fetch thêm message.
4. Drain in-flight request/job/task.
5. Hoàn tất hoặc hủy async operation theo policy.
6. Dừng worker/scheduler.
7. Đóng dependency và resource pool.
8. Flush log/metrics cần thiết.
9. Công bố trạng thái cuối và kết thúc process.

Thứ tự cụ thể phụ thuộc dependency graph. Nếu worker cần scheduler để hoàn tất callback hoặc cần connection pool để trả kết quả, không được đóng các thành phần đó quá sớm.

### 13.1. Dừng theo dependency graph

Hãy mô tả thành phần nào phụ thuộc thành phần nào. Khi shutdown, thường dừng nguồn tạo work trước, drain consumer tiếp theo, rồi đóng resource mà consumer dùng. Đây là thứ tự ngược với một phần trình tự startup, nhưng không phải lúc nào cũng đảo ngược máy móc toàn bộ.

### 13.2. Logging và telemetry

Logger/telemetry exporter thường cần hoạt động trong lúc shutdown để ghi nhận kết quả. Nên flush trước khi đóng transport, nhưng phải có timeout vì exporter có thể bị lỗi mạng.

## 14. Cancellation và công việc không thể drain

Khi deadline tới, runtime có thể phải cancel operation đang chạy. Cancellation cần được thiết kế từ trước; không thể giả định mọi operation sẽ dừng ngay khi nhận một flag.

### 14.1. Cooperative cancellation

Operation định kỳ kiểm tra cancellation token hoặc deadline tại điểm an toàn, sau đó dừng và cleanup. Đây là cách phù hợp cho nhiều task ứng dụng.

### 14.2. Cancellation của I/O

Một I/O operation có thể đang nằm trong kernel hoặc remote service. Gửi cancel không nhất thiết có nghĩa operation đã hoàn tất cancellation. Runtime cần đợi completion/acknowledgment theo API contract trước khi release buffer hoặc handle còn được operation sử dụng.

### 14.3. Không cancel giữa critical update mà bỏ dữ liệu ở trạng thái dở

Transaction, file write, checkpoint hoặc state transition cần điểm cancellation an toàn. Nếu không thể hoàn tất, phải rollback hoặc lưu trạng thái phục hồi.

### 14.4. Force termination là phương án cuối

Buộc process dừng có thể bỏ qua cleanup, làm mất dữ liệu trong memory hoặc để remote operation tiếp tục. Hệ thống cần dựa vào durable queue, transaction recovery, lease expiry và idempotency để khôi phục.

## 15. Idempotency và xử lý shutdown lặp lại

Shutdown request có thể đến nhiều lần: signal lặp, admin API retry, orchestrator gửi lại hoặc nhiều thành phần cùng phát hiện termination.

### 15.1. Begin shutdown phải idempotent

Gọi `begin_shutdown()` lần thứ hai không được mở lại admission gate, reset deadline hoặc khởi động cleanup song song ngoài ý muốn. Nó nên trả về state hiện tại hoặc tham chiếu tới cùng shutdown operation.

### 15.2. Nhiều caller cùng yêu cầu dừng

Một lifecycle coordinator có thể dùng atomic transition để chỉ một caller thực hiện transition đầu tiên; các caller khác quan sát state và không lặp lại side effect.

### 15.3. Escalation policy

Hệ thống có thể quy định lần shutdown đầu bắt đầu graceful drain; lần tiếp theo rút ngắn deadline hoặc yêu cầu force termination. Đây phải là policy tường minh, tránh việc một signal duplicate bất ngờ giết process ngay.

## 16. Background work, lease và ownership

Một instance có thể giữ lease, leader role hoặc distributed lock để chạy scheduled job. Khi shutdown:

- Ngừng nhận lease mới hoặc gia hạn nếu không còn được phép.
- Dừng bắt đầu job mới.
- Hoàn tất/checkpoint job đang chạy.
- Nhả lease/leadership theo protocol.
- Bảo đảm instance khác chỉ tiếp quản khi quyền cũ đã hết hiệu lực hoặc được thu hồi.

Nếu instance vẫn giữ leadership sau khi bắt đầu shutdown, nó có thể tiếp tục phát job hoặc ghi dữ liệu dù đã bị loại khỏi traffic pool. Nếu nhả lease quá sớm trong khi job cũ vẫn chạy, hai instance có thể cùng thực hiện một công việc. Cần fencing token, lease generation hoặc idempotency phù hợp với hệ thống.

## 17. Quan sát và báo cáo trạng thái shutdown

Trong quá trình drain, nên quan sát:

- Lifecycle state và thời điểm bắt đầu shutdown.
- Readiness state và thời điểm deregistration.
- Admission attempts được accept/reject.
- In-flight request/job/task count.
- Queue depth và oldest age.
- Số consumer/worker còn hoạt động.
- Thời gian drain đã dùng và grace time còn lại.
- Operation timeout/cancel/failure.
- Resource close/flush errors.
- Lý do shutdown: deploy, scale-in, admin request, crash recovery hoặc host termination.

### 17.1. Shutdown duration

Đo thời gian từ shutdown request tới process exit. Có thể tách:

- Admission close propagation.
- In-flight drain.
- Worker/scheduler stop.
- Dependency cleanup.
- Logging/telemetry flush.

Nếu duration tăng theo thời gian, có thể có task mới lọt vào, in-flight counter không giảm, dependency chậm hoặc cleanup bị block.

### 17.2. Báo cáo trạng thái cuối

Status cuối có thể gồm `completed`, `timed_out`, `forced` hoặc `failed`, kèm số operation đã drain/cancel và lỗi cleanup. Không ghi secret hoặc dữ liệu request nhạy cảm vào shutdown log.

### 17.3. Status không được làm chậm việc đóng gate

Gửi status ra control plane có thể thất bại vì network. Runtime vẫn phải đóng local admission gate ngay; status reporting nên chạy song song hoặc theo cơ chế có timeout, không chặn bước bảo vệ chính.

## 18. Ví dụ: HTTP service bắt đầu graceful shutdown

Giả mã:

~~~text
begin_shutdown():
    if not lifecycle.transition(RUNNING, DRAINING):
        return existing_shutdown_result

    admission_gate.close()
    readiness.set(false)
    stop_accepting_new_connections()
    stop_scheduled_jobs()
    pause_message_consumers()

    deadline = now_monotonic() + grace_period

    while in_flight_count() > 0 and now_monotonic() < deadline:
        wait_for_progress_or_deadline()

    cancel_remaining_work_cooperatively()
    wait_for_cancellation_completion_until(deadline)

    lifecycle.set(STOPPING)
    stop_workers()
    close_dependency_pools()
    flush_telemetry_with_timeout()
    lifecycle.set(TERMINATED)
~~~

Đây là pseudocode minh họa, không phải API của một ngôn ngữ cụ thể. Một implementation cần bảo đảm transition/admission atomic, timeout dùng monotonic clock và cleanup có thứ tự theo dependency graph.

### 18.1. Request đến trong lúc drain

Nếu request đã được admit trước khi gate đóng, nó được tính vào in-flight và có thể hoàn tất. Request tới sau điểm đóng gate bị từ chối hoặc chuyển tới instance khác. Request tới trong lúc load balancer chưa cập nhật vẫn phải bị local gate xử lý.

### 18.2. Message đến trong lúc drain

Consumer dừng fetch message mới. Message đã nhận được drain; nếu không thể hoàn tất trước deadline, consumer lưu checkpoint hoặc release/negative-ack để broker phân phối lại theo delivery contract.

## 19. Ví dụ: worker có job dài và checkpoint

Một worker đang xử lý job kéo dài 20 phút nhưng shutdown grace period chỉ còn 30 giây. Nếu job hỗ trợ checkpoint:

1. Không nhận job mới.
2. Báo job hiện tại bắt đầu shutdown-aware mode.
3. Dừng tại checkpoint an toàn.
4. Persist tiến độ và trạng thái cần thiết.
5. Release lease theo protocol.
6. Cho worker khác tiếp tục từ checkpoint.

Nếu job không hỗ trợ resume, cần policy rõ: tiếp tục tới deadline, hủy và retry từ đầu, hoặc từ chối scale-in cho tới khi job kết thúc. Không nên giả định kill process sẽ tự bảo toàn tiến độ.

## 20. Kiểm thử shutdown behavior

Kiểm thử cần bao gồm:

- Request mới tới ngay trước, đúng lúc và ngay sau gate transition.
- Nhiều request đồng thời cạnh tranh admission với shutdown.
- Request đã admit hoàn tất trong grace period.
- Request vượt deadline được cancel hoặc xử lý theo policy.
- Message consumer không fetch thêm sau khi drain bắt đầu.
- Message in-flight không bị ack sai thời điểm.
- Timer/cron/retry producer ngừng tạo work.
- Background task và child process được theo dõi.
- Shutdown request lặp không chạy cleanup nhiều lần.
- Readiness false không làm liveness thất bại ngoài ý muốn.
- Load balancer gửi request muộn sau deregistration.
- Dependency chậm hoặc không khả dụng trong cleanup.
- Grace period hết và forced termination xảy ra đúng policy.

### 20.1. Test race có tính quyết định

Tạo nhiều thread/task gọi admission đồng thời với `begin_shutdown()`. Sau khi transition đóng gate hoàn tất, xác minh không có operation mới nào được admit. Mọi operation được admit trước điểm transition phải được phản ánh trong in-flight tracking.

### 20.2. Test shutdown lặp

Gửi nhiều shutdown request gần nhau và xác minh:

- Chỉ có một lifecycle transition đầu tiên.
- Deadline không bị reset ngoài policy.
- Admission gate không mở lại.
- Resource không bị double-close.
- Shutdown report không bị ghi nhiều lần sai trạng thái.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Nhận shutdown request là phải exit ngay.” | Thường cần đóng admission rồi drain công việc đã nhận. |
| “Readiness false nghĩa process đã chết.” | Readiness chỉ báo không nên nhận work mới; process có thể vẫn drain. |
| “Đóng listener là không còn request mới.” | Connection hiện có, queue consumer và internal producer vẫn có thể tạo work. |
| “Đổi boolean là đủ để ngăn race.” | Check và register admission cần được đồng bộ tại một điểm tuyến tính hóa. |
| “Draining nghĩa hủy mọi task.” | Draining thường cho in-flight work cơ hội hoàn tất theo policy. |
| “Queue depth bằng zero nghĩa không còn work.” | Async task, message prefetch, child process hoặc callback vẫn có thể in-flight. |
| “Dừng worker trước rồi mới dừng producer.” | Producer có thể tiếp tục tạo việc; thường phải dừng nguồn tạo work trước. |
| “Acknowledge message ngay khi nhận là an toàn.” | Process có thể chết trước completion và làm mất công việc. |
| “Shutdown deadline chỉ cần đặt ở process.” | Operation và dependency cần biết deadline để dừng đúng lúc. |
| “Cancel được gửi nghĩa operation đã dừng.” | Cần chờ cancellation/completion theo contract trước khi release resource. |
| “Lần shutdown thứ hai luôn có thể chạy cleanup lại.” | Shutdown phải idempotent và có policy escalation rõ. |
| “Status update ra control plane thành công mới được đóng gate.” | Local admission gate phải đóng ngay cả khi network/status reporting lỗi. |
| “Force kill cũng tương đương graceful shutdown.” | Force kill có thể bỏ qua cleanup và cần recovery/idempotency. |
| “Một replica drain không ảnh hưởng replica khác.” | Traffic chuyển sang replica còn lại; capacity và rollout policy cần được tính. |

## 22. Cách tư duy về ngừng nhận việc và đánh dấu shutdown

~~~text
             SHUTDOWN REQUEST
                    |
          ATOMIC LIFECYCLE TRANSITION
                    |
          CLOSE ADMISSION GATE
          READINESS = NOT READY
                    |
       STOP INGRESS / PRODUCERS / FETCH
                    |
           TRACK IN-FLIGHT WORK
                    |
          DRAIN UNTIL DEADLINE
               /         \
          COMPLETED     REMAINING
              |             |
              |       CANCEL / CHECKPOINT
              |             |
              +------ +-----+
                     |
              STOP SUBSYSTEMS
                     |
             RELEASE RESOURCES
                     |
                  EXIT
~~~

Bước đầu của shutdown là tạo một ranh giới rõ: từ thời điểm admission gate đóng, instance không nhận thêm công việc độc lập mới; công việc đã được nhận được theo dõi và drain theo deadline. Readiness phải báo instance không còn nhận traffic, còn liveness có thể tiếp tục tốt trong lúc process hoàn tất việc cũ.

Khi thiết kế runtime, hãy xác định **điểm chuyển trạng thái có tính nguyên tử ở đâu, ingress và background producer nào phải dừng, work nào đã được admit, in-flight được đếm thế nào, readiness lan truyền mất bao lâu, grace period là bao nhiêu, cancellation/checkpoint ra sao và dependency nào phải giữ tới bước cuối**. Đóng admission nhất quán và công bố trạng thái Shutting down giúp process kết thúc có trật tự trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
