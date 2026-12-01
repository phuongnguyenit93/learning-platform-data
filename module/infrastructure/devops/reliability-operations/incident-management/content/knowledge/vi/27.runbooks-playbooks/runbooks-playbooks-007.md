# Bổ sung truy vấn, dashboard và liên kết đến dữ liệu cần tra cứu

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Runbook và playbook

Một runbook chỉ hữu ích khi người trực có thể nhanh chóng tìm được dữ liệu cần thiết để xác minh triệu chứng, đánh giá ảnh hưởng và chọn bước tiếp theo. Hướng dẫn như “kiểm tra latency”, “xem log checkout” hoặc “mở dashboard payment” chưa đủ nếu người thực hiện không biết phải mở ở đâu, chọn khoảng thời gian nào, lọc theo service/region nào và dấu hiệu nào cần chú ý.

Bổ sung truy vấn, dashboard và liên kết dữ liệu giúp biến runbook từ danh sách chỉ dẫn chung thành một công cụ có thể thao tác. Mỗi tham chiếu cần giải thích **dữ liệu trả lời câu hỏi gì, cách truy cập và lọc ra sao, giới hạn của phép đo, cách diễn giải kết quả và việc cần làm khi dữ liệu không khả dụng**.

Trong năng lực quản lý sự cố dịch vụ, runbook hỗ trợ phát hiện, phân cấp ảnh hưởng, điều phối Incident Command, điều tra, giảm thiểu và xác nhận khôi phục. Truy vấn và dashboard cần phục vụ những quyết định đó, đồng thời tuân thủ quyền truy cập, an toàn production, bảo mật và khả năng tái lập kết quả.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Xác định câu hỏi vận hành mà một truy vấn hoặc dashboard cần trả lời.
2. Chọn nguồn dữ liệu phù hợp: metrics, logs, traces, deployment events, SLO, synthetic monitoring hoặc dữ liệu nghiệp vụ.
3. Viết truy vấn có bộ lọc, khoảng thời gian, đơn vị và giới hạn rõ ràng.
4. Bổ sung liên kết dashboard và deep link có ngữ cảnh để người trực mở đúng dữ liệu.
5. Giải thích cách đọc kết quả, dấu hiệu bất thường và giới hạn của dữ liệu.
6. Thiết kế truy vấn an toàn, ưu tiên đọc, tránh truy vấn quá rộng hoặc làm quá tải hệ thống quan sát.
7. Kiểm thử và duy trì truy vấn, dashboard, liên kết theo version và ownership.
8. Tạo một mục runbook có thể được người khác sử dụng trong tình huống incident mà không cần hỏi tác giả.

## 2. Tư duy thiết kế: bắt đầu từ câu hỏi vận hành

Không nên thêm một truy vấn chỉ vì nó hữu ích về mặt kỹ thuật. Trước tiên hãy xác định người trực cần đưa ra quyết định nào và dữ liệu nào có thể hỗ trợ quyết định đó.

| Câu hỏi vận hành | Dữ liệu cần tra cứu | Cách dùng trong runbook |
|---|---|---|
| Dịch vụ có thực sự lỗi không? | Request rate, error rate, synthetic result, logs | Xác nhận triệu chứng bằng nguồn độc lập |
| Ai hoặc khu vực nào bị ảnh hưởng? | Metrics theo region, tenant tier, endpoint, client version | Xác định phạm vi và severity |
| Lỗi bắt đầu khi nào? | Alert history, deployment/config events, time series | Dựng timeline và đối chiếu thay đổi |
| Request thất bại ở đâu? | Distributed traces, correlated logs | Khoanh vùng service hoặc dependency |
| Hệ thống có bị bão hòa không? | CPU, memory, queue depth, connection pool, saturation | Phân biệt quá tải với lỗi logic |
| SLO có bị ảnh hưởng không? | SLI, error budget burn, availability window | Ưu tiên theo tác động dịch vụ |
| Mitigation có hiệu quả không? | Error/latency trend, synthetic, business outcome | Đánh giá sau thay đổi |
| Đã khôi phục chưa? | SLI, synthetic, real-user signals, backlog | Xác nhận phục hồi trên phạm vi cần thiết |

Một truy vấn cần có mục đích rõ. Ví dụ, truy vấn 5xx theo service giúp tìm nơi có triệu chứng, nhưng không tự chứng minh service đó là nguyên nhân. Runbook cần nói rõ dữ liệu đó được dùng để xác nhận điều gì và điều gì vẫn cần kiểm tra.

### Liên kết câu hỏi với quyết định

Có thể lập bảng traceability nhỏ:

| Decision point | Câu hỏi | Query/dashboard | Kết quả mong đợi |
|---|---|---|---|
| Xác minh alert | Error rate có tăng so với baseline? | Request error dashboard | Tỷ lệ, số request và khoảng thời gian |
| Khoanh vùng | Lỗi tập trung ở region nào? | Regional breakdown | Phân bố theo region |
| Điều tra dependency | Span nào chiếm thời gian hoặc timeout? | Trace search | Downstream span và trace ID |
| Đánh giá mitigation | Lỗi có giảm sau thay đổi? | Before/after dashboard | Xu hướng cùng thang thời gian |
| Xác nhận recovery | Hành trình người dùng hoạt động? | Synthetic journey | Kết quả kiểm thử ở các vị trí liên quan |

## 3. Chọn đúng nguồn dữ liệu

Runbook nên tham chiếu nguồn dữ liệu theo câu hỏi cần trả lời, không mặc định dashboard metrics là đủ.

| Nguồn | Dùng để trả lời | Giới hạn cần nêu |
|---|---|---|
| **Metrics** | Xu hướng, tỷ lệ, lưu lượng, latency, saturation | Có thể aggregate, thiếu label, scrape gap hoặc mẫu ít |
| **Logs** | Exception, request ID, mã lỗi, thông điệp ứng dụng | Sampling, ingest delay, retention, thiếu correlation |
| **Traces** | Đường đi request, span chậm, dependency timeout | Sampling, propagation thiếu, trace không đại diện toàn bộ traffic |
| **Deployment/config events** | Phiên bản và thay đổi theo thời gian | Tương quan thời gian không chứng minh quan hệ nhân quả |
| **SLO/SLI** | Mức độ ảnh hưởng tới cam kết dịch vụ | Cần hiểu cửa sổ đo và cách tính |
| **Synthetic monitoring** | Hành trình kiểm thử từ vị trí xác định | Chỉ đại diện kịch bản, tài khoản và runner đã cấu hình |
| **RUM/client telemetry** | Trải nghiệm thực theo client và phân đoạn | Phụ thuộc SDK, sampling, consent và chất lượng dữ liệu |
| **Business/transaction data** | Trạng thái đơn hàng, giao dịch, backlog nghiệp vụ | Nhạy cảm; phải kiểm soát quyền và tránh lộ dữ liệu cá nhân |
| **Platform/cloud events** | Node, pod, network, database, queue và provider health | Metric có thể khác nhau theo nền tảng và phiên bản |

Khi có thể, đối chiếu ít nhất hai nguồn có cách thu thập độc lập. Hai biểu đồ lấy từ cùng một metric không phải hai xác nhận độc lập. Nếu nguồn chính mất dữ liệu, runbook cần chỉ ra nguồn thay thế và cách ghi nhận observability gap.

## 4. Cấu trúc chuẩn cho một truy vấn trong runbook

Mỗi truy vấn nên có đủ thông tin để người khác hiểu, chạy lại và diễn giải. Có thể dùng cấu trúc sau:

| Trường | Nội dung cần ghi |
|---|---|
| **Tên / ID** | Tên ngắn và định danh ổn định của truy vấn |
| **Mục đích** | Câu hỏi vận hành cần trả lời |
| **Nguồn** | Hệ thống metrics/logs/traces/database nào |
| **Phạm vi mặc định** | Environment, service, region, namespace, endpoint |
| **Tham số** | Khoảng thời gian, label, tenant tier hoặc request ID |
| **Query** | Truy vấn có thể chạy lại |
| **Ý nghĩa kết quả** | Đơn vị, aggregation, mẫu số, percentile |
| **Dấu hiệu cần chú ý** | Ngưỡng, baseline hoặc thay đổi bất thường |
| **Giới hạn** | Sampling, cardinality, stale data, low sample count |
| **Hành động tiếp theo** | Query nào mở tiếp hoặc ai cần được gọi |
| **Owner** | Nhóm chịu trách nhiệm duy trì |
| **Last validated** | Lần kiểm tra gần nhất và version hệ thống |

Không để truy vấn đứng riêng mà không có mục đích và cách đọc. Người trực cần biết khi nào kết quả có ý nghĩa, khi nào không đủ dữ liệu và khi nào cần dừng để hỏi owner.

## 5. Viết truy vấn metrics có phạm vi và đơn vị rõ ràng

Ví dụ dưới đây dùng cú pháp PromQL và tên metric minh họa. Cần thay tên metric, label và service bằng những gì hệ thống thực tế đang xuất.

### 5.1. Request error rate theo service

~~~promql
sum by (service, region) (
  rate(http_requests_total{environment="production", status=~"5.."}[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(http_requests_total{environment="production"}[5m])
  ),
  1e-9
)
~~~

Truy vấn trả về tỷ lệ response 5xx theo service và region trong cửa sổ 5 phút. Khi diễn giải, xem cùng request rate và số request tuyệt đối. Nếu lưu lượng rất thấp, tỷ lệ có thể dao động mạnh. Một metric chỉ đếm lỗi không có mẫu số không đủ để kết luận tỷ lệ lỗi.

**Cần ghi trong runbook:**

- Label status có phản ánh đúng response code không.
- Request bị retry hoặc bị hủy có được tính không.
- Health check và traffic nội bộ có được loại trừ không.
- Query có đủ series mới và đúng environment không.
- Baseline hoặc SLO nào được dùng để đánh giá.

### 5.2. Request latency p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Truy vấn này chỉ phù hợp nếu service xuất histogram bucket đúng chuẩn. Ghi đơn vị là giây, cửa sổ đo và số request. Percentile trong cửa sổ ít mẫu có thể không ổn định; cần đối chiếu traffic và phân bố latency.

### 5.3. Saturation hoặc backlog

Ví dụ truy vấn queue depth nếu metric thực tế có tên và label tương ứng:

~~~promql
max by (queue, region) (
  queue_messages_ready{environment="production"}
)
~~~

Giải thích queue depth có thể tăng do consumer chậm, producer tăng tải hoặc downstream không xử lý kịp. Cần xem thêm processing rate, oldest message age và consumer health. Một con số backlog đơn lẻ không đủ để kết luận nguyên nhân.

### Nguyên tắc cho metrics

- Dùng rate/increase đúng với loại metric counter; kiểm tra counter reset.
- Tổng hợp theo chiều cần điều tra, không thêm label không cần thiết.
- Giữ đơn vị rõ ràng: giây, byte, request/second, phần trăm.
- Ghi cửa sổ thời gian và độ trễ dữ liệu.
- Tránh query có cardinality quá cao, nhất là label chứa request ID hoặc user ID.
- Không coi missing series là zero.
- Không sao chép ngưỡng cảnh báo chung nếu service có SLO và baseline riêng.

## 6. Truy vấn logs và traces để khoanh vùng

### 6.1. Log query có bộ lọc cụ thể

Ví dụ LogQL minh họa với Loki:

~~~logql
{environment="production", service="checkout-api"}
  |= "timeout"
  | json
  | line_format "{{.timestamp}} {{.level}} {{.trace_id}} {{.message}}"
~~~

Runbook cần giải thích:

- Chọn đúng environment và service.
- Chọn khoảng thời gian quanh mốc alert hoặc trace.
- Tìm theo mã lỗi hoặc correlation ID khi đã có.
- Kiểm tra log có bị sampling, drop hoặc ingest delay không.
- Không đưa payload chứa dữ liệu cá nhân, token hoặc secret vào truy vấn hay báo cáo.

Không bắt đầu bằng truy vấn toàn bộ log của mọi service nếu chưa có lý do. Mở rộng phạm vi từng bước khi bằng chứng chỉ ra dependency hoặc service liên quan.

### 6.2. Trace search

Runbook nên cung cấp các thuộc tính tìm kiếm phổ biến:

- Service name.
- Operation/route.
- Status hoặc error flag.
- Region và environment.
- Trace ID hoặc request ID.
- Khoảng thời gian.
- Downstream service.

Khi đã có một trace lỗi, mở trace waterfall để xem span cha/con, duration, status, retry và dependency. Ghi rõ sampling rate và việc thiếu trace không chứng minh request không đi qua service.

### 6.3. Liên kết giữa metrics, logs và traces

Nếu hệ thống hỗ trợ exemplars hoặc correlation ID, runbook nên chỉ cách đi từ spike trên metric tới trace mẫu rồi tới log liên quan. Không giả định mọi nền tảng đều hỗ trợ liên kết tự động. Ghi đường đi thủ công nếu cần:

1. Xác định time window và service/region trên dashboard.
2. Chọn một request lỗi hoặc trace ID có thể truy cập.
3. Mở trace và xác định span có lỗi hoặc duration bất thường.
4. Dùng trace ID/request ID tìm log tương ứng.
5. Đối chiếu event time, ingest time và deployment/config event.
6. Ghi evidence link vào incident ticket theo quyền truy cập.

## 7. Truy vấn dữ liệu nghiệp vụ an toàn

Trong một số incident, metrics kỹ thuật không đủ để xác nhận tác động. Ví dụ, API trả timeout nhưng cần biết giao dịch có được xử lý ở provider hay chưa. Khi đó runbook có thể tham chiếu truy vấn nghiệp vụ, nhưng phải giới hạn quyền và phạm vi dữ liệu.

Ví dụ SQL chỉ đọc, minh họa với bảng giao dịch giả định:

~~~sql
SELECT
    status,
    COUNT(*) AS transaction_count
FROM payment_transactions
WHERE created_at >= :window_start
  AND created_at < :window_end
  AND region = :region
GROUP BY status
ORDER BY transaction_count DESC;
~~~

Các tham số cần được bind qua công cụ được phê duyệt. Không nối chuỗi đầu vào trực tiếp vào SQL. Truy vấn cần có time range và partition/filter phù hợp để tránh quét toàn bộ bảng.

**Không đưa truy vấn ghi hoặc sửa dữ liệu vào mục tra cứu thông thường.** Nếu cần reconciliation, update hoặc replay, phải có runbook riêng với quyền, phê duyệt, backup/rollback, kiểm tra trước/sau và người chịu trách nhiệm. Không chạy SELECT trên dữ liệu nhạy cảm nếu người trực không có quyền hoặc không cần xem các trường đó.

## 8. Thiết kế dashboard phục vụ quyết định

Dashboard tốt không phải dashboard có nhiều panel nhất. Nó cần giúp người trực trả lời một câu hỏi trong thời gian ngắn, hiểu phạm vi dữ liệu và mở tiếp bằng chứng liên quan.

### Bố cục dashboard gợi ý

| Khu vực | Panel nên có | Mục đích |
|---|---|---|
| **Service health** | Availability, error rate, request rate | Xác minh sức khỏe tổng thể |
| **Latency** | p50/p95/p99, phân bố theo endpoint | Xác định loại request chậm |
| **Traffic** | Request rate theo route/region | Hiểu mẫu số và phân đoạn |
| **Saturation** | CPU, memory, connection pool, queue age | Phát hiện tài nguyên hoặc hàng đợi bị nghẽn |
| **Dependencies** | Downstream error/latency, provider status | Khoanh vùng phụ thuộc |
| **Deployments** | Release/config/feature flag annotations | Đối chiếu thay đổi |
| **User journey** | Synthetic, RUM hoặc business success | Kiểm tra trải nghiệm thực |
| **SLO** | Error budget, burn rate, availability window | Ưu tiên theo mức tác động |

Không nhất thiết đưa tất cả vào một dashboard. Có thể tạo dashboard tổng quan và dashboard chuyên sâu cho từng dependency, miễn là runbook chỉ rõ khi nào cần mở từng trang.

### Biến dashboard cần chuẩn hóa

Các biến thường hữu ích:

- Environment.
- Service.
- Region/cluster.
- Namespace/workload.
- Endpoint hoặc operation.
- Version/release.
- Time range.

Giá trị mặc định nên an toàn và hữu ích cho incident, ví dụ production và khoảng thời gian gần nhất theo chính sách. Không mặc định một region cụ thể nếu service chạy nhiều vùng. Cần cho phép người trực mở rộng phạm vi khi triệu chứng vượt khỏi phân đoạn ban đầu.

### Panel phải có ngữ nghĩa

Mỗi panel nên có:

- Tên mô tả rõ điều đang đo.
- Đơn vị và aggregation.
- Cửa sổ thời gian hoặc percentile.
- Legend phân biệt các series.
- Baseline, SLO hoặc ngưỡng nếu có căn cứ.
- Chú thích khi metric thay đổi định nghĩa.
- Liên kết hoặc hướng dẫn tới nguồn chi tiết hơn.

Panel có tiêu đề “Errors” nhưng không cho biết mã lỗi, service hoặc mẫu số sẽ dễ dẫn đến diễn giải sai.

## 9. Tạo liên kết tới dashboard và dữ liệu

Một runbook nên dùng liên kết có ngữ cảnh, không chỉ liệt kê URL. Với mỗi link, ghi tên, mục đích, phạm vi, owner và điều kiện truy cập.

| Trường | Ví dụ nội dung |
|---|---|
| Tên liên kết | Checkout service health |
| Mục đích | Kiểm tra error rate, latency và traffic |
| Hệ thống | Dashboard observability nội bộ |
| Phạm vi mặc định | Production, checkout-api |
| Tham số hỗ trợ | Region, endpoint, version, time range |
| Quyền truy cập | Nhóm on-call và service owner |
| Owner | Checkout SRE |
| Fallback | Metrics explorer với query ID đã lưu |
| Last validated | Ngày kiểm tra link và dashboard |

### Deep link có tham số

Nếu nền tảng hỗ trợ URL variables, tạo link mở sẵn service, environment và time range. Tuy nhiên:

- Chỉ dùng tham số được nền tảng hỗ trợ chính thức.
- Không ghép URL bằng cách đoán cú pháp hoặc hardcode token.
- Tránh đưa email, user ID, access token hoặc dữ liệu nhạy cảm vào query string.
- Không dùng link có session hoặc quyền truy cập của người tạo.
- Kiểm tra link mở đúng dashboard và filter trên tài khoản của người trực.
- Nếu link chứa thời gian tuyệt đối, ghi rõ timezone và cập nhật theo hướng dẫn.

Nếu nền tảng không hỗ trợ deep link động, cung cấp dashboard gốc cùng hướng dẫn chọn filter. Không tạo một URL giả định rồi coi đó là đường dẫn vận hành hợp lệ.

### Liên kết tới các nguồn khác

Runbook có thể tham chiếu:

- Alert definition và notification history.
- Dashboard overview và dashboard dependency.
- Log search đã lưu.
- Trace search hoặc trace explorer.
- SLO report và error budget.
- Deployment/change history.
- Service catalog và ownership.
- Runbook liên quan, vendor status hoặc support case.

Mỗi liên kết cần có fallback nếu hệ thống đích không khả dụng hoặc người trực không có quyền.

## 10. Mẫu mục tra cứu dữ liệu trong runbook

Một mục tiêu chuẩn có thể trình bày như sau:

~~~yaml
lookup_id: RB-LOOKUP-CHECKOUT-01
title: "Kiểm tra error rate checkout theo region"
purpose: "Xác minh phạm vi lỗi và xu hướng request 5xx"
source:
  type: metrics
  platform: "Prometheus-compatible"
scope:
  environment: production
  service: checkout-api
  group_by:
    - region
parameters:
  time_range: "15m mặc định; mở rộng theo timeline incident"
  step: "Theo độ phân giải dashboard"
query_reference: "Query library: checkout.error_rate.by_region"
dashboard:
  name: "Checkout service health"
  link: "Link nội bộ được quản lý trong catalog"
interpretation:
  expected: "So sánh error rate, request count và baseline"
  caution: "Không kết luận nguyên nhân từ metric này"
next_lookup:
  - "Tìm trace lỗi theo region và time window"
  - "Đối chiếu deployment/config events"
limitations:
  - "Series có thể stale hoặc thiếu scrape"
  - "Low traffic làm tỷ lệ biến động"
owner: "Checkout SRE"
last_validated: "YYYY-MM-DD"
fallback: "Mở metrics explorer và chạy query reference"
~~~

Các trường trên là mẫu cấu trúc để đưa vào quy ước runbook của tổ chức. Đường dẫn nội bộ, query ID và tên nền tảng phải được thay bằng giá trị đã xác minh.

## 11. Cách hướng dẫn người trực diễn giải kết quả

Runbook không nên chỉ nói “chạy query”. Nó cần nói điều gì được xem là bình thường, dấu hiệu nào cần chú ý và hành động tiếp theo là gì.

Ví dụ với error rate:

1. Kiểm tra query trả dữ liệu mới và đúng production.
2. So sánh error rate với baseline hoặc SLO.
3. Xem request count để tránh kết luận từ mẫu quá nhỏ.
4. Phân đoạn theo region và endpoint.
5. Nếu một region bất thường, mở trace/log tương ứng.
6. Nếu nhiều region cùng bất thường, kiểm tra dependency dùng chung và deployment/config events.
7. Nếu dữ liệu thiếu, ghi observability gap và dùng nguồn thay thế.

Không ghi một ngưỡng số học chung cho mọi service nếu chưa được xác nhận bởi SLO hoặc alert policy. Nếu ngưỡng được dùng để ra quyết định severity, dẫn tới nguồn chính thức và ghi người chịu trách nhiệm duy trì.

### Tránh diễn giải sai

- Error rate tăng không tự chứng minh service phát sinh nguyên nhân.
- CPU cao không tự chứng minh người dùng bị ảnh hưởng.
- Dashboard xanh không chứng minh mọi tenant/region khỏe.
- Không có log không có nghĩa request không lỗi.
- Không có trace có thể do sampling hoặc propagation thiếu.
- Dữ liệu missing không được thay bằng zero.
- Mitigation có tương quan với error giảm cần được kiểm tra trên cùng phạm vi và cửa sổ thời gian.

## 12. An toàn, quyền truy cập và hiệu năng truy vấn

Truy vấn được đặt trong runbook có thể được người trực chạy trong lúc áp lực cao. Vì vậy cần thiết kế theo nguyên tắc an toàn.

### Quyền và dữ liệu

- Ưu tiên quyền read-only và least privilege.
- Dùng tài khoản cá nhân hoặc cơ chế truy cập được kiểm soát, không chia sẻ credential.
- Không nhúng secret, token hoặc session vào URL, query hay tài liệu.
- Hạn chế dữ liệu cá nhân; dùng ID tham chiếu khi đủ.
- Ghi rõ nguồn cần quyền đặc biệt và cách yêu cầu quyền.
- Không đưa truy vấn sửa dữ liệu vào phần tra cứu read-only.

### Hiệu năng và giới hạn

- Luôn có time range mặc định.
- Lọc theo environment, service và phạm vi liên quan.
- Tránh quét log hoặc bảng dữ liệu toàn cục khi chưa cần.
- Giới hạn số dòng, số series và cardinality.
- Dùng aggregation phù hợp và tránh group-by các trường có giá trị gần như duy nhất.
- Không chạy query nặng lặp lại liên tục trong lúc hệ thống đang quá tải.
- Nếu query làm tăng tải, dừng và escalates tới owner dữ liệu.

### Bảo vệ hành động

Nếu kết quả truy vấn dẫn tới thao tác mitigation, runbook phải tách rõ bước đọc dữ liệu với bước thay đổi hệ thống. Bước thay đổi cần quyền, phê duyệt, pre-check, post-check, stop condition và rollback theo chính sách.

## 13. Kiểm thử truy vấn, dashboard và link trước khi phát hành

Không nên coi một query chạy được trên máy tác giả là đã sẵn sàng cho người trực.

### Checklist kiểm thử

1. Chạy với dữ liệu đại diện cho bình thường và bất thường.
2. Kiểm tra đúng environment, service, region và time range.
3. Xác minh đơn vị, aggregation, mẫu số và label.
4. So sánh kết quả với nguồn độc lập hoặc known event.
5. Kiểm tra khi không có dữ liệu, stale data hoặc low traffic.
6. Kiểm tra link trên tài khoản có quyền của on-call.
7. Xác minh biến dashboard và time range được giữ đúng.
8. Đo thời gian tải và mức tài nguyên truy vấn.
9. Kiểm tra không có secret hoặc dữ liệu nhạy cảm trong link.
10. Ghi người kiểm thử, ngày, kết quả và version.

### Kiểm tra link định kỳ

Link có thể hỏng khi dashboard được đổi tên, folder chuyển, quyền truy cập thay đổi hoặc query bị xóa. Owner cần kiểm tra link định kỳ và sau các thay đổi nền tảng. Nếu link không còn hợp lệ, cập nhật fallback và ghi revision.

Không nên chỉ kiểm tra HTTP status. Một link có thể trả trang thành công nhưng mở sai dashboard hoặc sai filter. Cần kiểm tra nội dung và quyền truy cập thực tế.

## 14. Quản lý phiên bản và ownership

Query và dashboard là một phần của sản phẩm vận hành. Chúng cần có owner, quy trình review và lịch sử thay đổi.

| Hoạt động | Trách nhiệm gợi ý |
|---|---|
| Viết query | Service/observability owner |
| Review ngữ nghĩa metric | Người sở hữu instrumentation |
| Review hiệu năng | Metrics/log platform owner |
| Review quyền truy cập | Data/platform/security owner theo policy |
| Kiểm tra runbook link | Runbook owner |
| Xác minh trong diễn tập | On-call và incident manager |
| Cập nhật khi service đổi | Service owner chịu trách nhiệm thông báo |

Khi metric đổi tên, label đổi, service được tách/gộp hoặc dashboard di chuyển, phải kiểm tra mọi runbook tham chiếu. Không để query cũ chạy nhưng trả kết quả sai mà không báo lỗi.

Một thay đổi có thể ghi:

- Query ID và version.
- Lý do thay đổi.
- Metric/label mới và cũ.
- Phạm vi bị ảnh hưởng.
- Kết quả test.
- Reviewer và ngày phê duyệt.
- Các runbook/dashboard cần cập nhật.

## 15. Ví dụ thực hành: runbook điều tra checkout 5xx

Giả sử người trực nhận alert 5xx tại checkout. Runbook có thể tổ chức tra cứu theo trình tự:

| Thứ tự | Mục tra cứu | Mục tiêu | Kết quả dẫn tới |
|---|---|---|---|
| 1 | Checkout service health dashboard | Xác nhận error rate, traffic và latency | Nếu lỗi có thật, ghi time window và region |
| 2 | Error rate query by region | Tìm phạm vi bất thường | Chọn region/endpoint cần điều tra |
| 3 | Trace search checkout timeout | Xem downstream span | Xác định dependency có dấu hiệu lỗi |
| 4 | Logs by trace ID | Kiểm tra exception và retry | Ghi evidence ID |
| 5 | Deployment/config dashboard | Đối chiếu thay đổi gần thời điểm lỗi | Tạo hypothesis, không kết luận chỉ từ tương quan |
| 6 | SLO/error budget view | Đánh giá mức tác động | Hỗ trợ severity theo policy |
| 7 | Synthetic checkout journey | Kiểm tra hành trình người dùng | Xác minh trên các vị trí phù hợp |
| 8 | Recovery dashboard | Theo dõi sau mitigation | Xác nhận xu hướng và phạm vi phục hồi |

Trong runbook, mỗi dòng phải có link đã kiểm tra, filter mặc định, owner và fallback. Nếu link chỉ mở trang tổng quan, hướng dẫn người trực chọn đúng service, region và time range.

### Ghi nhận kết quả vào incident ticket

Ví dụ cách ghi:

- Fact: error rate checkout tăng tại region A trong cửa sổ 5 phút; có tổng request và tỷ lệ đi kèm.
- Evidence: query ID, dashboard link và thời điểm truy vấn.
- Fact: 8 trace lỗi có timeout ở downstream payment adapter.
- Limitation: trace sampling không đại diện toàn bộ request.
- Hypothesis: dependency payment có thể góp phần gây timeout.
- Next step: payment owner kiểm tra outbound latency và provider status.

Không ghi “payment adapter là root cause” chỉ vì trace cho thấy span này timeout. Query và dashboard cung cấp bằng chứng để điều tra; chúng không thay thế phân tích nguyên nhân.

## 16. Những lỗi thường gặp khi thêm query và link

| Lỗi | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Ghi “xem dashboard” mà không có link hoặc tên | Người trực mất thời gian tìm | Ghi tên, mục đích, link và fallback |
| Query không có time range | Truy vấn rộng, chậm hoặc kết quả khó hiểu | Đặt cửa sổ mặc định và cách mở rộng |
| Không nêu đơn vị hoặc mẫu số | Diễn giải sai metric | Ghi đơn vị, aggregation và request count |
| Dùng query toàn cục ngay từ đầu | Nhiều nhiễu và có thể tạo tải lớn | Lọc theo service/environment rồi mở rộng |
| Hardcode token vào link | Rò rỉ quyền truy cập | Dùng cơ chế đăng nhập và quyền chuẩn |
| Dùng link của tài khoản tác giả | On-call không mở được | Test bằng quyền nhóm trực |
| Không có fallback | Mất dữ liệu khi nền tảng chính lỗi | Ghi query explorer hoặc nguồn thay thế |
| Dashboard nhiều panel nhưng thiếu ngữ nghĩa | Tăng thời gian đọc và nhầm lẫn | Đặt tên, đơn vị, scope và annotation |
| Không kiểm thử low traffic/stale data | Kết luận sai khi incident xảy ra | Kiểm tra missing, stale và mẫu ít |
| Không cập nhật sau đổi metric | Runbook trả dữ liệu sai | Gắn owner, version và lịch kiểm tra |
| Dùng query tra cứu để sửa dữ liệu | Có thể gây thêm sự cố | Tách read-only lookup khỏi change procedure |

## 17. Bài tập tự kiểm tra

**Câu 1.** Runbook ghi “mở dashboard errors” nhưng không có link, filter hay đơn vị. Cần bổ sung gì?

**Gợi ý:** Tên và link đã xác minh, mục đích, environment/service/region mặc định, time range, đơn vị, mẫu số, cách đọc và fallback.

**Câu 2.** Query 5xx theo service tăng mạnh nhưng request count chỉ có hai request. Có thể kết luận outage diện rộng không?

**Gợi ý:** Chưa. Ghi số lượng và tỷ lệ, kiểm tra synthetic, RUM hoặc nguồn độc lập, mở rộng time window và phân đoạn. Không dùng tỷ lệ từ mẫu quá nhỏ như bằng chứng duy nhất.

**Câu 3.** Dashboard link mở được nhưng filter service đang trỏ tới staging. Coi link đã kiểm thử thành công chưa?

**Gợi ý:** Chưa. Kiểm tra nội dung dashboard và filter thực tế, không chỉ kiểm tra trang tải được. Cập nhật link và test trên tài khoản on-call.

**Câu 4.** Không tìm thấy log cho trace ID. Có thể kết luận request không tạo log không?

**Gợi ý:** Không. Kiểm tra sampling, log ingestion delay, retention, correlation propagation và query filter. Ghi giới hạn và dùng nguồn khác nếu cần.

**Câu 5.** Một truy vấn SQL cần xem trạng thái giao dịch. Có nên đưa quyền UPDATE vào cùng mục tra cứu không?

**Gợi ý:** Không. Mục tra cứu nên dùng quyền read-only và tham số bind an toàn. Reconciliation hoặc thay đổi dữ liệu cần quy trình riêng với quyền, phê duyệt, pre-check, post-check và rollback.

## 18. Checklist hoàn tất mục tra cứu trong runbook

- [ ] Mỗi query gắn với một câu hỏi và quyết định vận hành cụ thể.
- [ ] Nguồn dữ liệu, environment, service, region và time range được nêu rõ.
- [ ] Query có đơn vị, aggregation, mẫu số và giới hạn dữ liệu.
- [ ] Có hướng dẫn diễn giải và bước tiếp theo.
- [ ] Có lưu ý về stale data, missing series, sampling và low traffic.
- [ ] Dashboard có tên, link đã xác minh, biến và filter mặc định.
- [ ] Deep link không chứa credential hoặc dữ liệu nhạy cảm.
- [ ] Người trực có quyền truy cập; có fallback nếu nguồn chính không khả dụng.
- [ ] Query không tạo cardinality hoặc tải không cần thiết.
- [ ] Truy vấn nghiệp vụ dùng quyền read-only và tham số an toàn.
- [ ] Bước thay đổi dữ liệu/hệ thống được tách khỏi bước tra cứu.
- [ ] Query, dashboard và link có owner cùng ngày kiểm tra gần nhất.
- [ ] Đã test với dữ liệu bình thường, bất thường, thiếu và stale.
- [ ] Version và lịch sử thay đổi được lưu.
- [ ] Runbook được kiểm tra lại trong diễn tập hoặc review vận hành.

**Đầu ra của một mục tra cứu tốt** là đường đi rõ ràng từ câu hỏi vận hành tới nguồn dữ liệu, truy vấn, cách diễn giải và quyết định tiếp theo. Người trực có thể mở đúng dashboard, chạy đúng query, hiểu giới hạn kết quả và ghi evidence vào incident mà không phải đoán tên metric hoặc tìm kiếm thủ công giữa nhiều hệ thống.
