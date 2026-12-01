# Phân biệt cảnh báo chỉ số, cảnh báo nhật ký và sự kiện đám mây

Một API có thể chậm dần trong nhiều phút trước khi trả lỗi; một dòng log có thể ghi nhận ngay lỗi xác thực; một nhà cung cấp cloud có thể phát sự kiện cho biết một vùng đang suy giảm hoặc một tài nguyên vừa bị thay đổi. Cả ba đều là tín hiệu vận hành, nhưng chúng mô tả những điều khác nhau và có độ trễ, độ tin cậy, phạm vi cũng như cách xử lý khác nhau. Nếu gom tất cả thành một loại alert, đội trực dễ bỏ lỡ tín hiệu quan trọng, nhận notification trùng hoặc nhầm một thao tác quản trị hợp lệ với sự cố dịch vụ.

Trong DEVOPS_ALERTING_STRATEGY, cảnh báo cần giúp người trực hiểu sức khỏe dịch vụ, SLO và tác động tới người dùng. Với Grafana và các nền tảng cloud, cần phân biệt cảnh báo từ metrics (chỉ số), logs (nhật ký) và cloud events (sự kiện đám mây), sau đó liên kết chúng theo service, resource, region và thời gian. Bài học này trình bày cách chọn loại tín hiệu phù hợp, chuẩn hóa nội dung, kết hợp bằng chứng và định tuyến để mỗi cảnh báo có thể dẫn tới hành động cụ thể.

## 1. Ba loại tín hiệu trả lời ba câu hỏi khác nhau

| Loại tín hiệu | Câu hỏi chính | Dữ liệu điển hình | Đặc điểm |
|---|---|---|---|
| Metrics alert | Một hành vi định lượng có vượt ngưỡng hoặc lệch baseline không? | Request rate, error ratio, latency, CPU, queue depth, SLO burn | Chuỗi thời gian, có thể tổng hợp theo cửa sổ và đo xu hướng |
| Log alert | Một sự kiện hoặc mẫu thông điệp có xuất hiện với tần suất/điều kiện đáng chú ý không? | Exception, authentication failure, database timeout, audit record | Bản ghi rời rạc, giàu ngữ cảnh, phụ thuộc khả năng ghi và truy vấn log |
| Cloud event alert | Nhà cung cấp hoặc control plane vừa thông báo điều gì đã xảy ra/sắp xảy ra? | Resource changed, service health incident, quota warning, maintenance, security event | Sự kiện theo thời điểm, thường có event ID, resource, account, region và lifecycle |

Metrics thường cho biết mức độ và xu hướng; logs thường cho biết chi tiết sự kiện xảy ra trong ứng dụng; cloud events thường cho biết thay đổi hoặc thông tin từ nền tảng bên ngoài. Chúng bổ sung cho nhau. Một log `database timeout` không tự nói được tỷ lệ request bị ảnh hưởng; metric error ratio có thể đo mức độ nhưng không chỉ ra query nào lỗi; cloud event về database maintenance có thể giải thích thời điểm nhưng chưa chứng minh ứng dụng đã bị ảnh hưởng.

## 2. Phân biệt alert, signal và notification

- **Signal** là dữ liệu quan sát được: metric sample, log record hoặc cloud event.
- **Alert condition** là logic xác định khi nào signal cần được chú ý, ví dụ error ratio vượt ngưỡng trong 5 phút.
- **Alert instance** là trạng thái cụ thể của điều kiện theo một tập label/resource.
- **Notification** là thông điệp được gửi tới người hoặc hệ thống nhận.
- **Incident** là công việc điều phối xử lý một vấn đề; một incident có thể liên kết nhiều alert và nhiều signal.

Một cloud event không nhất thiết phải trở thành page. Ví dụ, một thao tác thay đổi tag có thể chỉ cần audit log. Một event provider báo vùng cloud đang có sự cố có thể tạo incident hoặc nâng mức cảnh báo nếu service đang dùng vùng đó. Tương tự, một exception đơn lẻ trong log có thể không cần page nếu request đã retry thành công và SLI vẫn tốt.

Đừng dùng số lượng notification làm thước đo số sự cố. Một incident có thể tạo nhiều metric alert, log alert và cloud event; grouping và correlation giúp liên kết chúng mà không xóa mất bằng chứng nguồn.

## 3. Metrics alert: đo mức độ và xu hướng

Metrics là các phép đo có timestamp, thường được lưu dưới dạng time series gồm tên metric, label và giá trị. Chúng phù hợp để trả lời các câu hỏi định lượng:

- Error ratio có vượt SLO không?
- p95 latency tăng nhanh hay chậm?
- Request rate có thay đổi so với baseline?
- CPU throttling, memory pressure, queue age hoặc connection pool có gần saturation không?
- Sự cố ảnh hưởng bao nhiêu request, job hoặc người dùng?

Metrics phù hợp với alert có điều kiện ổn định theo cửa sổ thời gian, rate, percentile, burn rate hoặc ngưỡng tài nguyên. Chúng thường dễ tạo dashboard và trend, nhưng chỉ đo được những gì instrumentation đã xuất ra. Nếu ứng dụng không ghi metric cho business outcome, dashboard CPU đẹp không chứng minh giao dịch thành công.

### Ví dụ PromQL: error ratio

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment="production",
    code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(http_requests_total{environment="production"}[5m])
  ),
  1e-9
)
```

Biểu thức trả tỷ lệ request HTTP 5xx theo service và region nếu metric có các label tương ứng. Cần xác định rõ request đủ điều kiện, loại trừ health check hoặc traffic nội bộ không thuộc SLI và đặt sample-volume guard cho dịch vụ ít traffic.

### Ví dụ alert rule

```yaml
groups:
  - name: service-sli
    rules:
      - alert: ServiceErrorRatioHigh
        expr: service:error_ratio:rate5m > 0.02
        for: 5m
        labels:
          severity: page
          signal_type: metric
          team: checkout-oncall
        annotations:
          summary: "Tỷ lệ lỗi của {{ $labels.service }} tăng tại {{ $labels.region }}"
          description: "Đối chiếu SLI, request volume, trace và dependency."
          runbook_url: "https://runbooks.example/service-error-rate"
```

Tên recording rule và ngưỡng 2% chỉ là ví dụ. Với SLO, nên ưu tiên multi-window burn-rate hoặc điều kiện phản ánh mức tiêu thụ error budget thay vì chỉ dùng một ngưỡng cố định cho mọi service.

## 4. Log alert: phát hiện mẫu sự kiện và chi tiết nguyên nhân

Logs là các bản ghi sự kiện, thường chứa timestamp, severity, message và các field có cấu trúc như service, trace ID, request ID, resource hoặc error code. Log alert hữu ích khi cần phát hiện:

- Một loại exception hoặc lỗi xác thực cụ thể.
- Số lần timeout/retry tăng trong một cửa sổ.
- Một thông báo bất thường xuất hiện ở nhiều instance.
- Audit event nhạy cảm như thay đổi quyền, xóa resource hoặc đăng nhập thất bại.
- Một bước nghiệp vụ hoặc background task ghi nhận trạng thái thất bại mà metric hiện chưa mô tả.

Log có nhiều ngữ cảnh nhưng thường có cardinality cao, khối lượng lớn và có thể bị sampling, drop hoặc ingest chậm. Một log không xuất hiện không chứng minh sự kiện không xảy ra; pipeline log có thể đang lỗi. Ngược lại, cùng một lỗi có thể được log ở nhiều tầng và tạo ra hàng nghìn bản ghi cho một request.

### Ví dụ LogQL với Loki

Đếm lỗi timeout của checkout trong 5 phút:

```logql
sum by (service, region) (
  count_over_time(
    {environment="production", service="checkout"}
      |= "database timeout" [5m]
  )
)
```

Nếu log JSON có field `level` và `error_code`, có thể parse và lọc theo field:

```logql
sum by (service, region) (
  count_over_time(
    {environment="production", service="checkout"}
      | json
      | level="error"
      | error_code="DB_TIMEOUT" [5m]
  )
)
```

Cú pháp parser và field phụ thuộc định dạng log. Với log có cấu trúc, nên lọc bằng label có cardinality thấp trước, sau đó parse field cần thiết. Không biến request ID, user ID, raw URL hoặc exception text tự do thành label Loki có cardinality cao.

### Log alert không thay thế metric SLI

Một log `payment failed` có thể xuất hiện khi một request retry thành công; một lỗi có thể được log hai lần ở client và server; log sampling có thể bỏ sót một phần. Hãy dùng metric business outcome để đo tỷ lệ giao dịch thất bại và dùng logs để tìm chi tiết nguyên nhân, mã lỗi, dependency hoặc request cụ thể.

## 5. Cloud events: sự kiện từ control plane và nhà cung cấp

Cloud event là thông báo do nền tảng hoặc dịch vụ cloud phát ra khi có một sự kiện, thay đổi trạng thái hoặc thông tin ảnh hưởng tới tài nguyên. Các nhóm thường gặp:

- **Resource lifecycle:** instance, load balancer, database, volume hoặc cluster được tạo, xóa, stop/start.
- **Configuration/control-plane change:** security group, IAM policy, route table, firewall, secret hoặc cấu hình managed service thay đổi.
- **Service health:** provider thông báo outage, degraded service, maintenance hoặc sự cố vùng.
- **Quota/capacity:** giới hạn gần đạt, quota bị từ chối, capacity constraint hoặc provisioning failure.
- **Security/audit:** thay đổi quyền, access key, policy, login hoặc hành động quản trị bất thường.
- **Billing/operational notice:** thay đổi chi phí, subscription, license hoặc lifecycle notice.

Cloud events thường mang theo event ID, account/project/subscription, resource ID, region, event type, severity, thời điểm xảy ra và trạng thái. Một số event là thông báo một lần; một số có lifecycle như `open`, `investigating`, `resolved` hoặc `closed`. Cần hiểu semantics của từng provider trước khi ánh xạ sang incident state.

### Ví dụ về nguồn cloud event

| Nền tảng | Nguồn/sản phẩm thường gặp | Dạng tín hiệu |
|---|---|---|
| AWS | EventBridge, AWS Health, CloudTrail | Service health, scheduled change, resource/API activity, audit event |
| Microsoft Azure | Azure Event Grid, Activity Log, Service Health, Resource Health | Resource operation, subscription activity, provider health/advisory |
| Google Cloud | Cloud Audit Logs, Service Health, Pub/Sub integrations | Admin/data access audit, service incident/advisory, event notification |

Tên dịch vụ, schema, khả năng lọc và độ trễ phụ thuộc provider, region và cấu hình tài khoản. Không giả định mọi event đều được gửi tự động tới Grafana; cần cấu hình integration, event bus, webhook hoặc collector phù hợp và xác minh quyền truy cập.

## 6. Phân biệt cloud audit event với cloud health event

Hai nhóm này thường bị gọi chung là “cloud event”, nhưng ý nghĩa khác nhau:

- **Audit event** ghi lại hành động hoặc truy cập: ai đã gọi API, thay đổi policy nào, resource nào bị xóa. Đây là bằng chứng về thao tác, không tự động có nghĩa dịch vụ bị hỏng.
- **Health event/advisory** do provider thông báo về trạng thái dịch vụ, vùng, bảo trì hoặc vấn đề nền tảng. Nó có thể ảnh hưởng tới workload nhưng cần xác định tài nguyên nào thực sự phụ thuộc.
- **Resource state event** cho biết trạng thái tài nguyên thay đổi, ví dụ VM stopped hoặc deployment operation failed. Cần đối chiếu với trạng thái mong muốn và service ownership.

Ví dụ, CloudTrail/Azure Activity Log/Cloud Audit Logs ghi nhận một security group đã được thay đổi. Đó là audit signal; nó chỉ trở thành alert cần hành động khi thay đổi trái phép, vi phạm policy hoặc gây ảnh hưởng tới kết nối. Một provider health advisory cho biết database service trong region đang degraded có thể cần cảnh báo ngay tới các owner dùng database đó, dù metric ứng dụng chưa tăng lỗi.

Không page chỉ vì có một event `CreateResource` hoặc `UpdatePolicy` hợp lệ. Hãy phân loại actor, action, resource, approval/change reference và mức độ bất thường. Ngược lại, không bỏ qua audit event chỉ vì SLI chưa đổi; một thay đổi IAM trái phép có thể là rủi ro bảo mật cần phản ứng độc lập.

## 7. So sánh độ trễ, độ phủ và độ tin cậy

| Thuộc tính | Metrics | Logs | Cloud events |
|---|---|---|---|
| Độ chi tiết | Thường đã aggregate theo label | Chi tiết theo record/request | Theo event/resource/action |
| Tần suất | Liên tục theo scrape/push interval | Theo hoạt động phát sinh | Theo sự kiện, có thể thưa hoặc burst |
| Độ trễ | Scrape/evaluation/remote-write delay | App buffer, shipper, ingest và query delay | Provider delivery/event bus/webhook delay |
| Tính đầy đủ | Phụ thuộc instrumentation và scrape | Có thể sampling/drop/parse failure | Phụ thuộc loại event, account/region và subscription |
| Tương quan | Tốt cho trend, rate và SLO | Tốt cho request/trace/error context | Tốt cho change, resource và provider timeline |
| False positive thường gặp | Ngưỡng không phù hợp, low sample, scrape artifact | Log lặp, exception được xử lý, parser sai | Event hợp lệ, event duplicate, trạng thái cũ |
| False negative thường gặp | Metric thiếu hoặc aggregate che lỗi | Sampling/drop, format đổi, log pipeline hỏng | Subscription/filter sai, quyền thiếu, event không được forward |

Không có loại tín hiệu nào luôn đáng tin hơn hai loại còn lại. Hãy lưu thời điểm xảy ra (`event_time`), thời điểm thu nhận (`ingest_time`) và thời điểm đánh giá (`evaluated_at`) khi có thể. Chênh lệch giữa chúng giúp nhận biết pipeline trễ thay vì nhầm sự kiện đến muộn với sự cố mới.

## 8. Chuẩn hóa metadata để tương quan

Để liên kết metrics, logs và cloud events, nên thống nhất các trường metadata:

| Field | Mục đích |
|---|---|
| `service` | Tên service trong service catalog |
| `environment` | production, staging hoặc môi trường đã quy ước |
| `region` / `zone` | Phạm vi địa lý/hạ tầng |
| `cloud_account` / `project` / `subscription` | Ranh giới tài khoản quản lý |
| `resource_id` | ID tài nguyên theo provider, có chuẩn hóa |
| `owner_team` | Đội chịu trách nhiệm |
| `event_type` / `signal_type` | Metric, log, audit, health, resource lifecycle... |
| `severity` / `urgency` | Mức độ và thời hạn phản ứng |
| `event_id` / `correlation_id` | Định danh event hoặc chuỗi liên quan |
| `trace_id` / `request_id` | Liên kết request nếu có |
| `occurred_at` / `observed_at` | Thời điểm nguồn và thời điểm hệ thống quan sát |

Giữ `resource_id` và `event_id` ở event/log payload hoặc annotation khi chúng có cardinality cao; không nhất thiết biến mọi giá trị thành label của metric. Label metric nên ổn định và có cardinality được kiểm soát. Với cloud resource, có thể duy trì mapping từ resource ID sang service/owner trong inventory để tránh gắn hàng nghìn nhãn động vào time series.

## 9. Tương quan ba loại tín hiệu trong một incident

Một cách làm thực tế là dựng timeline chung:

```mermaid
flowchart TD
    A[Metrics: latency/error/saturation thay đổi] --> D[Correlation theo service, resource, region và thời gian]
    B[Logs: exception, timeout, request context] --> D
    C[Cloud event: maintenance, resource change, provider health] --> D
    D --> E{Có bằng chứng tác động người dùng?}
    E -- Có --> F[Page/Incident theo SLO và urgency]
    E -- Chưa rõ --> G[Điều tra, kiểm tra probe và telemetry freshness]
    F --> H[Runbook, owner và hành động]
    G --> H
```

Ví dụ một database managed service trong `region-a`:

1. Cloud health event báo database maintenance hoặc degraded state lúc 10:00.
2. Metrics của service bắt đầu cho thấy DB connection wait và p95 latency tăng lúc 10:02.
3. Logs ghi nhận `connection reset` và timeout ở các request checkout lúc 10:03.
4. SLI error ratio vượt ngưỡng lúc 10:04.

Cloud event cung cấp bối cảnh, metrics đo mức ảnh hưởng, logs cung cấp chi tiết lỗi. Khi cả ba khớp resource, region và timeline, giả thuyết liên quan database mạnh hơn. Tuy nhiên, vẫn cần xác minh qua traces, provider status và service runbook; thời điểm gần nhau không tự chứng minh quan hệ nhân quả.

## 10. Chọn loại alert theo mục tiêu vận hành

| Mục tiêu | Nguồn ưu tiên | Lý do |
|---|---|---|
| Bảo vệ SLO và user journey | Metrics/SLI | Đo tỷ lệ và độ trễ trên tập request đủ điều kiện |
| Phát hiện lỗi cụ thể hiếm gặp | Logs hoặc event-based rule | Có thể phát hiện exception/security pattern trước khi tỷ lệ aggregate tăng |
| Biết provider đang bảo trì/outage | Cloud health event | Có thông tin chính thức từ nhà cung cấp |
| Phát hiện thay đổi hạ tầng trái phép | Audit/cloud event | Có actor, action và resource liên quan |
| Theo dõi capacity trend | Metrics | Có chuỗi thời gian, forecast và headroom |
| Điều tra nguyên nhân request cụ thể | Logs + traces, kèm metrics | Liên kết request ID/trace ID và span |
| Phát hiện resource bị xóa/dừng | Cloud resource event + desired state metric | So sánh trạng thái thực tế với trạng thái mong muốn |

Một nguồn có thể khởi phát alert nhưng không nhất thiết là nguồn duy nhất cần để xác nhận severity. Ví dụ, một log `OutOfMemoryError` có thể tạo warning ngay; page cần dựa trên restart, error ratio hoặc service availability tùy tác động.

## 11. Thiết kế metrics alert trong Grafana

Grafana Alerting có thể đánh giá query từ Prometheus hoặc data source khác, áp dụng expression/reduce và tạo alert rule. Khi thiết kế:

- Chọn metric đại diện cho user impact hoặc một failure mode có hành động rõ.
- Dùng cửa sổ đủ dài để tránh một sample nhiễu nhưng không làm chậm detection.
- Chọn `for`/pending period phù hợp với tốc độ ảnh hưởng; không dùng thời gian chờ dài cho outage tức thời.
- Thêm label ổn định như service, environment, region, team và severity.
- Thêm annotation summary, description, dashboard và runbook URL.
- Cấu hình no-data/error behavior có chủ đích; mất dữ liệu không được mặc định là healthy.
- Kiểm thử query trả về nhiều series, không có series và series stale.

Ví dụ, một rule latency có thể dùng p95 theo route và region. Cần bảo đảm histogram bucket có đủ độ phân giải và percentile được tính từ tổng bucket, không lấy trung bình các p95 instance.

## 12. Thiết kế log alert trong Grafana Loki

Log alert thường được xây từ LogQL query và range aggregation. Các nguyên tắc:

- Ưu tiên log JSON hoặc structured logging với field ổn định.
- Lọc bằng label có cardinality thấp trước khi parse.
- Đếm theo cửa sổ và group theo service/region/error class cần thiết.
- Tránh alert trực tiếp trên raw message có nội dung động.
- Dùng threshold theo count/rate và sample volume; một record đơn lẻ chỉ page nếu là sự kiện thực sự nghiêm trọng và đáng tin cậy.
- Theo dõi ingestion lag, dropped entries và pipeline health để biết khi log alert không còn dữ liệu.
- Liên kết log alert tới trace ID hoặc request ID trong hệ thống điều tra nếu có.

Ví dụ alert cho nhiều lần authentication failure:

```logql
sum by (service, region) (
  count_over_time(
    {environment="production", service="identity"}
      | json
      | event="authentication_failed" [5m]
  )
) > 100
```

Ngưỡng 100 chỉ là minh họa. Với bảo mật, cần phân đoạn theo actor/source, account, kết quả và loại hành động, đồng thời bảo vệ thông tin cá nhân. Một số hành vi có thể cần security alert dù chưa ảnh hưởng SLO; route tới security/on-call theo policy.

## 13. Tiếp nhận cloud events an toàn và đáng tin cậy

Cloud events có thể đến qua event bus, webhook, Pub/Sub, Event Grid, EventBridge, audit log sink hoặc integration của provider. Một pipeline tiếp nhận nên có:

1. Xác thực nguồn gửi bằng cơ chế của provider, chữ ký hoặc workload identity.
2. Kiểm tra schema/version và loại event được hỗ trợ.
3. Chuẩn hóa account/project, region, resource ID, event type, severity và timestamp.
4. Giữ raw payload có kiểm soát để phục vụ điều tra; không đưa secret vào log.
5. Dedupe bằng event ID hoặc khóa ổn định theo provider.
6. Xử lý event đến trễ, đến lặp hoặc sai thứ tự.
7. Ghi nhận ingestion failure, subscription lag, dead-letter queue và permission error.
8. Ánh xạ resource tới service owner trước khi route.

Không tin payload chỉ vì nó đến từ một endpoint có tên provider. Cần xác thực identity, account scope và nguồn. Một webhook public không có kiểm tra chữ ký có thể bị giả mạo để tạo page hoặc đánh dấu resource degraded.

## 14. Xử lý duplicate, out-of-order và event lifecycle

Event bus thường cung cấp at-least-once delivery hoặc có thể retry khi receiver timeout. Vì vậy cùng một event có thể đến nhiều lần. Dùng `event_id`/provider event key để idempotent; không tạo incident mới cho mỗi lần nhận lại.

Một số provider phát nhiều event trong lifecycle của cùng một vấn đề: opened, updated, investigating, resolved. Hãy cập nhật cùng một incident/correlation record khi event thuộc cùng provider incident ID. Không coi một event `resolved` đến muộn là bằng chứng service đã khỏe nếu metrics vẫn vi phạm SLO.

Với event không có ID ổn định, tạo fingerprint từ các trường phù hợp như provider, account, resource, event type và thời gian nguồn đã chuẩn hóa. Đặt TTL cho dedup key nhưng đủ dài để bao phủ retry window. Lưu raw event và trạng thái xử lý để có thể điều tra event bị bỏ qua.

## 15. Correlation và grouping trong Grafana Alerting

Grouping giúp gộp nhiều alert instance có cùng owner/hành động thành một notification. Correlation giúp liên kết metrics, logs và cloud events có chung service/resource/time window. Cần giữ nguồn gốc từng tín hiệu để người trực biết alert được kích hoạt từ đâu.

Các chiều correlation thường hữu ích:

- Service + environment + region.
- Resource ID hoặc cluster/node khi điều tra hạ tầng.
- Incident/change ID hoặc provider event ID.
- Time window có xét event time và ingestion delay.
- Trace/request ID cho một giao dịch cụ thể.

Không group mọi event của cùng một cloud account thành một notification; một account có thể có hàng nghìn resource độc lập. Không dedupe hai event có cùng resource nhưng khác action/incident. Cũng không để log alert về security bị group vào một capacity warning khiến người nhận bỏ sót hành động bảo mật.

## 16. Ví dụ phân loại và route

| Tín hiệu | Diễn giải | Route gợi ý |
|---|---|---|
| Error ratio vượt SLO trong 5 phút | User impact đang xảy ra | Service on-call page |
| CPU utilization tăng nhưng latency/error ổn định | Capacity watch | Dashboard/ticket cho platform owner |
| Log exception đơn lẻ đã retry thành công | Diagnostic signal | Log explorer; không page mặc định |
| Log authentication failure tăng mạnh theo một source | Security signal | Security/on-call theo severity |
| Provider health event báo region degraded và service dùng region đó | External dependency risk/impact | Platform + service owner; nâng mức theo SLI |
| Cloud audit event xóa production database trái change | Hành động quản trị nguy hiểm | Security/platform incident ngay |
| Cloud event báo scheduled maintenance đã được phê duyệt | Change context | Ticket/change timeline; page chỉ khi impact vượt policy |
| Cloud event báo quota request bị từ chối | Provisioning/capacity issue | Owner service/platform; page nếu ảnh hưởng scaling hoặc recovery |

Route cần dựa trên loại tín hiệu, severity, service ownership và tác động. `signal_type=cloud_event` không tự quyết định mức page; một audit event có thể nghiêm trọng hơn một service health advisory, tùy nội dung và phạm vi.

## 17. Tránh các bẫy thường gặp

- **Page mọi log error:** log có thể lặp, được xử lý hoặc không ảnh hưởng người dùng.
- **Dùng log absence làm healthy:** log pipeline có thể mất dữ liệu.
- **Coi provider accepted là service healthy:** event delivery thành công không nói lên workload đang phục vụ.
- **Coi mọi cloud audit event là incident:** thao tác hợp lệ sẽ tạo nhiễu.
- **Bỏ qua audit event vì SLI bình thường:** thay đổi IAM hoặc security group trái phép có thể cần xử lý trước khi có impact.
- **Dùng metric aggregate quá rộng:** che lỗi một region hoặc một route.
- **Dùng label cardinality cao:** làm Prometheus/Loki tốn tài nguyên và query khó ổn định.
- **Không xử lý event duplicate:** tạo nhiều incident cho cùng một provider event.
- **Không xử lý event đến trễ:** trạng thái cũ ghi đè trạng thái mới.
- **Group sai owner:** một notification chứa nhiều hành động không liên quan.
- **Không theo dõi pipeline telemetry:** mất metrics/logs/events nhưng dashboard vẫn trông bình thường.
- **Không giữ raw evidence:** khó điều tra vì chỉ còn summary đã chuẩn hóa.

## 18. Kiểm thử end-to-end ba loại cảnh báo

Trước khi đưa integration vào production, kiểm thử cả nội dung và đường truyền:

1. **Metric threshold:** tạo dữ liệu thử vượt ngưỡng; xác nhận rule firing, label/annotation và route đúng.
2. **Metric no-data:** dừng scrape hoặc làm series biến mất; xác nhận no-data/telemetry alert không bị hiểu là healthy.
3. **Log pattern:** phát log có cấu trúc khớp query; xác nhận parser, time window, count và service labels.
4. **Log duplicate:** phát cùng exception ở nhiều tầng; xác nhận grouping không tạo page lặp vô ích.
5. **Log pipeline outage:** dừng shipper hoặc tạo ingestion lag; xác nhận health alert cho pipeline log.
6. **Cloud resource event:** tạo resource thay đổi trong sandbox; xác nhận event được xác thực, chuẩn hóa và route tới owner.
7. **Cloud audit event:** thử một hành động được phép và một hành động bị policy chặn; xác nhận phân loại đúng và lưu actor/resource.
8. **Provider health lifecycle:** replay opened/updated/resolved; xác nhận cùng incident được cập nhật đúng thứ tự.
9. **Duplicate delivery:** gửi cùng event ID nhiều lần; xác nhận idempotency và không tạo incident trùng.
10. **Out-of-order delivery:** gửi event cũ sau event mới; xác nhận state không bị lùi.
11. **Cross-signal correlation:** tạo cloud event, metric symptom và log error trong cùng cửa sổ; xác nhận dashboard/timeline liên kết đúng resource và service.
12. **Independent signal:** tạo log security alert trong khi metric SLI bình thường; xác nhận route security vẫn hoạt động.
13. **Owner mapping missing:** gửi event cho resource chưa có owner; xác nhận vào queue phân loại thay vì bị drop.
14. **Delivery failure:** làm event receiver timeout hoặc provider API lỗi; xác nhận retry, dead-letter và pipeline alert.
15. **Recovery:** khôi phục service và phát event resolved; xác nhận alert/incident chỉ đóng theo điều kiện thực tế.

Đo detection latency, ingestion latency, event-to-alert latency, tỷ lệ duplicate, số alert không có owner, tỷ lệ log alert không có hành động, số telemetry gap và thời gian từ alert tới ACK. Đánh giá riêng theo từng signal type để biết pipeline nào đang làm chậm phát hiện hoặc tạo nhiễu.

## 19. Mẫu đặc tả cho một alert đa nguồn

```text
Tên alert / incident:
Signal type: metric / log / cloud audit / cloud health / resource event
Nguồn dữ liệu và owner của pipeline:
Service / environment / account / project / region:
Resource ID hoặc event reference:
Điều kiện kích hoạt / query / event type:
Event time, observed time và ingestion time:
Severity / urgency / user impact:
SLO/SLI hoặc policy liên quan:
Log fields / metric labels / cloud event fields cần giữ:
Correlation key / dedup key:
Điều kiện group/inhibit:
Owner team và receiver:
Dashboard / log query / trace / cloud console link:
Runbook và hành động đầu tiên:
No-data, stale-data và pipeline-failure behavior:
Retry / duplicate / out-of-order handling:
Điều kiện acknowledge và resolve:
Kịch bản kiểm thử:
Ngày review và người phê duyệt:
```

Trước khi bật một loại cảnh báo, hãy xác nhận tín hiệu đó trả lời câu hỏi vận hành nào; nguồn có được thu thập đầy đủ và đủ mới không; event/record có metadata để gắn với service và owner không; logic có xử lý duplicate, no-data và dữ liệu đến trễ không; và notification dẫn tới một hành động cụ thể. Metrics giúp định lượng tác động, logs giúp tìm chi tiết sự kiện, cloud events cung cấp bối cảnh nền tảng và thay đổi tài nguyên. Khi ba nguồn được liên kết nhưng không đánh đồng, Grafana và cloud observability có thể tạo ra cảnh báo ít nhiễu, dễ điều tra và đáng tin cậy hơn.
