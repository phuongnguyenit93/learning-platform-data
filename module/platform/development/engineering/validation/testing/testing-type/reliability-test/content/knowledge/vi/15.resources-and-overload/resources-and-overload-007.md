# Kiểm tra từ chối công việc có kiểm soát khi vượt năng lực

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao từ chối sớm một phần công việc có thể bảo vệ toàn hệ thống khi demand vượt capacity.
- Phân biệt admission control, load shedding, backpressure, rate limiting và queue bounding.
- Chọn tín hiệu overload và giới hạn phù hợp với tài nguyên thực sự bị bão hòa.
- Thiết kế chính sách từ chối theo mức ưu tiên, tenant, loại request và khả năng phục hồi.
- Xác định response contract cho request bị từ chối, gồm mã lỗi, retry guidance và idempotency.
- Xây dựng bài kiểm thử vượt tải có kiểm soát, xác minh hệ thống giữ được critical workload và phục hồi sau khi tải giảm.
- Đánh giá SLI/SLO, fairness, dữ liệu nghiệp vụ và bằng chứng rằng rejection không tạo side effect ngoài ý muốn.

## 1. Vì sao cần từ chối công việc có kiểm soát

Mọi service đều có giới hạn về CPU, memory, thread, connection, queue, network, database hoặc quota của dependency. Khi số công việc đến vượt khả năng hoàn tất trong thời gian đủ dài, hàng đợi tăng, request giữ tài nguyên lâu hơn, timeout và retry xuất hiện. Nếu hệ thống vẫn nhận mọi request, nó có thể đi vào trạng thái quá tải dây chuyền: request mới chiếm tài nguyên của request đang chạy, dependency bị dồn tải, latency tăng và cuối cùng cả công việc quan trọng cũng thất bại.

**Controlled rejection** là chủ động từ chối hoặc trì hoãn một phần công việc theo chính sách đã định khi hệ thống không còn capacity an toàn. Mục tiêu là giữ cho phần công việc được nhận có cơ hội hoàn tất đúng, đồng thời giới hạn queue, latency và blast radius.

Ví dụ, một API có thể xử lý an toàn 800 request/giây trong workload hiện tại. Khi burst lên 1.500 request/giây, nếu service tiếp tục nhận toàn bộ và xếp vào queue không giới hạn, memory và connection có thể cạn. Một chính sách admission control có thể chỉ nhận số request trong giới hạn concurrency/queue, trả `429` hoặc `503` cho phần còn lại theo contract, đồng thời giữ capacity cho luồng thanh toán và trạng thái đơn hàng.

Từ chối có kiểm soát không phải dấu hiệu hệ thống hoạt động sai. Khi demand vượt capacity, trả lời nhanh và rõ rằng công việc chưa được nhận có thể an toàn hơn việc nhận rồi timeout sau thời gian dài. Điều cần kiểm thử là hệ thống từ chối đúng đối tượng, đúng thời điểm, không làm mất công việc đã xác nhận và tự phục hồi khi demand trở về mức có thể xử lý.

## 2. Phân biệt các cơ chế bảo vệ overload

Các cơ chế thường phối hợp với nhau nhưng giải quyết những phần khác nhau của vấn đề.

| Cơ chế | Mục đích | Ví dụ |
| --- | --- | --- |
| Admission control | Quyết định có nhận công việc mới hay không dựa trên capacity hiện tại | Giới hạn số request in-flight hoặc số job đang được cấp phép. |
| Load shedding | Loại bỏ công việc đã đến hoặc sắp được xử lý để giảm tải | Từ chối request không thiết yếu khi queue age vượt ngưỡng. |
| Backpressure | Báo ngược cho upstream để giảm hoặc dừng tốc độ gửi | Consumer chậm lại, producer giảm publish rate hoặc stream demand giảm. |
| Rate limiting | Giới hạn tốc độ request theo thời gian và phạm vi | Token bucket theo client, tenant hoặc API key. |
| Concurrency limiting | Giới hạn số công việc đồng thời | Bulkhead riêng cho dependency hoặc endpoint. |
| Bounded queue | Giới hạn số công việc chờ | Queue tối đa 2.000 job; đầy thì reject hoặc áp dụng policy. |
| Circuit breaker | Ngăn tiếp tục gọi dependency đang lỗi hoặc chậm | Mở breaker khi tỷ lệ lỗi/timeout vượt ngưỡng. |
| Graceful degradation | Giảm chức năng không thiết yếu để bảo vệ chức năng chính | Tắt recommendation hoặc báo cáo cập nhật chậm khi quá tải. |

Rate limiting thường dựa trên tốc độ trong một cửa sổ; admission control có thể dựa trên trạng thái tức thời như queue age, active work và resource pressure. Backpressure cố gắng điều chỉnh upstream; load shedding từ chối phần demand mà hệ thống không thể tiếp nhận an toàn. Một hệ thống vững chắc thường cần nhiều lớp, không dựa vào một ngưỡng duy nhất.

## 3. Xác định capacity an toàn trước khi đặt ngưỡng

Không nên chọn giới hạn concurrency hoặc RPS chỉ dựa trên một lần test peak. Capacity phụ thuộc workload mix, payload, tenant distribution, dependency và mục tiêu latency.

### 3.1 Capacity không phải một con số cố định

Ví dụ, cùng một API có thể xử lý:

- 1.200 RPS nếu phần lớn request đọc cache.
- 500 RPS nếu phần lớn request ghi database.
- 250 RPS nếu mỗi request gọi ba dependency chậm.
- Ít hơn nữa nếu một tenant tạo hot key hoặc payload lớn.

Vì vậy, capacity cần được xác định theo profile đại diện và theo bottleneck. Hãy ghi rõ:

- Operation mix và payload distribution.
- Arrival rate, concurrency và burst duration.
- p95/p99 latency và error rate.
- CPU, memory, thread, connection và queue pressure.
- Database/dependency throughput và quota.
- Headroom cần giữ cho failover, batch hoặc recovery.

### 3.2 Xác định vùng hoạt động an toàn

Trong load/capacity test, quan sát điểm mà latency bắt đầu tăng nhanh, queue không còn ổn định hoặc dependency chạm giới hạn. Không nên đặt admission limit đúng tại điểm hệ thống bắt đầu sụp. Cần có headroom để hấp thụ biến động và cho phép service hoàn tất công việc đã nhận.

Một cách thực hành là xác định:

1. Vùng tải bình thường, nơi SLI/SLO đạt ổn định.
2. Vùng tải cao nhưng còn khả năng phục vụ với headroom.
3. Vùng cảnh báo, nơi một số tín hiệu tiến gần guardrail.
4. Vùng overload, nơi cần giảm admission hoặc shed work.
5. Vùng không an toàn, nơi cần từ chối sớm, cô lập dependency hoặc kích hoạt bảo vệ mạnh hơn.

Ngưỡng cần được kiểm tra lại khi workload, topology, quota hoặc SLO thay đổi. Không lấy một ngưỡng RPS chung cho mọi endpoint nếu chi phí xử lý khác nhau.

### 3.3 Queueing và thời gian chờ

Với arrival rate \(\lambda\) và completion rate \(\mu\), nếu \(\lambda > \mu\) kéo dài thì backlog tăng. Khi queue lớn, thời gian chờ tăng ngay cả khi service time của từng request không đổi.

Định luật Little mô tả quan hệ trong một hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó \(L\) là số công việc trung bình trong hệ thống, \(\lambda\) là throughput trung bình và \(W\) là thời gian trung bình một công việc ở trong hệ thống. Công thức giúp thấy rằng queue/in-flight lớn sẽ gắn với thời gian chờ lớn ở throughput cố định. Khi hệ thống không ổn định vì backlog tăng liên tục, không nên dùng công thức như dự báo steady-state; hãy đo trực tiếp độ dốc backlog và age.

## 4. Chọn tín hiệu kích hoạt admission control và load shedding

Một chính sách chỉ dựa trên CPU có thể phát hiện quá muộn hoặc bỏ sót bottleneck khác. Ví dụ database connection pool có thể đầy trong khi CPU service vẫn thấp. Hãy chọn tín hiệu gắn với tài nguyên hoặc SLO đang bị đe dọa.

| Tín hiệu | Điều nó cho biết | Lưu ý |
| --- | --- | --- |
| In-flight request/concurrency | Số công việc đang giữ tài nguyên | Cần giới hạn theo endpoint hoặc dependency khi chi phí khác nhau. |
| Queue depth và oldest age | Lượng công việc chờ và thời gian chờ | Depth thấp vẫn có thể có một message bị kẹt lâu. |
| Thread pool active/queue/rejection | Mức bão hòa executor | Không chỉ tăng thread nếu downstream đã bão hòa. |
| Connection pool wait/pending | Áp lực lên database/cache pool | Có thể là tín hiệu sớm hơn CPU. |
| Dependency latency/error/quota | Khả năng downstream đáp ứng | Nên tách theo dependency và operation. |
| CPU throttling/run queue | Thiếu compute hoặc quota | CPU utilization thấp không loại trừ throttling ở container. |
| Memory/GC/heap pressure | Rủi ro pause hoặc OOM | Queue không giới hạn có thể làm memory tăng dần. |
| Disk/network saturation | I/O trở thành bottleneck | Theo dõi cả latency và throughput. |
| SLO/error budget burn | Tác động tới người dùng | Dùng cùng business boundary và measurement window đã thống nhất. |

### 4.1 Ngưỡng kết hợp và hysteresis

Một tín hiệu đơn lẻ có thể dao động. Dùng nhiều tín hiệu hoặc cửa sổ thời gian để giảm việc bật/tắt admission liên tục. Ví dụ, bắt đầu giảm admission khi queue age và pool wait cùng vượt ngưỡng trong một khoảng ngắn; chỉ khôi phục dần khi cả hai giảm dưới ngưỡng thấp hơn trong một stability window.

Hysteresis tạo hai ngưỡng khác nhau: ngưỡng kích hoạt bảo vệ và ngưỡng cho phép trở lại. Điều này giảm oscillation khi tải dao động quanh một điểm.

### 4.2 Phản ứng phải đủ nhanh

Nếu metric chỉ cập nhật mỗi phút nhưng queue có thể đầy trong vài giây, controller phản ứng quá chậm. Cần đánh giá sampling interval, propagation delay, control loop latency và thời gian áp dụng policy. Có thể cần admission limit cục bộ tức thời kết hợp autoscaling hoặc controller chậm hơn.

## 5. Thiết kế admission control

Admission control quyết định công việc mới có được phép vào hệ thống hay không. Quyết định cần được thực hiện trước khi công việc chiếm nhiều tài nguyên không thể thu hồi.

### 5.1 Giới hạn concurrency

Giới hạn concurrency hữu ích khi mỗi request giữ thread, connection hoặc memory trong thời gian xử lý. Ví dụ chỉ cho tối đa 300 request đồng thời vào một dependency path. Khi đạt giới hạn, request mới bị từ chối hoặc chờ trong một queue rất nhỏ, có giới hạn thời gian.

Ưu điểm:

- Giới hạn trực tiếp số công việc đang chiếm tài nguyên.
- Dễ liên hệ với pool/thread capacity.
- Có thể tách limit theo endpoint, tenant hoặc dependency.

Rủi ro:

- Một request dài có thể giữ slot lâu và giảm throughput.
- Limit toàn cục có thể làm một tenant chiếm hết slot.
- Đặt quá thấp làm giảm utilization và tạo rejection không cần thiết.
- Đặt quá cao có thể chỉ chuyển bottleneck sang database.

### 5.2 Token bucket và rate limit

Token bucket cho phép tốc độ trung bình được giới hạn nhưng vẫn hấp thụ burst ngắn. Bucket có capacity \(C\), refill rate \(r\) token/giây; mỗi request cần token theo chi phí của nó. Nếu không có token, request bị từ chối hoặc chờ theo policy.

Với operation có chi phí khác nhau, có thể tính token theo weight thay vì mỗi request một token. Ví dụ đọc cache có cost 1, truy vấn báo cáo lớn cost 10. Weight cần được hiệu chỉnh bằng đo đạc; nếu không, limit có thể bất công hoặc không phản ánh tài nguyên.

Token bucket không tự bảo vệ dependency nếu mọi request được token ở gateway nhưng sau đó fan-out nhiều call. Có thể cần limit ở service/dependency boundary nữa.

### 5.3 Queue hữu hạn và thời hạn chờ

Nếu cần chờ thay vì từ chối ngay, queue phải có giới hạn:

- Maximum depth.
- Maximum queue age hoặc wait deadline.
- Maximum memory/bytes, không chỉ số message.
- Chính sách ưu tiên và fairness.
- Hành vi khi đầy: reject, shed low-priority work hoặc chuyển sang durable queue nếu phù hợp.

Queue bền vững không có nghĩa có thể nhận vô hạn. Disk, retention, quota và thời gian xử lý downstream vẫn hữu hạn. Một queue dài có thể biến overload thành độ trễ nghiệp vụ không chấp nhận được.

### 5.4 Admission theo deadline

Nếu deadline còn lại của request ngắn hơn thời gian chờ/ xử lý tối thiểu dự kiến, nhận request có thể lãng phí tài nguyên mà vẫn timeout. Admission controller có thể từ chối sớm khi không thể hoàn tất trong deadline, nhưng dự báo phải có cơ sở và không được loại bỏ công việc quan trọng chỉ vì một ước lượng nhiễu.

Truyền deadline end-to-end tới dependency, queue và worker. Không đặt timeout độc lập dài hơn deadline tổng.

## 6. Thiết kế load shedding có ưu tiên

Khi đã vượt năng lực, không phải mọi công việc đều có mức quan trọng như nhau. Load shedding có thể giảm hoặc loại bỏ công việc ít quan trọng trước để giữ critical journey.

### 6.1 Phân lớp công việc

Một phân loại minh họa:

| Lớp | Ví dụ | Chính sách khi overload |
| --- | --- | --- |
| Critical | Xác nhận thanh toán, cập nhật trạng thái đơn hàng, quyền truy cập | Giữ capacity dành riêng; chỉ từ chối theo điều kiện an toàn nghiêm ngặt. |
| Important | Tra cứu đơn hàng, cập nhật hồ sơ quan trọng | Giới hạn rate/concurrency; ưu tiên sau critical. |
| Deferrable | Email, analytics, báo cáo nền | Queue hữu hạn, trì hoãn hoặc giảm tốc. |
| Optional | Recommendation, preview, enrichment không thiết yếu | Tắt hoặc trả fallback khi overload. |

Phân lớp cần được thống nhất với business owner. Không suy luận rằng một endpoint ít traffic thì ít quan trọng; một thao tác hiếm có thể rất quan trọng.

### 6.2 Capacity reservation và bulkhead

Có thể dành một phần concurrency/connection cho critical workload để background job hoặc tenant lớn không chiếm toàn bộ capacity. Bulkhead tách pool, queue hoặc quota theo class of service/dependency.

Reservation quá lớn làm capacity nhàn rỗi và giảm utilization; quá nhỏ không bảo vệ được luồng quan trọng. Cần đo peak demand từng lớp và chạy test khi một lớp tăng đột biến.

### 6.3 Fairness giữa tenant

Một tenant có thể tạo tải lớn và chiếm toàn bộ capacity. Rate limit per-tenant, weighted fair queueing hoặc quota có thể ngăn noisy neighbor. Cần kiểm tra:

- Tenant lớn không chiếm toàn bộ worker/connection.
- Tenant nhỏ vẫn có tiến độ tối thiểu.
- Một tenant bị limit không ảnh hưởng dữ liệu tenant khác.
- Quota và burst allowance được áp dụng nhất quán qua nhiều instance.
- Khi một tenant vượt quota, response cho tenant đó rõ ràng và không làm retry storm toàn hệ thống.

## 7. Response contract khi từ chối

Từ chối có kiểm soát cần response dễ hiểu để caller không retry sai cách.

### 7.1 Chọn mã trạng thái và semantics

Trong HTTP, có thể dùng:

- `429 Too Many Requests` khi caller/tenant vượt rate limit hoặc quota.
- `503 Service Unavailable` khi service tạm thời không thể nhận thêm công việc do capacity/dependency hoặc maintenance.

Chọn mã theo contract và phân biệt nguyên nhân. Không trả `200` với body báo thất bại nếu client, monitoring và SLO coi đó là thành công. Cũng không trả `500` chung chung nếu caller có thể điều chỉnh retry theo một trạng thái overload đã biết.

### 7.2 Retry guidance

Nếu có thể thử lại sau, cung cấp `Retry-After` hoặc retry guidance tương đương. Giá trị cần phản ánh thời gian chờ hợp lý, không phải một con số cố định khiến mọi client retry cùng thời điểm. Client cần exponential backoff và jitter; server không nên khuyến khích retry nhanh hơn khả năng phục hồi.

Nếu request bị từ chối trước khi được nhận, response cần nói rõ rằng operation chưa được chấp nhận theo contract. Nếu request đã được enqueue hoặc commit nhưng response bị mất, đó là trường hợp unknown outcome khác; caller cần tra cứu bằng operation ID/idempotency key trước khi gửi lại.

### 7.3 Idempotency và side effect

Đối với thao tác ghi, admission decision nên xảy ra trước side effect nếu định trả lời “chưa nhận”. Nếu hệ thống đã commit hoặc đã phát side effect rồi mới phát hiện overload, không thể đơn giản trả `429` và giả định caller sẽ gửi lại an toàn.

Hãy:

- Giữ idempotency key ổn định qua retry.
- Lưu operation ID khi đã nhận durable work.
- Trả trạng thái có thể tra cứu nếu kết quả chưa rõ.
- Không tạo charge, order hoặc event trước khi admission được xác nhận.
- Dùng outbox/inbox hoặc deduplication khi side effect bất đồng bộ.

## 8. Backpressure và phối hợp với upstream

Nếu upstream có khả năng giảm tốc, backpressure thường tốt hơn việc để queue tăng rồi từ chối muộn. Ví dụ consumer có thể giảm request demand, broker producer có thể chờ quota hoặc stream processor có thể điều chỉnh tốc độ phát.

Backpressure hiệu quả cần truyền qua toàn chuỗi. Nếu service A báo chậm cho B nhưng B vẫn nhận request từ client và xếp queue không giới hạn, overload chỉ chuyển sang B.

Kiểm tra:

- Upstream có thực sự giảm arrival rate khi nhận tín hiệu không?
- Tín hiệu có bị mất qua proxy, gateway hoặc retry layer không?
- Backpressure có gây deadlock hoặc starvation không?
- Queue giữa các tầng có bounded không?
- Khi downstream phục hồi, upstream có tăng tốc quá nhanh và tạo burst không?

Không phải caller nào cũng hỗ trợ backpressure. Với client bên ngoài hoặc mobile app, controlled rejection và retry guidance có thể là cơ chế phù hợp hơn.

## 9. Graceful degradation và bảo vệ critical path

Khi overload, hệ thống có thể tắt hoặc giảm chất lượng chức năng không thiết yếu để giữ luồng chính.

Ví dụ:

- Tạm ngừng recommendation và analytics đồng bộ.
- Trả cache/stale data trong giới hạn freshness được phép.
- Giảm tần suất refresh dashboard.
- Trì hoãn email/notification vào queue bền vững.
- Dùng response đơn giản hơn thay vì gọi nhiều dependency.
- Giới hạn báo cáo lớn hoặc export theo quota.

Graceful degradation phải có contract rõ. Không trả stale data cho thao tác yêu cầu trạng thái chính xác như số dư hoặc quyền truy cập nếu nghiệp vụ không cho phép. Không bỏ side effect bắt buộc mà không ghi nhận trạng thái pending và có cơ chế hoàn tất sau.

## 10. Autoscaling không thay thế controlled rejection

Autoscaling có thể tăng capacity, nhưng thường có độ trễ: phát hiện, quyết định, provision, startup, warm-up và đăng ký vào load balancer. Overload có thể xảy ra trước khi instance mới sẵn sàng. Nếu dependency là bottleneck, thêm service replica còn có thể làm database hoặc provider quá tải hơn.

Một thiết kế an toàn kết hợp:

- Admission limit cục bộ phản ứng nhanh.
- Bounded queue và backpressure.
- Autoscaling có cooldown và giới hạn.
- Capacity reservation cho critical workload.
- Circuit breaker/bulkhead cho dependency.
- Load shedding khi demand vẫn vượt khả năng an toàn.

Kiểm thử cần bao gồm cold start và thời gian autoscaling, không giả định capacity mới xuất hiện tức thì.

## 11. Thiết kế reliability test cho controlled rejection

### 11.1 Giả thuyết kiểm thử

Ví dụ:

> Khi arrival rate vượt capacity an toàn, service từ chối phần request vượt giới hạn trước khi làm cạn thread/connection/queue; critical workload vẫn đạt SLO, request bị từ chối không tạo side effect, và hệ thống tự trở lại trạng thái bình thường khi demand giảm.

### 11.2 Chuẩn bị baseline

Ghi:

- Workload mix, arrival rate, concurrency và payload.
- Capacity/limit hiện tại theo endpoint, tenant và dependency.
- p50/p95/p99, success/rejection/error rate.
- Thread, connection, queue, memory, CPU và dependency pressure.
- Business transaction ledger và idempotency key.
- SLO của critical và deferrable workload.

Load generator phải có capacity đủ lớn để phát đúng arrival schedule. Theo dõi configured rate và actual rate; nếu generator tự chậm, kết quả overload không hợp lệ.

### 11.3 Ma trận kịch bản

| Kịch bản | Mục đích | Bằng chứng cần thu |
| --- | --- | --- |
| Tăng tải từng nấc | Xác định điểm admission bắt đầu từ chối | Arrival, accepted/rejected, latency, resource pressure. |
| Burst ngắn | Kiểm tra token bucket và burst allowance | Burst size, rejection timing, queue age, recovery. |
| Overload kéo dài | Kiểm tra bounded queue và load shedding | Queue ceiling, memory, p99, rejection ratio. |
| Dependency chậm | Xác minh limit theo dependency | Pool wait, breaker, per-dependency concurrency. |
| Một tenant noisy neighbor | Kiểm tra fairness/quota | Rejection theo tenant và latency tenant khác. |
| Critical + optional workload | Kiểm tra priority/capacity reservation | Critical success, optional rejection/degradation. |
| Autoscaling trễ | Kiểm tra bảo vệ trong lúc capacity mới chưa sẵn sàng | Startup delay, admission behavior, SLO. |
| Caller retry | Kiểm tra retry storm và Retry-After | Retry rate, jitter, physical/logical attempt ratio. |
| Crash sau admission | Kiểm tra accepted work và unknown outcome | Operation ledger, idempotency, queue durability. |
| Demand giảm sau overload | Kiểm tra recovery/hysteresis | Rejection rate, backlog drain, resource normalization. |

### 11.4 Trình tự chạy

1. Chạy baseline ở tải bình thường và xác nhận SLI/SLO.
2. Tăng arrival rate theo từng nấc, giữ mỗi nấc đủ lâu để quan sát queue và resource.
3. Ghi thời điểm admission bắt đầu từ chối và nguyên nhân kích hoạt.
4. Tiếp tục tới mức overload đã định nhưng không vượt guardrail an toàn.
5. Kiểm tra critical workload, tenant fairness và side effect của request bị từ chối.
6. Dừng tăng tải hoặc giảm arrival theo kịch bản.
7. Quan sát queue, retry, resource và rejection controller trở lại trạng thái bình thường.
8. Đối chiếu ledger để xác nhận accepted work hoàn tất và rejected work không bị xử lý ngoài ý muốn.
9. Lặp lại với dependency fault hoặc burst profile nếu giả thuyết yêu cầu.

## 12. Tiêu chí pass/fail

| Tiêu chí | Pass | Fail |
| --- | --- | --- |
| Bounded resource | In-flight, queue, memory và pool không vượt giới hạn đã định | Queue tăng không giới hạn hoặc tài nguyên cạn ngoài guardrail. |
| Controlled rejection | Request vượt capacity bị từ chối sớm theo policy | Request bị giữ lâu rồi timeout hàng loạt hoặc bị từ chối sai nhóm. |
| Critical workload | Critical journey giữ SLO/guardrail đã cam kết | Optional workload chiếm capacity làm critical path thất bại. |
| Response contract | Mã trạng thái và retry guidance đúng semantics | Caller hiểu nhầm request đã được nhận hoặc retry đồng loạt. |
| Correctness | Không mất/duplicate side effect; accepted work có kết quả xác định | Request đã xác nhận bị mất hoặc thao tác bị thực hiện lặp. |
| Fairness | Quota/priority được áp dụng theo chính sách | Một tenant hoặc class chiếm toàn bộ tài nguyên ngoài thiết kế. |
| Recovery | Khi tải giảm, rejection dừng hợp lý và backlog drain | Controller mắc kẹt, oscillate hoặc không phục hồi. |
| Observability | Có metric/log đủ giải thích decision và impact | Không xác định được vì sao request bị từ chối hoặc bao nhiêu work bị ảnh hưởng. |

Tỷ lệ rejection không nhất thiết phải bằng zero trong overload scenario; mục tiêu là từ chối đúng theo policy và giữ phần công việc được nhận hoạt động đúng. Ngược lại, một test có tỷ lệ rejection thấp nhưng latency, memory hoặc queue đã mất kiểm soát vẫn là fail.

## 13. Ví dụ: bảo vệ API đặt hàng khi database quá tải

Giả sử API đặt hàng nhận traffic bình thường 400 RPS. Mỗi request tạo một transaction database và một outbox event. Capacity an toàn đã đo cho workload mix này là khoảng 600 RPS với p99 dưới 300 ms. Trong campaign, arrival tăng lên 1.000 RPS.

Nếu API tiếp tục nhận mọi request:

- Connection pool nhanh chóng đầy.
- Request chờ connection và giữ thread.
- Client timeout rồi retry.
- QPS và lock contention tăng thêm.
- Queue/outbox backlog tích tụ.
- Các thao tác đọc trạng thái đơn hàng cũng bị ảnh hưởng.

Một chính sách có thể:

1. Giới hạn concurrency ghi theo capacity database.
2. Dành một phần connection cho truy vấn critical/read path.
3. Từ chối request mới vượt giới hạn bằng `503` hoặc `429` theo contract.
4. Trả retry guidance có jitter phù hợp.
5. Chỉ trả accepted khi transaction/outbox đã được lưu bền vững.
6. Dùng idempotency key để client retry không tạo order trùng.
7. Giữ analytics/export ở mức thấp hoặc trì hoãn.
8. Theo dõi rejection, p99, DB pool wait, outbox age và business success.

Trong test, tạo 1.000 RPS với mix đại diện. Xác minh hệ thống chỉ nhận lượng công việc trong capacity, phần bị từ chối có response rõ, critical path vẫn đạt mục tiêu, không có order trùng và khi traffic giảm về 400 RPS thì rejection rate trở lại bình thường. Cần đối chiếu transaction ledger độc lập, không chỉ dựa vào HTTP status.

## 14. Retry behavior của caller và nguy cơ khuếch đại

Controlled rejection chỉ hiệu quả nếu caller phản ứng đúng. Nếu mọi client nhận `503` rồi retry ngay, hệ thống có thể tạo retry storm và làm overload nặng hơn.

Kiểm tra:

- Caller phân biệt retryable và non-retryable response.
- Retry có giới hạn attempt và tổng deadline.
- Backoff có exponential growth và jitter.
- `Retry-After` được tôn trọng nhưng không tạo đồng loạt một thời điểm nếu nhiều client cùng nhận giá trị.
- Request ghi giữ nguyên idempotency key qua retry.
- Caller có circuit breaker hoặc giảm tốc khi upstream liên tục từ chối.
- Không retry thao tác đã có kết quả unknown trước khi tra cứu trạng thái.

Server và client cần thống nhất contract. Server không thể bảo đảm load shedding nếu upstream bỏ qua response và tiếp tục gửi cùng tốc độ.

## 15. Phục hồi sau khi overload giảm

Sau khi demand trở về mức bình thường, hệ thống cần thoát chế độ shedding có kiểm soát. Nếu mở admission quá nhanh trong khi backlog và dependency chưa hồi phục, một đợt overload thứ hai có thể xuất hiện.

Kiểm tra:

- Queue age/depth có giảm theo tốc độ dự kiến không?
- Retry backlog có tạo burst khi dependency hồi phục không?
- Autoscaling có scale-in quá sớm không?
- Hysteresis có tránh bật/tắt limit liên tục không?
- Capacity reservation có được khôi phục đúng không?
- Cache, connection pool và worker có warm-up ổn định không?
- Rejected request có được caller retry theo policy hay bị mất theo contract?
- SLI/SLO có ổn định qua một stability window không?

Nếu request đã bị từ chối trước admission, server không có nghĩa vụ tự tạo lại công việc trừ khi contract nói rõ. Nếu công việc đã được nhận durable, hệ thống phải theo dõi tới khi hoàn tất hoặc chuyển sang trạng thái có thể đối soát.

## 16. Metric và bằng chứng cần theo dõi

| Nhóm | Metric/bằng chứng | Ý nghĩa |
| --- | --- | --- |
| Admission | Offered, accepted, rejected và deferred rate | Chính sách nhận/từ chối hoạt động thế nào? |
| Rejection reason | Limit, queue full, deadline, dependency hoặc tenant quota | Vì sao request bị từ chối? |
| Latency | p50/p95/p99 của accepted và rejected response | Từ chối có xảy ra sớm không; accepted work có còn đạt SLO? |
| Resource | In-flight, thread, connection, memory, CPU, FD | Tài nguyên có được giữ trong giới hạn không? |
| Queue | Depth, bytes, oldest age, retry, DLQ | Công việc chờ có bị tích tụ hoặc kẹt không? |
| Dependency | QPS, latency, error, quota, breaker state | Load shedding có bảo vệ downstream không? |
| Fairness | Accepted/rejected theo tenant và priority class | Chính sách có gây noisy neighbor/starvation không? |
| Retry | Attempts per logical request, backoff, retry-after compliance | Caller có khuếch đại tải không? |
| Correctness | Operation ID, idempotency result, duplicate/missing | Rejection và retry có làm sai nghiệp vụ không? |
| Recovery | Time to normal admission, backlog drain, SLI stabilization | Hệ thống trở lại bình thường trong bao lâu? |

Metric cần có nhãn theo service, endpoint, tenant tier hoặc class of service ở mức cardinality hợp lý. Tránh dùng raw user ID, request ID hoặc idempotency key làm metric label; các ID chi tiết nên nằm trong log/trace có kiểm soát truy cập.

## 17. Những lỗi thiết kế và kiểm thử thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dựa vào CPU để bật shedding | Bỏ sót pool, queue hoặc dependency bottleneck | Kết hợp tín hiệu theo tài nguyên và SLO. |
| Queue không giới hạn | Memory/disk và message age tăng vô hạn | Đặt bound theo count, bytes và age. |
| Từ chối quá muộn | Request đã giữ nhiều tài nguyên rồi mới bị timeout | Admission trước expensive work. |
| Từ chối mọi request như nhau | Critical path bị ảnh hưởng cùng optional work | Priority, reservation và bulkhead. |
| Limit toàn cục không xét tenant | Noisy neighbor chiếm capacity | Per-tenant quota và fairness. |
| Trả `200` cho request chưa được nhận | Client và SLI hiểu sai trạng thái | Response contract rõ và operation state có thể tra cứu. |
| Retry không jitter | Nhiều client retry đồng thời tạo burst | Backoff, jitter, attempt limit và retry budget. |
| Tăng consumer/replica vô hạn | Downstream bị quá tải nặng hơn | Scale theo bottleneck và guardrail. |
| Chỉ đo rejection rate | Có thể bỏ qua accepted work latency/correctness | Đo cả accepted, rejected, data correctness và recovery. |
| Coi queue depth zero là phục hồi | Message có thể ở DLQ hoặc side effect chưa xong | Đối chiếu end-to-end business completion. |
| Không test lúc demand giảm | Controller có thể mắc kẹt hoặc oscillate | Test recovery, hysteresis và stability window. |

## 18. Checklist trước khi chấp nhận kết quả

- [ ] Capacity an toàn được xác định theo workload mix và dependency.
- [ ] Admission signal gắn với bottleneck và có sampling/response time phù hợp.
- [ ] Concurrency, rate và queue đều có giới hạn rõ.
- [ ] Queue bound xét cả count, bytes và message age khi cần.
- [ ] Critical, important, deferrable và optional work có policy được phê duyệt.
- [ ] Tenant fairness và capacity reservation được kiểm tra.
- [ ] Response contract phân biệt `429`, `503`, accepted và unknown outcome.
- [ ] Retry guidance có backoff, jitter, attempt limit và deadline.
- [ ] Idempotency bảo vệ side effect khi caller retry.
- [ ] Backpressure/auto-scaling không chuyển overload sang dependency khác.
- [ ] Fault/load scenario có guardrail và điều kiện dừng.
- [ ] Accepted work giữ SLI/SLO và business invariant.
- [ ] Rejected work không tạo side effect hoặc bị hiểu nhầm là đã nhận.
- [ ] Khi tải giảm, admission và backlog phục hồi ổn định.
- [ ] Log/metric/trace giải thích được lý do từ chối và kết quả nghiệp vụ.

## Kết luận

Khi demand vượt năng lực an toàn, admission control và load shedding giúp hệ thống từ chối sớm phần công việc không thể phục vụ đúng hạn, giữ tài nguyên cho luồng quan trọng và ngăn overload lan rộng. Chính sách cần dựa trên workload và bottleneck thực tế, có queue/concurrency/rate bound, ưu tiên và fairness, response contract rõ cùng retry/idempotency an toàn. Reliability test phải chứng minh cả hành vi từ chối lẫn phần công việc được nhận: tài nguyên không cạn, critical SLI/SLO được bảo vệ, dữ liệu không mất hoặc lặp và hệ thống trở lại trạng thái ổn định khi tải giảm.
