# Theo dõi tỷ lệ thành công, tỷ lệ lỗi, độ trễ và mức sử dụng tài nguyên

Một API trả `200 OK` cho phần lớn request có thể vẫn gây trải nghiệm tệ: 5% yêu cầu mất hơn 8 giây, một số giao dịch tạo đơn chỉ được **tiếp nhận** bằng `202 Accepted` nhưng không bao giờ hoàn thành, hoặc số kết nối database đã chạm giới hạn khiến lỗi tăng mạnh vào giờ cao điểm. Ngược lại, tỷ lệ `404` cao trên một endpoint bị quét có thể khiến biểu đồ “lỗi” đỏ rực dù những người dùng hợp lệ vẫn truy cập bình thường.

Muốn vận hành API đáng tin, không thể chỉ theo dõi tổng số request hoặc số exception. Cần xác định **thành công được hiểu như thế nào**, phân loại lỗi theo trách nhiệm, đo **phân phối độ trễ** thay vì chỉ giá trị trung bình và quan sát **tài nguyên đang được sử dụng hoặc bị bão hòa**. Các tín hiệu đó phải nối được với một request, một thao tác nghiệp vụ, một phiên bản triển khai và những hệ thống phụ thuộc để hỗ trợ chẩn đoán, cảnh báo và cải thiện thiết kế.

Bài thuộc chương **Khả năng quan sát và vận hành API** của module **INTEGRATION_API_FUNDAMENTALS**. Trong mục tiêu xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, ta sẽ gắn request-response, HTTP status, retry, bảo mật, hiệu năng, caching và tác vụ bất đồng bộ với một hệ đo lường phản ánh **cam kết mà client thực sự quan sát**.

Sau bài học, người học có thể:

- Phân biệt **tỷ lệ thành công HTTP**, **thành công nghiệp vụ**, **tỷ lệ lỗi** và **availability SLI**.
- Định nghĩa mẫu số, tập request hợp lệ, cách phân loại `4xx`/`5xx`/timeout và SLO có thể kiểm chứng.
- Đo độ trễ theo percentile/histogram, hiểu sự khác nhau giữa độ trễ tại gateway, origin và client.
- Theo dõi throughput, CPU, memory, connection pool, queue và saturation để tìm nút thắt.
- Thiết kế dashboard, alert, metric labels và trace/log correlation có kiểm soát cardinality và dữ liệu nhạy cảm.
- Xây quy trình điều tra khi error rate hoặc p99 tăng, kiểm thử observability và tránh các ngộ nhận trong vận hành.

## 1. Bốn câu hỏi cơ bản khi quan sát một API

Bốn câu hỏi là:

1. **Bao nhiêu yêu cầu đã đến?** — Lưu lượng, tốc độ yêu cầu và cơ cấu operation.
2. **Bao nhiêu yêu cầu đạt kết quả được cam kết?** — Thành công, lỗi và availability.
3. **Client phải đợi bao lâu?** — Độ trễ, tail latency và timeout.
4. **Hệ thống còn bao nhiêu năng lực xử lý?** — Tài nguyên, saturation, queue, concurrency và dependency health.

Một dashboard chỉ trả lời một câu hỏi thường không đủ. Ví dụ lưu lượng giảm có thể khiến CPU giảm nhưng cũng có thể do **gateway đã bắt đầu từ chối request**. CPU thấp không có nghĩa API khỏe nếu database connection pool bị chặn và mọi worker đang chờ.

| Tín hiệu | Dữ liệu cần thu | Trả lời được | Dễ hiểu sai |
|---|---|---|---|
| **Traffic** | Request/giây, operation, method | Khối lượng vào và thay đổi tải | RPS thấp có thể do hệ thống mất khả năng nhận request |
| **Success/error** | Status, outcome, timeout, rejection | Client có nhận kết quả phù hợp không | 202 không đồng nghĩa nghiệp vụ đã hoàn tất |
| **Latency** | Duration/histogram, timeout, percentiles | Client chờ bao lâu, tail tệ thế nào | Trung bình đẹp có thể che p99 rất xấu |
| **Resource/saturation** | CPU, memory, DB pool, queue, in-flight | Hệ thống còn dư năng lực không | CPU thấp nhưng connection pool có thể đã đầy |
| **Dependency** | Upstream calls, error/latency, queue lag | Có lỗi lan truyền từ dịch vụ khác không | Gộp lỗi provider vào lỗi business client |
| **Business outcome** | Order completed, payment reconciled | Mục tiêu nghiệp vụ có hoàn tất không | HTTP 200/202 chỉ mô tả một bước giao tiếp |

Không có một giá trị duy nhất như `success_rate` đủ mô tả toàn bộ chất lượng API. Cần một **tập chỉ số có định nghĩa rõ và nhất quán**.

## 2. Tách bốn lớp kết quả: transport, HTTP, application, business

Xét một lệnh tạo báo cáo:

```http
POST /v1/reports HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"month":"2026-11"}
```

Server trả:

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job_810
Content-Type: application/json

{"jobId":"job_810","status":"queued"}
```

Trên đường truyền, HTTP đã thành công. Nhưng báo cáo có thể thất bại sau đó do hết bộ nhớ, nguồn dữ liệu không khả dụng, quyền đọc dữ liệu bị thu hồi hoặc worker bị treo. Do đó nên phân biệt:

| Lớp | Trạng thái thành công | Ví dụ thất bại |
|---|---|---|
| **Transport** | TCP/TLS/HTTP exchange hoàn tất | Kết nối reset, TLS lỗi, client timeout trước response |
| **HTTP** | Endpoint trả phản hồi đúng với request theo contract | 5xx, 429 do quá tải, status/header trái contract |
| **Application** | Server thực hiện bước ứng dụng tương ứng | Đã nhận job nhưng không ghi bền vững vào queue |
| **Business** | Kết quả đầu cuối thực sự đạt | Job không tạo được file; payment không được đối soát |

**`202` là thành công của bước tiếp nhận, không chứng minh business success**. Tương tự, một số API legacy trả `200` với body `{"success": false}`; đây có thể là cách diễn đạt business failure nhưng làm méo SLI HTTP nếu chỉ đo mã trạng thái.

### 2.1. Hai loại tỷ lệ nên hiện riêng trên dashboard

- **HTTP request success rate**: tỷ lệ phản hồi được phân loại thành công theo định nghĩa của endpoint/tổ chức.
- **Business operation completion rate**: tỷ lệ **ý định nghiệp vụ duy nhất** đạt trạng thái terminal thành công trong cửa sổ hoặc cohort đã xác định.

Không cộng hai tỷ lệ này làm một. Một request HTTP có thể là một lượt polling hoặc retry, còn một thao tác nghiệp vụ có thể đi qua nhiều request, queue và webhook.

Ví dụ đơn hàng:

```text
Ý định checkout op_810
  POST /orders             → 202 Accepted
  GET /operations/op_810   → 200 pending
  GET /operations/op_810   → 200 pending
  Webhook payment          → delivered
  GET /operations/op_810   → 200 completed
```

Đếm năm HTTP exchanges làm năm thao tác nghiệp vụ sẽ làm sai mẫu số. Nếu client poll nhiều, HTTP RPS tăng nhưng **số đơn được tạo không nhất thiết tăng**.

## 3. Định nghĩa tỷ lệ thành công từ mẫu số trước khi vẽ biểu đồ

Một công thức cơ bản:

\[
\text{HTTP success rate}
=\frac{\text{số request được phân loại thành công}}
       {\text{số request thuộc tập đo lường}}\times100\%.
\]

Vấn đề khó nhất không phải phép chia mà là định nghĩa **tập đo lường** và **“thành công”**.

### 3.1. Ví dụ với dữ liệu minh họa

Trong 10 phút một endpoint có:

| Kết quả quan sát | Số lượt |
|---|---:|
| `200` | 8.500 |
| `201` | 200 |
| `304` | 400 |
| `400` do input sai | 300 |
| `401/403` vì thiếu quyền | 200 |
| `429` do quota client | 100 |
| `500/503` | 200 |
| Timeout không có HTTP response | 100 |
| **Tổng lượt từ góc nhìn client** | **10.000** |

Nếu định nghĩa đơn giản “mọi `2xx/3xx` thành công, tất cả phần còn lại thất bại”, tỷ lệ là `9.100/10.000 = 91%`. Nhưng đó **không nhất thiết** là availability mà API chịu trách nhiệm: các lỗi input/auth có thể là từ chối đúng hợp đồng.

Nếu đo “server-side availability” theo policy **loại những yêu cầu client sai `400/401/403` và quota tự gây `429` khỏi mẫu số**, còn xem 500/503 và timeout như lỗi phục vụ, tỷ lệ trong ví dụ sẽ khác. Mọi phép tính phải ghi rõ cách loại trừ; không được chọn mẫu số có lợi chỉ để dashboard xanh.

### 3.2. Phân loại 4xx theo trách nhiệm

| Nhóm | Có luôn là lỗi hệ thống? | Cách đo khuyến nghị |
|---|---|---|
| `400/422` dữ liệu sai | Thường không | Theo dõi riêng client/validation errors |
| `401/403` quyền | Thường không | Theo dõi auth anomalies và impact người dùng |
| `404` resource không có | Tùy nghiệp vụ | Có thể là điều kiện bình thường hoặc bug trong SDK |
| `409/412` conflict/concurrency | Tùy | Theo dõi xung đột và retry loops |
| `429` | **Phụ thuộc nguyên nhân** | Tách quota policy bình thường với overload/capacity |
| `5xx` | Thường phản ánh lỗi phục vụ | Là đầu vào quan trọng của availability/error SLI |
| Timeout/reset | Có thể không có status HTTP | Phải đo ở gateway/client, không thể chỉ dựa origin status |

Một API đăng nhập liên tục bị bot gửi mật khẩu sai sẽ có rất nhiều `401`. Không nên kết luận khả dụng thấp chỉ vì tỷ lệ `non-2xx` cao. Ngược lại, nếu bản cập nhật SDK làm request của người dùng hợp lệ bị `422` hàng loạt, business impact vẫn lớn dù quy tắc SLI server-side loại `422`.

**Tổ chức nên công bố policy phân loại cho từng SLI**, không dùng “2xx tốt, 4xx lỗi client, 5xx lỗi server” như công thức tuyệt đối.

## 4. Phân biệt HTTP error rate, failure rate và rejection rate

Các biểu đồ phục vụ câu hỏi khác nhau:

- **HTTP 5xx rate**: tỷ lệ request được origin/gateway trả 5xx.
- **Client-visible failure rate**: lỗi mà client thực tế quan sát, bao gồm timeout/reset và các lỗi ứng dụng đã định nghĩa.
- **Validation rejection rate**: phần request bị từ chối bởi input/schema/business rule.
- **Authorization rejection rate**: request bị chặn bởi chính sách quyền.
- **Throttling rate**: request bị `429`, phân biệt quota được thiết kế và overload.
- **Business failure rate**: tỷ lệ operation terminal FAILED trên những operation đã hoàn tất quan sát.
- **Unknown outcome rate**: phần operation không thể xác định thành công/thất bại trong thời hạn quy định.

Ví dụ một gateway bị reset kết nối trước khi gửi response: **không có status để đếm vào `5xx` của origin**. Nếu chỉ nhìn `http_requests_total{status="500"}`, dashboard có thể không thấy lỗi. Cần thêm metric của proxy/client và các deadline/timeout.

### 4.1. Một response 5xx không luôn có nghĩa side effect chưa xảy ra

Với `POST /payments`, request có thể đã commit charge ở provider nhưng timeout khi trả response. SLI request có thể ghi nhận failure/unknown từ góc nhìn client, còn outcome nghiệp vụ vẫn có thể thành công.

Không vì metrics cho `5xx`/timeout mà tự động retry request bằng **idempotency key mới**. Hệ thống cần operation ID, dedup và đối soát trạng thái như đã quy định trong hợp đồng API.

## 5. Từ metric tới SLI, SLO và error budget

Ba khái niệm cần tách:

- **Metric**: dữ liệu đo được, ví dụ số request, histogram duration, CPU usage.
- **SLI** (*Service Level Indicator*): thước đo chất lượng đã được định nghĩa chính xác, có tập request và ngữ nghĩa rõ.
- **SLO** (*Service Level Objective*): mục tiêu cho SLI trong cửa sổ xác định, ví dụ “99,9% lượt đọc hợp lệ được phục vụ thành công trong 30 ngày trượt”.

Một công thức request-based SLI có thể là:

\[
\text{Availability SLI}
=\frac{\text{good eligible requests}}
       {\text{eligible requests}}.
\]

Ví dụ SLO minh họa:

> Trong cửa sổ trượt 30 ngày, tối thiểu 99,9% request GET của các client hợp lệ trên operation tra cứu đơn có kết quả được phân loại tốt. Các request sai schema, thiếu quyền và quota bị vượt do client được đo riêng. Các request bị server quá tải, timeout hoặc 5xx trong tập eligible được tính là không tốt.

Cách diễn đạt trên còn cần chính sách xử lý *cancellation*, client timeout và dữ liệu telemetry bị mất, nhưng đã tốt hơn câu “uptime 99,9%” không xác định.

### 5.1. Error budget

Nếu mục tiêu SLI là 99,9%, **ngân sách error request-based** tương ứng là **0,1% số eligible requests** trong cửa sổ SLO. Với 1.000.000 eligible requests, đó là 1.000 bad requests.

Không đồng nhất với “43,2 phút downtime” trong mọi tình huống: phép đổi ra phút chỉ phù hợp với **time-based availability** trong một cửa sổ 30 ngày có cách định nghĩa cụ thể, không phải mọi request-based SLI khi traffic biến thiên.

Tác dụng vận hành của error budget:

- Giúp cân bằng tốc độ phát hành và độ tin cậy.
- Theo dõi ngân sách còn lại, tốc độ tiêu thụ và tác động của sự cố.
- Cảnh báo dựa vào **burn rate**, không chỉ số lỗi tuyệt đối.
- Cho phép quyết định giảm rollout/ưu tiên reliability khi ngân sách bị tiêu quá nhanh.

SLO phải phản ánh điều client cảm nhận, không chỉ chỉ số thuận tiện nhất cho server.

## 6. Golden signals, RED và USE là các góc nhìn bổ sung

Một số khung quan sát phổ biến:

| Khung | Thành phần | Phù hợp với |
|---|---|---|
| **Four golden signals** | Latency, traffic, errors, saturation | Sức khỏe dịch vụ và điều tra nguyên nhân |
| **RED** | Rate, Errors, Duration | Request-driven services như HTTP API |
| **USE** | Utilization, Saturation, Errors | CPU, memory, disk, network, connection pools |

### 6.1. RED cho API HTTP

- **Rate**: số request/giây của operation.
- **Errors**: request lỗi theo định nghĩa đã chọn, thường phân tách 5xx/4xx/timeout.
- **Duration**: phân phối độ trễ của request.

RED rất hữu ích cho dashboard endpoint. Tuy nhiên, nếu một request trả `202` nhanh nhưng job backend thất bại sau 30 phút, RED ở HTTP handler **không đủ**. Cần RED/SLI ở bước xử lý job hoặc business operation.

### 6.2. USE cho tài nguyên

- **Utilization**: phần năng lực tài nguyên đang dùng, ví dụ CPU utilization hoặc DB pool connections in-use.
- **Saturation**: lượng công việc phải **chờ** vì tài nguyên bị giới hạn, ví dụ queue wait time, blocked tasks, pending acquire.
- **Errors**: lỗi do tài nguyên hoặc dependency, ví dụ connection acquisition timeout, OOM, disk I/O errors.

CPU 95% có thể còn xử lý được nếu queue không tăng và latency ổn định. Ngược lại, DB pool 100% với pending waiters tăng cho thấy saturation dù CPU chỉ 20%.

**Không suy bottleneck từ một metric đơn lẻ.** Quan sát correlation giữa traffic, resource utilization, wait, latency và errors.

## 7. Đo request rate và lưu lượng đúng đơn vị

Request rate thường đo bằng `requests/second` (RPS), có thể theo operation, method, status class và environment.

Ví dụ metric counter tự đặt tên:

```text
api_http_requests_total{
  service="orders-api",
  route="/v1/orders/{orderId}",
  method="GET",
  status_class="2xx",
  region="ap-southeast-1"
} 932174
```

Counter tăng theo mỗi request hoàn tất ở điểm đo. Giá trị tuyệt đối `932174` ít hữu ích hơn **tốc độ tăng trong một khoảng thời gian**.

Ví dụ PromQL, giả định hệ thống thực sự expose metric và labels như minh họa:

```promql
sum by (route, method) (
  rate(api_http_requests_total{service="orders-api"}[5m])
)
```

Đây là RPS trung bình theo cửa sổ 5 phút, không phải số request đúng tại một nano-giây.

### 7.1. Đo từ tầng nào?

Một request có thể đi qua:

```mermaid
flowchart LR
  C["Client"] --> G["Gateway"]
  G --> A["API origin"]
  A --> D["Database / upstream"]
```

Các con số có thể khác:

- Gateway thấy request bị chặn ở WAF/rate limit, origin **không thấy**.
- Proxy có retry nội bộ: origin có thể thấy nhiều attempt cho một client request.
- CDN trả cache hit: origin thấy ít GET hơn client.
- Client có thể retry cùng request, khiến gateway RPS lớn hơn số operation nghiệp vụ duy nhất.

Do đó nên đặt tên và dashboard phân biệt **client request**, **gateway request**, **origin attempt**, **upstream attempt** và **business operation**.

### 7.2. Chọn route template để giữ cardinality thấp

Đúng:

```text
route="/v1/orders/{orderId}"
```

Không nên:

```text
route="/v1/orders/ord_810"
route="/v1/orders/ord_811"
route="/v1/orders/ord_812"
```

Metric labels theo ID tài nguyên tạo ra vô số time series, làm tăng chi phí và nguy cơ lộ dữ liệu. Route template ổn định là lựa chọn phù hợp cho quan sát theo endpoint.

## 8. Đo tỷ lệ lỗi bằng counter

Một counter request với label `status_class` có thể hỗ trợ đo tỉ lệ 5xx:

```promql
sum(
  rate(api_http_requests_total{
    service="orders-api",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(api_http_requests_total{
    service="orders-api"
  }[5m])
)
```

**Điều kiện:** Query này tính 5xx chia **tất cả** request, gồm cả 4xx. Đây là một *operational 5xx ratio*, **không tự động là availability SLI** đã loại invalid requests, quota và timeout theo policy. Nếu dashboard ghi nhãn “SLO availability” thì numerator/denominator phải được instrument theo đúng tập eligible.

### 8.1. Không có traffic không phải “100% thành công”

Nếu denominator bằng 0, phép chia không có nghĩa. Một Prometheus query có thể trả no data/NaN tùy dữ liệu và biểu thức; không nên ép thành 0% error rồi hiển thị “100% availability” khi API hoàn toàn không nhận request.

Cần thêm:

- Alert no traffic khi endpoint **được kỳ vọng** phải có traffic.
- Synthetic probe/health checks nếu muốn đo khi không có request thật.
- SLI undefined hoặc “không đủ dữ liệu” khi mẫu không có.
- Cách xử lý metric ingestion/scraping gap.

Các API dùng theo lịch (batch hàng tháng) không nên có alert “no traffic 5 phút” giống endpoint đăng nhập liên tục.

### 8.2. Tỷ lệ lỗi theo operation quan trọng hơn tỷ lệ tổng

Ví dụ:

| Operation | RPS | 5xx |
|---|---:|---:|
| `GET /health` | 1000 | 0% |
| `GET /orders/{id}` | 80 | 1% |
| `POST /payments` | 5 | 15% |

Nếu tính chung, 1000 RPS health check có thể làm tỷ lệ lỗi tổng thấp dù payment đang gặp sự cố nghiêm trọng. Nên tách operation/user journey; các endpoint health/metrics thường **không thuộc** tập business SLI.

## 9. Độ trễ API: phải xác định điểm bắt đầu và kết thúc

**Latency** là khoảng thời gian giữa hai mốc đo, nhưng mốc nào tùy metric.

| Điểm đo | Bao gồm | Có thể bỏ sót |
|---|---|---|
| **Client-perceived latency** | DNS/TLS/network, retry, thời gian chờ, response transfer theo công cụ đo | Phụ thuộc client/network; khó thu đủ dữ liệu |
| **Gateway latency** | Thời gian nhận request đến trả response qua gateway | Network trước gateway, một số thời gian client render |
| **Origin handler latency** | Request vào app tới response handler hoàn tất | Gateway queue, mạng ngoài app |
| **DB query latency** | Chờ và thực thi query theo driver | Các bước ứng dụng còn lại |
| **Upstream call latency** | RPC/HTTP tới dependency | Toàn bộ workflow khác |
| **Business completion latency** | Từ ý định được tiếp nhận đến terminal outcome | Không phải thời gian của một HTTP exchange |

Một request `POST /reports` có latency HTTP 40 ms nhưng **job completion latency** 8 phút. Hai chỉ số này đều cần thiết; không nên báo cáo “báo cáo tạo trong 40 ms” chỉ vì server trả 202 nhanh.

### 9.1. Định nghĩa độ trễ được đo

Với endpoint GET, có thể định nghĩa:

> Request duration là khoảng từ lúc gateway nhận đủ metadata để định tuyến cho tới lúc gửi xong response tới downstream, đo bằng giây, phân chia theo method và route template.

Với backend, nên ghi rõ có bao gồm request body upload, response streaming, queuing trong middleware và timeout không. Nếu hai môi trường đo khác mốc, p95 không thể so sánh trực tiếp.

## 10. Trung bình, p50, p95, p99 và tail latency

Một API có 100 request:

- 95 request hoàn thành trong 100 ms.
- 5 request mất 8.000 ms.

Trung bình xấp xỉ:

\[
\frac{95\times100+5\times8000}{100}
=495\ \text{ms}.
\]

Chỉ xem trung bình 495 ms không cho biết **5 người dùng đã đợi 8 giây**.

| Chỉ số | Diễn giải đơn giản | Khi có ích |
|---|---|---|
| Mean | Tổng duration / số request | Ước lượng tải, chi phí trung bình |
| p50 | Khoảng 50% request nhanh hơn hoặc bằng mức này | Trải nghiệm phổ biến |
| p90/p95 | Phần đuôi chậm đáng kể | SLO, regressions |
| p99 | 1% request chậm nhất bắt đầu từ ngưỡng này | Tail latency, contention |
| Max | Request dài nhất quan sát | Chẩn đoán ngoại lệ, nhạy với mẫu ít |

**Percentile không cộng/trung bình tùy tiện được.** p95 của hai instance không thể lấy trung bình p95 từng instance để ra p95 toàn dịch vụ nếu traffic khác nhau.

### 10.1. Độ trễ phải đi cùng traffic và error

Nếu sau deploy:

- p95 từ 400 ms giảm còn 120 ms.
- Nhưng 30% request timeout bị loại khỏi histogram.
- Chỉ 70% request có duration ghi nhận.

“p95 tốt lên” có thể là **metric đo thiếu mẫu thất bại**, không phải tối ưu thực. Phải kiểm tra số observation histogram so với request counter/attempts, lỗi và timeout.

Với long polling, SSE, streaming hoặc upload lớn, nên tách endpoint/mốc đo vì duration có thể được quyết định bởi thời gian giữ kết nối, không trực tiếp là chất lượng xử lý nghiệp vụ.

## 11. Histogram để tính percentile và latency SLI

Histogram lưu số observation nằm trong các ngưỡng duration. Một histogram Prometheus cổ điển minh họa:

```text
api_http_request_duration_seconds_bucket{route="/v1/orders/{orderId}",le="0.1"} 12500
api_http_request_duration_seconds_bucket{route="/v1/orders/{orderId}",le="0.25"} 18000
api_http_request_duration_seconds_bucket{route="/v1/orders/{orderId}",le="0.5"} 19400
api_http_request_duration_seconds_bucket{route="/v1/orders/{orderId}",le="1"} 19800
api_http_request_duration_seconds_bucket{route="/v1/orders/{orderId}",le="+Inf"} 20000
api_http_request_duration_seconds_sum{route="/v1/orders/{orderId}"} 3100
api_http_request_duration_seconds_count{route="/v1/orders/{orderId}"} 20000
```

Các bucket `le` là **cộng dồn**: bucket 0,5 giây đã bao gồm những request dưới 0,1/0,25 giây. Tổng `_count` phải khớp bucket `+Inf` cho cùng population.

### 11.1. Tính p95 qua PromQL

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(api_http_request_duration_seconds_bucket{
      service="orders-api",
      route="/v1/orders/{orderId}"
    }[5m])
  )
)
```

Đây là cách tính percentile xấp xỉ từ **classic histogram buckets** giả định metric instrument đúng. Không áp cùng cú pháp cho mọi định dạng histogram native hoặc client summary mà không xem cấu trúc metric.

Những lưu ý:

- `histogram_quantile` **ước lượng** theo bucket boundary; bucket quá thưa tạo sai số lớn.
- Cần aggregation theo `le` khi dùng classic histogram.
- Không trung bình p95 giữa pod/region để tạo p95 tổng.
- Cửa sổ 5 phút có thể nhiễu khi traffic ít; chọn theo SLO và nhu cầu alert.
- Có thể dùng histogram count/sum để tính mean, nhưng mean không thay p95/p99.

### 11.2. Latency SLI theo ngưỡng thường đáng tin hơn chỉ p95

Ví dụ SLO: “99% eligible GET hoàn tất trong 500 ms”. Có thể đo trực tiếp:

\[
\text{Latency SLI}
=\frac{\text{eligible requests có duration}\leq0{,}5\text{ s}}
       {\text{eligible requests được đo}}.
\]

Nếu histogram được tạo riêng cho eligible successful GET cùng label/population:

```promql
sum(
  rate(api_http_request_duration_seconds_bucket{
    service="orders-api",
    route="/v1/orders/{orderId}",
    method="GET",
    outcome="good",
    le="0.5"
  }[5m])
)
/
sum(
  rate(api_http_request_duration_seconds_count{
    service="orders-api",
    route="/v1/orders/{orderId}",
    method="GET",
    outcome="good"
  }[5m])
)
```

Ví dụ này đo **trong tập outcome=good**. Nếu SLO yêu cầu cả request lỗi/timeout là “bad”, mẫu số phải bao gồm tất cả eligible attempts và cách gán duration khi timeout; không được vô tình loại chúng khỏi mẫu số rồi báo số đẹp hơn.

**Lựa chọn bucket nên dựa trên threshold SLO**, ví dụ 0,1 / 0,25 / 0,5 / 1 / 2 / 5 giây. Không áp một dãy bucket bất kỳ khi cần đo sát ngưỡng 300 ms.

## 12. Retry, timeout và coordinated omission làm lệch latency

### 12.1. Một client request có thể tạo nhiều attempt

Ví dụ:

```text
Client operation op_810
  attempt 1 → origin, timeout 2 s
  attempt 2 → origin, 503 sau 300 ms
  attempt 3 → origin, 200 sau 250 ms
Tổng thời gian client nhìn thấy > 2,5 s + backoff
```

Origin metrics có thể cho thấy một request 200 rất nhanh và hai attempt lỗi. Nếu chỉ đo duration attempt thành công, client-perceived latency bị đánh giá thấp.

Nên phân biệt:

- `attempt_duration`, `attempts_total` ở origin/upstream.
- `operation_end_to_end_duration` ở client/gateway nếu có.
- Retry count và retry reason.
- Deadline expired và cancellation count.

Không ghép mọi attempt thành “ba operation hoàn tất”; metric business outcome cần khóa định danh ý định.

### 12.2. Coordinated omission

Khi bộ tạo tải gửi request mới **chỉ sau khi request trước hoàn tất**, một server bị đứng 5 giây có thể làm bộ đo **không tạo các request lẽ ra đã đến trong 5 giây đó**. Histogram từ load test có thể thiếu phần chờ đợi đáng kể — hiện tượng được gọi là *coordinated omission*.

Vì vậy khi test tải:

- Xác định traffic generation model: closed-loop hay open-loop.
- So sánh offered load và completed requests.
- Ghi thời gian chờ ngay từ thời điểm dự kiến phát request nếu công cụ hỗ trợ.
- Đo queue length/time, deadline và dropped requests.
- Không báo p99 đẹp nếu số request bị từ chối hoặc không được tạo đã tăng.

## 13. Phân chia latency theo tuyến và dependency

Một request tổng 900 ms có thể gồm:

```text
Gateway parsing/auth      15 ms
Queue chờ worker          180 ms
Database                 520 ms
Upstream shipping         120 ms
Serialization/response     65 ms
Tổng                       900 ms
```

Số liệu trên là **minh họa**, các phần thực tế có thể chồng lắp do concurrency và không thể luôn cộng tuyến tính nếu có parallel calls.

Một distributed trace có thể giúp xác định đoạn nào tốn thời gian, nhưng metrics mới cho biết **tần suất** và mức độ ảnh hưởng theo toàn bộ traffic. Tracing không thay thế latency histogram vì sampling có thể bỏ những request quan trọng.

### 13.1. Những nhánh cần tách

- Cache hit vs miss.
- Endpoint read vs write.
- Authentication/authorization.
- Phân trang nhỏ vs lớn.
- Response 200 vs 304.
- Request thành công vs timeout/5xx.
- Có/không gọi dependency.
- Một tenant/cohort quan trọng, nhưng phải kiểm soát metric cardinality/privacy.

Không phân biệt các nhóm này có thể dẫn tới nhận định sai. Ví dụ tỷ lệ cache hit tăng làm p95 tổng giảm dù nhánh cache miss trở nên chậm hơn.

## 14. Tài nguyên: CPU utilization, load và throttling

Để đo CPU cần biết **đơn vị năng lực** đang được cấp cho pod/VM/container:

- CPU usage theo cores hoặc phần trăm so với quota.
- CPU throttling time/events khi container chạm limit.
- Run queue / runnable threads khi có contention.
- System/user CPU time.
- Tỷ lệ garbage collection CPU nếu runtime quản lý bộ nhớ.

Ví dụ:

| Quan sát | Có thể gợi ý | Cần kiểm tra thêm |
|---|---|---|
| CPU 90%, RPS tăng, p95 tăng | CPU-bound/saturation | Run queue, profiler, serialization |
| CPU 25%, p95 tăng mạnh | Chờ I/O, pool, locks, network | DB wait, tracing, queue |
| CPU throttling tăng, usage báo vừa phải | Giới hạn cgroup/quota | Thời điểm throttling, pod limit |
| CPU cao, RPS không tăng | Regression/loop/retry storm | Deploy version, error rate |
| CPU giảm đồng thời traffic giảm đột ngột | Có thể ingress/gateway lỗi | Requests ở edge, network errors |

CPU utilization cao **không tự nói cần scale** nếu latency/SLO vẫn ổn, nhưng kết hợp saturation và tail latency có thể cho thấy cần tối ưu hoặc tăng capacity.

## 15. Memory: usage, pressure, leak và GC

Các chỉ số quan trọng tùy runtime:

| Chỉ số | Diễn giải |
|---|---|
| Process RSS / container memory usage | Bộ nhớ resident/được tính cho container |
| Heap used / committed | Heap ứng dụng, đặc biệt JVM/managed runtime |
| GC pause duration/count | Dừng ứng dụng do GC và mức ảnh hưởng tail latency |
| Allocation rate | Tốc độ tạo object, có thể dự báo GC pressure |
| Page faults / swap | Áp lực bộ nhớ hệ thống |
| OOM kills / restart count | Dấu hiệu vượt giới hạn hoặc tiến trình chết |
| Memory pool saturation | Buffer/connection objects chiếm dụng tài nguyên |

**Memory usage cao không luôn là memory leak**: cache hoặc runtime có thể cố ý dùng RAM để tăng hiệu năng. Cần xem xu hướng theo traffic, sau GC, qua nhiều chu kỳ và giới hạn container.

Ví dụ một endpoint trả danh sách 100.000 item, serialize toàn bộ vào một chuỗi JSON trước khi streaming có thể gây peak memory. Giải pháp có thể là pagination, streaming có kiểm soát, giới hạn response hoặc tối ưu serializer — không chỉ tăng RAM.

### 15.1. Log và metrics cũng có chi phí

Nếu mỗi request ghi nhiều log JSON có payload lớn, hệ thống có thể tăng CPU, disk I/O và bill lưu trữ. Đo overhead của observability pipeline, đặc biệt trong retry storms; không phát log chứa raw PII/tokens để “debug dễ hơn”.

## 16. Connection pools, database và thread/worker saturation

Một nguồn latency phổ biến là **chờ connection**, không phải query chạy chậm.

Các metric nên có:

- Database connections active/idle/max.
- Số request đang chờ lấy connection.
- Thời gian chờ acquire connection.
- Connection acquisition timeout.
- Query duration theo loại query/operation.
- Lock wait duration, deadlocks, transaction duration.
- Slow query count, throughput và error rate của database.
- Worker/thread pool active, queued và rejected tasks.

### 16.1. Tình huống CPU thấp nhưng API vẫn chậm

```text
DB pool max connections: 20
DB connections in use:   20
Pending acquire:         120
p95 connection wait:     2.5 s
CPU origin:              18%
HTTP p95:                3.1 s
```

Ở đây CPU thấp không chứng minh ứng dụng thừa năng lực. Thread/async tasks đang chờ DB pool. Tăng số replica API có thể **khiến database chịu nhiều kết nối hơn** nếu không xem capacity hệ thống.

Cần xác định:

1. Query nào giữ connection lâu?
2. Có transaction hoặc lock kéo dài không?
3. Có N+1 query làm tăng số lượt truy cập DB không?
4. Pool size và database max connections có hợp lý với số replica?
5. Timeout acquire có phù hợp request deadline?
6. Có thể cache/batch/tối ưu query hay cần tăng database capacity?

## 17. Queue, concurrency và tác vụ bất đồng bộ

Một API `POST /reports` trả 202 trong 50 ms, nhưng worker xử lý báo cáo trong queue. Metrics chỉ ở HTTP handler sẽ không nhìn thấy backlog.

Theo dõi ít nhất:

| Chỉ số | Ý nghĩa |
|---|---|
| Queue depth | Bao nhiêu công việc đang chờ |
| Oldest message age | Công việc cũ nhất đã chờ bao lâu |
| Enqueue rate / dequeue rate | Tốc độ vào/ra |
| Worker concurrency | Bao nhiêu job đang xử lý |
| Processing duration | Thời gian chạy một job |
| Retry attempts / DLQ count | Thất bại và backlog cần xử lý |
| Job terminal success/failure | Kết quả nghiệp vụ |
| End-to-end completion latency | Từ accepted tới completed/failed |
| Reconciliation lag | Độ trễ xử lý trạng thái chưa rõ |
| Cancellation/timeout count | Công việc bị hủy/quá hạn |

**Queue depth thấp chưa chắc tốt**: worker có thể ngừng nhận, metric không cập nhật hoặc job bị drop trước khi vào queue. Cần đối chiếu enqueue/dequeue, lag và outcome.

### 17.1. Little's Law để suy nghĩ về in-flight

Với hệ ổn định và định nghĩa nhất quán:

\[
L=\lambda W
\]

Trong đó:

- `L`: số công việc trung bình đang ở trong hệ.
- `\lambda`: throughput công việc hoàn tất trung bình theo thời gian.
- `W`: thời gian lưu lại trung bình của công việc.

Ví dụ throughput 100 request/giây với latency trung bình 0,2 giây tương ứng khoảng 20 request in-flight trung bình, **trong hệ ổn định**.

Quan hệ này giúp thấy nếu traffic tăng mà latency tăng, in-flight và queue thường tăng theo. Không dùng nó để suy ra p99 hoặc capacity tối đa từ một snapshot khi hệ đang quá tải, bỏ request hoặc không ổn định.

## 18. Tài nguyên mạng, disk và giới hạn hạ tầng

Bên cạnh CPU/DB:

- Bytes inbound/outbound, bandwidth và network errors.
- Active TCP connections, connection establishment failures, TLS handshake errors.
- Proxy/gateway in-flight và rejected connections.
- Disk utilization, queue depth, I/O latency, fsync/flush delay.
- Storage capacity, inode/volume usage, write failures.
- Cache hit/miss ratio, eviction rate và cache memory usage.
- Upstream API concurrency, quota/rate-limit và open circuit count.

Ví dụ một API trả file lớn có thể bị **network-bound** dù CPU thấp. Một hệ thống ghi event/outbox mỗi request có thể bị **disk fsync latency** dù DB query average nhanh.

Nên đo tài nguyên ở **đúng lớp**: pod, node, service, database, broker, proxy; gộp tất cả thành “resource usage của API” có thể làm mất nguyên nhân.

## 19. Thiết kế metric labels: đủ phân tích nhưng không bùng nổ cardinality

Mỗi tổ hợp label value là một time series. Nếu một metric có 100 routes × 5 methods × 6 status classes × 10 regions × 100.000 user IDs, số series lý thuyết trở nên khổng lồ. Chi phí lưu trữ và query có thể làm hỏng chính hệ observability.

### 19.1. Label thường hợp lý

| Nên cân nhắc | Vì sao |
|---|---|
| `service` | Phân biệt dịch vụ |
| `environment` | Prod/staging |
| `route` theo template | Phân tích operation |
| `method` | GET/POST/PATCH... |
| `status_class` hoặc status code | Phân loại lỗi |
| `region`/`zone` | Xác định vùng ảnh hưởng |
| `deployment_version` với giới hạn cụ thể | So sánh rollout/canary |
| `outcome` hữu hạn | Phân biệt good/bad/unknown |
| `dependency` tên dịch vụ ổn định | Đánh giá upstream |

### 19.2. Label thường không nên dùng trong metric

- `requestId`, `traceId`, `sessionId`.
- `userId`, email, số điện thoại hoặc token.
- `orderId`, `paymentId`, idempotency key.
- URL đầy đủ chứa path dynamic hoặc query.
- IP client, raw User-Agent, error message.
- SQL query có giá trị đầu vào.
- Request/response body hoặc webhook signature.

Để điều tra một request cụ thể, đưa correlation ID vào **log/trace có bảo vệ** thay vì metric labels. Nếu cần phân tích theo khách hàng lớn hoặc tenant, cân nhắc aggregation được cấp quyền, giới hạn số cohort và policy privacy; không tự biến tenant ID vào mọi histogram.

### 19.3. Chống cardinality do route không khớp

Nếu routing framework báo “unmatched route”, dùng nhãn bounded như `route="unmatched"` thay vì dùng raw path. Bot quét hàng triệu URL khác nhau không nên tạo hàng triệu time series mới.

## 20. Logs, metrics và distributed traces bổ sung lẫn nhau

Một tình huống vận hành:

> “5xx của `POST /v1/orders` tăng từ 0,2% lên 4%, p95 tăng từ 300 ms lên 2 giây, chủ yếu sau bản deploy mới.”

Metrics cho biết **mức độ và thời điểm**, logs cho biết **thông điệp/nhánh lỗi**, còn traces cho thấy **đoạn xử lý hoặc dependency nào chậm**.

```mermaid
flowchart TD
  A["Metrics: error rate/p95 tăng"] --> B["Tách route, region, version"]
  B --> C["Chọn trace tương ứng, xem critical path"]
  C --> D["Tìm log theo traceId/requestId có quyền"]
  D --> E["Xác định dependency/state/lock"]
  E --> F["Rollback/giảm tải/khắc phục"]
  F --> G["Kiểm chứng SLI, backlog, side effects hồi phục"]
```

### 20.1. Correlation ID và trace context

Một API có thể trả một request ID an toàn:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
X-Request-ID: req_810_abc
Retry-After: 15

{
  "type": "https://api.example.test/problems/temporarily-unavailable",
  "title": "Dịch vụ tạm thời không khả dụng",
  "status": 503,
  "code": "UPSTREAM_UNAVAILABLE",
  "requestId": "req_810_abc"
}
```

Ví dụ dùng `X-Request-ID` là **quy ước API**, không phải header bắt buộc của HTTP. Nội bộ có thể dùng trace context theo W3C/OTel và propagate qua downstream, nhưng vẫn cần trust boundary và không dùng client-supplied ID để cấp quyền.

### 20.2. Trace sampling cần chính sách

Nếu chỉ sample ngẫu nhiên 1% request, sự cố hiếm có thể không có trace. Có thể cân nhắc:

- Head sampling có kiểm soát để quản lý overhead.
- Tail sampling ưu tiên trace lỗi/latency cao nếu hạ tầng hỗ trợ.
- Exemplars từ histogram tới trace cụ thể khi công cụ cho phép.
- Recording/sampling dựa trên privacy và chi phí.
- Không coi sampled trace counts là request counts toàn hệ thống nếu chưa hiệu chỉnh.

**SLI về tỷ lệ thành công/lỗi nên dựa trên dữ liệu đếm đại diện đầy đủ**, không lấy tỷ lệ từ vài trace được sample vì đó có thể là tập được thiên lệch.

## 21. Bảo mật và quyền riêng tư của dữ liệu observability

Metrics/logs/traces có thể vô tình tiết lộ:

- URL có token trên query string.
- Email hoặc ID người dùng trong route.
- Authorization bearer token.
- Request/response JSON chứa dữ liệu tài chính.
- Tên tài khoản/tenant, IP, cookie và thông tin vị trí.
- Stack trace hoặc internal hostnames có giá trị với attacker.

Các nguyên tắc:

1. **Không đưa PII/secrets vào metric labels.**
2. Redact/sanitize log fields trước lưu trữ; mặc định không log raw payload nhạy cảm.
3. Phân quyền xem dashboard, traces và logs theo nhóm cần thiết.
4. Áp retention và data minimization khác nhau cho metrics tổng hợp, logs chi tiết và traces.
5. Encrypt transport/storage theo tiêu chuẩn tổ chức và kiểm tra truy cập.
6. Không coi ID trace hay request ID là bearer token.
7. Ngăn người gọi từ bên ngoài chèn header để thao túng metric route/tenant.
8. Kiểm tra export tới dịch vụ observability bên thứ ba có phù hợp policy.
9. Khi cần correlation qua tenant, không expose full trace liên tenant cho caller.
10. Test log/trace trong cả đường lỗi, vì exception middleware dễ ghi nguyên request body.

**Mức chi tiết càng cao không đồng nghĩa khả năng quan sát càng tốt** nếu hệ giám sát bị quá tải, không thể truy vấn hoặc vi phạm quyền riêng tư.

## 22. Thiết kế dashboard nhiều tầng

Một dashboard vận hành hữu ích có thể gồm:

### 22.1. Lớp dịch vụ tổng quan

- RPS ingress/gateway và origin, so với baseline.
- Availability/error SLI trong 5 phút, 1 giờ và cửa sổ SLO.
- p50/p95/p99 latency và tỷ lệ request dưới ngưỡng.
- 429, 5xx, timeout/reset theo nguồn quan sát.
- Tổng active in-flight, queue backlog và saturation.
- Phiên bản deploy, thời điểm rollout và vùng ảnh hưởng.

### 22.2. Lớp operation

- Các route có error rate cao nhất **theo tỷ lệ và số lượng**.
- Độ trễ theo route/method, cache hit/miss.
- POST write success vs pending vs terminal failure.
- Số conflict/precondition failures theo rule/code.
- Upstream latency, DB wait và queue time cho operation đó.
- Tỷ lệ retry/idempotency replay.

### 22.3. Lớp resource/dependency

- CPU, throttling, memory, GC, restart/OOM.
- DB connections/locks/query duration.
- Worker pool/queue lag/dead-letter.
- Network/disk/cache saturation.
- Dependency availability và quota.

Một dashboard có hàng trăm biểu đồ nhưng không liên kết được từ triệu chứng tới nguyên nhân vẫn kém hữu ích. Nên có navigation từ **SLI bất thường → operation/region/version → dependency/trace/log**.

## 23. Alert theo triệu chứng người dùng và mức nghiêm trọng

Một cảnh báo tốt cần cho biết:

- **Điều kiện:** SLI nào đang vi phạm, trên tập request nào?
- **Thời gian:** cửa sổ đánh giá và thời gian duy trì?
- **Phạm vi:** service/route/region/cohort?
- **Mức tác động:** bao nhiêu người dùng hoặc operation quan trọng?
- **Hành động:** runbook, người chịu trách nhiệm và đường điều tra?

Ví dụ bảng chính sách minh họa:

| Cảnh báo | Trigger gợi ý | Mục tiêu |
|---|---|---|
| Availability giảm nghiêm trọng | Error budget burn rate vượt ngưỡng trên cửa sổ ngắn và dài | Nhận biết sự cố ảnh hưởng user |
| Tail latency tăng | Tỷ lệ eligible requests quá SLO threshold tăng | Bắt regressions p95/p99 |
| Không có traffic bất thường | Request ingress về 0 trên endpoint phải có traffic | Phát hiện routing/edge outage |
| 429 tăng bất thường | Throttling của client hợp lệ tăng mạnh | Phân biệt abuse với thiếu capacity |
| DB pool saturation | Pending acquire và wait time tăng kéo dài | Dự báo timeout |
| Queue oldest age vượt hạn | Job tồn đọng quá thời gian chấp nhận | SLO async completion |
| DLQ tăng | Worker không xử lý được event | Tránh mất business outcome |
| OOM/restart tăng | Process chết/lặp | Bảo vệ độ tin cậy |
| Observability missing | Scrape/ingestion gap, metric biến mất | Tránh dashboard xanh giả |

### 23.1. Cảnh báo tỷ lệ cần đủ traffic

Ví dụ 1 request lỗi trên tổng 2 request trong 5 phút cho ra error rate 50%, nhưng không nhất thiết cần page on-call ngay. Có thể dùng kết hợp:

- **Tỷ lệ lỗi** để thấy mức chất lượng.
- **Số lỗi tuyệt đối** hoặc traffic tối thiểu để tránh nhiễu.
- **Cửa sổ dài/ngắn** nhằm giảm alert do spike thoáng qua.
- **Business criticality** để quyết định severity dù traffic nhỏ.
- **Synthetic probes** cho endpoint ít traffic nhưng quan trọng.

Không đặt một ngưỡng cố định cho mọi operation.

### 23.2. Burn rate thay vì chỉ “5xx > 1%”

Với SLO 99,9%, lỗi cho phép trên eligible requests là 0,1%. **Burn rate** được hiểu là:

\[
\text{burn rate}
=\frac{\text{observed bad request ratio}}
       {\text{allowed bad request ratio}}.
\]

Nếu trong một khoảng có bad ratio 1% trên cùng tập eligible, burn rate là `1% / 0,1% = 10`. Tức là đang tiêu error budget nhanh gấp 10 lần tốc độ cho phép nếu mức này tiếp diễn.

Một chính sách cảnh báo thực tế thường dùng **multi-window, multi-burn-rate**: cửa sổ ngắn bắt sự cố nhanh, cửa sổ dài xác nhận tác động; một ngưỡng nhẹ hơn trong cửa sổ dài phát hiện suy giảm kéo dài. Giá trị cụ thể phải gắn với SLO window, volume, on-call capacity và mức chấp nhận cảnh báo giả.

## 24. Phân tích tình huống: 5xx tăng và p99 xấu sau deploy

Giả sử 15 phút sau khi triển khai bản server mới:

| Chỉ số | Trước deploy | Sau deploy |
|---|---:|---:|
| RPS origin | 800 | 820 |
| 5xx ratio | 0,2% | 3,5% |
| p50 latency | 90 ms | 110 ms |
| p95 latency | 350 ms | 1,4 s |
| p99 latency | 900 ms | 5,2 s |
| CPU usage | 45% | 48% |
| DB pool active/max | 30/100 | 100/100 |
| p95 DB acquire wait | 20 ms | 1,9 s |

Một nhận định “CPU mới 48%, tăng replica” có thể sai. Tín hiệu mạnh hơn là **DB pool đầy và thời gian chờ kết nối tăng**.

Quy trình điều tra:

1. Xác minh số liệu là từ cùng route/cohort/version, không phải thay traffic mix.
2. Kiểm tra gateway có trả lỗi hoặc reset trước origin không.
3. Tách 5xx theo operation, region, deployment version.
4. Xem trace slow requests: thời gian ở DB acquire/lock/query nào tăng.
5. Kiểm tra thay đổi SQL, transaction scope hoặc dependency pool config của deploy.
6. Nếu phù hợp, giảm rollout/rollback an toàn.
7. Theo dõi 5xx, p95/p99, DB wait và queue backlog trở về baseline.
8. Kiểm tra operation có side effect đang UNKNOWN, tránh retry nhân giao dịch.
9. Viết post-incident analysis, cập nhật test capacity và alert liên quan.

**Metrics chỉ nêu giả thuyết.** Cần log/trace, query plans hoặc bằng chứng runtime để kết luận nguyên nhân, không suy một mình từ tương quan.

## 25. API đọc có cache: chỉ số origin và client có thể rất khác

Một CDN cache 90% request GET danh mục. Khách hàng gửi 10.000 RPS tới edge, origin chỉ nhận 1.000 RPS. Nếu xem origin latency hoặc origin success rate, ta không thấy những lỗi **cache miss/hit/edge response**.

Nên theo dõi:

- Edge request rate và status.
- Cache hit, miss, revalidation và stale serve.
- Origin requests, origin 304 ratio và origin latency.
- Body bytes/egress theo loại response.
- Lỗi cache nhầm variant hoặc unauthorized data.
- Tỷ lệ response hết hạn/không đạt freshness SLO nếu có.
- Sự thay đổi của `Vary`/ETag qua deploy.

`304 Not Modified` là **thành công về revalidation**, không phải lỗi chỉ vì thuộc nhóm 3xx. Ngược lại, cache hit phục vụ dữ liệu riêng tư trái quyền là **thất bại bảo mật nghiêm trọng** dù status là 200 và latency rất thấp.

## 26. Tác vụ dài: đo HTTP acceptance và business completion riêng

Ví dụ một API tạo file báo cáo:

```mermaid
sequenceDiagram
  participant C as Client
  participant A as HTTP API
  participant Q as Queue
  participant W as Worker
  C->>A: POST /reports
  A->>Q: Enqueue job_810
  A-->>C: 202 + Location
  W->>Q: Nhận job_810
  W->>W: Xử lý báo cáo
  W-->>A: Ghi completed/failed
  C->>A: GET /jobs/job_810
  A-->>C: 200 + trạng thái hiện tại
```

Đo ít nhất ba nhóm:

1. **Acceptance SLI**: POST hợp lệ có được tiếp nhận bền vững với response đúng thời hạn?
2. **Completion SLI**: job được chốt thành công trước deadline? Denominator theo **job/operation IDs** chứ không theo số lần poll.
3. **Reconciliation/unknown SLI**: bao nhiêu job quá hạn chưa rõ kết quả, bị kẹt hoặc cần can thiệp?

Một worker thất bại sau 202 không được biến thành một HTTP 500 trên request đã kết thúc từ trước; phải quan sát bằng job state, outbox/webhook events và metrics riêng.

### 26.1. Một operation có thể nhận nhiều lần delivery

Webhook có thể được phát lại. Nếu metric `jobs_completed_total` tăng mỗi lần handler nhận `job.completed`, dashboard sẽ báo hoàn tất nhiều hơn số job thực.

**Chỉ tăng business terminal outcome counter theo transition/idempotent business event đã chốt**, không theo số lần delivery trùng. Có thể có metric riêng `webhook_deliveries_total` và `webhook_duplicates_total` để quan sát retry.

## 27. Thiết kế metric names và instrumentation có kiểm soát

Một bộ metric **do hệ thống tự định nghĩa** có thể gồm:

| Metric minh họa | Loại | Unit/semantics |
|---|---|---|
| `api_http_requests_total` | Counter | HTTP requests/attempts hoàn tất tại origin |
| `api_http_request_duration_seconds` | Histogram | Giây, duration theo route/method |
| `api_http_in_flight_requests` | Gauge | Request đang xử lý tại origin |
| `api_http_timeouts_total` | Counter | Timeout phát hiện ở một lớp chỉ rõ |
| `api_http_retries_total` | Counter | Số attempt retry |
| `api_business_operations_total` | Counter | Terminal outcomes theo business key đã dedup |
| `api_db_pool_in_use` | Gauge | Connections đang dùng |
| `api_db_pool_pending_acquire` | Gauge | Requests đang chờ connection |
| `api_db_acquire_duration_seconds` | Histogram | Thời gian chờ acquire DB connection |
| `api_queue_oldest_age_seconds` | Gauge | Tuổi message chờ lâu nhất |
| `api_jobs_completion_duration_seconds` | Histogram | Giây từ accepted tới terminal outcome |
| `api_dependency_requests_total` | Counter | Outbound attempts theo dependency/outcome |

Đây là **tên giả định để minh họa**, không phải bộ tên metric bắt buộc của OpenTelemetry/Prometheus. Khi dùng instrumentation library cụ thể, cần tuân semantic conventions của phiên bản thư viện đang triển khai để tránh đo hai lần hoặc đổi unit sai.

### 27.1. Ghi metric tại một điểm xác định

Với counter request và histogram duration:

- Chốt khi request **kết thúc theo tiêu chí instrumentation**, gồm cả error/cancellation nếu có thể.
- Dùng monotonic timer để đo duration, không lấy hiệu hai wall-clock timestamps nếu đồng hồ có thể nhảy.
- Không tăng request count cả ở middleware lẫn controller rồi coi là một request.
- Xác định retry attempts và business operations là hai tập riêng.
- Chuẩn hóa route name theo template.
- Nếu metric labels thay đổi qua deploy, cần migration dashboard/alerts tương ứng.

Đối với metrics mất do process crash, cần biết giới hạn đo: request bị kill có thể **không kịp ghi observation tại origin**. Edge/client và restart metrics giúp bổ sung góc nhìn.

## 28. Kiểm thử độ đúng của hệ observability

Instrumented API cũng cần **contract tests cho metrics**, không chỉ functional tests.

| Ca thử | Tình huống | Kỳ vọng |
|---|---|---|
| Request 200 | GET thành công | Counter tăng đúng 1 và duration quan sát được |
| Request 304 | Conditional GET khớp | Tăng nhánh 3xx/success policy, không ghi 304 là error |
| Request 400 | JSON sai | 4xx riêng, không tự tăng 5xx |
| Request 401/403 | Thiếu quyền | Counter auth rejection, không lộ token |
| Request 429 | Rate limit | Nhãn reason đủ tách quota vs overload nếu policy yêu cầu |
| Request 500 | Exception | Server error metric tăng, trace/log tương ứng |
| Timeout ở gateway | Origin có thể không thấy | Gateway/client timeout vẫn được đếm |
| Client cancel | Ngắt kết nối | Có policy về cancellation; không giả thành 200 |
| Request qua CDN | Cache hit | Edge count tăng; origin count có thể không tăng |
| HTTP retry | Một user intent có hai attempts | Request attempt count 2, business operation count 1 |
| ETag revalidation | GET → 304 | Correct method/route/status, body không được gửi |
| Report job 202 → completed | Async workflow | Acceptance và completion metric riêng |
| Webhook duplicate | Giao lại cùng event | Delivery count tăng; terminal outcome không nhân đôi |
| DB pool saturation | Cố ý giữ connection | Pending acquire/wait tăng |
| High cardinality URL | Nhiều order IDs khác nhau | Chỉ một route template label |
| Security | Payload chứa PII/token | Metric labels và logs không chứa secrets |
| Deploy version | Canary vs stable | Phân tách version/region đúng |
| Scrape mất | Ngắt metrics exporter | Alert no-data/ingestion gap nếu cần |
| Low traffic | 0 eligible requests trong cửa sổ | SLI undefined, không tự báo 100% |
| Histogram consistency | Nhiều durations | Bucket cộng dồn, +Inf/count nhất quán |
| Histogram bucket threshold | Duration quanh 500 ms | SLI đúng theo ngưỡng |
| Alert | Burn rate vượt ngưỡng | Cảnh báo đúng severity, có runbook |
| Recovery | Hạ tải/rollback | Dashboard xác nhận error/latency/backlog giảm |
| Multi-instance | Một pod restart/counter reset | Dùng rate/increase đúng loại counter |
| Query sample bias | Trace sampling khác nhau | SLI không lấy trực tiếp sampled trace count |

### 28.1. Chọn kiểm thử theo ba cấp

**Unit/instrumentation test:** kiểm tra metric emitter tăng counter đúng một lần, tên, unit, route template, duration đo bằng monotonic clock và không có high-cardinality labels.

**Integration/load test:** phát một workload có xác định RPS, 4xx/5xx, timeout, latency phân phối; so metric tổng với số attempts/operations và phát hiện coordinated omission.

**End-to-end/production-like test:** chạy qua CDN/gateway, retries và proxy timeouts; kiểm tra cả client-visible failure, cache, auth, trace propagation và bảng điều khiển.

Chỉ kiểm thử metric endpoint có thể scrape thành công **không chứng minh metric đúng ngữ nghĩa**.

## 29. Các anti-pattern thường gặp

**“Tỷ lệ 2xx chính là tỷ lệ thành công nghiệp vụ.”** 202 có thể mới là tiếp nhận; job vẫn có thể thất bại sau đó.

**“Mọi 4xx là lỗi hệ thống.”** 400/401/403 có thể là từ chối đúng; 429 có thể liên quan quota hoặc overload.

**“Mọi 4xx luôn bỏ khỏi SLO.”** Một SDK mới bị server từ chối 422 hàng loạt vẫn có tác động người dùng nghiêm trọng; policy phải theo user journey.

**“5xx thấp chứng minh mọi client khỏe.”** Client timeout/reset có thể không tạo 5xx origin.

**“Tỷ lệ lỗi 0% khi không có request.”** Không có traffic là thiếu dữ liệu, không phải thành công 100%.

**“CPU thấp là không có bottleneck.”** DB pool/queue/network/lock có thể đã bão hòa.

**“p95 của toàn hệ bằng trung bình p95 từng pod.”** Percentile không gộp được theo cách đó.

**“Mean latency đủ để chứng minh hiệu năng.”** Một nhóm nhỏ người dùng có thể chịu p99 rất tệ.

**“Có histogram là không bao giờ sai p99.”** Bucket quá thưa, bỏ request lỗi, sampling hoặc test load sai vẫn làm méo kết quả.

**“Request count bằng số thao tác nghiệp vụ.”** Retry, polling, 304, webhook duplicates làm một ý định tạo nhiều request.

**“Trace sampling 1% đại diện hoàn hảo cho error rate.”** Sampling có thể thiên lệch; dùng counter phù hợp làm SLI.

**“Gắn user ID/order ID lên metric sẽ dễ debug hơn.”** Gây cardinality lớn, chi phí và rủi ro lộ PII.

**“Một endpoint health 200 có thể che lỗi payment.”** Health checks không thay business SLIs.

**“Dashboard xanh nghĩa là đã hết sự cố.”** Backlog, unknown outcomes và khách hàng chưa được đối soát có thể vẫn tồn tại.

**“Retry-After xử lý được mọi timeout.”** Thao tác có side effect cần idempotency và status lookup.

**“Chỉ tăng replica khi latency cao.”** Có thể đẩy thêm tải vào database pool đã bão hòa.

## 30. Bài tập tình huống: dashboard xanh nhưng khách hàng báo lỗi

Một dịch vụ API báo:

- 99,95% request trả `2xx` trong 15 phút.
- p95 HTTP handler latency = 120 ms.
- CPU origin = 30%.
- Khách hàng báo tạo báo cáo mất hàng giờ và nhiều lần không thấy file.

Dữ liệu bổ sung:

```text
POST /v1/reports:
  202 Accepted: 99.9%
  HTTP p95:      70 ms

Queue:
  oldest_message_age: 2 h
  enqueue_rate:       120 jobs/min
  completion_rate:    70 jobs/min

Jobs:
  terminal_success_ratio: 82% (trên các job đã terminal)
  operations_pending_over_deadline: tăng
```

**Câu hỏi:**

1. Tại sao HTTP success rate và handler latency nhìn tốt?
2. Hai SLI nào còn thiếu trên dashboard chính?
3. Vì sao chỉ nhìn `terminal_success_ratio` trên các job đã terminal chưa đủ?
4. Resource/saturation nào nên điều tra?
5. Khi worker bị lỗi, có nên client tự tạo lại báo cáo bằng một idempotency key mới không?

**Hướng trả lời:**

1. HTTP chỉ đo bước tiếp nhận 202, không đo kết quả report generation.
2. Cần job **end-to-end completion within deadline** và queue/job age/overdue rate (hoặc SLI tương đương), đồng thời theo dõi unresolved outcomes.
3. Job còn pending/quá hạn bị loại khỏi mẫu số “đã terminal”; tỷ lệ 82% có thể che backlog cực lớn.
4. Worker concurrency, DB connections, queue lag, retry/DLQ, dependency latency và throttling.
5. Không tự gửi như một ý định mới khi chưa biết trạng thái cũ; dùng operation ID/status endpoint và idempotency/reconciliation.

Bài tập cho thấy **chất lượng request-response và chất lượng tác vụ nghiệp vụ là hai lớp khác nhau**. Hệ thống tốt cần đo cả hai.

## 31. Checklist triển khai đo lường API

- [ ] Đã xác định request attempt, client request và business operation là những đối tượng đếm khác nhau.
- [ ] Có traffic rate theo service, route template, method, region và nguồn ingress/origin.
- [ ] Có bộ phân loại good/bad/eligible rõ cho từng SLI, không chỉ “2xx tốt”.
- [ ] 4xx được tách theo validation, authentication, authorization, conflict và throttling.
- [ ] 429 được phân biệt quota policy với overload khi cần.
- [ ] Timeout/reset/cancel được đo ở tầng phù hợp, kể cả khi origin không có HTTP status.
- [ ] Có metrics riêng cho business success, terminal failed và unknown/pending quá hạn.
- [ ] SLO có đối tượng, điều kiện, cửa sổ và error budget được định nghĩa.
- [ ] Không coi không có traffic là availability 100%.
- [ ] Độ trễ được đo bằng đơn vị và mốc rõ; có p50/p95/p99 hoặc SLI theo ngưỡng.
- [ ] Histogram có buckets phù hợp ngưỡng, không trung bình percentile giữa instance.
- [ ] Các request lỗi, timeout, retry được xét đúng population; không làm đẹp latency bằng bỏ mẫu.
- [ ] Có quan sát gateway latency, origin latency và business completion latency khi cần.
- [ ] Tài nguyên gồm CPU/throttling, memory/GC, DB pool/locks, network/disk, queue và dependencies.
- [ ] Có saturation metrics như pending acquire, queue age và in-flight, không chỉ utilization.
- [ ] Metric labels theo route template, cardinality bounded; không gắn PII/IDs động.
- [ ] Traces/logs kết nối bằng correlation IDs với chính sách bảo mật và retention.
- [ ] Sampling policy được hiểu; SLI không lấy trực tiếp từ tập traces thiên lệch.
- [ ] Dashboard tách operation/cohort, gồm cả critical low-volume operations.
- [ ] Alert theo user impact, error budget/burn rate hoặc điều kiện saturation có runbook.
- [ ] Có giám sát metric ingestion gap, no-data và các phép đo sai.
- [ ] CI/load test kiểm tra đúng số count, histograms, labels và retry/dedup.
- [ ] End-to-end test đi qua gateway/cache/queue để phát hiện điểm đo bị thiếu.
- [ ] Sau sự cố, không chỉ xác nhận 5xx giảm mà còn kiểm tra backlog và business outcomes.
- [ ] Mọi thay đổi tên/label/unit metric được quản lý cùng dashboard/alert migration.

**Kết luận:** Quan sát API đúng nghĩa là đo **điều client và nghiệp vụ thực sự nhận được**, thay vì chỉ đếm response 200 hoặc nhìn CPU. Tỷ lệ thành công/lỗi cần định nghĩa tập đo lường; độ trễ cần nhìn cả **đuôi phân phối và end-to-end path**; tài nguyên phải được quan sát qua **utilization, saturation và lỗi**. Khi metrics liên kết với logs, traces, SLI/SLO và hành động vận hành, các số liệu mới trở thành công cụ bảo đảm độ tin cậy, hiệu năng và chất lượng hợp đồng tích hợp.

### Tài liệu tham khảo

- **Google SRE Book — Monitoring Distributed Systems**: bốn golden signals, quan sát hệ thống và thiết kế cảnh báo. https://sre.google/sre-book/monitoring-distributed-systems/
- **Google SRE Workbook — Alerting on SLOs**: error budget, burn rate và chiến lược cảnh báo theo cửa sổ. https://sre.google/workbook/alerting-on-slos/
- **OpenTelemetry — Concepts/Signals**: metrics, logs, traces và observability instrumentation. https://opentelemetry.io/docs/concepts/signals/
- **OpenTelemetry — Semantic Conventions**: tham khảo quy ước đặt tên đo lường theo giao thức và dịch vụ. https://opentelemetry.io/docs/specs/semconv/
- **Prometheus — Histograms and Summaries**: histogram, quantiles, aggregation và lựa chọn buckets. https://prometheus.io/docs/practices/histograms/
- **Prometheus — Query functions**: `rate`, `histogram_quantile` và hàm tính từ counters. https://prometheus.io/docs/prometheus/latest/querying/functions/
- **RFC 9110 — HTTP Semantics**: status codes, methods, caching validators và ý nghĩa 202/304/4xx/5xx. https://www.rfc-editor.org/rfc/rfc9110
- **W3C Trace Context**: truyền context giữa các thành phần trong distributed tracing. https://www.w3.org/TR/trace-context/
- **OWASP Logging Cheat Sheet**: bảo vệ thông tin nhạy cảm và xây application logging an toàn. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
