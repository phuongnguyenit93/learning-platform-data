# Draining connection, queue và công việc nền

Trong lúc triển khai phiên bản mới, restart process, thay node hoặc bảo trì một dependency, hệ thống cần ngừng nhận công việc mới từ một instance nhưng vẫn xử lý an toàn những gì đã nhận. Nếu process bị dừng ngay khi còn request đang chạy, connection đang mở, message đã lấy khỏi queue hoặc job đang cập nhật dữ liệu, thao tác có thể bị gián đoạn ở giữa. Caller có thể timeout, broker có thể giao lại message, transaction có thể đã commit nhưng acknowledgment chưa được gửi, và công việc nền có thể chạy trùng sau khi instance mới khởi động.

Draining là quá trình đưa một instance hoặc một nhóm worker ra khỏi luồng nhận tải mới, sau đó cho các hoạt động đang diễn ra hoàn tất hoặc chuyển giao theo một quy tắc an toàn trước khi process kết thúc. Draining cần phối hợp giữa load balancer, application server, connection pool, message broker, scheduler, worker và hệ thống điều phối triển khai.

Kiểm thử độ tin cậy phải chứng minh rằng trong quá trình drain, hệ thống không nhận thêm công việc vượt khả năng hoàn tất, không làm mất công việc đã nhận, không tạo tác dụng phụ trùng và không kéo dài shutdown vô hạn. Sau khi instance mới sẵn sàng, traffic và backlog phải được tiếp nhận lại có kiểm soát.

## 1. Draining là gì và vì sao cần?

Một instance có thể đồng thời:

- Phục vụ request HTTP hoặc RPC đang mở.
- Giữ connection keep-alive hoặc HTTP/2 stream.
- Đang gọi dependency hoặc chờ database.
- Đang xử lý message đã nhận từ broker.
- Đang chạy batch, scheduled job hoặc tác vụ định kỳ.
- Đang giữ lease, lock hoặc partition assignment.
- Đang flush log, metric, trace hoặc dữ liệu buffer.

Nếu dừng process đột ngột, mỗi loại công việc có thể có kết quả khác nhau. Một request đọc thường có thể retry an toàn; một request ghi có thể đã commit. Một message chưa được xử lý có thể được broker giao lại; một message đã ghi dữ liệu nhưng chưa ack cũng có thể được giao lại. Một job nền có thể đã tạo tác dụng bên ngoài như gửi email hoặc thu tiền.

Draining tách vòng đời instance khỏi vòng đời của công việc. Instance ngừng nhận việc mới, nhưng công việc đã nhận được hoàn tất, được lưu trạng thái hoặc được trả lại cho hệ thống phân phối để instance khác tiếp tục.

Mục tiêu không phải luôn đợi mọi hoạt động biến mất. Một số kết nối dài hạn có thể không tự kết thúc; một job có thể dài hơn thời gian shutdown cho phép. Trong các trường hợp đó, cần deadline, checkpoint, lease hoặc cơ chế handoff đã thiết kế trước.

## 2. Các giai đoạn của graceful shutdown

Một quy trình shutdown có kiểm soát thường có các giai đoạn:

1. **Mark as draining:** đánh dấu instance đang rời khỏi service pool.
2. **Stop admission:** ngừng nhận request, connection hoặc job mới.
3. **Propagate readiness change:** cập nhật readiness và chờ routing/load balancer ngừng gửi tải mới.
4. **Drain active work:** cho request, stream và công việc đang chạy hoàn tất trong thời hạn.
5. **Handoff or release:** checkpoint, commit, ack, nack, release lease hoặc trả partition theo hợp đồng.
6. **Flush and close:** flush dữ liệu cần thiết, đóng connection và tài nguyên.
7. **Exit:** process kết thúc trước shutdown deadline.

Thứ tự và cách thực hiện phụ thuộc nền tảng. Có hệ thống cần đánh dấu readiness false trước rồi mới dừng listener; có hệ thống cần gửi tín hiệu cho proxy trước; có hệ thống phải pause consumer trước khi chờ request đang chạy. Cần mô hình hóa dependency graph thay vì áp dụng một thứ tự cứng cho mọi ứng dụng.

### 2.1. Mark as draining

Instance cần có trạng thái vòng đời rõ, chẳng hạn READY, DRAINING và STOPPED. Khi chuyển sang DRAINING:

- Readiness không còn cho phép instance nhận traffic mới.
- Service registry hoặc load balancer được thông báo.
- Consumer ngừng nhận message mới.
- Scheduler không phân công job mới cho worker đang rời đi.
- Các endpoint quản trị và telemetry cần thiết vẫn có thể hoạt động trong thời gian drain.

Trạng thái DRAINING phải được quan sát được. Nếu chỉ gửi tín hiệu shutdown mà không có metric hoặc log về thời điểm chuyển trạng thái, rất khó xác định traffic còn được gửi đến instance vì propagation delay hay do application vẫn nhận việc.

### 2.2. Stop admission

Ngừng admission có thể gồm:

- Từ chối kết nối mới ở listener.
- Không nhận request mới trên connection đã tồn tại nếu giao thức hỗ trợ.
- Dừng lấy message từ broker.
- Pause scheduler hoặc bỏ qua lần trigger mới.
- Ngừng nhận task từ internal queue.
- Không nhận thêm batch partition hoặc shard mới.

Ngừng nhận việc mới không đồng nghĩa phải cắt ngay các kết nối đang mở. Request hoặc stream đang chạy có thể tiếp tục trong thời gian drain, tùy deadline và chính sách.

### 2.3. Propagation delay

Sau khi readiness chuyển false, load balancer, ingress, service registry hoặc proxy có thể cần thời gian để cập nhật endpoint. Trong khoảng này, request mới vẫn có thể đến instance.

Kiểm thử cần đo:

- Thời điểm readiness đổi trạng thái.
- Thời điểm endpoint bị loại khỏi routing.
- Request cuối cùng được gửi đến instance.
- Số request mới đến sau khi bắt đầu drain.
- Số request bị từ chối hoặc reset trong giai đoạn chuyển tiếp.

Một khoảng propagation ngắn có thể là hành vi bình thường. Ứng dụng nên có cơ chế bảo vệ ở listener hoặc middleware để xử lý request đến muộn, thay vì giả định load balancer cập nhật tức thì.

## 3. Drain HTTP, RPC và connection dài hạn

### 3.1. HTTP/1.1 keep-alive

Một client có thể tái sử dụng connection để gửi nhiều request. Khi instance bắt đầu drain, cần ngừng nhận request mới trên listener hoặc báo cho client/proxy không tiếp tục tái sử dụng connection theo cách phù hợp với server và giao thức.

Các điểm kiểm thử:

- Request đang xử lý có đủ thời gian hoàn tất trong deadline không?
- Request mới trên connection cũ được xử lý, từ chối hay đóng theo hợp đồng?
- Connection close có được gửi đúng lúc không?
- Client có retry request an toàn khi connection đóng không?
- Request ghi có thể đã commit trước khi connection bị đóng không?

Đóng socket ngay khi bắt đầu drain có thể làm mất response dù server đã commit. Client có thể nhìn thấy lỗi mạng và retry; vì vậy thao tác ghi cần idempotency hoặc khả năng truy vấn trạng thái.

### 3.2. HTTP/2 và gRPC

HTTP/2 multiplex nhiều stream trên một connection. Đóng connection vật lý không nhất thiết đồng nghĩa mọi stream đang chạy đã hoàn tất an toàn. Một server có thể gửi GOAWAY để báo không nhận stream mới trên connection và cho các stream đã được chấp nhận có cơ hội kết thúc.

Với gRPC, cần kiểm tra hành vi của client, server, proxy và thư viện khi nhận tín hiệu shutdown:

- Stream mới có bị ngăn nhận không?
- Unary RPC đang chạy có được hoàn tất trong grace period không?
- Streaming RPC dài hạn có được thông báo để reconnect không?
- Client có retry theo policy và deadline không?
- Stream đã gửi một phần message có thể được tiếp tục hay phải bắt đầu lại?

Không giả định mọi RPC đều retry an toàn. Một RPC ghi có thể đã commit dù client không nhận được response cuối.

### 3.3. WebSocket, SSE và long polling

Các kết nối dài hạn có thể tồn tại lâu hơn shutdown grace period. Ứng dụng cần một chính sách rõ:

- Gửi tín hiệu reconnect hoặc close reason.
- Cho client biết thời điểm hoặc endpoint thay thế nếu có.
- Hỗ trợ resume bằng cursor, sequence hoặc last-event ID khi giao thức cho phép.
- Giới hạn thời gian drain cho mỗi connection.
- Không làm mất event giữa lúc đóng và reconnect.

Với server-sent events hoặc stream event, client có thể kết nối lại và yêu cầu tiếp tục từ cursor. Cần kiểm tra event không bị bỏ qua hoặc xử lý trùng khi reconnect.

### 3.4. Long-running request

Một request có thể chạy lâu do export, report hoặc xử lý dữ liệu lớn. Có thể:

- Cho request hoàn tất nếu thời gian còn lại nằm trong grace period.
- Lưu checkpoint và chuyển phần còn lại sang job nền.
- Trả trạng thái accepted với job ID để client poll sau.
- Từ chối request mới nhưng tiếp tục request đã nhận.
- Hủy request nếu thao tác có thể hủy an toàn và caller được thông báo rõ.

Không nên cắt request chỉ vì process đang shutdown nếu transaction có thể đã commit hoặc tác dụng phụ đã xảy ra. Cần xác định điểm an toàn để hủy.

## 4. Drain connection đến dependency

Ứng dụng không chỉ nhận connection từ client; nó còn giữ connection đến database, broker, cache và external service. Khi shutdown:

- Ngừng tạo connection mới cho công việc mới.
- Cho request đang xử lý hoàn tất trong deadline.
- Đóng hoặc trả connection về pool đúng cách.
- Không đóng connection đang nằm giữa transaction.
- Hủy query hoặc RPC quá hạn theo cơ chế được hỗ trợ.
- Flush hoặc commit state cần thiết trước khi đóng.

### 4.1. Database connection pool

Một pool có thể có connection đang idle, đang được mượn, đang chạy query hoặc đang ở transaction. Khi drain:

- Không cấp connection mới cho request mới.
- Cho transaction đang chạy hoàn tất nếu còn thời gian.
- Rollback transaction chưa commit nếu phải hủy.
- Đóng connection lỗi hoặc không thể tái sử dụng.
- Trả connection về pool trước khi pool shutdown nếu còn sử dụng.

Nếu process bị kill giữa commit và nhận acknowledgment, caller có thể không biết transaction đã commit hay chưa. Cần dùng transaction ID, idempotency key hoặc truy vấn trạng thái để giải quyết.

### 4.2. Dependency timeout

Grace period của shutdown phải tương thích với timeout của các lời gọi con. Nếu request tổng thể có deadline 10 giây nhưng dependency call có timeout 30 giây, request có thể vẫn giữ worker sau khi shutdown deadline đã hết.

Truyền deadline còn lại xuống dependency và hủy các hoạt động đã hết hạn. Không reset timeout ở từng lớp theo cách khiến tổng thời gian vượt giới hạn.

### 4.3. DNS và connection reuse

Connection pool có thể giữ connection đến endpoint cũ sau DNS change hoặc failover. Khi drain và khởi động instance mới:

- Kiểm tra connection mới phân giải endpoint đúng.
- Xác minh connection cũ được đóng theo chính sách.
- Không giữ connection stale vô thời hạn.
- Kiểm tra TLS session, certificate và authentication khi reconnect.
- Xác minh pool warm-up không tạo burst quá lớn đến dependency.

## 5. Drain message queue và consumer

Message consumer là nơi shutdown sai thứ tự dễ gây mất hoặc xử lý trùng công việc.

### 5.1. Pause nhận message mới

Khi bắt đầu drain, consumer nên ngừng polling hoặc giảm fetch để không nhận thêm công việc mới. Các message đã nhận cần được phân loại:

- Chưa bắt đầu xử lý.
- Đang xử lý.
- Đã commit tác dụng nghiệp vụ nhưng chưa ack.
- Đã hoàn tất và ack.
- Đang retry hoặc chờ backoff.

Mỗi loại cần hành vi riêng. Không nên ack tất cả message chỉ để queue trông rỗng.

### 5.2. Ack sau khi xử lý bền vững

Một quy tắc thường dùng là chỉ ack sau khi tác dụng nghiệp vụ đã được ghi bền vững theo hợp đồng. Nếu ack trước commit và process crash, broker có thể không giao lại message dù dữ liệu chưa được ghi.

Nếu commit thành công nhưng process crash trước ack, broker có thể giao lại. Consumer cần idempotency hoặc deduplication để lần giao lại không tạo tác dụng phụ trùng.

Với hệ thống dùng offset theo partition, cần hiểu offset commit đại diện cho message đã xử lý đến đâu. Không commit offset vượt qua message chưa hoàn tất nếu xử lý song song và ordering có ý nghĩa.

### 5.3. Nack, requeue và visibility timeout

Tùy broker:

- Có thể nack message để broker giao lại.
- Có thể để lease/visibility timeout hết hạn để message trở lại khả dụng.
- Có thể pause partition hoặc dừng consumer group.
- Có thể commit offset sau khi xử lý.

Khi shutdown trước khi xử lý xong, message chưa hoàn tất cần được trả lại hoặc để lease hết hạn theo hợp đồng. Đảm bảo thời gian visibility timeout đủ dài cho xử lý bình thường nhưng không quá dài khiến recovery bị trì hoãn.

Nếu worker bị kill, broker có thể cần chờ hết visibility timeout mới giao lại. Đo thời gian này trong kiểm thử để biết ảnh hưởng đến backlog và SLO.

### 5.4. In-flight message

Theo dõi số message đã nhận nhưng chưa hoàn tất. Khi drain bắt đầu:

- Không tăng thêm in-flight ngoài giới hạn.
- In-flight giảm dần khi xử lý xong.
- Message chưa hoàn tất được trả lại hoặc được checkpoint an toàn.
- Không có message bị ack sớm.
- Không có message bị xử lý đồng thời ở hai worker nếu nghiệp vụ không cho phép.

Một số hệ thống không thể dừng giữa một handler. Cần deadline hoặc cancellation token để handler biết shutdown đang diễn ra và lưu trạng thái tại điểm an toàn.

### 5.5. Ordering và partition ownership

Nếu message trong một partition cần xử lý theo thứ tự, việc shutdown consumer phải bảo toàn thứ tự:

- Dừng nhận record mới ở partition đang drain.
- Hoàn tất các record trước record tiếp theo.
- Commit offset đúng vị trí contiguous đã xử lý.
- Nhường partition theo cơ chế consumer group.
- Đợi rebalance hoàn tất trước khi xử lý lại ở worker mới.

Không commit offset cao hơn khi một record trước đó chưa hoàn tất. Với xử lý song song, cần cơ chế theo dõi sequence đã hoàn tất liên tục.

## 6. Drain background jobs và scheduler

### 6.1. Job mới và job đang chạy

Scheduler cần ngừng dispatch job mới đến worker đang drain. Job đang chạy có thể:

- Hoàn tất trong grace period.
- Lưu checkpoint rồi resume ở worker khác.
- Được release lease để worker khác tiếp tục.
- Bị hủy an toàn và đưa vào retry.
- Chuyển sang trạng thái cần can thiệp nếu không thể xác định kết quả.

Không đánh dấu job hoàn tất khi chỉ process đã thoát. Trạng thái hoàn tất phải được ghi bền vững sau khi tác dụng nghiệp vụ đã xảy ra.

### 6.2. Lease và lock

Một worker có thể giữ lease hoặc distributed lock để bảo đảm chỉ một worker xử lý một job. Khi shutdown:

- Release lease sau khi hoàn tất hoặc checkpoint.
- Nếu process chết, lease phải hết hạn theo thời gian được định nghĩa.
- Worker mới phải kiểm tra lease và fencing/version trước khi tiếp tục.
- Lease cũ không được cho phép worker cũ tiếp tục ghi sau khi quyền đã chuyển.

Nếu lease hết hạn khi worker cũ vẫn đang chạy, hai worker có thể cùng xử lý. Dùng fencing token hoặc cơ chế xác thực quyền ở nơi ghi để ngăn worker cũ ghi đè.

### 6.3. Scheduled job và missed execution

Trong quá trình deploy, scheduler có thể tạm dừng hoặc có hai instance cùng hoạt động. Cần kiểm tra:

- Một lịch chỉ tạo một lần chạy theo quy tắc.
- Job bị bỏ lỡ được chạy bù hay bỏ qua theo policy.
- Time zone và daylight saving được xử lý đúng.
- Lock/leader election ngăn hai scheduler cùng dispatch.
- Job retry không tạo tác dụng phụ lặp.
- Job dài hạn có checkpoint hoặc deadline.

Không giả định một scheduled trigger bị lỡ sẽ tự động chạy lại. Hành vi phụ thuộc scheduler và cấu hình misfire policy.

### 6.4. Batch và checkpoint

Batch có thể xử lý hàng triệu bản ghi. Shutdown cần lưu checkpoint ở ranh giới an toàn:

- Ghi dữ liệu của batch chunk trước khi đánh dấu chunk hoàn tất.
- Lưu cursor hoặc sequence đã commit.
- Khi resume, bắt đầu từ checkpoint bền vững.
- Không bỏ qua phần chưa hoàn tất.
- Không chạy lại tác dụng phụ ngoài idempotency policy.

Nếu một chunk thực hiện nhiều side effect, checkpoint đơn giản có thể chưa đủ. Cần ledger hoặc operation ID để biết side effect nào đã xảy ra.

## 7. Shutdown grace period và deadline

### 7.1. Các khoảng thời gian cần phối hợp

Một hệ thống có thể có:

- Propagation delay để load balancer loại instance.
- Grace period cho request đang chạy.
- Thời gian chờ message handler hoàn tất.
- Thời gian flush log và telemetry.
- Timeout cho đóng connection.
- Shutdown deadline của orchestrator.

Tổng thời gian drain phải nằm trong giới hạn process được phép sống. Nếu orchestrator gửi kill signal trước khi application hoàn tất drain, logic graceful shutdown không có cơ hội chạy hết.

Ví dụ minh họa:

| Giai đoạn | Ngân sách |
|---|---:|
| Propagate readiness | 5 giây |
| Hoàn tất request đang chạy | 20 giây |
| Hoàn tất/handoff consumer work | 15 giây |
| Flush và đóng tài nguyên | 5 giây |
| Tổng dự kiến | 45 giây |

Đây chỉ là ví dụ lập ngân sách. Một số giai đoạn có thể chạy song song; một số cần tuần tự. Hãy đo thời gian thực tế và chừa headroom trước shutdown deadline.

### 7.2. Deadline cho từng công việc

Một request hoặc job có deadline dài hơn shutdown grace period có thể không kịp hoàn tất. Cần xác định:

- Công việc có thể chuyển thành job bền vững không?
- Có thể checkpoint và resume không?
- Có thể hủy an toàn không?
- Có thể trả kết quả trạng thái đang xử lý cho caller không?
- Nếu process bị kill, cơ chế nào phát hiện và phục hồi?

Không kéo dài grace period vô hạn để xử lý một job bất thường. Một job bị kẹt cần timeout, cancellation hoặc chuyển trạng thái điều tra.

## 8. Triển khai rolling update và điều phối instance

### 8.1. Readiness và load balancer

Khi instance bắt đầu drain, readiness phải phản ánh việc nó không nhận tải mới. Tuy nhiên, load balancer có thể có health check interval, connection draining timeout và endpoint propagation delay riêng.

Kiểm thử:

- Đánh dấu instance DRAINING.
- Xác nhận readiness chuyển false.
- Quan sát thời điểm load balancer ngừng chọn instance.
- Gửi request trong cửa sổ chuyển tiếp.
- Kiểm tra request đến muộn được xử lý hoặc từ chối an toàn.
- Xác minh instance còn đủ thời gian hoàn tất request đang chạy.

### 8.2. Rolling deployment

Trong rolling deployment, instance mới thường được khởi động trước khi instance cũ kết thúc. Cần xác minh:

- Instance mới chỉ nhận traffic sau khi readiness đạt.
- Instance cũ ngừng nhận traffic mới trước khi kết thúc.
- Capacity còn lại đủ phục vụ tải trong lúc thay thế.
- Worker hoặc consumer không xử lý cùng partition/job trái phép.
- Schema và message contract tương thích giữa hai phiên bản trong giai đoạn overlap.
- Phiên bản cũ và mới có thể cùng tồn tại trong khoảng rollout.

### 8.3. Pod hoặc process termination

Trong môi trường điều phối, pre-stop hook, readiness update, SIGTERM và termination grace period có thể tương tác theo thứ tự cụ thể của nền tảng. Không giả định tín hiệu shutdown đến đúng lúc load balancer đã ngừng gửi traffic.

Kiểm thử cần ghi timestamp của:

- Hook hoặc lifecycle event bắt đầu.
- Readiness đổi trạng thái.
- SIGTERM đến process.
- Listener ngừng nhận request.
- Consumer pause.
- In-flight request/message/job về zero hoặc được handoff.
- Connection đóng.
- Process exit.
- SIGKILL hoặc forced termination nếu vượt deadline.

Nếu process bị buộc dừng, xác minh broker, lease và database phục hồi công việc đang dở đúng cách.

## 9. Tương thích phiên bản trong thời gian deploy

Trong rolling update, phiên bản cũ và mới có thể cùng chạy. Điều này ảnh hưởng đến queue, schema và protocol:

- Message mới có thể được phiên bản cũ đọc.
- Message cũ có thể được phiên bản mới đọc.
- Schema database có thể đang ở giai đoạn expand/contract.
- Event có thể chứa field mà consumer cũ không hiểu.
- Job checkpoint có thể thay đổi format.
- Cache key hoặc serialized object có thể không tương thích.

Thiết kế deploy nên duy trì backward/forward compatibility trong khoảng overlap hoặc dùng versioned contract. Kiểm thử drain cần xác minh worker cũ không để lại message mà worker mới không đọc được và worker mới không phát dữ liệu khiến phiên bản cũ lỗi trước khi rollout kết thúc.

## 10. Kịch bản kiểm thử end-to-end

### 10.1. Chuẩn bị baseline

Ghi:

- Số instance và vai trò từng instance.
- Request rate, in-flight request và connection count.
- Queue depth, oldest message age và consumer lag.
- Job đang chạy, lease và checkpoint.
- Shutdown grace period và timeout của request/worker.
- SLI/SLO, error rate và p95/p99.
- Phiên bản ứng dụng, schema và message contract.

Tạo request và job có ID duy nhất để có thể đối soát sau khi drain.

### 10.2. Tạo tải đang hoạt động

Trong môi trường test:

1. Gửi request ngắn và request dài.
2. Mở một số connection keep-alive hoặc stream.
3. Đưa message vào queue với handler có thời gian xử lý khác nhau.
4. Chạy một batch job có checkpoint.
5. Tạo scheduled job gần thời điểm rollout.
6. Ghi nhận trạng thái transaction và side effect.

Mục tiêu là có đủ loại công việc để kiểm tra các đường shutdown.

### 10.3. Bắt đầu drain

Đánh dấu một instance là DRAINING và bắt đầu rollout hoặc restart. Quan sát:

- Readiness và routing thay đổi.
- Request mới dừng đến instance.
- Request đang chạy được hoàn tất hoặc xử lý theo deadline.
- Connection dài hạn được thông báo reconnect.
- Consumer ngừng nhận message mới.
- In-flight message hoàn tất hoặc được trả lại.
- Scheduler không dispatch job mới.
- Job đang chạy hoàn tất hoặc checkpoint/release lease.

### 10.4. Buộc shutdown khi hết grace period

Trong một lượt riêng, tạo một job dài hơn grace period để xác minh hành vi khi không thể hoàn tất:

- Process dừng theo deadline.
- Message chưa ack được broker giao lại hoặc lease hết hạn.
- Job được resume từ checkpoint hoặc retry theo policy.
- Transaction chưa rõ kết quả được đối soát.
- Không có tác dụng phụ bị nhân đôi.

Không cố tình buộc kill trong môi trường dùng chung hoặc khi công việc có tác dụng phụ thật. Dùng dữ liệu thử và dependency sandbox.

### 10.5. Khởi động instance mới và kiểm tra phục hồi

Xác minh instance mới:

- Khởi động đúng version và config.
- Readiness chỉ đạt sau khi dependency cần thiết sẵn sàng.
- Nhận traffic mới theo capacity.
- Consumer nhận lại message theo offset/lease hợp lệ.
- Job được tiếp tục theo checkpoint.
- Queue backlog giảm theo tốc độ xử lý.
- Không có request hoặc event bị mất.

Sau rollout, đối soát toàn bộ ID đã tạo trước thử nghiệm và xác định kết quả cuối của từng thao tác.

## 11. Tiêu chí đạt và các chỉ số cần đo

| Nhóm | Tiêu chí đạt | Bằng chứng |
|---|---|---|
| Admission | Instance ngừng nhận việc mới sau propagation window | Readiness, routing decision, request count |
| Active request | Request đã nhận hoàn tất hoặc được xử lý theo deadline | In-flight count, request ID, result |
| Connection | Connection/stream đóng hoặc reconnect theo hợp đồng | GOAWAY/close event, reconnect cursor |
| Consumer | Không lấy thêm message mới khi drain | Poll/fetch rate, in-flight message |
| Ack/checkpoint | Chỉ ack/commit sau khi xử lý bền vững | Message ID, offset, transaction record |
| Background job | Job hoàn tất, checkpoint hoặc release lease an toàn | Job ID, lease, checkpoint, state |
| Shutdown | Process exit trong grace period hoặc forced exit được ghi nhận | Lifecycle timestamps, exit code |
| Recovery | Instance mới ready và tiếp tục công việc | Readiness, consumer group, job status |
| Data correctness | Không mất hoặc nhân đôi tác dụng nghiệp vụ | Reconciliation theo business key |
| SLI/SLO | Error rate và latency không vượt mục tiêu ngoài cửa sổ cho phép | p95/p99, success rate, error budget |
| Backlog | Queue được drain trong giới hạn và không tăng vô hạn | Depth, oldest age, arrival/completion rate |

Các metric hữu ích:

- Active requests và active connections.
- Request accepted/rejected trong giai đoạn DRAINING.
- Time from readiness false to last routed request.
- Shutdown duration và forced termination count.
- Consumer fetch rate, in-flight count, ack/nack và redelivery.
- Queue depth, oldest message age, consumer lag và drain rate.
- Active job count, lease expiry, checkpoint age và retry count.
- Connection pool active/idle, transaction duration và close errors.
- Restart count, readiness time và startup duration.
- Duplicate suppression, idempotency conflict và reconciliation backlog.

Định nghĩa nhãn metric có cardinality giới hạn. Dùng request/job/message ID trong log hoặc trace thay vì metric label.

## 12. Ví dụ: triển khai phiên bản mới của dịch vụ thanh toán

Một service thanh toán có ba instance. Mỗi instance phục vụ API, giữ connection đến database và chạy một consumer xử lý payment event. Một rolling update thay phiên bản cũ bằng phiên bản mới.

Trước rollout:

- API đang xử lý request ghi.
- Một số request đang chờ provider.
- Consumer đã nhận payment event nhưng chưa ack.
- Worker có job reconciliation đang chạy.

Quy trình drain:

1. Instance được đánh dấu DRAINING và readiness chuyển false.
2. Load balancer ngừng gửi request mới sau propagation window.
3. Listener ngừng nhận request mới trên connection được tạo mới.
4. Request đang chạy hoàn tất trong deadline; request quá hạn được đánh dấu trạng thái phù hợp.
5. Consumer pause fetch; message đã nhận được hoàn tất hoặc trả lại broker.
6. Job reconciliation lưu checkpoint hoặc release lease.
7. Database transaction hoàn tất hoặc rollback theo trạng thái commit.
8. Connection pool đóng sau khi không còn borrower.
9. Process exit trong grace period.
10. Instance mới ready, consumer nhận lại message và job tiếp tục.

Các kiểm tra quan trọng:

- Payment đã commit nhưng response bị mất không bị charge lại.
- Message đã commit dữ liệu nhưng chưa ack có thể được giao lại mà không tạo payment event trùng.
- Job reconciliation resume từ checkpoint đúng.
- Consumer cũ và mới không cùng giữ quyền xử lý một partition trái phép.
- API không nhận traffic trước khi dependency và readiness đạt.
- Queue backlog giảm sau rollout và SLI trở lại mục tiêu.

Nếu một payment event vẫn ở trạng thái UNKNOWN sau shutdown, hệ thống phải tra cứu provider hoặc ledger trước khi retry. Không đánh dấu job hoàn tất chỉ vì process cũ đã thoát.

## 13. Các lỗi thường gặp

- **Chỉ chuyển readiness false rồi kill ngay:** load balancer có thể chưa ngừng gửi traffic.
- **Đóng listener nhưng không drain connection hiện tại:** request đang chạy bị cắt giữa chừng.
- **Đóng database pool quá sớm:** transaction đang chạy thất bại hoặc response không xác định.
- **Ack message trước commit:** process crash có thể làm mất công việc.
- **Commit rồi crash trước ack nhưng consumer không idempotent:** message redelivery tạo tác dụng phụ trùng.
- **Commit offset vượt message chưa hoàn tất:** record bị bỏ qua khi consumer mới tiếp tục.
- **Không pause scheduler:** job mới vẫn được phân cho instance đang rời đi.
- **Không checkpoint batch:** job dài phải chạy lại từ đầu hoặc mất phần chưa hoàn tất.
- **Lease hết hạn nhưng worker cũ vẫn ghi:** hai worker cùng thực hiện một job.
- **Grace period ngắn hơn timeout công việc:** process luôn bị forced termination.
- **Grace period quá dài:** rollout kéo dài và capacity thay thế không được giải phóng.
- **Không tính propagation delay:** request vẫn đến instance sau khi bắt đầu drain.
- **Không kiểm tra version compatibility:** worker mới không đọc được message hoặc checkpoint cũ.
- **Không đối soát sau rollout:** dashboard xanh nhưng công việc đã nhận bị mất hoặc trùng.

## 14. Checklist cho báo cáo kiểm thử

| Nhóm | Câu hỏi xác minh |
|---|---|
| Scope | Instance, service, listener, consumer, scheduler và dependency nào được drain? |
| Lifecycle | Trạng thái DRAINING, readiness, SIGTERM và exit có timestamp không? |
| Routing | Load balancer ngừng gửi traffic sau bao lâu; request đến muộn xử lý thế nào? |
| Connections | HTTP keep-alive, HTTP/2, gRPC và stream dài hạn được xử lý ra sao? |
| Dependency | Database/RPC connection chỉ đóng sau khi borrower và transaction được xử lý chưa? |
| Queue | Consumer pause fetch; in-flight message được hoàn tất hoặc trả lại an toàn chưa? |
| Ack/offset | Ack hoặc offset chỉ tiến sau khi dữ liệu bền vững chưa? |
| Jobs | Scheduler dừng dispatch; job có checkpoint, lease và retry đúng không? |
| Deadline | Tổng drain nằm trong shutdown grace period với headroom không? |
| Forced stop | Công việc đang chạy được phục hồi đúng khi process bị kill không? |
| Rollout | Instance mới ready trước khi nhận tải; phiên bản cũ/mới tương thích không? |
| Data | Request, message, job và transaction có bị mất hoặc tạo tác dụng phụ trùng không? |
| SLI | Error rate, p95/p99, throughput và backlog có nằm trong mục tiêu không? |
| Evidence | Request ID, message ID, job ID, checkpoint và lifecycle timestamp có thể đối chiếu không? |

## 15. Mẫu kết luận

**Phạm vi:** [service, instance, listener, queue, scheduler và dependency].

**Cấu hình:** [readiness, propagation delay, request timeout, worker deadline, shutdown grace period và retry policy].

**Baseline:** [traffic, active connections, in-flight request, queue depth, job và SLI].

**Drain:** [thời điểm DRAINING, thời điểm ngừng nhận việc mới, request/connection còn lại và thời gian hoàn tất].

**Queue/job:** [message được xử lý, ack/nack, offset, lease, checkpoint, retry và redelivery].

**Shutdown:** [resource flush/close, process exit, forced termination và thời lượng].

**Recovery:** [instance mới readiness, traffic trở lại, consumer/job tiếp tục và backlog drain].

**Data correctness:** [request, transaction, event và job đã đối soát; mất/trùng/unknown outcome].

**SLI/SLO:** [success rate, latency, error rate, backlog age và thời gian ổn định].

**Kết luận:** [tiêu chí đạt/không đạt, rủi ro còn lại, owner và hành động tiếp theo].

## 16. Ghi nhớ

Draining ngừng nhận công việc mới và tạo cơ hội hoàn tất hoặc chuyển giao công việc đã nhận trước khi instance kết thúc. Quy trình phải phối hợp readiness, routing propagation, request/connection, dependency pool, queue consumer, scheduler, job lease và shutdown deadline.

Với message và job, chỉ ack hoặc đánh dấu hoàn tất sau khi tác dụng nghiệp vụ đã được ghi bền vững. Nếu process dừng giữa commit và acknowledgment, cần idempotency, deduplication hoặc reconciliation để xử lý redelivery an toàn. Với request và connection, cần deadline, protocol-aware close và xử lý unknown outcome cho thao tác ghi.

Kiểm thử phải bao phủ cả graceful completion lẫn forced termination, sau đó xác minh instance mới nhận tải, backlog được xử lý và dữ liệu không mất hoặc nhân đôi. Khi có timestamp, metric và đối soát theo request/message/job ID, đội vận hành mới chứng minh được deploy hoặc maintenance đã drain connection, queue và công việc nền an toàn.
