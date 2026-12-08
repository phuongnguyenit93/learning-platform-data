# Đặt mốc phát hành cạnh biến động lỗi hoặc độ trễ

## 1. Mục tiêu và bối cảnh vận hành

Trong chương **Dashboard ứng dụng** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana được dùng để truy vấn và trực quan hóa **metrics, logs, traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Khi một ứng dụng tăng lỗi hoặc độ trễ sau deploy, người trực vận hành phải trả lời nhanh: **thay đổi gì được phát hành, lúc nào, đến môi trường nào, và biến động telemetry có trùng với rollout hay không?**

Một dashboard chỉ vẽ đường error rate/p95 nhưng không có dấu mốc thay đổi khiến người đọc phải chuyển sang hệ thống CI/CD, tra giờ deploy và tự đối chiếu. Grafana **annotations** giúp đặt mốc sự kiện trên cùng trục thời gian của các panel. Sự kiện có thể là phát hành phiên bản, bắt đầu rollout, tăng traffic cho canary, rollback, bật feature flag, đổi cấu hình hoặc migration có ảnh hưởng.

Ví dụ: từ 10:00 đến 10:15, lỗi 5xx tăng ngay sau khi release checkout `v2.7.4` ở môi trường production. Khi có annotation “10:05 — checkout v2.7.4 rollout 10%” ngay trên biểu đồ, người đọc có một giả thuyết rõ để kiểm tra. **Sự trùng thời gian không chứng minh quan hệ nhân quả**: có thể đồng thời tăng tải, một downstream bị lỗi hoặc hệ thống telemetry bị thay đổi.

Sau bài học, người học có thể:

1. Phân biệt **release event**, **deployment annotation**, **alert**, **metric threshold** và **trace/log evidence**.
2. Thiết kế các panel request rate, error rate và p95/p99 latency dùng chung time range và ngữ cảnh.
3. Thêm annotation thủ công, nhận diện query-based annotations và mô hình tạo annotation tự động bằng API/pipeline.
4. Chuẩn hóa timestamp UTC, service, environment, version, deploy ID, phase và link rollback/runbook.
5. Phân biệt deployment *started*, *progressing*, *completed*, *failed* và *rolled back*; không gán một thời điểm deploy cho toàn bộ rollout kéo dài.
6. Dùng PromQL đúng cho counter/histogram, thống nhất cửa sổ tính toán và đơn vị trong Grafana.
7. Kiểm tra tác động thay đổi qua canary/control, traffic mix, từng pod/version và dữ liệu liên nguồn.
8. Viết kết luận có mức độ tin cậy phù hợp và xây bảng bằng chứng tái hiện được.

**Câu hỏi trung tâm:** “Làm thế nào đặt một sự kiện phát hành có thể kiểm chứng lên đúng thời điểm và đúng phạm vi của biến động lỗi/độ trễ, mà không biến một mối tương quan thành kết luận nguyên nhân?”

## 2. Annotations là gì, và không phải là gì?

### 2.1. Release annotation

Một **annotation** trong Grafana mô tả một sự kiện tại một thời điểm hoặc một khoảng thời gian. Nó có thể hiển thị như vạch dọc, marker hoặc vùng thời gian trên các panel hỗ trợ. Người dùng thường có thể di chuột, mở chi tiết và xem text/tags của annotation; hình thức hiển thị tùy loại visualization và Grafana version.

Mốc phát hành nên chứa những gì đã xảy ra trong pipeline, không chỉ ghi “deploy”: service, environment, version, phase, deploy ID, link CI/CD và người/hệ thống xác nhận trạng thái.

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Thời điểm | 2026-12-08 03:05:00 UTC | Tại thời điểm nào |
| Service | checkout | Thay đổi thuộc ứng dụng nào |
| Environment | production | Môi trường chịu tác động |
| Version | v2.7.4 | Artifact/phiên bản |
| Phase | rollout-start | Bắt đầu, chưa phải hoàn tất |
| Deploy ID | deploy-1842 | Khóa đối chiếu với CI/CD |
| Traffic | 10% canary | Phạm vi tác động tại mốc |
| Status | in-progress | Trạng thái khi tạo sự kiện |
| Link | URL đến release record | Đường kiểm chứng và rollback |

Nên dùng tags có cấu trúc, chẳng hạn `deploy`, `service:checkout`, `env:production`, `version:v2.7.4`; text giải thích trạng thái và điểm khác biệt. Cú pháp tags được lưu như chuỗi, không phải Prometheus labels; đừng mặc định Grafana sẽ tự ghép chúng với label selector của PromQL.

### 2.2. Phân biệt các đối tượng dễ nhầm

| Đối tượng | Đầu vào | Câu hỏi được trả lời |
| --- | --- | --- |
| Annotation | Sự kiện phát hành/rollback có timestamp | Thay đổi nào xảy ra khi nào? |
| Error rate Time series | Requests lỗi / requests tổng | Tỷ lệ lỗi thay đổi thế nào? |
| Latency p95/p99 Time series | Histogram observations | Độ trễ tail thay đổi thế nào? |
| Alert rule | Query, condition, evaluation và policy | Khi nào cần phát cảnh báo? |
| Panel threshold | Quy tắc tô màu/hiển thị | Mức nào được tô màu trong panel? |
| Logs/Trace evidence | Các request, errors, spans cụ thể | Request nào lỗi/chậm, vì sao có thể xảy ra? |

Một annotation không thay thế alert rule. Alert có thể phát ra một annotation-like event tùy tích hợp/cấu hình, nhưng nghiệp vụ khác: release là **thay đổi được thực hiện**, alert là **điều kiện giám sát được kích hoạt**.

### 2.3. Một deploy thường là một quá trình

Với rolling deployment hoặc canary, cần phân biệt các mốc:

~~~text
03:05  checkout v2.7.4 — rollout started
03:08  checkout v2.7.4 — canary 10% traffic
03:12  checkout v2.7.4 — canary 50% traffic
03:20  checkout v2.7.4 — rollout completed (100%)
03:29  checkout v2.7.4 — rollback started
03:35  checkout v2.7.3 — rollback completed
~~~

Không gắn nhãn “deployed” tại 03:05 rồi mặc định mọi request từ 03:05 đã chạy bản mới. Tại 03:08, nếu chỉ 10% traffic được route tới canary, một lỗi chỉ ảnh hưởng canary có thể bị pha loãng khi tính error ratio chung service.

### 2.4. Chọn annotation điểm hay khoảng thời gian

- **Point annotation:** dùng cho sự kiện tức thời rõ ràng, ví dụ “rollout started”, “flag enabled” hoặc “rollback completed”.
- **Region annotation:** dùng cho một khoảng có ý nghĩa, ví dụ 03:05–03:20 là thời gian rollout đang diễn ra, nếu phiên bản/nguồn annotation hỗ trợ start/end.
- **Nhiều point events:** thường tốt hơn một region dài khi muốn thấy chi tiết 10% → 50% → 100%.

Hãy ghi rõ thời điểm là thời gian **event xảy ra** hay thời điểm **CI/CD ghi nhận**. Hàng đợi event/log ingestion có thể tạo độ trễ khiến marker nằm sai trục nếu dùng receive timestamp.

## 3. Thiết kế dữ liệu phát hành: tối thiểu nhưng truy vết được

### 3.1. Schema sự kiện gợi ý

~~~json
{
  "event_id": "deploy-1842",
  "service": "checkout",
  "environment": "production",
  "cluster": "prod-apac",
  "version": "v2.7.4",
  "git_sha": "7ac91fe",
  "phase": "rollout-start",
  "traffic_percent": 10,
  "event_time": "2026-12-08T03:05:00Z",
  "result": "in-progress",
  "release_url": "https://ci.example.invalid/runs/deploy-1842"
}
~~~

Đây là **dữ liệu giả định**; `example.invalid` không phải endpoint thật. Không đưa secrets, tokens, thông tin khách hàng hoặc payload nhạy cảm vào text/tags. Git SHA, artifact digest, deployment ID cần trỏ được tới release record chính thức, tránh chỉ dùng tên phiên bản có thể bị tái sử dụng.

### 3.2. Các trạng thái cần thống nhất

| Phase | Khi nào phát event | Điều không được suy ra |
| --- | --- | --- |
| rollout-start | Pipeline bắt đầu thay đổi workload/routing | 100% pods đã chạy bản mới |
| canary-10 | Routing xác nhận 10% traffic vào canary | Tỷ lệ traffic chính xác cho mọi route/user |
| canary-50 | Routing tăng canary lên 50% | Tác động đã ổn định |
| rollout-complete | Orchestrator xác nhận đạt trạng thái đã định | Không còn rủi ro sau deploy |
| rollout-failed | Orchestrator báo thất bại | Mọi pods đã rollback |
| rollback-start | Bắt đầu khôi phục bản trước | Lỗi sẽ biến mất ngay |
| rollback-complete | Khôi phục/routing về trạng thái đích | Hết side effects, cache, queue backlog |

Quy tắc “completed” phải được pipeline kiểm chứng qua trạng thái workload/rollout, không chỉ từ một lệnh triển khai vừa trả exit code 0.

### 3.3. Timestamp và múi giờ

Ưu tiên timestamp sự kiện theo **UTC** (RFC 3339/ISO 8601), ví dụ `2026-12-08T03:05:00Z`. Người xem Grafana có thể đặt timezone `Asia/Ho_Chi_Minh`, khi đó mốc tương ứng là **10:05 ngày 08/12/2026**. Đây vẫn là một thời điểm duy nhất.

Phân biệt:

- **Event time:** thời điểm rollout chuyển phase.
- **Observed time:** thời điểm CI/CD hoặc Kubernetes observer thấy phase.
- **Ingestion time:** thời điểm annotation/log được Grafana hoặc backend nhận.
- **Panel evaluation time:** thời điểm PromQL được tính, thường ở các step trên trục thời gian.

Nếu đặt marker theo ingestion time trễ 4 phút, người điều tra có thể suy ngược rằng lỗi tăng **trước** deploy dù thực tế deploy đã bắt đầu. Cần ghi provenance và clock synchronization.

### 3.4. Khóa định danh để lọc nhất quán

Một dịch vụ có thể triển khai nhiều môi trường, nhiều cụm và nhiều phiên bản trong một ngày. Khóa so khớp nên bao gồm ít nhất:

- `service` / `application`, cùng chuẩn định danh giữa CI/CD và telemetry.
- `environment` như staging/production.
- `cluster`, namespace hoặc region khi cần.
- `version` / build / commit SHA.
- `deployment_id` để phân biệt hai lần release cùng version.
- `phase` để tránh nhầm start với completed.

Nếu dashboard dùng biến `service=checkout` và `environment=production`, nguồn annotations cũng cần áp dụng bộ lọc tương ứng. Marker production của payment không nên xuất hiện như thể là deploy checkout.

## 4. Xây panel lỗi và độ trễ trước khi đặt annotation

Annotation chỉ có ý nghĩa khi đường metrics đo đúng. Ví dụ sau giả định Prometheus đã có HTTP request counter `http_requests_total` với labels `service`, `environment`, `code`. Tên metric/labels chỉ là minh họa; kiểm tra schema trong Explore trước khi dùng.

### 4.1. Request rate: bối cảnh tải

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
~~~

Đặt visualization **Time series**, unit **requests/sec**, title “Request rate — req/s”. `$__rate_interval` do Grafana nội suy; nó giúp chọn cửa sổ rate dựa trên scrape interval/query interval khi cấu hình phù hợp.

Request rate cần thiết vì error rate tăng có thể đi cùng traffic mix hoặc volume thay đổi. Một tỷ lệ lỗi 10% trong 10 req/min có ý nghĩa khác 10% trong 100.000 req/min.

### 4.2. Error rate 5xx theo service

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      code=~"5.."
    }[$__rate_interval]
  )
)
~~~

Unit **requests/sec**. Đây là **tốc độ request lỗi**, không phải tỷ lệ lỗi. Nếu tên label status thực là `status_code`, thay `code` bằng label thật. Nếu metric không phân biệt 5xx, cần sửa instrumentation/schema trước khi dựng panel.

### 4.3. Error ratio: 5xx / tất cả requests

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      code=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
~~~

Kết quả **ratio từ 0 đến 1**. Trong Grafana, chọn Unit **Percent (0.0–1.0)** để raw 0.03 hiển thị **3%**, không nhân thêm 100. Nếu không có traffic, mẫu số có thể bằng 0; nếu thiếu series, kết quả có thể không tồn tại. **No data không mặc định là 0% lỗi**. Với alert, định nghĩa No Data/Error policy riêng.

Khi có retry, chọn rõ request population: một user interaction có thể sinh nhiều HTTP attempts. Counter HTTP attempts không nhất thiết tương đương số người dùng bị ảnh hưởng.

### 4.4. p95 latency từ classic histogram

Giả định `http_request_duration_seconds_bucket` là classic Prometheus histogram với labels `service`, `environment` và `le`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        service=~"${service:regex}",
        environment=~"${environment:regex}"
      }[$__rate_interval]
    )
  )
)
~~~

Với metric có hậu tố `_seconds`, raw result tính bằng **giây**: đặt Unit **seconds** để Grafana định dạng nhất quán (có thể tự hiển thị dưới dạng ms khi đủ nhỏ). Chỉ dùng Unit **milliseconds** nếu query đã chuyển raw result sang mili giây, chẳng hạn nhân `1000`; không đổi unit mà bỏ qua hệ số chuyển đổi. p95 là **ước lượng quantile** từ histogram buckets, không phải average latency và không phải p95 tính từ một trace đơn lẻ.

### 4.5. p99 và latency theo từng version

Nếu instrumentation có label `version` hoặc workload/deployment label được nối hợp lệ, có thể phân tách:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service, version) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="production"
      }[5m]
    )
  )
)
~~~

Phân tách version đặc biệt hữu ích trong canary. Tuy nhiên, không phải hệ thống nào cũng có version label; không suy version từ tên pod không ổn định nếu chưa có quy tắc mapping. Nếu traffic đến mỗi version ít, p99 có thể dao động mạnh và phụ thuộc bucket resolution.

### 4.6. Những lỗi PromQL cần tránh

- **Counter phải được rate trước khi aggregate:** `sum(rate(counter[5m]))`, không tính rate trên tổng raw counter vì có thể che counter reset.
- **Histogram quantile cần giữ `le`** khi aggregate classic histogram.
- **Error ratio cần cùng population** ở tử và mẫu; không dùng tổng của một route chia cho tổng service.
- **Không trung bình p95 của từng pod** để suy ra p95 toàn service; aggregate buckets trước rồi tính quantile.
- **Cửa sổ rate là cửa sổ trượt**; marker ở 10:05 có thể xuất hiện gần biến động do tính trung bình trên nhiều phút, không có nghĩa hệ thống đổi trạng thái chính xác tại 10:05.
- **p95 của metric và duration của trace có semantics khác nhau**; trace sampling không nhất thiết đại diện toàn traffic.

## 5. Bố trí dashboard để đọc đúng mốc phát hành

### 5.1. Bố cục gợi ý

~~~text
Dashboard: Checkout / production                 Time range: absolute UTC
+----------------------------+-----------------------------+
| Request rate (req/s)       | Error ratio (%), 5xx rate   |
| Deploy markers              | Deploy markers              |
+----------------------------+-----------------------------+
| p95 latency (seconds)      | p99 latency (seconds)       |
| Deploy markers              | Deploy markers              |
+----------------------------+-----------------------------+
| Errors by version/pod      | Latency by version/pod      |
| Canary vs stable            | Canary vs stable            |
+----------------------------+-----------------------------+
| Loki logs / Trace links / release runbook      |
+----------------------------------------------------------+
~~~

Chọn **cùng time range/timezone** cho các panel liên quan để marker nằm nhất quán. Time series của Prometheus có thể có query step khác nhau do panel width; xem Query Inspector nếu cần so thời điểm tăng chính xác.

### 5.2. Các biến dashboard

- `$service`: tên service.
- `$environment`: production/staging.
- `$cluster`: cụm, khi một environment có nhiều cụm.
- `$version`: lọc rollout/canary nếu metric có version label.
- `$region`: địa lý/zone khi cần drilldown.

Ở selector PromQL, biến multi-value thường dùng cú pháp regex `${service:regex}` nếu variable cho phép nhiều giá trị; không áp dụng một cách máy móc cho datasource khác. Với nguồn annotation, xác minh khả năng nội suy biến và filter semantics của plugin. Dashboard biến đổi ngữ cảnh không tự lọc mọi annotation nếu query nguồn không tham chiếu biến.

### 5.3. Cách đọc hai đường song song

Giả sử một annotation rollout-start ở 10:05:

- Error ratio bắt đầu tăng ở khoảng 10:07.
- p95 tăng từ 10:09.
- Request rate vẫn ổn định.
- Canary mới có 10% traffic đến 10:12.

Điều này phù hợp với giả thuyết release tác động đến canary, nhưng cần so error ratio **của canary** với stable và kiểm tra deployment phase. Không nên lấy tổng metric toàn service để kết luận 100% traffic bị lỗi.

### 5.4. Những panel có thể không hiển thị annotation

Không phải visualization nào cũng hỗ trợ marker giống Time series, và annotation query có thể bị ẩn/tắt tại dashboard hoặc panel tùy version. Khi marker không hiện ở Stat, Table hay một plugin đặc thù, dùng Time series làm trục thời gian chính và bổ sung bảng “Recent deployments” từ nguồn sự kiện để tránh che mất thông tin.

## 6. Tạo annotation thủ công trong Grafana

### 6.1. Khi nào nên tạo thủ công?

Tạo annotation thủ công phù hợp với bài lab, một lần thay đổi đột xuất hoặc lúc pipeline chưa tích hợp. Trong vận hành lặp lại, tự động hóa từ nguồn sự kiện đáng tin cậy sẽ giảm sai lệch timestamp và bỏ sót mốc.

Một quy trình tổng quát:

1. Mở dashboard ứng dụng và chọn **time range** bao phủ thời điểm phát hành.
2. Chọn panel Time series có trục thời gian rõ ràng, ví dụ error ratio hoặc p95.
3. Dùng chức năng **Add annotation** tại vị trí thời gian cần ghi (menu/toolbar/context action phụ thuộc phiên bản Grafana và chế độ chỉnh sửa).
4. Nhập text có cấu trúc: `checkout v2.7.4 — canary 10%, deploy-1842`.
5. Gắn tags `deploy`, `service:checkout`, `env:production`, `phase:canary-10`.
6. Kiểm tra marker nằm đúng mốc giờ đã chọn; lưu annotation và dashboard nếu UI yêu cầu.
7. Đổi timezone dashboard rồi kiểm chứng marker vẫn đại diện **cùng một thời điểm thực**.
8. Kiểm tra marker có hiển thị trên các Time series panels liên quan; nếu không, xem cấu hình annotations và phạm vi panel/dashboard.

Tên nút có thể thay đổi theo Grafana version; kiểm tra giao diện thực thay vì dựa vào một vị trí nút cố định. Người dùng cần đủ quyền tạo annotation trong tổ chức/dashboard; chỉ có quyền xem dashboard chưa chắc đủ.

### 6.2. Đọc và chỉnh annotation

Khi hover/click marker, kiểm tra nội dung đủ để xác định **service, phiên bản, phase và thời điểm**. Nếu annotation bị đặt sai thời điểm hoặc sai environment, sửa hoặc xóa theo quyền tương ứng; tránh thêm một marker thứ hai chỉ để đính chính mà không giải thích marker cũ. Trong môi trường cần audit, lịch sử sửa/xóa phải theo chính sách sự kiện của tổ chức.

**Trường hợp không thấy marker:** kiểm tra time range, timezone, annotation query đang bật, panel có hỗ trợ hiển thị, tags filter và quyền. Việc marker không hiển thị không đồng nghĩa nguồn sự kiện chưa ghi lại deploy.

### 6.3. Dashboard annotation và query-based annotation

Có hai hướng thực hiện phổ biến:

- **Annotation lưu trong Grafana:** người dùng hoặc CI/CD tạo bằng UI/API, lưu metadata annotation trong môi trường Grafana.
- **Annotation query từ datasource:** dashboard có annotation query đọc các deployment events đã lưu trong PostgreSQL, Loki hoặc datasource/plugin hỗ trợ. Mốc được dựng từ dữ liệu nguồn, thuận lợi khi CI/CD đã có hệ thống ghi sự kiện.

Tùy Grafana version, mặc định có thể có annotation query nội bộ, ví dụ annotation đã tạo trên dashboard và các alert-related annotations. Việc bật/tắt, màu, tags hay cách đưa vào nhiều panel phụ thuộc cấu hình. Không coi annotation query là một panel query PromQL; nó là một cấu hình nguồn sự kiện cho dashboard.

## 7. Tự động đặt mốc từ CI/CD qua Grafana Annotations HTTP API

### 7.1. Luồng sự kiện có thể kiểm chứng

~~~mermaid
flowchart LR
  A[Pipeline deploy] --> B[Deployment record: ID, version, phase]
  B --> C{Ghi sự kiện có timestamp UTC}
  C --> D[Grafana Annotations API]
  D --> E[Dashboard: deploy markers]
  A --> F[Kubernetes/Release controller]
  F --> G[Metrics Prometheus]
  F --> H[Logs Loki]
  F --> I[Traces Tempo]
  E --> J[Incident triage]
  G --> J
  H --> J
  I --> J
~~~

**Chỉ thị cho pipeline:** mốc nào phải gắn với trạng thái đã được xác nhận. Với rollout-start, ghi khi bắt đầu được xác nhận; với rollout-complete, ghi sau khi orchestrator báo thành công theo điều kiện tổ chức định nghĩa. Tránh phát marker “success” ngay sau lệnh deploy nếu workload còn đang khởi tạo.

### 7.2. Payload mẫu cho API

Grafana cung cấp HTTP API tạo annotation, thường qua `POST /api/annotations`. Ví dụ sau minh họa một **dashboard-scoped annotation** với UID dashboard đã biết; trường `time` là Unix timestamp **milliseconds**, không phải seconds.

~~~json
{
  "dashboardUID": "checkout-production",
  "time": 1796699100000,
  "tags": [
    "deploy",
    "service:checkout",
    "env:production",
    "phase:rollout-start",
    "version:v2.7.4"
  ],
  "text": "checkout v2.7.4 rollout-start; deploy=deploy-1842; traffic=10%; https://ci.example.invalid/runs/deploy-1842"
}
~~~

Trong ví dụ trên, `time` là `1796699100000`, tương ứng `2026-12-08T03:05:00Z`. Một region annotation (nếu phiên bản API/đối tượng hỗ trợ) có thể thêm `timeEnd` để mô tả lúc rollout kết thúc. Không nhầm đơn vị seconds/milliseconds; nhầm đơn vị sẽ đẩy marker về năm 1970 hoặc tương lai.

**Ví dụ gửi request từ pipeline** sau khi tạo file `annotation.json` hợp lệ và cấu hình service account token an toàn:

~~~bash
curl --fail-with-body -X POST "$GRAFANA_URL/api/annotations" \
  -H "Authorization: Bearer $GRAFANA_SERVICE_ACCOUNT_TOKEN" \
  -H "Content-Type: application/json" \
  --data-binary @annotation.json
~~~

Ví dụ dùng tên biến môi trường để minh họa; CI/CD thật cần secret manager và không in token vào logs. Tùy phiên bản `curl`, tùy chọn `--fail-with-body` có thể không có; dùng cách kiểm tra HTTP status/error tương thích. URL phải là endpoint Grafana của môi trường được phép, không dùng production token cho staging.

Đảm bảo service account có quyền tạo annotation theo RBAC của tổ chức. HTTP response cần được kiểm tra: 2xx là thành công ở tầng API, nhưng vẫn phải xác minh marker được hiển thị đúng dashboard/time range. Trả 401/403 có thể do token/quyền; 404 có thể do URL/UID; 400 có thể do payload/time sai.

### 7.3. Vấn đề idempotency và retry

Pipeline có thể retry khi timeout. Nếu request tạo annotation đã thành công nhưng response bị mất, lần retry có thể tạo **marker trùng**. Không mặc định API tự deduplicate theo deployment ID.

Giải pháp:

- Dùng deployment event store có `event_id` duy nhất và ghi trạng thái đã publish.
- Nếu cần, kiểm tra annotation đã tồn tại theo cơ chế đọc/lọc được phép trước khi tạo; vẫn cần xử lý race condition.
- Lưu annotation ID do API trả về để có thể cập nhật/xóa bằng quyền được kiểm soát.
- Với events có tính audit cao, ưu tiên một nguồn sự kiện chuẩn và query-based annotations, thay vì tạo nhiều bản sao thiếu khóa duy nhất.
- Ghi sự kiện failed publish vào CI/CD logs/metrics và retry theo chính sách, không làm deployment thất bại chỉ vì hệ thống quan sát tạm unavailable trừ khi tổ chức yêu cầu.

### 7.4. Đưa mốc đến dashboard nào?

Với nhiều application dashboards, không nên hardcode hàng trăm dashboard UID trong từng pipeline mà không có quản lý tập trung. Có thể:

- Dùng một dashboard sản phẩm theo service/environment.
- Tổ chức mốc phát hành trong deployment-events datasource và các dashboard tự query theo biến.
- Dùng Grafana annotations phù hợp với dashboard/organization theo khả năng phiên bản, kết hợp tags/service scope rõ.
- Lưu release record trung tâm để hỗ trợ các công cụ ngoài Grafana.

Cần kiểm tra phạm vi của annotation: một marker được gắn với dashboard cụ thể chưa chắc tự xuất hiện ở dashboard khác. Nếu nhiều dashboard cần cùng sự kiện, thiết kế nguồn sự kiện dùng chung hoặc annotation query thay vì kỳ vọng dashboard UID tự lan truyền.

## 8. Query-based annotations từ hệ thống lưu release events

### 8.1. Khi nào phù hợp?

Nếu deployment pipeline đã lưu lịch sử vào một bảng events hoặc log stream có cấu trúc, dashboard có thể dùng datasource annotation query để hiển thị dữ liệu đó. Ưu điểm: có nguồn sự thật chung, lọc theo tenant/service/version và dễ đối chiếu với audit trail.

**Lưu ý:** cú pháp field/time/tags và khả năng query annotations thay đổi theo plugin/phiên bản. Ví dụ dưới là ý tưởng thiết kế để xác minh trên datasource thật, không phải cam kết mọi plugin đều hỗ trợ cùng schema.

### 8.2. Ví dụ SQL đọc một bảng deployment events

Giả định có bảng PostgreSQL `deployment_events` với cột `event_time` kiểu `timestamptz`, `service`, `environment`, `version`, `phase`, `deployment_id`. Query chỉ đọc:

~~~sql
SELECT
  event_time AS "time",
  CONCAT(service, ' ', version, ' — ', phase,
         ' (', deployment_id, ')') AS "text",
  CONCAT('deploy,service:', service,
         ',env:', environment) AS "tags"
FROM deployment_events
WHERE $__timeFilter(event_time)
  AND service = 'checkout'
  AND environment = 'production'
ORDER BY event_time ASC;
~~~

Tùy PostgreSQL annotation query editor, field mapping có thể yêu cầu `time`, `text`, `tags` hoặc cấu hình tương ứng. Cần kiểm tra output trong Grafana và việc tags được parse đúng. Cột thời gian phải là timestamp hợp lệ, không tự cắt chuỗi giờ địa phương thành UTC.

Ví dụ cố định service/environment để tránh nhập giá trị biến dashboard trực tiếp vào SQL. Khi triển khai variables, dùng cú pháp và cơ chế escaping/filter có hỗ trợ trong datasource/plugin; không nối text chưa kiểm soát thành SQL tùy ý. Datasource account nên được cấp quyền `SELECT` tối thiểu.

### 8.3. Ví dụ sự kiện deploy dưới dạng logs Loki

Nếu CI/CD gửi JSON logs cho release events với labels đáng tin cậy `job="deployment-events"` và `environment="production"`:

~~~logql
{job="deployment-events", environment="production"}
| json
| service="checkout"
| phase="rollout-start"
~~~

Đây là query để **kiểm tra release event log trong Explore**. Để dùng làm Grafana annotation query, cần xác minh Loki datasource/phiên bản hỗ trợ annotation queries và cách trường timestamp/text/tags được ánh xạ. Nếu log timestamp là thời điểm ingest thay vì deployment event time, marker có thể lệch; điều chỉnh nguồn event hoặc pipeline timestamp một cách có kiểm soát.

### 8.4. Lọc mốc và tránh nhiễu

Dashboard checkout production không nên tải mọi deploy của toàn cluster. Chọn filter:

- `service=checkout`.
- `environment=production`.
- Region/cluster khi có nhiều nhóm độc lập.
- Phase liên quan trực tiếp: rollout-start, traffic-shift, complete, rollback.
- Tối đa sự kiện trong time range phù hợp; quá nhiều markers khiến đồ thị khó đọc.

Nếu annotation query dùng tags/filter, kiểm tra đó là tag của annotation hay label của datasource. Hai hệ thống lọc có thể khác nhau.

## 9. Đặt marker đúng lúc: thời gian, cửa sổ rate và rollout kéo dài

### 9.1. Ba đường thời gian cần phân biệt

~~~text
Thời điểm thực      10:00      10:05       10:10      10:15      10:20
Deployment          baseline   started     canary 50% complete    stable
Telemetry events               5xx begin   5xx peak             recover
Grafana rate[5m]             tăng dần / mượt trong cửa sổ trượt
~~~

Nếu panel error ratio dùng `rate(...[5m])`, giá trị tại 10:10 phản ánh tốc độ trung bình ước tính trong cửa sổ kết thúc 10:10. Tín hiệu thay đổi có thể xuất hiện từ từ thay vì một bước nhảy ngay tại marker 10:05. Ngoài ra, query step, scrape interval, missing samples và histogram bucket size đều ảnh hưởng hình dạng đường.

### 9.2. Event time không phải receive time

Giả sử rollout bắt đầu 10:05 nhưng pipeline gửi event tới Grafana lúc 10:09 sau retry. Marker phải đặt tại **10:05** nếu có event time đáng tin cậy; đồng thời có thể lưu receive time trong event store để điều tra độ trễ event. Không sửa giờ deploy theo thời điểm dashboard được mở.

### 9.3. UTC, timezone và daylight-saving

Lưu event time dưới dạng UTC. Grafana có thể hiển thị theo browser timezone hoặc timezone chọn trên dashboard. Với `Asia/Ho_Chi_Minh`, giờ địa phương là UTC+07 quanh năm; nơi có DST phải cẩn thận khi so giờ địa phương trong các tháng chuyển mùa. Báo cáo incident nên lưu **timestamp UTC tuyệt đối** để người ở nhiều khu vực truy vấn đúng cùng dữ liệu.

### 9.4. Cân nhắc lệch thời điểm quan sát

Một deployment có thể làm tăng latency sau vài phút do:

- Cache warm-up hoặc mất cache.
- Connection pool/DB migration.
- Pod readiness, rolling restart, tăng replicas.
- Queue backlog tích lũy.
- Feature flag chỉ áp dụng sau config propagation.
- Traffic shift dần sang canary.
- Async jobs kích hoạt sau khi deploy.

Vì vậy mốc phát hành giúp chia time range thành các cửa sổ **trước/đang/sau rollout**, nhưng cần hiểu độ trễ phản ứng của hệ thống. Không bắt buộc metric phải đổi chính xác tại cùng timestamp để release có liên quan.

### 9.5. Khi nào sử dụng nhiều marker?

Nếu rollout có 5%, 25%, 50%, 100%, hãy ghi event theo từng phase hoặc ít nhất start/end. Đặc biệt với canary, một marker duy nhất "deployed" sẽ che mất quan hệ dose–response giữa traffic phần trăm và tỷ lệ lỗi của version mới.

## 10. Canary, control và cách tránh kết luận nhân quả sai

### 10.1. So canary với stable theo cùng điều kiện

Giả sử checkout production nhận 1.000 requests/phút. Tại phase 10% canary:

| Phiên bản | Requests/phút | 5xx/phút | Error ratio |
| --- | ---: | ---: | ---: |
| stable v2.7.3 | 900 | 9 | 1% |
| canary v2.7.4 | 100 | 12 | 12% |
| **Toàn service** | **1.000** | **21** | **2,1%** |

Error ratio toàn service chỉ tăng từ 1% lên 2,1%, nhưng canary lỗi **12%**, gấp nhiều lần stable. Nếu chỉ xem biểu đồ tổng, kết quả có thể bị xem nhẹ.

**Điều kiện:** metric phải có label `version` hoặc cách mapping request đến deployment chính xác; không bịa ra nhóm canary từ marker. Cần kiểm tra routing có thật sự phân phối 10% request cho mỗi route/tenant hay không.

### 10.2. PromQL so tỷ lệ lỗi theo version

Giả sử label `version` hiện diện trong request counter:

~~~promql
sum by (version) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      code=~"5.."
    }[5m]
  )
)
/
sum by (version) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

Đây là error ratio theo version. Không dùng group `by(version)` nếu instrumentation chưa có version label hoặc không phân loại được version tại thời điểm request. Nếu version label thay đổi mỗi pod restart, xem lại cách ghi nhãn cho ổn định.

### 10.3. Các biến nhiễu (confounders)

Những thay đổi có thể đồng thời xảy ra với deploy:

- Traffic tăng, đổi giờ cao điểm hoặc tải do chiến dịch.
- Tỷ trọng route/tenant/region thay đổi.
- Một dependency như database, payment gateway hoặc cache gặp sự cố.
- Hạ tầng thay đổi CPU/memory limits, autoscaling hoặc network.
- Feature flag bật cho nhóm người dùng không trùng canary.
- Instrumentation thay đổi tên metric, sampling hoặc histogram buckets.
- Retry tăng làm số HTTP attempts khác số user operations.
- Query/filter variable không còn giữ nguyên scope.

Nếu trước/sau deploy là các population khác nhau, so sánh raw p95/error ratio có thể bị đánh lừa. Cần phân tầng theo version, route, region, traffic class và đối chiếu nhóm control phù hợp.

### 10.4. Thiết kế kết luận dựa trên mức bằng chứng

| Mức | Bằng chứng | Kết luận hợp lý |
| --- | --- | --- |
| Quan sát | Marker deploy gần lúc 5xx tăng | Có tương quan thời gian |
| So sánh | Canary lỗi hơn stable cùng route/traffic mix | Có tương quan mạnh hơn với version mới |
| Đối chiếu | Logs/trace IDs chỉ ra lỗi ở code mới trên canary | Giả thuyết version mới có cơ sở |
| Thử nghiệm | Giảm canary/rollback, lỗi giảm trong điều kiện tương đương | Bằng chứng hỗ trợ tác động nhân quả |
| Kết luận chính thức | Kết hợp kiểm chứng, loại trừ confounders, postmortem | Xác định nguyên nhân với giới hạn được nêu |

Ngay cả khi rollback làm lỗi giảm, vẫn cần xét đồng thời có fix dependency, autoscaling hoặc traffic shift khác. Một thí nghiệm tốt đo tác động theo cùng SLI và có baseline/control.

## 11. Điều tra sự cố bằng đường liên kết metrics → logs → traces

### 11.1. Từ marker tới Prometheus

1. Chọn mốc `rollout-start` trên Time series.
2. Chụp/ghi timestamp UTC, service, environment, version, deploy ID và phase.
3. So error ratio/p95/p99 trước, trong và sau rollout theo cửa sổ được định nghĩa.
4. Kiểm tra request rate, histogram sample count, replica count và `up`/scrape health.
5. Nếu có version label, so canary với stable.
6. Kiểm tra Query Inspector để biết actual PromQL sau nội suy, range selector và step.

### 11.2. Từ 5xx tới Loki logs

Ví dụ LogQL cho log errors checkout (schema minh họa):

~~~logql
{service_name="checkout", environment="production"}
| json
| level="error"
~~~

Xem error type, route, deployment version và trace ID nếu có. Một log event không đại diện một request, và logs có thể bị sampling/filter. Đừng thay Prometheus error counter bằng số error log lines rồi tự coi đó là request rate.

### 11.3. Từ Loki tới Tempo trace

Khi log có `trace_id`, dùng derived field/data link (nếu cấu hình) hoặc sao chép ID để tra cứu trực tiếp trong Tempo. Kiểm tra span status, downstream calls, duration và parent-child. Trace có thể không tìm thấy do sampling, ingest, retention hoặc sai tenant; không kết luận request không xảy ra.

Ví dụ TraceQL tìm spans của checkout:

~~~traceql
{ resource.service.name = "checkout" }
~~~

TraceQL query này chỉ là điểm khởi đầu; tên resource/attribute phải khớp telemetry thật. Với trace ID cụ thể, direct trace lookup cho phép kiểm tra request đã biết rõ hơn search diện rộng.

### 11.4. Luồng điều tra khép kín

~~~mermaid
flowchart TD
  A[Release annotation: service/version/phase/time] --> B[Prometheus: throughput, 5xx ratio, p95/p99]
  B --> C{Có thay đổi so baseline/control?}
  C -- Không --> D[Kiểm tra time window, volume, sampling và labels]
  C -- Có --> E[Phân tầng canary/stable, route, region]
  E --> F[Loki: logs với version, request ID, trace ID]
  F --> G[Tempo: trace ID và spans]
  G --> H[Đối chiếu deploy events, config và dependencies]
  D --> H
  H --> I[Kết luận có bằng chứng, ghi độ chắc chắn]
~~~

### 11.5. Khi không có liên kết ID

Nếu logs không chứa trace ID, chưa có exemplars hoặc Tempo không giữ trace, vẫn có thể phân tích theo **service + environment + version + time range** và nêu giới hạn. Đây là tương quan theo phạm vi, không phải bằng chứng các bản ghi thuộc cùng request. Đề xuất bổ sung context propagation, structured logging và trace-to-logs link ở bước cải thiện observability sau incident.

## 12. Chọn cửa sổ so sánh trước và sau phát hành

### 12.1. Baseline, rollout và stabilization window

Thay vì đặt một đường dọc rồi lấy trung bình “bên trái/bên phải”, hãy định nghĩa ba loại khoảng:

- **Baseline:** khoảng trước release có traffic và workload tương đương, ví dụ 30 phút ngay trước rollout.
- **Rollout window:** khoảng ứng dụng chuyển dần giữa các version, có thể lẫn pods/traffic của bản cũ và mới.
- **Stabilization window:** khoảng sau khi rollout-complete, đủ thời gian cho cache, queue, autoscaling hoặc config propagation ổn định.

Với rollback, thêm **rollback window** và **post-rollback**. Chọn độ dài các khoảng theo loại service và SLO, không mặc định 5 phút đủ cho mọi hệ thống. Nếu có batch jobs theo giờ hoặc chu kỳ traffic ngày/tuần, so một khoảng sát cạnh có thể sai do seasonality.

### 12.2. So sánh error ratio không bị lệch mẫu số

Giả sử 5 phút baseline có 10 lỗi trên 1.000 requests (1%), và 5 phút sau rollout có 20 lỗi trên 100 requests (20%). Phải trình bày cả **lỗi tuyệt đối**, **tổng request** và **ratio**. Tỷ lệ 20% rất đáng chú ý, nhưng 100 requests là sample nhỏ, đặc biệt khi phân tích theo route.

Nếu gom các khoảng, tính:

\[
\text{error ratio} = \frac{\sum \text{5xx requests}}{\sum \text{all requests}}
\]

Không lấy trung bình không trọng số giữa hai percentages của các nhóm có traffic khác nhau.

### 12.3. p95/p99 trước–sau cần đủ observations

Quantile là hàm phi tuyến. Không nên tính p95 bằng cách lấy trung bình p95 của các pods hoặc của các cửa sổ. Với classic histogram, aggregate **bucket counts/rates đúng population trước khi gọi `histogram_quantile()`**. Nếu lượng request thấp hoặc buckets quá thô, p95/p99 dao động mạnh.

Một mốc deploy xuất hiện ngay cạnh p99 spike không tự động chứng minh hồi quy code. Kiểm tra traffic, route mix, histogram scrape gaps, source labels và thay đổi instrumentation/buckets.

### 12.4. So sánh bằng PromQL offset có kiểm soát

Khi muốn nhìn cùng một query dịch lùi theo thời gian, PromQL có modifier `offset`, ví dụ:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      code=~"5.."
    }[5m] offset 1h
  )
)
~~~

Query trên biểu diễn dữ liệu được đánh giá ở thời điểm sớm hơn 1 giờ theo các mốc hiện tại; **không mặc định là baseline của lần deploy**. Dùng offset chỉ khi các cửa sổ có ý nghĩa so sánh và step/range được kiểm chứng. Với phân tích rollback/canary, thường cần time ranges tuyệt đối và scope theo version hơn là một offset ngẫu nhiên.

### 12.5. Đếm lỗi trên thời lượng hay kiểm tra SLO?

Error ratio trong 5 phút là tín hiệu chẩn đoán nhanh. Nếu hệ thống có SLO theo burn rate hoặc multi-window multi-burn-rate, cần đo theo định nghĩa SLI/SLO riêng và không tự thay bằng một threshold panel. Annotation cho biết **sự kiện release**, còn đánh giá đạt/chưa đạt SLO là quy trình đo lường khác.

## 13. Bài thực hành A — vẽ lỗi và latency quanh rollout giả định

### 13.1. Dữ liệu đầu vào

Tình huống giả định: service checkout production, phiên bản stable `v2.7.3` và candidate `v2.7.4`. Mỗi hàng sau đại diện **một bucket 5 phút kết thúc tại thời điểm ghi trong cột UTC**, không phải một điểm raw counter. Các giá trị p95 được cho sẵn để thực hành đọc biểu đồ; chúng không được suy ra từ tổng errors.

| Bucket end UTC | Requests/5m | 5xx/5m | Error ratio | p95 (s) |
| --- | ---: | ---: | ---: | ---: |
| 03:00 | 500 | 5 | 1,00% | 0,22 |
| 03:05 | 520 | 5 | 0,96% | 0,23 |
| 03:10 | 550 | 16 | 2,91% | 0,42 |
| 03:15 | 600 | 30 | 5,00% | 0,75 |
| 03:20 | 620 | 49 | 7,90% | 0,95 |
| 03:25 | 590 | 35 | 5,93% | 0,79 |
| 03:30 | 560 | 7 | 1,25% | 0,27 |
| 03:35 | 540 | 5 | 0,93% | 0,23 |

Các sự kiện:

| Event time UTC | Event ID | Phase | Version |
| --- | --- | --- | --- |
| 03:05 | deploy-1842 | rollout-start | v2.7.4 |
| 03:10 | deploy-1842 | canary-10 | v2.7.4 |
| 03:15 | deploy-1842 | canary-50 | v2.7.4 |
| 03:20 | deploy-1842 | rollout-complete | v2.7.4 |
| 03:25 | deploy-1843 | rollback-start | v2.7.3 |
| 03:30 | deploy-1843 | rollback-complete | v2.7.3 |

Chọn absolute time range `2026-12-08 02:55:00Z` đến `2026-12-08 03:40:00Z`. Nếu dashboard dùng timezone Việt Nam, đó là khoảng **09:55–10:40 ngày 08/12/2026**.

### 13.2. Đường thử nghiệm không cần metrics thật

Nếu có **PostgreSQL datasource** được phép chạy `SELECT`, query dưới đây dùng các hàng `VALUES` cố định, không đọc/ghi bảng production. Dùng Table/Time series nếu plugin nhận ra trường `time` dạng timestamptz:

~~~sql
SELECT
  t AS "time",
  requests::double precision,
  errors::double precision,
  errors::double precision / NULLIF(requests, 0) AS error_ratio,
  p95_latency_seconds
FROM (
  VALUES
    (TIMESTAMPTZ '2026-12-08 03:00:00+00', 500,  5, 0.22),
    (TIMESTAMPTZ '2026-12-08 03:05:00+00', 520,  5, 0.23),
    (TIMESTAMPTZ '2026-12-08 03:10:00+00', 550, 16, 0.42),
    (TIMESTAMPTZ '2026-12-08 03:15:00+00', 600, 30, 0.75),
    (TIMESTAMPTZ '2026-12-08 03:20:00+00', 620, 49, 0.95),
    (TIMESTAMPTZ '2026-12-08 03:25:00+00', 590, 35, 0.79),
    (TIMESTAMPTZ '2026-12-08 03:30:00+00', 560,  7, 0.27),
    (TIMESTAMPTZ '2026-12-08 03:35:00+00', 540,  5, 0.23)
) AS m(t, requests, errors, p95_latency_seconds)
WHERE $__timeFilter(t)
ORDER BY t;
~~~

Query trả cả `error_ratio` (raw 0–1) và `p95_latency_seconds`. Trong Grafana, có thể chọn fields cần vẽ bằng visualization/transform/field override phù hợp; tránh vẽ ratio và seconds trên cùng trục không có unit tương thích. Không dùng những hàng này để giả vờ đã thu được Prometheus histogram từ hệ thống thực.

### 13.3. Query annotation giả lập

Nếu PostgreSQL annotation query editor trong phiên bản dùng hỗ trợ ánh xạ `time`/`text`/`tags`, có thể thử:

~~~sql
SELECT
  t AS "time",
  event AS "text",
  tags AS "tags"
FROM (
  VALUES
    (TIMESTAMPTZ '2026-12-08 03:05:00+00',
      'deploy-1842 checkout v2.7.4 rollout-start',
      'deploy,service:checkout,env:production'),
    (TIMESTAMPTZ '2026-12-08 03:10:00+00',
      'deploy-1842 checkout v2.7.4 canary-10',
      'deploy,service:checkout,env:production'),
    (TIMESTAMPTZ '2026-12-08 03:15:00+00',
      'deploy-1842 checkout v2.7.4 canary-50',
      'deploy,service:checkout,env:production'),
    (TIMESTAMPTZ '2026-12-08 03:20:00+00',
      'deploy-1842 checkout v2.7.4 rollout-complete',
      'deploy,service:checkout,env:production'),
    (TIMESTAMPTZ '2026-12-08 03:25:00+00',
      'deploy-1843 checkout v2.7.3 rollback-start',
      'rollback,service:checkout,env:production'),
    (TIMESTAMPTZ '2026-12-08 03:30:00+00',
      'deploy-1843 checkout v2.7.3 rollback-complete',
      'rollback,service:checkout,env:production')
) AS e(t, event, tags)
WHERE $__timeFilter(t)
ORDER BY t;
~~~

Nếu datasource/plugin không hỗ trợ dạng annotation SQL này, tạo **sáu annotations thủ công** theo timestamp ở bảng, hoặc chỉ dùng bảng dữ liệu để phân tích trên giấy. **Không cần tạo bảng hoặc chỉnh sửa database.** Mục tiêu bài học là đọc đúng quan hệ giữa marker và metric.

### 13.4. Nhiệm vụ thực hành

1. Dựng Time series cho `error_ratio` với Unit Percent (0.0–1.0), giới hạn Y phù hợp để thấy 0–10%.
2. Dựng Time series riêng cho `p95_latency_seconds`, Unit seconds.
3. Thêm hoặc nạp các mốc annotation và kiểm tra timestamp theo UTC.
4. Chuyển dashboard timezone sang `Asia/Ho_Chi_Minh`; xác nhận marker 03:05 UTC được hiển thị 10:05 địa phương.
5. Xác định mốc bắt đầu tăng rõ nhất của error ratio và p95 theo **bucket kết thúc 5 phút**.
6. Giải thích vì sao marker 03:20 rollout-complete không có nghĩa tất cả lỗi tại bucket 03:20 do phiên bản mới.
7. Tính error ratio ở bucket 03:20 và 03:30 từ counts.
8. Viết kết luận gồm “điều quan sát”, “giả thuyết”, “bằng chứng còn thiếu”.

### 13.5. Đáp án gợi ý

- `03:20`: 49/620 ≈ **7,90%** lỗi; p95 là **0,95s**.
- `03:30`: 7/560 = **1,25%** lỗi; p95 là **0,27s**.
- Error ratio tăng rõ trong các bucket kết thúc 03:10–03:20, đồng thời rollout tăng phần traffic tới bản mới.
- Sau rollback-start 03:25 và rollback-complete 03:30, hai chỉ số giảm.
- Đây là **tương quan có trình tự**, không đủ chứng minh release v2.7.4 là nguyên nhân duy nhất nếu thiếu canary/stable breakdown, logs/traces và kiểm tra dependency/traffic mix.
- Bucket kết thúc 03:10 chứa dữ liệu từ khoảng 03:05–03:10; không thể kết luận mọi lỗi xảy ra đúng tại 03:10 hoặc chỉ sau event canary-10.
- Timezone đổi từ UTC sang UTC+07 chỉ đổi nhãn hiển thị, không đổi event time.

**Tiêu chí đạt:** markers nằm đúng điểm, đơn vị không sai 100 lần, ratios được tính từ counts, diễn giải bucket/rate window đúng và kết luận không vượt bằng chứng.

## 14. Bài thực hành B — thiết kế integration CI/CD và kiểm tra canary

### 14.1. Tình huống

Một pipeline deploy ứng dụng `payment` tới `production` qua ba phase `5% → 25% → 100%`. Dashboard có error ratio/p95 toàn service, nhưng chưa có version label. Nhiệm vụ là thiết kế cách đặt mốc và thu bằng chứng trước khi bật tự động rollback.

### 14.2. Yêu cầu thiết kế

1. Định nghĩa schema event tối thiểu gồm deployment ID, service, environment, version, phase, traffic, event time UTC và URL release record.
2. Chọn nguồn chân lý: Grafana annotation API trực tiếp hoặc deployment-events store với query-based annotations. Nêu cách tránh duplicate khi CI retry.
3. Xác định chính xác điều kiện phát marker `rollout-start`, `canary-25`, `rollout-complete` và `rollback-start`.
4. Viết tên/tags cho ít nhất bốn events; tất cả phải lọc đúng payment production.
5. Đề xuất metric labels hoặc mapping cần bổ sung để so canary với stable.
6. Định nghĩa ít nhất một phép so ratio, một phép so latency, một phép kiểm tra request volume.
7. Nêu cách đối chiếu Loki/Tempo khi không có trace ID đầy đủ trong logs.
8. Xử lý event đến muộn và clock skew giữa CI/CD, cluster và Grafana.
9. Tách câu trả lời “marker có hiển thị” với “release gây regression”.

### 14.3. Hướng giải và tiêu chí

- Phát event ở thời điểm orchestrator/routing **xác nhận** phase, không dùng thời gian pipeline lên lịch.
- Gắn `deployment_id` duy nhất; persist published ID hoặc có nguồn event idempotent.
- Dùng timestamp UTC và hiển thị timezone theo user/dashboard.
- Không thể so canary/stable theo version khi metric thiếu version/traffic mapping đáng tin cậy. Đề xuất bổ sung `service_version`, deployment label hoặc báo cáo routing weights từ service mesh.
- So error ratio numerator/denominator cùng scope và p95 từ histogram đúng buckets; kiểm tra traffic volume tối thiểu.
- Với rollback, ghi marker bắt đầu/kết thúc riêng và đánh giá các cửa sổ ổn định sau rollback.
- Không dùng việc log/trace sampled bị thiếu để chứng minh không có lỗi.
- Trước khi tự động rollback theo threshold, cần quy tắc SLO/alert, confidence, window, No Data policy, guardrails và người chịu trách nhiệm.

**Tiêu chí đạt:** bản thiết kế bảo đảm mốc đáng tin cậy, rollback không dựa trên nhầm lẫn time range, và chứng minh được canary/stable trước khi quyết định.

## 15. Sai sót thường gặp khi gắn release markers

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Không thấy annotation | Query bị disable, time range không chứa event, panel không hỗ trợ | Kiểm tra dashboard annotation settings, range, datasource |
| Marker nằm ở năm 1970 | Dùng Unix seconds thay vì milliseconds trong API | Kiểm tra timestamp unit và conversion |
| Marker lệch 7 giờ | Ghi local time như UTC hoặc hiển thị timezone khác | Dùng ISO 8601 UTC và đối chiếu local |
| Marker hiện trên sai dashboard | UID/tenant/tags/scope không đúng | Kiểm tra dashboard UID, environment, event source |
| Annotation production xuất hiện trên staging | Query không lọc environment | Áp dụng service/environment/cluster filters |
| Cùng deploy tạo nhiều markers y hệt | Pipeline retry thiếu deduplication | Dùng event_id/publish record; xác minh idempotency |
| Chỉ thấy rollout-start, thiếu completed | Pipeline không phát trạng thái cuối hoặc bị lỗi API | Đối chiếu CI/CD events, API status, release controller |
| Mốc deploy đứng sau metric spike | Event ingestion delay hoặc timestamp không chuẩn | So event time, receive time và clock |
| Lỗi tăng nhưng p95 không tăng | Lỗi fail-fast, ít requests hoặc histogram không bao phủ failed requests | Kiểm tra histogram observations và route mix |
| p95 tăng nhưng 5xx không đổi | Downstream chậm, queueing, retries hoặc timeout chưa thành 5xx | Đối chiếu traces, logs và request rate |
| 5xx ratio không hiện khi service không có traffic | Mẫu số bằng 0 hoặc missing metric series | Hiển thị No data có chủ đích; không thay bằng 0% |
| Canary 12% lỗi nhưng tổng service chỉ 2% | Canary có traffic share thấp | Tách metrics theo version và traffic population |
| Marker quá dày, không đọc được | Query nạp mọi deployment trong cluster | Lọc service/environment/phase, nhóm events |
| Rollback có hiệu lực nhưng error ratio giảm chậm | Sliding rate window và request/drain backlog | Kiểm tra range selector, step, stabilization time |
| API trả 401/403 | Service account không đủ quyền hoặc token sai | Kiểm tra Grafana RBAC và secret management |
| API tạo marker nhưng marker không hiện | Scope, annotation query và visibility không phù hợp | Tra annotation record rồi kiểm tra dashboard settings |
| Lỗi ở một region nhưng metric là tổng | Aggregation che vùng ảnh hưởng | Phân tách region/cluster trước kết luận |
| Trace không tìm thấy sau release | Sampling, ingest, retention hoặc sai tenant | Kiểm tra Tempo datasource/tenant, log trace_id, sampling |

## 16. An toàn, phân quyền và quản trị deployment events

### 16.1. Tách quyền đọc dashboard và ghi annotations

Không dùng tài khoản admin chung cho mọi pipeline. Tạo Grafana service account với phạm vi quyền tối thiểu để publish annotations theo khả năng RBAC của phiên bản. Token phải được quản lý trong CI/CD secret store, có rotation và không được in ra console hoặc annotation text. Nếu một số nhóm chỉ được xem dashboard, không cấp quyền tạo/sửa event bừa bãi.

### 16.2. Annotation là dữ liệu vận hành có vòng đời

Một event release có thể chứa tên service, version, Git SHA, đường dẫn artifact và người phụ trách. Đây là metadata vận hành có thể nhạy cảm. Cần chính sách:

- Không ghi secret, access token, payload request hoặc dữ liệu cá nhân vào text/tags.
- Chỉ trỏ tới CI/CD URL mà người xem có quyền, không nhúng thông tin bí mật vào query string.
- Xác định retention, backup và quyền xóa/sửa annotation theo nhu cầu audit.
- Dùng service/environment tags nhất quán, tránh lộ sự kiện tenant khác.
- Đặt rules rõ ràng cho failed/partial/rolled-back releases.
- Kiểm tra datasource permission và proxy/auth ở cả Grafana lẫn backend.

### 16.3. Monitoring hệ thống gửi annotation

Một pipeline có thể deploy thành công nhưng API annotation tạm lỗi. Nên có telemetry riêng cho số lần gửi event, thành công/thất bại, retry và độ trễ event-time-to-visible-time. Nếu thiếu marker, người vận hành có thể bỏ lỡ mối liên hệ release–incident; nhưng không nên tự coi không có marker là không có deploy.

### 16.4. Provisioning và nguồn chân lý

Khi dashboard được provisioning dưới dạng JSON hoặc qua API, annotation query settings/UIDs có thể là một phần cấu hình được quản lý bằng code. Hãy xuất/cập nhật cấu hình từ đúng Grafana version, giữ source control và kiểm tra sau deploy dashboard. Không chỉnh JSON thủ công một cách mù quáng rồi kỳ vọng settings được giữ qua provisioning. Release events là **dữ liệu động**, nên phân biệt với **cấu hình dashboard** tĩnh.

## 17. Sơ đồ quyết định khi nghi release gây lỗi

~~~mermaid
flowchart TD
  A[Error ratio hoặc p95 tăng] --> B[Kiểm tra time range, labels, sample count]
  B --> C{Có marker release trong thời gian liên quan?}
  C -- Không --> D[Kiểm tra CI/CD event store và annotation query]
  C -- Có --> E[Đọc event_time, phase, version, traffic share]
  D --> F[Kiểm tra confounders: tải, dependency, telemetry]
  E --> G{Có dữ liệu canary và stable?}
  G -- Có --> H[So version dưới cùng traffic class]
  G -- Không --> I[Thu thêm version/routing labels; không suy từ tổng]
  H --> J[Loki logs và Tempo traces theo ID]
  I --> J
  J --> K[Đối chiếu control, rollback và stabilization]
  F --> K
  K --> L[Viết kết luận phân biệt quan sát và nguyên nhân]
~~~

Trước khi quyết định rollback, cần xác minh mốc deployment không nhầm môi trường/version, biến động có ý nghĩa so với baseline và có chỉ báo đủ mạnh từ SLI, logs/traces hoặc control. Hành động rollback là quyết định vận hành riêng, không do vạch annotation tự kích hoạt.

## 18. Checklist hoàn thành dashboard ứng dụng có mốc phát hành

- [ ] Dashboard hiển thị request rate, 5xx rate/ratio và p95/p99 theo cùng service/environment.
- [ ] PromQL dùng rate per-series trước khi aggregate; histogram quantile giữ `le`.
- [ ] Metric units, ratio 0–1 và Percent formatter không bị sai hệ số.
- [ ] Các panel liên quan dùng time range/timezone nhất quán.
- [ ] Annotation có service, environment, version, deploy ID, phase và event time.
- [ ] Timestamp UTC là event time đáng tin cậy, không nhầm receive time hay milliseconds/seconds.
- [ ] Rollout-start, canary phases, completed và rollback được phân biệt.
- [ ] Annotation scope/filter khớp dashboard variables; production không lẫn staging.
- [ ] Marker xuất hiện đúng ở ít nhất một Time series panel thực tế.
- [ ] Pipeline retry không tạo duplicated events không chủ đích.
- [ ] Source event được kiểm tra khi marker thiếu; không coi không có marker là không có deploy.
- [ ] Có chỉ số version/canary/stable hoặc ghi rõ hạn chế khi chưa có.
- [ ] Error ratio có mẫu số cùng population, đủ traffic và No Data được xử lý rõ.
- [ ] p95/p99 có histogram đủ observations; không trung bình các quantiles của pod.
- [ ] Baseline, rollout, stabilization và rollback windows có định nghĩa.
- [ ] Đã kiểm tra traffic mix, dependency incidents, config flags và metric schema changes.
- [ ] Loki logs/Tempo traces được liên kết bằng request/trace IDs khi có.
- [ ] Grafana annotations và datasource permissions dùng nguyên tắc least privilege.
- [ ] Annotation text/tags/link không chứa credentials hoặc PII.
- [ ] Dashboard provisioned được lưu/tái tạo và đã kiểm tra sau thay đổi.
- [ ] Report ghi rõ observation, hypothesis, evidence và phần chưa xác minh.

**Kết luận:** Mốc phát hành có giá trị khi nó nằm trên **cùng trục thời gian** với chỉ số lỗi và độ trễ, mang đúng định danh triển khai và phản ánh chính xác các phase rollout. Dùng annotations để mở một đường điều tra từ deployment record tới Prometheus, Loki và Tempo; dùng canary/control và cửa sổ đo phù hợp để kiểm tra tác động. **Marker cho biết “khi nào thay đổi xảy ra”, không tự trả lời “thay đổi có gây sự cố không”.**

## 19. Tài liệu tham khảo

- Grafana — Annotations: https://grafana.com/docs/grafana/latest/dashboards/annotations/
- Grafana — Annotations HTTP API: https://grafana.com/docs/grafana/latest/developers/http_api/annotations/
- Grafana — Dashboard variables: https://grafana.com/docs/grafana/latest/dashboards/variables/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Prometheus query editor: https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/
- Grafana — PostgreSQL data source: https://grafana.com/docs/grafana/latest/datasources/postgres/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — Alerting: https://grafana.com/docs/grafana/latest/alerting/
- Prometheus — Query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- OpenTelemetry — Traces: https://opentelemetry.io/docs/concepts/signals/traces/

Tài liệu nhánh `latest` có thể mô tả tính năng hoặc tên UI mới hơn phiên bản đang chạy. Trước khi dùng trên hệ thống thật, xác minh API, annotation query schema, quyền của service account, metric labels và hành vi provisioning theo phiên bản Grafana/plugin thực tế. Ví dụ trong bài là **tình huống giả định và truy vấn minh họa**; kết quả vận hành phải được xác minh trên nguồn dữ liệu triển khai thực tế.
