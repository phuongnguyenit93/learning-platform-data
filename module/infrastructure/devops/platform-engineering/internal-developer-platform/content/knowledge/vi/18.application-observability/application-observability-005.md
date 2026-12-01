# Liên kết cảnh báo và hướng dẫn xử lý sự cố theo ngữ cảnh

Một cảnh báo chỉ hữu ích khi người nhận có thể nhanh chóng hiểu điều gì đang xảy ra, dịch vụ nào bị ảnh hưởng và nên bắt đầu điều tra ở đâu. Một thông báo như “CPU cao” hoặc “HTTP error rate vượt ngưỡng” thường chưa đủ để xử lý. Người trực cần biết service owner là ai, dashboard nào thể hiện phạm vi ảnh hưởng, log và trace nào liên quan, thay đổi triển khai gần nhất là gì, runbook nào áp dụng cho phiên bản hiện tại và hành động nào được phép thực hiện.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Vì vậy, mỗi dịch vụ cần có metadata và liên kết vận hành được quản lý trong service catalog. Hệ thống quan sát có thể dùng những dữ liệu này để làm giàu cảnh báo, tạo đường dẫn đến đúng ngữ cảnh điều tra và hướng dẫn xử lý. Bài viết trình bày cách thiết kế context contract cho alert, liên kết dashboard/log/trace/deployment/runbook, routing theo ownership, bảo vệ liên kết và đo lường chất lượng trải nghiệm xử lý sự cố.

## 1. Từ cảnh báo kỹ thuật đến hành động xử lý

Alert là tín hiệu cho biết một điều kiện cần chú ý đã xảy ra. Incident là sự kiện ảnh hưởng đến dịch vụ hoặc người dùng và cần được điều phối xử lý. Một alert có thể tạo incident, bổ sung thông tin cho incident đang mở hoặc chỉ là tín hiệu cần theo dõi.

Khi cảnh báo thiếu ngữ cảnh, người nhận thường phải tự tìm tên dịch vụ, mở nhiều hệ thống, lọc dashboard, dò log và hỏi ai là owner. Thời gian này kéo dài quá trình phát hiện và khắc phục (MTTD/MTTR), đặc biệt khi người trực không phải người xây dựng ứng dụng.

Một cảnh báo có ngữ cảnh nên giúp người nhận trả lời nhanh:

- Dịch vụ, môi trường và thành phần nào đang gặp vấn đề?
- Điều kiện nào đã kích hoạt cảnh báo, trong khoảng thời gian nào?
- Mức độ ảnh hưởng và người dùng hoặc luồng nghiệp vụ nào có thể bị tác động?
- Dashboard, log, trace và dependency nào giúp xác minh tín hiệu?
- Thay đổi triển khai, cấu hình hoặc tài nguyên nào xảy ra gần thời điểm bắt đầu?
- Ai là owner, ai đang on-call và kênh escalation nào phù hợp?
- Runbook hoặc quy trình xử lý nào áp dụng cho đúng loại cảnh báo?
- Hành động nào an toàn, hành động nào cần phê duyệt?

Mục tiêu không phải đưa thật nhiều URL vào một notification. Mục tiêu là cung cấp một tập liên kết ngắn, ổn định và được tạo từ metadata đáng tin cậy để người nhận đi thẳng đến bằng chứng và quy trình phù hợp.

## 2. Phân biệt alert, incident và context package

Ba khái niệm này nên được quản lý riêng để tránh biến mọi cảnh báo thành một incident hoặc nhồi toàn bộ dữ liệu điều tra vào một payload.

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Alert | Báo một điều kiện hoặc bất thường đã được phát hiện | Tỷ lệ HTTP 5xx của `orders-api` vượt ngưỡng |
| Incident | Theo dõi một sự cố có ảnh hưởng, owner, mức độ và trạng thái xử lý | Người dùng không thể tạo đơn hàng ở production |
| Context package | Tập metadata và liên kết giúp điều tra alert/incident | Service catalog, dashboard, log query, trace search, deployment timeline và runbook |

Một incident có thể nhận nhiều alert liên quan từ cùng một service hoặc nhiều dependency. Context package nên gắn với từng alert và được tổng hợp ở cấp incident, đồng thời giữ lại nguồn và thời điểm của từng tín hiệu.

### 2.1. Context là dữ liệu tham chiếu, không phải kết luận nguyên nhân

Alert enrichment có thể cho biết service vừa deploy, database có latency tăng hoặc dependency đang degraded. Đây là bằng chứng để điều tra, không tự động chứng minh nguyên nhân gốc. Ví dụ, deployment xảy ra trước lỗi có thể là yếu tố liên quan nhưng chưa đủ để kết luận deployment gây lỗi.

Giao diện nên phân biệt rõ:

- **Observed signal:** điều kiện thực sự được metric/log/trace ghi nhận.
- **Related context:** dữ liệu có liên quan theo service, thời gian hoặc dependency.
- **Hypothesis:** giả thuyết cần kiểm chứng của hệ thống hoặc người xử lý.
- **Confirmed cause:** nguyên nhân đã được xác nhận trong quá trình điều tra.

Không nên trình bày liên kết hoặc tương quan thời gian như kết luận chắc chắn.

## 3. Xác định context contract cho mỗi dịch vụ

Để tạo liên kết đáng tin cậy, nền tảng cần một bộ định danh và metadata chung giữa service catalog, hệ thống telemetry, deployment platform và incident management.

### 3.1. Các định danh nền tảng

Một context contract có thể bao gồm:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `serviceId` | Định danh ổn định của dịch vụ | `orders-api` |
| `componentId` | Thành phần cụ thể trong service | `http-api` |
| `environment` | Môi trường | `production` |
| `region` | Vùng triển khai | `region-a` |
| `namespace` | Phạm vi runtime nếu có | `orders-prod` |
| `ownerTeam` | Nhóm sở hữu | `team-order-platform` |
| `criticality` | Mức độ quan trọng | `critical` |
| `deploymentId` | Định danh lần triển khai | `dpl-8421` |
| `artifactDigest` | Định danh artifact đang chạy | `sha256:...` |
| `cluster/resourceId` | Định danh hạ tầng liên quan | `cluster-prod-a` |
| `correlationId/traceId` | Liên kết một request hoặc luồng xử lý | `4bf92f...` |

Các giá trị phải có quy ước chung và được kiểm tra. Không dùng tên hiển thị tùy ý làm định danh duy nhất vì tên có thể đổi, trùng hoặc không đồng nhất giữa công cụ.

### 3.2. Nguồn sự thật cho metadata

Service catalog nên là nguồn có thẩm quyền cho service ID, owner, criticality, tài liệu và quan hệ phụ thuộc. Deployment platform cung cấp deployment ID, artifact digest và runtime revision. Observability platform cung cấp metric, log, trace và alert reference. Incident management lưu incident owner, severity, timeline và trạng thái xử lý.

Một hệ thống có thể cache hoặc materialize metadata để tạo notification nhanh, nhưng cần biết nguồn gốc và thời điểm cập nhật. Nếu owner trong alert khác owner hiện tại trong catalog, hệ thống nên hiển thị thời điểm snapshot hoặc báo dữ liệu không đồng bộ.

### 3.3. Không dùng một trường `service` mơ hồ

Một số công cụ dùng `service`, `app`, `job`, `component` hoặc `namespace` với ý nghĩa khác nhau. Cần định nghĩa mapping rõ giữa nhãn telemetry và service catalog. Ví dụ, `service.name` trong trace phải ánh xạ về `serviceId`; `deployment.environment` phải chuẩn hóa với enum môi trường của IDP.

Nếu thiếu mapping, alert vẫn cần được gửi đến một hàng đợi xử lý chung hoặc nhóm vận hành nền tảng. Không nên bỏ cảnh báo chỉ vì thiếu metadata; hãy gắn nhãn `context_incomplete` để owner bổ sung.

## 4. Các lớp liên kết cần có trong một alert

Liên kết nên được sắp xếp theo thứ tự giúp người nhận hiểu và hành động. Một alert quan trọng thường cần các nhóm sau:

| Nhóm liên kết | Mục đích | Đích đến |
|---|---|---|
| Service overview | Xác nhận owner, môi trường, criticality và trạng thái dịch vụ | Service catalog hoặc service detail |
| Primary dashboard | Nhìn xu hướng và phạm vi ảnh hưởng | Dashboard được lọc theo service/environment |
| Logs | Xem lỗi và sự kiện trong khoảng thời gian liên quan | Log explorer với query đã chuẩn bị |
| Traces | Theo dõi request hoặc dependency chậm/lỗi | Trace search hoặc trace detail |
| Deployment history | Xác định thay đổi gần thời điểm bắt đầu | Release/deployment timeline |
| Runbook | Thực hiện bước điều tra và khắc phục | Hướng dẫn cho alert hoặc failure mode |
| Dependency map | Kiểm tra upstream/downstream | Service map hoặc dependency graph |
| On-call/support | Liên hệ owner hoặc escalation | On-call schedule, ticket hoặc incident channel |
| Incident record | Theo dõi điều phối và quyết định | Incident management system |

Không phải alert nào cũng cần mọi liên kết. Một cảnh báo certificate sắp hết hạn có thể ưu tiên certificate inventory, owner và renewal runbook; cảnh báo latency API nên ưu tiên dashboard, trace search, dependency map và deployment history.

## 5. Tạo deep link có bộ lọc đúng ngữ cảnh

Deep link đưa người nhận đến một trang đã được lọc theo service, environment, thời gian và định danh liên quan. Nếu người nhận phải nhập lại query hoặc chọn lại dashboard, lợi ích của enrichment giảm đáng kể.

### 5.1. Context của dashboard

Dashboard link có thể chứa:

- Service ID và environment.
- Region, cluster hoặc namespace nếu phù hợp.
- Khoảng thời gian quanh thời điểm alert bắt đầu.
- Các biến dashboard được hỗ trợ.
- Panel hoặc view liên quan trực tiếp đến alert.

Ví dụ URL minh họa:

```text
https://observe.example.internal/d/service-overview
  ?var-service=orders-api
  &var-environment=production
  &from=now-1h
  &to=now
```

URL thực tế có thể cần encode query parameter và tuân theo cú pháp của observability platform. Không nối chuỗi từ label không tin cậy mà không encode và validate.

### 5.2. Log query

Log link nên đi kèm service ID, environment, thời gian, severity và correlation ID nếu có. Query cần giới hạn khoảng thời gian hợp lý để tránh mở một kết quả quá rộng hoặc tốn tài nguyên.

Ví dụ query logic:

```text
service_id = "orders-api"
AND environment = "production"
AND timestamp >= alert_started_at - 15m
AND timestamp <= alert_started_at + 15m
AND severity IN ("error", "fatal")
```

Nếu alert gắn với một trace ID, log explorer có thể lọc theo trace ID để tìm các log cùng request. Không nên đặt token, password hoặc nội dung nhạy cảm trong URL query vì URL có thể xuất hiện trong browser history, referrer hoặc audit log.

### 5.3. Trace link

Trace link nên ưu tiên trace ID cụ thể nếu alert được tạo từ một request đã xác định. Với alert tổng hợp như p95 latency tăng, nên mở trace search đã lọc theo service, operation, environment và thời gian để người trực chọn các trace đại diện.

Trace context giúp phát hiện dependency chậm hoặc lỗi ở downstream. Cần bảo đảm trace retention đủ để link còn hoạt động khi người nhận mở alert sau vài phút hoặc vài giờ.

### 5.4. Deployment timeline

Deployment link nên hiển thị:

- Các lần deploy gần thời điểm alert.
- Artifact digest và source revision.
- Người hoặc workflow khởi tạo.
- Environment và rollout status.
- Config/migration change reference nếu có.
- Rollback hoặc promotion liên quan.

Không nên chỉ mở trang release mới nhất; cần lọc theo service và thời điểm của alert. Nếu có nhiều deployment song song, phải chỉ rõ environment hoặc component.

### 5.5. Runbook link theo alert type và version

Runbook cần gắn với loại cảnh báo hoặc failure mode. Nếu quy trình khác nhau theo runtime hoặc service version, link phải đưa người xử lý đến đúng phiên bản tài liệu. Runbook cũ có thể chỉ dẫn một thao tác không còn hợp lệ hoặc gây gián đoạn.

Nên lưu `runbookId`, version hoặc URL có định danh version trong catalog/alert rule. Link đến trang tài liệu mới nhất chỉ phù hợp nếu nội dung luôn tương thích ngược và có lịch sử thay đổi.

## 6. Thiết kế alert payload có context

Alert payload cần đủ dữ liệu để định tuyến và tạo liên kết nhưng tránh quá tải hoặc lộ thông tin. Có thể chia thành labels, annotations và context references.

### 6.1. Labels dùng cho định tuyến và nhóm

Labels nên chứa các trường có cardinality và semantics được kiểm soát:

- `service_id`
- `environment`
- `severity`
- `alert_name`
- `component`
- `region` nếu cần
- `owner_team` nếu được materialize từ catalog

Không đưa user ID, request ID hoặc trace ID vào labels của metric alert nếu điều đó tạo cardinality cao. Những giá trị cụ thể có thể nằm trong annotation hoặc event context.

### 6.2. Annotations và context references

Annotations có thể chứa summary, description, impact hint, runbook reference và liên kết được tạo từ template. Ví dụ cấu trúc khái niệm:

```yaml
alert:
  name: HighHttp5xxRate
  labels:
    service_id: orders-api
    environment: production
    component: http-api
    severity: page
  annotations:
    summary: "HTTP 5xx rate tăng trên orders-api"
    description: "Tỷ lệ lỗi vượt ngưỡng trong cửa sổ đánh giá."
    runbook_id: orders-api-http-5xx
    service_catalog_ref: "service:orders-api"
    dashboard_ref: "service-overview"
```

Đây là schema minh họa, không phải cấu hình của một alerting vendor cụ thể. Hệ thống enrichment có thể chuyển các reference này thành URL sau khi xác minh quyền và metadata.

### 6.3. Tách alert definition khỏi link template

Alert rule nên xác định điều kiện, labels và loại runbook. Một enrichment service hoặc notification renderer có thể tạo URL dựa trên context contract. Cách này tránh lặp URL logic trong hàng trăm alert rule và giúp thay đổi observability provider mà không phải sửa từng rule.

Tuy nhiên, các liên kết quan trọng vẫn cần có fallback. Nếu enrichment service không hoạt động, notification tối thiểu vẫn phải có service ID, environment, alert name, severity và link đến trang tra cứu chung.

## 7. Làm giàu cảnh báo từ service catalog và deployment metadata

Alert thường chỉ biết metric labels. IDP có thể bổ sung owner, tài liệu, dependency và deployment context từ service catalog cùng các hệ thống khác.

### 7.1. Enrichment flow

```mermaid
flowchart TD
    A[Alert rule fires] --> B[Alert manager]
    B --> C[Normalize labels and annotations]
    C --> D[Resolve service ID in catalog]
    D --> E[Fetch owner, criticality and dependencies]
    E --> F[Fetch dashboards, runbook and deployment references]
    F --> G[Build context package]
    G --> H[Route and notify]
    H --> I[Incident / on-call view]
    G --> J[Audit and enrichment metrics]
```

Enrichment nên chạy trong thời gian có giới hạn. Nếu catalog hoặc deployment API chậm, hệ thống vẫn cần gửi alert cốt lõi và bổ sung context sau, thay vì chặn notification cho đến khi mọi hệ thống phụ trợ phản hồi.

### 7.2. Những dữ liệu nên làm giàu

- Service name, owner team và contact route.
- Environment, region, criticality và lifecycle.
- Service description và business capability.
- Primary dashboard và runbook được khuyến nghị.
- Dependency upstream/downstream.
- Deployment gần nhất và artifact digest.
- SLO liên quan và error budget state nếu có.
- Incident đang mở có thể liên quan.
- Link tới resource detail hoặc cloud console đã được kiểm soát quyền.

### 7.3. Snapshot và dữ liệu hiện tại

Owner hoặc deployment context có thể thay đổi sau khi alert phát sinh. Cần phân biệt snapshot tại thời điểm alert với metadata hiện tại. Ví dụ, alert được tạo lúc 10:00 khi `team-order-platform` là owner; đến 11:00 ownership đã chuyển sang nhóm khác. Incident record cần giữ snapshot để giải thích routing ban đầu, đồng thời có thể hiển thị owner hiện tại để tiếp tục xử lý.

### 7.4. Xử lý metadata thiếu hoặc không nhất quán

Nếu không tìm được service ID, không có owner hoặc runbook reference lỗi, enrichment cần ghi rõ trường nào thiếu và tiếp tục với context còn lại. Có thể route đến platform operations hoặc một triage queue. Không được tự suy đoán owner từ tên namespace hoặc tên repository nếu không có mapping được xác nhận.

## 8. Định tuyến alert theo ownership và mức độ ảnh hưởng

Context chỉ hữu ích nếu alert đến đúng người. Routing nên dựa trên service catalog, ownership mapping và severity policy, không dựa vào tên nhóm hardcode trong từng alert rule.

### 8.1. Routing dimensions

Một quyết định routing có thể xét:

- Service ID và component.
- Environment và region.
- Criticality và customer impact.
- Severity/page policy.
- Owner team và on-call schedule.
- Incident đang mở hoặc maintenance window.
- Loại alert: symptom, dependency, capacity, security hoặc certificate.

Ví dụ, cảnh báo production của dịch vụ critical có thể page on-call; cảnh báo development có thể tạo ticket hoặc gửi thông báo nhóm. Cùng một metric vượt ngưỡng không nhất thiết cần cùng mức phản ứng ở mọi môi trường.

### 8.2. Service owner và escalation chain

Service catalog nên chỉ định owner team và kênh hỗ trợ ổn định. On-call schedule có thể nằm trong incident management hoặc paging system. Alert router dùng service ID để resolve route tại thời điểm gửi.

Escalation chain cần xác định:

1. Primary on-call hoặc service owner.
2. Secondary on-call nếu không acknowledge trong thời hạn.
3. Platform team nếu nghi ngờ lỗi hạ tầng dùng chung.
4. Incident commander hoặc nhóm chuyên trách khi phạm vi ảnh hưởng lớn.

Không gửi page tới cá nhân dựa trên tên người tạo service. Ownership phải là trách nhiệm của team và lịch trực có thể thay đổi.

### 8.3. Routing fallback

Nếu owner không hợp lệ, on-call integration lỗi hoặc catalog không sẵn sàng, alert cần có fallback route. Fallback có thể là platform operations triage queue với nhãn `unowned_service` hoặc `routing_failed`. Alert không được âm thầm bị drop.

### 8.4. Phân biệt symptom alert và cause alert

Một database latency alert có thể tạo nhiều symptom alert ở các ứng dụng phụ thuộc. Nếu mọi alert đều page riêng, người trực bị quá tải. Có thể nhóm theo dependency hoặc incident correlation, nhưng không được suppress cảnh báo độc lập có mức ảnh hưởng khác hoặc có hành động cần thiết riêng.

## 9. Nhóm, khử trùng lặp và tương quan cảnh báo

Một incident có thể phát sinh hàng trăm alert do nhiều replica hoặc dependency cùng bị ảnh hưởng. Alert grouping giảm noise và giúp người xử lý nhìn thấy một vấn đề có liên quan.

### 9.1. Các khóa nhóm thường dùng

- `service_id` và `environment`.
- Alert name hoặc failure mode.
- Cluster/region hoặc dependency ID.
- Incident correlation key.
- Khoảng thời gian và trạng thái incident.

Không nên nhóm chỉ theo severity vì các sự cố khác nhau có thể cùng mức độ. Cũng không nên nhóm theo trace ID cho mọi metric alert vì trace ID có thể thay đổi liên tục.

### 9.2. Deduplication fingerprint

Fingerprint nên dùng các label ổn định mô tả cùng một điều kiện, ví dụ alert name, service ID, environment và component. Các giá trị có cardinality cao như request ID hoặc pod UID thường không phù hợp làm khóa nhóm chính nếu chúng khiến cùng một sự cố tạo nhiều notification.

### 9.3. Correlation theo dependency

Service catalog có thể mô tả quan hệ `depends_on`. Khi một shared database bị sự cố, alert của database có thể được liên kết với symptom alert từ nhiều consumer. Hệ thống có thể đề xuất một incident liên quan và hiển thị dependency map.

Correlation chỉ là gợi ý. Một consumer có thể có lỗi độc lập cùng thời điểm. Incident commander hoặc rule có bằng chứng phù hợp mới quyết định gộp incident.

### 9.4. Inhibition và suppression có điều kiện

Có thể suppress symptom alert khi một cause alert có mức độ cao hơn đang mở và đã được liên kết. Tuy nhiên, phải giữ lại dữ liệu và khả năng truy vấn các alert bị suppress. Khi cause alert được resolve, hệ thống cần đánh giá lại symptom thay vì mặc định mọi thứ đã bình thường.

## 10. Runbook theo ngữ cảnh và hành động an toàn

Runbook là hướng dẫn thực hiện các bước điều tra hoặc khắc phục. Runbook tốt giúp người chưa quen hệ thống xử lý theo trình tự, hiểu điều kiện dừng và biết khi nào cần escalation.

### 10.1. Cấu trúc runbook

Một runbook cho alert nên có:

1. **Mục tiêu:** điều kiện hoặc failure mode được xử lý.
2. **Phạm vi:** service, component, environment và version áp dụng.
3. **Triệu chứng:** tín hiệu cần xác minh và cách nhận biết false positive.
4. **Impact check:** cách xác định người dùng hoặc luồng nghiệp vụ bị ảnh hưởng.
5. **Evidence links:** dashboard, log, trace, deployment và dependency map.
6. **Điều tra:** bước kiểm tra theo thứ tự và kết quả mong đợi.
7. **Mitigation:** hành động giảm ảnh hưởng, điều kiện và rủi ro.
8. **Escalation:** khi nào gọi owner, database/platform team hoặc incident commander.
9. **Recovery verification:** metric và health condition cần đạt sau xử lý.
10. **Follow-up:** ghi nhận nguyên nhân, action item và cập nhật runbook.

### 10.2. Phân biệt diagnostic action và remediation action

Diagnostic action đọc trạng thái hoặc thu thập bằng chứng, ví dụ xem latency, truy vấn log, kiểm tra deployment revision. Remediation action thay đổi hệ thống, ví dụ restart, scale, rollback hoặc rotate credential.

Runbook cần đánh dấu rõ loại hành động. Diagnostic action có thể được phép cho nhiều vai trò; remediation action có thể cần approval hoặc quyền đặc biệt. Không nên đặt lệnh phá hủy ngay đầu runbook mà thiếu bước xác minh và cảnh báo tác động.

### 10.3. Runbook phải nêu điều kiện dừng

Ví dụ, không tiếp tục restart database nếu có dấu hiệu storage corruption hoặc replication lag nghiêm trọng. Không rollback application nếu migration đã phá vỡ tương thích ngược. Không tăng replica vô hạn khi dependency đang quá tải.

Điều kiện dừng giúp người trực tránh làm sự cố nghiêm trọng hơn và biết lúc nào cần gọi chuyên gia.

### 10.4. Gắn runbook với alert rule và service version

Một alert có thể áp dụng cho nhiều service nhưng cách khắc phục khác nhau. Có thể dùng runbook chung với section riêng theo runtime, hoặc một runbook ID theo service. Catalog cần chỉ rõ version được hỗ trợ và owner chịu trách nhiệm review.

## 11. Thiết kế context package trong notification và incident view

Notification nên ngắn gọn, dễ đọc trên thiết bị di động và có những liên kết ưu tiên. Incident view có thể cung cấp context đầy đủ hơn.

### 11.1. Nội dung notification

Một notification nên có:

- Alert title và severity.
- Service, component và environment.
- Summary của điều kiện kích hoạt.
- Thời điểm bắt đầu và trạng thái hiện tại.
- Impact hint nếu có dữ liệu đáng tin cậy.
- Owner/on-call route.
- Một hoặc hai liên kết chính: incident view và runbook/dashboard.

Không nên đưa toàn bộ log, trace hoặc metric series vào notification. Những dữ liệu đó nên được truy cập qua deep link có filter.

### 11.2. Incident context view

Một incident view có thể tổ chức theo các vùng:

| Vùng | Nội dung |
|---|---|
| Header | Severity, status, service, environment, start time và owner |
| Impact | SLO, affected endpoints, customer/business flow và dependency |
| Signals | Alert timeline, metric panels, error samples và trace search |
| Changes | Deployment, configuration, infrastructure và feature flag changes |
| Actions | Runbook, mitigation, approval và action history |
| People | On-call, service owner, platform contact và incident commander |
| History | Acknowledge, assign, annotate, resolve và reopen events |

Incident view nên ưu tiên thông tin theo loại alert. Ví dụ, certificate expiry cần hiển thị certificate ID, expiry time, issuer và renewal action; latency alert cần hiển thị p95/p99, trace và dependency.

### 11.3. Giữ snapshot và cập nhật context

Khi incident mở, hệ thống có thể lưu snapshot của owner, deployment và dependency để phục vụ điều tra. Đồng thời, có thể cập nhật các trường động như on-call hiện tại hoặc dashboard link. Cần hiển thị thời điểm dữ liệu được lấy và tránh âm thầm thay đổi bằng chứng lịch sử.

## 12. Ví dụ alert rule và context mapping

Ví dụ dưới đây minh họa alert HTTP 5xx của `orders-api`. Cấu trúc gần với YAML của một hệ thống alerting, nhưng không đại diện cho cú pháp bắt buộc của vendor cụ thể.

```yaml
alert:
  name: OrdersApiHigh5xxRate
  condition:
    metric: http_server_error_ratio
    comparison: greater_than
    threshold: 0.05
    for: 5m
  labels:
    service_id: orders-api
    component: http-api
    environment: production
    severity: page
  annotations:
    summary: "Tỷ lệ HTTP 5xx cao trên orders-api"
    description: "Tỷ lệ phản hồi 5xx vượt 5% liên tục trong 5 phút."
    runbook_id: orders-api-http-5xx
    dashboard_ref: service-overview
    impact_hint: "Kiểm tra luồng tạo và tra cứu đơn hàng."
```

Enrichment service có thể tra service catalog để lấy owner và criticality, sau đó tạo link:

```json
{
  "serviceId": "orders-api",
  "environment": "production",
  "ownerTeam": "team-order-platform",
  "severity": "page",
  "links": {
    "service": "/catalog/services/orders-api",
    "dashboard": "/d/service-overview?service=orders-api&env=production",
    "logs": "/explore/logs?service=orders-api&env=production&range=30m",
    "traces": "/explore/traces?service=orders-api&env=production&range=30m",
    "deployments": "/services/orders-api/deployments?env=production",
    "runbook": "/runbooks/orders-api-http-5xx"
  },
  "contextStatus": "complete"
}
```

Các URL trên chỉ là đường dẫn minh họa. Trong hệ thống thực tế, renderer phải dùng route đã đăng ký, encode tham số, kiểm tra quyền và không tạo URL tùy ý từ dữ liệu alert.

## 13. Bảo vệ deep link và context nhạy cảm

Một link trong alert có thể được gửi đến chat, email hoặc paging system và tồn tại lâu trong lịch sử. Vì vậy, link không được trở thành cách vượt qua authorization.

### 13.1. Authentication và authorization vẫn được áp dụng

Khi người nhận mở link, hệ thống đích phải xác thực người dùng và kiểm tra quyền trên service, environment, log, trace hoặc incident. Biết URL không đồng nghĩa có quyền xem dữ liệu.

Một developer có thể xem dashboard development nhưng không được xem log production chứa dữ liệu nhạy cảm. Deep link cần giữ nguyên access control của hệ thống nguồn.

### 13.2. Không đưa secret vào URL

Không đặt token, password, session ID, secret value hoặc dữ liệu cá nhân nhạy cảm trong query string. URL có thể được lưu trong browser history, proxy log, notification archive hoặc gửi qua referrer header.

Nếu cần quyền truy cập tạm thời, hãy dùng cơ chế đăng nhập và authorization của ứng dụng đích. Tránh tạo link bearer có thời hạn dài hoặc có thể chia sẻ lại mà không kiểm soát.

### 13.3. Validate destination và tham số

- Chỉ sinh link đến domain hoặc route đã được allowlist.
- Encode query parameter theo chuẩn URL.
- Không cho label hoặc annotation tùy ý chỉ định host đích.
- Kiểm tra `serviceId`, `environment` và resource ID theo schema.
- Giới hạn khoảng thời gian truy vấn để tránh query quá rộng.
- Không đưa query có thể thực thi lệnh hoặc script vào dashboard link.
- Dùng HTTPS và cơ chế session/SSO chuẩn.

### 13.4. Phân quyền theo môi trường và loại dữ liệu

Context package có thể chứa link đến dữ liệu production. Enrichment không nên làm lộ tên tài nguyên nhạy cảm hoặc log snippet cho người không có quyền. Có thể hiển thị thông tin tổng quan trong notification nhưng yêu cầu authorization ở trang chi tiết.

## 14. Quản lý chất lượng runbook và liên kết

Liên kết có thể hỏng khi dashboard đổi ID, repository di chuyển, runbook được thay thế hoặc observability provider thay đổi. Cần quản lý chúng như metadata có owner và vòng đời.

### 14.1. Link registry hoặc catalog references

Thay vì hardcode URL ở nhiều alert rule, có thể dùng reference ổn định:

- `dashboard_ref: service-overview`
- `runbook_id: orders-api-http-5xx`
- `catalog_ref: service:orders-api`
- `deployment_view_ref: service-deployments`

Một resolver chuyển reference thành URL hiện tại. Khi dashboard hoặc provider thay đổi, chỉ cần cập nhật registry/adapter. Resolver cần có fallback nếu reference không tồn tại.

### 14.2. Ownership và review cadence

Mỗi runbook và dashboard cần owner. Service owner chịu trách nhiệm nội dung theo service; platform observability team chịu trách nhiệm template, link resolver và tích hợp chung. Có thể review link và nội dung theo lịch hoặc khi service thay đổi runtime, deployment strategy hay dependency.

### 14.3. Kiểm tra link tự động

Có thể chạy validation định kỳ hoặc trong CI để kiểm tra:

- Runbook ID có tồn tại và đang supported không.
- Dashboard reference có được resolver xử lý không.
- Service catalog có owner và environment mapping hợp lệ không.
- Link có trỏ đến domain được phép không.
- Template có dùng trường bắt buộc và không chứa secret không.
- Người có quyền phù hợp có thể mở link trong test environment không.

HTTP 200 chưa chắc chứng minh link hữu ích. Có thể cần kiểm tra nội dung trang, query variables hoặc metadata của dashboard bằng API của công cụ tương ứng.

### 14.4. Deprecation và migration

Khi thay dashboard hoặc runbook, giữ reference cũ trong thời gian chuyển tiếp hoặc cung cấp redirect có kiểm soát. Không xóa runbook đang được alert production tham chiếu mà chưa cập nhật rule và kiểm thử link mới.

## 15. Tích hợp với incident management và quy trình on-call

Alert context nên kết nối với incident management thay vì tạo một hệ thống điều phối song song không có owner.

### 15.1. Từ alert đến incident

Một flow tham khảo:

1. Alert manager nhận alert đã qua grouping và inhibition.
2. Router resolve service owner, severity và on-call.
3. Enrichment service tạo context package.
4. Nếu policy yêu cầu, tạo incident hoặc cập nhật incident đang mở.
5. Notification gửi incident link cùng runbook/dashboard ưu tiên.
6. Người trực acknowledge và bắt đầu điều tra.
7. Các event xử lý được ghi vào incident timeline.
8. Khi service phục hồi, alert resolve và incident được đóng theo tiêu chí.

### 15.2. Đồng bộ trạng thái alert và incident

Alert có thể resolve khi metric trở lại bình thường, nhưng incident có thể vẫn mở để xác minh tác động, xử lý dữ liệu hoặc ghi nhận follow-up. Ngược lại, incident có thể được gộp với incident lớn hơn trong khi alert riêng vẫn tiếp tục phát sinh.

Không nên đồng nhất `alert_resolved` với `incident_closed`. Cần quy định ai được đóng incident và điều kiện xác minh phục hồi.

### 15.3. Acknowledge, assign và escalation

Hệ thống cần ghi actor và timestamp cho acknowledge, assign, severity change và escalation. Nếu không ai acknowledge trong thời hạn, routing chuyển sang secondary hoặc platform operations. Việc thay đổi owner cần được phản ánh ở incident record và audit.

### 15.4. Handoff giữa ca trực

Context package giúp handoff có cấu trúc. Người bàn giao nên ghi:

- Tình trạng hiện tại và phạm vi ảnh hưởng.
- Giả thuyết đã kiểm tra và bằng chứng tương ứng.
- Hành động đã thực hiện, kết quả và rủi ro còn lại.
- Link dashboard/log/trace/deployment/runbook có liên quan.
- Quyết định đang chờ và người chịu trách nhiệm.
- Điều kiện cần theo dõi tiếp.

Không chỉ gửi lại toàn bộ alert history; cần tóm tắt những gì đã biết và những gì chưa xác định.

## 16. Ví dụ end-to-end: cảnh báo latency của orders-api

Giả sử p95 latency của `orders-api` production tăng trong 10 phút. Alert được kích hoạt và gửi đến on-call.

### 16.1. Context được gắn vào alert

Enrichment tra catalog và tìm được:

- Service ID: `orders-api`.
- Owner: `team-order-platform`.
- Environment: `production`.
- Criticality: `critical`.
- Primary dashboard: service latency overview.
- Runbook: `orders-api-high-latency`.
- Dependencies: PostgreSQL và message broker.
- Deployment gần nhất: `dpl-8421`, artifact digest và source revision.

Notification hiển thị summary, severity, thời điểm bắt đầu, owner và link đến incident view cùng runbook.

### 16.2. Người trực điều tra

1. Mở dashboard đã lọc service/environment để xác nhận p50, p95, p99, request rate và error rate.
2. Mở trace search theo khoảng thời gian để xác định operation hoặc dependency có latency cao.
3. Mở log query theo service và trace ID để kiểm tra lỗi cụ thể.
4. Mở deployment timeline để xem có thay đổi gần thời điểm bắt đầu.
5. Kiểm tra database dashboard và broker lag nếu trace cho thấy dependency tương ứng.
6. Đối chiếu runbook để xác định bước mitigation an toàn.

Các liên kết giúp giảm thao tác tìm kiếm, nhưng người trực vẫn cần xác minh bằng chứng. Nếu deployment xảy ra trước alert, cần so sánh request, trace và metric trước/sau để xác định mối liên hệ.

### 16.3. Thực hiện mitigation và xác minh

Giả sử trace cho thấy một query mới làm tăng thời gian truy cập database. Runbook có thể hướng dẫn kiểm tra query plan và cân nhắc rollback phiên bản ứng dụng nếu điều kiện tương thích cho phép. Hành động rollback production cần tuân theo approval policy.

Sau mitigation, người trực kiểm tra p95 latency, error rate, database load và các luồng nghiệp vụ quan trọng. Khi metric phục hồi ổn định trong khoảng xác minh, alert có thể resolve; incident chỉ đóng khi owner xác nhận impact đã được xử lý và follow-up được ghi lại.

### 16.4. Nếu context không đầy đủ

Nếu catalog thiếu owner hoặc runbook reference bị hỏng, alert vẫn được gửi đến fallback triage. Incident ghi `context_incomplete` và tạo action item cho service owner bổ sung metadata. Không được trì hoãn page chỉ vì link resolver gặp lỗi.

## 17. Đo lường hiệu quả của alert context

Không nên chỉ đếm số link được gắn vào notification. Cần đo xem người xử lý có tìm đúng bằng chứng nhanh hơn, định tuyến chính xác hơn và khắc phục sự cố hiệu quả hơn không.

| Mục tiêu | Chỉ số gợi ý | Cách diễn giải |
|---|---|---|
| Context completeness | Tỷ lệ alert có service, owner, environment, runbook và link chính hợp lệ | Đánh giá metadata và enrichment |
| Link reliability | Tỷ lệ deep link mở đúng trang và query | Phát hiện reference hỏng hoặc URL sai |
| Routing accuracy | Tỷ lệ alert đến đúng owner/on-call ngay lần đầu | Đánh giá catalog ownership và routing rule |
| Time to first useful action | Thời gian từ page đến thao tác điều tra có ích đầu tiên | Đánh giá khả năng hành động của context |
| MTTD/MTTR | Thời gian phát hiện và khôi phục | Theo dõi kết quả vận hành tổng thể |
| Runbook effectiveness | Tỷ lệ runbook được mở, hoàn tất bước hoặc được cập nhật sau incident | Đánh giá chất lượng hướng dẫn |
| Alert noise | Số notification trùng hoặc không cần hành động trên incident | Đánh giá grouping và suppression |
| Context freshness | Tuổi của owner/deployment/dependency metadata khi alert được enrich | Đánh giá đồng bộ dữ liệu |
| Missing context rate | Tỷ lệ alert có trường quan trọng bị thiếu | Tìm service chưa hoàn thiện catalog |
| Escalation rate | Tỷ lệ alert phải chuyển fallback do owner/routing không hợp lệ | Đánh giá trách nhiệm và on-call setup |

Click-through rate không nên được dùng đơn lẻ làm thước đo chất lượng. Người trực có thể đã biết dashboard hoặc dùng công cụ khác. Kết hợp telemetry với phỏng vấn, incident review và thời gian xử lý sẽ phản ánh trải nghiệm tốt hơn.

## 18. Những sai lầm thường gặp

- **Chỉ gửi metric và severity:** người nhận phải tự tìm service và owner. Hãy gắn service ID, environment và context links.
- **Hardcode URL trong mọi alert rule:** link dễ lỗi khi dashboard hoặc provider đổi. Dùng reference ổn định và resolver.
- **Dùng owner cũ hoặc người tạo service:** alert có thể đến sai nhóm. Resolve owner từ catalog và on-call schedule.
- **Đưa quá nhiều link:** notification trở nên khó đọc. Ưu tiên incident view, runbook và dashboard chính; phần còn lại đặt trong context view.
- **Coi correlation là root cause:** deployment gần thời điểm alert không chứng minh quan hệ nhân quả. Giữ nhãn related context và yêu cầu xác minh.
- **Đưa secret vào URL:** link có thể bị lưu hoặc chia sẻ. Chỉ dùng URL không chứa credential và để hệ thống đích kiểm tra quyền.
- **Không có fallback khi enrichment lỗi:** alert có thể bị mất hoặc gửi chậm. Gửi payload tối thiểu và bổ sung context sau.
- **Dùng trace ID làm metric label:** cardinality tăng rất lớn. Đặt định danh request ở event/annotation hoặc trace context.
- **Không version hóa runbook:** hướng dẫn cũ có thể gây thao tác sai. Gắn runbook ID/version với alert type và service.
- **Đồng nhất alert resolved với incident closed:** sự cố có thể còn follow-up hoặc tác động chưa xử lý. Tách lifecycle hai đối tượng.
- **Suppress alert mà không giữ lịch sử:** người điều tra mất tín hiệu quan trọng. Lưu trạng thái và lý do inhibition.
- **Không có owner cho dashboard/runbook:** link vẫn mở nhưng nội dung lỗi thời. Mỗi tài liệu cần owner và review cadence.

## 19. Checklist triển khai alert context

Trước khi đưa một alert vào production, hãy xác nhận:

- [ ] Alert có service ID, component, environment và severity theo schema chuẩn.
- [ ] Service catalog có owner, criticality, support route và lifecycle hợp lệ.
- [ ] Có primary dashboard link với filter theo service/environment/time range.
- [ ] Có log/trace link phù hợp với loại alert và không tạo cardinality không cần thiết.
- [ ] Có deployment/configuration history để điều tra thay đổi gần thời điểm alert.
- [ ] Runbook đúng alert type, service/runtime version và có owner.
- [ ] Notification nêu summary, impact hint, thời điểm và các link ưu tiên.
- [ ] Context package phân biệt observed signal, related context và hypothesis.
- [ ] Enrichment có timeout, fallback và không chặn việc gửi alert cốt lõi.
- [ ] Routing dựa trên ownership và on-call schedule, có fallback khi metadata thiếu.
- [ ] Grouping, deduplication, inhibition và correlation có rule cùng audit rõ.
- [ ] Deep link dùng domain/route allowlist, encode input và không chứa secret.
- [ ] Authorization ở hệ thống đích vẫn được áp dụng theo service/environment/data scope.
- [ ] Incident lifecycle được tách khỏi alert lifecycle.
- [ ] Có snapshot hoặc timestamp cho metadata owner/deployment được dùng lúc alert phát sinh.
- [ ] Link và runbook được kiểm tra định kỳ hoặc trong CI.
- [ ] Có metrics cho context completeness, link reliability, routing accuracy và time to useful action.

Liên kết cảnh báo và hướng dẫn xử lý theo ngữ cảnh biến alert từ một tín hiệu kỹ thuật thành điểm bắt đầu của quy trình điều tra có tổ chức. Khi service catalog cung cấp định danh và ownership đáng tin cậy, observability platform tạo deep link đúng bộ lọc, deployment history cho thấy thay đổi liên quan và runbook chỉ dẫn hành động an toàn, người trực có thể đi từ phát hiện đến xử lý với ít thao tác tìm kiếm hơn. IDP giúp duy trì contract và metadata dùng chung để các dịch vụ mới cũng có trải nghiệm vận hành nhất quán, dễ truy vết và cải tiến.
