# So sánh lỗi, độ trễ, tải và chỉ báo nghiệp vụ giữa hai phiên bản

## 1. Mục tiêu của việc so sánh Stable và Canary

Trong triển khai **Canary**, phiên bản đang phục vụ chính được gọi là **Stable**; phiên bản mới nhận một phần traffic được gọi là **Canary**. Đội vận hành chuyển một tỷ lệ nhỏ request tới Canary, đo chất lượng phục vụ và tác động nghiệp vụ, rồi quyết định giữ nguyên, tăng traffic, dừng phát hành hay quay về Stable.

Mục tiêu của việc so sánh là trả lời một câu hỏi cụ thể: **với loại request và điều kiện tải tương đương, phiên bản mới có phục vụ an toàn và hiệu quả ít nhất như phiên bản đang chạy hay không?**

Không thể kết luận Canary tốt chỉ vì Pod Ready hoặc tỷ lệ lỗi tổng của toàn hệ thống không tăng. Nếu Canary nhận 5% traffic, lỗi của nó có thể bị che khuất trong số liệu tổng. Ngược lại, một đợt tăng lỗi toàn hệ thống có thể do database hoặc dependency dùng chung chứ không phải code Canary. Cần phân tách số liệu theo phiên bản và đặt chúng trong cùng bối cảnh thời gian, loại request, vùng triển khai và tải.

Các nhóm tín hiệu cần so sánh:

| Nhóm | Câu hỏi chính | Ví dụ chỉ báo |
| --- | --- | --- |
| **Lỗi** | Canary có thất bại thường xuyên hơn Stable không? | HTTP 5xx, timeout, exception, retry, lỗi dependency |
| **Độ trễ** | Canary xử lý request chậm hơn không? | p50, p90, p95, p99 latency |
| **Tải** | Hai phiên bản đang nhận loại và lượng request tương đương không? | RPS, concurrency, payload size, queue lag, request theo route |
| **Tài nguyên** | Canary tiêu tốn nhiều tài nguyên hơn để xử lý cùng tải không? | CPU, memory, throttling, restart, connection pool |
| **Nghiệp vụ** | Người dùng có hoàn tất tác vụ đúng và an toàn không? | Tỷ lệ checkout, tạo đơn, thanh toán, giao dịch trùng, hoàn tiền |

Một quyết định phát hành đáng tin cậy cần kết hợp cả năm nhóm. Chỉ số kỹ thuật giúp phát hiện suy giảm sớm; chỉ số nghiệp vụ cho biết hệ thống có còn tạo ra kết quả đúng cho người dùng hay không.

## 2. Thiết kế phép so sánh công bằng

### 2.1. Gắn định danh phiên bản vào telemetry

Mỗi request, metric, log và trace cần cho biết request đi qua phiên bản nào. Nên có các thuộc tính như:

- service và environment.
- release ID, image digest hoặc build ID.
- track: stable hay canary.
- route/API, region/zone và loại client nếu cần phân tích.
- status class, kết quả nghiệp vụ và dependency quan trọng.

Trong Kubernetes, có thể gắn label track và app-version vào Pod, đồng thời thêm annotation release ID và config revision vào Pod template. Ứng dụng hoặc telemetry collector cần đưa các thuộc tính đó vào metric/log/trace. Không dùng tag có độ phân giải quá cao như user ID, order ID hoặc request ID làm label metric Prometheus vì sẽ tạo cardinality lớn; các định danh chi tiết nên nằm trong log/trace có kiểm soát.

Ví dụ label của hai Deployment:

~~~yaml
metadata:
  labels:
    app: orders
    track: canary
    app-version: v2.4.0
  annotations:
    release-id: orders-2.4.0-build-1842
    config-revision: orders-prod-r17
~~~

Stable cần có nhãn tương ứng. Hãy xác nhận metric thực sự có nhãn này bằng cách truy vấn một vài series trước khi mở traffic. Nếu chỉ gắn label trên Pod nhưng collector không chuyển label vào metric, dashboard vẫn có thể không phân biệt được hai nhóm.

### 2.2. So sánh trong cùng cửa sổ thời gian

Không nên so sánh Canary lúc cao điểm với Stable ở một khung giờ ít tải. Hai nhóm cần được quan sát trong các cửa sổ có điều kiện gần nhau:

- Cùng thời gian hoặc cùng chu kỳ tải.
- Cùng region/zone và loại request nếu có thể.
- Cùng tập dependency và cấu hình liên quan.
- Cùng cách tính metric, đơn vị, bộ lọc và thời gian lấy mẫu.
- Cùng khoảng thời gian đủ dài để bao phủ chu kỳ nghiệp vụ quan trọng.

Ví dụ, so sánh checkout của Canary trong 10 phút đầu với checkout của Stable trong 10 phút ngay trước đó có thể sai lệch nếu lưu lượng thay đổi theo giờ. Tốt hơn là quan sát hai nhóm đồng thời, sau đó phân tầng theo route, region, client type hoặc mức tải.

### 2.3. Kiểm tra Canary có nhận mẫu request đại diện

Traffic 5% không có nghĩa Canary nhận đúng 5% của mọi loại request. Bộ định tuyến có thể phân phối theo connection, cookie, session, user, header hoặc hash key. Nếu người dùng có session dài, một nhóm người dùng có thể ở lại Canary trong toàn bộ hành trình.

Kiểm tra:

- Tỷ lệ traffic thực tế theo request và theo user/session.
- Phân bố route, method, payload size, region, client version và loại giao dịch.
- Tỷ lệ request đọc/ghi, request nhẹ/nặng và request có dependency ngoài.
- Tỷ lệ request retry hoặc bị cache.
- Canary có vô tình chỉ nhận request nội bộ hoặc synthetic test không.

Nếu Canary chỉ nhận các request đơn giản trong khi Stable xử lý phần lớn giao dịch phức tạp, latency và error rate của hai nhóm không thể so sánh trực tiếp. Cần phân tầng hoặc điều chỉnh cách định tuyến để tạo nhóm mẫu đại diện.

### 2.4. Dùng cùng định nghĩa và mẫu số

Một metric phải có định nghĩa rõ ràng. Ví dụ error rate có thể là số response 5xx chia tổng request đã xử lý, hoặc số request thất bại chia số request hợp lệ. Hai cách có thể cho kết quả khác nhau.

Trước khi so sánh, chốt:

- Request nào nằm trong mẫu số: health check, bot, retry nội bộ và synthetic test có được tính không?
- Lỗi nào được tính: 4xx do người dùng, 5xx của server, timeout, cancel, lỗi nghiệp vụ?
- Latency bắt đầu/kết thúc ở đâu: gateway, server handler hay toàn bộ hành trình?
- Đơn vị là request, transaction, user hay session?
- Metric được tổng hợp theo trung bình, percentile, tỷ lệ hay tổng số?

Không thay định nghĩa metric giữa Stable và Canary. Khi thay instrumentation, phải ghi nhận thay đổi và xác minh dữ liệu trước khi dùng làm gate tự động.

## 3. So sánh tỷ lệ lỗi

### 3.1. Những lỗi cần theo dõi

Phân loại lỗi giúp xác định Canary có vấn đề ở code, cấu hình hay dependency:

| Loại lỗi | Cần theo dõi | Cách diễn giải |
| --- | --- | --- |
| HTTP 5xx | 500, 502, 503, 504 theo route | Lỗi server, gateway hoặc backend |
| Timeout | Request timeout, deadline exceeded | Có thể do xử lý chậm, dependency hoặc pool cạn |
| Exception | Exception theo loại và stack group | Phát hiện nhánh code mới lỗi |
| Retry | Retry count, retry success/failure | Retry tăng có thể che giấu lỗi gốc và tạo tải phụ |
| Dependency | DB, cache, queue, payment, API ngoài | Phân biệt lỗi ứng dụng với sự cố dùng chung |
| Pod/process | Restart, OOMKilled, crash, probe failure | Phát hiện lỗi khởi động hoặc cạn tài nguyên |
| Lỗi nghiệp vụ | Tạo đơn thất bại, thanh toán bị từ chối ngoài dự kiến | Có thể không xuất hiện dưới dạng HTTP 5xx |

4xx cần được phân tích riêng. Một tỷ lệ 4xx tăng có thể phản ánh request không hợp lệ, thay đổi validation hoặc client không tương thích. Không nên gộp mọi 4xx vào lỗi server, nhưng cũng không được bỏ qua nếu v2 thay đổi contract khiến client hợp lệ bị từ chối.

### 3.2. Tính error rate và chênh lệch

Với một phiên bản:

[
ErrorRate = \frac{FailedRequests}{TotalEligibleRequests} \times 100\%
\]

So sánh hai phiên bản bằng chênh lệch tuyệt đối:

[
\Delta_{pp} = ErrorRate_{canary} - ErrorRate_{stable}
\]

và tỷ lệ tương đối:

[
RelativeChange = \frac{ErrorRate_{canary} - ErrorRate_{stable}}{ErrorRate_{stable}}
\]

Chênh lệch theo điểm phần trăm giúp hiểu mức tăng thực tế. Ví dụ Stable có 0,4% lỗi và Canary có 0,8%: chênh lệch là 0,4 điểm phần trăm, nhưng error rate đã tăng gấp đôi. Cần xem cả hai cách, vì tỷ lệ tương đối có thể rất lớn khi baseline gần 0.

Nếu Stable có 0 lỗi trong mẫu nhỏ, không chia cho 0 để kết luận Canary xấu gấp vô hạn. Hãy xem số request, số lỗi tuyệt đối, khoảng tin cậy và ngưỡng SLO.

### 3.3. Phân biệt lỗi do Canary và lỗi dùng chung

Khi error rate tăng, kiểm tra:

1. Lỗi có tập trung ở nhãn track=canary không?
2. Lỗi có bắt đầu đúng thời điểm mở traffic Canary không?
3. Chỉ route hoặc loại request nào bị ảnh hưởng?
4. Stable có tăng lỗi cùng lúc không?
5. Database, queue, DNS, gateway hoặc dịch vụ ngoài có sự cố không?
6. Canary có tạo tải phụ làm dependency chung quá tải không?

Nếu Stable và Canary cùng tăng lỗi, nguyên nhân có thể nằm ở dependency hoặc hạ tầng dùng chung. Tuy nhiên, Canary vẫn có thể là tác nhân gây quá tải dependency. Cần đối chiếu connection, query, retry và request rate theo track trước khi kết luận.

### 3.4. PromQL minh họa cho error rate

Giả sử ứng dụng xuất metric http_requests_total với label service, track và status:

~~~promql
sum by (track) (
  rate(http_requests_total{service="orders", status=~"5.."}[5m])
)
/
sum by (track) (
  rate(http_requests_total{service="orders"}[5m])
)
~~~

Query trả về tỷ lệ response 5xx theo track trong cửa sổ 5 phút. Điều chỉnh bộ lọc theo metric thực tế; loại health check hoặc traffic nội bộ nếu định nghĩa SLO không tính chúng. Nếu mẫu số bằng 0, kết quả không có ý nghĩa và cần đánh dấu thiếu traffic thay vì xem là 0% lỗi.

## 4. So sánh độ trễ

### 4.1. Không chỉ nhìn latency trung bình

Latency trung bình có thể che khuất một nhóm request rất chậm. Ví dụ phần lớn request mất 50 ms nhưng một số request mất 5 giây; trung bình có thể vẫn trông chấp nhận được trong khi người dùng gặp timeout.

Nên theo dõi:

- **p50:** trải nghiệm của request ở giữa phân bố.
- **p90:** 90% request nhanh hơn mức này.
- **p95:** chỉ báo thường dùng cho latency tail.
- **p99:** phản ánh nhóm request chậm nhất và dễ phát hiện tail latency.
- **Max:** hữu ích để điều tra sự cố, nhưng nhạy với một điểm bất thường.

So sánh cùng percentile, cùng đơn vị và cùng histogram bucket giữa Stable và Canary. Không so p95 của Canary với average của Stable.

### 4.2. Dùng histogram để tính percentile

Với Prometheus histogram, có thể truy vấn p95 theo track:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, track) (
    rate(http_request_duration_seconds_bucket{service="orders"}[5m])
  )
)
~~~

Tương tự, thay 0.95 bằng 0.99 để xem p99. Histogram cần có bucket đủ chi tiết ở vùng latency quan trọng. Nếu tất cả bucket đều quá rộng, percentile ước lượng sẽ thiếu chính xác. Kiểm tra unit: metric duration có thể tính bằng giây, mili giây hoặc một đơn vị khác tùy instrumentation.

Không lấy trung bình p95 của nhiều Pod để tạo p95 toàn nhóm. Cần tổng hợp histogram bucket rồi tính quantile như ví dụ. Quantile là thống kê phi tuyến; percentile của từng nhóm không thể cộng hoặc trung bình một cách tùy tiện.

### 4.3. Tách latency theo từng đoạn

Latency đầu cuối tăng có thể đến từ nhiều nơi:

- Gateway/load balancer queue và TLS handshake.
- Thời gian xử lý trong application handler.
- Database query, lock và connection pool.
- Cache miss hoặc cache cold sau khi Green/Canary khởi động.
- Gọi API ngoài, DNS, retry và circuit breaker.
- Queue hoặc tác vụ xử lý bất đồng bộ.

Trace giúp phân biệt đoạn nào chậm hơn. Nếu chỉ thấy tổng latency, đội vận hành có thể rollback ứng dụng trong khi nguyên nhân thực tế là cache cold hoặc dependency đang quá tải.

### 4.4. Đánh giá latency theo loại request

Tách p95/p99 theo route, method hoặc loại giao dịch. Một endpoint đọc danh mục có thể nhanh, trong khi checkout cần nhiều lần gọi database và payment. Gộp hai loại request có tỷ lệ phân bố khác nhau giữa Stable và Canary có thể tạo kết luận sai.

Kiểm tra thêm timeout budget và deadline end-to-end. Nếu Canary xử lý nội bộ nhanh hơn nhưng gọi dependency chậm hơn, request tổng thể vẫn có thể thất bại.

## 5. So sánh tải và khả năng chịu tải

### 5.1. Request rate và phân phối traffic

Đo request per second (RPS) theo track:

~~~promql
sum by (track) (
  rate(http_requests_total{service="orders"}[5m])
)
~~~

Đối chiếu tỷ lệ traffic thực tế với trọng số đã cấu hình. Nếu đặt Canary 5% nhưng quan sát thấy 12%, kiểm tra thuật toán phân phối, sticky session, retry, route rule và cách tính mẫu số.

RPS không phản ánh toàn bộ độ khó của tải. Hai nhóm cùng nhận 100 request/giây nhưng một nhóm có payload lớn hơn, query nặng hơn hoặc nhiều request ghi hơn thì mức tải không tương đương.

### 5.2. Concurrency, queue và connection

Theo dõi:

- Request đang xử lý đồng thời và thời gian chờ trong server queue.
- Worker concurrency, số thread/goroutine đang hoạt động.
- Queue lag, số message chờ, tốc độ consume và dead-letter.
- Database active connections, pool wait time, transaction và lock.
- Cache operation rate, hit/miss, eviction và connection.
- External API rate limit, retry và thời gian phản hồi.

Nếu Canary có RPS thấp nhưng concurrency hoặc queue lag cao, có thể request mới bị giữ lâu hơn. Nếu cả hai track cùng chậm, kiểm tra dependency dùng chung và tổng tải do hai nhóm tạo ra.

### 5.3. Tài nguyên trên mỗi đơn vị công việc

So sánh CPU, memory, throttling và restart, nhưng nên chuẩn hóa theo request hoặc transaction thành công. Ví dụ:

[
CPUPerRequest = \frac{CPUSeconds}{SuccessfulRequests}
\]

Một phiên bản có CPU cao hơn chưa chắc kém nếu nó hoàn thành nhiều công việc hơn. Ngược lại, CPU thấp có thể do request bị chặn hoặc lỗi sớm. Luôn đọc tài nguyên cùng throughput, latency và kết quả nghiệp vụ.

Các query PromQL minh họa sau giả định telemetry đã gắn track vào container metrics:

~~~promql
sum by (track) (
  rate(container_cpu_usage_seconds_total{namespace="prod", container="orders"}[5m])
)
~~~

~~~promql
sum by (track) (
  container_memory_working_set_bytes{namespace="prod", container="orders"}
)
~~~

Nếu metric container không có nhãn track, cần bổ sung relabeling hoặc join với metadata Pod theo cách phù hợp với hệ thống giám sát. Không giả định mọi Prometheus setup đều có cùng label.

## 6. So sánh chỉ báo nghiệp vụ

### 6.1. Vì sao chỉ số nghiệp vụ quan trọng?

Một phiên bản có thể trả HTTP 200 nhưng vẫn xử lý sai nghiệp vụ. Ví dụ:

- Checkout trả thành công nhưng không tạo đơn.
- Đơn được tạo hai lần do retry hoặc xử lý trùng.
- Thanh toán bị từ chối nhiều hơn do request signature sai.
- Người dùng không thể áp mã giảm giá hoặc không nhận được xác nhận.
- Hệ thống ghi nhận doanh thu sai hoặc tạo hoàn tiền ngoài ý muốn.

Vì vậy, Canary cần được so sánh theo các bước quan trọng trong hành trình người dùng, không chỉ theo HTTP status.

### 6.2. Chọn KPI và mẫu số phù hợp

| Hành trình | Chỉ báo cần so sánh | Mẫu số gợi ý |
| --- | --- | --- |
| Đăng nhập | Login success rate, token issue failure | Số lần đăng nhập hợp lệ được thử |
| Tìm kiếm | Search success, kết quả rỗng bất thường, latency | Số truy vấn tìm kiếm hợp lệ |
| Checkout | Checkout completion rate, validation failure | Số phiên checkout bắt đầu |
| Tạo đơn | Order creation success, duplicate order | Số yêu cầu tạo đơn hợp lệ hoặc idempotency key |
| Thanh toán | Authorization/capture success, timeout, duplicate charge | Số payment attempt hợp lệ |
| Giao hàng | Tỷ lệ tạo shipment, cập nhật trạng thái đúng | Số đơn đủ điều kiện giao |
| Hỗ trợ | Refund, cancellation, ticket phát sinh sau release | Số giao dịch/đơn tương ứng |

Chỉ số phải có định nghĩa thống nhất giữa hai phiên bản. Ví dụ checkout completion có thể tính theo user session, checkout attempt hoặc order; không trộn các mẫu số này.

### 6.3. Đo chuyển đổi theo cohort

Nếu Canary được phân theo user/session, nên giữ cùng một user trong cùng cohort trong suốt hành trình. Nếu request đầu tiên đi vào Stable nhưng bước thanh toán sau đó lại đi vào Canary, việc quy kết kết quả cuối cùng cho một phiên bản sẽ khó chính xác.

Một cách làm là gắn cohort hoặc release assignment vào session, sau đó ghi nhận kết quả cuối hành trình. Cần bảo vệ dữ liệu cá nhân và tránh đưa định danh người dùng vào metric label có cardinality cao; dùng hệ thống phân tích hoặc log/warehouse được kiểm soát cho phân tích cohort.

### 6.4. Theo dõi lỗi nghiệp vụ và side effect

Đặt guardrail cho:

- Giao dịch trùng hoặc số tiền bị tính sai.
- Đơn hàng thiếu bản ghi hoặc trạng thái không hợp lệ.
- Tỷ lệ payment failure và timeout.
- Refund/cancel tăng bất thường.
- Event bị phát hai lần, message vào dead-letter.
- Sai lệch giữa order, payment và ledger.

Một lỗi nghiêm trọng như charge trùng hoặc mất dữ liệu có thể cần dừng Canary ngay cả khi sample size còn nhỏ. Không chờ đủ thời gian thống kê nếu đã có bằng chứng về rủi ro không thể chấp nhận.

### 6.5. Ví dụ metric nghiệp vụ

Giả sử ứng dụng phát các counter orders_created_total và checkout_attempts_total có nhãn track. Có thể tính tỷ lệ tạo đơn trên số checkout attempt:

~~~promql
sum by (track) (
  rate(orders_created_total{service="orders"}[15m])
)
/
sum by (track) (
  rate(checkout_attempts_total{service="orders"}[15m])
)
~~~

Metric minh họa cần được thiết kế cẩn thận: counter orders_created_total có thể tăng ở thời điểm tạo đơn, còn checkout_attempts_total có thể tính theo attempt đã retry. Nếu hai metric không dùng cùng một định nghĩa đơn vị, tỷ lệ này không phải conversion rate chính xác. Với hành trình nhiều bước, phân tích event theo session/transaction trong hệ thống analytics có thể phù hợp hơn một phép chia counter đơn giản.

## 7. Thống kê, sample size và tránh kết luận sai

### 7.1. Canary nhỏ có thể có quá ít mẫu

Nếu dịch vụ chỉ có 20 request mỗi phút, 5% traffic tương đương khoảng một request mỗi phút. Quan sát 5 phút sẽ có quá ít mẫu để đánh giá error rate hoặc p99 đáng tin cậy. Không nên tăng traffic chỉ vì chưa thấy lỗi.

Trước rollout, ước tính:

- RPS tổng và số request Canary nhận trong cửa sổ.
- Số giao dịch nghiệp vụ hoàn tất, không chỉ số request.
- Tần suất sự kiện hiếm như thanh toán, refund hoặc tạo shipment.
- Thời gian cần để một user/session hoàn tất hành trình.
- Chu kỳ tải cao/thấp và các tác vụ định kỳ.

Với sự kiện hiếm, có thể cần traffic cao hơn, thời gian quan sát dài hơn hoặc kiểm thử có kiểm soát riêng. Không tăng traffic production vượt ngưỡng an toàn chỉ để đạt sample size.

### 7.2. Khoảng tin cậy và mức chênh lệch có ý nghĩa

Error rate là tỷ lệ trên một số lượng request. Khi số mẫu nhỏ, khoảng bất định lớn. Ví dụ 1 lỗi trong 20 request tương ứng 5%, nhưng 1 lỗi trong 20.000 request tương ứng 0,005%. Chỉ nhìn số lỗi tuyệt đối hoặc tỷ lệ mà không nhìn sample size đều dễ gây hiểu nhầm.

Với metric tỷ lệ, có thể dùng khoảng tin cậy nhị thức hoặc phương pháp phù hợp với số mẫu nhỏ. Với latency, có thể dùng phân bố histogram, bootstrap hoặc so sánh percentile trên các mẫu đủ lớn. Cần xác định trước mức suy giảm có ý nghĩa thực tế thay vì thay ngưỡng sau khi đã nhìn kết quả.

Không nhất thiết mọi lần phát hành phải chạy kiểm định thống kê phức tạp. Nhưng nhóm vận hành cần biết kết quả hiện tại có đủ dữ liệu để kết luận hay chưa.

### 7.3. Tránh các bẫy phân tích

- **Simpson's paradox:** tỷ lệ request giữa route/region khác nhau có thể khiến số liệu tổng đảo ngược kết luận theo từng nhóm. Hãy phân tầng khi phân bố tải không cân bằng.
- **Survivorship bias:** chỉ nhìn request hoàn tất sẽ bỏ qua request timeout hoặc bị drop trước khi ghi metric. Đếm cả request được nhận và request thất bại ở gateway.
- **Retry masking:** retry thành công có thể che lỗi lần đầu. Theo dõi cả retry rate và tỷ lệ thành công cuối.
- **Cache bias:** Canary vừa khởi động có cache lạnh, còn Stable đã warm; phân biệt tác động warm-up với regression lâu dài.
- **Time-of-day bias:** so sánh hai thời điểm tải khác nhau có thể làm lệch kết quả.
- **Multiple comparisons:** xem quá nhiều metric rồi chỉ chọn metric đẹp có thể dẫn tới kết luận sai. Chốt trước các guardrail chính.
- **Low denominator:** một giao dịch lỗi trên vài giao dịch tạo tỷ lệ rất cao nhưng chưa đủ để suy rộng; vẫn phải đánh giá mức độ nghiêm trọng.

## 8. Dashboard so sánh Stable và Canary

Một dashboard hữu ích nên cho phép nhìn song song hai nhóm trên cùng cửa sổ thời gian. Gợi ý bố cục:

| Panel | Cách hiển thị | Mục đích |
| --- | --- | --- |
| Traffic share | RPS và phần trăm request theo track | Xác nhận route weight thực tế |
| Error rate | 5xx/timeout/retry theo track, kèm số request | Phát hiện lỗi mới và xem sample size |
| Latency | p50/p95/p99 theo track và route | Phát hiện suy giảm tail latency |
| Saturation | CPU, memory, throttling, restart, connection | Phát hiện cạn tài nguyên |
| Dependency | DB latency, pool wait, queue lag, API ngoài | Tìm nguyên nhân dùng chung hoặc do phiên bản |
| Business funnel | Checkout, order, payment success theo cohort | Xác nhận hành trình người dùng |
| Data integrity | Duplicate, invalid state, reconciliation mismatch | Phát hiện lỗi nghiệp vụ nghiêm trọng |
| Release context | Release ID, digest, config revision, thời điểm đổi weight | Liên hệ tín hiệu với thay đổi phát hành |

Dashboard phải hiển thị số mẫu. Một đường error rate 0% với 4 request không có cùng ý nghĩa với 0% trên một triệu request. Nên có chú thích thời điểm thay đổi tỷ trọng traffic và các sự kiện như migration, config update hoặc sự cố dependency.

## 9. Quy trình tăng traffic và ra quyết định

### 9.1. Tăng traffic theo từng nấc

Một ví dụ rollout có thể là:

~~~text
Stable 100% / Canary 0%
        |
Stable 99% / Canary 1%   → kiểm tra routing và health cơ bản
        |
Stable 95% / Canary 5%   → so sánh lỗi, latency, tài nguyên
        |
Stable 90% / Canary 10%  → xác nhận mẫu request và business KPI
        |
Stable 75% / Canary 25%  → đánh giá capacity và dependency
        |
Stable 50% / Canary 50%  → kiểm tra tải gần cân bằng
        |
Stable 0% / Canary 100%  → hoàn tất chuyển đổi, tiếp tục quan sát
~~~

Tỷ lệ và thời gian giữ mỗi nấc phụ thuộc traffic, SLO, độ rủi ro và khả năng routing. Không cần dùng tất cả nấc nếu release nhỏ và dữ liệu đủ nhanh; cũng không được tăng nấc chỉ vì đã hết một khoảng thời gian nếu guardrail chưa đạt.

### 9.2. Ma trận quyết định

| Tín hiệu | Điều kiện tiếp tục | Điều kiện giữ hoặc dừng | Hành động |
| --- | --- | --- | --- |
| Error rate | Canary nằm trong SLO và không suy giảm đáng kể so với Stable | 5xx/timeout vượt ngưỡng hoặc có lỗi nghiêm trọng | Giữ weight; nếu vượt guardrail thì giảm về 0 |
| Latency | p95/p99 trong ngân sách và chênh lệch chấp nhận được | Tail latency tăng kéo dài hoặc vượt deadline | Điều tra route/dependency; dừng tăng traffic |
| Traffic/load | Canary nhận đúng tỷ lệ và loại request đại diện | Routing lệch, sample quá ít hoặc concurrency tăng bất thường | Sửa phân phối hoặc kéo dài cửa sổ quan sát |
| Resource | CPU/memory/connection có headroom | Throttling, OOM, queue lag hoặc dependency saturation | Không tăng traffic; tối ưu hoặc rollback |
| Business KPI | Funnel và tỷ lệ hoàn tất đạt baseline/SLO | Payment/order failure, duplicate hoặc data integrity issue | Dừng ngay với lỗi nghiêm trọng; đối soát dữ liệu |
| Telemetry | Metrics/log/trace đầy đủ theo track | Thiếu nhãn, mất metric hoặc dashboard không đáng tin | Không promotion cho tới khi có quan sát đủ |

### 9.3. Ngưỡng minh họa, không phải chuẩn chung

Một nhóm có thể định nghĩa ví dụ:

- Canary 5xx không cao hơn Stable quá 0,3 điểm phần trăm trong cửa sổ 10 phút có đủ mẫu.
- p95 không tăng quá 15% và vẫn nằm trong SLO.
- Tỷ lệ checkout thành công không giảm quá mức đã được chủ nghiệp vụ chấp thuận.
- Không có duplicate payment, mất đơn hoặc trạng thái dữ liệu bất hợp lệ.
- CPU throttling, memory và DB connection còn headroom cho nấc traffic kế tiếp.

Các con số này chỉ minh họa cách tạo guardrail. Hãy đặt ngưỡng dựa trên baseline, SLO, mức biến động bình thường, số lượng mẫu và tác động kinh doanh của dịch vụ. Một lỗi thanh toán trùng có thể là điều kiện dừng ngay, dù tỷ lệ tổng chưa vượt ngưỡng thống kê.

### 9.4. Tự động hóa promotion và rollback

Pipeline có thể đánh giá các guardrail đã định trước:

1. Xác minh Canary có đủ traffic và sample size.
2. Đọc error rate, latency, saturation và business KPI.
3. So sánh với Stable trong cùng cửa sổ và cùng phân tầng.
4. Nếu tất cả điều kiện đạt, yêu cầu phê duyệt hoặc tăng tỷ trọng theo chính sách.
5. Nếu một guardrail quan trọng thất bại, giữ hoặc giảm traffic Canary.
6. Ghi lại metric, release ID, thời điểm và lý do quyết định.

Không tự động promotion khi metric bị thiếu, stale hoặc không có mẫu. “Không có dữ liệu” không đồng nghĩa “không có lỗi”. Với rollback tự động, cần kiểm soát false positive, ngưỡng thời gian và cơ chế chống dao động tăng/giảm weight liên tục.

## 10. Ví dụ phân tích: Canary của dịch vụ orders

Giả sử Stable nhận 95% traffic, Canary nhận 5%. Trong 15 phút:

| Chỉ số | Stable | Canary | Nhận xét |
| --- | ---: | ---: | --- |
| Request | 180.000 | 9.400 | Canary gần tỷ lệ dự kiến nhưng cần kiểm tra loại request |
| HTTP 5xx | 0,25% | 0,70% | Canary cao hơn 0,45 điểm phần trăm |
| p95 latency | 180 ms | 245 ms | Canary chậm hơn khoảng 36% |
| CPU trung bình | 42% | 61% | Canary dùng CPU cao hơn, cần chuẩn hóa theo request |
| Checkout success | 98,2% | 96,1% | Chỉ báo nghiệp vụ suy giảm |
| Duplicate order | 0 | 3 | Tín hiệu toàn vẹn dữ liệu cần dừng và điều tra |

Kết luận: không tăng traffic. Duplicate order là lỗi nghiệp vụ nghiêm trọng; cần giảm Canary về 0 hoặc chuyển route về Stable theo runbook, đồng thời đối soát ba đơn bị trùng. Sau đó kiểm tra idempotency, retry và transaction logic. Error rate và latency cũng cho thấy regression nhưng không giải thích hết tác động dữ liệu.

Nếu chỉ nhìn dashboard tổng, error rate toàn hệ thống có thể chỉ tăng nhẹ do Canary chiếm 5%. Vì vậy, dashboard phải tách track và hiển thị số mẫu, không chỉ một đường tổng.

Ví dụ thứ hai: Canary có p95 cao hơn Stable trong 3 phút đầu nhưng cache hit rate thấp, sau warm-up thì p95 trở lại baseline, trong khi error rate và business KPI ổn định. Có thể giữ nguyên tỷ trọng và quan sát thêm thay vì rollback ngay, miễn là cache cold đã được dự tính, không vượt SLO và không gây tải nguy hiểm cho dependency.

## 11. Bài thực hành: xây dựng dashboard và quyết định Canary

**Bối cảnh:** dịch vụ orders có hai Deployment stable và canary, một gateway hỗ trợ weighted routing, Prometheus/Grafana thu thập metrics. Ứng dụng phát request counter, duration histogram và business counters theo track.

### Phần A – Instrumentation

1. Gắn release ID, app-version và track vào Pod/telemetry.
2. Xác nhận request metric có status, route và track.
3. Xác nhận duration histogram có bucket phù hợp với SLO.
4. Xác nhận metric nghiệp vụ có định nghĩa và mẫu số rõ ràng.
5. Kiểm tra metric cardinality; không dùng user ID/order ID làm label.

### Phần B – Dashboard

1. Tạo panel RPS và traffic share theo track.
2. Tạo panel error rate 5xx/timeout kèm số request.
3. Tạo panel p50/p95/p99 theo track và route.
4. Tạo panel CPU/memory/throttling/restart và dependency saturation.
5. Tạo panel checkout/order/payment success và duplicate/data integrity.
6. Thêm annotation khi traffic weight hoặc release config thay đổi.

### Phần C – Thực hiện Canary

1. Mở 1% traffic vào Canary và xác nhận tỷ lệ thực tế.
2. Giữ nấc đủ lâu để có sample đại diện; so sánh stable/canary cùng thời gian.
3. Tăng lên 5% rồi 10% chỉ khi guardrail đạt.
4. Mô phỏng lỗi latency, lỗi 5xx hoặc duplicate order trong môi trường lab.
5. Quan sát pipeline giữ weight hay rollback theo điều kiện đã đặt.

### Phần D – Viết quyết định phát hành

Ghi:

- Release ID, digest, config revision và thời điểm.
- Tỷ lệ traffic thực tế, số request và cohort.
- Chênh lệch error rate, p95/p99, CPU/request và business KPI.
- Dependency hoặc sự kiện môi trường có thể ảnh hưởng kết quả.
- Quyết định tiếp tục, giữ, dừng hay rollback và lý do.

**Tiêu chí hoàn thành:** người học tạo được phép so sánh công bằng giữa hai phiên bản; giải thích được sai lệch do mẫu, traffic mix và dependency; đọc được lỗi, latency, tải và business KPI; thiết lập guardrail có căn cứ; và đưa ra quyết định promotion/rollback có bằng chứng.

## 12. Checklist so sánh trước khi tăng traffic

### Chất lượng dữ liệu đo

- [ ] Stable và Canary có nhãn track, release ID và config revision.
- [ ] Cùng định nghĩa metric, đơn vị, mẫu số và cửa sổ thời gian.
- [ ] Traffic mix, route, region và cohort đủ đại diện.
- [ ] Dashboard hiển thị sample size và thời điểm đổi weight.
- [ ] Không có metric stale, mất dữ liệu hoặc cardinality bất thường.

### Kỹ thuật

- [ ] Error rate 5xx, timeout, retry và exception được so sánh theo track.
- [ ] p50/p95/p99 được so sánh từ histogram phù hợp.
- [ ] RPS, concurrency, queue lag và dependency load được quan sát.
- [ ] CPU, memory, throttling, restart và connection pool còn headroom.

### Nghiệp vụ

- [ ] Checkout/order/payment KPI dùng mẫu số và cohort nhất quán.
- [ ] Duplicate, invalid state, refund và side effect được theo dõi.
- [ ] Các lỗi nghiêm trọng có điều kiện dừng ngay.
- [ ] Có người sở hữu và phê duyệt ngưỡng nghiệp vụ.

### Quyết định

- [ ] Guardrail và mức suy giảm chấp nhận được được chốt trước rollout.
- [ ] Sample size đủ hoặc có ghi rõ kết quả chưa kết luận.
- [ ] Có ngưỡng giữ, tăng, giảm và rollback traffic.
- [ ] Promotion không diễn ra khi thiếu telemetry.
- [ ] Quyết định và bằng chứng được lưu cùng release record.

**Ghi nhớ:** so sánh Canary với Stable là phép đo có kiểm soát. Cần phân tách đúng phiên bản, so sánh trong điều kiện tải tương đương, dùng cùng định nghĩa metric và nhìn đồng thời lỗi, latency, tải, tài nguyên lẫn kết quả nghiệp vụ. Chỉ tăng traffic khi dữ liệu đủ tin cậy và mọi guardrail quan trọng đạt; nếu thiếu mẫu hoặc thiếu quan sát, hãy giữ nguyên tỷ trọng và thu thập thêm bằng chứng.
