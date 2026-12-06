# Kiểm tra chuỗi cảnh báo đầu cuối bằng tín hiệu và đường báo độc lập

## 1. Một hệ thống có `up=1` nhưng vẫn không ai được báo sự cố

Một tổ chức sử dụng Prometheus để scrape ứng dụng, đánh giá PromQL alerting rules, gửi alerts tới Alertmanager, rồi chuyển qua webhook, email hoặc dịch vụ on-call. Dashboard “Prometheus healthy” vẫn xanh:

~~~promql
up{job="prometheus"} == 1
~~~

Tuy nhiên, trong một lần ứng dụng thực sự gặp lỗi, người trực không nhận tin nhắn. Nguyên nhân có thể nằm ở bất kỳ mắt xích nào:

- Metric không còn được thu thập hoặc nhãn thay đổi sau một lần deploy.
- Rule bị gỡ khỏi cấu hình, biểu thức trả vector rỗng, hoặc evaluation thất bại.
- Alert chỉ ở trạng thái PENDING, chưa qua khoảng `for`.
- Prometheus không gửi được alert đến Alertmanager.
- Alertmanager nhận alert nhưng route sai team, bị silence/inhibit hoặc nhận diện sai label.
- Webhook/email/pager trả lỗi, bị rate-limit, hết credentials, hoặc thông báo nằm trong queue.
- Dịch vụ gửi thông báo đã báo thành công, nhưng người trực không nhận/không xác nhận.
- **Cả Prometheus/Alertmanager cùng ngừng hoạt động** nên không còn hệ thống nào tạo cảnh báo cho chính sự mất giám sát ấy.

**Mục tiêu bài học:** chứng minh từ đầu đến cuối rằng khi một sự cố có ý nghĩa xảy ra, **đường tín hiệu → đánh giá → truyền cảnh báo → routing → chuyển tin → nhận/ACK** hoạt động. Đồng thời có **một đường quan sát độc lập** phát hiện khi tuyến cảnh báo chính không còn báo được.

Bài thuộc chương **Giám sát nội bộ** của module `OBSERVABILITY_METRICS_PROMETHEUS`, nơi người học vận hành Prometheus từ scrape/discovery/relabeling, PromQL đến recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Đây không đơn thuần là bài học viết thêm một rule: chúng ta kiểm tra **chính năng lực phát hiện và truyền thông báo của hệ thống giám sát**.

### 1.1. Kết quả cần đạt

Sau bài, học viên có thể:

1. Vẽ đầy đủ chuỗi đường dữ liệu, điều khiển và thông báo của một alert.
2. Phân biệt probe sức khỏe Prometheus, synthetic alert, Watchdog và external dead-man's-switch.
3. Thiết kế một alert **thường trực FIRING** chỉ nhằm phát heartbeat và một alert canary phát sinh từ **tín hiệu thật được scrape**.
4. Giải thích tại sao một Watchdog nằm cùng Prometheus/Alertmanager **không đủ** nếu không có checker bên ngoài miền lỗi.
5. Tính khoảng phát hiện tối thiểu và giới hạn trễ gần đúng từ scrape/evaluation/`for`/grouping/transport/ACK.
6. Đọc `/api/v1/rules`, `/api/v1/alerts` và Alertmanager API để xác định chỗ thất bại, không nhầm alert FIRING với notification đã được đọc.
7. Kiểm thử đường thông báo khi xảy ra label mismatch, silence, inhibition, webhook failure, mất một HA replica và mất toàn bộ collector.
8. Tạo lab Docker Compose cô lập hoàn toàn, không kết nối pager production.
9. Định nghĩa alerting-path SLI/SLO, guardrails, quyền vận hành và audit.
10. Hoàn thiện quy trình rollout, diễn tập, bằng chứng nghiệm thu và runbook phục hồi.

### 1.2. Phạm vi và giả định

Các ví dụ sử dụng Prometheus/Alertmanager HTTP API và các cấu hình phổ biến. Tên self-metrics, fields hoặc feature có thể thay đổi theo phiên bản; cần xem tài liệu phiên bản thực trước khi triển khai production. Lab **không dùng dữ liệu thật** và **không gọi hệ thống email/SMS/on-call thật**. `SPECIAL_NOTE` của bài được giao để trống; không có yêu cầu ngoại lệ.

## 2. Định nghĩa “đầu cuối” trước khi viết phép kiểm

### 2.1. Các điểm quan sát trong tuyến cảnh báo

~~~mermaid
flowchart LR
    APP["Ứng dụng / exporter"] -->|"GET /metrics"| SCR["Prometheus scrape"]
    SCR --> TSDB[("Prometheus TSDB")]
    TSDB --> RULE["PromQL rule evaluation"]
    RULE -->|"PENDING → FIRING"| SEND["Prometheus notifier"]
    SEND --> AM["Alertmanager"]
    AM --> ROUTE["Group / route / inhibit / silence"]
    ROUTE --> HOOK["Webhook / email / on-call API"]
    HOOK --> DEL["Delivery system"]
    DEL --> HUMAN["Người trực / ACK"]
    EXT["External independent checker"] -. "kiểm chứng thiếu heartbeat" .-> HOOK
~~~

Mỗi điểm quan sát trả lời một câu hỏi **khác nhau**:

| Bước | Dấu hiệu tốt | Chưa chứng minh |
| --- | --- | --- |
| Scrape | `up=1`, samples có timestamp mới | Rule đúng, notification đã gửi |
| Rule | `/rules` có rule health OK | Expression sẽ FIRING đúng lúc |
| Alert FIRING | `/alerts` có alert instance | Alertmanager nhận được |
| Prometheus gửi | Không có lỗi notifier gần đây | Alertmanager route đúng |
| Alertmanager nhận | Alert hiện trên UI/API Alertmanager | Webhook/email giao thành công |
| Receiver HTTP 2xx | Đầu nhận chấp nhận HTTP payload | Tin đã tới đúng người, được đọc/ACK |
| Delivery provider báo accepted | Provider nhận yêu cầu | Thiết bị cuối đã hiển thị/được ACK |
| ACK của on-call | Có phản hồi từ người được giao | Sự cố được khắc phục |

Nếu chỉ dừng ở `/api/v1/alerts`, ta mới kiểm tra phần **Prometheus alert state**, chưa có bằng chứng của chuỗi đầu cuối.

### 2.2. “Đường báo độc lập” có nghĩa gì?

Một kênh kiểm tra chỉ thực sự hữu ích khi nó **không phụ thuộc toàn bộ vào cùng các thành phần** đang được kiểm tra. Ví dụ:

~~~text
PRIMARY:
  Cluster A → Prometheus A → Alertmanager A → Chat/Pager provider

INDEPENDENT:
  External monitor ở vùng/nhà cung cấp khác
       → phát hiện vắng heartbeat
       → thông báo qua route / service account / provider khác
       → on-call
~~~

Nếu external checker chạy trên cùng Kubernetes cluster, phụ thuộc cùng DNS/egress, dùng cùng Alertmanager hoặc gửi tin qua cùng provider duy nhất, một sự cố chung vẫn có thể làm cả hai tuyến tắt. **Độc lập là thuộc tính theo fault domain, không chỉ là tên process khác.**

### 2.3. Ba mức kiểm thử khác nhau

| Mức | Phép kiểm | Điều chứng minh |
| --- | --- | --- |
| **Liveness** | Scrape `up`, `/-/ready`, process alive, Alertmanager health | Một thành phần có thể đáp ứng |
| **Pipeline synthetic** | Chủ động tạo một tín hiệu bị scrape → rule firing → receiver có event | Đa số bước của đường alert hoạt động trong lần test |
| **Independent absence detection** | External monitor kỳ vọng heartbeat đúng lịch; vắng heartbeat thì dùng tuyến báo khác | Có tín hiệu khi primary pipeline ngừng gửi thông báo |

Không thay thế một mức bằng mức còn lại. Synthetic canary đi qua đường chính có thể **im lặng khi chính đường chính hỏng**; external absence checker là cơ chế bổ sung nhằm phát hiện sự im lặng.

### 2.4. Cảnh báo ứng dụng không phải cảnh báo về hệ thống giám sát

Một alert:

~~~promql
up{job="checkout-api"} == 0
~~~

phản ánh tình trạng một target có trong scrape pool đang không scrape được. Nếu **Prometheus chết**, alert expression không được đánh giá; không có cơ chế nội tại bảo đảm nó gửi một thông báo “Prometheus đã chết”.

Một alert:

~~~promql
absent_over_time(up{job="checkout-api"}[10m])
~~~

có thể phát hiện nguồn metrics hoàn toàn biến mất **khi rule engine còn chạy**. Nếu toàn rule engine đã dừng thì `absent_over_time` cũng dừng; vì thế phải có kiểm tra **bên ngoài collector**.

## 3. Phân chia failure domains: tránh xây hai tuyến trên cùng điểm lỗi

### 3.1. Failure matrix

| Failure | Primary Prometheus tự phát hiện? | External checker hữu ích? | Ghi chú |
| --- | --- | --- | --- |
| Một exporter DOWN | Thường có, qua `up=0` nếu target còn discovery | Có thể gián tiếp | Need target inventory nếu target biến mất |
| Target bị loại khỏi service discovery | Chỉ nếu có coverage/presence rule | Có thể qua synthetic business probe | `up==0` không báo nếu target không tồn tại |
| Prometheus process DOWN | Chính process đó **không thể** gửi alert | **Có** | External scrape/probe + heartbeat absence |
| Rule bị disable/không còn selected | Rule mất, không tự báo sự vắng mặt của nó | **Có** nếu kiểm chứng canary/heartbeat | Need inventory expected rules |
| Alertmanager process DOWN | Prometheus có thể thấy notifier errors | **Có** nếu checker/route ngoài AM | Một Prometheus alert về AM DOWN vẫn phải gửi được |
| Receiver webhook lỗi | Alertmanager có retry và self-metrics | **Có** nếu checker nhận đường khác | Cần kiểm tra delivery/ACK |
| Alert bị silence/inhibit | Alertmanager có thể coi route đúng nhưng suppress | Có, nếu heartbeat mất | Cần governance bảo vệ Watchdog |
| Cùng DNS/network egress outage | Primary không gửi | Có nếu checker khác fault domain/network | External checker cũng phải báo qua đường độc lập |
| Pager provider outage | Primary không đến người | Chỉ nếu checker dùng provider độc lập | Đừng cùng phụ thuộc một nhà cung cấp |
| Một HA replica DOWN | Replica còn sống có thể tiếp tục | Có để xác minh đường còn hoạt động | HA labels/dedup cần đúng |
| Mất cả HA pair hoặc toàn shard | Không còn engine của nhóm đó | **Có** nếu checker ngoài domain | Query tier khác có thể không phát hiện missing population |

Mục tiêu không phải một alert có thể tự dự phòng mọi hư hỏng. Mục tiêu là **mỗi failure quan trọng có ít nhất một phép quan sát không bị cùng failure đó làm mù**.

### 3.2. Vẽ dependency graph thay vì chỉ đánh dấu “HA”

Một hệ thống ghi “2 Prometheus + 2 Alertmanager” vẫn có thể phụ thuộc:

~~~text
2× Prometheus ─┐
               ├─ cùng Kubernetes cluster/node pool
2× Alertmanager┘
    ↓
cùng egress firewall / DNS / secret
    ↓
cùng notification provider
~~~

Một outage của node pool, NetworkPolicy, chứng chỉ hoặc provider có thể làm toàn bộ tuyến mất. Độ độc lập phải được đánh giá ở **nguồn điện, network path, cluster/zone, IAM, DNS, secret rotation, provider và người trực**.

### 3.3. Kiểm tra end-to-end cần bao quát cả ứng dụng và hạ tầng

Một Watchdog `expr: vector(1)` chỉ kiểm chứng **rule manager còn đánh giá** và tuyến nhận heartbeat, không kiểm tra exporter hoặc scrape target nghiệp vụ. Vì vậy hệ thống nên có:

- **Watchdog heartbeat:** kiểm tra khả năng phát cảnh báo từ rule engine.
- **Synthetic scrape target:** kiểm tra discovery/scrape/TSDB/rule/Alertmanager/receiver.
- **Independent business probe:** bên ngoài cluster gọi endpoint ứng dụng theo hợp đồng, kiểm tra user journey hoặc SLI, tránh chỉ nhìn telemetry.
- **External checker:** phát hiện Watchdog/receipt vắng mặt và gửi qua notification provider khác nếu primary không thể báo.

Không cần mọi canary đều đi qua mọi metric backend; mục tiêu là bao phủ **đúng chuỗi đang có rủi ro** và biết rõ mỗi test không kiểm tra điều gì.

## 4. Sơ đồ trạng thái của alert và chỗ phát sinh độ trễ

### 4.1. Vòng đời alert trong Prometheus

~~~text
INACTIVE
    │ expr trả một vector element thỏa điều kiện
    ▼
PENDING ─── điều kiện còn liên tục trong khoảng for ───► FIRING
    │                                                     │
    └──── expr mất/không còn thỏa ───► INACTIVE ◄───────────┘
                                              (có thể trì hoãn bởi keep_firing_for)
~~~

Với `for: 0m` hoặc bỏ `for`, alert có thể FIRING ở lượt evaluation đầu tiên có vector element. Với `for: 1m`, điều kiện phải tồn tại qua thời gian đủ một phút và các evaluations. `keep_firing_for`, nếu được runtime hỗ trợ, có thể tiếp tục giữ trạng thái firing một thời gian sau khi điều kiện mất; nó làm phức tạp phép đo “đã khắc phục lúc nào”.

### 4.2. Thời gian từ sự cố đến thông báo

Một mô hình gần đúng:

\[
T_{\mathrm{notify}}
\approx
T_{\mathrm{scrape\ wait}}
+T_{\mathrm{eval\ wait}}
+T_{\mathrm{for}}
+T_{\mathrm{AM\ group}}
+T_{\mathrm{transport}}
+T_{\mathrm{provider}}.
\]

Các khoảng chờ chịu ảnh hưởng scrape/evaluation schedules, sampling jitter, Alertmanager `group_wait`/`group_interval`, retries, rate limits và chính sách provider. Đó **không** phải công thức trần cứng bảo đảm thời gian tối đa; phải đo bằng end-to-end canary trên môi trường thực và đặt SLO theo percentiles.

Ví dụ cấu hình:

~~~text
scrape_interval         = 15s
evaluation_interval     = 30s
alert for               = 2m
Alertmanager group_wait = 30s
provider p95            = 20s (giả định đo được)
~~~

Trong một ca lý tưởng, độ trễ gần với `2m + waits`, có thể dao động theo pha lịch. Nếu exporter ngừng xuất samples và alert dùng matcher sai, alert có thể **không bao giờ firing**, bất kể `for` ngắn. Không dùng cộng các thời gian trên để “bảo đảm” mà không có phép thử.

### 4.3. Thời gian từ thông báo tới con người

Phân biệt:

- `T_detect`: từ lỗi thật đến condition được rule nhận diện.
- `T_fire`: đến khi Prometheus đánh dấu FIRING.
- `T_route`: đến khi Alertmanager chọn receiver và gửi request.
- `T_deliver`: đến khi provider/endpoint **xác nhận nhận**.
- `T_notify_human`: đến lúc thiết bị/người trực có thông báo đáng tin.
- `T_ack`: đến khi một người **xác nhận** và nhận ownership.

Một webhook HTTP 200 chỉ chứng minh **đầu HTTP receiver đã chấp nhận request**, chưa chứng minh `T_notify_human` hay `T_ack`. Nếu mục tiêu cuối cùng là đánh thức người trực, phải tích hợp bằng chứng từ on-call API hoặc diễn tập ACK theo chính sách, không dừng ở self-metrics của Prometheus.

### 4.4. Điều kiện “resolved” khác “đường báo khỏe”

Alertmanager có thể gửi một notification **resolved** sau khi điều kiện không còn. Nhưng nếu Alertmanager bị dừng, Alertmanager không thể gửi resolved nữa. Trong lab cần:

1. Xác nhận initial firing delivery.
2. Xác nhận resolved delivery khi canary quay về healthy **trong khi pipeline còn sống**.
3. Thử mất pipeline khác với canary recover; checker độc lập nhận diện **heartbeat vắng** chứ không dựa trên resolved.

Không coi thiếu resolved event là bằng chứng chắc chắn ứng dụng vẫn lỗi; có thể là đường gửi bị hỏng.

## 5. Watchdog: tín hiệu luôn FIRING để biết đường báo còn sống

### 5.1. Ý tưởng dead-man's-switch

Trong cơ khí, dead-man's-switch kích hoạt khi người/thiết bị **ngừng tạo tín hiệu cần thiết**. Áp vào Prometheus:

~~~text
Prometheus rule manager → Watchdog always firing
    ↓ (tới Alertmanager)
Alertmanager route riêng → External heartbeat receiver
    ↓
External checker lưu thời điểm nhận cuối cùng
    ↓ quá thời gian kỳ vọng không nhận?
ALARM qua kênh độc lập → Người trực
~~~

Tín hiệu **Watchdog phải gửi đều** hoặc receiver/checker có thể kiểm tra state trên một hệ thống độc lập theo thỏa thuận. Nếu Alertmanager gửi Watchdog lần đầu rồi không gửi nữa do `repeat_interval`, checker không nên kỳ vọng mỗi 15 giây có một HTTP webhook như scrape interval.

### 5.2. Recording rule/alert rule mẫu

~~~yaml
groups:
  - name: monitoring.watchdog
    interval: 30s
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
          purpose: deadman
          monitor_cluster: prod-observability
        annotations:
          summary: "Watchdog heartbeat cho external dead-man's-switch"
          description: "Alert always-firing; không page trực tiếp khi hoạt động bình thường"
~~~

`vector(1)` là expression luôn trả một instant-vector element khi rule engine hoạt động, nên alert thường **FIRING** từ lượt đánh giá đầu và tiếp tục được gửi theo cơ chế notifier/Alertmanager. Alert này **không đo ứng dụng khỏe hay không**. Nếu file group không được load, rule manager chết hoặc notifier/route mất, external receiver có thể hết heartbeat.

**Lưu ý quan trọng:** nhãn `severity: none` không tự ngăn alert đến pager. Phải cấu hình Alertmanager **route và receiver rõ ràng** để Watchdog chỉ gửi tới external dead-man's-switch. Không tạo `vector(1)` trên Prometheus đang kết nối production pager khi chưa cấu hình và xác minh routing.

### 5.3. Route Watchdog khác alerts nghiệp vụ

Ví dụ Alertmanager:

~~~yaml
route:
  receiver: default-oncall
  group_by: [cluster, alertname]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: watchdog-external
      matchers:
        - alertname="Watchdog"
      group_by: [cluster, alertname]
      group_wait: 0s
      group_interval: 1m
      repeat_interval: 5m

receivers:
  - name: default-oncall
    webhook_configs:
      - url: https://oncall.example.invalid/api/alerts
        send_resolved: true
  - name: watchdog-external
    webhook_configs:
      - url: https://deadman.example.invalid/heartbeat
        send_resolved: false
~~~

**Đây chỉ là cấu hình minh họa.** Những hostname `.invalid` cố ý không có receiver thật; cần được thay bằng endpoints đã đăng ký/kiểm chứng và bảo vệ TLS/auth. **Không triển khai nguyên mẫu** vì route `default-oncall`/`watchdog-external` chưa tích hợp các cấu hình auth/TLS/network policy, và lỗi routing có thể page không mong muốn. Với hoạt động production, Watchdog nên có receiver thật nằm **ngoài fault domain chính**.

### 5.4. Chọn ngưỡng absence theo nhịp thông báo thực tế

Nếu Alertmanager có `repeat_interval: 5m`, checker không được kết luận lỗi khi vắng heartbeat sau 45 giây. Một ngưỡng minh họa:

~~~text
Expected Alertmanager Watchdog repeat: 5m
Expected receiver / transport jitter: vài chục giây (cần đo)
External absence threshold: 15m (3 kỳ, chỉ là mẫu)
~~~

Độ trễ alarm khi primary chết có thể tới ngưỡng absence cộng retry/notification latency của external checker. Nếu mục tiêu RTO phát hiện nhỏ hơn, cân nhắc **heartbeat trực tiếp ra external service ở cadence ngắn** được thiết kế riêng, không phụ thuộc Alertmanager repeat policy; nhưng heartbeat trực tiếp đó kiểm tra một tuyến **khác** với Watchdog qua Alertmanager, cần phối hợp cả hai.

### 5.5. Các labels làm identity của heartbeat

Một đơn vị monitor có thể cần:

~~~text
monitor_cluster="prod"
replica="a" hoặc "b"
shard="0"
alertname="Watchdog"
~~~

Quyết định checker kỳ vọng **mỗi replica**, **mỗi shard** hay **một logical service**. Nếu bạn yêu cầu heartbeat từng replica nhưng Alertmanager dedup cả replicas thành một group, sẽ **không** có bằng chứng riêng về từng replica ở webhook. Ngược lại, nếu replica labels khác khiến Alertmanager gửi nhiều notifications, checker phải hiểu chúng để không báo duplicate false alarms.

**Contract đề xuất:** nhận diện cluster/region/shard cần theo dõi, xác định replica heartbeat có gộp/dedup không, lưu số nguồn kỳ vọng và xác minh khi topology thay đổi. Không dựa vào một `Watchdog` global để chứng minh tất cả shards/regions đang được bao phủ.

### 5.6. Silence/inhibition có thể làm mất heartbeat

Một silence quá rộng như:

~~~text
severity=none
~~~

hoặc một inhibition rule match sai có thể chặn Watchdog. Bảo vệ tuyến này bằng:

- Route chuyên dụng được test, không chung default pager.
- Hạn chế quyền tạo silence quá rộng/modify routes.
- Có kiểm tra Watchdog presence và external heartbeat age.
- Review tất cả matcher labels sau chart upgrade.
- Dùng quy trình thay thế/maintenance window có approval, không tạo khoảng “im lặng mặc định OK”.

Nếu Watchdog bị silence, external checker phải coi **absence là failure** và thông báo qua đường độc lập; không tự vô hiệu hóa checker theo cùng silence.

## 6. Synthetic canary: buộc đường scrape–rule–Alertmanager chạy thật

### 6.1. Khác biệt giữa Watchdog và synthetic incident

| Tín hiệu | Nguồn | Bước được kiểm thử | Điểm mù |
| --- | --- | --- | --- |
| `Watchdog` với `vector(1)` | Rule manager | Rule evaluation → notifier → AM → receiver | Không kiểm tra exporter/scrape/application |
| Canary metric với giá trị lỗi chủ động | Exporter → scrape | Exporter → scrape → TSDB → rule → AM → receiver | Chưa chứng minh notification tới con người |
| Direct Alertmanager API injection | Caller → AM | AM API → route → receiver | Bỏ qua hoàn toàn Prometheus/scrape/rule |
| External synthetic business probe | Monitor độc lập | User journey/endpoint hoạt động ngoài cluster | Chưa chắc đo đường cảnh báo Prometheus |
| External absence checker | Hệ thống khác fault domain | Biết primary không gửi heartbeat như kỳ vọng | Phụ thuộc chính tuyến báo external và quyền truy cập của checker |

Một **kiểm thử đầy đủ** nên kết hợp Watchdog+external checker và synthetic scrape-based canary định kỳ. Thêm một **test receipt hoặc ACK** nếu yêu cầu đầu cuối là tới người trực.

### 6.2. Thiết kế canary không gây sự cố thật

Không cần làm hỏng ứng dụng production để tạo sự cố giả. Dùng synthetic exporter/service riêng có metric:

~~~text
canary_dependency_ready{service="alert-lab",domain="sandbox"} 1
~~~

Khi test, chỉ đổi giá trị trên **synthetic exporter** từ 1 thành 0. Prometheus scrape được giá trị đó, rule đánh giá:

~~~promql
canary_dependency_ready{job="canary-signal",domain="sandbox"} == 0
~~~

và alert đi qua toàn bộ đường chính. Không làm ảnh hưởng metric `up` của ứng dụng thật, không tạo outage hay giả tạo 5xx trên ingress production.

### 6.3. Alert canary mẫu

~~~yaml
groups:
  - name: monitoring.synthetic
    interval: 15s
    rules:
      - alert: SyntheticAlertPathBroken
        expr: |
          canary_dependency_ready{
            job="canary-signal",domain="sandbox"
          } == 0
        for: 30s
        labels:
          severity: info
          test_only: "true"
          owner: observability
        annotations:
          summary: "Synthetic canary báo lỗi để kiểm tra đường thông báo"
          description: "Không phải sự cố ứng dụng thật"
~~~

**Lưu ý:** `test_only=true` là một label, **không tự chặn gửi tới on-call**. Trên Prometheus production, phải bảo đảm route đến **test-only receiver** hoặc một chế độ kiểm thử được platform owner duyệt trước khi phát signal. Khi chưa chứng minh routing, **không phát alert cố ý FIRING**.

### 6.4. Ba trạng thái khi thay đổi canary

~~~text
T0: canary_dependency_ready=1
    → expr vector rỗng → không có active alert

T1: canary_dependency_ready=0
    → scrape thành công, rule eval có series 0 → PENDING
    → điều kiện duy trì đủ for=30s → FIRING
    → Prometheus notifier → Alertmanager → receiver

T2: canary_dependency_ready=1
    → alert INACTIVE / RESOLVED (theo for/keep_firing_for)
    → Alertmanager có thể gửi resolved notification nếu receiver cấu hình
~~~

Không tính từ **thời điểm gọi HTTP toggle** tới FIRING chính xác 30 giây; scrape/evaluation và notifier schedules tạo thêm delay.

### 6.5. Khi canary biến mất hoàn toàn

Giả sử exporter không còn xuất metric, không phải chuyển giá trị sang 0:

~~~promql
canary_dependency_ready{job="canary-signal"} == 0
~~~

**Không FIRING** nếu vector rỗng. Đây là một kiểu failure cần alert riêng:

~~~promql
absent_over_time(
  canary_dependency_ready{job="canary-signal"}[2m]
)
~~~

Expression phát hiện **không có mẫu nào** match selector trong cửa sổ, khi rule engine còn chạy. Nếu job có nhiều canary targets, một target bị mất có thể không làm `absent_over_time` firing vì còn target khác; cần expected inventory cho kiểm tra per-target completeness.

### 6.6. Không lạm dụng direct alert injection

Alertmanager có HTTP API `POST /api/v2/alerts` để ứng dụng/công cụ được ủy quyền gửi alerts. Dùng API này có thể thử routing/notification **nhưng không chứng minh**:

- Prometheus vẫn scrape đúng.
- Recording/rule groups được nạp.
- PromQL condition đúng.
- Alerts từ Prometheus notifier tới Alertmanager còn hoạt động.

Hãy ghi rõ mỗi test bắt đầu ở đâu và đi qua những bước nào. Direct injection nên chỉ làm trong **Alertmanager sandbox** hoặc môi trường đã phê duyệt, vì nó cũng có thể kích hoạt notification thật.

## 7. Xây external checker ngoài cùng fault domain

### 7.1. Cách chọn vị trí đặt checker

Một deployment tốt có thể đặt:

~~~text
Primary:
  Kubernetes cluster A, region A, cloud provider A
  Prometheus → Alertmanager → primary on-call provider

Checker:
  Region B hoặc cloud provider B
  Independent authentication/network/DNS/secret lifecycle
  Receives Watchdog or polls a protected external receipt endpoint
  Alerts via backup on-call provider / voice / route khác
~~~

**Ngoài cluster nhưng cùng tài khoản IAM/network/provider** vẫn có common-mode risk. Sự độc lập phải được kiểm chứng theo danh sách failures mà tổ chức muốn chịu được, không chỉ theo tên region.

### 7.2. Heartbeat state model

Checker lưu ít nhất:

~~~text
monitor_id         = cluster/region/shard logical ID
last_valid_at      = timestamp lần nhận heartbeat hợp lệ
expected_interval  = theo repeat/heartbeat schedule đã chọn
max_age            = khoảng tối đa được chấp nhận
current_state      = healthy / missing / unknown / maintenance
~~~

Khi `now - last_valid_at > max_age`, checker chuyển sang MISSING và kích hoạt tuyến báo độc lập. Dùng **monotonic clock** cho age trong process nếu có thể, còn timestamp UTC để audit; kiểm tra clock skew và event delivery latency.

**Tránh lỗi:** Watchdog route repeat mỗi 5 phút mà checker lại yêu cầu heartbeat 30 giây/lần. Tần suất heartbeat được định nghĩa bởi **hợp đồng receiver/checker**, không nhất thiết bởi Prometheus `evaluation_interval`.

### 7.3. Điều kiện chống false alarm

Một checker nên xử lý:

- Một lần miss do retry/network jitter; yêu cầu multiple missed intervals theo SLO.
- Duplicate webhook payloads từ Alertmanager HA/retries.
- Alert resolved/cancelled: không xem đó là heartbeat FIRING hợp lệ.
- Nhãn identity khác nhau giữa replicas/shards.
- Replayed/stale payloads; xác thực sender và timestamp/nonce policy nếu có.
- Thiếu heartbeat trong khi bảo trì đã được phê duyệt: maintenance window có thời hạn, scope và audit.
- Cả receiver của checker DOWN: có self-monitor/check độc lập khác hoặc provider health checks.

Không âm thầm ghi nhận “healthy” vì một request HTTP vào `/healthz` thành công; nó chỉ nói checker process còn sống, **không** chứng minh đã nhận heartbeat mới.

### 7.4. Thu hồi token và chống giả heartbeat

Nếu bất kỳ caller nào có thể gửi `POST /heartbeat` với `monitor_id="prod"`, họ có thể che việc production monitor đã chết bằng heartbeat giả. Cần:

1. TLS/mTLS hoặc signature/token được xác thực.
2. Identity/monitor ID mapping server-side.
3. Không tin `cluster`/`shard` tự khai nếu sender không được xác thực.
4. Chống replay khi yêu cầu (nonce/timestamp window).
5. Rate limiting và audit failed/suspicious senders.
6. Secret rotation không gây mất heartbeat tất cả clusters cùng lúc.

Một Watchdog đúng đến từ Alertmanager của hệ thống cần kiểm tra; checker không dùng một token dùng chung quá rộng cho mọi clusters.

### 7.5. Check độc lập phải có tuyến báo **khác** tuyến đang giám sát

Ví dụ primary dùng chat provider A. Nếu checker phát hiện thiếu heartbeat và lại gửi qua **cùng Alertmanager trong cluster A**, đó không phải failover path. Nếu primary và checker cùng gửi qua provider A, provider A outage cũng chặn cả hai.

Một phương án:

~~~text
Primary notification: Alertmanager A → on-call provider A
Deadman notification: External monitor B → independent provider B
~~~

Chấp nhận một độ trễ tăng thêm có kiểm soát để giảm false positives, nhưng phải đặt SLO cho detection/backup routing.

### 7.6. Cần đo được receiver và người trực

Một external checker có thể chỉ đo webhook accepted status. Để chứng minh **người trực** nhận thông báo:

- Định kỳ thực hiện test notification có **nhãn kiểm thử** và chính sách opt-in.
- Dùng API của on-call provider để xác minh event creation, dedup key, routing/assignment/ACK nếu có quyền.
- Diễn tập với người trực trong lịch đã duyệt, tránh đánh thức không cần thiết.
- Ghi kết quả receipt, delivery/ACK time và incidents tạo từ missed heartbeat.
- Bảo đảm independent monitor không phụ thuộc vào alert notification stack đang được kiểm tra.

Ngay cả “provider accepted” không bảo đảm con người đã tỉnh/nhận việc. Điểm kết thúc phải **định nghĩa theo yêu cầu kinh doanh**.

## 8. SLI/SLO của chính hệ thống cảnh báo

### 8.1. Định nghĩa alerting-path success

Mỗi diễn tập synthetic có một ID ổn định và dữ liệu timestamp riêng:

~~~text
Expected:
  T0  tester khởi phát synthetic incident
  T1  Prometheus scrape data
  T2  rule FIRING
  T3  Alertmanager nhận alert
  T4  receiver nhận notification
  T5  on-call provider xác nhận delivery
  T6  người trực ACK (nếu bài kiểm có bước này)
~~~

Một SLI:

\[
\mathrm{DeliverySLI}
=\frac{\text{số diễn tập có delivery xác nhận trong deadline}}
{\text{số diễn tập hợp lệ đã khởi phát}}.
\]

Không chỉ đếm các drills **có notification** làm mẫu số, vì lần hỏng hoàn toàn sẽ bị bỏ mất và tỷ lệ sai cao. Nguồn ghi **expected drills** nên nằm **ngoài tuyến cảnh báo** hoặc được audit bằng hệ độc lập.

### 8.2. Phân biệt monitoring-path latency và ứng dụng SLO

Số đo:

- Detection latency P50/P95/P99 của synthetic incident.
- Alert FIRING latency.
- Alertmanager routing/receiver latency.
- End-to-end notification delivery latency.
- External Watchdog missing detection latency.
- ACK latency theo ca trực.
- Tỷ lệ drills pass và coverage theo cluster/shard/route.

Một ứng dụng có availability 99,99% **không có nghĩa** hệ thống cảnh báo cũng đạt 99,99%. Ngược lại, đường cảnh báo khỏe không chứng minh ứng dụng tốt.

### 8.3. Ví dụ error budget của canary delivery

Trong một tháng có 720 diễn tập canary hợp lệ, 711 lần receiver nhận đủ trong 2 phút:

\[
\mathrm{DeliverySLI}=\frac{711}{720}
=98{,}75\%.
\]

Nếu SLO delivery đặt 99%, số lần lỗi cho phép về mặt ngân sách trên 720 lần:

\[
720\times(1-0{,}99)=7{,}2.
\]

Vì failures là số nguyên, tối đa **7** failed drills để vẫn đạt ít nhất 99% (713/720≈99,03%). Với **9 lỗi** (711 successes), SLO 99% **không đạt**. Không diễn giải 7,2 là được phép 8 lỗi.

Đây là **ví dụ toán học**, không phải mục tiêu chuẩn chung. Tần suất drill, deadline, độ độc lập tester và trọng số alert critical phải dựa trên RTO/rủi ro của tổ chức.

### 8.4. Khi external checker vắng heartbeat

Một metric được quan sát bên ngoài có thể ghi:

~~~text
deadman_heartbeat_age_seconds{monitor="prod-observability"} 970
~~~

Nếu deadline 900 giây (15 phút), heartbeat đã quá hạn. Metric này **nên được thu thập bởi checker ngoài miền lỗi**, và alert của checker phải được gửi bởi dịch vụ ngoài primary stack. Nếu chỉ scrape metric này về Prometheus đang cần giám sát, khi primary chết sẽ **không có rule nào đánh giá nó**.

### 8.5. Cảnh giác với thiên lệch số liệu

Ví dụ:

~~~text
5 canary drills đã khởi phát
4 drills tạo Alertmanager notification
3 drills đến provider
2 drills được on-call ACK
~~~

Không gọi success rate 3/4 cho **end-to-end ACK**; theo định nghĩa này phải xét 2/5. Một drill bị hủy vì bảo trì có thể không hợp lệ, nhưng cần **excluded reason** đã được phê duyệt và audit; đừng âm thầm loại các lần thất bại khỏi mẫu số.

### 8.6. Điều chỉnh điểm kết thúc theo mức độ

| Severity | Mục tiêu kiểm tra | Điểm kết thúc |
| --- | --- | --- |
| Info/test | Receiver accepted | Receipt trên test webhook |
| Warning | Notification provider accepted | Provider acknowledgement |
| Critical | Người trực được page và có ACK hoặc escalation | End-to-end on-call workflow |

Không page critical production chỉ để tăng số lần test. Tách diễn tập có thông báo giả/opt-in với drill có con người theo lịch đã phê duyệt.

## 9. Theo dõi Prometheus và Alertmanager: self-metrics có ích nhưng chưa đủ

### 9.1. Ba câu hỏi tự giám sát

Một hệ thống tốt cần phân biệt:

1. **Collector/evaluator hoạt động?** Prometheus scrape targets, rule groups và storage có sức khỏe tốt không?
2. **Tuyến gửi hoạt động?** Prometheus notifier có Alertmanager reachable không; Alertmanager có nhận và gửi tới receiver không?
3. **Người trực nhận?** Có evidence ở receiver/provider và ACK, hoặc checker bên ngoài thấy heartbeat đều không?

Self-metrics trả lời tốt câu 1 và một phần câu 2, nhưng **không bao trùm câu 3**.

### 9.2. Prometheus server health

~~~promql
# Target Prometheus được một collector khác scrape.
up{job="prometheus"}

# Mỗi process có timestamp lúc bắt đầu.
process_start_time_seconds{job="prometheus"}

# Local Head active series.
prometheus_tsdb_head_series

# Rule-group evaluation duration (tên/labels xác minh theo version).
prometheus_rule_group_last_duration_seconds

# Rule evaluation failures, nếu metric được runtime hiện tại expose.
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

Một monitor scrape Prometheus nguồn từ **bên ngoài** có thể phát hiện nó DOWN nếu nguồn còn trong inventory. Nếu monitor ngoài này lại **chỉ báo qua Alertmanager nguồn**, thông báo vẫn có thể mất. Cần một **external notification channel**.

### 9.3. Target coverage và no-data

~~~promql
# Những targets có mặt nhưng scrape lỗi.
up{job="canary-signal"} == 0

# Không còn sample cho canary target đã định danh.
absent_over_time(up{job="canary-signal"}[2m])

# Canary metric đã bị mất hoàn toàn.
absent_over_time(
  canary_dependency_ready{job="canary-signal"}[2m]
)
~~~

Nếu một trong mười targets biến mất nhưng chín targets khác còn, `absent_over_time` toàn job **không** firing. Phải so với **expected target inventory** ở một nguồn tin cậy; Prometheus không tự biết hệ thống “đáng lẽ có bao nhiêu pods” khi chính service discovery bỏ mất chúng.

### 9.4. Alertmanager connection và notifier queue

Prometheus expose nhiều self-metrics liên quan notifier, ví dụ:

~~~promql
# Một số bản Prometheus cung cấp các metrics sau:
prometheus_notifications_alertmanagers_discovered

rate(prometheus_notifications_errors_total[5m])

prometheus_notifications_queue_length

rate(prometheus_notifications_dropped_total[5m])
~~~

**Cần xác minh chính xác tên/labels ở `/metrics` của phiên bản đang chạy.** Nhiều phiên bản đã thay đổi metrics/notifier naming hoặc feature flags; không copy mọi tên ở bảng thành production alert khi chưa thấy chúng có thật.

Ý nghĩa:

- Discovered Alertmanagers = 0 khi expected khác 0 là bất thường.
- Notification send errors/dropped có thể báo mất alerts.
- Queue tích tụ cho thấy notifier gửi không kịp hoặc target không reachable.
- Các counters tạm thời bằng 0 **không chứng minh** receiver cuối đã giao tin tới con người.

### 9.5. Alertmanager self-metrics

Một số phiên bản expose counters/gauges như:

~~~promql
# Một số ví dụ; kiểm chứng /metrics trước khi áp dụng.
alertmanager_notifications_total

rate(alertmanager_notifications_failed_total[5m])

alertmanager_alerts

alertmanager_config_last_reload_successful
~~~

Cần xem labels như integration/receiver/status (nếu được phiên bản cung cấp) để phân biệt lỗi. `alertmanager_notifications_total` tăng là số notification attempts/processing theo semantics metric, **không** phải số người thực sự ACK. Một Alertmanager phát hiện webhook lỗi có thể retry; receiver HTTP 2xx chỉ báo việc nhận HTTP.

### 9.6. ALERTS metric không phải nguồn kiểm chứng độc lập

Prometheus có synthetic series `ALERTS` cho alert instances:

~~~promql
ALERTS{alertname="Watchdog",alertstate="firing"}
~~~

Nó hữu ích khi rule engine đang chạy nhưng:

- Nếu Prometheus chết, không còn query được `ALERTS` từ chính nó.
- Nếu rule bị xóa, có thể không còn series Watchdog trong các instant queries.
- Một query trên TSDB đang stale có thể gây hiểu sai thời điểm.
- Không chứng minh Alertmanager/webhook đã nhận.

**Chỉ là một điểm đo trong primary pipeline**, không phải dead-man's-switch độc lập.

### 9.7. Những lưu ý khi giám sát phiên bản và tính đúng series

Các metrics về rule evaluation/notification khác nhau theo phiên bản Prometheus/Alertmanager và deployment topology. Quy trình chọn:

1. Query `/metrics`/API thực trên staging.
2. Kiểm tra metric type, labels và units.
3. Viết PromQL với rate-before-sum cho Counters.
4. Kiểm tra no-data và label cardinality.
5. Tạo recording/alerting rules có owner.
6. Kiểm chứng không đếm đôi HA replicas.
7. Có external checker khi collector hoặc toàn stack DOWN.

Đừng lấy self-metrics làm bằng chứng toàn bộ end-to-end pipeline healthy khi receiver độc lập không có sự kiện mới.

## 10. Lab kiến trúc: kiểm thử đường cảnh báo bằng Docker Compose cô lập

### 10.1. Phạm vi được phép và điều lab không chứng minh

Trong lab chỉ có:

~~~text
Synthetic signal (Python) → Prometheus scrape
                                   ↓
                       Alerting rules: Watchdog
                       + CanaryProbeFailed
                       + CanaryExporterDown
                                   ↓
                            Alertmanager
                                   ↓
                         Python webhook receiver
                                   ↓
                      Local host test / receipt checker
~~~

Toàn bộ chạy trên máy thử nghiệm. Không kết nối Alertmanager production, không gửi email/SMS/pager, không dùng metric/customer data thật. Các ports trên host bind **chỉ loopback**. Lab không cần Kubernetes hoặc dịch vụ thứ ba ngoài Docker/Python container.

**Giới hạn:** Webhook receiver và local checker chạy trên **cùng Docker host** với Prometheus, nên đây **không phải đường báo độc lập theo fault domain**. Nó chỉ cho học viên kiểm tra hợp đồng receipt và mô phỏng “missing heartbeat”. Để có độc lập thật, triển khai checker/notification ngoài cluster/region/provider chính và kiểm chứng failure domains.

### 10.2. Cấu trúc năm tệp

~~~text
alert-path-lab/
  compose.yaml
  prometheus.yml
  alert-rules.yml
  alertmanager.yml
  lab_server.py
~~~

Tất cả file code ở đây là **nội dung bài học**, không phải files worker tạo trên máy. Học viên lưu chúng vào một thư mục **sandbox mới** của họ khi thực hành.

### 10.3. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 5s
  scrape_timeout: 3s
  evaluation_interval: 5s
  external_labels:
    monitor_cluster: alert-lab

rule_files:
  - /etc/prometheus/alert-rules.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: canary-signal
    static_configs:
      - targets:
          - signal:8081
        labels:
          lab: self-monitoring-010
~~~

`scrape_timeout` ngắn hơn `scrape_interval`; một real exporter cần timeout theo latency thực. `external_labels.monitor_cluster` dùng cho nhận diện source alerts khi giao tiếp ra ngoài, không phải ACL và không nhất thiết xuất hiện trên local raw metric query. Prometheus tự phát alerts khi rules firing và có `alerting.alertmanagers`.

### 10.4. File `alert-rules.yml`

~~~yaml
groups:
  - name: monitoring.lab.watchdog
    interval: 5s
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
          purpose: deadman
        annotations:
          summary: "Lab Watchdog luôn firing khi rule manager hoạt động"

  - name: monitoring.lab.synthetic
    interval: 5s
    rules:
      - alert: CanaryProbeFailed
        expr: |
          canary_dependency_ready{
            job="canary-signal",
            domain="sandbox"
          } == 0
        for: 15s
        labels:
          severity: info
          test_only: "true"
        annotations:
          summary: "Synthetic canary được chủ động chuyển sang lỗi"
          description: "Không phải sự cố ứng dụng thật"

      - alert: CanaryExporterDown
        expr: up{job="canary-signal"} == 0
        for: 15s
        labels:
          severity: info
          test_only: "true"
        annotations:
          summary: "Synthetic exporter không scrape được"
~~~

Trong lab:

- `Watchdog` luôn có vector element khi group đánh giá và **FIRING**.
- `CanaryProbeFailed` chỉ xuất hiện khi metric giá trị **0**.
- `CanaryExporterDown` chỉ xuất hiện khi target **vẫn nằm trong scrape pool** nhưng `up=0`, khác target biến mất hẳn do discovery.

Những alerts được gửi tới **webhook lab**, không tới người trực. `for: 15s` là điều kiện tối thiểu theo evaluation, không phải deadline giao thông báo tuyệt đối.

### 10.5. File `alertmanager.yml`

~~~yaml
global:
  resolve_timeout: 1m

route:
  receiver: lab-webhook
  group_by:
    - alertname
  group_wait: 0s
  group_interval: 15s
  repeat_interval: 1m

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: http://receiver:8082/webhook
        send_resolved: true
~~~

Một receiver duy nhất hợp lệ **chỉ vì đây là môi trường lab**. Trong production, Watchdog phải route tới external dead-man's-switch và business alerts tới receivers khác theo owner/severity. Nếu đặt cùng receiver trong production, Watchdog luôn FIRING có thể tạo notification noise.

`repeat_interval: 1m` cho phép thử missing-heartbeat không cần chu kỳ quá dài. `group_interval: 15s` và `group_wait: 0s` làm lab thấy kết quả dễ hơn; production cần group timing theo SLO, traffic và Alertmanager routing best practices.

### 10.6. File `lab_server.py`: hai vai trò signal/receiver

~~~python
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

ROLE = os.environ.get("ROLE", "signal")
PORT = int(os.environ.get("PORT", "8081"))
LOCK = threading.Lock()
STATE = {"healthy": True, "events": []}
MAX_EVENTS = 200


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload, content_type="application/json"):
        if isinstance(payload, str):
            data = payload.encode("utf-8")
        else:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = urlsplit(self.path).path
        if route == "/healthz":
            return self.reply(200, {"role": ROLE, "ok": True})

        if ROLE == "signal" and route == "/metrics":
            with LOCK:
                value = 1 if STATE["healthy"] else 0
            body = (
                "# HELP canary_dependency_ready Synthetic canary health.\n"
                "# TYPE canary_dependency_ready gauge\n"
                f'canary_dependency_ready{{service="alert-lab",domain="sandbox"}} {value}\n'
            )
            return self.reply(200, body, "text/plain; version=0.0.4")

        if ROLE == "receiver" and route == "/events":
            with LOCK:
                events = list(STATE["events"])
            return self.reply(200, {"events": events, "count": len(events)})

        return self.reply(404, {"error": "not found"})

    def do_POST(self):
        route = urlsplit(self.path)

        if ROLE == "signal" and route.path == "/toggle":
            value = parse_qs(route.query).get("state", [""])[0]
            if value not in ("healthy", "broken"):
                return self.reply(400, {"error": "state must be healthy or broken"})
            with LOCK:
                STATE["healthy"] = (value == "healthy")
            return self.reply(200, {"healthy": value == "healthy"})

        if ROLE == "receiver" and route.path == "/webhook":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 131072:
                    return self.reply(413, {"error": "payload size invalid"})
                raw = self.rfile.read(size)
                payload = json.loads(raw)
                if not isinstance(payload, dict):
                    return self.reply(400, {"error": "object expected"})
                alerts = payload.get("alerts", [])
                if not isinstance(alerts, list):
                    return self.reply(400, {"error": "alerts must be list"})
                event = {
                    "received_at": time.time(),
                    "status": payload.get("status"),
                    "receiver": payload.get("receiver"),
                    "groupKey": payload.get("groupKey"),
                    "alerts": [
                        {
                            "status": item.get("status"),
                            "alertname": item.get("labels", {}).get("alertname"),
                            "severity": item.get("labels", {}).get("severity"),
                            "monitor_cluster": item.get("labels", {}).get("monitor_cluster"),
                        }
                        for item in alerts
                        if isinstance(item, dict)
                    ],
                }
            except (ValueError, TypeError, KeyError, AttributeError):
                return self.reply(400, {"error": "invalid JSON payload"})
            with LOCK:
                STATE["events"].append(event)
                STATE["events"] = STATE["events"][-MAX_EVENTS:]
            print(json.dumps(event), flush=True)
            return self.reply(200, {"ok": True})

        return self.reply(404, {"error": "not found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Starting lab role={ROLE} port={PORT}", flush=True)
    server.serve_forever()
~~~

Đây là **server demo**, không có TLS/AuthN, không giới hạn identity hoặc hỗ trợ persistent database cho receipts. Không triển khai code này làm Watchdog receiver production. Chỉ expose trên `127.0.0.1` host, dùng mạng Docker isolated, và không gửi dữ liệu nhạy cảm vào `/webhook`.

Giới hạn `MAX_EVENTS` làm dữ liệu trong RAM bị ghi đè dần; receipt checker production cần **lưu trạng thái cuối cùng theo monitor identity một cách bền vững**, có authentication chống giả heartbeat và audit/retry semantics.

### 10.7. File `compose.yaml`

~~~yaml
services:
  signal:
    image: python:3.12-alpine
    command: ["python", "/app/lab_server.py"]
    environment:
      ROLE: signal
      PORT: "8081"
    volumes:
      - ./lab_server.py:/app/lab_server.py:ro
    ports:
      - "127.0.0.1:18081:8081"

  receiver:
    image: python:3.12-alpine
    command: ["python", "/app/lab_server.py"]
    environment:
      ROLE: receiver
      PORT: "8082"
    volumes:
      - ./lab_server.py:/app/lab_server.py:ro
    ports:
      - "127.0.0.1:18082:8082"

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./alert-rules.yml:/etc/prometheus/alert-rules.yml:ro
      - prometheus-lab-data:/prometheus
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      - signal
      - alertmanager

  alertmanager:
    image: prom/alertmanager:latest
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-lab-data:/alertmanager
    ports:
      - "127.0.0.1:19093:9093"
    depends_on:
      - receiver

volumes:
  prometheus-lab-data: {}
  alertmanager-lab-data: {}
~~~

**Bốn containers**: signal, receiver, prometheus, alertmanager. **Hai volumes riêng**: TSDB Prometheus và trạng thái Alertmanager. Với một Docker Compose project mặc định, cả bốn kết nối qua project network nội bộ; chỉ host ports bind loopback để người học query.

**Quan trọng:** `latest` chỉ phù hợp ví dụ khái niệm trong lab; production phải pin digest/tag đã được security/compatibility review. `depends_on` chỉ điều khiển thứ tự container startup, **không bảo đảm service ready**.

### 10.8. Kiểm tra tĩnh trước khi chạy

Ở thư mục lab:

~~~bash
docker compose config

# Kiểm tra rules và cấu hình bằng công cụ trong các images:
docker compose run --rm --no-deps --entrypoint promtool \
  prometheus check rules /etc/prometheus/alert-rules.yml

docker compose run --rm --no-deps --entrypoint promtool \
  prometheus check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps --entrypoint amtool \
  alertmanager check-config /etc/alertmanager/alertmanager.yml
~~~

Các lệnh dùng executable `promtool`/`amtool` nếu có trong image tag đang dùng; nếu image thay đổi, chạy công cụ từ release tương ứng. Kiểm tra tĩnh chỉ kiểm tra **cú pháp/config**, chưa chứng minh toàn bộ pipeline có nhận events.

### 10.9. Khởi động trên sandbox

~~~bash
docker compose up -d
docker compose ps

docker compose logs --tail=80 prometheus
docker compose logs --tail=80 alertmanager
docker compose logs --tail=80 receiver
~~~

Endpoints:

| Component | Host URL | Mục đích |
| --- | --- | --- |
| Synthetic signal | `http://127.0.0.1:18081` | `/metrics`, `/toggle` |
| Prometheus | `http://127.0.0.1:19090` | `/rules`, `/alerts`, HTTP API |
| Alertmanager | `http://127.0.0.1:19093` | Xem alert state/route |
| Webhook receiver | `http://127.0.0.1:18082` | `/events`, `/healthz` |

**Không đưa URL lab ra public interface.** Demo servers không có AuthN, và `/toggle` không nên để người ngoài can thiệp. Với Docker Desktop trên Windows/Mac, việc bind loopback và đường đi network namespace phải được kiểm tra theo runtime cụ thể.

### 10.10. Bước A — Synthetic exporter thực sự đang được scrape

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:18081/metrics'
~~~

Kỳ vọng:

~~~text
# HELP canary_dependency_ready Synthetic canary health.
# TYPE canary_dependency_ready gauge
canary_dependency_ready{service="alert-lab",domain="sandbox"} 1
~~~

Prometheus query:

~~~promql
up{job="canary-signal"}

canary_dependency_ready{job="canary-signal",domain="sandbox"}
~~~

Kỳ vọng lần lượt `up=1` và gauge value **1** sau lượt scrape. Nếu `up=0`, đừng tiếp tục bước canary failure; kiểm tra network, container logs, URL, metrics syntax và target `/targets` trước.

### 10.11. Bước B — Watchdog phải FIRING và webhook có sự kiện

Trên Prometheus:

~~~promql
ALERTS{alertname="Watchdog",alertstate="firing"}
~~~

Hoặc API:

~~~bash
curl --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode \
  'query=ALERTS{alertname="Watchdog",alertstate="firing"}'
~~~

Kỳ vọng có một Watchdog instance khi group đã đánh giá. Nhưng kiểm tra **receiver thật sự nhận**:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:18082/events'
~~~

Kỳ vọng JSON có:

~~~json
{
  "count": 1,
  "events": [
    {
      "status": "firing",
      "alerts": [
        {
          "status": "firing",
          "alertname": "Watchdog"
        }
      ]
    }
  ]
}
~~~

Đây là **trích cấu trúc minh họa**, không phải JSON exact: lab receiver còn ghi `received_at`/`receiver`/`groupKey`/`severity`/`monitor_cluster`, và `count` thay đổi theo số notifications. Alertmanager có thể cần thêm một khoảng sau startup để nhận và gửi lần đầu.

### 10.12. Bước C — Chuyển canary sang lỗi và quan sát trạng thái

Chỉ lab:

~~~bash
curl --silent --show-error \
  --request POST \
  'http://127.0.0.1:18081/toggle?state=broken'
~~~

Expected JSON:

~~~json
{"healthy": false}
~~~

Sau lượt scrape:

~~~promql
canary_dependency_ready{job="canary-signal"} == 0
~~~

Sẽ có một vector element (giá trị sample **0**, vì PromQL comparison không dùng `bool` giữ giá trị gốc). Alert đi qua:

~~~text
INACTIVE → PENDING → FIRING
~~~

Tìm alert:

~~~promql
ALERTS{alertname="CanaryProbeFailed",alertstate="pending"}

ALERTS{alertname="CanaryProbeFailed",alertstate="firing"}
~~~

Nếu màn hình chỉ hiện pending, chưa có bằng chứng Alertmanager nhận firing. Chờ condition đủ `for: 15s` và rule evaluation; không sửa `for` trên production để “làm nhanh”.

### 10.13. Bước D — Kiểm tra receiver đã nhận canary alert

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:18082/events'
~~~

Tìm một event có:

~~~text
status: firing
alerts[*].alertname: CanaryProbeFailed
alerts[*].status: firing
~~~

Đó là bằng chứng:

~~~text
synthetic exporter → Prometheus scrape → rule FIRE
→ notifier → Alertmanager grouping/route → webhook HTTP receipt
~~~

**Chưa** có bằng chứng provider gửi SMS/email hay người trực ACK, vì lab không triển khai provider thật.

### 10.14. Bước E — Chuyển signal về khỏe và xem resolved

~~~bash
curl --silent --show-error \
  --request POST \
  'http://127.0.0.1:18081/toggle?state=healthy'
~~~

Kỳ vọng query `canary_dependency_ready` trở lại **1**, alert rời FIRING sau lần evaluation, và receiver có thể nhận event `resolved` theo Alertmanager timing và `send_resolved: true`. Với một receiver mới start/restart hoặc các điều kiện grouping, resolved notification có thể có latency; không dùng việc thiếu một event trong thời gian quá ngắn để kết luận failure.

### 10.15. Bước F — Phân biệt exporter DOWN với app canary báo lỗi

Trên lab:

~~~bash
docker compose stop signal
~~~

Sau scrape tiếp theo, Prometheus vẫn biết target `signal:8081` trong static configs nên:

~~~promql
up{job="canary-signal"} == 0
~~~

có thể trả vector element 0. Sau `for: 15s`, `CanaryExporterDown` sẽ FIRING; nhưng `CanaryProbeFailed` thường không firing chỉ vì exporter biến mất, vì series gauge không có sample giá trị 0 mới.

Khôi phục:

~~~bash
docker compose start signal
~~~

Nếu nguồn đã restart, Python `STATE` khởi tạo khỏe `True`; quay lại `up=1` và gauge 1 sau các lượt scrape. Một phép kiểm presence/`up` nên là **tín hiệu bổ sung** của canary value rule, không phải dùng thay nhau.

### 10.16. Bước G — Xem Alertmanager API (không gọi API ghi)

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:19093/api/v2/alerts'
~~~

Kết quả trả về alerts Alertmanager hiện biết (phụ thuộc timestamps, alerts expired/resolved và các query filters). So Prometheus `/api/v1/alerts` với Alertmanager `/api/v2/alerts` và receiver `/events` để định vị chỗ dữ liệu dừng.

**Đừng** dùng `POST /api/v2/alerts` trong production để thử việc nhận alerts; nó đi tắt qua Prometheus và có thể gửi notification thật.

### 10.17. Bước H — Dọn lab

Trước khi dừng, đưa synthetic signal về khỏe nếu process còn chạy. Sau đó:

~~~bash
docker compose down
~~~

Lệnh trên thông thường giữ named volumes. Chỉ xóa volumes disposable khi đã xác nhận đúng Compose project và không có data cần giữ; không mang lệnh xóa TSDB/WAL sang production.

### 10.18. Phiếu kết quả lab

| Kiểm tra | Mong đợi |
| --- | --- |
| `/metrics` ban đầu | `canary_dependency_ready=1` |
| `up{job="canary-signal"}` | 1 khi exporter sống |
| Watchdog rule | FIRING khi Prometheus rule manager sống |
| Watchdog trên receiver | Có firing notification với alertname Watchdog |
| Toggle broken | Exporter gauge chuyển 0 |
| Canary rule | PENDING, rồi FIRING nếu đủ `for` |
| Canary webhook | Receiver có CanaryProbeFailed firing event |
| Toggle healthy | Gauge 1, alert inactive/resolved theo timing |
| Stop signal | `up=0`, CanaryExporterDown sau `for` |
| Không cấu hình pager | Không gửi thông báo production |
| Independent fault domain | **Chưa đạt trong Docker Compose** |

Kết quả kỹ thuật đúng không phải “tôi thấy Watchdog trên Grafana”, mà là **sự kiện synthetic đã đến đúng receiver trong giới hạn thời gian, có timestamps để xác định độ trễ, và missing heartbeat có thể được phát hiện bởi checker bên ngoài khi triển khai thực**.

## 11. Viết phép kiểm receipt ngoài: không nhầm “receiver sống” với “heartbeat còn đến”

### 11.1. Mục tiêu của checker một lần chạy

Lab receiver có endpoint `GET /events` chứa danh sách tối đa 200 webhook deliveries gần nhất. Ta có thể chạy **script một lần trên host** để lấy timestamp Watchdog FIRING được nhận gần đây nhất. Script **không gửi pager**, chỉ trả exit code:

~~~text
0 = HEALTHY: Watchdog firing notification còn mới
2 = MISSING: chưa có Watchdog hoặc đã quá hạn
3 = UNKNOWN: không thể đọc/hiểu receipt endpoint
~~~

Lưu ý: exit code 3 **không phải healthy**. Trong production, external monitor phải tạo incident qua kênh khác khi endpoint mất hoặc dữ liệu receipt không tin cậy.

### 11.2. Ví dụ `check_receipt.py` tùy chọn (Python standard library)

~~~python
import json
import os
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

URL = os.environ.get(
    "LAB_RECEIPT_URL",
    "http://127.0.0.1:18082/events",
)
MAX_AGE_SECONDS = float(os.environ.get("LAB_MAX_AGE_SECONDS", "150"))

try:
    with urlopen(URL, timeout=3) as resp:
        data = json.loads(resp.read(131072))
    events = data["events"]
    if not isinstance(events, list):
        raise ValueError("events must be an array")
except (URLError, OSError, ValueError, KeyError, TypeError) as exc:
    print("UNKNOWN: receipt endpoint unavailable or malformed:", exc)
    sys.exit(3)

valid_times = []
for event in events:
    if not isinstance(event, dict) or event.get("status") != "firing":
        continue
    stamp = event.get("received_at")
    if not isinstance(stamp, (int, float)):
        continue
    for alert in event.get("alerts", []):
        if not isinstance(alert, dict):
            continue
        if (
            alert.get("alertname") == "Watchdog"
            and alert.get("status") == "firing"
        ):
            valid_times.append(stamp)
            break

if not valid_times:
    print("MISSING: no FIRING Watchdog receipt found")
    sys.exit(2)

age = max(0.0, time.time() - max(valid_times))
if age > MAX_AGE_SECONDS:
    print(f"MISSING: last Watchdog is {age:.0f}s old")
    sys.exit(2)

print(f"HEALTHY: last Watchdog received {age:.0f}s ago")
sys.exit(0)
~~~

**Đây là script giáo dục**, không thực thi khi worker viết bài. Nó chưa chống giả mạo, replay hoặc clock skew, không lưu state bền vững và không tự phát cảnh báo tới người trực. Môi trường production cần checker có identity/transport bảo mật, monitor inventory, persistent state, retries, monotonic age checks và **backup notification provider** thực.

### 11.3. Cách diễn tập trên host lab

Sau khi thấy Watchdog ở `/events`:

~~~bash
# Python chạy từ host có thể truy cập receiver trên loopback.
python3 check_receipt.py
~~~

Kỳ vọng `HEALTHY`/exit code 0 nếu Watchdog mới được gửi. Với `repeat_interval: 1m` và ngưỡng lab 150 giây, một notification đến trễ có thể làm age vượt threshold nếu hệ thống quá tải; chọn threshold dựa vào cadence/observed jitter thay vì hard-code production.

### 11.4. Thử mất Prometheus

Trong lab, sau khi đã xác minh Watchdog nhận được:

~~~bash
docker compose stop prometheus
~~~

Sau một thời gian đủ vượt ngưỡng lab, không còn Watchdog FIRING mới từ Prometheus, vì source engine đã dừng. Alertmanager có thể gửi một resolved event hoặc giữ state trước khi expire, nhưng checker ở trên **chỉ tính Watchdog firing receipts**.

**Lưu ý về detection latency:** Alertmanager có thể còn giữ và lặp notification của Watchdog đã nhận cuối cùng **cho tới khi alert expire hoặc được resolve** theo notifier/Alertmanager timing. Vì thế sau lúc Prometheus chết, một vài webhook Watchdog cũ vẫn có thể tới receiver trước khi ngừng hẳn. Không giả định checker sẽ báo MISSING chính xác sau `MAX_AGE_SECONDS` tính từ thời điểm process chết; hãy đo thời gian quên/expire và kiểm thử mục tiêu RTO. Nếu cần deadline rất ngắn, bổ sung một direct heartbeat có freshness/sequence được xác thực và kiểm tra ngoài cluster, đồng thời hiểu direct heartbeat kiểm thử **đường khác** với Alertmanager route.

~~~bash
python3 check_receipt.py
~~~

Kỳ vọng cuối cùng `MISSING` (exit 2) nếu receiver còn sống, không có nguồn nào giả/tiếp tục gửi Watchdog. **Không chạy script mỗi giây để kiểm tra** vì đó không phải monitoring service; ở production, hệ thống checker ngoài cluster tự chạy theo một lịch và phát thông báo qua provider khác.

Khởi động lại:

~~~bash
docker compose start prometheus
~~~

Một khi Prometheus nạp rule, lại FIRING và Alertmanager gửi Watchdog tiếp, checker có thể quay về HEALTHY. Nếu không, kiểm tra `/rules`, `/alerts`, Alertmanager và receiver.

### 11.5. Thử mất Alertmanager

~~~bash
docker compose stop alertmanager
~~~

Prometheus vẫn có thể hiển thị Watchdog **FIRING** trên `/alerts`, nhưng không còn đường gửi mới tới receiver. Sau ngưỡng, external checker có thể báo **MISSING**. Điều này chứng minh:

> **Watchdog đang FIRING trên Prometheus không đủ để chứng minh đường báo hoạt động.**

Khôi phục:

~~~bash
docker compose start alertmanager
~~~

Xác minh Watchdog delivery được nối lại, đừng suy Alertmanager đã khỏe chỉ vì container `Running`.

### 11.6. Thử mất receiver

~~~bash
docker compose stop receiver
~~~

Alertmanager có thể báo lỗi webhook/retry trong logs và self-metrics. Script truy vấn `/events` gặp lỗi kết nối và trả **UNKNOWN/exit code 3**, không phải `HEALTHY`. Một external checker đúng phải coi inability-to-check là trạng thái cần can thiệp/tuyến báo backup, không bỏ qua.

~~~bash
docker compose start receiver
~~~

Receiver lab **lưu events trong RAM** nên restart làm mất lịch sử; đừng kỳ vọng `/events` sau restart còn những notifications cũ. Production receiver cần durable last-seen state và định danh monitors.

### 11.7. Điều gì làm cho phép thử chưa thực sự độc lập?

Trong lab, script chạy trên **cùng host** với containers. Nếu cả host mất điện, script không chạy; không ai báo. Nếu alertmanager/receiver cùng provider/network, một outage có thể khiến cả hai mất.

Để chuyển thành kiến trúc production:

1. Di chuyển checker sang một failure domain độc lập.
2. Đặt receiver/heartbeat endpoint được bảo vệ, có authentication chống giả và có durable state.
3. Đặt notification provider thứ hai, không phụ thuộc Alertmanager primary.
4. Có monitor/health check cho chính checker.
5. Dùng phân hệ ngoài ghi expected heartbeat inventory và missed events.
6. Thử **cắt thật** primary network/cluster trong staging/chaos sandbox để xem external alert được phát.
7. Ghi bằng chứng người trực nhận và ACK nếu đó là SLO.

Không gọi một health query từ Grafana qua cùng Prometheus là “đường báo độc lập”, bất kể câu query chính xác đến đâu.

## 12. Ma trận diễn tập failure injection có kiểm soát

### 12.1. Thử từng tầng, ghi nơi đầu tiên dữ liệu biến mất

| Failure trong sandbox | `up` canary | Prometheus rule | Alertmanager | Webhook event | External receipt checker |
| --- | --- | --- | --- | --- | --- |
| Bình thường | 1 | Watchdog FIRING, canary inactive | Nhận Watchdog | Có firing Watchdog | Healthy |
| Synthetic gauge chuyển 0 | 1 | Canary PENDING → FIRING | Nhận canary | Có CanaryProbeFailed | Watchdog vẫn healthy |
| Synthetic exporter DOWN | 0 | CanaryExporterDown sau `for` | Nhận alert nếu đường còn khỏe | Có alert exporter down | Watchdog vẫn healthy |
| Rule bị gỡ/Prometheus dừng | Không query được khi Prometheus dừng | Không eval | Không còn fresh alerts | Không còn fresh Watchdog | Missing sau threshold |
| Alertmanager DOWN | Có thể 1 | Watchdog vẫn FIRING | Không xử lý | Không có notification mới | Missing sau threshold |
| Webhook receiver DOWN | Có thể 1 | Rules vẫn eval | Delivery errors/retries | Endpoint không đọc được | Unknown → backup incident |
| Silence Watchdog tại AM | Có thể 1 | Watchdog vẫn FIRING | Notification bị suppress | Không có fresh Watchdog | Missing |
| Primary network egress mất | Có thể 1 | Rules vẫn eval | Tùy vị trí outage | Thường không có receipt | Checker ngoài domain cảnh báo |
| Một replica HA DOWN | Replica còn sống có thể tiếp tục | Rules còn ở replica sống | Tiếp tục nếu route đúng | Có receipt từ nguồn còn sống | Healthy theo logical monitor contract |
| Cả HA replicas/cluster DOWN | Không query local | Không eval | Không fresh alert | Không fresh Watchdog | Missing |

Không kích hoạt tất cả các lỗi trên production. Những trường hợp thay cấu hình/silence/routing là **bài tập mô phỏng trên hệ riêng**, chỉ nên làm khi đã xác định các quan hệ phụ thuộc và có rollback.

### 12.2. Vì sao “test alert” từ một API không phải test toàn tuyến?

Nếu tester gọi thẳng Alertmanager `POST /api/v2/alerts` rồi nhận tin nhắn, họ đã **bỏ qua exporter, scrape, TSDB, rule evaluation và Prometheus notifier**. Hãy ghi rõ:

~~~text
Test A: External direct alert → AM → receiver
       Coverage: routing + delivery only

Test B: Synthetic exporter failure value → scrape → PromQL rule
        → notifier → AM → receiver
       Coverage: data pipeline + routing + receipt

Test C: Watchdog → AM → external checker misses it when path dies
       Coverage: silence detection + independent notification
~~~

Không hợp nhất các test để giảm công việc rồi tuyên bố đã bảo đảm mọi failure.

### 12.3. Lỗi silence/inhibit cần được kiểm thử riêng

Giả sử một silence match `alertname=Watchdog` được tạo vô tình. Prometheus vẫn có:

~~~promql
ALERTS{alertname="Watchdog",alertstate="firing"}
~~~

Alertmanager vẫn hiển thị alert nhưng có state silenced/filtered theo API/UI. Không còn notification heartbeat tới receiver sau thời điểm silence có hiệu lực. Checker độc lập phải nhận ra missing receipt.

Kiểm tra trong **Alertmanager sandbox** bằng một silence có thời hạn ngắn và sau đó gỡ; trong production, chỉ tạo silence theo quy trình change và không vô hiệu hóa Watchdog thật.

### 12.4. Lỗi routing theo labels sau chart upgrade

Ví dụ route đòi:

~~~yaml
matchers:
  - severity="none"
  - monitor_cluster="prod-observability"
~~~

nhưng một Helm refactor thay label `monitor_cluster` thành `cluster`. Rule vẫn FIRING, Alertmanager vẫn có alert; route Watchdog **không match** và rơi vào default receiver. Đây có thể gây:

- Watchdog bị gửi tới người trực như cảnh báo luôn firing.
- External checker không còn heartbeat → báo lỗi độc lập.
- Cùng lúc tạo noise ở default route và deadman alarm.

Sau mọi thay đổi labels/route, kiểm tra **sample alert payload và kết quả routing** trong sandbox hoặc bằng tooling hỗ trợ, không chỉ chạy YAML parse.

### 12.5. Fault injection trong HA: mục tiêu là logical service

Với hai replicas A/B cùng scrape/rules, ta muốn một lỗi process đơn lẻ **không** làm mất luồng cảnh báo nếu hệ thống có HA. Kịch bản:

1. Xác nhận cả A/B đánh giá Watchdog (hoặc mỗi replica theo contract).
2. Kiểm tra external monitor đang nhận logical heartbeat theo group/labels chuẩn.
3. Dừng A trên sandbox; B tiếp tục gửi.
4. Checker phải không báo **full alerting outage** nếu contract là logical availability và B còn khỏe.
5. Có **cảnh báo replica A DOWN** theo monitor phụ nếu yêu cầu.
6. Dừng B; checker sẽ phát hiện logical heartbeat missing.
7. Khôi phục A/B và kiểm tra không có duplicate notifications/false resolved.

Alertmanager dedup theo identity/group không phải dedup metric samples. Không dùng `sum without(replica)` như giải pháp HA dedup trên query layer.

### 12.6. Những lỗi không nên tạo trong production để thử

- Không tắt Prometheus/Alertmanager primary đang phục vụ sự cố thật.
- Không xóa production PrometheusRule/receiver routes để xem có ai gọi điện không.
- Không tạo silence wildcard không thời hạn.
- Không đổi secret/cert production sang sai để thử kết nối.
- Không chặn toàn cluster DNS/egress nếu chưa có chaos approval/rollback.
- Không dùng synthetic alert đi vào pager thật ngoài lịch diễn tập đã duyệt.
- Không mở admin/lifecycle API chỉ để tiện phép thử.

Mục tiêu là **đo và cải thiện hệ thống báo động**, không tạo sự cố thứ hai.

## 13. Triển khai trong Kubernetes với Prometheus Operator

### 13.1. PrometheusRule cho Watchdog

Nếu cluster dùng Prometheus Operator, quản lý rule bằng `PrometheusRule` thay vì sửa tay file trong Pod:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: monitoring-watchdog
  namespace: observability
  labels:
    release: observability-stack
    observability-owner: platform
spec:
  groups:
    - name: monitoring.watchdog
      interval: 30s
      rules:
        - alert: Watchdog
          expr: vector(1)
          labels:
            severity: none
            purpose: deadman
            monitor_cluster: production
          annotations:
            summary: "Watchdog heartbeat luôn firing"
~~~

**Thay nhãn `release` theo selector thực**, không đoán Helm release name. Kubernetes nhận PrometheusRule **không đủ** để Prometheus chọn/nạp. Phải kiểm tra:

1. Prometheus `ruleNamespaceSelector` chọn namespace của CR.
2. Prometheus `ruleSelector` chọn `metadata.labels` của CR.
3. Operator có RBAC/watch scope phù hợp.
4. Generated rule files được nạp và `/rules` thấy `Watchdog` health OK.
5. `/alerts` thấy Watchdog FIRING.
6. External receipt checker thấy heartbeat mới đến.

### 13.2. `ruleSelector` khác `ruleNamespaceSelector`

| Field của Prometheus CR | Chọn | Lưu ý |
| --- | --- | --- |
| `ruleSelector` | PrometheusRule objects theo `metadata.labels` | `null` không chọn object theo semantics Operator thông thường; `{}` chọn mọi object trong namespaces đã chọn |
| `ruleNamespaceSelector` | Kubernetes namespaces chứa PrometheusRules | `null` thường chỉ namespace của Prometheus CR; `{}` cho phép tất cả namespaces Operator quan sát |

Semantics cụ thể theo Prometheus Operator API reference/CRD đang dùng. Không thay cả hai selectors thành `{}` trên production chỉ vì Watchdog không xuất hiện — làm vậy có thể nạp mọi rule từ namespaces khác, gây false alerts và query load.

### 13.3. Watchdog khác external canary ở Kubernetes

Một exporter synthetic có thể chạy trong namespace sandbox với Service/ServiceMonitor được chọn:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: alert-path-canary
  namespace: observability-test
  labels:
    release: observability-stack
spec:
  namespaceSelector:
    matchNames:
      - observability-test
  selector:
    matchLabels:
      app: alert-path-canary
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
~~~

Phải có **Kubernetes Service** được selector `app=alert-path-canary` chọn và port **được đặt tên `metrics`** trỏ đúng exporter; đó không phải manifest triển khai đầy đủ. Ngoài ra, Prometheus `serviceMonitorNamespaceSelector` và `serviceMonitorSelector` phải chọn CR, còn exporter/Pod cần NetworkPolicy và RBAC phù hợp.

Nếu ServiceMonitor không được chọn, canary rule có thể vẫn được nạp nhưng metric `canary_dependency_ready` **rỗng**. Khi điều tra, xem `/targets`/`/service-discovery`, đừng chỉnh alert `for` trước.

### 13.4. Có thể gửi Watchdog từ mỗi shard/replica không?

Trong hệ thống multi-shard:

~~~text
shard0: replica a + replica b
shard1: replica a + replica b
~~~

cần quyết định:

- Theo dõi **mỗi replica** hay chỉ tình trạng logical shard?
- Có cần heartbeat từ **mỗi region**?
- Alertmanager/HA dedup có gộp cùng `alertname=Watchdog` không?
- External checker lấy số nhóm kỳ vọng từ đâu khi autoscaling/rebalance?

Nếu checker kỳ vọng hai regions nhưng chỉ nhận một Watchdog global, nó có thể báo healthy sai khi region còn lại mất hoàn toàn. Dùng labels identity `cluster`/`region`/`shard` nhất quán và độc lập với nhãn dễ thay đổi `pod_uid`.

### 13.5. Đừng để cùng một outage làm chết cả checker

Một Watchdog receiver Kubernetes trong cùng namespace/cluster hữu ích để thử delivery nhưng chưa bảo vệ mất cluster. Production external checker nên đặt ngoài fault domain đã phân tích; kiểm tra outage của DNS, network egress, IAM/secret rotation và Alertmanager.

### 13.6. kube-prometheus-stack và Watchdog mặc định

Một số installations `kube-prometheus-stack`/Prometheus Operator có sẵn alert Watchdog hoặc alert tương đương. Tuy nhiên:

- Không giả định chart version hiện tại luôn tạo Watchdog với đúng tên/labels/route.
- Xác minh rules đã được chọn và thực sự xuất hiện trên `/rules`.
- Xem Alertmanager config thực tế để biết Watchdog được route hay bị silence.
- Không tạo **hai** Watchdogs với same identity ngoài ý muốn.
- Khi nâng chart, so label contract và Watchdog routing.

Kể cả chart đã có Watchdog, vẫn cần external receipt checker/backup channel để biến nó thành cơ chế dead man's switch có ý nghĩa.

### 13.7. RBAC và NetworkPolicy cho đường thử

- Chỉ GitOps service account/monitoring owners được sửa `PrometheusRule` canary/watchdog.
- Người triển khai canary không được sửa Prometheus admin flags hay receiver production trái quyền.
- Receiver webhook chỉ cho Alertmanager nguồn gọi, **có AuthN/mTLS nếu dùng thật**.
- Egress tới external deadman endpoint được allowlist và audit.
- Người trực có quyền đọc APIs cần thiết nhưng không được lạm dụng mutation endpoints.
- Phân biệt `pods/portforward`/`pods/exec` với HTTP API query permissions.

Không dùng label `test_only=true` như authentication hoặc cách ngăn route; chỉ là metadata nếu không có policy enforce.

## 14. Alertmanager routing, HA và delivery semantics

### 14.1. Alertmanager không gửi một webhook cho mỗi lượt evaluation

Watchdog có thể được Prometheus đánh giá mỗi 30 giây. Alertmanager:

1. Nhận alerts từ Prometheus notifier.
2. Gộp theo labels/group key.
3. Áp silence/inhibition/mute/active time intervals.
4. Gửi notification sau `group_wait`.
5. Gửi cập nhật group theo `group_interval` khi có thay đổi.
6. Lặp notification khi còn firing theo `repeat_interval` và các điều kiện thời gian liên quan.

**Không suy “rule interval=30s thì mỗi 30s có một notification”.** Checker cần dựa vào **real receiver delivery interval** đã đo.

### 14.2. Một route Watchdog bị match sai

Ví dụ là **trích đoạn bên trong `route`**, tại field `route.routes` của Alertmanager; không phải tệp cấu hình đầy đủ:

~~~yaml
routes:
  - receiver: watchdog-external
    matchers:
      - alertname="Watchdog"
      - monitor_cluster="prod"
~~~

Nếu alert thực tế mang `monitor_cluster="production"`, route này **không match**. Nó có thể rơi vào default on-call, gây thông báo không mong muốn, trong khi external checker báo thiếu heartbeat.

Kiểm tra labels thực trên Alertmanager API/UI, dùng `amtool check-config` cho cú pháp và công cụ test routing theo version nếu hỗ trợ. **Syntax PASS không chứng minh route match đúng.**

### 14.3. HA dedup của Alertmanager khác dữ liệu TSDB

Hai Prometheus replicas cùng gửi alert có **cùng logical labels** đến Alertmanager HA cluster. Alertmanager deduplicate notifications theo identity/grouping; external labels/`alert_relabel_configs` phải tránh để labels không mong muốn (ví dụ `replica=a/b`) tạo hai alert identities độc lập.

Đồng thời:

- Không làm mất nhãn phân biệt **cluster/shard/region** nếu checker cần phát hiện từng vùng.
- Alertmanager HA không tự bảo đảm **metric query HA dedup** trong Grafana/global TSDB.
- Nếu một replica chết, checker theo logical cluster không báo **toàn pipeline DOWN** khi replica còn lại khỏe.
- Alertmanager cluster members cần phân bố fault domains và kiểm thử network partition.

### 14.4. Alertmanager HTTP 2xx không phải người trực ACK

Webhook HTTP 200 xác nhận receiver chấp nhận payload. Sau đó có thể còn queue, provider API, phân vai rotation, chờ ACK và escalation. **Webhook 2xx** chưa chứng minh human đã nhận/ACK. Nếu mục tiêu end-to-end là người trực, phải tracking provider/ACK và có backup notification channel.

### 14.5. Resolved notifications cũng có điều kiện

`send_resolved: true` cho phép gửi resolved notifications khi Alertmanager biết alert đã kết thúc theo cấu hình. Nếu Alertmanager chết, rule engine chưa gửi resolved hoặc alert bị expire/silenced, không thể bảo đảm receiver thấy resolved ngay. Khi cần, giám sát **firing delivery** và **resolution delivery** riêng.

### 14.6. Quyền tạo silence là quyền điều khiển cảnh báo

Một user có quyền Alertmanager API có thể silence Watchdog/critical alerts nếu không có kiểm soát:

- Audit user/silence matcher/start/end/owner/ticket.
- Chặn wildcard silences kéo dài và inhibition ảnh hưởng Watchdog không qua review.
- External checker không cùng maintenance/silence state của primary.
- Test canary routing sau thay đổi `alertmanager.yml`/AlertmanagerConfig.
- Chỉ cấp quyền mutation API cho identities được phép.

### 14.7. Retry, grouping và mẫu số của SLI

Receiver có thể nhận nhiều copies cùng logical alert vì retries. Đừng tính mỗi HTTP attempt là một successful drill; dùng **test ID/dedup identity**:

~~~text
Alert event logic:        CanaryProbeFailed test #42
HTTP attempts:            3 (2 failed, 1 accepted)
Successful deliveries:    1
Human acknowledgements:   0 hoặc 1
~~~

Ngược lại, webhook có thể chứa **nhiều alerts trong một group**. Định nghĩa success/failure theo drill ID, alert instance hoặc receipt đúng mức, không đồng nhất số HTTP requests với số cảnh báo.

## 15. Bảo mật và toàn vẹn của tuyến kiểm tra độc lập

### 15.1. Đừng cho ai cũng có thể làm giả “monitoring healthy”

Một external dead-man's-switch có thể bị vượt qua nếu người không tin cậy gửi được fake Watchdog:

~~~text
Untrusted actor → POST /heartbeat monitor_cluster=production
                → checker HEALTHY (sai)
~~~

Điều này đánh lừa tình trạng tuyến cảnh báo. Cần:

- TLS/mTLS hoặc signature HMAC dựa trên secret được quản lý.
- Xác thực **sender identity** và bind identity → monitor_id phía server.
- Timestamp, replay protection và rate limits theo threat model.
- Bảo vệ credentials/secret rotation, không log tokens.
- Audit valid/invalid receipts, phát hiện nguồn phát bất thường.
- Lưu bền vững timestamp heartbeat cuối và inventory expected monitors.

### 15.2. Webhook receiver không nên là API không xác thực

Một receiver công khai có thể bị gửi lượng payload lớn gây DoS, storage exhaustion hoặc làm sai heartbeat age. Đặt network allowlist, AuthN, schema validation, input size/rate limits và log redaction. Code Python demo trong lab **không** đáp ứng production security requirements.

### 15.3. Dữ liệu trong alert annotations

Alerts có thể chứa labels:

~~~text
cluster=prod-eu
namespace=payments
service=checkout
route=/orders/{id}
~~~

Đây có thể là metadata nội bộ nhạy cảm. Không đưa tokens/passwords, raw emails, customer IDs hoặc URLs có query secrets vào metric labels/alert annotations. Webhook receiver, logs và on-call provider sẽ lưu copies ngoài TSDB; áp retention và access policy tương ứng.

### 15.4. Tách quyền triển khai test và quyền gửi thông báo thật

| Principal | Quyền cần | Không nên cấp |
| --- | --- | --- |
| Synthetic tester | Toggle **canary sandbox** | Sửa alerts/receiver production |
| Prometheus process | Scrape canary, gửi alerts tới approved AM | Cluster-admin/TSDB admin |
| Alertmanager process | Gửi Watchdog tới external checker | Quyền ghi datastore ngoài nhu cầu |
| External checker | Nhận, ghi heartbeat; gọi backup notification provider | Query raw TSDB mọi teams nếu không cần |
| On-call viewer | Xem events/ACK theo trách nhiệm | Silence all alerts hoặc sửa secrets không kiểm soát |
| GitOps owner | Sửa rules/routes có review/rollback | Quyền rộng không audit |

Alert test có `severity=info` **không** chứng minh nó an toàn để gửi vào production Alertmanager; label matchers có thể bị đổi. Giữ test receivers và credentials riêng.

### 15.5. Availability của checker cũng phải được giám sát

Checker external cũng có thể chết. Tùy quy mô:

- Dùng external service có SLA và health checks từ nhà cung cấp khác.
- Đặt checker thứ hai hoặc monitor của checker ở vùng khác.
- Ghi missed-heartbeat states bền vững và báo dự phòng khi notification errors.
- Có dashboard status cho cả primary và checker.
- Định kỳ test **checker missing alarm → backup notification**.

Không tạo chuỗi kiểm tra vô hạn; xác định rõ **điểm kết thúc đáng tin** và rủi ro còn lại. Một hệ thống báo động độc lập vẫn có xác suất lỗi; cần đánh giá common-mode failures.

### 15.6. Audit và tiêu chí bảo toàn bằng chứng

Khi một diễn tập fail, thu thập:

~~~text
drill_id / monitor_id / cluster / rule_group
expected_start_utc / expected_deadline_utc
exporter_metric_time / last_scrape_time
rule_pending_at / rule_firing_at
prometheus_notifier_state
alertmanager_received_at / groupKey / route
webhook_accepted_at / provider_delivery_at
human_ack_at (nếu áp dụng)
observed_failure_stage / owner / ticket
~~~

Không lưu raw authorization header, email/phone riêng tư hoặc toàn bộ secret-laden payload trong logs chỉ để đối chiếu timestamps. Thời gian các hệ thống cần được đồng bộ/ước lượng clock skew; thứ tự sự kiện có thể khác nếu các đồng hồ lệch.

## 16. Phân biệt silence có chủ đích, mất dữ liệu và lỗi đường báo

### 16.1. Bốn trạng thái không thể gom thành “OK”

| Trạng thái | Tín hiệu | Ý nghĩa |
| --- | --- | --- |
| **HEALTHY** | Có fresh Watchdog receipts từ đúng nguồn và route | Đường heartbeat hoạt động theo contract |
| **MISSING** | Không có Watchdog mới quá deadline | Có thể primary path chết hoặc bị chặn |
| **UNKNOWN** | Checker không truy cập được receipt store/đồng hồ lỗi | Không có dữ liệu để kết luận; cần alarm dự phòng |
| **MAINTENANCE** | Change window có phê duyệt/thời hạn cụ thể | Đang chấp nhận rủi ro có giám sát, không phải tự nhiên HEALTHY |

**Không** tự chuyển UNKNOWN → HEALTHY. Nếu checker không hoạt động, đây là sự mất kiểm soát observability, không phải “không có cảnh báo nên khỏe”.

### 16.2. Các nguồn gây im lặng không do hạ tầng DOWN

Một Watchdog có thể mất receiver receipt khi:

- Route matchers sai.
- Silence/inhibition không chủ ý.
- Thời gian mutes không đúng timezone.
- Alertmanager config reload thất bại.
- Webhook credential hết hạn.
- Provider rate limit/HTTP 429.
- Receiver trả HTTP 2xx nhưng không ghi bền receipt.
- External checker hiểu `repeat_interval` sai.
- Identity labels bị đổi do chart upgrade.
- Logic dedup gộp nhầm regions/shards.

Do đó khi checker báo MISSING, **đừng chỉ restart Prometheus**; phải chẩn đoán từ điểm receipt ngược qua từng khâu.

### 16.3. Đừng dùng `up==0` cho mục tiêu không còn trong discovery

~~~promql
up{job="alertmanager"} == 0
~~~

chỉ thấy các targets còn xuất hiện trong scrape pool. Một ServiceMonitor bị gỡ có thể làm `up` series không còn, không tạo `up=0` mới. Dùng external expected inventory/blackbox monitoring và `absent_over_time` khi hợp lý, nhưng nhớ **rule engine tự chết thì absent rule cũng không chạy**.

### 16.4. Mute theo change window phải có giám sát riêng

Một đơn vị có thể cần bảo trì cluster cả giờ. Trong khoảng đó Watchdog gửi tới checker có thể gián đoạn dự kiến. Maintenance mode cần:

- Owner và lý do cụ thể.
- Start/end tuyệt đối, TTL không vô hạn.
- Phạm vi monitor IDs bị ảnh hưởng, không wildcard toàn tổ chức.
- Một tuyến ngoài được giữ hoạt động.
- Cơ chế “maintenance đã hết mà chưa có heartbeat” **cảnh báo ngay**.
- Audit, review và kiểm tra khôi phục sau bảo trì.

Nếu maintenance mode của checker được lưu trong **cùng cluster sắp bảo trì**, thay đổi state có thể bị mất; lưu ở hệ độc lập phù hợp.

### 16.5. Sửa lỗi bằng cách tăng threshold có thể che outage

Nếu Watchdog nhận trễ vì Alertmanager queue tăng, việc nâng deadline từ 5 phút lên 1 giờ có thể làm false alarms ít đi nhưng **làm giảm khả năng phát hiện**. Trước khi tăng:

1. Đo distribution intervals giữa các receipts.
2. Tìm nguyên nhân queue/grouping/retries/network.
3. Cân bằng false-positive và time-to-detect SLO.
4. Kiểm tra on-call coverage và backup route.
5. Thử lại trên sandbox sau thay đổi.

Hệ thống “không báo sai” nhờ luôn chờ quá lâu không đồng nghĩa đáng tin cậy.

## 17. Troubleshooting: đi ngược từ thiếu thông báo về nguồn tín hiệu

### 17.1. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Phép kiểm đầu tiên |
| --- | --- | --- |
| Prometheus `/rules` không có Watchdog | Rule files/PrometheusRule không selected | Runtime rule config, selectors, Operator logs |
| Watchdog trên `/rules` nhưng health Error | PromQL/rule group runtime error | `/api/v1/rules` health/lastError |
| Watchdog loaded nhưng không FIRING | Alert expression/label/engine khác dự kiến | Query `vector(1)`, `/api/v1/alerts` |
| Watchdog FIRING, Alertmanager không có | Notifier, service discovery/network/TLS | Prometheus notifier self-metrics/logs |
| AM có Watchdog, receiver không có | Route/silence/inhibition/mute | Alertmanager matchers/silences/routes |
| AM gửi webhook 4xx/5xx | Receiver AuthN, schema, availability | Receiver and Alertmanager logs |
| AM gửi webhook 2xx, checker vẫn MISSING | Receiver không persist hoặc identity map sai | `received_at`/monitor_id/last_seen store |
| Checker không kết nối được receipt endpoint | DNS/TLS/network/receiver down | Independent probe và backup route |
| Checker HEALTHY dù Prometheus chết | Fake/stale replay, khác source Watchdog | Sender identity, fresh timestamp, monitor_id |
| Checker báo sai mỗi phút | `repeat_interval` dài hơn timeout | Actual receipt cadence và jitter |
| Watchdog bị gửi tới default pager | Route matcher/labels drift | Alert payload vs route order |
| Một replica mất, checker báo full outage | Checker đòi per-replica thay logical availability | Identity contract/dedup expectations |
| Một shard mất nhưng Watchdog chung vẫn khỏe | Thiếu per-shard inventory | Expected monitors theo shard |
| Synthetic gauge chuyển 0 nhưng alert không có | Metric name/job/label mismatch | Raw metric query và `/targets` |
| Canary chỉ PENDING, chưa FIRING | `for` chưa đủ hoặc condition flaps | Group interval, alert activeAt |
| Canary FIRING nhưng không có webhook | Notifier/AM route/delivery | AM API và receiver events |
| Synthetic exporter DOWN, canary value alert không firing | Missing series khác value=0 | `up==0` và no-data alerts |
| Exporter biến mất khỏi discovery | Không còn `up` target | SD inventory và absence |
| Alertmanager restarted, receipt mất lịch sử | Receiver volatile state | Receiver durable store/boot timestamp |
| Test báo fail nhưng Grafana xanh | Dashboard chỉ hiển thị components, không end-to-end | Test ID/receipt/ACK evidence |
| Webhook receiver nhận cả firing và resolved | `send_resolved: true` | Lọc event status đúng |
| Cùng alert được nhận nhiều lần | Retry/HA grouping/`repeat_interval` | Fingerprint/groupKey/dedup |
| Test pass trên AM API injection, canary scrape fail | Test bỏ qua Prometheus | Chạy synthetic exporter-based test |
| On-call không ACK dù webhook 200 | Provider/rotation/notification delivery lỗi | Provider accepted/delivered/ACK evidence |
| Self-metrics báo không lỗi, checker báo MISSING | Silent failure downstream | External receipt path, provider |
| Metadata/PII lọt vào webhook log | Raw labels/annotations chưa review | Schema/label policy, log retention |
| Alert disappeared after chart upgrade | Rules/route selector/labels đổi | Helm render vs runtime rules/config |
| Alertmanager API bị open public | Network/AuthN thiếu | Endpoint inventory/ACL |

### 17.2. Kịch bản A — Watchdog không xuất hiện ở Prometheus

**Quan sát:** `/rules` không có group/alert Watchdog.

Điều tra:

1. Rule file/PrometheusRule object có ở source of truth không?
2. Nếu dùng Operator, `ruleSelector`/`ruleNamespaceSelector` có match không?
3. Operator reject Event hoặc parse error có xuất hiện không?
4. Prometheus runtime config/reload logs có lỗi không?
5. Người kiểm tra có đang mở **đúng Prometheus instance/shard** không?

Không sửa Alertmanager receiver khi Watchdog còn chưa được nạp vào rule engine.

### 17.3. Kịch bản B — Watchdog FIRING nhưng Alertmanager không nhận

**Quan sát:** Prometheus `ALERTS{alertname="Watchdog",alertstate="firing"}` có series; Alertmanager không thấy.

Kiểm tra:

~~~text
Prometheus → alerting.alertmanagers service discovery
           → notifier queue/errors/dropped
           → network/DNS/TLS/auth
           → Alertmanager API receiver availability
~~~

Nếu Prometheus không có Alertmanager targets được discover, cấu hình alerting sẽ không gửi. Nếu có nhưng gửi lỗi, xem logs/self-metrics và network policy. Một query `up{job="alertmanager"}` không chứng minh notifier đã gửi thành công: job scrape và notifier connection là **hai đường khác nhau**.

### 17.4. Kịch bản C — AM có alert nhưng external checker không nhận

Kiểm tra:

1. Alertmanager alert state: active/silenced/inhibited?
2. Matching routes: labels `alertname`/`cluster`/`monitor_cluster`/`shard` có đúng?
3. Grouping và thời điểm `group_wait`/`group_interval`/`repeat_interval`?
4. Receiver URL/TLS/credentials có thay đổi hoặc hết hạn?
5. AM HTTP request response/notification failures?
6. Webhook server có nhận, ghi bền và ACK đúng response không?
7. Checker có đang xem đúng monitor ID và time range không?
8. Checker có clock skew hoặc expected interval sai không?

Nếu receiver có firing event mới mà checker vẫn MISSING, lỗi có thể ở state mapping/clock/checker, không phải Alertmanager. Đừng restart cả Prometheus stack không có bằng chứng.

### 17.5. Kịch bản D — Alertmanager route ra sai người trực

**Quan sát:** Watchdog được gửi tới pager production và gây noise mỗi vài phút.

Chẩn đoán:

- Route Watchdog matcher không khớp labels thực.
- Route order/default receiver không ưu tiên watchdog.
- Các receiver configs không cập nhật cùng chart upgrade.
- `continue`/grouping behavior ở nested routes đã làm một alert đi nhiều tuyến.

Khắc phục trong cấu hình có GitOps review, validate routing với sample alert và canary receiver **trước** khi deploy production. Một alert luôn-firing có thể làm hàng trăm notifications nếu repeat interval quá ngắn, nên route phải được xác minh chắc.

### 17.6. Kịch bản E — Synthetic alert không firing dù exporter lỗi

Nếu application probe chuyển `canary_dependency_ready=0` nhưng alert không hiện:

~~~promql
canary_dependency_ready{job="canary-signal",domain="sandbox"}
~~~

Nếu vector rỗng → kiểm tra metric name, exporter, target discovery, label filters. Nếu value **1** → toggle chưa hiệu lực, hoặc đang query process khác. Nếu value **0** → xem expression, group health và `for`. Nếu exporter hẳn DOWN, gauge metric có thể stale/rỗng, dùng `up==0` và separate no-data detector.

### 17.7. Kịch bản F — Checker báo healthy quá lâu sau khi mất primary

Đây là **false negative nguy hiểm**. Kiểm tra:

- Receiver còn lưu một timestamp mới do Watchdog từ một **cluster khác**?
- Alertmanager HA gửi từ replica còn hoạt động, nhưng checker đang đánh giá full-cluster loss sai?
- Có malicious sender/replay heartbeat?
- External checker cập nhật `last_seen` từ event `resolved` hay status không phải firing?
- Age được tính theo wall clocks lệch, hoặc state tự reset lúc reboot?
- Checker đọc một stale cache thay vì event receipt mới?

Sửa bằng source-authenticated identity, per-monitor IDs, use receipt timestamp có tính toàn vẹn, kiểm tra `status=firing` và expiry logic minh bạch.

### 17.8. Kịch bản G — Receiver HTTP 200 nhưng provider không gửi

Webhook server có thể đã chấp nhận payload để đặt vào queue. Nếu queue bị kẹt, không tới provider. Phân biệt **ingress acceptance** với **delivery**:

~~~text
Alertmanager delivery success
   → webhook receipt accepted
   → internal queue processed
   → provider API accepted
   → message delivered / ACK
~~~

Đặt metrics/alerts tại mỗi bước theo SLO. Nếu cần ACK, lấy từ provider API/incident state, không cố suy từ Prometheus `ALERTS`.

### 17.9. Kịch bản H — Mất cả stack mà không báo độc lập

**Quan sát:** Prometheus và Alertmanager cùng DOWN; không có notification mới. Nếu external checker cũng ở cùng cluster/zone, nó cũng chết.

Đây là **lỗi thiết kế failure-domain independence**. Khắc phục không phải thêm một rule `absent` vào cùng Prometheus; phải chuyển checker/backup notify qua một môi trường chịu được failure đó, có monitoring và thông tin on-call ngoài cluster.

## 18. Runbook triển khai và diễn tập định kỳ

### 18.1. Mười hai bước trước khi bật cơ chế deadman ở production

1. **Xác định rủi ro:** Những failures nào phải được phát hiện khi cả primary alerting stack DOWN?
2. **Định nghĩa scope:** Kỳ vọng heartbeat theo cluster, region, shard, replica hay logical monitoring service?
3. **Chọn độc lập:** External checker và backup provider tránh các common-mode failures quan trọng.
4. **Chọn dữ liệu:** Watchdog always-firing + synthetic exporter/canary + source coverage checks.
5. **Chọn cadence:** Rule interval, AM repeat interval, threshold absence, jitter allowance theo RTO.
6. **Thiết kế routing:** Watchdog external-only, test alerts sandbox-only, business alerts theo team.
7. **Bảo vệ receiver:** AuthN/mTLS, identity mapping, replay/rate/size controls, durable state.
8. **Validate syntax:** promtool rules, amtool config, Prometheus Operator selectors, sample routing.
9. **Canary trên sandbox:** Không gửi pager; đi qua scrape→rule→AM→receiver và verify resolved.
10. **Negative tests:** Stop Prometheus/Alertmanager/receiver, silence route, mất network/HA replica.
11. **Canary production có kiểm soát:** Tần suất thấp, người trực opt-in, phê duyệt và rollback.
12. **Nghiệm thu:** Timestamps/SLI/ACK evidence, alert ownership, runbook và audit/rotation.

### 18.2. Diễn tập hàng kỳ

Một lịch trình minh họa, không phải bắt buộc cho mọi tổ chức:

| Chu kỳ đề xuất | Phép kiểm | Ghi bằng chứng |
| --- | --- | --- |
| Liên tục | External checker đo Watchdog age | Last-seen/absence state |
| Hằng ngày | Synthetic receipt canary mức test-only trên đường được phép | Start→firing→receipt latency |
| Hằng tuần | Kiểm tra alert routes, silences và người nhận | Routing diff/silence review |
| Hằng tháng | Diễn tập ACK với on-call theo lịch | Provider accepted, ACK latency |
| Sau mọi thay đổi lớn | Test route/labels/secret/HA failover | Regression evidence |
| Theo quý | Staging chaos drill: mất một replica hoặc cả primary stack | Backup channel delivered |

Tần suất phải cân đối noise, chi phí và rủi ro. Một test luôn-FIRING ngoài ý muốn ở production có thể gây fatigue; bảo vệ change và hướng dẫn rollback.

### 18.3. Đánh dấu start/end của mỗi drill

Một hồ sơ:

~~~yaml
drill_id: alertpath-2026-001
monitor_id: production-region-a
scenario: synthetic-exporter-failure
expected_stage: webhook-receipt
deadline_seconds: 180
started_at_utc: "2026-12-01T10:00:00Z"
test_receiver_only: true
owner: platform-oncall
status: planned
~~~

Đây là **mẫu record**, không phải kết quả chạy thực. Với `test_receiver_only: true`, điểm kết thúc `webhook-receipt` là phù hợp. Nếu yêu cầu `human-ack`, phải chuyển sang diễn tập có người trực được ủy quyền và đánh giá quyền gửi thông báo thật trước khi triển khai. Lỗi định nghĩa điểm kết thúc có thể làm báo cáo SLO sai ngay cả khi pipeline hoạt động.

### 18.4. Quy trình khi deadman alarm kích hoạt

Người trực hoặc hệ thống backup phải:

1. Xác nhận alarm đến từ external checker đáng tin, monitor ID đúng.
2. Kiểm tra có maintenance window hợp lệ không, nhưng **không tự dismiss** vì có ticket.
3. Thử kiểm tra Prometheus/Alertmanager endpoints từ **ngoài failure domain**.
4. Kiểm tra provider/receiver state, DNS/TLS/network/secret và Watchdog routing.
5. Xem trạng thái HA replicas/shards, expected coverage.
6. Nếu primary stack DOWN, dùng kênh backup để duy trì incident communications.
7. Khôi phục từ cấu hình GitOps/backup theo runbook, không sửa TSDB live.
8. Xác nhận new Watchdog firing receipt và synthetic canary delivery.
9. Xác minh alerting business rules/routes còn đúng, tránh chỉ phục hồi Watchdog.
10. Lập postmortem: failure root cause, detection delay, false negatives, người nhận và hành động phòng ngừa.

### 18.5. Rollback an toàn khi test làm nhiễu cảnh báo

Nếu synthetic alert bị route tới pager thật:

- Dừng **synthetic trigger** trong sandbox, không tắt Prometheus production.
- Báo owner/incident commander, ghi timestamp và alert labels.
- Khôi phục route theo GitOps/approval, không thêm silence wildcard kéo dài.
- Kiểm tra Watchdog external route không bị thay/disable cùng đợt.
- Xác minh business alerts thực vẫn được chuyển tới receiver đúng.
- Ghi regression test cho cấu hình route gây lỗi.

Không sửa production AM route bằng tay ngoài quy trình có thẩm quyền, vì việc gỡ một rule có thể vô tình ngừng toàn bộ cảnh báo critical.

### 18.6. Tiêu chí đóng ticket “đường cảnh báo đã hoạt động”

Một yêu cầu có thể được đóng sau khi:

- Rule/metrics và receiver identities được xác định.
- Watchdog thực sự tới external receipt checker với age hợp lệ.
- Canary synthetic đi qua scrape→rule→AM→webhook và có event ID/latency.
- Negative test Primary DOWN tạo MISSING ở checker và backup provider có delivery.
- Alerts không bị route sai sang on-call production ngoài chính sách.
- Không có lỗi HA double-notification, false healthy khi một shard mất.
- Có nguồn expected events độc lập, time synchronization và audit đủ.
- Có người owner, thresholds/runbook, change/rollback và lịch kiểm tra kế tiếp.

Nếu chỉ thấy dashboard xanh, `kubectl get pods` Ready hoặc `/alerts` FIRING mà thiếu receiver evidence, **chưa đạt** yêu cầu end-to-end.

## 19. Checklist nghiệm thu đường cảnh báo đầu cuối

### 19.1. Trust boundary và independence

- [ ] Đã liệt kê primary failure domains: node/cluster/region/network/DNS/IAM/secrets/provider.
- [ ] External checker đặt ngoài ít nhất những failure domains cần được bảo vệ.
- [ ] Backup notification channel không phụ thuộc primary Alertmanager.
- [ ] Có kênh nhận thông báo backup và on-call ownership rõ.
- [ ] Có monitor/check trạng thái của external checker, không coi checker lúc nào cũng sẵn sàng.
- [ ] Heartbeat sender được xác thực; không thể gửi fake production Watchdog từ bất kỳ client nào.
- [ ] Kiểm tra replay/identity mapping và monitor inventory.
- [ ] Có durable last-seen state và audit; không dựa vào logs volatile ở Pod.
- [ ] Bảo vệ Secrets/TLS, rotation không gây hỏng toàn bộ heartbeat.
- [ ] Ghi nhận những common-mode risks còn lại thay vì tuyên bố “độc lập tuyệt đối”.

### 19.2. Scrape/Prometheus/rules

- [ ] Synthetic exporter test-only có metrics đúng schema; không ảnh hưởng ứng dụng thật.
- [ ] Prometheus scrape canary target và `up=1`; label filters khớp.
- [ ] Có alert riêng khi exporter DOWN và khi series hoàn toàn mất nếu cần.
- [ ] Watchdog rule được nạp trên đúng Prometheus/shard/region.
- [ ] Alert Watchdog always-firing khi rule manager hoạt động.
- [ ] `PrometheusRule` selectors/namespace selectors, Operator reconciliation và rule health đã được xác minh.
- [ ] Rule evaluation interval/`for`/`keep_firing_for` đã được tính vào detection latency.
- [ ] Có expected target/rule inventory ngoài những series hiện có.
- [ ] Có cảnh báo rule evaluation failures, notifier errors/queue/dropped theo metrics runtime.
- [ ] Có cơ chế ngoài phát hiện khi **chính Prometheus** không còn chạy.

### 19.3. Alertmanager/receivers

- [ ] Prometheus thực sự discover/connect Alertmanager endpoints.
- [ ] AM có Watchdog/CANARY firing alerts theo đúng labels/identity.
- [ ] Watchdog route riêng tới external deadman receiver.
- [ ] Synthetic test alerts **không** vào production pager ngoài phê duyệt.
- [ ] Alertmanager `group_wait`, `group_interval`, `repeat_interval` và external absence threshold khớp nhịp đo được.
- [ ] Silence/inhibition/mute windows không vô hiệu hóa Watchdog ngoài policy.
- [ ] Webhook receiver có TLS/AuthN, size/rate limits và durable receipt state.
- [ ] Có test webhook HTTP errors/retries, expired credentials và network timeout.
- [ ] Alertmanager HA/Prometheus HA không tạo duplicate notifications ngoài hợp đồng.
- [ ] Receiver receipt có timestamps và monitor/drill IDs đủ để correlate.
- [ ] Có phân biệt HTTP 2xx, provider delivery và người trực ACK.

### 19.4. SLI và kiểm thử thực tế

- [ ] Định nghĩa **expected drills** từ nguồn có độc lập/audit, không lấy từ notifications đã nhận.
- [ ] Định nghĩa rõ success stage theo severity và deadline.
- [ ] Có bảng delay giữa trigger/scrape/firing/AM/receiver/provider/ACK.
- [ ] Tính tỷ lệ success đúng mẫu số, không bỏ vô hình failed drills.
- [ ] Có phân biệt HEALTHY/MISSING/UNKNOWN/MAINTENANCE.
- [ ] Có positive test canary firing và resolved trên sandbox.
- [ ] Có negative test dừng Prometheus, Alertmanager và receiver trong môi trường được duyệt.
- [ ] Có thử một HA replica mất và cả logical monitoring service mất.
- [ ] Có test stale/replayed/fake heartbeat và các nhãn drift theo version.
- [ ] Có phép kiểm từ external checker qua backup notification tới on-call.
- [ ] Không gọi kết quả test sandbox webhook là “human acknowledged”.
- [ ] Có kiểm tra coverage per shard/region và no-data không bị xem là healthy.

### 19.5. Vận hành và thay đổi

- [ ] Rules/routes/test configs được quản lý bằng GitOps hoặc change control.
- [ ] CI kiểm tra rule syntax và Alertmanager configuration, đồng thời có routing/semantic tests.
- [ ] Không mở Admin/Lifecycle API chỉ để chạy canary.
- [ ] Không gửi PII/secrets trong labels/annotations/webhook logs.
- [ ] Maintenance windows có owner, TTL, audit và auto-expire/restore.
- [ ] On-call có runbook hồi phục từ mất primary stack mà không phụ thuộc chính nó.
- [ ] Sau nâng Prometheus/Alertmanager/Operator, canary regression tests PASS.
- [ ] Tần suất drill phù hợp noise budget và không tạo pager fatigue.
- [ ] Có kế hoạch rollback và thử alert delivery sau rollback.
- [ ] Có lịch rà soát provider/quota/secret/domain dependencies.

## 20. Câu hỏi và bài tập tự kiểm tra

### 20.1. Sáu mươi câu hỏi kiểm tra hiểu đúng pipeline

1. Vì sao `up{job="prometheus"}==1` không chứng minh người trực đã nhận alerts?
2. Liệt kê thứ tự các chặng từ application metric đến human ACK.
3. Prometheus rule FIRING có bảo đảm Alertmanager đã nhận alert không?
4. Alertmanager thấy alert có bảo đảm webhook/email đã giao thành công không?
5. HTTP 200 từ webhook có bảo đảm human ACK không?
6. “Đường báo độc lập” khác “chạy thêm một Pod checker cùng namespace” thế nào?
7. Một checker trong cùng Kubernetes cluster có bảo vệ outage toàn cluster không?
8. Nếu checker dùng cùng Alertmanager primary để gửi alarm, vấn đề gì xuất hiện?
9. Vì sao external checker cần backup notification provider khác nếu muốn chịu được provider outage?
10. Phân biệt health probe, synthetic canary và dead-man's-switch.
11. `Watchdog` với `expr: vector(1)` có kiểm tra exporter scrape không?
12. Vì sao Watchdog phải được gửi tới external receipt service?
13. `for: 0m` khác `for: 2m` ở alert state thế nào?
14. `keep_firing_for` có thể ảnh hưởng phép đo resolved latency không?
15. Nếu scrape interval=15s và eval interval=30s, alert `for=2m` có đến người trực đúng 2 phút không?
16. Những thành phần nào cộng thêm trễ sau khi rule FIRING?
17. `group_wait` và `repeat_interval` điều khiển điều gì?
18. Vì sao rule đánh giá mỗi 30s không có nghĩa receiver nhận webhook mỗi 30s?
19. Nếu AM repeat Watchdog mỗi 5m mà checker timeout 45s, sai ở đâu?
20. Một threshold 15m với heartbeat lặp 5m bảo đảm phát hiện outage trong 5m không?
21. `severity=none` có tự ngăn Watchdog gửi vào pager production không?
22. Silence Watchdog có thể gây external checker báo gì?
23. `ALERTS{alertname="Watchdog",alertstate="firing"}` có tự báo sự cố khi Prometheus chết không?
24. `absent_over_time(up{job="app"}[10m])` có chạy khi rule engine đã chết không?
25. `up==0` có phát hiện target biến mất hẳn khỏi discovery không?
26. Synthetic metric đổi từ 1 sang 0 kiểm tra thêm chặng nào so với Watchdog?
27. Nếu synthetic exporter ngừng xuất metric, `metric==0` có trả một alert instance không?
28. Dùng `POST /api/v2/alerts` kiểm tra được những gì và bỏ qua những gì?
29. Trong lab, `canary_dependency_ready` ban đầu có giá trị gì?
30. Trong lab, toggle broken trả về state nào và điều kiện PromQL nào trở thành true?
31. Trong lab, canary cần đủ thời gian `for` bao lâu?
32. Trong lab, Alertmanager gửi notification đến endpoint nào?
33. Trong lab, Watchdog notification có nhịp lặp minh họa bao nhiêu?
34. Khi dừng `signal`, `up{job="canary-signal"}` thành gì?
35. Khi dừng `prometheus`, điều gì xảy ra với khả năng đánh giá Watchdog?
36. Khi dừng `alertmanager`, Watchdog trên Prometheus có thể còn FIRING không?
37. Khi dừng `receiver`, script receipt checker trả trạng thái gì?
38. Vì sao script checker demo chưa phải độc lập theo fault domain?
39. Khi receiver restart mất RAM event history, có kết luận Watchdog chưa từng gửi không?
40. Một resolved event có nên cập nhật `last_valid_watchdog_at` không?
41. Vì sao cần monitor ID riêng cho từng cluster/region/shard?
42. Nếu checker nhận Watchdog từ một replica A còn sống, có đủ chứng minh replica B còn hoạt động không?
43. HA dedup Alertmanager khác HA dedup metric series thế nào?
44. `sum without(replica)` có dedup values của hai replica không?
45. Một Watchdog bị gửi duplicate bởi Alertmanager retry nên được tính mấy successful logical drills?
46. Có thể một webhook HTTP request chứa nhiều alert instances không?
47. Trong KPI 720 drills, 711 successes trong 2 phút, tỷ lệ success bao nhiêu?
48. Với mục tiêu 99% trên 720 drills, số failed drills nguyên tối đa là bao nhiêu?
49. Nếu chỉ đếm 711 successful notifications làm mẫu số, báo cáo thiếu gì?
50. Một số self-metrics Prometheus liên quan notifier có thể cho biết những vấn đề nào?
51. Vì sao Prometheus notifier errors bằng 0 không đủ chứng minh provider giao tin?
52. Một Alertmanager silence có cần log owner/end-time/audit không?
53. Nếu chart upgrade đổi `monitor_cluster=prod` thành `production` nhưng route vẫn match `prod`, hậu quả?
54. Vì sao webhook heartbeat receiver cần AuthN và chống replay?
55. Có thể dùng alert labels chứa tokens/emails để trace người nhận không?
56. Watchdog checker `UNKNOWN` vì receipt endpoint down có nên coi là HEALTHY không?
57. Maintenance mode có thể giữ vô hạn không?
58. Trên Prometheus Operator, hai selectors nào quyết định PrometheusRule được nạp?
59. Một negative test tốt cho việc mất **toàn bộ** primary alerting stack là gì?
60. Nêu tiêu chí tối thiểu trước khi đóng ticket “đã kiểm thử cảnh báo đầu cuối”.

### 20.2. Đáp án và giải thích ngắn

- **1–5.** (1) `up` chỉ nói một scrape target reachable. (2) Exporter → scrape → TSDB → rule → notifier → AM → route → receiver → provider → human/ACK. (3) Không. (4) Không. (5) Không.
- **6–10.** (6) Độc lập phải tách common-mode failures, không chỉ process. (7) Không nếu checker cũng chết. (8) Alarm cũng không gửi khi primary AM DOWN. (9) Để outage provider A không chặn backup. (10) Component liveness vs synthetic E2E path vs absence detection.
- **11–15.** (11) Không; expr không dùng scraped metrics. (12) Để phát hiện khi đường chính im lặng. (13) 0m firing ngay khi eval condition, 2m đòi condition kéo dài. (14) Có thể giữ firing sau recovery. (15) Không; còn scrape/eval/group/transport delays.
- **16–20.** (16) Notifier, AM grouping/queues, receiver/provider/ACK. (17) Delay đầu của group và repeat notification cadence. (18) AM không gửi mỗi eval; grouping/repeat policies. (19) Checker đặt timeout ngắn hơn nhịp dự kiến. (20) Không, có thể tới 15m cộng backup notification latency.
- **21–25.** (21) Không, phải route đúng. (22) MISSING sau deadline. (23) Không, rule engine chết không eval. (24) Không. (25) Không nếu không còn target `up` series.
- **26–30.** (26) Exporter/scrape/TSDB/PromQL rule. (27) Không nếu vector rỗng, cần no-data check. (28) Test AM→route→receiver, bỏ qua scrape/rule/notifier. (29) 1. (30) Healthy=false, gauge 0 và selector `==0` có vector element.
- **31–35.** (31) 15s theo YAML lab, cộng cadence delay. (32) `http://receiver:8082/webhook`. (33) `repeat_interval: 1m`. (34) `up=0` sau scrape. (35) Không còn rule evaluations/fresh Watchdog from process.
- **36–40.** (36) Có, notifier không giao được. (37) UNKNOWN/exit 3 do không đọc events. (38) Cùng host Docker, cùng nguồn điện/network. (39) Không; volatile events bị mất. (40) Không, chỉ tính Watchdog FIRING hợp lệ.
- **41–45.** (41) Để xác định expected monitors/coverage và tránh một nguồn che mất nguồn khác. (42) Không, chỉ logical availability có thể còn. (43) Dedup notification identity khác dedup TSDB samples/query. (44) Không. (45) Một logical delivery/drill, các attempts không tăng mẫu số.
- **46–50.** (46) Có, webhook grouping. (47) \(711/720=98{,}75\%\). (48) 7. (49) Bỏ failed/missing expected drills, thiên lệch success rate. (50) AM discovered, dropped/errors, queue capacity.
- **51–55.** (51) Đường provider/human có thể hỏng sau notifier. (52) Có. (53) Route không match, checker MISSING và có thể page nhầm default receiver. (54) Tránh giả/stale heartbeat che outage. (55) Không, alert annotations/logs có thể được chuyển tới hệ ngoài.
- **56–60.** (56) Không, phải alarm qua backup/unknown handling. (57) Không, cần TTL/owner/audit. (58) `ruleSelector` và `ruleNamespaceSelector`. (59) Dừng primary stack trong sandbox rồi xác minh independent checker thực sự báo qua provider B. (60) Có receipt/ACK theo stage, negative tests, monitor IDs, latency/SLI, no unexpected pages, audit/rollback/owner.

### 20.3. Bài tập 1 — Thiết kế Watchdog cho ba regions

Hệ thống có `region=ap-southeast`, `region=eu-central`, `region=us-east`; mỗi region chạy Prometheus HA pair và Alertmanager HA. Một external checker đặt ngoài ba regions. Hãy thiết kế:

1. Contract `monitor_id` và nguồn expected heartbeat.
2. Quyết định logical region vs per-replica Watchdog.
3. Cấu hình grouping/dedup để một replica chết không gây alarm toàn region.
4. Cơ chế phát hiện một region chết hoàn toàn và backup notification provider.
5. Tests cho region loss, route mismatch, fake heartbeat, label drift và clock skew.

**Tiêu chí đạt:** mất một region phải bị phát hiện dù các regions khác còn gửi Watchdog; một replica chết không bị coi như mất cả region nếu HA vẫn đúng.

### 20.4. Bài tập 2 — Tính deadline end-to-end

Giả sử một team đặt scrape interval 15s, evaluation interval 30s, `for=90s`, Alertmanager `group_wait=30s`, provider p95=20s. Hãy lập **ngân sách thời gian gần đúng**, ghi chỗ cần đo thực nghiệm, phân biệt điểm trigger trước scrape và thời gian người trực ACK. Nếu mục tiêu là human-ACK trong 3 phút, cần đổi gì ở thiết kế/route/on-call workflow?

**Tiêu chí đạt:** không hứa một upper bound chỉ từ cộng lý thuyết; nhận ra 90s `for` + các waits có thể chiếm phần lớn 180s và ACK nằm ngoài con số provider accepted.

### 20.5. Bài tập 3 — Điều tra false healthy

External checker hiển thị `HEALTHY` trong khi toàn production Kubernetes cluster chết. Điều tra:

- Có Watchdog từ một cluster khác cùng `monitor_id` không?
- Có người gửi fake heartbeat hoặc replay không?
- Receiver có chấp nhận resolved event để cập nhật last_seen không?
- Có clock skew/TTL/duplicate issue không?
- Checker có lưu expected monitor per shard/region không?
- Có kiểm tra process độc lập và route backup thật không?

**Tiêu chí đạt:** bằng chứng xác thực nguồn/timestamp, per-monitor state chính xác và một diễn tập mất toàn bộ primary mà checker phát cảnh báo qua đường backup.

## 21. Tài liệu chính thức và tổng kết

### 21.1. Tài liệu tham khảo

Đối chiếu **đúng phiên bản Prometheus, Alertmanager, Prometheus Operator và Helm chart** đang triển khai; tên self-metrics và fields có thể thay đổi, không suy cấu hình ví dụ là chuẩn chung cho mọi installation:

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `alert`, `expr`, `for`, `keep_firing_for`, labels, annotations và alert lifecycle.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — rule groups, evaluation interval/order, rule validation.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `alerting.alertmanagers`, scrape configs, external labels, durations, TLS/auth và relabeling.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, lookback/staleness, vector semantics.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `absent_over_time`, `rate` và điều kiện no-data.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — comparisons, vector matching, `bool` và aggregation.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/rules`, `/api/v1/alerts` và query results.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — `promtool check rules`, config/rule tests.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — API trust, query/data exposure, admin/lifecycle, webhook surfaces.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/) — grouping, deduplication, routing, silences, inhibitions và HA.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/) — `route`, `receivers`, `webhook_configs`, `group_wait`, `group_interval`, `repeat_interval`, `send_resolved`.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/) — `PrometheusRule`, `Prometheus.spec.ruleSelector` và `ruleNamespaceSelector`.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/) — rejected resources, Operator reconciliation và rules không được load.
- [Prometheus Community — kube-prometheus-stack Helm chart](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack) — các default rules, values, labels và receivers theo chart version.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ingress/egress trust boundaries, CNI enforcement.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — ai được đọc/sửa CRDs, Secrets và Pod subresources.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — xây tiêu chí alert theo SLO và đánh đổi detection latency/false alerts.
- [Google SRE Workbook — Monitoring](https://sre.google/workbook/monitoring/) — nguyên tắc xây hệ thống monitoring đáng tin cậy và đo đường quan sát.

### 21.2. Một trang ghi nhớ cho người trực

| Muốn biết | Phép kiểm cần |
| --- | --- |
| Prometheus server có sống? | External health/scrape probe, không chỉ self query |
| Metric canary có được scrape? | `up`, source metric và freshness |
| Rule đã load/eval? | `/api/v1/rules`, group health |
| Điều kiện đã firing? | `/api/v1/alerts` hoặc `ALERTS{alertstate="firing"}` |
| AM có biết alert? | Alertmanager `/api/v2/alerts` |
| Đúng route/receiver? | Alert labels + route config + silences/inhibition |
| Webhook có thực nhận? | Receiver receipt ID/timestamp |
| Người trực có được gọi? | Provider delivery và ACK evidence |
| Khi primary chết có ai báo? | External Watchdog absence checker + backup channel |
| Mất một shard có được nhận diện? | Monitor inventory theo shard/region và coverage |
| Nhiều retry có làm KPI sai? | Dedup theo logical drill/alert identity |
| Có tạo pager noise trong test? | Test-only receiver, canary sandbox, approval |

### 21.3. Những kết luận không được rút ra vội

- “`up=1` nên Alertmanager chắc khỏe” — **sai**: scrape của một target và notifier/delivery là các đường khác nhau.
- “Watchdog FIRING nên on-call nhận tin” — **sai**: có thể bị silence, route sai, receiver lỗi.
- “Webhook trả 200 nên người trực ACK” — **sai**: còn provider/queue/thiết bị/ACK.
- “Dùng thêm `absent` rule nên Prometheus tự báo khi chính nó DOWN” — **sai**: rule engine cũng dừng.
- “Một external checker Pod trong cluster đã độc lập” — **sai** nếu cùng cluster outage giết cả hai.
- “`group_wait=0s` nghĩa gửi liên tục mỗi evaluation” — **sai**: repeat/grouping và retries điều khiển thông báo.
- “Một Watchdog global là đủ giám sát mọi shard” — **sai** nếu còn source/region bị che mất.
- “Alertmanager HA dedup cũng dedup metric TSDB” — **sai**: hai công việc khác nhau.
- “Đã test API gửi alert thẳng tới AM là full end-to-end” — **sai**: đã bỏ qua scrape/rules/notifier.
- “Không có notification có nghĩa mọi thứ khỏe” — **sai** nếu chính tuyến báo đã im lặng.

**Kết luận:** Đường cảnh báo Prometheus chỉ thật sự đáng tin khi được **kiểm chứng bằng một tín hiệu đi qua đúng chuỗi thực tế**: exporter/synthetic signal → scrape → PromQL rule → PENDING/FIRING → Prometheus notifier → Alertmanager grouping/routing → receiver → provider → người trực/ACK theo định nghĩa. **Watchdog luôn FIRING** giúp kiểm tra khả năng phát heartbeat từ rule manager qua Alertmanager, nhưng phải được một **external dead-man's-switch** giám sát **ngoài miền lỗi chung** và có **backup notification path** để báo khi primary im lặng. Một synthetic scrape-based canary bổ sung kiểm thử đoạn exporter/scrape, còn health/self-metrics cung cấp thông tin khoanh vùng. Đo các stage bằng timestamps/test IDs, đặt ngưỡng theo thực tế `repeat_interval` và latency, tính SLI trên **mọi diễn tập kỳ vọng** thay vì chỉ những alert đã đến, bảo vệ nguồn heartbeat khỏi giả mạo, và diễn tập cắt từng mắt xích trong sandbox. **Không có thông báo không đồng nghĩa không có sự cố; chỉ một tuyến báo được kiểm tra độc lập mới giảm được điểm mù nguy hiểm ấy.**
