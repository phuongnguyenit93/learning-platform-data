# Liên kết sự cố với dashboard, log, trace và lịch sử triển khai

Khi một sự cố bắt đầu, đội ứng cứu thường phải mở nhiều công cụ để trả lời những câu hỏi cơ bản: lỗi xuất hiện từ lúc nào, người dùng/hành trình nào bị ảnh hưởng, request nào thất bại, dependency nào chậm, trace nào thể hiện đường đi của request và thay đổi nào vừa được triển khai. Nếu incident record chỉ chứa một dòng mô tả và vài link chung, người trực phải tự dựng lại phạm vi và mốc thời gian. Nếu link không có filter, hết hạn hoặc trỏ sai môi trường, đội mất thời gian tìm lại bằng tay và có thể đưa ra quyết định từ dữ liệu không liên quan.

Bài thuộc chương **Công cụ và tự động hóa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn thiết kế cách liên kết incident với dashboard, logs, traces và deployment/change history để người ứng cứu chuyển từ triệu chứng sang bằng chứng có thể kiểm chứng. Trọng tâm là correlation ID, thời gian chuẩn, service/environment/region, stable links, OpenTelemetry context, release metadata, timeline, evidence snapshot, quyền truy cập, redaction và automation.

> **Nguyên tắc:** Một evidence link tốt mở đúng dịch vụ, đúng môi trường, đúng khoảng thời gian và đúng phạm vi liên quan. Một trace ID, log query hoặc deployment record chỉ là manh mối cho tới khi nguồn, thời điểm, completeness và ý nghĩa của nó được xác minh. Incident record phải giúp người khác tái tạo được cách đội đi từ tín hiệu đến kết luận.

Tên hệ thống, query, field và link trong bài là ví dụ đào tạo, không phải cấu hình production. Grafana, Prometheus, Loki, Tempo, Jaeger, Elastic, Datadog, OpenTelemetry và CI/CD platforms có cách biểu diễn link/API khác nhau. Hãy dùng schema, quyền truy cập, retention và integration đã được tổ chức phê duyệt.

## 1. Evidence context: incident cần liên kết điều gì?

Một incident cần một tập context có thể trả lời bốn nhóm câu hỏi:

| Nhóm | Câu hỏi | Evidence thường dùng |
|---|---|---|
| **Impact** | Người dùng, journey, tenant, region nào bị ảnh hưởng? | SLI dashboard, synthetic checks, support signals |
| **Behavior** | Request, service, dependency và data path đã hoạt động ra sao? | Logs, traces, metrics, service map |
| **Change** | Có deployment, config, feature flag, schema hoặc infrastructure change nào gần thời điểm bắt đầu? | Release/change history, rollout events, Git/CI references |
| **Decision** | Đội đã thấy gì, làm gì, quyết định gì và kết quả ra sao? | Incident timeline, evidence references, command/audit log |

Mỗi link nên có context đủ để người nhận không phải đoán:

- Incident ID và correlation key;
- Service, environment, region/cluster;
- Thời gian bắt đầu/kết thúc và timezone;
- Query/filter hoặc resource identity;
- Nguồn tạo link và thời điểm tạo;
- Dashboard/query/trace/deployment reference;
- Người hoặc automation tạo link;
- Quyền truy cập và thời hạn lưu evidence.

Không cần đính kèm mọi log vào incident. Ưu tiên link có filter hẹp, giữ nguồn gốc và có thể mở lại theo quyền.

## 2. Chuẩn hóa thời gian trước khi liên kết evidence

### 2.1. Một incident có nhiều loại timestamp

Phân biệt:

- **occurred_at:** thời điểm nguồn cho rằng sự kiện xảy ra;
- **observed_at:** thời điểm monitoring/agent quan sát;
- **ingested_at:** thời điểm telemetry backend nhận;
- **recorded_at:** thời điểm incident system lưu;
- **deployed_at:** thời điểm rollout hoặc change bắt đầu;
- **effective_at:** thời điểm thay đổi thực sự ảnh hưởng traffic;
- **resolved_at:** thời điểm symptom ngừng hoặc alert chuyển resolved.

Các timestamp có thể lệch do clock skew, buffer, sampling, queue delay hoặc rollout theo từng region. Không dùng timestamp incident record làm đại diện cho mọi nguồn.

### 2.2. Lập canonical incident time window

Một time window ban đầu có thể gồm:

- **T-early:** khoảng đệm trước first observed để tìm baseline và change gần nhất;
- **T-start:** first known symptom hoặc earliest credible evidence;
- **T-impact:** khoảng tác động được xác minh;
- **T-mitigation:** từng hành động/rollout/rollback;
- **T-recovery:** thời điểm các SLI/journeys trở lại ngưỡng;
- **T-late:** khoảng đệm sau recovery để kiểm tra tái phát.

Lưu start/end theo UTC, giữ timezone gốc trong timeline nếu cần. Đặt một khoảng rộng ban đầu, sau đó thu hẹp theo bằng chứng. Tránh dùng một cửa sổ duy nhất cho tất cả region nếu rollout hoặc impact xảy ra lệch thời gian.

### 2.3. Độ chính xác của thời gian

Nếu clock của host không đồng bộ, hãy ghi nhận sai số ước tính và nguồn timestamp. Trace span có thể phản ánh đồng hồ khác với log collector; deployment system có thể ghi job start trong khi traffic thực tế chuyển sang version mới muộn hơn. Khi thứ tự sự kiện quan trọng, dùng sequence, offset, deployment phase hoặc server-side event ID cùng timestamp.

### 2.4. Ví dụ time window trong incident

```yaml
incident_id: INC-EXAMPLE-042
time_context:
  timezone_display: UTC
  first_observed_at: "2026-12-01T10:14:22Z"
  impact_start_estimate: "2026-12-01T10:10:00Z"
  mitigation_started_at: "2026-12-01T10:32:00Z"
  recovery_observed_at: "2026-12-01T10:48:00Z"
  validation_end_at: "2026-12-01T11:18:00Z"
  clock_confidence: medium
  notes: "Rollout theo region; effective time cần xác minh riêng"
```

Các giá trị chỉ minh họa. Không thay đổi timestamp gốc của nguồn; nếu cần chuẩn hóa, lưu cả original timestamp và normalized timestamp.

## 3. Dashboard links: mở đúng tín hiệu và phạm vi

### 3.1. Dashboard tổng quan và dashboard điều tra

Nên có các tầng dashboard:

- **Service overview:** availability, latency, error rate, saturation, traffic và SLO;
- **Journey/business view:** checkout, login, payment, upload, order hoặc hành trình quan trọng;
- **Dependency view:** database, cache, queue, DNS, identity, payment provider và downstream;
- **Region/tenant view:** phân tách blast radius theo vùng và nhóm khách hàng;
- **Data integrity/recovery view:** replication lag, backup status, CDC lag, DLQ, reconciliation mismatch;
- **Change overlay:** deployment, config, feature flag và infrastructure changes.

Một dashboard chỉ có CPU/memory không đủ để xác định tác động người dùng. Incident cần link đến dashboard gần nhất với triệu chứng và hành trình.

### 3.2. Deep link có filter cụ thể

Một dashboard link nên mang hoặc tham chiếu:

- Dashboard UID/ID ổn định;
- Time range start/end;
- Service/environment/region;
- Tenant tier hoặc journey nếu được phép;
- Variables/filter đã chọn;
- Refresh mode và timezone;
- Panel/query liên quan nếu nền tảng hỗ trợ.

Tránh link tới trang home chung. Tránh lưu token, password hoặc session secret trong URL. Nếu nền tảng không hỗ trợ deep link ổn định, lưu dashboard ID cùng bộ filter/query để người nhận tái tạo.

### 3.3. Giữ link có thể dùng lại

Dashboard title có thể đổi, folder có thể di chuyển và query có thể được refactor. Dùng UID/reference ổn định, service catalog mapping hoặc redirect layer được quản lý. Khi link bị xóa/hết hạn, incident record nên có mô tả nguồn và query/filter để khôi phục bằng chứng.

### 3.4. Dashboard phải thể hiện data freshness

Một panel có thể hiển thị giá trị cũ khi datasource hoặc collector ngừng cập nhật. Nêu rõ last sample, scrape freshness, ingestion delay và khoảng dữ liệu thiếu. Đường biểu đồ phẳng không nhất thiết là service ổn định; có thể là telemetry bị mất.

## 4. Logs: từ triệu chứng tới sự kiện có thể truy vết

### 4.1. Log fields cần chuẩn hóa

Log cấu trúc nên có các field phù hợp:

| Field | Ý nghĩa |
|---|---|
| **timestamp** | Thời điểm event |
| **observed_timestamp** | Thời điểm collector quan sát nếu khác |
| **service.name** | Service identity |
| **service.version** | Build/release version |
| **deployment.environment** | Environment |
| **cloud.region / k8s.cluster.name** | Phạm vi hạ tầng |
| **severity_text** | Mức log |
| **trace_id / span_id** | Liên kết distributed trace |
| **request_id** | Request correlation |
| **incident_id** | Gắn incident nếu đã biết |
| **event.name** | Loại sự kiện ổn định |
| **error.type** | Loại lỗi có thể nhóm |
| **resource.id** | Resource identity |
| **tenant.id** | Chỉ dùng khi được phép và đã bảo vệ dữ liệu |

Tên field nên tuân theo semantic conventions hoặc schema nội bộ thống nhất. Không tạo nhiều cách viết cho cùng ý nghĩa như service, app, svc_name trong các pipeline khác nhau mà không có mapping.

### 4.2. Structured logs tốt hơn tìm chuỗi tự do

Log dạng key-value giúp filter theo service/version/trace/error type. Tránh chỉ ghi một chuỗi dài như “request failed” không có request ID, error class hoặc context. Đồng thời không log payload nhạy cảm chỉ để tăng khả năng tìm kiếm.

### 4.3. Query log cần có giới hạn

Một query điều tra nên xác định time range, service, environment, region, error class và correlation ID. Giới hạn kết quả, tránh truy vấn toàn bộ production hoặc tải payload lớn trong lúc hệ thống đang quá tải.

Ví dụ truy vấn LogQL minh họa:

```logql
{service_name="checkout-api", environment="production"}
  |= "payment authorization failed"
  | json
  | trace_id != ""
```

Tên label và cú pháp phụ thuộc pipeline. Query cần được kiểm thử trên datasource thật và không giả định mọi log đều có trace_id.

### 4.4. Log links cần bảo toàn query

Lưu query text hoặc query reference, time range, datasource, environment và link đã được encode an toàn. Không chỉ lưu URL có thể hết hạn nếu query quan trọng cho postmortem. Với evidence trọng yếu, giữ query và kết quả snapshot theo retention policy.

## 5. Distributed traces: nối request qua nhiều service

### 5.1. Trace, span và context

Một trace đại diện cho hành trình request qua nhiều service; mỗi span ghi một operation và thời lượng. Trace context cho phép service downstream liên kết span với trace cha. Khi propagation bị đứt, một request có thể bị chia thành nhiều trace không liên quan.

Cần phân biệt:

- **trace_id:** định danh toàn bộ trace;
- **span_id:** định danh một operation;
- **parent_span_id:** liên kết span với operation cha;
- **trace flags/sampling state:** thông tin điều khiển/diễn giải trace;
- **baggage:** context bổ sung được propagate, cần giới hạn dữ liệu.

### 5.2. W3C Trace Context và OpenTelemetry

Với hệ thống hỗ trợ, propagate trace context qua HTTP/gRPC/message headers theo chuẩn đã chọn. OpenTelemetry SDK/collector giúp instrument service, exporter và backend. Giữ cùng trace context qua async boundaries khi có thể; nếu không, ghi link/correlation giữa producer và consumer span.

Không tự nhét PII, token, email hoặc nội dung request vào baggage. Baggage được truyền qua nhiều service và có thể mở rộng blast radius dữ liệu.

### 5.3. Trace sampling có thể làm thiếu bằng chứng

Head sampling có thể loại trace ngay từ đầu; tail sampling có thể phụ thuộc collector và chính sách. Trace không tìm thấy không chứng minh request không xảy ra. Ghi sampling rate/policy, retention và telemetry gaps khi diễn giải.

### 5.4. Dùng exemplar và trace links

Nếu metrics backend hỗ trợ exemplar, một điểm bất thường trên histogram có thể liên kết tới trace đại diện. Từ incident dashboard, người trực nên mở được trace có lỗi hoặc latency cao trong đúng time window, sau đó đi tới logs theo trace_id/span_id.

### 5.5. Trace query cần tiêu chí

Ví dụ truy vấn khái niệm:

```text
service.name = "checkout-api"
AND deployment.environment = "production"
AND span.status = "ERROR"
AND start_time within incident_time_window
AND duration > latency_threshold
```

Cú pháp cụ thể tùy Tempo, Jaeger, Elastic APM hoặc backend khác. Ghi query/filter cùng time range để người nhận tái lập.

## 6. Correlation IDs và context propagation

### 6.1. Không nhầm các loại ID

| ID | Phạm vi |
|---|---|
| **incident_id** | Incident response record |
| **event_id** | Một alert/log/event được phát |
| **alert_fingerprint** | Nhóm tín hiệu lặp |
| **trace_id** | Một distributed request trace |
| **span_id** | Một operation trong trace |
| **request_id** | Một request/application interaction |
| **business_transaction_id** | Một giao dịch nghiệp vụ |
| **deployment_id/change_id** | Một lần thay đổi |
| **correlation_key** | Khóa gom các evidence liên quan |

Không thay trace_id bằng incident_id. Một incident có thể có hàng triệu trace; một trace có thể được tạo trước khi incident được khai báo.

### 6.2. Context propagation qua async boundaries

Với queue/event bus, producer nên ghi trace context và message identity vào metadata/header được cho phép. Consumer tạo span mới và link với context producer. Nếu hệ thống không thể giữ trace context xuyên suốt, dùng business transaction ID và event ID làm liên kết bổ sung.

### 6.3. Incident context không nên bị nhúng cứng vào mọi request

Không nhất thiết phải truyền incident_id vào mọi request production. Có thể liên kết sau bằng time window, service, deployment, trace exemplars và event correlation. Nếu inject incident ID bằng feature flag/header để điều tra, cần kiểm soát scope, expiry và privacy.

## 7. Deployment và change history: nối triệu chứng với thay đổi

### 7.1. Các loại change cần thu thập

- Application release/build/version;
- Config/secret reference rotation;
- Feature flag change;
- Database migration/schema change;
- Infrastructure/IaC change;
- Network, DNS, certificate hoặc routing change;
- Autoscaling/capacity policy;
- Dependency/provider change;
- Scheduled maintenance;
- Manual operation và rollback.

Không chỉ tìm deployment code. Một thay đổi config hoặc feature flag có thể gây impact dù binary không đổi.

### 7.2. Metadata tối thiểu cho change event

| Field | Mục đích |
|---|---|
| **change_id** | ID duy nhất |
| **service/environment/region** | Phạm vi |
| **artifact_version** | Build/image/package |
| **source_revision** | Commit/tag |
| **pipeline_run_id** | CI/CD execution |
| **started_at/completed_at** | Thời điểm rollout |
| **effective_at** | Khi traffic thực sự dùng change |
| **actor/approver** | Người hoặc automation chịu trách nhiệm |
| **change_type** | Deploy/config/flag/schema/infra |
| **rollout_strategy** | Canary/blue-green/rolling |
| **rollout_state** | Pending/in progress/succeeded/failed/rolled back |
| **rollback_ref** | Liên kết rollback nếu có |

Giữ cả pipeline timestamps và runtime evidence như pod version, config revision hoặc feature flag evaluation. Pipeline success không chứng minh mọi instance đã nhận version mới.

### 7.3. Change correlation không chứng minh causality

Một deployment xảy ra trước incident là tương quan thời gian, chưa phải nguyên nhân. Kiểm tra phiên bản mới có mặt ở instance/region bị ảnh hưởng không; symptom bắt đầu theo rollout wave nào; instance không nhận change có bị ảnh hưởng không; rollback/canary có làm symptom thay đổi không; dependency/config/traffic cũng thay đổi cùng lúc không; có evidence độc lập ủng hộ cơ chế lỗi không.

Ghi giả thuyết và độ tin cậy, không kết luận “deployment gây incident” chỉ vì hai mốc gần nhau.

## 8. Service map và dependency context

### 8.1. Bản đồ luồng request

Một incident có thể bắt đầu ở gateway nhưng nguyên nhân nằm ở identity, database, queue hoặc provider. Service map giúp xác định upstream/downstream và blast radius.

```mermaid
flowchart LR
    U["User journey"] --> G["API Gateway"]
    G --> C["Checkout API"]
    C --> I["Identity"]
    C --> P["Payment service"]
    C --> D["Orders DB"]
    C --> Q["Event queue"]
    Q --> W["Order worker"]
    W --> S["Shipment provider"]
    P --> X["External payment provider"]
```

Sơ đồ cần phản ánh version và environment thực tế. Dependency tĩnh trong catalog có thể khác traffic path thực tế; dùng trace/service graph để kiểm chứng.

### 8.2. Link từ incident tới dependency evidence

Với mỗi dependency quan trọng, cung cấp health/SLI dashboard; error/latency log query; trace/service graph; change history; owner/on-call; runbook/fallback; region/cluster scope.

Khi dependency không có telemetry, ghi rõ visibility gap thay vì coi dependency khỏe.

### 8.3. Phân biệt symptom owner và cause owner

Service báo lỗi có thể chỉ là nơi nhận tác động. Incident record nên có affected service, suspected dependency và confirmed cause riêng. Không chuyển ownership của incident chỉ vì trace cho thấy một downstream span lỗi.

## 9. Timeline liên kết dashboard, logs, traces và changes

### 9.1. Mỗi mốc nên có evidence reference

Timeline không chỉ ghi “latency tăng” mà nên có timestamp và timezone; observation/action/decision type; actor/source; service/environment/region; query/dashboard/trace/deployment reference; correlation IDs; confidence hoặc trạng thái xác minh; kết quả và next action.

### 9.2. Ví dụ timeline

```yaml
timeline:
  - at: "2026-12-01T10:14:22Z"
    type: observation
    summary: "Checkout 5xx vượt ngưỡng"
    source: "alert:evt-7b21"
    evidence:
      dashboard_ref: "dash:checkout-overview"
      log_query_ref: "query:checkout-5xx"
  - at: "2026-12-01T10:16:10Z"
    type: observation
    summary: "Trace cho thấy payment dependency tăng latency"
    source: "responder"
    evidence:
      trace_ref: "trace:4bf92f3577b34da6a3ce929d0e0e4736"
      service_graph_ref: "graph:checkout-production"
  - at: "2026-12-01T10:20:00Z"
    type: hypothesis
    summary: "Kiểm tra rollout payment adapter"
    source: "incident-commander"
    evidence:
      change_ref: "change:deploy-2026-12-01-1040"
    confidence: "unconfirmed"
```

Đây là dữ liệu giả lập. Không dùng trace ID hoặc change reference mẫu để truy cập hệ thống thật.

### 9.3. Ghi rõ hypothesis và conclusion

Dùng state như unconfirmed, supported, rejected, confirmed hoặc taxonomy nội bộ. Ghi evidence nào đã hỗ trợ/loại bỏ giả thuyết. Khi kết luận thay đổi, giữ lịch sử thay vì ghi đè nhận định cũ.

## 10. Tạo evidence bundle khi khai báo incident

### 10.1. Bundle ban đầu

Khi tạo incident, tự động đính kèm các link có độ tin cậy cao:

1. Service overview dashboard;
2. Journey-specific dashboard;
3. Error/latency log query trong time window;
4. Representative trace hoặc trace search;
5. Service map/dependency view;
6. Recent deployments/config/feature flags;
7. Alert payload/fingerprint;
8. Runbook và owner/on-call reference.

Không nên tự động đính kèm hàng trăm trace hoặc hàng GB log. Chọn representative examples và giữ truy vấn có thể mở rộng.

### 10.2. Bundle phải được cập nhật khi scope thay đổi

Khi incident mở rộng region/service/tenant, thêm evidence phù hợp và ghi thời điểm. Khi mitigation hoặc rollback diễn ra, thêm dashboard before/after, change record và trace sample. Khi incident chuyển monitoring, tạo evidence link cho validation window.

### 10.3. Evidence bundle không thay thế source of truth

Incident system lưu reference và timeline; telemetry backend vẫn là nguồn log/trace/metric gốc. Nếu cần bảo toàn evidence cho postmortem/audit, snapshot/export phải theo retention và legal/security policy, có checksum/metadata và quyền truy cập.

## 11. Thiết kế deep links có thể tái lập

### 11.1. Dashboard link template

Một template khái niệm có thể chứa:

```text
dashboard_ref
  + dashboard_uid
  + from_utc
  + to_utc
  + service
  + environment
  + region
  + selected_panels
  + timezone
```

Lưu các tham số riêng bên cạnh URL. Khi dashboard platform thay đổi, có thể tái tạo link.

### 11.2. Log query reference

Lưu datasource/index/tenant scope; query text hoặc query ID; start/end time; service/version/region filters; result limit/sort order; redaction policy; query author/source và timestamp.

Nếu query chứa user identifier, hạn chế access và tránh đặt trực tiếp trong URL có thể bị lưu ở browser history/referrer.

### 11.3. Trace reference

Lưu trace backend, trace ID, time range, service filters, span status, sampling context và link tới logs. Trace có thể hết retention; với incident nghiêm trọng, cân nhắc evidence snapshot theo policy.

### 11.4. Deployment reference

Lưu change ID, pipeline run, artifact digest, commit SHA, environment/region, rollout phase, effective time và rollback. Không chỉ lưu link tới trang release tổng hợp không thể phân biệt instance nào đã nhận artifact.

## 12. Query mẫu cho điều tra

Các query dưới đây minh họa cách thu hẹp dữ liệu. Field và syntax phải điều chỉnh theo backend thật.

### 12.1. PromQL: error ratio theo service

```promql
sum(rate(http_server_requests_total{service="checkout-api",status=~"5.."}[5m]))
/
sum(rate(http_server_requests_total{service="checkout-api"}[5m]))
```

Query cần lọc environment/region và xử lý trường hợp denominator bằng 0. Metric names/labels phải theo instrumentation của tổ chức.

### 12.2. LogQL: lỗi theo trace

```logql
{service_name="checkout-api", environment="production"}
  | json
  | severity_text = "ERROR"
  | trace_id != ""
```

Dùng time range và limit. Nếu log không có trace context, điều tra propagation gap và request correlation.

### 12.3. SQL: change history gần thời điểm incident

```sql
SELECT
    change_id,
    service_name,
    environment,
    region,
    change_type,
    artifact_version,
    started_at,
    completed_at,
    effective_at,
    rollout_state
FROM deployment_change_history
WHERE service_name = :service_name
  AND environment = :environment
  AND effective_at >= :window_start
  AND effective_at < :window_end
ORDER BY effective_at;
```

Đây là query đọc trên change catalog giả định. Cần xác minh effective_at phản ánh rollout thực tế và timezone thống nhất; không dùng SQL này để thay đổi deployment state.

## 13. Bảo toàn evidence và retention

### 13.1. Link sống và snapshot có mục đích khác nhau

Link tới dashboard/log/trace giúp điều tra tương tác; snapshot giữ một bản evidence tại thời điểm incident. Snapshot hữu ích khi telemetry có retention ngắn; query/dashboard có thể thay đổi; incident liên quan audit/compliance; cần so sánh trước/sau mitigation; nguồn có nguy cơ bị ghi đè hoặc mất.

Không snapshot mọi dữ liệu mặc định. Chỉ lưu phần cần thiết theo policy, giảm thiểu dữ liệu nhạy cảm.

### 13.2. Evidence manifest

Một manifest nên ghi evidence ID, source system, reference/URI, query/filter, time range, captured_at, checksum nếu có, content/schema version, retention class, classification, access policy, creator và incident ID.

### 13.3. Immutability và chain of custody

Với evidence có ý nghĩa pháp lý/security, giữ bản gốc hoặc snapshot trong kho kiểm soát, hạn chế sửa/xóa, ghi mọi access/export và xác minh checksum. Phân biệt bản gốc, bản đã redacted và bản phân tích. Không chỉnh sửa evidence gốc để “làm sạch” trước khi lưu.

### 13.4. Retention và expiry

Link có thể hết hạn do backend retention hoặc permission. Incident record nên thể hiện link health/expiry, retention class và evidence owner. Khi incident kéo dài hơn telemetry retention, cần snapshot đúng policy trước khi nguồn tự xóa.

## 14. Security, privacy và access control

### 14.1. Least privilege và audience

Incident responders cần truy cập nhanh, nhưng không phải ai trong bridge cũng được đọc mọi log/trace. Áp dụng role theo incident role, service/domain, data classification và environment. Có break-glass access theo quy trình, thời hạn và audit.

### 14.2. PII và secret redaction

Trước khi đưa evidence vào incident record, redact access token, cookie, password, API key; hạn chế email, phone, address, customer payload; dùng pseudonymous tenant/customer reference khi đủ; tránh query URL chứa thông tin nhạy cảm; kiểm tra trace attributes và baggage; giới hạn export/download và retention.

### 14.3. Link validation

Không tự động mở URL từ alert payload mà chưa xác thực domain/allowlist. Chặn link giả mạo, redirect ra ngoài hoặc link chứa credential. Ưu tiên internal resource ID được resolver đáng tin cậy chuyển thành URL.

### 14.4. Audit access

Ghi actor, incident ID, evidence ID, action (view/export/share), timestamp, purpose và result theo policy. Việc mở evidence trong incident không nên tạo quyền truy cập vĩnh viễn.

## 15. Automation workflow: enrich incident với evidence

### 15.1. Luồng enrichment

```mermaid
sequenceDiagram
    participant A as Alert gateway
    participant I as Incident system
    participant C as Context service
    participant O as Observability
    participant R as Release catalog
    A->>I: Create or update incident
    I->>C: Resolve service, owner, region, time window
    C->>O: Build dashboard, log and trace references
    C->>R: Find changes in incident window
    O-->>C: Evidence references + freshness
    R-->>C: Deployment/change references
    C-->>I: Append evidence bundle
    I->>I: Record source, timestamp and access class
```

Enrichment có thể chạy sau incident creation để tránh chặn paging. Nếu enrichment lỗi, incident vẫn phải được tạo và người trực phải thấy trạng thái evidence_enrichment_pending.

### 15.2. Idempotency và refresh

Dùng incident ID + evidence type + query fingerprint + time window làm khóa cập nhật phù hợp. Refresh link khi scope/time window đổi; không tạo link duplicate mỗi lần alert lặp. Giữ lịch sử bundle và timestamp cập nhật.

### 15.3. Không để enrichment làm nghẽn paging

Paging là critical path; dashboard/log/trace enrichment thường có thể chạy async. Đặt timeout cho từng connector, concurrency limit và circuit breaker. Nếu telemetry backend chậm, vẫn dispatch page với context tối thiểu và báo link enrichment pending.

## 16. Failure modes khi liên kết evidence

| Failure | Triệu chứng | Cách xử lý |
|---|---|---|
| Clock skew | Log/trace/change lệch thứ tự | Ghi source timestamp, ingestion time, clock confidence |
| Missing trace context | Không nối được service spans | Kiểm tra propagation, tạo request/business correlation |
| Sampling gap | Không tìm thấy trace lỗi | Ghi sampling policy; dùng logs/metrics khác |
| Stale dashboard | Panel phẳng hoặc chậm | Hiển thị last sample/ingestion freshness |
| Link expiry | 404/permission denied | Lưu stable reference/query và evidence snapshot theo policy |
| Wrong environment | Link mở staging thay vì production | Validate service/environment/region labels |
| High-cardinality query | Query quá chậm hoặc tốn tài nguyên | Narrow scope, limit, pre-aggregate |
| Deployment timestamp ambiguity | Change time không khớp effective rollout | Lấy runtime version/rollout phase |
| Access denied | Responder không xem được evidence | Role-based resolver và break-glass audit |
| Sensitive payload | PII/secret lộ trong URL/log | Redaction, link to controlled store, revoke/rotate nếu cần |
| Enrichment backend outage | Incident thiếu evidence links | Async retry, fallback context và visible pending state |

Không biến evidence enrichment failure thành incident creation failure. Nhưng nếu evidence cần thiết cho security/data incident, phải có escalation để khôi phục khả năng truy cập.

## 17. Đánh giá chất lượng evidence

### 17.1. Sáu thuộc tính

- **Relevant:** liên quan đúng service, symptom và hypothesis;
- **Time-aligned:** nằm trong time window và timezone đã xác định;
- **Traceable:** có source, ID, creator và timestamp;
- **Reproducible:** query/filter đủ để mở lại hoặc tái tạo;
- **Fresh/complete enough:** telemetry có coverage và freshness được hiểu;
- **Protected:** quyền, redaction, retention và audit phù hợp.

### 17.2. Confidence không đến từ số lượng link

Mười dashboard không liên quan không tốt hơn một dashboard đúng scope. Một trace mẫu có thể hữu ích nhưng không đại diện cho toàn bộ traffic nếu sampling bias. Một deployment link gần thời điểm incident chỉ hỗ trợ giả thuyết, không tự chứng minh causality.

### 17.3. Evidence gap cần được ghi thành công việc

Nếu thiếu trace context, service owner, change history hoặc log retention, tạo action có owner và deadline. Không lấp gap bằng suy đoán.

## 18. Chỉ số vận hành cho evidence correlation

| Metric | Ý nghĩa | Cách dùng |
|---|---|---|
| **Evidence bundle coverage** | Tỷ lệ incident có đủ loại evidence bắt buộc | Theo severity/service tier |
| **Link open success** | Link mở đúng resource và filter | Phân biệt lỗi auth với link sai |
| **Context enrichment latency** | Thời gian thêm context vào incident | Không làm chậm paging critical path |
| **Trace correlation coverage** | Tỷ lệ request quan trọng có trace context | Theo service/journey |
| **Log correlation coverage** | Tỷ lệ error log có trace/request/service fields | Phát hiện instrumentation gaps |
| **Change attribution coverage** | Tỷ lệ service có deployment/config history liên kết | Bao gồm config/flag/schema/infra |
| **Evidence freshness** | Độ trễ từ event tới telemetry queryable | Phân biệt ingest delay với service recovery |
| **Expired evidence rate** | Link hết hạn khi incident/postmortem cần dùng | Cải thiện retention/snapshot policy |
| **Sensitive data findings** | Evidence có PII/secret ngoài policy | Theo dõi redaction controls |
| **Time-to-first-useful-context** | Thời gian responder mở được evidence có ích đầu tiên | Đánh giá trải nghiệm điều tra |

Không tối ưu coverage bằng cách tạo link rỗng hoặc gắn dashboard chung. Chất lượng link và khả năng sử dụng mới là mục tiêu.

## 19. Mẫu evidence bundle cho incident

YAML minh họa:

```yaml
incident_id: INC-EXAMPLE-042
service: checkout-api
environment: production
region_scope: [ap-southeast]
time_window:
  start: "2026-12-01T10:00:00Z"
  end: "2026-12-01T11:20:00Z"
  timezone: UTC

correlation:
  alert_fingerprint: "checkout-api:5xx:ap-southeast"
  request_ids: ["request-reference-1"]
  trace_ids: ["trace-reference-1"]
  change_ids: ["change-reference-1"]

evidence:
  - type: dashboard
    source: observability
    reference: "dashboard-ref:checkout-overview"
    filters:
      service: checkout-api
      environment: production
      region: ap-southeast
    captured_at: "2026-12-01T10:22:00Z"
    freshness: current
    access_class: incident-responders

  - type: log_query
    source: log-platform
    reference: "query-ref:checkout-errors"
    query_version: "v3"
    captured_at: "2026-12-01T10:23:00Z"
    access_class: restricted

  - type: trace
    source: tracing-platform
    reference: "trace-ref:representative-failure"
    sampling_context: "sampled"
    captured_at: "2026-12-01T10:24:00Z"

  - type: deployment
    source: release-catalog
    reference: "change-ref:deploy-1040"
    effective_at: "2026-12-01T10:08:00Z"
    rollout_state: completed

unknowns:
  - "Effective version on one region not yet verified"
  - "Trace sampling coverage for failed requests"

evidence_owner: incident-scribe
last_refreshed_at: "2026-12-01T10:25:00Z"
```

Trong hồ sơ thật, reference phải resolve được, filter phải tương ứng nguồn, thời gian phải có timezone và access class phải được enforcement.

## 20. Mã giả tạo evidence links

```text
incident = load_incident(incident_id)
window = derive_incident_time_window(incident.timeline)

context = resolve_service_environment_region(incident)
if context.incomplete:
    append_evidence_gap(incident, context.missing_fields)

dashboard_refs = build_dashboard_links(context, window)
log_refs = build_scoped_log_queries(context, window)
trace_refs = build_trace_search_or_exemplars(context, window)
change_refs = find_deploy_config_flag_schema_changes(context, window)

for ref in dashboard_refs + log_refs + trace_refs + change_refs:
    validate_source_and_access(ref)
    validate_scope_and_time_filter(ref)
    redact_sensitive_query_fields(ref)
    append_evidence_reference(incident, ref)

record_enrichment_status_and_source_versions(incident)
```

Mã giả mô tả logic, không phải code production. Mỗi connector cần timeout, retry, idempotency, permission check, audit và fallback.

## 21. Tám tình huống luyện tập

### Tình huống A — Dashboard link mở sai region

**Quan sát:** Incident ở ap-southeast nhưng link mặc định mở dashboard us-east.

**Xử lý:** Kiểm tra filter/variable, service identity và region mapping; sửa evidence reference có audit; giữ link cũ trong timeline nếu đã được dùng để đưa ra quyết định.

### Tình huống B — Log có lỗi nhưng không có trace ID

**Quan sát:** Error logs có request ID nhưng trace backend không tìm thấy trace.

**Xử lý:** Xác minh sampling và propagation; tìm bằng request/business ID; ghi instrumentation gap thay vì kết luận request không tồn tại.

### Tình huống C — Trace cho thấy downstream chậm

**Quan sát:** Checkout span chờ payment dependency, nhưng không rõ deployment nào liên quan.

**Xử lý:** Mở trace/service graph, so effective rollout theo region, kiểm tra version runtime và provider metrics. Ghi deployment là hypothesis tới khi có bằng chứng cơ chế.

### Tình huống D — Link telemetry hết hạn giữa incident

**Quan sát:** Incident kéo dài qua thời gian retention của trace backend.

**Xử lý:** Snapshot evidence cần thiết theo policy, giữ manifest/checksum/access metadata; không tải toàn bộ trace store.

### Tình huống E — Enrichment làm chậm paging

**Quan sát:** Incident creation chờ dashboard và release catalog trả lời, khiến page trễ.

**Xử lý:** Dispatch page bằng context tối thiểu; chạy enrichment async; hiển thị pending và retry theo timeout.

### Tình huống F — Alert payload chứa PII

**Quan sát:** URL query chứa email và customer token được copy vào incident record.

**Xử lý:** Redact, hạn chế access, đánh giá exposure theo security policy, revoke/rotate credential nếu cần; cập nhật gateway filter.

### Tình huống G — Deployment gần incident nhưng không phải nguyên nhân

**Quan sát:** Rollout vừa xong; trace cho thấy lỗi DNS ở dependency khác.

**Xử lý:** Ghi giả thuyết deployment đã bị bác bỏ bằng evidence; liên kết DNS change/telemetry; không quy kết theo thời gian đơn thuần.

### Tình huống H — Dashboard phẳng vì telemetry ngừng ingest

**Quan sát:** Error graph về 0 đồng thời last sample đã cũ.

**Xử lý:** Kiểm tra ingestion health, monitor-of-monitoring và raw source; đánh dấu dashboard stale; không dùng graph phẳng làm bằng chứng recovery.

## 22. Diễn tập và postmortem

### 22.1. Sáu bài tabletop

**Bài tập A — Incident thiếu time window.** Nhóm nhận log, trace và deployment timestamp không đồng bộ; phải lập canonical timeline và ghi clock confidence.

**Bài tập B — Một incident có nhiều region.** Nhóm tạo dashboard/log/trace links riêng theo region, giữ một incident ID và xác định thời điểm rollout thực tế.

**Bài tập C — Trace sampling bỏ mất lỗi.** Nhóm dùng logs, metrics và request IDs để điều tra; ghi rõ sampling gap.

**Bài tập D — Deployment gần incident.** Nhóm kiểm tra runtime version, rollout phase, unaffected instances và rollback outcome trước khi kết luận causality.

**Bài tập E — Evidence link chứa PII.** Nhóm redaction, access control, audit và cách giữ evidence an toàn.

**Bài tập F — Telemetry backend unavailable.** Nhóm tiếp tục paging/incident creation với context tối thiểu, buffer enrichment và tạo evidence gap action.

### 22.2. Câu hỏi postmortem

- Incident record có canonical time window và timezone không?
- Dashboard links có đúng service/environment/region và filter không?
- Logs có service/version/trace/request fields ổn định không?
- Trace context có propagate qua HTTP và async boundaries?
- Sampling policy có làm thiếu evidence đại diện?
- Deployment history có config/flag/schema/infra changes và effective time?
- Correlation link có bị hiểu nhầm là causality?
- Evidence bundle có source, creator, timestamp, query và access class?
- Telemetry freshness/retention có được thể hiện?
- PII/secrets có bị lộ qua query, baggage hoặc incident ticket?
- Enrichment có làm chậm page critical path?
- Link expiry và evidence snapshot có được xử lý trước khi postmortem?

Hành động cải tiến nên có owner, deadline và tiêu chí nghiệm thu: semantic conventions, trace propagation, service catalog/change catalog, dashboard deep links, incident evidence API, query templates, retention/snapshot policy, redaction/access controls và test failure injection. Tập trung cải thiện hệ thống và khả năng quan sát, không quy lỗi cho cá nhân.

## 23. Checklist triển khai

- [ ] Incident có canonical time window, timezone và source timestamps.
- [ ] Mỗi evidence link có service, environment, region, filter và time range.
- [ ] Dashboard bao phủ service, user journey, dependency, data và change context.
- [ ] Dashboard thể hiện last sample/ingestion freshness.
- [ ] Logs có structured fields, service version, request/trace correlation và redaction.
- [ ] Query logs có scope, limit, datasource và time range.
- [ ] Trace context propagate qua sync/async boundaries theo policy.
- [ ] Trace sampling/retention được hiểu và ghi trong evidence.
- [ ] Deployment history gồm code, config, feature flag, schema và infrastructure changes.
- [ ] Runtime effective time được xác minh; pipeline success không thay thế runtime evidence.
- [ ] Correlation ID được phân biệt với causality.
- [ ] Timeline tách observation, action, decision và outcome.
- [ ] Evidence bundle có source, reference, query, captured_at, access class và owner.
- [ ] Evidence snapshot/manifest/checksum được lưu theo retention/legal policy.
- [ ] Link được validate domain, scope, permission và expiry.
- [ ] PII/secrets được redacted; trace baggage không chứa dữ liệu nhạy cảm.
- [ ] Enrichment chạy async và không chặn paging critical path.
- [ ] Connector có timeout, retry, idempotency, circuit breaker và fallback.
- [ ] Evidence gaps có owner, deadline và escalation.
- [ ] Dashboard, log, trace và deployment links được thử trong tabletop/canary.
- [ ] Postmortem dùng evidence có thể tái lập và giữ lại giả thuyết đã bị bác bỏ.

**Ghi nhớ:** Liên kết incident với dashboard, logs, traces và deployment history là tạo một đường đi có thể kiểm chứng từ **triệu chứng → phạm vi → hành vi request → thay đổi → quyết định → kết quả**. Chuẩn hóa thời gian và context, giữ link đúng scope, ghi rõ sampling/freshness, bảo vệ dữ liệu và bảo toàn evidence. Link tốt giúp responder điều tra nhanh; evidence có nguồn gốc, giới hạn và lịch sử mới giúp tổ chức học được điều gì thực sự đã xảy ra.
