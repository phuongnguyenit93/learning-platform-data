# Phát hiện tín hiệu kiểm tra bị mất bằng hệ thống độc lập

Trong chương **Độ tin cậy luồng cảnh báo** của `DEVOPS_ALERTING_STRATEGY`, bài học này hướng dẫn phát hiện trường hợp hệ thống giám sát không còn phát ra hoặc chuyển được tín hiệu kiểm tra. Một dashboard không có cảnh báo đỏ chưa chắc có nghĩa dịch vụ đang khỏe: Prometheus có thể ngừng scrape, rule evaluator có thể dừng, Alertmanager có thể không gửi notification, hoặc chính kênh nhận cảnh báo có thể bị lỗi. Nếu mọi thành phần cùng phụ thuộc vào một đường giám sát, sự cố của đường đó có thể làm mất luôn tín hiệu báo rằng nó đã hỏng.

Để phát hiện tình huống này, cần một cơ chế kiểm tra độc lập với thành phần đang được kiểm tra. Cơ chế đó có thể theo dõi heartbeat/dead-man signal, chạy synthetic probe từ một failure domain khác, xác nhận notification đã đến đích, và cảnh báo khi tín hiệu mong đợi không xuất hiện đúng hạn. Bài học tập trung vào cách thiết kế sự độc lập thực chất, chọn ngưỡng mất tín hiệu, tránh báo động giả và kiểm thử toàn bộ đường truyền.

## Mục tiêu học tập

Sau bài học, người vận hành có thể:

- Phân biệt dịch vụ không phát sinh lỗi với hệ thống kiểm tra không còn gửi dữ liệu.
- Mô hình hóa đường đi của một tín hiệu kiểm tra từ probe tới người nhận cuối cùng.
- Thiết kế heartbeat, dead-man switch và synthetic transaction có bộ giám sát độc lập.
- Phát hiện dữ liệu không đến, đến trễ, stale hoặc bị mất ở một chặng trung gian.
- Tách failure domain để watchdog không phụ thuộc cùng máy, mạng, tài khoản hoặc nhà cung cấp với pipeline được kiểm tra.
- Chọn chu kỳ, grace period, timeout và SLO phù hợp với độ trễ cho phép.
- Viết cảnh báo no-data, heartbeat stale, probe failure và notification delivery failure.
- Kiểm thử lỗi nguồn, lỗi pipeline, lỗi provider và lỗi chính watchdog.

## 1. Vì sao cần giám sát độc lập

### Không có cảnh báo không đồng nghĩa không có sự cố

Hãy xét một đường truyền cảnh báo điển hình:

```mermaid
flowchart LR
    A[Probe hoặc heartbeat] --> B[Collector / scrape]
    B --> C[Metric store]
    C --> D[Rule evaluator]
    D --> E[Alertmanager]
    E --> F[Notification gateway]
    F --> G[Provider]
    G --> H[Thiết bị / inbox người trực]
```

Mỗi chặng có thể gặp lỗi riêng:

- Probe không chạy hoặc không thể truy cập mục tiêu.
- Collector ngừng scrape, mất mạng hoặc không ghi được sample.
- Metric store hết dung lượng, từ chối ghi hoặc không truy vấn được.
- Rule evaluator không chạy hoặc không đánh giá rule đúng lịch.
- Alertmanager không nhận alert, cấu hình route sai hoặc không gửi notification.
- Notification gateway lỗi, hàng đợi bị kẹt hoặc credential hết hạn.
- Provider giới hạn tốc độ, từ chối yêu cầu hoặc không chuyển tiếp được.
- Thiết bị nhận bị offline, ứng dụng bị đăng xuất hoặc người trực không nhìn thấy thông báo.

Nếu cảnh báo “collector down” cũng được phát và gửi qua chính collector đó, khi collector ngừng hoạt động thì cảnh báo này cũng biến mất. Đây là lỗi giám sát chính nó (monitoring blind spot). Hệ thống độc lập phải có đủ khả năng quan sát sự vắng mặt của tín hiệu mà pipeline chính không thể tự báo.

### Ba câu hỏi cần trả lời

1. **Tín hiệu nào được mong đợi?** Ví dụ heartbeat mỗi phút, synthetic transaction mỗi năm phút, hoặc một notification test sau mỗi lần triển khai.
2. **Ai xác nhận tín hiệu đã tới đâu?** Có thể là một hệ thống ngoài kiểm tra heartbeat, một endpoint độc lập xác nhận delivery, hoặc một thiết bị test nhận thông báo.
3. **Khi tín hiệu biến mất, cảnh báo đi bằng đường nào?** Watchdog phải gửi tới một kênh khác có failure domain đủ độc lập để vẫn hoạt động khi pipeline chính bị lỗi.

## 2. Phân biệt các kiểu kiểm tra

| Kiểu kiểm tra | Kiểm tra điều gì | Phát hiện tốt | Giới hạn |
|---|---|---|---|
| Component health check | Một process, endpoint hoặc dependency có hoạt động không | Service/collector/exporter dừng | Không chứng minh toàn bộ đường cảnh báo hoạt động |
| Scrape/ingestion check | Metric có được thu thập và lưu đúng hạn không | Mất scrape, ingestion delay, no data | Không chứng minh rule hoặc notification đã chạy |
| Rule evaluation check | Rule có được đánh giá và tạo trạng thái mong đợi không | Evaluator dừng, rule lỗi hoặc chậm | Không chứng minh notification tới người nhận |
| Dead-man heartbeat | Tín hiệu định kỳ có đến bộ giám sát độc lập không | Pipeline im lặng hoặc mất heartbeat | Chỉ kiểm tra những chặng nằm trên đường heartbeat |
| Synthetic notification | Một thông báo thử có đi qua provider và tới đích kiểm soát không | Lỗi routing, gateway, provider và delivery | Cần tránh gây nhiễu người trực; có thể không đại diện mọi loại alert |
| End-to-end acknowledgement | Người nhận hoặc hệ thống đích xác nhận đã nhận/ack | Lỗi thiết bị, ứng dụng, inbox hoặc bước xác nhận | Cần endpoint/thiết bị thử và quy trình xác nhận tin cậy |

Không dùng một health endpoint thay cho end-to-end probe. Ví dụ, `HTTP 200` từ Alertmanager API chỉ chứng minh API phản hồi; nó không chứng minh một notification đã được gửi, provider đã chuyển tiếp hoặc người trực đã nhận được thông báo.

## 3. Thiết kế failure domain độc lập

### Độc lập là độc lập với những gì có thể hỏng cùng lúc

Một watchdog đặt trên cùng VM với Alertmanager, dùng cùng cluster DNS, cùng network egress, cùng cloud account và cùng provider có thể mất cùng lúc với pipeline. Khi đó nó chỉ tạo cảm giác an toàn.

Đánh giá độc lập theo các chiều:

- **Compute:** watchdog chạy ở host, cluster, region hoặc nền tảng khác.
- **Network:** có đường egress và DNS riêng hoặc ít nhất có vantage point khác.
- **Identity:** dùng credential riêng, quyền tối thiểu và quy trình rotation độc lập.
- **Storage/state:** lưu thời điểm heartbeat cuối và trạng thái probe ở nơi không phụ thuộc cùng metric store.
- **Provider/channel:** cảnh báo watchdog đi qua provider hoặc kênh khác với đường đang được kiểm tra.
- **Administration:** quyền quản trị, tài khoản cloud và quy trình triển khai không cùng một điểm lỗi duy nhất.

Không phải lúc nào cũng cần tách tất cả thành phần sang một nền tảng hoàn toàn khác. Mục tiêu là xác định failure mode nào cần phát hiện và tránh chia sẻ đúng thành phần có thể làm mất cả pipeline lẫn watchdog. Với kênh paging quan trọng, nên có ít nhất một đường báo động độc lập về nhà cung cấp, thông tin xác thực và điểm nhận.

### Sơ đồ kiến trúc tham khảo

```mermaid
flowchart TB
    subgraph Main[Pipeline cảnh báo chính]
        P[Probe / alert rules] --> AM[Alertmanager]
        AM --> NG[Notification gateway]
        NG --> PV[Provider chính]
        PV --> DEST[Đích nhận thông báo]
    end
    P -->|Heartbeat theo lịch| EXT[Watchdog bên ngoài]
    NG -->|Delivery receipt / test event| EXT
    DEST -->|Test acknowledgement| EXT
    EXT -->|Watchdog alert| ALT[Provider hoặc kênh độc lập]
    ALT --> ONCALL[Đội trực / người giám sát]
```

Watchdog bên ngoài cần theo dõi một tín hiệu có deadline và có thể đối chiếu với lịch mong đợi. Đường `Watchdog alert` phải có cách hoạt động khi provider chính không gửi được. Nếu cả hai đường cuối cùng đều dùng cùng một tài khoản, mạng hoặc ứng dụng nhận, cần ghi nhận đó là rủi ro còn lại.

## 4. Heartbeat và dead-man switch

### Heartbeat là tín hiệu có nhịp mong đợi

Heartbeat là một sự kiện hoặc sample được phát theo chu kỳ. Nó có thể được phát bởi probe runner, một synthetic job hoặc một thành phần xác nhận pipeline đã hoàn thành một vòng kiểm tra. Heartbeat cần mang thông tin đủ để xác định nguồn, môi trường, vùng và thời điểm, ví dụ:

```text
alert_pipeline_heartbeat_timestamp_seconds{
  pipeline="production-alerts",
  environment="production",
  region="ap-southeast-1",
  stage="notification-delivered"
} 1796126400
```

Tên metric và label trên chỉ là ví dụ. Dùng timestamp của lần thành công gần nhất giúp đo độ stale. Nếu dùng counter, cần phân biệt counter không tăng vì không có sự kiện với counter bị reset khi process restart.

### Dead-man switch hoạt động theo sự vắng mặt

Dead-man switch dựa trên quy tắc: nếu tín hiệu định kỳ không tới trước hạn, bộ giám sát độc lập phát cảnh báo. Trong Prometheus, có thể dùng `absent_over_time` để phát hiện chuỗi thời gian biến mất:

```promql
absent_over_time(
  alert_pipeline_heartbeat_timestamp_seconds{
    pipeline="production-alerts",
    environment="production"
  }[5m]
)
```

Ví dụ rule:

```yaml
groups:
  - name: alert-pipeline-watchdog
    rules:
      - alert: AlertPipelineHeartbeatMissing
        expr: |
          absent_over_time(
            alert_pipeline_heartbeat_timestamp_seconds{
              pipeline="production-alerts",
              environment="production"
            }[5m]
          )
        for: 1m
        labels:
          severity: page
          team: sre-platform
          check_type: deadman
        annotations:
          summary: "Không nhận heartbeat của alert pipeline"
          description: "Watchdog độc lập không thấy heartbeat trong cửa sổ mong đợi."
          runbook_url: "https://runbooks.example.invalid/alert-pipeline/heartbeat-missing"
```

Đây là ví dụ Prometheus; cần điều chỉnh cửa sổ, label và cú pháp theo phiên bản cùng kiến trúc. Rule này chỉ hữu ích nếu được đánh giá bởi hệ thống độc lập và alert của watchdog được gửi qua đường khác. Nếu rule nằm trong chính evaluator đang mất, nó không thể tự phát hiện evaluator đã dừng.

### Phát hiện heartbeat stale

Nếu metric lưu timestamp lần thành công cuối cùng, có thể cảnh báo khi tuổi tín hiệu vượt ngưỡng:

```promql
time() - max by (pipeline, region) (
  alert_pipeline_heartbeat_timestamp_seconds{
    environment="production"
  }
) > 180
```

Điều kiện trên phát hiện heartbeat cũ hơn 180 giây. Cần thêm cảnh báo riêng cho chuỗi thời gian hoàn toàn biến mất, vì phép `time() - max(...)` không tạo kết quả nếu không còn sample. Không để một nhãn `region` hoặc `pipeline` biến mất mà không được phát hiện; có thể dùng danh sách mục tiêu mong đợi từ inventory hoặc một metric expected-target được duy trì độc lập.

### DeadMansSwitch alert và xác nhận ngoài hệ thống

Một mẫu triển khai phổ biến là tạo một alert luôn firing, thường có tên `Watchdog` hoặc `DeadMansSwitch`, rồi gửi định kỳ tới một endpoint bên ngoài. Endpoint ngoài lưu thời điểm nhận cuối cùng. Nếu không nhận trong thời hạn, chính endpoint đó phát cảnh báo.

Ví dụ:

```yaml
groups:
  - name: watchdog
    rules:
      - alert: DeadMansSwitch
        expr: vector(1)
        labels:
          severity: none
          team: sre-platform
          check_type: heartbeat
        annotations:
          summary: "Tín hiệu sống của alert pipeline"
```

`vector(1)` làm alert luôn ở trạng thái firing khi rule được đánh giá. Alertmanager phải gửi heartbeat theo `repeat_interval` hoặc một cơ chế nhịp đã định tới watchdog bên ngoài. Nếu evaluator, Alertmanager, gateway hoặc đường gửi ngừng hoạt động, watchdog sẽ không nhận heartbeat đúng hạn.

Không coi việc rule luôn firing là đủ. Cần kiểm tra cấu hình route để alert heartbeat không bị silence/inhibit nhầm, không bị deduplicate thành thông báo không bao giờ lặp, và endpoint ngoài có chính sách xác nhận receipt rõ ràng. Watchdog ngoài phải tự cảnh báo khi heartbeat trễ, và cảnh báo đó phải đi qua kênh độc lập.

## 5. Synthetic probe qua toàn bộ đường cảnh báo

Heartbeat xác nhận nhịp hoạt động của một đường gửi. Synthetic probe kiểm tra một hành động có chủ đích đi qua nhiều chặng và đạt kết quả mong đợi.

Một synthetic transaction có thể thực hiện:

1. Bộ điều phối độc lập tạo một test event có ID duy nhất.
2. Event được gửi qua cùng notification gateway và provider mà alert production sử dụng, nhưng tới một đích thử nghiệm.
3. Đích nhận ghi receipt có event ID, thời gian nhận và trạng thái.
4. Watchdog đối chiếu event đã tạo với receipt trong thời gian cho phép.
5. Nếu cần kiểm tra khả năng người trực nhận được thông báo, một thiết bị hoặc inbox thử xác nhận acknowledgement riêng.

Không chỉ kiểm tra HTTP 2xx từ provider. Một phản hồi `accepted` có thể chỉ có nghĩa provider đã nhận yêu cầu để xử lý tiếp. Phải phân biệt các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| `created` | Synthetic event đã được tạo |
| `submitted` | Gateway đã gửi yêu cầu tới provider |
| `accepted` | Provider xác nhận tiếp nhận yêu cầu |
| `delivered` | Provider hoặc endpoint đích xác nhận đã chuyển tới đích |
| `acknowledged` | Thiết bị hoặc người nhận thử xác nhận đã nhận/ack |
| `failed` | Một chặng báo lỗi xác định |
| `timed_out` | Không có xác nhận trước deadline |

Chỉ dùng trạng thái mà provider thực sự cung cấp. Nếu không có delivery receipt, ghi rõ SLI chỉ đo `accepted` hoặc dùng một test endpoint ở phía nhận để đo delivery thực tế.

### Giữ synthetic test an toàn

- Dùng alert name, tenant, recipient và nội dung có dấu hiệu TEST rõ ràng.
- Route tới kênh hoặc thiết bị thử, tránh page người trực trong lịch bình thường.
- Giữ nguyên những chặng kỹ thuật cần kiểm tra như gateway, provider, credential và template.
- Không gửi nội dung nhạy cảm hoặc dữ liệu khách hàng thật.
- Giới hạn tần suất, có idempotency key và dọn event test sau khi hoàn tất.
- Nếu cần kiểm tra production route thực, dùng cửa sổ kiểm thử đã thông báo, recipient được chỉ định và quy trình dừng rõ ràng.

## 6. Chọn chu kỳ, timeout và grace period

Giả sử heartbeat được phát mỗi phút. Không nên cảnh báo ngay khi chậm một giây vì scheduler, scrape interval, network jitter và thời gian ingest có thể biến động. Cần thiết kế ngân sách thời gian:

```text
heartbeat_interval = 60s
expected_delivery_delay = 20s
network_and_ingestion_tolerance = 30s
alert_grace = 60s
```

Ví dụ, ngưỡng stale có thể là 3 phút thay vì 60 giây. Các con số chỉ minh họa; cần lấy từ phân phối độ trễ thực tế và thời gian phát hiện tối đa chấp nhận được.

Chọn timeout theo các yếu tố:

- Chu kỳ chạy probe/heartbeat.
- Scrape interval và evaluation interval.
- P95/P99 độ trễ ingest và notification delivery.
- Thời gian retry/backoff ở từng chặng.
- Mức độ nghiêm trọng nếu mất cảnh báo trong khoảng thời gian đó.
- Thời gian watchdog cần để gửi cảnh báo độc lập.

Nếu timeout quá ngắn, pipeline chập chờn tạo false positive. Nếu quá dài, sự cố mất cảnh báo có thể kéo dài mà không ai biết. Với kênh page khẩn cấp, ngưỡng thường chặt hơn dashboard telemetry; tuy nhiên vẫn phải tính đến retry và delivery window thực tế.

### Hysteresis và trạng thái phục hồi

Để tránh alert flapping, có thể yêu cầu nhiều chu kỳ liên tiếp bị lỡ trước khi chuyển sang firing, và yêu cầu một số heartbeat thành công liên tiếp trước khi đánh dấu recovered. Cần tránh chờ quá lâu để resolve khi pipeline đã hoạt động lại.

Ghi lại cả `last_seen`, `first_missing_at`, `last_failure_at` và `recovered_at` ở watchdog. Khi resolve, gửi một thông báo khôi phục tới cùng incident hoặc cập nhật trạng thái rõ ràng để người trực biết đường truyền đã trở lại.

## 7. Phân biệt no-data, zero và lỗi probe

Không có sample không đồng nghĩa giá trị bằng 0. Ví dụ, `probe_success = 0` cho biết probe chạy và kết quả thất bại; chuỗi thời gian biến mất có thể có nghĩa probe không chạy, scrape thất bại hoặc exporter không gửi dữ liệu.

| Tình huống | Tín hiệu | Cách xử lý |
|---|---|---|
| Probe chạy và mục tiêu lỗi | `probe_success=0` hoặc kết quả failed | Cảnh báo mục tiêu không đáp ứng |
| Probe không chạy | Không có heartbeat hoặc `last_run` cũ | Cảnh báo probe scheduler/runner |
| Scrape target lỗi | `up=0` | Điều tra collector, network hoặc exporter |
| Series biến mất | `absent_over_time(...)` | Cảnh báo no-data, kiểm tra nguồn và inventory |
| Metric có giá trị 0 hợp lệ | Sample tồn tại với giá trị 0 | Không được coi là missing |
| Dữ liệu đến trễ | Timestamp cũ hoặc ingest lag tăng | Cảnh báo freshness/ingestion delay |

Nên có ít nhất hai tín hiệu: kết quả probe và sự sống của probe runner. Nếu chỉ theo dõi `probe_success`, runner chết có thể khiến không có sample nào để báo mục tiêu thất bại. Nếu chỉ theo dõi runner heartbeat, runner vẫn có thể sống nhưng probe không kiểm tra được đích.

## 8. Theo dõi từng chặng của pipeline

Một watchdog tốt giúp khoanh vùng nơi tín hiệu biến mất. Hãy phát heartbeat hoặc synthetic event tại những ranh giới có ý nghĩa:

| Chặng | Bằng chứng cần thu | Ví dụ lỗi cần phát hiện |
|---|---|---|
| Probe execution | `probe_last_success_timestamp`, run count | Scheduler/runner dừng |
| Scrape/ingestion | `up`, scrape timestamp, ingest lag | Collector hoặc remote write lỗi |
| Rule evaluation | Evaluation timestamp, rule group health | Evaluator không chạy hoặc rule lỗi |
| Alertmanager | Alert delivery attempt/notification metrics | Alert không tới hoặc không được route |
| Gateway | Queue age, submit result, retry count | Queue kẹt, worker dừng |
| Provider | Accepted/rejected/delivered, quota status | 429, 5xx, credential hoặc provider outage |
| Destination | Receipt, synthetic inbox/device check | Thiết bị offline hoặc endpoint không nhận |
| Acknowledgement | Ack timestamp hoặc test response | Người nhận/ứng dụng không xác nhận |

Metric tên cụ thể phụ thuộc sản phẩm. Dùng metric native nếu có, đồng thời chuẩn hóa thành taxonomy chung để so sánh nhiều provider. Không giả định mọi provider có cùng định nghĩa `delivered` hoặc cùng khả năng gửi receipt.

### Ví dụ truy vấn PromQL

Tỷ lệ probe thành công:

```promql
sum(rate(synthetic_probe_runs_total{result="success"}[10m]))
/
clamp_min(sum(rate(synthetic_probe_runs_total[10m])), 1e-9)
```

Độ tuổi heartbeat gần nhất:

```promql
time() - max by (pipeline, region) (
  alert_pipeline_heartbeat_timestamp_seconds
)
```

Phát hiện không có sample heartbeat trong năm phút:

```promql
absent_over_time(alert_pipeline_heartbeat_timestamp_seconds[5m])
```

Tuổi notification cũ nhất đang chờ trong queue, nếu metric là timestamp enqueue:

```promql
time() - min(notification_queue_oldest_enqueue_timestamp_seconds)
```

Tỷ lệ submit thất bại theo provider:

```promql
sum by (provider) (
  rate(notification_delivery_attempts_total{result="failed"}[5m])
)
/
clamp_min(
  sum by (provider) (rate(notification_delivery_attempts_total[5m])),
  1e-9
)
```

Đây là truy vấn minh họa. Metric phải được instrument nhất quán, phân biệt attempt với notification duy nhất, và mẫu số không được bỏ qua request thất bại trước khi tới provider. Không đưa event ID, recipient hoặc secret vào label có cardinality cao.

## 9. Thiết kế cảnh báo cho watchdog

### Các cảnh báo tối thiểu

| Alert | Điều kiện gợi ý | Mức xử lý |
|---|---|---|
| `ProbeRunnerHeartbeatMissing` | Không nhận heartbeat từ runner trong nhiều chu kỳ | Page đội sở hữu runner nếu probe quan trọng |
| `SyntheticProbeFailed` | Probe chạy nhưng endpoint/transaction thất bại | Theo SLO và phạm vi tác động |
| `AlertPipelineHeartbeatStale` | Heartbeat cuối quá cũ | Page đội sở hữu pipeline |
| `AlertPipelineNoData` | Series mong đợi biến mất | Page hoặc ticket tùy mức critical của pipeline |
| `NotificationDeliveryTimedOut` | Không có receipt trước deadline | Page nếu kênh critical bị ảnh hưởng |
| `NotificationProviderRejected` | Tỷ lệ reject/429/5xx vượt ngưỡng | Route đội notification/platform |
| `WatchdogCheckFailed` | Chính watchdog không thể đọc nguồn hoặc gửi cảnh báo | Route qua watchdog thứ hai hoặc kênh độc lập |

Không page mỗi lần probe lỗi đơn lẻ nếu mục tiêu có thể chập chờn và không ảnh hưởng SLO. Kết hợp nhiều vantage point, thời gian duy trì và tỷ lệ lỗi. Nhưng với heartbeat của chính pipeline cảnh báo critical, sự vắng mặt kéo dài cần được coi là một sự cố vì hệ thống không còn chứng minh được khả năng thông báo.

### Giữ alert watchdog ngoài đường suppression thông thường

Alert watchdog không nên bị silence hoặc inhibit bởi cùng rule đang kiểm soát pipeline được kiểm tra. Nếu `AlertPipelineHeartbeatStale` bị inhibit vì một alert khác trong pipeline, cơ chế phát hiện mất tín hiệu có thể bị tắt đúng lúc cần nhất.

Hãy dùng route riêng, receiver riêng và nhãn ổn định như `check_type=deadman`. Chỉ cho phép maintenance silence có thời hạn, có người phê duyệt và có cảnh báo riêng khi silence sắp hết hạn hoặc kéo dài bất thường. Không group watchdog vào một nhóm quá rộng làm mất thông tin về pipeline/region đang mất heartbeat.

## 10. SLI/SLO cho độ tin cậy của tín hiệu kiểm tra

Một số SLI có thể dùng:

- **Heartbeat freshness:** tỷ lệ khoảng thời gian mà watchdog nhận được heartbeat trong giới hạn tuổi tối đa.
- **Synthetic success rate:** số synthetic transaction hoàn tất thành công chia cho tổng số transaction hợp lệ.
- **Notification delivery success:** số test notification được xác nhận delivered chia cho số notification được submit hợp lệ.
- **Detection delay:** thời gian từ khi heartbeat/probe bị mất đến khi watchdog phát hiện.
- **Watchdog alert delivery:** tỷ lệ cảnh báo watchdog tới được đích độc lập.
- **Probe coverage:** tỷ lệ service/region/kênh critical có ít nhất một kiểm tra độc lập đang hoạt động.

Ví dụ định nghĩa SLO:

```text
Trong mỗi cửa sổ 30 ngày:
- 99.9% heartbeat của pipeline production được nhận trước ngưỡng stale.
- 99.5% synthetic notification test được xác nhận delivered trong 2 phút.
- 99% sự kiện mất heartbeat được phát hiện trong vòng 3 phút.
```

Các con số chỉ là ví dụ để minh họa cách viết mục tiêu. Mỗi tổ chức cần chọn mục tiêu theo criticality, tần suất kiểm tra, provider capability và thời gian phát hiện tối đa có thể chấp nhận. Đừng đặt SLO delivery dựa trên HTTP 2xx nếu chỉ số đó không xác nhận delivery thực tế.

## 11. Runbook khi watchdog báo mất tín hiệu

Khi nhận `AlertPipelineHeartbeatStale` hoặc `NotificationDeliveryTimedOut`, người trực có thể thực hiện:

1. **Xác nhận alert đến từ watchdog độc lập:** kiểm tra timestamp, pipeline, region, loại heartbeat và trạng thái monitor ngoài.
2. **Kiểm tra phạm vi:** một region, một probe, một provider hay toàn bộ pipeline? So sánh các vantage point và kênh độc lập khác.
3. **Xem heartbeat cuối:** xác định chặng cuối cùng đã xác nhận thành công và thời điểm tín hiệu bắt đầu mất.
4. **Kiểm tra nguồn:** runner có chạy không, lịch job có trễ, credential có hết hạn, DNS/network có lỗi không.
5. **Kiểm tra collector và rule evaluator:** scrape/ingestion có fresh không, rule group có được đánh giá không, có lỗi tải cấu hình không.
6. **Kiểm tra Alertmanager/gateway:** alert có được nhận, route, submit và retry không; queue depth và oldest age có tăng không.
7. **Kiểm tra provider:** xem 429, 5xx, quota, concurrency limit, credential và provider status. So sánh một provider/kênh độc lập để khoanh vùng.
8. **Kiểm tra destination:** xác nhận receipt từ inbox/thiết bị thử, không chỉ response accepted từ provider.
9. **Giảm thiểu:** dùng kênh dự phòng đã thử nghiệm, chuyển route hoặc provider theo runbook; không tắt watchdog để làm dashboard xanh trở lại.
10. **Xác nhận phục hồi:** gửi synthetic transaction mới, nhận receipt/ack, xác nhận heartbeat ổn định qua nhiều chu kỳ và đóng incident với mốc thời gian rõ ràng.

Nếu chưa biết pipeline chính còn hoạt động hay không, hãy coi khả năng phát cảnh báo là suy giảm. Dùng kênh ngoài để thông báo cho đội trực và ghi nhận các alert có thể đã bị bỏ lỡ trong khoảng mất tín hiệu.

## 12. Kiểm thử failure mode và phục hồi

Kiểm thử phải xác nhận watchdog phát hiện đúng sự cố, cảnh báo đi qua đường độc lập và trạng thái phục hồi được ghi nhận.

| Ca kiểm thử | Cách mô phỏng an toàn | Kết quả mong đợi |
|---|---|---|
| Probe runner dừng | Dừng runner trong staging | Watchdog báo heartbeat missing |
| Scrape bị chặn | Chặn scrape target thử nghiệm | No-data/`up=0` được phân biệt với probe failure |
| Rule evaluator dừng | Dừng evaluator staging | Dead-man heartbeat ngừng và watchdog báo |
| Alertmanager không gửi | Chặn route thử nghiệm | Watchdog không nhận heartbeat/receipt đúng hạn |
| Gateway queue bị kẹt | Tạm dừng consumer staging | Queue age tăng, delivery timeout phát hiện |
| Provider trả 429 | Dùng quota test hoặc mock provider | Retry/backoff đúng, watchdog phát hiện nếu quá deadline |
| Provider trả 5xx | Fault injection trên mock endpoint | Failure rate tăng, fallback được kiểm tra |
| Destination không nhận | Tắt test receiver | Submit/accepted không bị nhầm thành delivered |
| Watchdog chính ngừng | Dừng watchdog test | Watchdog thứ hai hoặc kênh giám sát độc lập phát hiện |
| Đồng hồ lệch | Dùng timestamp giả lập trong test | Không báo stale sai do clock skew chưa được xử lý |
| Maintenance silence | Tạo silence có TTL ngắn | Watchdog critical vẫn được giám sát hoặc silence được cảnh báo |
| Phục hồi | Khôi phục các thành phần | Heartbeat/receipt trở lại, alert resolve đúng |

Không gây lỗi trên production bằng cách dừng Alertmanager hoặc chặn provider thật. Dùng staging, mock provider, canary recipient hoặc fault injection được phê duyệt với phạm vi nhỏ, người giám sát và điều kiện dừng.

### Đo thời gian phát hiện

Ghi lại các mốc:

- `t0`: thời điểm heartbeat hoặc synthetic event đáng lẽ phải đến.
- `t1`: thời điểm watchdog xác định đã quá deadline.
- `t2`: thời điểm watchdog alert được gửi.
- `t3`: thời điểm kênh độc lập xác nhận delivery.
- `t4`: thời điểm người trực acknowledge.
- `t5`: thời điểm pipeline phục hồi và synthetic test thành công.

Từ đó tính detection delay (`t1 - t0`), external notification delay (`t3 - t1`) và acknowledgement delay (`t4 - t3`). Dùng timestamp UTC đã đồng bộ; nếu các hệ thống có clock skew, ghi cả nguồn timestamp và độ lệch ước tính.

## 13. Lỗi thiết kế thường gặp

- **Watchdog chạy cùng failure domain:** một sự cố làm mất cả pipeline và watchdog. Tách compute, network, identity hoặc provider theo rủi ro.
- **Chỉ kiểm tra health endpoint:** API sống nhưng notification không đến người nhận. Dùng synthetic transaction và receipt.
- **Coi HTTP 2xx là delivered:** provider có thể chỉ nhận yêu cầu. Phân biệt accepted, delivered và acknowledged.
- **Không có heartbeat expected:** không biết tín hiệu nào phải xuất hiện và khi nào. Khai báo inventory, cadence và deadline.
- **Chỉ cảnh báo probe failure:** runner chết làm mất cả series. Theo dõi riêng runner heartbeat và no-data.
- **Dùng `time() - metric` mà không kiểm tra series vắng mặt:** biểu thức trả vector rỗng khi metric biến mất. Kết hợp stale check với `absent_over_time` hoặc inventory-based expected target.
- **Ngưỡng quá ngắn:** jitter và ingest delay tạo false positive. Dùng phân phối độ trễ và grace period.
- **Ngưỡng quá dài:** pipeline có thể mất khả năng cảnh báo trong thời gian lâu. Chọn detection objective theo mức critical.
- **Watchdog bị silence/inhibit:** chính cơ chế phát hiện bị che mất. Route riêng và kiểm soát maintenance TTL.
- **Chỉ có một kênh báo watchdog:** provider lỗi thì watchdog cũng im lặng. Dùng đường báo động độc lập.
- **Không kiểm tra phục hồi:** alert resolve nhưng queue còn kẹt hoặc destination vẫn không nhận. Yêu cầu synthetic test mới thành công trước khi đóng incident.
- **Không bảo vệ test recipient:** synthetic alert gây page thật hoặc lộ dữ liệu. Dùng recipient thử, nhãn TEST và giới hạn tần suất.

## 14. Checklist trước khi đưa watchdog vào production

- [ ] Mỗi pipeline critical có heartbeat/probe được mong đợi, cadence và deadline rõ ràng.
- [ ] Watchdog nằm ngoài failure domain quan trọng của pipeline chính.
- [ ] Có ít nhất một đường cảnh báo watchdog độc lập về provider/receiver.
- [ ] Theo dõi riêng probe result, runner heartbeat, scrape freshness và notification delivery.
- [ ] Có cơ chế phát hiện cả heartbeat stale và series biến mất.
- [ ] Phân biệt `accepted`, `delivered` và `acknowledged` theo bằng chứng thực tế.
- [ ] Timeout, grace period và retry được chọn theo độ trễ đo được.
- [ ] Watchdog không bị grouping, inhibition hoặc silence thông thường che mất.
- [ ] Synthetic test dùng recipient thử, ID duy nhất và dữ liệu không nhạy cảm.
- [ ] Có SLI/SLO cho freshness, delivery, detection delay và coverage.
- [ ] Runbook xác định cách khoanh vùng từ probe tới destination.
- [ ] Đã kiểm thử provider 429/5xx, queue backlog, no-data, watchdog failure và recovery.
- [ ] Có log timestamp UTC, correlation ID và bằng chứng receipt/ack.
- [ ] Có lịch audit định kỳ cho watchdog, credential, receiver và test recipient.

Một hệ thống cảnh báo đáng tin cậy phải có cách phát hiện khi chính nó ngừng quan sát hoặc ngừng gửi tín hiệu. Heartbeat và dead-man switch giúp nhận ra sự im lặng; synthetic end-to-end probe xác nhận các chặng thực sự hoạt động; watchdog độc lập bảo đảm cảnh báo về sự cố đó vẫn có một đường đến đội trực. Kết hợp ba lớp này giúp giảm điểm mù và đo được độ tin cậy của toàn bộ đường cảnh báo.
