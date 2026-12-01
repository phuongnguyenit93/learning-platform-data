# Lập sơ đồ phụ thuộc của thu thập, đánh giá, định tuyến và gửi

Một cảnh báo chỉ có ích khi toàn bộ đường đi từ tín hiệu ban đầu tới người nhận hoạt động đúng. Ứng dụng có thể phát metric nhưng collector không scrape được; dữ liệu có thể đã vào time-series database nhưng query engine timeout; rule có thể chuyển sang firing nhưng Alertmanager không nhận được; notification có thể được tạo nhưng receiver dùng credential hết hạn; nhà cung cấp có thể chấp nhận request nhưng người trực không nhận được page. Nếu chỉ theo dõi sức khỏe của ứng dụng, đội vận hành sẽ không biết chính hệ thống cảnh báo đã mất khả năng quan sát hoặc chuyển tin.

Trong **DEVOPS_ALERTING_STRATEGY**, cần xem alert pipeline là một dịch vụ production có dependency, failure domain, owner, SLI và runbook riêng. Sơ đồ phụ thuộc phải thể hiện nguồn tín hiệu, thu thập, ingest/lưu trữ, truy vấn, đánh giá rule, quản lý trạng thái, định tuyến, gửi qua provider và xác nhận của người nhận. Bài này hướng dẫn cách vẽ data path và control path, ghi rõ hợp đồng giữa các thành phần, tìm điểm lỗi đơn, thiết kế giám sát độc lập và kiểm thử từng chặng lẫn toàn hành trình.

## 1. Phạm vi của alert pipeline

Alert pipeline là chuỗi thành phần và cấu hình biến dữ liệu quan sát thành thông báo có thể hành động. Một triển khai phổ biến có các lớp:

1. **Signal producers:** ứng dụng, service, exporter, agent, cloud provider, log shipper, synthetic probe.
2. **Collection:** Prometheus scrape, OpenTelemetry Collector, log/metric agent, event subscription hoặc webhook receiver.
3. **Ingestion and storage:** remote write, metrics/logs/traces backend, queue hoặc event bus.
4. **Query and evaluation:** data source, query engine, recording rule, alert rule evaluator và scheduler.
5. **Alert state management:** trạng thái pending/firing/resolved, fingerprint, labels, annotations và deduplication.
6. **Routing and noise control:** route tree, receiver selection, grouping, inhibition, silence, mute timing và escalation policy.
7. **Notification delivery:** notifier, integration adapter, queue, retry worker, email/chat/push/SMS/paging provider hoặc webhook.
8. **Human/system response:** thiết bị hoặc endpoint nhận, người trực acknowledge, incident system cập nhật và hành động theo runbook.

Ranh giới chính xác tùy kiến trúc. Ví dụ Prometheus có thể scrape, lưu dữ liệu và đánh giá rule trong cùng một process; Grafana có thể query data source và đánh giá rule trong Unified Alerting; Alertmanager có thể nhận alert từ nhiều Prometheus và xử lý grouping/routing. Sơ đồ cần phản ánh hệ thống đang chạy thực tế, không ép mọi nền tảng vào cùng một sản phẩm.

## 2. Sơ đồ tổng thể từ tín hiệu tới người nhận

Sơ đồ dưới đây mô tả một mô hình tham khảo có thể điều chỉnh theo Prometheus, Grafana, Alertmanager, Loki, cloud event bus và nền tảng on-call:

```mermaid
flowchart LR
    subgraph Sources["Nguồn tín hiệu"]
      A[Application metrics]
      B[Logs and events]
      C[Exporters / agents]
      D[Cloud and synthetic events]
    end
    subgraph Collect["Thu thập và ingest"]
      E[Scrape / OTel Collector / receivers]
      F[Queue / remote write / event bus]
    end
    subgraph Store["Lưu trữ và truy vấn"]
      G[Metrics / logs / event stores]
      H[Query engine / data sources]
    end
    subgraph Eval["Đánh giá và trạng thái"]
      I[Rule scheduler and evaluator]
      J[Alert state and fingerprint]
    end
    subgraph Route["Định tuyến và giảm nhiễu"]
      K[Alertmanager / Grafana policies]
      L[Grouping / inhibition / silence]
      M[Receiver selection / escalation]
    end
    subgraph Deliver["Gửi và tiếp nhận"]
      N[Notifier / delivery queue]
      O[Email / chat / push / SMS / webhook]
      P[On-call device / incident system]
      Q[ACK and responder action]
    end
    A --> E
    B --> E
    C --> E
    D --> F
    E --> F
    F --> G
    G --> H
    H --> I
    I --> J
    J --> K
    K --> L
    L --> M
    M --> N
    N --> O
    O --> P
    P --> Q
```

Sơ đồ này là data path logic. Trong thực tế, một số bước có thể gộp, lặp lại hoặc chạy phân tán; cần ghi rõ nơi có queue, nơi có retry và nơi trạng thái được lưu bền vững.

## 3. Phân biệt data path và control path

Hai luồng phụ thuộc cần được vẽ riêng:

- **Data path** mang dữ liệu và alert state: sample, log record, cloud event, query result, firing/resolved notification.
- **Control path** quyết định cách data path hoạt động: scrape configuration, rule definitions, data source credentials, routing tree, receiver secrets, silence policy, deployment, service discovery và permission.

Một control plane có thể lỗi trong khi data path hiện tại vẫn tiếp tục chạy với cấu hình cũ. Ví dụ API quản trị Grafana hoặc hệ thống provisioning không truy cập được nhưng evaluator và Alertmanager vẫn đang gửi notification. Ngược lại, một thay đổi routing được áp dụng sai có thể làm toàn bộ alert đi nhầm receiver dù metrics và evaluation vẫn khỏe.

Vì vậy, sơ đồ cần chỉ ra cả:

1. Nơi cấu hình được lưu và quản lý nguồn chuẩn (Git, config store, UI hoặc API).
2. Cách cấu hình được validate, deploy, reload và rollback.
3. Thành phần nào nhận cấu hình và thời điểm cấu hình có hiệu lực.
4. Danh tính/credential dùng giữa các thành phần.
5. Cơ chế phát hiện cấu hình sai hoặc cấu hình cũ.

Không nên gộp “Grafana hoạt động” thành một trạng thái duy nhất. Grafana UI, datasource query, alert evaluator, notification policy và contact point có thể có dependency và failure mode khác nhau.

## 4. Lập danh sách thành phần và ranh giới sở hữu

Trước khi vẽ mũi tên, lập inventory các thành phần thực sự nằm trên đường đi:

| Lớp | Thành phần ví dụ | Câu hỏi về ownership |
|---|---|---|
| Producer | Application instrumentation, exporter, cloud event source | Team nào chịu trách nhiệm metric/event đúng và đủ? |
| Collector | Prometheus, OTel Collector, Fluent Bit, Alloy, webhook receiver | Ai vận hành scrape, buffer, pipeline và credential? |
| Transport | Remote write, Kafka/Pub/Sub, internal queue | Ai chịu trách nhiệm backlog, durability và delivery giữa các dịch vụ? |
| Storage | Prometheus TSDB, Mimir, Loki, cloud monitoring backend | Ai quản lý retention, availability, capacity và tenant scope? |
| Query | PromQL/LogQL engine, datasource proxy | Ai xử lý latency, timeout, query cost và permission? |
| Evaluator | Prometheus rule manager, Grafana alert evaluator | Ai quản lý interval, rule load, scheduler và evaluation error? |
| Alert state/router | Alertmanager, Grafana notification policies | Ai sở hữu labels, routes, grouping, inhibition và silence? |
| Delivery adapter | Webhook integration, email gateway, chat bot, paging connector | Ai quản lý API, quota, retry, credential và fallback? |
| Destination | On-call platform, incident system, device, team channel | Ai đảm bảo có người nhận, ACK và escalation? |

Mỗi thành phần nên có tên ổn định, environment, region/zone, owner team, criticality, service ID, endpoint, dependency upstream/downstream và runbook. Nếu không có owner, cần route việc xác định ownership tới đội platform/observability thay vì để một node “unknown” trong sơ đồ.

## 5. Mô tả dependency bằng hợp đồng giữa hai thành phần

Một mũi tên chỉ có ý nghĩa khi biết điều gì được truyền, bằng cách nào và điều kiện thành công là gì. Với mỗi dependency edge, ghi:

- **Producer và consumer:** thành phần nào gửi, thành phần nào nhận.
- **Protocol/interface:** scrape HTTP, remote write, OTLP, Kafka, API, webhook, SMTP, provider SDK...
- **Payload:** metric sample, log batch, event, alert object, notification request.
- **Identity:** mTLS certificate, workload identity, API token, service account hoặc IAM role.
- **Network path:** DNS, proxy, firewall, private link, endpoint và region.
- **Timeout/retry:** deadline, retry policy, backoff, idempotency key và giới hạn số lần.
- **Success contract:** HTTP response, queue acknowledgment, persisted write, provider acceptance, delivery receipt hoặc human ACK.
- **Capacity:** throughput, concurrency, payload size, quota và queue limit.
- **Failure behavior:** drop, buffer, retry, dead-letter, fail-open hay fail-closed.
- **Owner/monitoring:** team chịu trách nhiệm, health metric, alert và runbook.

Ví dụ: “Prometheus remote write → metrics backend” cần nêu endpoint, TLS/auth, queue capacity, retry/backoff, WAL behavior, rejected samples, ingestion latency và metric xác nhận. “Notifier → paging provider” cần nêu API credential, rate limit, timeout, retry, dedupe key, provider acceptance và cách xác nhận người trực ACK.

## 6. Xác định dependency bắt buộc và dependency tùy chọn

Không phải mọi thành phần đều có cùng mức độ quan trọng đối với việc phát cảnh báo:

- **Hard dependency:** nếu mất, một chức năng thiết yếu của alert pipeline không thể tiếp tục. Ví dụ evaluator không thể đọc datasource, hoặc notifier không có route nào tới người nhận.
- **Degraded dependency:** chức năng vẫn hoạt động nhưng chậm, thiếu dữ liệu hoặc giảm độ tin cậy. Ví dụ remote write lag tăng nhưng scrape và local evaluation vẫn chạy.
- **Optional/enrichment dependency:** mất thành phần này không ngăn gửi cảnh báo cốt lõi, nhưng làm giảm ngữ cảnh. Ví dụ enrichment service thêm owner/team vào annotation.
- **Fallback dependency:** thành phần dự phòng được dùng khi đường chính lỗi. Fallback chỉ hữu ích nếu độc lập đủ mức và được kiểm thử.

Phân loại theo chức năng cụ thể. DNS có thể là hard dependency cho một webhook receiver nhưng không ảnh hưởng đường gửi SMS trực tiếp khác. Một dashboard UI có thể là optional cho việc gửi page nếu evaluator và notifier vẫn hoạt động.

## 7. Phụ thuộc của khâu thu thập

Thu thập có thể dùng pull, push hoặc event subscription:

| Mô hình | Luồng | Dependency cần ghi |
|---|---|---|
| Pull/scrape | Prometheus gọi exporter endpoint | Service discovery, DNS, network, TLS, auth, scrape interval, timeout |
| Push/remote write | Agent/Prometheus gửi sample tới backend | WAL/buffer, network, endpoint, credential, queue, retry và quota |
| OTLP | App/agent gửi telemetry tới OTel Collector | SDK, receiver, processor, exporter, memory limiter, queue và downstream exporter |
| Log shipping | Shipper đọc file/stdout và gửi log | File access, parser, buffer, backpressure, event timestamp và log backend |
| Cloud events | Provider gửi event qua bus/webhook | Subscription, IAM, event filter, delivery retry, DLQ và consumer |
| Synthetic probe | Probe agent gọi endpoint từ vị trí kiểm tra | Probe location, DNS, network egress, credentials và result ingestion |

Các lỗi thường gặp gồm target discovery biến mất, certificate scrape hết hạn, exporter không phản hồi, collector đầy buffer, remote-write rejected sample, log parser drop record hoặc event subscription bị disable. Cần giám sát cả target/collector health và freshness của dữ liệu tới backend.

Một metric `up` bằng 1 chỉ cho biết scrape thành công với target được Prometheus biết tới. Nó không phát hiện target đã biến mất khỏi service discovery nếu không có inventory/expected target check riêng. Tương tự, collector process đang chạy không chứng minh mọi batch đều được chuyển tới storage.

## 8. Phụ thuộc của ingest và storage

Sau thu thập, dữ liệu phải tới nơi query engine có thể đọc được. Sơ đồ cần cho thấy:

- Buffer/WAL hoặc queue trước khi ghi.
- Remote write receiver và cơ chế acknowledgment.
- Distributor/ingester hoặc ingestion service nếu backend phân tán.
- Replication/quorum hoặc durability model.
- Object storage/block storage, cache và index service.
- Retention, compaction, downsampling và query availability.
- Tenant routing và giới hạn quota.

Các failure mode quan trọng:

- Ingestion backlog tăng khiến rule đánh giá dữ liệu cũ.
- Samples/logs bị reject do out-of-order, invalid labels, quota hoặc payload.
- Storage không ghi bền vững hoặc replica không đủ.
- Query frontend khỏe nhưng backend store bị chậm.
- Retention hoặc compaction làm query lịch sử timeout.
- Tenant quota hoặc cardinality limit làm mất một phần telemetry.

Đo ingestion lag, accepted/rejected samples, queue age, write errors, store availability và freshness theo service/tenant. Cần phân biệt dữ liệu chưa tới, dữ liệu bị từ chối và dữ liệu đã lưu nhưng query không đọc được.

## 9. Phụ thuộc của query và đánh giá rule

Rule evaluator thường phụ thuộc vào:

1. Query API/data source endpoint.
2. Data source credential và quyền đọc.
3. Query engine capacity, cache, index và storage.
4. Scheduler và worker/concurrency.
5. Rule definition, recording rule và config reload.
6. Clock/time synchronization và evaluation interval.
7. Rule state storage nếu state cần bền vững hoặc chia sẻ giữa replicas.

Một query thành công nhưng đọc dữ liệu stale vẫn có thể tạo quyết định sai. Một query timeout có thể làm rule chuyển Error/No Data theo cấu hình, không nhất thiết chuyển Firing. Vì vậy, sơ đồ cần ghi cả nguồn dữ liệu và semantics của lỗi/no-data.

Đối với recording rule, vẽ dependency giữa rule upstream và alert rule downstream. Nếu recording rule ngừng cập nhật, alert query downstream có thể đọc giá trị cũ hoặc không có series. Các rule phụ thuộc nhau cần owner và thứ tự đánh giá rõ ràng.

## 10. Phụ thuộc của quản lý trạng thái alert

Khi điều kiện thỏa, evaluator tạo hoặc cập nhật alert instance. Các thuộc tính ảnh hưởng tới bước sau:

- Fingerprint/identity để nhận biết alert instance qua các lần đánh giá.
- Labels dùng để phân loại, group và route.
- Annotations chứa summary, description, runbook/dashboard link.
- State transition: pending, firing, resolved hoặc error/no-data theo engine.
- `startsAt`, `endsAt`, `generatorURL` và các timestamp liên quan.
- External labels, tenant, cluster hoặc replica identity.

Nếu label thay đổi liên tục, fingerprint có thể thay đổi và tạo alert mới lặp lại. Nếu service/team label thiếu, route có thể rơi vào default receiver. Nếu alert identity không ổn định giữa replicas, HA dedup có thể không hoạt động như mong đợi.

Hãy xác định nơi state được giữ, nơi dedup diễn ra và cách replica đồng bộ. Với Prometheus HA, Alertmanager thường cần external labels ổn định và cấu hình dedup phù hợp; chi tiết phải khớp mô hình triển khai thực tế.

## 11. Phụ thuộc của định tuyến và giảm nhiễu

Routing thường phụ thuộc vào:

- Labels như `service`, `team`, `severity`, `urgency`, `environment`, `region`.
- Route tree hoặc notification policy và thứ tự matcher.
- Default receiver khi không match route cụ thể.
- Grouping labels và group timing.
- Inhibition rules và điều kiện source/target.
- Silence/mute timing, expiry và owner.
- Escalation policy và on-call schedule nếu nền tảng hỗ trợ.
- Receiver configuration và credential.

Một route có thể hợp lệ về cú pháp nhưng sai về logic: matcher không bao giờ khớp, alert rơi vào default receiver, route con không tiếp tục, group label quá rộng hoặc inhibition chặn alert độc lập. Cần kiểm thử routing bằng alert mẫu cho từng severity/service/region và xác minh receiver cuối cùng.

Silence hoặc inhibition có thể làm notification không được gửi dù alert đang firing. Vì vậy, điều tra “không nhận được page” phải kiểm tra alert state, route match, group wait, inhibition, silence và notification log, không chỉ query rule.

## 12. Phụ thuộc của notification delivery

Đường gửi có thể gồm nhiều thành phần:

```text
Alertmanager / Grafana notifier
  -> contact point / integration adapter
  -> internal delivery queue
  -> DNS / network / proxy / TLS
  -> provider API or SMTP relay
  -> provider processing and recipient endpoint
  -> device/app/email/chat client
  -> on-call acknowledgement
```

Mỗi bước có một mức xác nhận khác nhau:

| Bằng chứng | Chứng minh điều gì | Không chứng minh điều gì |
|---|---|---|
| Notification được tạo | Router đã quyết định gửi | Request đã rời notifier |
| HTTP 2xx/provider accepted | Provider nhận request theo API contract | Thiết bị đã nhận hoặc con người đã đọc |
| Message ID/queue ack | Provider/queue ghi nhận message | Người trực đã nhận trách nhiệm |
| Delivery receipt | Kênh cung cấp bằng chứng tới endpoint theo semantics của nó | Người nhận đã hiểu hoặc acknowledge incident |
| Human ACK | Một người đã nhận trách nhiệm theo on-call workflow | Sự cố đã được xử lý hoặc dịch vụ đã phục hồi |

Các dependency gồm API quota, provider rate limit, sender credential, TLS certificate, email relay, chat bot permission, phone carrier, push gateway, device connectivity, on-call schedule và escalation integration. Cần ghi rõ kênh chính, fallback và cách nhận biết fallback thực sự độc lập.

## 13. Vẽ dependency graph có hướng và gắn loại cạnh

Mỗi node là một thành phần hoặc dịch vụ; mỗi edge là một dependency có hướng. Dùng quy ước trực quan:

- **Data edge:** truyền metric/log/event/alert/notification.
- **Control edge:** truyền cấu hình, identity, secret hoặc routing policy.
- **Hard edge:** mất dependency làm chức năng thiết yếu ngừng hoạt động.
- **Soft edge:** mất dependency làm suy giảm nhưng còn đường khác.
- **Fallback edge:** đường dự phòng chỉ được dùng khi điều kiện kích hoạt thỏa.

Ví dụ đơn giản:

```mermaid
flowchart TB
    subgraph Primary["Đường chính"]
      S[Service metrics] --> C[Collector]
      C --> T[Metrics store]
      T --> Q[Query engine]
      Q --> R[Rule evaluator]
      R --> A[Alert router]
      A --> N[Notifier]
      N --> P[Primary paging provider]
      P --> H[On-call responder]
    end
    subgraph Fallback["Đường dự phòng"]
      N -. retry/fallback .-> W[Independent webhook or SMS gateway]
      W --> X[Secondary on-call destination]
    end
    I[Config and identity control plane] -. config .-> C
    I -. config .-> R
    I -. policy/credentials .-> A
    I -. credentials .-> N
```

Sơ đồ ví dụ không khẳng định fallback đang tồn tại. Nếu primary và fallback cùng phụ thuộc một DNS resolver, một identity provider, một cloud region hoặc cùng một API quota, chúng có thể cùng thất bại. Ghi dependency chung bên cạnh graph để tránh coi hai mũi tên là hai đường độc lập.

## 14. Tìm điểm lỗi đơn và dependency dùng chung

Một điểm lỗi đơn (single point of failure) là thành phần hoặc dependency mà khi hỏng sẽ làm mất một chức năng thiết yếu mà không có phương án thay thế đáp ứng mục tiêu. Các điểm thường bị bỏ sót:

- Một collector duy nhất nhận toàn bộ telemetry.
- Một remote-write endpoint hoặc một region storage.
- Một query frontend hoặc credential dùng chung đã hết hạn.
- Một evaluator không có capacity hoặc replica dự phòng.
- Một Alertmanager không có HA hoặc peer network bị chia cắt.
- Một default route sai khiến tất cả alert đi vào mailbox không giám sát.
- Một webhook receiver không có queue/buffer và mất message khi restart.
- Một provider duy nhất cho mọi kênh notification.
- Một on-call schedule không có secondary hoặc người dự phòng.
- Một DNS, identity hoặc secret manager dùng chung cho cả primary và fallback.

Hãy làm failure-domain review theo node, zone, region, account, network, provider và identity. “Có hai replica” không đồng nghĩa HA nếu cả hai cùng nằm trên một node, một zone hoặc cùng phụ thuộc một control plane.

## 15. Xác định ownership và escalation cho từng node

Mỗi node trên sơ đồ nên có:

| Thuộc tính | Ví dụ |
|---|---|
| Component ID | `metrics-collector-prod-a` |
| Function | Thu thập metric từ service production |
| Owner team | Observability Platform |
| On-call | Primary/secondary hoặc queue chịu trách nhiệm |
| Criticality | Critical, high, normal hoặc informational |
| SLO/SLI | Scrape success, ingestion freshness, evaluation latency |
| Dependencies | DNS, service discovery, workload identity, remote store |
| Runbook | Hướng dẫn phục hồi cụ thể |
| Fallback | Collector/region/receiver dự phòng nếu có |
| Last reviewed | Ngày rà soát sơ đồ và người phê duyệt |

Khi một node lỗi, người nhận đầu tiên phải biết ai sở hữu node và ai sở hữu service bị ảnh hưởng. Nếu một dependency dùng chung do platform team quản lý, route cần gọi platform owner và service owner liên quan theo mức tác động.

## 16. Gắn tín hiệu giám sát cho từng cạnh

Đừng chỉ monitor process/container của từng node. Cần đo hợp đồng giữa hai node:

| Edge | SLI gợi ý | Câu hỏi |
|---|---|---|
| App → collector | Scrape success, scrape duration, target freshness | Collector có lấy được dữ liệu mới không? |
| Collector → backend | Accepted/rejected samples, queue age, remote-write latency | Dữ liệu có được ingest đầy đủ và đúng hạn không? |
| Backend → query engine | Query success, p95 latency, timeout, stale result | Rule có đọc được dữ liệu cần thiết không? |
| Query engine → evaluator | Evaluation success, duration, missed iteration | Rule có được đánh giá đúng chu kỳ không? |
| Evaluator → router | Alert propagation latency, accepted alert count | State firing/resolved có tới router không? |
| Router → notifier | Notification attempt, queue depth, route match | Alert có được chọn đúng receiver và đưa vào gửi không? |
| Notifier → provider | API success, 429/5xx, timeout, retry count | Provider có nhận request theo contract không? |
| Provider → destination | Delivery receipt, bounce, device/app status | Message có tới endpoint không? |
| Destination → responder | ACK latency, unacknowledged page count | Có người nhận trách nhiệm đúng hạn không? |

Các metric name cụ thể phụ thuộc nền tảng. Hãy dùng metric nội bộ đã được xác minh từ phiên bản đang chạy và ghi rõ đơn vị, label, mẫu số, cửa sổ tính cùng điều kiện thiếu dữ liệu.

## 17. Giám sát alert pipeline bằng một đường độc lập

Nếu mọi cảnh báo về alert pipeline đều phụ thuộc chính pipeline đó, hệ thống có thể không báo được khi nó hỏng. Cần một watchdog độc lập đủ mức:

- Synthetic probe từ bên ngoài kiểm tra endpoint/receiver quan trọng.
- Heartbeat hoặc canary alert định kỳ đi qua pipeline như alert thật.
- Watchdog ở hệ thống khác kiểm tra heartbeat và cảnh báo nếu mất.
- Kênh fallback độc lập với provider/region/credential chính.
- Kiểm tra người nhận test/ACK theo lịch đã định nghĩa.

Độc lập phải được đánh giá theo failure domain. Một heartbeat được gửi qua cùng collector, evaluator, router và provider không phát hiện được lỗi chung của các thành phần đó. Watchdog nên nằm ngoài ít nhất một phần lớn dependency chain và có owner/runbook riêng.

## 18. Phân biệt sức khỏe node với sức khỏe đường đi

Một process `Running` hoặc HTTP health endpoint trả 200 chỉ chứng minh một phần chức năng. Ví dụ:

- Collector đang chạy nhưng remote-write queue đầy.
- Query engine phản hồi `/health` nhưng query dữ liệu production timeout.
- Evaluator process healthy nhưng rule group quan trọng không được load.
- Alertmanager endpoint reachable nhưng route mặc định trỏ sai receiver.
- Webhook endpoint trả 200 nhưng downstream provider request bị bỏ vào dead-letter queue.
- Provider accepted request nhưng thiết bị không có mạng.

Vì vậy, mỗi node cần component health check và mỗi edge quan trọng cần transaction/flow check. Component check trả lời “dịch vụ còn sống không”; flow check trả lời “chức năng đầu-cuối có hoàn thành không”.

## 19. Ví dụ điều tra: alert không tới người trực

Giả sử checkout error ratio vượt SLO nhưng primary on-call không nhận page:

1. **Nguồn:** kiểm tra app metric có được phát và scrape mới không.
2. **Ingest:** xác minh sample đã tới backend, không bị reject hoặc trễ.
3. **Query:** chạy lại expression và xác nhận series/labels đúng service, environment, region.
4. **Evaluation:** kiểm tra rule firing, last evaluation time, error/no-data và evaluation duration.
5. **State propagation:** xác nhận alert instance cùng fingerprint/labels đã tới Alertmanager hoặc Grafana alerting state.
6. **Routing:** kiểm tra matcher, route order, default receiver, group wait, inhibition và silence.
7. **Notifier:** xác nhận notification attempt, queue, retry và integration response.
8. **Provider:** kiểm tra HTTP status, message ID, quota, credential và provider status.
9. **Destination:** xác minh push/email/chat có tới endpoint và người trực có thể truy cập.
10. **ACK:** kiểm tra on-call schedule, primary/secondary, acknowledge event và escalation.

Mỗi bước cần bằng chứng timestamped. Không nhảy thẳng tới kết luận “provider lỗi” chỉ vì người trực không thấy page; notification có thể chưa từng rời evaluator/router.

## 20. Ma trận failure mode và hành động

| Thành phần/cạnh | Failure mode | Tác động | Tín hiệu phát hiện | Hành động đầu tiên |
|---|---|---|---|---|
| Producer | Instrumentation mất hoặc metric sai | Không có tín hiệu hoặc SLI sai | Missing series, expected target mismatch | Kiểm tra app/exporter và deployment |
| Collector | Scrape fail/queue full | Dữ liệu thiếu hoặc trễ | Scrape errors, queue age, dropped records | Kiểm tra discovery, network, buffer và capacity |
| Ingest | Remote write rejected/lag | Evaluator đọc dữ liệu stale | Rejected samples, ingest latency | Kiểm tra quota, payload, receiver và WAL |
| Storage | Backend unavailable/partial outage | Query không có dữ liệu hoặc timeout | Store health, read/write errors | Xác định shard/tenant/region và failover policy |
| Query | Timeout/cardinality explosion | Rule không đánh giá được đúng hạn | Query errors/duration | Giảm query scope, kiểm tra cardinality và storage |
| Evaluator | Scheduler lag/missed rule | Alert firing chậm hoặc không cập nhật | Last evaluation age, missed iterations | Ưu tiên rule critical, kiểm tra worker capacity |
| Alert state | Fingerprint/labels thay đổi | Duplicate hoặc mất liên kết alert | Alert churn, state transition bất thường | Chuẩn hóa labels/external labels |
| Router | Route sai/inhibition quá rộng | Page sai người hoặc bị chặn | Route test, silence/inhibit state | Kiểm tra matcher, default route và policy |
| Notifier | Queue backlog/credential lỗi | Notification trễ hoặc thất bại | Queue depth, retry, auth/HTTP errors | Khôi phục credential/receiver, kích hoạt fallback |
| Provider | Rate limit/outage | Không gửi được tới kênh | 429/5xx/timeout, provider status | Backoff, quota policy và alternate channel |
| Destination | Thiết bị/client offline | Không nhận được message | Delivery receipt/bounce/device state | Dùng kênh dự phòng, page secondary |
| On-call | Roster thiếu/no ACK | Không có người tiếp nhận | Unacknowledged page, schedule gap | Escalate tới secondary/manager theo policy |

## 21. Đặt thứ tự ưu tiên khi nhiều dependency cùng lỗi

Khi nhiều thành phần cùng degraded, không nhất thiết sửa từ node đầu tiên trong graph. Ưu tiên theo:

1. Alert nào đang mất khả năng phát hiện hoặc gửi page critical?
2. Failure domain nào ảnh hưởng nhiều service/region nhất?
3. Thành phần nào là dependency chung của nhiều chặng?
4. Có đường fallback nào còn hoạt động và có thể dùng an toàn không?
5. Hành động nào khôi phục observability nhanh nhất mà không gây rủi ro dữ liệu?
6. Có thể tạm chuyển sang canary/heartbeat độc lập để duy trì kiểm tra không?

Ví dụ, storage remote-write lỗi nhưng local Prometheus vẫn có dữ liệu và Alertmanager vẫn nhận alert từ rule local. Nếu rule critical đang chạy ở local Prometheus, có thể giữ tạm đường đó trong khi sửa remote store. Nếu toàn bộ evaluator phụ thuộc remote store bị lỗi, cần chuyển sang phương án dự phòng đã kiểm thử hoặc thông báo qua watchdog độc lập.

## 22. Quản lý thay đổi và cập nhật dependency map

Sơ đồ sẽ nhanh chóng lỗi thời nếu không gắn với change process. Các thay đổi cần cập nhật map:

- Thêm/xóa collector, exporter, data source hoặc storage backend.
- Chuyển region, cluster, network route hoặc DNS endpoint.
- Thay đổi rule evaluator, Alertmanager topology hoặc Grafana notification policy.
- Đổi provider, contact point, webhook URL, API credential hoặc on-call platform.
- Thay đổi quota, rate limit, timeout, retry hoặc queue capacity.
- Thay đổi ownership, roster, escalation hoặc fallback channel.
- Thêm dependency dùng chung hoặc chuyển từ local sang global service.

Đưa dependency map vào repository hoặc CMDB có owner; review thay đổi cùng với code/config. Với sơ đồ được tạo từ inventory tự động, vẫn cần người sở hữu xác nhận các cạnh logic, fallback và failure domain vì discovery chỉ nhìn thấy kết nối, không hiểu đầy đủ hợp đồng vận hành.

## 23. Quy trình xây dựng sơ đồ phụ thuộc

Một quy trình có thể áp dụng cho từng service:

1. Chọn phạm vi: service, environment, region và các loại alert cần bảo vệ.
2. Xác định nguồn signal và mục tiêu cuối cùng: người trực, incident system hoặc automation.
3. Liệt kê mọi node trong data path và control path.
4. Vẽ edge có hướng và ghi protocol, payload, identity, timeout, retry và success contract.
5. Đánh dấu hard/soft/optional/fallback dependency.
6. Ghi owner, criticality, SLI, runbook và escalation cho từng node.
7. Đánh dấu failure domain chung: node, zone, region, account, DNS, identity, provider.
8. Tìm SPOF và kiểm tra tính độc lập thực tế của đường dự phòng.
9. Thêm component health check, edge flow check và watchdog độc lập.
10. Diễn tập lỗi từng chặng và một số lỗi kết hợp; xác nhận alert được phát qua đường còn sống.
11. Lưu sơ đồ, phiên bản, ngày review và người phê duyệt.
12. Cập nhật map khi có thay đổi topology, credential, routing hoặc ownership.

## 24. Kiểm thử dependency map và alert pipeline

Các bài kiểm thử nên chứng minh sơ đồ phản ánh hệ thống thật:

1. **Producer down:** dừng exporter thử nghiệm; xác nhận missing-target/collection alert xuất hiện.
2. **Collector buffer full:** tạo backpressure trong môi trường thử; xác nhận queue age/drop metric và fallback behavior.
3. **Remote-write failure:** làm backend từ chối request; xác nhận retry, WAL/queue và ingest freshness được theo dõi.
4. **Storage/query failure:** làm query timeout; xác nhận evaluator error/no-data được phân biệt.
5. **Rule group missing:** disable hoặc không load một group thử; xác nhận inventory/last-evaluation alert phát hiện.
6. **Evaluator overload:** tăng query cost trong staging; xác nhận duration và missed iteration được cảnh báo.
7. **Router misconfiguration:** đưa alert thử không match route; xác nhận default receiver và route test phát hiện sai.
8. **Inhibition/silence:** tạo source/target alert; xác nhận chỉ alert đúng phạm vi bị inhibit và silence có expiry.
9. **Notifier credential failure:** revoke credential test; xác nhận auth failure, retry và fallback.
10. **Provider rate limit:** mô phỏng 429; xác nhận backoff/Retry-After và queue không tăng vô hạn.
11. **Provider outage:** làm endpoint test timeout; xác nhận alternate channel độc lập nhận cảnh báo.
12. **Destination unavailable:** tắt thiết bị/client test; xác nhận delivery failure hoặc no-ACK escalation.
13. **Control plane unavailable:** làm config API/provisioning tạm lỗi; xác nhận data path hiện tại và khả năng thay đổi được phân biệt.
14. **Shared dependency failure:** làm DNS/identity test dependency lỗi; xác nhận primary và fallback không cùng sụp nếu đã thiết kế độc lập.
15. **End-to-end canary:** phát một alert có ID duy nhất; xác nhận nó đi qua mọi node, tới receiver và được ACK trong thời hạn.

Diễn tập phải có phạm vi, người phê duyệt, thời gian, stop condition và rollback. Không gây lỗi provider thật, mất region production hoặc revoke credential đang dùng nếu chưa có kế hoạch được phê duyệt. Sau test, xác nhận mọi cấu hình, silence, test receiver và fault injection đã được thu hồi.

## 25. Mẫu dependency register

```text
Alert pipeline / service:
Environment / region / criticality:
Node ID / component name:
Function and version:
Owner team / on-call:
Upstream dependencies:
Downstream dependencies:
Edge type: data / control / hard / soft / optional / fallback
Protocol / endpoint / payload:
Identity / credential reference (không ghi secret):
Network / DNS / TLS dependency:
Timeout / retry / idempotency:
Success contract / evidence:
Capacity / quota / concurrency:
Failure mode / blast radius:
Health metrics / SLI / alert:
Fallback / independence assessment:
Runbook / escalation:
Last tested / test evidence:
Last reviewed / approver:
```

## 26. Mẫu kiểm tra độ tin cậy toàn hành trình

```text
Canary alert ID:
Nguồn phát và timestamp:
Collector nhận lúc nào:
Ingest/storage xác nhận lúc nào:
Query/rule evaluation bắt đầu và kết thúc:
Alert state chuyển firing lúc nào:
Router chọn route/receiver nào:
Grouping/inhibition/silence có tác động không:
Notifier tạo request lúc nào:
Provider acceptance/message ID:
Delivery receipt hoặc kết quả endpoint:
Người trực nhận và ACK lúc nào:
Escalation/fallback có được kích hoạt không:
Các dependency/failure domain đã đi qua:
Độ trễ từng chặng:
Kết quả PASS/FAIL và bằng chứng:
Owner xử lý lỗi / follow-up:
```

Một dependency map tốt giúp người trực lần theo bằng chứng từ nguồn tín hiệu tới người nhận, biết node nào sở hữu chức năng, edge nào đang chậm và đường dự phòng nào còn hoạt động. Hãy giữ data path và control path riêng nhưng liên kết chúng; ghi rõ hợp đồng, owner, failure domain và SLI cho từng cạnh; giám sát pipeline bằng watchdog độc lập; và diễn tập end-to-end thường xuyên. Khi sơ đồ phản ánh đúng cách hệ thống vận hành, đội có thể xác định chính xác cảnh báo bị mất ở đâu và khôi phục khả năng phát hiện trước khi một sự cố dịch vụ bị bỏ sót.
