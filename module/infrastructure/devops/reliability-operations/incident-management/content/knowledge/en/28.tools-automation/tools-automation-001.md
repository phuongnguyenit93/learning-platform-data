# Thiết kế luồng từ cảnh báo đến gọi trực, tạo sự cố và ghi hồ sơ

Một cảnh báo chỉ có giá trị khi nó đưa đúng tín hiệu tới đúng người, đúng thời điểm và để lại đủ bằng chứng cho việc ứng cứu. Nếu alert không được phân nhóm, một lỗi hạ tầng có thể tạo hàng nghìn page; nếu routing sai, người trực không nhận được thông báo; nếu hệ thống paging chỉ ghi nhận “đã gửi” mà không kiểm tra acknowledgement, incident có thể bị bỏ mặc; nếu công cụ tạo ticket nhưng không lưu timeline, quyết định và tác động, đội sẽ phải ghép lại sự kiện từ nhiều nơi sau khi sự cố kết thúc.

Bài thuộc chương **Công cụ và tự động hóa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu là thiết kế một luồng vận hành có thể kiểm soát từ phát hiện tới hồ sơ sự cố: nhận alert, chuẩn hóa và đánh giá tín hiệu, tương quan/deduplicate, xác định severity, gọi đúng on-call, xử lý acknowledgement và escalation, tạo/cập nhật incident record, ghi timeline/evidence, thông báo đúng nhóm và bàn giao cho Incident Commander.

> **Nguyên tắc:** Tự động hóa phải làm cho phản ứng nhanh hơn và có thể kiểm chứng. Một page đã gửi không có nghĩa người trực đã nhận; một incident ticket đã tạo không có nghĩa incident đã được chỉ huy; một webhook thành công không chứng minh hồ sơ đầy đủ. Mỗi bước cần trạng thái, owner, correlation ID, timeout, retry policy, audit và đường xử lý khi thất bại.

Tên công cụ, payload, severity, ngưỡng và thời gian trong bài là ví dụ huấn luyện. Chúng không phải cấu hình production hay chính sách của tổ chức. Các tích hợp PagerDuty/Opsgenie, Grafana/Prometheus, Datadog, ServiceNow/Jira hoặc chat/ITSM có API và semantics khác nhau; hãy dùng connector, quyền, schema và runbook đã được tổ chức phê duyệt.

## 1. Phân biệt signal, alert, page và incident

Bốn khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Signal** | Dữ liệu quan sát được từ hệ thống | Error rate tăng, queue age cao, probe thất bại |
| **Alert** | Quy tắc/đánh giá cho biết signal cần được chú ý | Error rate vượt ngưỡng trong 5 phút |
| **Page/notification** | Thông báo cần người có trách nhiệm phản hồi | Gọi primary on-call, gửi push/SMS |
| **Incident** | Sự kiện cần phối hợp ứng cứu có owner, trạng thái và hồ sơ | Checkout không xử lý được payment trên một region |

Một alert có thể chỉ cần ticket hoặc thông báo trong giờ làm việc; một alert khác phải page ngay. Nhiều alert có thể thuộc cùng một incident. Một incident cũng có thể được khai báo bởi người trực dù chưa có alert tự động.

Không tự động tạo incident nghiêm trọng cho mọi alert. Cần policy xác định khi nào cảnh báo chỉ được ghi nhận, khi nào cần page, khi nào cần tạo incident và khi nào cần mở bridge.

## 2. Kiến trúc luồng end-to-end

### 2.1. Các thành phần chính

- **Monitoring/telemetry:** thu thập metrics, logs, traces, synthetic checks và events.
- **Alert evaluator:** đánh giá threshold, anomaly, duration, missing data và alert state.
- **Event gateway/normalizer:** xác thực nguồn, chuẩn hóa schema, timestamp, service và environment.
- **Correlation/deduplication:** gom alert cùng nguyên nhân, suppress duplicate và xử lý flapping.
- **Policy engine:** ánh xạ severity, paging criteria, maintenance window và routing.
- **On-call/paging platform:** tra lịch trực, gửi page, theo dõi acknowledgement, escalation.
- **Incident management/ITSM:** tạo incident ID, state, owner, timeline, task và liên kết evidence.
- **Chat/bridge/communications:** tạo kênh ứng cứu và gửi thông báo theo audience.
- **Audit/observability:** lưu event lifecycle, quyết định, kết quả tích hợp và lỗi automation.

```mermaid
flowchart TD
    A["Metrics / Logs / Traces / Synthetic"] --> B["Alert evaluator"]
    B --> C["Event gateway + schema validation"]
    C --> D["Normalize + enrich"]
    D --> E["Correlate / deduplicate / suppress"]
    E --> F["Severity + routing policy"]
    F --> G{"Human response required?"}
    G -->|"No"| H["Record / dashboard / ticket"]
    G -->|"Yes"| I["On-call paging"]
    I --> J{"Acknowledged before timeout?"}
    J -->|"No"| K["Escalate to next responder"]
    K --> I
    J -->|"Yes"| L["Create or update incident"]
    H --> L
    L --> M["Timeline / evidence / owner"]
    M --> N["Bridge / communications / response"]
    N --> O["Resolve / review / automation feedback"]
```

Sơ đồ mô tả logic chung. Một số tổ chức tạo incident trước khi page; một số page trước rồi tạo incident khi người trực acknowledge. Chọn thứ tự theo yêu cầu audit, độ trễ và khả năng chịu lỗi; bảo đảm không mất sự kiện nếu một hệ thống tích hợp tạm thời unavailable.

### 2.2. Luồng phải có correlation xuyên suốt

Mỗi alert/event cần giữ các định danh phù hợp: source event ID, alert fingerprint, correlation/group key, service ID, environment, incident ID, paging session ID, trace ID và change/deployment ID nếu có.

Không dùng một ID duy nhất cho mọi mục đích. Event ID định danh một lần phát; fingerprint định danh một nhóm tín hiệu; incident ID định danh sự kiện ứng cứu; paging session ID định danh vòng gọi trực.

## 3. Xác định alert nào cần gọi trực

### 3.1. Alert theo symptom và impact

Ưu tiên cảnh báo thể hiện tác động người dùng hoặc nguy cơ mất an toàn dịch vụ: tỷ lệ request thất bại, checkout/payment lỗi, latency vượt SLO, synthetic journey thất bại, queue age đe dọa deadline nghiệp vụ, dữ liệu sai/lệch, replication hoặc backup không đáp ứng yêu cầu phục hồi, bảo mật/tenant isolation bị ảnh hưởng.

Metric nội bộ như CPU 85% có thể là tín hiệu chẩn đoán nhưng chưa chắc cần page nếu người dùng không bị ảnh hưởng và còn headroom. Ngược lại, một synthetic payment journey thất bại có thể cần page dù CPU và memory bình thường.

### 3.2. Phân biệt alert actionable và alert informational

| Loại | Đặc điểm | Hành động |
|---|---|---|
| **Page-worthy** | Tác động hiện tại hoặc nguy cơ gần, cần người phản ứng ngoài giờ | Page theo severity/on-call policy |
| **Ticket-worthy** | Cần điều tra nhưng chưa cần đánh thức người trực | Tạo task/ticket, gán giờ làm việc |
| **Informational** | Thay đổi trạng thái hoặc tín hiệu tham khảo | Dashboard/log/event stream |
| **Security-critical** | Có dấu hiệu compromise, data exposure hoặc access violation | Route theo security incident policy |
| **Data-integrity critical** | Mất/trùng/sai dữ liệu hoặc recovery risk trọng yếu | Page data owner/incident response theo policy |

Không đánh thức on-call vì mọi warning. Nhưng cũng không hạ một cảnh báo integrity/security xuống informational chỉ vì availability vẫn tốt.

### 3.3. Alert cần có hành động rõ

Mỗi rule nên chỉ ra: điều gì đã xảy ra; dịch vụ và phạm vi; vì sao cần chú ý; tác động/khả năng tác động; ai phản ứng; runbook nào mở; điều kiện acknowledge/resolve; điều kiện escalation. Nếu không có hành động hoặc owner, xem lại chất lượng alert.

## 4. Chuẩn hóa event trước khi áp policy

### 4.1. Schema tối thiểu

Một event chuẩn hóa nên có:

| Field | Mục đích |
|---|---|
| **event_id** | ID duy nhất của lần phát |
| **source** | Monitoring/observability system |
| **event_type** | Alert firing, resolved, heartbeat, security signal |
| **occurred_at** | Thời điểm nguồn ghi nhận |
| **received_at** | Thời điểm gateway nhận |
| **service** | Service catalog ID/name |
| **environment** | Production, staging, development |
| **region** | Vùng/cluster/zone liên quan |
| **severity_hint** | Mức nguồn gợi ý, chưa nhất thiết là mức cuối |
| **fingerprint** | Khóa ổn định để deduplicate |
| **correlation_key** | Nhóm các alert có khả năng cùng incident |
| **summary** | Mô tả ngắn |
| **description** | Triệu chứng và context |
| **labels** | Team, tenant tier, component, SLO |
| **runbook_ref** | Hướng dẫn ứng cứu |
| **dashboard_ref** | Bằng chứng quan sát |
| **trace/change_ref** | Liên kết trace hoặc deployment/change |
| **source_status** | Firing, resolved, unknown |

Không đưa password, token, secret, dữ liệu cá nhân nhạy cảm hoặc payload khách hàng vào summary/labels. Gửi reference có kiểm soát thay vì sao chép dữ liệu thô.

### 4.2. Timestamp và thứ tự

Giữ timestamp từ nguồn cùng timezone/UTC, đồng thời ghi received_at để tính ingestion delay. Event có thể đến trễ hoặc sai thứ tự; không dùng thời điểm gateway nhận thay cho thời điểm xảy ra. Nếu nguồn clock không đáng tin, ghi độ tin cậy và dùng sequence/offset khi có.

### 4.3. Xác thực webhook/API

Gateway cần xác minh nguồn bằng cơ chế phù hợp: signed request, mTLS, OAuth/service identity hoặc secret rotation theo nền tảng. Kiểm tra timestamp/signature/replay protection, schema version, content type và payload size. Không tin mọi trường severity/service do client gửi nếu client không phải authority.

## 5. Enrichment: thêm context để người trực hành động

Trước routing, bổ sung từ service catalog/CMDB hoặc cấu hình đã phê duyệt:

- Service owner và on-call team;
- Business criticality và service tier;
- Dependency/parent service;
- Region, cluster và environment;
- SLO/error budget và user journey liên quan;
- Change/deployment gần thời điểm alert;
- Runbook, dashboard, logs/traces;
- Security/data classification;
- Maintenance/suppression policy;
- Primary và secondary escalation path.

Nếu không tìm thấy service owner hoặc runbook, đừng silently route về một team ngẫu nhiên. Đưa event vào fallback queue/incident coordinator và tạo cảnh báo về catalog gap.

## 6. Correlation, grouping và deduplication

### 6.1. Ba mục tiêu khác nhau

- **Deduplication:** loại bỏ nhiều bản sao của cùng một event/fingerprint.
- **Grouping/correlation:** gom các alert khác nhau có cùng nguyên nhân hoặc cùng incident.
- **Suppression:** tạm không page vì maintenance, parent outage hoặc policy đã xác định.

Ví dụ một database outage có thể tạo alert connection failures ở 20 service. Deduplicate từng alert fingerprint không đủ; cần correlation theo dependency/region/time window để nhận ra một incident có nhiều triệu chứng.

### 6.2. Chọn fingerprint ổn định

Fingerprint có thể dựa trên rule ID, service, environment, region, resource identity và alert dimensions ổn định. Tránh đưa biến động như request ID, pod UID thay đổi liên tục hoặc timestamp chính xác vào fingerprint nếu mục tiêu là gom cùng lỗi.

Nếu fingerprint quá rộng, hai lỗi khác nhau bị gộp; quá hẹp, một lỗi tạo hàng trăm page. Kiểm thử với lịch sử alert và các tình huống lỗi độc lập.

### 6.3. Grouping không được che mất blast radius

Một incident group cần giữ danh sách child alerts, affected services/regions/tenants, earliest/latest timestamp và trạng thái từng alert. Khi blast radius mở rộng, severity và incident scope phải được đánh giá lại. Group không phải lý do để bỏ các triệu chứng độc lập hoặc data/security signals.

### 6.4. Flapping và hysteresis

Một alert bật/tắt liên tục có thể tạo page storm. Dùng evaluation window, for-duration, clear threshold khác firing threshold (hysteresis), cooldown và stable recovery window. Không delay page nghiêm trọng chỉ để giảm noise. Flapping cần được ghi nhận vì có thể là dấu hiệu instability.

## 7. Severity mapping và quyết định paging

### 7.1. Severity cần dựa trên impact

Một mapping minh họa:

| Mức | Tác động | Hành động |
|---|---|---|
| **SEV1** | Nhiều người dùng/critical journey ngừng hoạt động, data loss/security impact nghiêm trọng | Page ngay primary và escalation theo policy; tạo incident cấp cao |
| **SEV2** | Một phần đáng kể dịch vụ suy giảm, workaround hạn chế | Page primary; tạo/cập nhật incident |
| **SEV3** | Tác động nhỏ hoặc giới hạn, có workaround | Ticket/on-call notification theo giờ và policy |
| **SEV4** | Informational hoặc rủi ro thấp | Ghi nhận, dashboard, backlog |

Đây là ví dụ, không thay thế severity matrix của tổ chức. Alert source chỉ gửi severity_hint; policy engine có thể nâng/hạ dựa trên service tier, user impact, data/security classification và incident context.

### 7.2. Tín hiệu nâng severity

- Critical journey thất bại ở nhiều region;
- Số tenant/user bị ảnh hưởng tăng;
- Data integrity, payment, identity hoặc security impact;
- Không có workaround;
- RTO/RPO hoặc compliance deadline có nguy cơ bị miss;
- Nhiều dependency cùng thất bại;
- Incident kéo dài hoặc mitigation không hiệu quả.

### 7.3. Severity không phải priority của ticket

Severity mô tả mức tác động/khẩn cấp; priority giúp sắp xếp công việc theo thời gian và nguồn lực. Không dùng priority thấp để che severity cao hoặc để SLA ticket thay thế quy trình incident.

## 8. Routing đến đúng on-call

### 8.1. Routing keys

Ưu tiên tra theo service catalog và ownership hiện hành:

1. Service ID + environment;
2. Owning team;
3. Service tier/criticality;
4. Region/timezone;
5. Primary/secondary schedule;
6. Domain specialist (database, network, security, data);
7. Fallback incident commander/coordinator.

Tránh hard-code tên cá nhân trong alert rule. Lịch trực thay đổi; routing nên tham chiếu team/schedule ID trong paging platform.

### 8.2. Primary, secondary và escalation

Một escalation policy cần xác định primary on-call và thời gian chờ acknowledgement; secondary hoặc team lead tiếp theo; specialist escalation (DBA/security/network); incident commander/duty manager khi severity cao; executive/business escalation theo impact; điều kiện kết thúc vòng page hoặc tiếp tục escalation.

Escalation timeout phải theo policy, không tự chọn một con số chung cho mọi severity.

### 8.3. Không để fallback mất người chịu trách nhiệm

Nếu schedule rỗng, team không tồn tại hoặc API paging lỗi, tạo một automation failure alert tới fallback channel/central duty owner. Ghi incident record là routing_unresolved; không đánh dấu page thành công chỉ vì HTTP request được gửi tới gateway.

## 9. Acknowledgement, timeout và escalation loop

### 9.1. Các trạng thái page

| State | Ý nghĩa |
|---|---|
| **CREATED** | Paging request đã được tạo |
| **DISPATCHED** | Đã gửi qua ít nhất một channel |
| **DELIVERED** | Provider báo đã chuyển tới endpoint/device theo khả năng của họ |
| **ACKNOWLEDGED** | Người trực chủ động xác nhận |
| **REJECTED/REASSIGNED** | Người nhận chuyển hoặc từ chối theo workflow |
| **ESCALATED** | Đã chuyển cấp tiếp theo |
| **RESOLVED/CANCELLED** | Page được đóng theo điều kiện rõ |

DELIVERED không đồng nghĩa con người đã đọc. ACKNOWLEDGED cũng không đồng nghĩa incident đã được xử lý.

### 9.2. Acknowledgement phải có actor và timestamp

Lưu responder ID/team, timestamp, channel, paging session, incident ID và acknowledgement note. Nếu acknowledge bằng bot hoặc API, phân biệt system acknowledgment với human acknowledgment.

### 9.3. Escalation loop có giới hạn

Nếu chưa có human acknowledgement trước timeout, gọi cấp tiếp theo. Giới hạn retry/escalation theo policy để tránh loop vô hạn. Khi tất cả responder không phản hồi, tạo alert về escalation failure và gọi fallback duty manager. Không tự coi incident resolved khi không còn người được gọi.

### 9.4. Acknowledge nhưng không nhận ownership

Một responder có thể xác nhận đã nhận page nhưng cần chuyển giao. Workflow phải hỗ trợ reassignment/handoff với owner mới, reason và timestamp. Nếu chỉ có ACK nhưng không có người chịu trách nhiệm, incident có nguy cơ bị bỏ trống.

## 10. Tạo incident record tự động

### 10.1. Khi nào tạo incident?

Có thể tạo incident ngay khi policy xác định SEV1/SEV2 hoặc khi nhiều alert cùng nhóm vượt ngưỡng. Một số alert chỉ tạo ticket. Dù chọn cách nào, phải có rule tránh tạo nhiều incident cho cùng correlation key.

Tạo record sớm giúp giữ timeline và evidence; nhưng cần cho phép update severity/scope khi điều tra có thêm thông tin.

### 10.2. Trường hồ sơ tối thiểu

| Field | Nội dung |
|---|---|
| **incident_id** | ID duy nhất từ incident system |
| **title** | Service + symptom + scope |
| **state** | Triggered, acknowledged, investigating, mitigating, monitoring, resolved |
| **severity** | Severity đã được policy/IC xác định |
| **source_alerts** | Alert IDs và fingerprints |
| **correlation_key** | Nhóm alert |
| **service/environment/region** | Phạm vi |
| **detected_at/declared_at** | Mốc thời gian |
| **commander/owner** | IC và incident lead |
| **on_call_history** | Page, ACK, escalation, reassignment |
| **impact/unknowns** | User/business/data impact và phần chưa biết |
| **runbook/dashboard/evidence** | Liên kết phục vụ điều tra |
| **timeline** | Event, decision, action, observation |
| **communications** | Audience, message reference và thời điểm |
| **resolution/hand_off** | Cách khống chế, xác nhận, residual work |

### 10.3. Tạo một lần, cập nhật nhiều lần

Dùng idempotency key/correlation key để API retry không tạo incident trùng. Nếu incident đã tồn tại, append alert mới và cập nhật affected scope. Không ghi đè title/severity/owner đã được IC xác nhận bằng dữ liệu stale từ alert source.

## 11. Ghi timeline và evidence tự động

### 11.1. Timeline là chuỗi sự kiện có nguồn

Tối thiểu ghi alert fired/resolved và source event ID; event received/normalized/correlated; severity decision và policy version; page created/dispatched/delivered/acknowledged; escalation/reassignment; incident created/updated; commander/owner assigned; runbook action bắt đầu/kết thúc; mitigation/rollback/failover; metric observation và user impact update; communication sent; monitoring/resolution/handoff decision.

### 11.2. Phân biệt observation, action và decision

Một log “restarted service” không nói ai phê duyệt hay vì sao. Timeline tốt phân biệt:

- **Observation:** điều gì được nhìn thấy và từ nguồn nào;
- **Action:** thao tác nào được thực hiện, bởi ai;
- **Decision:** ai quyết định, dựa trên evidence nào và trade-off gì;
- **Outcome:** kết quả sau hành động, cách xác minh.

Không tự động ghi nhận action thành công nếu chỉ có request accepted; cần kết quả từ hệ thống thực thi hoặc người xác minh.

### 11.3. Bảo toàn evidence

Giữ dashboard/trace/log query references, deployment/change IDs, alert payload hash, event IDs và runbook version. Link phải có quyền truy cập và retention phù hợp. Tránh sao chép log nhạy cảm vào ticket có audience rộng.

## 12. Tích hợp các công cụ: chọn pattern phù hợp

### 12.1. Webhook/API trực tiếp

Phù hợp khi cần độ trễ thấp và tích hợp đơn giản. Cần xử lý authentication, schema validation, retry, timeout, idempotency, rate limit và versioning. Một HTTP 2xx chỉ chứng minh endpoint nhận request theo semantics của nó.

### 12.2. Event bus/queue

Phù hợp khi cần buffering, decoupling và retry. Cần consumer group, partitioning, ordering, dead-letter queue, replay policy, event retention và monitoring lag. Queue không tự giải quyết duplicate hoặc business ordering.

### 12.3. Integration platform/iPaaS

Có thể kết nối monitoring, paging, ITSM, chat và CMDB. Cần quản lý version workflow, credentials, error branch, replay, audit và ownership. Không để workflow no-code trở thành logic quan trọng mà không có review, test và change control.

### 12.4. Direct integration hay middleware?

| Tiêu chí | Direct integration | Gateway/event bus/iPaaS |
|---|---|---|
| Độ trễ | Thường thấp hơn | Có thêm hop/buffer |
| Coupling | Cao hơn giữa hai hệ thống | Thấp hơn, schema chung |
| Retry/queue | Từng bên phải tự triển khai | Có thể tập trung |
| Correlation | Dễ phân tán | Có thể chuẩn hóa |
| Failure isolation | Phụ thuộc client | Tốt hơn nếu thiết kế đúng |
| Vận hành | Ít thành phần | Cần vận hành middleware |

Chọn theo độ tin cậy, criticality, volume, audit và khả năng vận hành. Không thêm middleware nếu chỉ tạo thêm điểm lỗi mà không giải quyết vấn đề cụ thể.

## 13. Ví dụ payload event chuẩn hóa

Ví dụ JSON minh họa cho alert gateway:

```json
{
  "event_id": "evt-7b21",
  "event_type": "ALERT_FIRING",
  "occurred_at": "2026-12-01T10:14:22Z",
  "received_at": "2026-12-01T10:14:23Z",
  "source": "observability-platform",
  "schema_version": "1.2",
  "service": "checkout-api",
  "environment": "production",
  "region": "ap-southeast",
  "severity_hint": "SEV2",
  "fingerprint": "checkout-api:5xx:ap-southeast",
  "correlation_key": "checkout-api:production:ap-southeast",
  "summary": "Checkout 5xx rate above threshold",
  "description": "5xx rate exceeded the service threshold for the configured evaluation window.",
  "labels": {
    "team": "payments-platform",
    "journey": "checkout",
    "slo": "checkout-availability"
  },
  "runbook_ref": "runbook://checkout/5xx",
  "dashboard_ref": "dashboard://checkout/production",
  "change_ref": "deploy-2026-12-01-1040",
  "source_status": "FIRING"
}
```

Payload thực cần schema validation, size limit, signature/authentication và policy về dữ liệu nhạy cảm. URL/reference cần được kiểm tra để tránh đưa link giả hoặc truy cập vượt quyền vào incident record.

## 14. Ví dụ policy mapping và routing

YAML sau là cấu hình minh họa để thảo luận, không phải file cấu hình có thể áp dụng trực tiếp:

```yaml
policy_version: incident-routing-v1

defaults:
  unknown_service_action: route_to_incident_coordinator
  unknown_severity_action: create_triage_ticket
  maintenance_requires_owner: true

rules:
  - match:
      environment: production
      service_tier: critical
      alert_class: user_journey_failure
    decision:
      severity: SEV1
      page_schedule: critical-platform-primary
      escalation_schedule:
        - critical-platform-secondary
        - duty-incident-commander
      create_incident: true
      create_bridge: true

  - match:
      environment: production
      alert_class: elevated_error_rate
      impact_scope: limited
    decision:
      severity: SEV2
      page_schedule: owning-team-primary
      escalation_schedule:
        - owning-team-secondary
      create_incident: true
      create_bridge: policy_based

  - match:
      environment: production
      alert_class: low_risk_warning
    decision:
      severity: SEV4
      page: false
      create_ticket: true

controls:
  dedupe_window: "Policy-defined"
  max_escalation_rounds: "Policy-defined"
  retry_budget: "Policy-defined"
  audit_all_decisions: true
  preserve_child_alerts: true
```

Policy cần thứ tự ưu tiên rõ khi nhiều rule match, cách xử lý conflict, versioning, approver và test case. Không để một rule tổng quát vô tình ghi đè rule security/data-critical.

## 15. Tự động hóa phải có guardrails

### 15.1. Fail-safe cho routing và incident creation

- Không tạo page nếu event không xác thực;
- Không bỏ event chỉ vì incident API tạm lỗi;
- Dùng retry có backoff/jitter và idempotency;
- Đưa lỗi không thể retry vào DLQ/quarantine;
- Có fallback route khi service/team không rõ;
- Không đóng incident khi alert source gửi resolved nhưng IC chưa xác nhận;
- Không hạ severity tự động nếu policy yêu cầu human decision;
- Không mở rộng audience của communication ngoài quyền.

### 15.2. Maintenance window và suppression

Maintenance suppression phải có owner, service/region scope, start/end, change reference và expiry. Không dùng suppression vô thời hạn. Alert security, data integrity hoặc customer-impact có thể cần bypass maintenance suppression theo policy.

### 15.3. Circuit breaker và chống page storm

Nếu paging provider lỗi hoặc downstream đang quá tải, dùng queue/buffer, circuit breaker và fallback. Group/dedupe theo correlation nhưng vẫn giữ child alerts. Có ngưỡng phát hiện alert storm và page storm; khi kích hoạt, gọi incident coordinator để xử lý thay vì im lặng drop toàn bộ alert.

### 15.4. Human-in-the-loop

Tự động hóa phù hợp cho việc phân loại, enrichment, paging, tạo record, mở kênh và ghi evidence. Các quyết định như nâng/hạ severity trọng yếu, failover, rollback, disable feature, data repair, customer notification và incident closure có thể cần người phê duyệt theo policy.

Không dùng automation để thực hiện hành động phá hủy hoặc thay đổi dữ liệu chỉ dựa trên một alert đơn lẻ.

## 16. Security, access và audit

### 16.1. Least privilege

Tách identity cho alert gateway, paging integration, incident API, chat bot và runbook executor. Mỗi identity chỉ có quyền cần thiết: tạo/cập nhật incident, gửi page, append timeline hoặc đọc service catalog. Không dùng một admin token chung cho toàn bộ workflow.

### 16.2. Secret handling

Lưu secret trong secret manager/vault của tổ chức; rotate và revoke; không ghi token vào workflow export, logs, ticket hay chat; giới hạn ai có thể xem payload; dùng signed webhook hoặc mTLS khi phù hợp.

### 16.3. Audit trail

Lưu actor/system identity, action, target, timestamp, policy/workflow version, request/correlation ID, result và error. Audit cần append-only hoặc bảo vệ chống sửa theo policy. Có thể phân biệt automation actor với human actor trong incident timeline.

### 16.4. Privacy và data minimization

Alert payload thường chứa URL, customer ID, query hoặc log excerpt. Chỉ đưa thông tin tối thiểu vào paging/ticket; dùng link tới kho có access control; redaction PII/secrets; retention phù hợp; tránh gửi thông tin nhạy cảm qua SMS/push.

## 17. Xử lý lỗi tích hợp và tính bền vững

### 17.1. Failure matrix

| Điểm lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Monitoring không phát event | Không có alert/page | Heartbeat/monitor-of-monitoring |
| Gateway từ chối schema | Event không được xử lý | Quarantine, schema error alert, owner |
| Correlation store unavailable | Duplicate/ungrouped alert | Degraded policy, durable queue |
| Paging API timeout | Không biết page đã tạo chưa | Retry idempotent, query trạng thái trước khi tạo lại |
| Schedule không có responder | Page không được route | Fallback duty owner và routing incident |
| Incident API unavailable | Không tạo/cập nhật hồ sơ | Buffer event, retry, local durable record |
| Chat integration lỗi | Thiếu bridge/notification | Fallback bridge procedure, vẫn giữ incident ID |
| Audit sink lỗi | Mất khả năng truy vết | Durable spool/queue, alert automation failure |

### 17.2. Exactly-once không nên được giả định

Webhook có thể gửi lại khi timeout dù phía nhận đã xử lý. API create incident có thể thành công nhưng response mất. Cần idempotency key hoặc query-by-correlation trước retry. Event bus có thể giao at-least-once; consumer cần dedupe.

### 17.3. Outbox/inbox pattern

Nếu tạo incident và ghi event nội bộ cần cùng một transaction, outbox giúp ghi state + event nguyên tử trong database rồi publisher gửi đi. Consumer dùng inbox/dedupe để tránh áp cùng event nhiều lần. Khi hệ thống ngoài không hỗ trợ transaction chung, reconciliation vẫn cần thiết.

## 18. Kiểm thử workflow trước production

### 18.1. Unit và contract tests

Kiểm tra schema valid/invalid, severity mapping, unknown service fallback, fingerprint stability, correlation, maintenance suppression, policy precedence, retry/idempotency, event version và payload redaction.

### 18.2. Integration tests

Dùng sandbox/test tenant để xác minh alert firing tạo đúng page; đúng on-call schedule được chọn; acknowledge dừng escalation; timeout chuyển cấp đúng; incident tạo đúng một lần; alert liên quan được append vào cùng incident; timeline ghi event/action/decision; alert resolved không tự đóng incident sai policy; API/provider lỗi được retry và quarantine đúng; audit ghi được cả automation và human action.

### 18.3. Failure injection và tabletop

Thử webhook timeout sau khi server đã nhận; paging provider trả 429/500; incident API mất kết nối; responder không ACK; service catalog thiếu owner; alert flapping; hàng nghìn alert cùng fingerprint; maintenance window hết hạn; clock skew; event đến trễ; audit sink unavailable.

Đánh giá cả phản ứng kỹ thuật và khả năng người trực hiểu được điều gì đang xảy ra.

### 18.4. Canary rollout

Triển khai đầu tiên cho một service/team có owner và runbook rõ. So sánh page precision, duplicate incident, routing latency, acknowledgement và timeline completeness với quy trình cũ. Mở rộng khi rollback/fallback đã được thử.

## 19. Chỉ số đánh giá chất lượng automation

| Metric | Cách hiểu | Cảnh báo diễn giải |
|---|---|---|
| **Alert-to-page latency** | Từ alert đủ điều kiện tới page dispatch | Không tính bằng thời gian human response |
| **Page delivery rate** | Tỷ lệ page được provider xác nhận giao | Không đồng nghĩa được người đọc |
| **Human acknowledgement time** | Từ page tới human ACK | Cần phân biệt auto-ACK |
| **Escalation success rate** | Tỷ lệ timeout được chuyển cấp đúng | Cần đo responder thực sự nhận |
| **Incident creation success** | Tỷ lệ incident record được tạo/cập nhật đúng | HTTP 2xx không đủ nếu record sai |
| **Duplicate incident rate** | Tỷ lệ incident trùng cho cùng một sự kiện | Cần correlation window và ground truth |
| **Alert precision/actionability** | Tỷ lệ page có hành động và impact thực | Không tối ưu bằng cách che cảnh báo |
| **Timeline completeness** | Tỷ lệ mốc quan trọng có actor/time/evidence | Không chỉ đếm số log |
| **Automation failure rate** | Lỗi gateway/paging/ITSM/chat/audit | Phân loại lỗi tạm thời và cấu hình |
| **MTTA/MTTR** | Theo định nghĩa vận hành của tổ chức | Không thay thế data correctness hay user impact |

Không tối ưu riêng tốc độ page nếu làm tăng false positive. Cần cân bằng tốc độ, độ chính xác, coverage, chất lượng hồ sơ và tải trực.

## 20. Incident record mẫu

YAML minh họa hồ sơ được tạo và cập nhật bởi incident management workflow:

```yaml
incident_id: INC-2026-EXAMPLE-042
title: "Checkout API elevated 5xx in production"
state: investigating
severity: SEV2

classification:
  source: observability-platform
  alert_fingerprint: "checkout-api:5xx:ap-southeast"
  correlation_key: "checkout-api:production:ap-southeast"
  policy_version: incident-routing-v1

scope:
  service: checkout-api
  environment: production
  region: ap-southeast
  affected_journeys: [checkout]
  impact_status: under_assessment

timestamps:
  first_observed_at: "2026-12-01T10:14:22Z"
  event_received_at: "2026-12-01T10:14:23Z"
  page_dispatched_at: "2026-12-01T10:14:25Z"
  human_acknowledged_at: "2026-12-01T10:15:02Z"
  incident_created_at: "2026-12-01T10:15:04Z"

ownership:
  on_call_team: payments-platform
  responder: "responder-reference"
  incident_commander: pending

paging:
  paging_session_id: "page-session-reference"
  state: acknowledged
  escalation_level: primary
  attempts: 1

evidence:
  runbook_ref: "runbook://checkout/5xx"
  dashboard_ref: "dashboard://checkout/production"
  source_event_ids: [evt-7b21]
  change_ref: "deploy-2026-12-01-1040"

timeline:
  - at: "2026-12-01T10:14:22Z"
    type: alert_fired
    actor: observability-platform
    evidence_ref: evt-7b21
  - at: "2026-12-01T10:14:25Z"
    type: page_dispatched
    actor: paging-automation
    evidence_ref: page-session-reference
  - at: "2026-12-01T10:15:02Z"
    type: human_acknowledged
    actor: responder-reference

unknowns:
  - "Affected tenant count"
  - "Whether recent deployment is causal"

communications:
  next_update_due: "Theo cadence của incident policy"
  audience: internal-responders
```

Không đưa dữ liệu mẫu vào production. Hồ sơ thật cần timezone, actor identity, evidence reference, quyền truy cập, policy version và audit đầy đủ.

## 21. Mã giả điều phối alert-to-incident

```text
event = receive_webhook_or_stream_message()

if not authenticate_source(event):
    quarantine_and_audit("unauthenticated_event")
    stop

normalized = validate_schema_and_normalize(event)
if normalized.invalid:
    quarantine_and_notify_gateway_owner()
    stop

enriched = add_service_catalog_and_runbook_context(normalized)
group = correlate_and_deduplicate(enriched)

decision = evaluate_severity_and_routing_policy(group)

if decision.suppressed:
    record_suppression_reason_and_expiry()
    stop

if decision.requires_page:
    page = create_or_get_idempotent_page(group, decision.schedule)
    monitor_human_ack(page)

    if not acknowledged_before_policy_timeout(page):
        escalate_to_next_responder_or_fallback(page)

incident = create_or_update_incident_by_correlation_key(group)
append_alerts_paging_history_and_evidence(incident)
ensure_owner_and_commander_assignment(incident)
notify_approved_audience(incident)
record_every_transition_and_integration_result()
```

Mã giả mô tả logic; không phải code production. Mỗi bước cần timeout, retry, idempotency, error handling, audit và quyền riêng.

## 22. Tám tình huống luyện tập

### Tình huống A — Một outage tạo 500 alert

**Quan sát:** Nhiều service báo connection failure cùng lúc, cùng phụ thuộc database cluster.

**Xử lý:** Correlate theo dependency/region/time window, giữ child alerts, tạo một incident group và đánh giá blast radius. Không drop alert chỉ để giảm page volume.

### Tình huống B — Page đã dispatch nhưng không ai acknowledge

**Quan sát:** Provider báo delivered, nhưng không có human ACK trước timeout.

**Xử lý:** Escalate theo schedule, ghi từng attempt/actor/time, gọi fallback nếu schedule lỗi. Không đánh dấu incident đã có owner chỉ từ trạng thái delivered.

### Tình huống C — Incident API timeout sau khi đã tạo record

**Quan sát:** Gateway timeout và không biết record có được tạo hay chưa.

**Xử lý:** Query theo idempotency/correlation key trước retry; nếu tồn tại thì append/update; nếu chưa tồn tại thì retry có kiểm soát. Tránh tạo hai incident.

### Tình huống D — Service catalog thiếu owner

**Quan sát:** Alert hợp lệ nhưng service ID không map được team.

**Xử lý:** Route fallback incident coordinator, ghi routing_unresolved và tạo action sửa catalog. Không chọn team dựa trên tên alert.

### Tình huống E — Alert flapping trong maintenance

**Quan sát:** Alert bật/tắt trong change window; suppression sắp hết hạn.

**Xử lý:** Kiểm tra owner, scope và expiry; giữ security/data-integrity bypass theo policy; ghi suppression reason; khi hết hạn đánh giá lại trạng thái hiện tại thay vì phát lại mọi event cũ.

### Tình huống F — Severity hint thấp nhưng data integrity nghiêm trọng

**Quan sát:** Monitoring gửi warning nhưng reconciliation phát hiện payment ledger mismatch.

**Xử lý:** Policy data-integrity nâng routing/severity theo impact; gọi data owner/IC; không tin severity_hint từ nguồn duy nhất.

### Tình huống G — Paging provider lỗi

**Quan sát:** API trả 429/5xx, retry có thể tạo duplicate page.

**Xử lý:** Dùng idempotency/query status, backoff, queue bền vững và fallback channel; phát automation failure alert; giữ event để replay sau.

### Tình huống H — Alert resolved nhưng incident chưa được xác minh

**Quan sát:** Metric trở lại bình thường nhưng customer journey vẫn thất bại và timeline còn action mở.

**Xử lý:** Cập nhật alert state, không tự đóng incident; IC yêu cầu end-to-end validation, monitoring window và residual handoff.

## 23. Checklist triển khai

- [ ] Mỗi alert có owner, action, severity hint, runbook và evidence link.
- [ ] Schema event có event ID, fingerprint, correlation key, timestamp và service identity.
- [ ] Webhook/API được xác thực, chống replay và giới hạn payload.
- [ ] Service catalog có owner, tier, dependency và fallback route.
- [ ] Correlation/dedupe giữ child alerts và không che blast radius.
- [ ] Flapping/hysteresis/maintenance suppression có policy, owner và expiry.
- [ ] Severity mapping dựa trên impact, data/security criticality và service tier.
- [ ] Routing tham chiếu schedule/team ID, không hard-code cá nhân.
- [ ] Page lifecycle phân biệt dispatched, delivered và human acknowledged.
- [ ] Timeout/escalation/fallback có giới hạn và được kiểm thử.
- [ ] Incident creation/update idempotent theo correlation key.
- [ ] Hồ sơ có owner, state, source alerts, scope, timeline, evidence và unknowns.
- [ ] Observation/action/decision/outcome được ghi riêng với actor/time.
- [ ] Integration có retry, backoff, DLQ, circuit breaker và durable buffering.
- [ ] Automation có least privilege, secret rotation, audit và privacy controls.
- [ ] Hành động rủi ro cao có human approval theo policy.
- [ ] Workflow được contract/integration/failure-injection tested trước rollout.
- [ ] Dashboard đo alert-to-page, human ACK, escalation, duplicate incident và timeline completeness.
- [ ] Có fallback khi monitoring, paging, ITSM, chat hoặc audit sink unavailable.
- [ ] Có owner bảo trì rule, schedule, service catalog, runbook và policy version.

**Ghi nhớ:** Luồng tốt không dừng ở việc phát một page. Nó phải **xác thực và chuẩn hóa alert, tương quan tín hiệu, chọn severity, route theo ownership, xác nhận con người đã nhận, escalation khi cần, tạo hoặc cập nhật đúng một incident và lưu timeline/evidence có thể truy vết**. Tự động hóa nhanh nhưng thiếu acknowledgement, owner, audit hoặc fallback chỉ chuyển lỗi từ hệ thống sang quy trình ứng cứu.
