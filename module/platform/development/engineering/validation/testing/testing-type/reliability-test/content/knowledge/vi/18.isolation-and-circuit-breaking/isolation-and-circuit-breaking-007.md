# Tác động của nhiều instance có trạng thái ngắt mạch khác nhau

Trong một dịch vụ chạy nhiều instance, mỗi instance có thể theo dõi lỗi dependency và điều khiển circuit breaker bằng trạng thái cục bộ. Khi dependency chậm hoặc lỗi, instance A có thể chuyển breaker sang Open trong khi instance B vẫn Closed vì chưa quan sát đủ lỗi, còn instance C đã chuyển Half-Open và bắt đầu gửi probe. Load balancer tiếp tục phân phối request qua các instance này nên cùng một loại request có thể thành công ở nơi này nhưng bị từ chối nhanh ở nơi khác.

Sự khác biệt trạng thái không nhất thiết là lỗi triển khai. Breaker cục bộ phản ánh lịch sử quan sát riêng của từng instance; mỗi instance có thể nhận lượng request, loại request và thời điểm lỗi khác nhau. Tuy nhiên, nếu không hiểu tác động ở cấp toàn hệ thống, nhóm có thể kết luận sai rằng dependency đã phục hồi, tạo retry storm hoặc để một số instance tiếp tục gửi tải vào backend đang suy giảm.

Kiểm thử độ tin cậy cần xác minh hành vi khi nhiều instance có breaker state khác nhau: request được định tuyến ra sao, tải còn lại tập trung ở đâu, half-open probe có đồng bộ không, trạng thái có hội tụ không và caller nhận kết quả nhất quán đến mức nào. Bài học này trình bày mô hình breaker cục bộ và dùng chung, cách đọc trạng thái phân tán, thiết kế routing/retry, kiểm soát probe, đo SLI và xây kịch bản kiểm thử nhiều instance.

## 1. Vì sao trạng thái breaker có thể khác nhau?

Circuit breaker thường theo dõi lỗi trong một cửa sổ thời gian hoặc một số lượng request. Khi vượt ngưỡng, nó ngừng gửi request đến dependency trong một khoảng thời gian. Sau đó, breaker có thể cho một số probe đi qua để xác định dependency đã phục hồi hay chưa.

Nếu breaker được đặt trong từng process, mỗi instance có lịch sử riêng:

- Instance A nhận nhiều request đến dependency và quan sát đủ lỗi để Open.
- Instance B nhận ít request hơn nên chưa đạt ngưỡng.
- Instance C vừa khởi động nên chưa có đủ mẫu.
- Instance D đã hết thời gian Open và đang Half-Open.
- Instance E có traffic khác route hoặc tenant nên không thấy cùng tỷ lệ lỗi.

Do đó, cùng một thời điểm có thể tồn tại nhiều trạng thái. Khi deployment scale-out, restart hoặc load balancing thay đổi, sự khác biệt này càng rõ.

### 1.1. Các nguyên nhân phổ biến

- Request được phân phối không đều giữa các instance.
- Instance có số lượng request hoặc operation mix khác nhau.
- Breaker được khởi động ở thời điểm khác nhau.
- Một số instance mới chưa có đủ mẫu.
- Một số instance có local cache hoặc connection pool riêng.
- Threshold, timeout hoặc breaker configuration không đồng nhất giữa phiên bản.
- Instance bị pause, GC hoặc network delay khiến quan sát đến muộn.
- Load balancer có sticky session hoặc hash routing.
- Breaker state được reset khi process restart.
- Probe Half-Open được phát tại thời điểm khác nhau.

Trạng thái khác nhau cần được đánh giá trong ngữ cảnh cấu hình và lịch sử request. Không nên chỉ nhìn dashboard tổng hợp rồi giả định mọi instance đang cùng Open hoặc Closed.

## 2. Ba trạng thái cơ bản và hành vi của từng instance

| Trạng thái | Hành vi thường gặp | Ý nghĩa vận hành |
|---|---|---|
| Closed | Request được gửi đến dependency; breaker ghi nhận kết quả | Đường gọi đang được cho phép |
| Open | Request bị chặn nhanh hoặc chuyển fallback | Bảo vệ dependency khỏi tiếp tục nhận tải |
| Half-Open | Chỉ một số probe hoặc request giới hạn được gửi | Đánh giá dependency có thể nhận tải lại không |

Một instance có thể chuyển trạng thái độc lập với các instance khác. Ví dụ:

| Instance | State | Request đến dependency | Kết quả có thể thấy |
|---|---|---|---|
| A | Open | Bị chặn tại ứng dụng | Fast failure hoặc fallback |
| B | Closed | Vẫn được gửi | Timeout hoặc success tùy backend |
| C | Half-Open | Chỉ probe giới hạn | Probe success/failure quyết định chuyển state |
| D | Closed, ít mẫu | Vẫn được gửi | Chưa đủ dữ liệu để mở breaker |

Nếu backend đang lỗi, instance B và D có thể tiếp tục làm tăng tải. Nếu backend vừa phục hồi, instance C có thể probe thành công nhưng chưa đủ chứng minh toàn bộ workload có thể trở lại.

## 3. Breaker cục bộ và breaker dùng chung

Có hai cách tổ chức trạng thái thường gặp:

### 3.1. Breaker cục bộ theo instance

Mỗi process có bộ đếm, cửa sổ lỗi, trạng thái Open/Half-Open và timer riêng.

Ưu điểm:

- Không cần dependency điều phối trạng thái breaker.
- Quyết định nhanh, độ trễ thấp.
- Một instance có thể ngắt đường gọi khi nó quan sát lỗi, không cần chờ cập nhật toàn cụm.
- Lỗi của một instance không nhất thiết làm tất cả instance mở breaker.

Giới hạn:

- Các instance có thể phản ứng không đồng thời.
- Một số instance vẫn gửi request khi instance khác đã Open.
- Half-Open probe có thể phát sinh từ nhiều instance cùng lúc.
- Restart làm mất lịch sử cục bộ nếu không có cơ chế lưu state.
- Dashboard tổng hợp có thể che khuất instance đang ở trạng thái khác.

### 3.2. Breaker hoặc admission control dùng chung

Một trạng thái hoặc bộ điều phối dùng chung có thể cung cấp quyết định nhất quán cho nhiều instance. Cơ chế này có thể là control plane, shared store hoặc gateway quản lý request.

Ưu điểm:

- Có thể giới hạn tổng số request hoặc probe trên toàn cụm.
- Các instance nhận cùng một quyết định trong phạm vi state được đồng bộ.
- Có thể điều phối mở lại tải theo tỷ lệ toàn hệ thống.

Giới hạn:

- Shared state trở thành dependency mới.
- Cập nhật state có thể trễ hoặc mất kết nối.
- Cần xử lý race condition và ownership của probe.
- Control plane lỗi có thể làm breaker state không xác định.
- Độ trễ và chi phí điều phối tăng.

Không có lựa chọn duy nhất phù hợp cho mọi hệ thống. Breaker cục bộ có thể kết hợp với global rate limit hoặc quota để giới hạn tổng tải. Điều quan trọng là xác định rõ quyết định nào ở cấp instance và quyết định nào ở cấp toàn cụm.

## 4. Vì sao trạng thái không đồng nhất ảnh hưởng đến caller?

Giả sử một API có 6 instance. Hai instance Open, ba instance Closed và một instance Half-Open. Load balancer phân phối request theo round-robin.

Caller có thể thấy:

- Request đầu tiên được gửi đến instance Open và nhận fast failure.
- Request tiếp theo đến instance Closed và chờ timeout.
- Request thứ ba đến instance Half-Open và có thể thành công.
- Retry lại được gửi đến instance khác với state khác.

Vì vậy, cùng một operation logic có thể nhận các kết quả khác nhau theo từng attempt. Nếu caller retry không có idempotency hoặc không tôn trọng retry budget, một thao tác có side effect có thể bị thực hiện nhiều lần.

### 4.1. Error rate tổng có thể che khuất vấn đề

Nếu instance Open trả 503 nhanh còn instance Closed timeout chậm, metric tổng có thể gộp hai loại lỗi khác nhau. Cần tách:

- Circuit-open rejection.
- Dependency timeout.
- Dependency 5xx/connection error.
- Half-open probe failure.
- Fallback success hoặc fallback failure.
- Caller cancellation và retry.

Phân biệt nguồn lỗi giúp biết breaker đang bảo vệ hệ thống hay chính sách breaker đang gây ra lỗi không cần thiết.

### 4.2. Độ trễ cũng không đồng nhất

Open thường trả lỗi nhanh, Closed có thể chờ timeout, Half-Open có thể bị giới hạn concurrency. p50 có thể đẹp hơn khi nhiều request bị từ chối nhanh, trong khi success rate và trải nghiệm caller xấu đi. Luôn đọc latency cùng tỷ lệ thành công và offered load.

## 5. Tải còn lại có thể tập trung vào instance Closed

Khi một số instance Open, load balancer thường tiếp tục gửi traffic đến các instance còn nhận request. Nếu các instance Closed trở thành phần nhỏ của fleet, tải trên mỗi instance còn lại có thể tăng mạnh.

Ví dụ, 10 instance ban đầu chia đều 1.000 request/giây. Nếu 7 instance Open nhưng load balancer vẫn gửi toàn bộ traffic đến 3 instance Closed, mỗi instance còn lại có thể nhận khoảng 333 request/giây thay vì 100. Nếu dependency vẫn suy giảm, ba instance này có thể nhanh chóng Open hoặc bị quá tải tài nguyên.

### 5.1. Circuit breaker không tự phân phối lại capacity

Breaker chặn lời gọi đến dependency ở một đường cụ thể. Nó không tự bảo đảm load balancer biết instance nào còn capacity, không tự giới hạn request đến các instance Closed và không tự phân bổ quota cho từng dependency.

Có thể cần kết hợp:

- Concurrency limit theo instance.
- Global rate limit hoặc token bucket.
- Load shedding ở gateway.
- Bulkhead theo dependency.
- Load balancing có nhận biết readiness/capacity.
- Retry budget và backoff.

### 5.2. Tránh dồn tải sang một số ít instance

Theo dõi request rate, in-flight request và dependency call rate theo instance. Nếu một nhóm instance nhận phần lớn traffic, kiểm tra routing, sticky session, health state và capacity. Không chỉ dựa vào số replica đang chạy.

## 6. Half-Open và nguy cơ probe herd

Khi thời gian Open kết thúc, nhiều instance có thể chuyển sang Half-Open gần như cùng lúc. Nếu mỗi instance gửi probe riêng mà không có giới hạn toàn cụm, backend vừa phục hồi có thể nhận một burst probe hoặc request thật.

Các cách giảm rủi ro:

- Randomize thời điểm chuyển Half-Open trong một khoảng có giới hạn.
- Giới hạn probe concurrency theo instance.
- Dùng global probe budget nếu cần giới hạn tổng.
- Chỉ probe operation nhẹ, đại diện và an toàn.
- Tăng dần tỷ lệ request sau probe thành công.
- Đặt thời gian ổn định trước khi mở rộng tải.

Probe cần đủ đại diện để kiểm tra dependency nhưng không được gây side effect ngoài dự kiến. Với đường ghi, dùng dữ liệu kiểm thử và idempotency key riêng.

### 6.1. Một probe thành công chưa đủ

Một request nhẹ có thể thành công trong khi dependency chưa chịu được tải thực. Half-Open nên kiểm tra một số mẫu có giới hạn hoặc kết hợp tín hiệu latency, error và saturation. Khi chuyển Closed, vẫn cần theo dõi vì tải tăng có thể làm lỗi quay lại.

### 6.2. Probe thất bại và thời gian Open

Nếu probe thất bại, breaker thường trở lại Open hoặc kéo dài thời gian chờ. Có thể dùng backoff tăng dần để tránh probe lặp quá dày. Nhưng thời gian chờ quá dài cũng làm service từ chối traffic dù dependency đã phục hồi. Cần đo trade-off và đặt ngưỡng phù hợp.

## 7. Hội tụ trạng thái và điều kiện mở lại tải

Không nhất thiết phải đồng bộ mọi breaker state thành một giá trị tức thời. Cần xác định hệ thống chấp nhận trạng thái khác nhau trong bao lâu và bằng chứng nào cho phép mở rộng traffic.

Một quy trình có thể:

1. Dependency health và latency đạt gate.
2. Một số instance được phép Half-Open với probe budget nhỏ.
3. Theo dõi probe success và saturation.
4. Cho phép một tỷ lệ instance chuyển Closed.
5. Tăng traffic theo bước và giữ cửa sổ quan sát.
6. Nếu error/latency tăng, dừng hoặc quay lại trạng thái bảo vệ.
7. Chỉ xác nhận recovery khi SLI và dependency metrics ổn định.

Hội tụ ở đây là hội tụ về hành vi an toàn của toàn hệ thống, không nhất thiết là mọi timer và counter có giá trị giống nhau. Instance mới có ít mẫu có thể vẫn khác state nhưng phải tuân theo global admission limit.

## 8. Routing, sticky session và trạng thái breaker

Routing quyết định caller gặp breaker state nào:

- Round-robin có thể luân phiên giữa Open và Closed.
- Least-connections có thể dồn request vào một nhóm nhỏ.
- Sticky session giữ caller trên một instance nên lỗi có thể kéo dài theo session.
- Consistent hashing có thể giữ tenant hoặc key trên một instance.
- Locality routing có thể khiến một zone quan sát lỗi khác zone.

Kiểm thử cần mô phỏng đúng chiến lược routing đang triển khai.

### 8.1. Sticky routing

Sticky session có thể làm caller liên tục gặp một instance Open dù các instance khác Closed. Điều này có thể làm lỗi kéo dài với một nhóm người dùng. Cần xác minh cơ chế chuyển route khi instance không thể phục vụ, đồng thời tránh làm mất session hoặc trạng thái giao dịch.

### 8.2. Routing theo readiness

Readiness thường phản ánh instance có thể nhận traffic nói chung, nhưng một breaker Open cho một dependency không nhất thiết có nghĩa toàn bộ instance không thể phục vụ. Nếu service có nhiều capability, cần quyết định liệu readiness tổng có nên false hay chỉ route một capability sang fallback.

Không để một dependency tùy chọn làm toàn bộ instance bị loại khỏi load balancer nếu degraded mode vẫn đáp ứng hợp đồng. Ngược lại, không giữ instance ready cho một capability critical khi breaker Open khiến mọi request capability đó thất bại.

## 9. Phạm vi breaker theo dependency và operation

Một instance có thể gọi nhiều dependency và nhiều operation. Nếu dùng một breaker chung cho tất cả, lỗi ở một dependency có thể chặn cả những đường gọi không liên quan.

Nên cân nhắc phạm vi:

- Dependency endpoint hoặc cluster.
- Operation type: read, write, query hoặc publish.
- Tenant hoặc traffic class khi có isolation requirement.
- Region/zone nếu failure domain tách biệt.
- Credential hoặc connection pool riêng.

Breaker quá rộng tạo collateral failure; breaker quá nhỏ có thể có ít mẫu và dao động. Ghi rõ key của breaker và cách cấu hình được version hóa.

### 9.1. Không trộn lỗi caller với lỗi dependency

Request invalid hoặc caller bị giới hạn không nhất thiết là dấu hiệu dependency lỗi. Timeout do caller cancellation cũng cần được phân loại. Nếu mọi lỗi đều tăng breaker counter, một client xấu có thể làm breaker mở dù backend khỏe.

### 9.2. Error classification

Định nghĩa rõ loại lỗi tính vào breaker:

| Kết quả | Cách xử lý thường cần xem xét |
|---|---|
| Connection refused | Thường phản ánh dependency/network failure |
| Timeout khi dependency xử lý | Có thể tính là failure, cần phân biệt caller deadline |
| HTTP 5xx từ dependency | Thường là failure theo policy |
| HTTP 429 | Có thể cần backoff/rate-limit handling riêng |
| HTTP 4xx do input | Không nên tự động tính là dependency failure |
| Caller cancellation | Không mặc định tính là dependency failure |
| Circuit-open rejection | Không phải một request mới đến dependency |
| Fallback success | Không đồng nghĩa dependency thành công |

Phân loại phải phù hợp semantics của từng dependency. Ví dụ, một 404 có thể là kết quả hợp lệ ở API tìm kiếm nhưng là lỗi cấu hình ở endpoint bắt buộc.

## 10. Retry qua nhiều instance

Caller retry có thể đến instance khác với breaker state khác. Điều này tạo ra các trường hợp:

- Attempt đầu bị Open rejection, attempt sau đến Closed và timeout.
- Attempt đầu timeout ở Closed, attempt sau được gửi đến Half-Open.
- Nhiều lớp retry cùng tạo thêm attempt.
- Sticky session khiến tất cả retry quay lại instance Open.
- Retry làm tải tăng trên những instance còn Closed.

Chính sách retry nên:

- Dùng deadline tổng thể.
- Có exponential backoff và jitter.
- Đặt retry budget theo operation hoặc dependency.
- Không retry circuit-open rejection quá dày.
- Tôn trọng Retry-After hoặc retry hint nếu có.
- Giữ idempotency key cho thao tác có side effect.
- Tránh retry chồng lớp ở client, SDK, proxy và service.

### 10.1. Circuit-open response

Response khi breaker Open nên có semantics rõ cho caller: lỗi tạm thời, fallback, retry-after hoặc mã lỗi domain phù hợp. Không để caller hiểu fast failure là lỗi vĩnh viễn hoặc retry ngay lập tức.

### 10.2. Retry không được đổi operation identity

Nếu caller gửi cùng thao tác qua nhiều instance, idempotency key hoặc operation ID phải được giữ nguyên. Nếu mỗi attempt tạo ID mới, một request logic có thể biến thành nhiều side effect.

## 11. Local breaker state sau process restart

Breaker cục bộ thường mất counter và timer khi process restart, trừ khi state được lưu bền vững hoặc chia sẻ. Một instance mới có thể bắt đầu Closed dù các instance còn lại đang Open.

Điều này có thể tạo burst trở lại dependency vừa lỗi. Các lựa chọn:

- Khởi động breaker ở trạng thái bảo vệ trong một thời gian ngắn.
- Dùng global rate limit hoặc admission control trong startup.
- Warm-up bằng probe giới hạn trước khi nhận toàn bộ traffic.
- Khôi phục state từ shared control plane nếu semantics phù hợp.
- Chấp nhận local reset nhưng giới hạn concurrency và theo dõi chặt.

Không nên lưu breaker state lâu dài một cách máy móc. Trạng thái cũ có thể khiến instance mới Open dù dependency đã phục hồi. Nếu persist, cần timestamp, version, expiry và quy tắc reconcile với health hiện tại.

## 12. Cấu hình breaker không đồng nhất giữa phiên bản

Trong rolling deployment, instance cũ và mới có thể dùng threshold, window, timeout hoặc half-open policy khác nhau. Khi đó, trạng thái khác nhau không chỉ do lịch sử request mà còn do cấu hình.

Kiểm tra:

- Configuration version theo instance.
- Threshold và sliding window.
- Minimum request volume.
- Open duration và backoff.
- Half-open permitted calls.
- Timeout và error classification.
- Fallback policy.
- Metric name và label.

Một rollout có thể làm một phần instance mở breaker sớm hơn hoặc muộn hơn. Báo cáo cần gắn version vào metric để phân biệt tác động do code/config với tác động do traffic.

### 12.1. Thay đổi threshold khi breaker đang hoạt động

Khi threshold đổi, state hiện tại được giữ hay reset? Counter có được tính lại theo window mới không? Cần xác định semantics của thư viện hoặc implementation và kiểm thử trong rolling update.

## 13. Circuit breaker và bulkhead

Breaker quyết định có cho phép lời gọi đến dependency hay không. Bulkhead giới hạn tài nguyên mà một dependency hoặc operation có thể chiếm. Hai cơ chế bổ trợ nhau:

- Breaker giảm lời gọi khi dependency có dấu hiệu lỗi.
- Bulkhead ngăn lời gọi chậm chiếm toàn bộ thread, connection hoặc worker.
- Concurrency limit bảo vệ instance và dependency khỏi quá nhiều in-flight request.
- Queue limit và admission control ngăn backlog tăng vô hạn.

Nếu breaker Open nhưng các request đã gửi trước đó vẫn treo, bulkhead và timeout vẫn cần hoạt động. Breaker không hủy tự động mọi call đang in-flight.

## 14. Fallback và degraded mode khi breaker mở

Khi breaker Open, service có thể:

- Trả lỗi tạm thời.
- Dùng cache stale trong giới hạn được phê duyệt.
- Trả dữ liệu một phần.
- Đưa thao tác vào queue bền vững.
- Chuyển sang dependency dự phòng.
- Hoãn chức năng best-effort.

Fallback phải giữ business invariant. Không dùng cache stale cho thao tác nhạy cảm nếu dữ liệu cũ có thể tạo side effect sai. Không trả thành công cho thao tác ghi nếu chưa có durable acknowledgement.

### 14.1. Đo fallback riêng

Theo dõi fallback attempted, fallback success và fallback failure riêng với dependency success. Nếu fallback thành công, user-facing SLI có thể được giữ nhưng dependency vẫn đang lỗi. Cần báo cáo cả hai.

### 14.2. Fallback cũng có thể quá tải

Nếu tất cả instance cùng chuyển sang fallback, cache hoặc secondary dependency có thể chịu tải tăng. Kiểm thử fallback capacity và giới hạn concurrency, không giả định fallback luôn rẻ.

## 15. Quan sát breaker state ở cấp instance và toàn cụm

Metrics nên cho biết state phân bố ra sao:

- Số instance theo Closed/Open/Half-Open.
- Thời gian mỗi instance ở từng state.
- Request count và failure count theo breaker key.
- Open transition và half-open probe result.
- Circuit-open rejection rate.
- Dependency request rate từ các instance Closed/Half-Open.
- In-flight call và timeout.
- Fallback rate và kết quả.
- Config version và instance version.

### 15.1. Tổng hợp không được che khuất phân bố

Một gauge tổng có thể báo 50% instance Open nhưng không cho biết 50% còn lại nhận toàn bộ traffic. Cần dashboard hoặc truy vấn có thể nhóm theo instance, zone, version và dependency. Đồng thời theo dõi số instance mới chưa có đủ mẫu.

### 15.2. Cardinality

Không gắn request ID hoặc key không giới hạn vào metric label. Instance ID, dependency và breaker name thường đủ cho metric; chi tiết operation để trong trace/log có kiểm soát.

### 15.3. Đồng bộ thời gian

Để hiểu state transition, cần timestamp đồng bộ và event ID. Ghi thời điểm breaker chuyển Open/Half-Open/Closed cùng nguyên nhân và sample window.

## 16. Thiết kế kịch bản kiểm thử nhiều instance

Một test nên có số instance, routing policy, workload, dependency fault và breaker config được cố định.

| Kịch bản | Cách tạo | Điều cần xác minh |
|---|---|---|
| Một instance Open | Làm lỗi chỉ traffic đi qua instance A | Routing và tải trên instance khác |
| Trạng thái lệch | A Open, B Closed, C Half-Open | Caller outcome và dependency load |
| Traffic không đều | Sticky session hoặc hash routing | Instance nào nhận request và có bị cô lập quá lâu |
| Instance mới restart | Reset local breaker state | Startup không tạo burst trở lại |
| Half-Open đồng thời | Cho nhiều breaker hết Open duration cùng lúc | Probe budget không tạo herd |
| Rolling config update | Threshold khác nhau giữa phiên bản | State và error rate theo config version |
| Dependency phục hồi chập chờn | Success/failure xen kẽ | Breaker không flap liên tục |
| Retry qua instance khác | Caller retry với load balancing | Retry budget và idempotency giữ đúng |
| Fallback surge | Mở breaker ở phần lớn instance | Fallback dependency không quá tải |
| Một zone suy giảm | Tạo fault ở một zone | Blast radius và routing liên vùng |
| Shared breaker control plane lỗi | Làm shared state unavailable | Fail-safe behavior được xác định |
| Thiếu telemetry một instance | Ngừng metric hoặc event | Dashboard không kết luận sai về toàn cụm |

### 16.1. Giữ workload đại diện

Dùng operation mix và arrival rate gần với workload thực. Nếu test chỉ gửi request đến một instance, không thể đánh giá hành vi của load balancer và trạng thái breaker phân tán.

### 16.2. Cố định và ghi lại routing

Ghi routing algorithm, sticky-session behavior, zone affinity và health state. Nếu routing thay đổi giữa lần chạy, so sánh kết quả breaker state có thể không còn ý nghĩa.

### 16.3. Tạo trạng thái lệch có thể tái lập

Có thể dùng fault proxy hoặc test hook để chỉ làm lỗi request của một nhóm instance. Chờ instance A đạt Open, giữ B Closed bằng cách giới hạn số request hoặc cho B bắt đầu muộn, và đưa C vào Half-Open. Ghi state transition trước khi gửi workload đánh giá.

## 17. Ví dụ: 6 instance gọi cùng một payment dependency

Một API có sáu instance. Dependency thanh toán bắt đầu timeout. Sau một cửa sổ, A và B đã Open, C và D vẫn Closed, E Half-Open và F mới restart nên breaker chưa có đủ mẫu.

### 17.1. Điều có thể xảy ra

- Caller được route đến A/B nhận fast failure.
- Caller đến C/D tiếp tục chờ dependency và có thể timeout.
- E gửi probe giới hạn.
- F gửi một số request đầu tiên sau restart.
- Retry từ caller có thể dồn sang C/D/F.
- Khi E probe thành công, không có nghĩa C/D/F đã có đủ capacity để nhận toàn bộ tải.

### 17.2. Cách bảo vệ

1. Giới hạn tổng concurrency gọi payment dependency.
2. Đặt retry budget và jitter ở caller.
3. Giữ idempotency key qua các attempt.
4. Hạn chế probe Half-Open trên toàn cụm.
5. Theo dõi state theo instance và tổng dependency QPS.
6. Tăng traffic từng bước khi dependency phục hồi.
7. Giữ fallback trong giới hạn và không xác nhận payment thành công nếu chưa có kết quả bền vững.

### 17.3. Tiêu chí đạt

- Breaker state khác nhau được quan sát và giải thích được.
- Tải không dồn quá giới hạn lên instance Closed.
- Half-Open probe nằm trong budget.
- Retry không tạo payment trùng.
- Fallback không làm mất business invariant.
- Khi dependency ổn định, service hội tụ về khả năng phục vụ theo SLO.

## 18. Đo ảnh hưởng đến SLI và khả năng phục hồi

Đánh giá ít nhất:

- Success rate theo operation và theo instance.
- Circuit-open rejection rate.
- Dependency timeout/error rate.
- p95/p99 latency và fast-failure latency.
- Offered load, accepted load và achieved throughput.
- In-flight request và concurrency theo instance.
- Half-open probe success/failure.
- Fallback success/failure.
- Retry attempts trên mỗi operation logic.
- Thời gian từ dependency recovery đến service steady state.
- Queue backlog và transaction pending.

Không đánh giá breaker chỉ bằng tỷ lệ request bị chặn. Breaker có thể chặn nhiều request nhưng bảo vệ dependency hiệu quả; hoặc mở quá sớm và làm giảm availability dù backend khỏe. Cần đọc đồng thời dependency health, caller SLI và resource pressure.

## 19. Tiêu chí đạt

Một bài kiểm thử nhiều instance có thể đặt các tiêu chí:

- State của từng instance được quan sát và gắn với config version.
- Nguyên nhân state divergence được giải thích bằng traffic, thời gian hoặc cấu hình.
- Request đến instance Open được xử lý theo contract rõ.
- Tải trên instance Closed/Half-Open không vượt concurrency budget.
- Half-Open probe được giới hạn cả cục bộ và toàn cụm nếu cần.
- Instance mới không tạo burst ngoài quota khi local state reset.
- Retry có deadline, backoff, jitter, budget và idempotency.
- Routing không dồn traffic vượt capacity vào nhóm instance còn Closed.
- Fallback giữ business invariant và có capacity được kiểm tra.
- Breaker không flap liên tục khi dependency phục hồi chập chờn.
- SLI, dependency metrics và recovery duration đạt mục tiêu.
- Telemetry đủ để tái dựng state transition và traffic distribution.

Không bắt buộc mọi breaker state phải giống nhau tại mọi thời điểm. Tiêu chí quan trọng là hành vi toàn hệ thống có giới hạn, có thể dự đoán và bảo vệ dependency trong khi vẫn duy trì capability được cam kết.

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Giả định một instance Open nghĩa toàn cụm Open | Bỏ sót instance vẫn gửi tải | Theo dõi state theo instance |
| Chỉ xem state tổng hợp | Không thấy tải dồn vào nhóm Closed | Đo request/in-flight theo instance |
| Cho mọi instance Half-Open cùng lúc | Probe herd | Jitter và global probe budget |
| Retry circuit-open rejection ngay lập tức | Tăng request không cần thiết | Retry hint, backoff và budget |
| Reset breaker state khi restart mà không admission limit | Dependency nhận burst mới | Startup protection và warm-up probe |
| Một breaker chung cho nhiều dependency | Lỗi một backend chặn đường khác | Phân tách breaker theo dependency/operation |
| Tính mọi 4xx là dependency failure | Breaker mở do input sai | Error classification |
| Coi fallback success là dependency recovery | Che giấu backend vẫn lỗi | Đo fallback và dependency riêng |
| Để load balancer chỉ nhìn process alive | Route đến instance không phục vụ được | Readiness theo capability |
| Không tính config drift giữa phiên bản | State khác nhau khó giải thích | Gắn config version và kiểm thử rollout |
| Không giữ idempotency qua retry | Side effect trùng | Durable operation identity |
| Đóng breaker ngay sau một probe thành công | Tải tăng quá nhanh | Gradual ramp-up và steady-state gate |

## 21. Checklist trước khi kết luận

- [ ] Breaker scope và state ownership được xác định.
- [ ] Local state và shared control state được phân biệt.
- [ ] State transition được quan sát theo instance và config version.
- [ ] Routing policy, sticky session và zone affinity được ghi lại.
- [ ] Dependency request rate và in-flight load theo instance được đo.
- [ ] Half-Open probe có giới hạn, jitter và kết quả được xác minh.
- [ ] Instance mới/restart được kiểm tra với breaker state reset.
- [ ] Error classification phân biệt dependency failure, caller error và circuit rejection.
- [ ] Retry có deadline, backoff, jitter, budget và idempotency.
- [ ] Fallback có capacity và giữ invariant.
- [ ] Dependency recovery không tạo probe/retry herd.
- [ ] Breaker state divergence không làm mất capability quan trọng ngoài policy.
- [ ] SLI và dependency health được đánh giá cùng nhau.
- [ ] Có kịch bản một instance Open, state lệch, restart, rollout và zone failure.
- [ ] Evidence đủ tái dựng state, routing, request và recovery timeline.

Trong một fleet nhiều instance, breaker state khác nhau là hệ quả tự nhiên của lịch sử quan sát cục bộ, routing và thời điểm khởi động. Điều cần kiểm chứng là sự khác biệt đó không làm tải dồn mất kiểm soát vào instance Closed, không tạo Half-Open probe herd và không khiến retry hoặc fallback phá invariant nghiệp vụ. Quan sát state theo instance, giới hạn tổng concurrency, điều phối mở lại tải và đo SLI cùng dependency health giúp đánh giá đúng hành vi toàn hệ thống. Chỉ khi traffic, breaker state và recovery timeline được liên kết bằng evidence, nhóm mới có thể kết luận cơ chế ngắt mạch bảo vệ dependency mà vẫn duy trì khả năng phục vụ theo hợp đồng.
