# Catalog sai chủ sở hữu hoặc hiển thị trạng thái nguồn đã cũ

Service catalog là điểm khám phá và tra cứu quan trọng của Internal Developer Platform (IDP). Developer dùng catalog để tìm service, biết ai chịu trách nhiệm, xem quan hệ phụ thuộc, tìm repository, tài liệu vận hành và hiểu service đang ở giai đoạn nào. Platform team và operator dựa vào catalog để định tuyến support, review ownership, quản lý lifecycle và điều tra sự cố. Khi catalog gán sai owner hoặc hiển thị trạng thái cũ, người dùng có thể liên hệ nhầm team, gửi thay đổi sai nơi, hiểu nhầm service đã sẵn sàng hoặc bỏ lỡ một rủi ro đang xảy ra.

Hai lỗi này thường xuất hiện cùng nhau nhưng có nguyên nhân khác nhau. **Sai chủ sở hữu** xảy ra khi trường owner không phản ánh người hoặc team thực sự chịu trách nhiệm tại thời điểm hiện tại. **Trạng thái nguồn đã cũ (stale source status)** xảy ra khi catalog hiển thị trạng thái được đồng bộ từ repository, deployment system, runtime hoặc provider nhưng dữ liệu đó không còn phản ánh trạng thái mới nhất. Một record có thể đúng về mặt cú pháp nhưng sai về mặt vận hành.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, catalog cần được xem là một sản phẩm dữ liệu có owner, contract, freshness expectation và quy trình sửa lỗi. Catalog không nhất thiết là nguồn sự thật cho mọi field. Nó thường tổng hợp dữ liệu từ service owner, source control, CI/CD, runtime, identity directory và các hệ thống vận hành. Vì vậy, thiết kế tốt phải xác định nguồn có thẩm quyền theo từng field, thể hiện độ mới của dữ liệu và cung cấp đường xử lý khi các nguồn mâu thuẫn.

## Catalog sai gây ra những hậu quả gì?

Catalog sai không chỉ là vấn đề giao diện. Metadata được dùng trong nhiều workflow tự động và quyết định vận hành.

- Incident được gửi tới team cũ hoặc một cá nhân đã rời service.
- Developer mất thời gian tìm người có thể duyệt quyền, quota hoặc thay đổi production.
- Security review bị bỏ sót vì service gắn sai owner hoặc sai lifecycle.
- Service đã ngừng hoạt động vẫn được hiển thị như đang được hỗ trợ.
- Service đang degraded vẫn hiển thị trạng thái khỏe mạnh do health signal không được cập nhật.
- Dependency map thiếu hoặc sai khiến blast radius bị đánh giá thấp.
- Chi phí và quota được phân bổ vào cost center không còn chịu trách nhiệm.
- Automation tạo quyền, secret binding hoặc policy exception theo owner cũ.
- Audit không xác định được ai chịu trách nhiệm cho một thay đổi.
- Onboarding và self-service bị chậm vì developer phải xác minh metadata thủ công.

Ví dụ, service orders-api đã chuyển từ team-commerce sang team-order-platform sau một lần tái cấu trúc. Repository CODEOWNERS và deployment manifest đã được cập nhật, nhưng catalog vẫn ghi owner team-commerce. Khi có incident lúc nửa đêm, alert được gửi vào kênh cũ; team mới không nhận được thông tin kịp thời. Nếu catalog còn được dùng để phê duyệt production access, sai owner có thể dẫn tới quyết định truy cập sai thẩm quyền.

Một tình huống khác: deployment controller đã báo rollout thất bại, nhưng catalog vẫn hiển thị lần deploy gần nhất thành công từ hôm trước. Developer nhìn trạng thái “Ready” cũ và tiếp tục điều tra sai hướng. Vấn đề không phải catalog phải thay thế hệ thống monitoring; vấn đề là catalog phải thể hiện đúng nguồn, thời điểm và ý nghĩa của trạng thái đang hiển thị.

## Phân biệt các loại dữ liệu trong catalog

Một lỗi thiết kế phổ biến là dùng một field status cho nhiều khái niệm. Service có thể đang ở lifecycle production, runtime đang degraded, deployment mới nhất failed và API endpoint vẫn trả lời một phần request. Đây là các chiều khác nhau.

### Ownership, lifecycle, desired state, observed state và health

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Ownership | Ai chịu trách nhiệm? | team-order-platform |
| Lifecycle | Service đang ở giai đoạn nào? | experimental, production, deprecated |
| Desired state | Hệ thống được yêu cầu ở trạng thái nào? | replicas=3, version 2.4 |
| Observed state | Controller/provider quan sát thấy gì? | 2/3 replicas Ready |
| Operational health | Service có đáp ứng tiêu chí vận hành không? | degraded, healthy, unavailable |
| Deployment status | Lần rollout gần nhất kết thúc ra sao? | succeeded, failed, in progress |
| Source freshness | Dữ liệu được cập nhật lần cuối khi nào? | observed 2 phút trước |

Không nên suy ra lifecycle production từ việc workload đang chạy; một preview environment cũng có thể có pod healthy. Cũng không nên suy ra service healthy từ việc deployment succeeded; ứng dụng có thể lỗi sau khi rollout hoàn tất.

### Trạng thái lifecycle không phải trạng thái runtime

Lifecycle thường thay đổi theo quyết định của owner và quy trình quản trị: experimental, active, production, deprecated, retired. Runtime state thay đổi theo hoạt động của hệ thống: pending, provisioning, ready, degraded, failed, unavailable.

Một service đã deprecated vẫn có thể đang chạy và cần support cho tới ngày retire. Một service production có thể đang unavailable. Catalog nên lưu các chiều này riêng biệt, đặt tên rõ và chỉ hiển thị một trạng thái tổng hợp nếu có rule xác định, có thể giải thích.

### Desired state không phải observed state

Desired state là điều người vận hành hoặc controller muốn hệ thống đạt. Observed state là điều controller quan sát được ở provider. Hai trạng thái có thể khác nhau trong quá trình reconcile.

Ví dụ desired replicas=4 nhưng observed ready replicas=3. Catalog nên hiển thị rollout/provisioning hoặc degraded theo policy, không tự gắn Ready chỉ vì manifest mong muốn có bốn replicas.

## Xác định source of truth theo từng field

Không có một hệ thống duy nhất nên được coi là nguồn sự thật cho mọi catalog field. Cần xác định source of truth theo domain và field.

| Field | Nguồn có thẩm quyền thường gặp | Catalog giữ vai trò |
|---|---|---|
| Service owner/team | Service catalog governance hoặc ownership directory được tổ chức chỉ định | Projection có validation |
| Individual maintainer | Team directory/identity group | Hiển thị danh sách đã đồng bộ |
| Repository URL | Source control hoặc service registration workflow | Discovery reference |
| Lifecycle | Service owner theo policy và approval | Current lifecycle projection |
| Desired runtime config | Git/IaC hoặc platform API | Link/reference và snapshot |
| Deployment result | CI/CD hoặc delivery controller | Recent deployment projection |
| Runtime health | Health monitor/runtime controller | Summary có timestamp |
| Cloud resource state | Provider API/controller | Observed resource summary |
| Cost allocation | Billing/FinOps source và ownership mapping | Cost view |
| Security findings | Security scanner/policy service | Finding summary và link tới source |
| Documentation link | Documentation repository/catalog metadata | Discovery reference |

Tổ chức có thể chọn nguồn khác nhau tùy kiến trúc. Điều quan trọng là không để nhiều hệ thống cùng có quyền sửa một field mà không có quy tắc giải quyết conflict.

### Field ownership và write authority

Mỗi field quan trọng cần có:

- Owner chịu trách nhiệm về semantics.
- System of record.
- Ai được phép ghi.
- Cách thay đổi hợp lệ.
- Validation rule.
- Sync direction.
- Freshness expectation.
- Cách xử lý khi source unavailable.
- Audit requirement.

Ví dụ owner có thể được cập nhật qua catalog registration workflow nhưng chỉ người thuộc team hoặc approver được ủy quyền mới được thay đổi. Runtime health chỉ được cập nhật bởi health integration đã xác thực; developer không thể tự đặt service thành healthy bằng cách sửa annotation.

### Không dùng một field làm fallback cho mọi thứ

Nếu owner không tìm thấy, không nên tự gán team mặc định như platform-team rồi coi record hợp lệ. Giá trị fallback có thể khiến incident routing sai. Tốt hơn là hiển thị “owner chưa xác minh”, tạo data quality finding và gửi yêu cầu tới service registration owner hoặc governance queue.

Tương tự, nếu không nhận được health update, không nên giữ nguyên “healthy” vô thời hạn. Cần đánh dấu signal stale hoặc unknown theo freshness policy.

## Vì sao owner trong catalog bị sai?

Sai ownership có thể phát sinh trong cả quy trình khởi tạo lẫn thay đổi vòng đời.

### Nguyên nhân ở thời điểm tạo service

- Template sinh owner mặc định nhưng developer không thay.
- Owner được nhập bằng tên tự do, không kiểm tra team tồn tại.
- Repository được tạo trước khi team ownership được thiết lập.
- Service được fork từ template của team khác và giữ lại metadata cũ.
- Một cá nhân được gán làm owner duy nhất thay vì team chịu trách nhiệm.
- Catalog ingest owner từ file cấu hình không có validation.
- API nhận owner ID nhưng không kiểm tra caller có quyền gán team đó.

### Nguyên nhân khi ownership thay đổi

- Team đổi tên hoặc hợp nhất nhưng mapping cũ không được cập nhật.
- Service chuyển team nhưng repository, catalog và alert routing cập nhật ở các thời điểm khác nhau.
- Người owner rời tổ chức hoặc chuyển nhóm.
- Team bị giải thể mà không có transfer plan cho service.
- Ownership được cập nhật trong directory nhưng sync job thất bại.
- Team nhận service chưa xác nhận trách nhiệm.
- Catalog có nhiều bản ghi trùng và chỉ một bản được cập nhật.
- Một workflow migration thay owner ID nhưng không cập nhật references.

### Nguyên nhân ở mô hình dữ liệu

- Owner lưu dưới dạng display name thay vì stable team identifier.
- Không phân biệt owning team, supporting team và individual contact.
- Một field owner bị dùng đồng thời cho code review, incident routing và cost allocation.
- Không có effective date hoặc ownership history.
- Team ID bị tái sử dụng hoặc alias cũ không được quản lý.
- Catalog không kiểm tra team membership và lifecycle.
- API cho phép owner rỗng hoặc arbitrary string.

### Nguyên nhân ở quy trình quản trị

- Không có owner cho chính service catalog.
- Không có định kỳ attestation xác nhận ownership.
- Không có SLA xử lý record owner missing.
- Team không biết họ được gán ownership khi service được tạo.
- Ownership transfer không có checklist và approval.
- Không đo số service orphaned hoặc owner resolution failure.

## Vì sao trạng thái nguồn bị cũ?

Stale status thường liên quan tới đồng bộ bất đồng bộ giữa catalog và hệ thống phát sinh trạng thái.

### Lỗi event delivery

- Webhook bị mất, bị retry quá lâu hoặc bị provider ngừng gửi.
- Consumer queue bị backlog.
- Event handler crash khi parse schema mới.
- Event bị dead-letter nhưng không có alert.
- Duplicate hoặc out-of-order event làm state bị ghi lùi.
- Consumer checkpoint được commit trước khi projection được lưu.
- Event được ingest nhưng lỗi khi cập nhật catalog.

### Lỗi polling và API integration

- Polling job dừng hoặc chạy chậm hơn lịch.
- Rate limit từ provider khiến refresh bị trì hoãn.
- Token hết hạn hoặc permission bị thu hồi.
- API response thay đổi schema nhưng adapter chưa nâng cấp.
- Timeout bị coi như “không có thay đổi”.
- Cache TTL quá dài.
- Pagination không đọc hết resource.
- Incremental cursor bị mất hoặc nhảy qua event.
- Provider trả partial response nhưng integration coi là complete.

### Lỗi semantics và state mapping

- Provider status mới chưa được map.
- Trạng thái “unknown” bị chuyển thành “healthy”.
- Deployment success bị hiểu nhầm là runtime health.
- Stopped workload bị coi là retired service.
- Controller ghi desired state vào field observed state.
- Một service có nhiều workload nhưng chỉ đọc một workload.
- Một environment degraded làm status toàn service bị gắn nhầm.
- Event cũ đến sau event mới và ghi đè trạng thái hiện tại.

### Lỗi cache và projection

- Cache invalidation không hoạt động.
- Search index chưa nhận update từ primary database.
- Read replica lag.
- Materialized view không được refresh.
- Catalog UI giữ dữ liệu trong browser state quá lâu.
- Một API trả dữ liệu mới nhưng search page hiển thị projection cũ.
- Sync watermark không được lưu cùng record.

## Thiết kế trạng thái có freshness rõ ràng

Catalog nên phân biệt giá trị trạng thái và độ mới của signal. Một status không có timestamp hoặc nguồn dữ liệu khiến người xem không biết nó có đáng tin hay không.

Một record trạng thái có thể chứa:

~~~json
{
  "serviceId": "svc-orders-api",
  "environment": "production",
  "observedStatus": "degraded",
  "desiredStatus": "ready",
  "source": "runtime-health-controller",
  "sourceVersion": "health-schema-v3",
  "sourceEventId": "evt-98122",
  "observedAt": "2026-12-01T04:10:00Z",
  "ingestedAt": "2026-12-01T04:10:02Z",
  "lastSuccessfulSyncAt": "2026-12-01T04:10:02Z",
  "freshness": "fresh",
  "reasonCode": "READY_REPLICA_BELOW_DESIRED",
  "correlationId": "corr-71a4"
}
~~~

Ví dụ chỉ minh họa. Thời điểm observedAt thể hiện khi source quan sát trạng thái; ingestedAt thể hiện khi catalog nhận được dữ liệu. Nếu source không gửi event trong ngưỡng, catalog có thể chuyển freshness thành stale dù observedStatus cuối cùng vẫn là degraded hoặc healthy.

### Fresh, stale, unknown và unavailable

| Freshness | Ý nghĩa | Cách hiển thị |
|---|---|---|
| Fresh | Signal được cập nhật trong freshness window | Hiển thị status và thời điểm |
| Stale | Signal đã quá hạn | Gắn nhãn stale, không trình bày như trạng thái hiện tại |
| Unknown | Chưa có đủ dữ liệu để xác định | Hiển thị unknown và lý do |
| Unavailable | Không thể truy vấn source hiện tại | Giữ last known value kèm unavailable/stale |
| Not applicable | Loại service không có signal này | Không áp dụng |

Freshness window cần khác nhau theo nguồn. Runtime health có thể cần cập nhật mỗi phút; lifecycle metadata có thể hợp lệ trong nhiều tháng nếu không có thay đổi. Không dùng cùng TTL cho mọi field.

### Hiển thị last known value có điều kiện

Khi source unavailable, last known value vẫn có ích cho điều tra nhưng phải có nhãn rõ:

- Giá trị cuối cùng.
- Thời điểm source quan sát.
- Thời điểm catalog đồng bộ.
- Nguồn phát sinh.
- Tuổi dữ liệu.
- Trạng thái freshness.
- Lý do không có dữ liệu mới.

Không nên đổi last known healthy thành healthy hiện tại nếu signal đã stale. Có thể hiển thị “Last observed healthy 42 minutes ago — current status unavailable”.

## Thiết kế pipeline đồng bộ catalog

Một pipeline đồng bộ đáng tin cậy thường có các thành phần:

1. Source systems phát event hoặc cung cấp API.
2. Ingestion layer xác thực nguồn, schema và event identity.
3. Queue/buffer hấp thụ burst và cho phép retry.
4. Normalizer chuyển dữ liệu về canonical model.
5. Validator kiểm tra reference, owner, version và semantics.
6. Projection updater ghi catalog theo version/sequence.
7. Cache/search index được refresh.
8. Reconciliation job so sánh projection với source.
9. Data quality monitor phát hiện stale, orphan và conflict.
10. Dashboard/alert thông báo owner và operator.

~~~mermaid
flowchart TD
    A["Identity / Git / CI / Runtime / Cloud"] --> B["Webhook or polling ingestion"]
    B --> C["Validate identity and schema"]
    C --> D["Queue with retry and DLQ"]
    D --> E["Normalize to canonical model"]
    E --> F["Field-level validation"]
    F --> G["Versioned catalog projection"]
    G --> H["Cache and search index"]
    I["Periodic reconciliation"] --> J["Compare source and projection"]
    J --> F
    J --> K["Data quality findings"]
    K --> L["Owner remediation and alert"]
~~~

### Event-driven và polling

Event-driven sync thường giảm độ trễ nhưng phụ thuộc khả năng giao event của source. Polling dễ triển khai với source không có webhook nhưng có thể tốn quota và tạo khoảng trễ.

Có thể kết hợp:

- Webhook/event để cập nhật nhanh.
- Polling định kỳ để phát hiện event bị mất.
- Full reconciliation theo chu kỳ để kiểm tra completeness.
- Manual refresh có audit cho incident điều tra.

Không nên coi webhook là nguồn duy nhất nếu provider không cam kết delivery semantics. Cũng không nên polling quá dày đến mức bị rate-limit hoặc gây tải lên hệ thống nguồn.

### Idempotency và ordering

Event consumer phải xử lý duplicate an toàn. Dùng event ID hoặc source object version để deduplicate. Nếu source có monotonic sequence, chỉ áp dụng update mới hơn sequence hiện tại. Nếu event đến sai thứ tự và không có version, cần truy vấn lại source authoritative thay vì ghi theo thời điểm nhận.

Ví dụ:

~~~text
Current projection version: 108
Incoming event version:     106
Decision: ignore as stale event; retain version 108

Current projection version: 108
Incoming event version:     109
Decision: validate and apply version 109
~~~

Nếu source không cung cấp sequence, có thể dùng source updatedAt kết hợp tie-breaker, nhưng cần xử lý clock skew và độ chính xác timestamp. Ingestion time không phải lúc nào cũng phản ánh thứ tự thay đổi tại source.

### Atomic projection và cache invalidation

Projection update và checkpoint nên được ghi theo cách tránh mất event. Nếu consumer đánh dấu event đã xử lý trước khi lưu catalog record, crash giữa hai thao tác có thể khiến event bị bỏ qua vĩnh viễn.

Có thể dùng transaction, outbox/inbox pattern hoặc checkpoint sau commit. Cache và search index cần có version hoặc invalidation event để UI không hiển thị bản cũ sau khi primary record đã được cập nhật.

## Quy trình ownership transfer an toàn

Ownership transfer là thay đổi có ảnh hưởng đến support, approval, security và cost. Không nên chỉ sửa chuỗi owner trong catalog.

Một quy trình chuẩn:

1. Owner hiện tại hoặc người có thẩm quyền khởi tạo transfer request.
2. Xác định service, environment, repository, dependency và tài nguyên liên quan.
3. Xác nhận team đích tồn tại và có khả năng nhận trách nhiệm.
4. Team đích chấp nhận ownership.
5. Kiểm tra quyền truy cập source control, runtime, secret, dashboard và incident tooling.
6. Cập nhật source of truth theo thứ tự được định nghĩa.
7. Cập nhật catalog projection và các integration.
8. Chuyển alert routing, on-call và support ownership.
9. Cập nhật cost center, quota và approval mapping nếu có.
10. Ghi audit record với effective time.
11. Reconcile tất cả references và xác nhận không còn owner cũ ngoài ý muốn.

### Ownership model

Nên phân biệt:

- Owning team: chịu trách nhiệm cuối cùng về service.
- Supporting team: hỗ trợ một capability cụ thể.
- Individual contact: người liên hệ, không thay thế team ownership.
- Platform owner: chịu trách nhiệm cho capability nền tảng.
- Data owner: chịu trách nhiệm về dữ liệu và policy của data domain.

Một service có thể có nhiều supporting team nhưng cần một owning team rõ ràng. Nếu trách nhiệm được chia sẻ, phải mô tả boundary và escalation path.

### Effective date và history

Ownership transfer có thể có thời điểm hiệu lực trong tương lai để team đích chuẩn bị. Lưu lịch sử gồm:

- Owner trước và owner sau.
- Ai yêu cầu và ai phê duyệt.
- Thời điểm yêu cầu, chấp nhận và hiệu lực.
- Lý do thay đổi.
- Scope resource được chuyển.
- Các integration đã cập nhật.
- Bằng chứng kiểm tra sau chuyển.

Không xóa history vì incident hoặc audit trong tương lai có thể cần xác định ai chịu trách nhiệm tại thời điểm xảy ra sự cố.

## Phát hiện sai ownership và stale status

Phát hiện nên kết hợp kiểm tra theo sự kiện, reconciliation định kỳ và feedback từ người dùng.

### Ownership checks

- Owner ID có tồn tại trong directory không?
- Team có đang active không?
- Service có owning team hay chỉ có cá nhân?
- Owner có xác nhận service thuộc phạm vi của team không?
- Repository CODEOWNERS có mâu thuẫn với catalog owner không?
- On-call route có trỏ tới team hiện tại không?
- Owner có quyền truy cập repository và runtime không?
- Cost center có khớp với ownership policy không?
- Team đã được thông báo khi nhận ownership chưa?

Một số nguồn có thể cố ý khác nhau. CODEOWNERS thường xác định reviewer cho code path, không nhất thiết là owning team của toàn service. Vì vậy, mismatch cần tạo finding để review thay vì tự động đổi owner theo một nguồn phụ.

### Freshness checks

- Thời điểm cập nhật cuối có nằm trong freshness window?
- Source sync job có chạy đúng lịch?
- Event queue có backlog hoặc DLQ tăng?
- API token còn hiệu lực?
- Source schema/version có được adapter hỗ trợ?
- Projection version có tụt so với source version?
- Search index có version mới nhất?
- Last successful sync có gần thời điểm observedAt?
- Có field nào bị null hoặc giữ giá trị cũ sau lỗi sync?
- Provider có trả partial result không?

### Reconciliation

Reconciliation so sánh catalog projection với source of truth và tạo finding có thể xử lý. Nó không nên ghi đè mọi khác biệt một cách tự động.

Các loại kết quả:

- Match: source và catalog nhất quán.
- Missing: source có entity nhưng catalog không có.
- Orphan: catalog có reference nhưng source entity không còn tồn tại.
- Drift: cùng entity nhưng field khác nhau.
- Stale: catalog chưa nhận version mới.
- Conflict: nhiều source đưa ra giá trị mâu thuẫn.
- Unverifiable: không thể truy vấn source hoặc thiếu quyền.

Với ownership, conflict thường cần owner/approver xác nhận. Với runtime status, có thể tự động cập nhật nếu source authoritative và version hợp lệ.

## Xử lý incident: catalog hiển thị sai owner

Khi phát hiện sai owner, mục tiêu đầu tiên là khôi phục định tuyến và trách nhiệm đúng, sau đó tìm nguyên nhân và sửa dữ liệu gốc.

### Triage

1. Xác định service ID và các environment bị ảnh hưởng.
2. Kiểm tra catalog record, owner ID và thời điểm cập nhật.
3. Tra cứu source of truth đã được định nghĩa cho ownership.
4. Xác nhận team hiện tại qua directory và owner acceptance.
5. Kiểm tra alert routing, access policy, approval và cost mapping có bị ảnh hưởng không.
6. Xác định phạm vi service khác có cùng template/import path.
7. Ghi incident timeline và correlation ID.

Không tự động chuyển owner dựa trên suy đoán từ tên repository hoặc commit gần nhất. Sai owner có thể làm lộ thông tin hoặc chuyển quyền phê duyệt sang team không có thẩm quyền.

### Containment

- Đặt record vào trạng thái ownership unverified nếu chưa xác định được owner.
- Định tuyến alert tới incident commander hoặc fallback group đã được governance phê duyệt.
- Tạm dừng automation nhạy cảm dựa trên owner sai nếu có nguy cơ cấp quyền hoặc phê duyệt sai.
- Thông báo team hiện tại và team nghi ngờ là owner mới qua quy trình nội bộ.
- Ghi nhận mọi thay đổi tạm thời trong audit log.

Fallback routing cần được thiết kế trước. Không nên gửi toàn bộ incident vào một kênh công khai hoặc một cá nhân mặc định.

### Remediation

- Xác nhận owning team với team đích.
- Cập nhật source of truth.
- Chạy sync hoặc reconcile.
- Kiểm tra catalog projection và search index.
- Cập nhật alert, approval, quota, cost center và support references.
- Kiểm tra quyền của team đích.
- Xác nhận owner mới chấp nhận trách nhiệm.
- Đóng finding chỉ sau khi các hệ thống liên quan đã đồng bộ.

### Root cause và prevention

Điều tra xem lỗi bắt nguồn từ template, API validation, ownership transfer, directory sync, manual edit hay migration. Thêm kiểm tra tự động vào đúng điểm gây lỗi. Nếu nhiều record cùng sai do một template, cần xác định phạm vi bị ảnh hưởng và sửa theo batch có review, không chỉ sửa record đang được báo cáo.

## Xử lý incident: trạng thái nguồn đã cũ

Khi catalog hiển thị status cũ, trước tiên cần xác định nguồn nào phát sinh status, giá trị cuối cùng còn đáng tin tới đâu và người dùng đã dựa vào nó để quyết định gì.

### Triage freshness

1. Xác định field status, source system và freshness policy.
2. So sánh observedAt, ingestedAt, lastSuccessfulSyncAt và source version.
3. Kiểm tra sync worker, queue backlog, DLQ, API rate limit và credentials.
4. Truy vấn trực tiếp source authoritative bằng quyền phù hợp.
5. So sánh source state với catalog projection.
6. Xác định số service/environment bị ảnh hưởng.
7. Kiểm tra UI cache và search index.
8. Đánh giá quyết định hoặc workflow đã dùng status stale.

Nếu source không truy cập được, catalog nên chuyển freshness sang unavailable/stale và giữ last known value với timestamp. Không tự suy diễn status mới.

### Containment

- Gắn nhãn stale hoặc unknown thay vì trình bày last known value như hiện tại.
- Tạm dừng automation phụ thuộc status nếu dữ liệu stale có thể gây side effect nguy hiểm.
- Thông báo operator về độ mới của signal.
- Dùng source trực tiếp cho quyết định khẩn cấp theo runbook.
- Giới hạn manual refresh để không tạo thêm tải hoặc rate limit.
- Giữ nguyên raw event và log phục vụ điều tra.

### Remediation

- Khôi phục webhook/polling credential hoặc consumer.
- Xử lý DLQ theo thứ tự và kiểm tra schema.
- Replay event an toàn bằng idempotency/version check.
- Chạy reconciliation với source.
- Refresh projection, cache và search index.
- Xác minh status và freshness trên UI/API.
- Theo dõi queue lag và update latency trở lại bình thường.

Không replay event cũ theo thứ tự tùy ý nếu state update không idempotent. Với event thiếu sequence, có thể phải query current source state và tái tạo projection thay vì replay mù quáng.

## Ví dụ incident: runtime khỏe nhưng catalog báo degraded

Giả sử catalog cho orders-api/production hiển thị degraded từ 09:10. Runtime dashboard hiện tại cho thấy tất cả replicas Ready. Service owner nhận nhiều câu hỏi vì developer nghĩ service đang lỗi.

Timeline:

| Thời điểm | Sự kiện |
|---|---|
| 09:10 | Runtime phát event degraded version 410 |
| 09:12 | Catalog cập nhật projection degraded |
| 09:15 | Runtime phát event healthy version 411 |
| 09:15 | Event consumer nhận nhưng lỗi do schema mới |
| 09:20 | DLQ tăng, catalog vẫn giữ version 410 |
| 10:05 | Developer báo catalog khác với runtime dashboard |
| 10:12 | Operator xác minh source healthy, catalog freshness stale |
| 10:20 | Adapter hỗ trợ schema mới, event được replay |
| 10:23 | Catalog projection cập nhật healthy version 411 |

Triage phát hiện provider bổ sung field reasonDetails và adapter cũ từ chối payload. Event handler retry rồi đẩy event vào DLQ. Không có alert cho DLQ tăng nên lỗi kéo dài.

Containment là hiển thị signal stale với last observed time, hướng operator tới runtime source và tạm không dùng catalog status cho automation scale/approval. Remediation nâng schema adapter, replay event version 411 và chạy reconciliation. Sau đó team bổ sung alert cho DLQ age, event processing failure và projection lag.

Bài học: trạng thái “healthy” cũ không còn đáng tin chỉ vì lần cập nhật trước đó thành công. Freshness phải là một phần của status contract.

## Ví dụ incident: ownership transfer không hoàn tất

Một service được chuyển từ team-payments sang team-commerce. Team directory đã đổi group, nhưng catalog update bị từ chối vì owner field dùng display name thay vì stable team ID. Repository và on-call đã cập nhật, trong khi catalog và cost allocation vẫn trỏ team-payments.

Hậu quả:

- Service catalog hiển thị owner cũ.
- Alert được gửi tới team không còn trực vận hành.
- Cost report phân bổ sai.
- Approval workflow không tìm được người có thẩm quyền.

Triage xác định field owner là stale projection từ một registration file cũ. Team tạm thời chuyển incident routing sang fallback group được duyệt và đánh dấu ownership unverified. Sau khi team-commerce chấp nhận ownership, source registration được sửa bằng stable team ID; sync cập nhật catalog, cost mapping và approval routing. Reconciliation xác nhận không còn reference tới team-payments ngoài lịch sử.

Prevention gồm validation team ID khi tạo service, ownership transfer workflow có acceptance, attestation định kỳ và alert cho owner không tồn tại hoặc inactive.

## SLO và data quality cho catalog

Catalog cần các mục tiêu chất lượng dữ liệu riêng. Không thể dùng availability của portal để đại diện cho độ đúng của metadata.

### Freshness SLO theo loại field

| Data domain | Freshness expectation minh họa | Hành động khi vi phạm |
|---|---|---|
| Runtime health | Event/poll trong vài phút | Gắn stale, alert integration owner |
| Deployment status | Sau mỗi operation | Reconcile delivery controller |
| Team directory | Theo chu kỳ đồng bộ ngắn | Đánh dấu ownership pending |
| Service lifecycle | Khi có thay đổi được duyệt | Attestation hoặc governance review |
| Repository metadata | Theo webhook và reconciliation | Refresh source reference |
| Cost allocation | Theo billing ingestion cycle | Hiển thị data freshness |
| Security findings | Theo lịch scanner/policy | Hiển thị last scan và stale warning |

Các ngưỡng chỉ là ví dụ; phải dựa trên source SLA, risk và mục đích sử dụng. Lifecycle metadata có thể ít thay đổi nhưng vẫn cần periodic attestation. Runtime status cần freshness ngắn hơn nhiều.

### Metric vận hành

| Metric | Cách hiểu |
|---|---|
| Ownership completeness | Tỷ lệ service có owning team hợp lệ |
| Ownership attestation age | Tuổi lần xác nhận owner gần nhất |
| Orphan service count | Số service không có owner hợp lệ |
| Ownership conflict rate | Tỷ lệ service có nguồn ownership mâu thuẫn |
| Stale status ratio | Tỷ lệ status vượt freshness window |
| Projection lag | Chênh thời gian source update và catalog update |
| Event processing failure | Tỷ lệ event handler lỗi |
| DLQ age/depth | Tuổi và số event chờ xử lý |
| Reconciliation drift count | Số field/entity lệch source |
| Cache/index lag | Độ trễ projection tới UI/search |
| Manual correction rate | Tỷ lệ record cần sửa thủ công |
| False freshness rate | Tỷ lệ signal được gắn fresh nhưng source thực tế đã cũ |

Metric nên có dimension theo source, environment, entity type và severity. Đừng chỉ xem tỷ lệ toàn catalog; một integration chiếm 2% tổng record nhưng quản lý service critical có thể cần ưu tiên cao.

### Freshness budget và alerting

Có thể định nghĩa freshness budget là khoảng thời gian tối đa một field được phép không có update trước khi bị coi là stale. Alert có thể dựa trên:

- Projection lag vượt threshold.
- Không có successful sync trong cửa sổ.
- Queue oldest message age tăng.
- DLQ có event critical.
- Ownership reference không resolve được.
- Reconciliation drift tăng liên tục.
- Catalog status vẫn fresh dù source version không tăng hoặc source không truy cập được.

Alert cần owner, severity, runbook và deduplication. Nếu chỉ phát alert mỗi lần poll thất bại, operator sẽ bị alert fatigue. Nên gộp theo source/entity và phân biệt transient retry với freshness breach.

## Prevention trong kiến trúc và workflow

Phòng ngừa cần bắt đầu từ data model và write path, không chỉ thêm một job kiểm tra sau khi lỗi xảy ra.

### Canonical model và stable identifiers

- Dùng stable team ID thay vì display name.
- Phân biệt owning team, support group và individual contact.
- Dùng stable service ID qua rename và migration.
- Có enum/version cho lifecycle và runtime status.
- Lưu source system, source version và timestamps.
- Có explicit unknown/stale/unavailable states.
- Giữ ownership history và audit.

### Validation tại write boundary

- Kiểm tra owner ID tồn tại và active.
- Yêu cầu team đích accept transfer.
- Kiểm tra caller có quyền thay đổi owner.
- Validate source status enum/version.
- Từ chối event cũ hoặc duplicate theo sequence.
- Không cho client tự ghi observed health nếu không có authority.
- Kiểm tra relationship và references trước khi publish projection.

### Reconciliation và attestation

- Reconcile source với catalog theo chu kỳ.
- Attest ownership theo lịch hoặc sau thay đổi tổ chức.
- Kiểm tra orphan service và inactive team.
- Kiểm tra status stale và missing event.
- Đưa finding vào queue có owner và SLA.
- Không tự động overwrite conflict cần phán quyết con người.
- Lưu evidence và lịch sử sửa.

### UX minh bạch

Catalog UI nên hiển thị:

- Owning team và support contact riêng biệt.
- Link tới team directory hoặc ownership record.
- Lifecycle state và runtime health tách biệt.
- Source và last updated time cho status.
- Freshness badge hoặc stale warning.
- Last successful deployment nếu có.
- Link tới source monitoring để xác minh.
- Cách báo cáo metadata sai.
- Người chịu trách nhiệm xử lý finding.

Không nên dùng màu xanh đơn giản cho tất cả record có dữ liệu. Màu xanh phải phản ánh một trạng thái có định nghĩa và freshness hợp lệ.

## Runbook xử lý tổng hợp

Một runbook ngắn có thể được dùng khi nhận báo cáo “catalog sai”.

~~~text
1. Identify entity, field, environment and reporter.
2. Check source-of-truth registry for the affected field.
3. Read source version, observedAt, ingestedAt and freshness.
4. Query authoritative source using approved identity.
5. Classify finding:
   - ownership mismatch
   - stale projection
   - source unavailable
   - schema/mapping failure
   - cache/search index lag
   - unresolved conflict
6. Assess impact on alert routing, access, approval, cost and operations.
7. Contain:
   - mark unverified/stale/unknown
   - route critical alerts to approved fallback
   - pause unsafe automation
8. Correct source or integration; do not patch only the display projection.
9. Reconcile and refresh cache/index.
10. Verify UI, API and dependent workflows.
11. Record timeline, root cause, scope and evidence.
12. Add prevention action with owner and due date.
~~~

Nếu cần sửa trực tiếp catalog để khôi phục dịch vụ, phải ghi rõ đây là temporary override, có expiry và source update follow-up. Nếu chỉ sửa projection mà không sửa source of truth, sync tiếp theo có thể ghi đè và làm lỗi tái diễn.

## Quản lý thay đổi schema và adapter

Stale status có thể xuất hiện khi source thêm enum hoặc đổi schema. Adapter cần có quy trình nâng cấp:

- Theo dõi schema version và deprecation notice.
- Test contract với payload cũ và mới.
- Xử lý unknown field theo policy.
- Xử lý unknown status an toàn.
- Không map unknown status thành healthy.
- Ghi metric cho parse failure và unmapped enum.
- Rollout adapter theo canary.
- Giữ khả năng rollback phiên bản adapter.
- Reconcile toàn bộ projection sau upgrade.

Unknown status nên được giữ dưới dạng unknown kèm raw reason/source value được kiểm soát, thay vì bỏ qua hoặc gán giá trị mặc định gây hiểu nhầm.

## Những sai lầm thường gặp

- **Coi catalog là source of truth cho mọi field:** dữ liệu projection bị sửa lệch nguồn.
- **Dùng display name làm owner ID:** rename team làm hỏng reference.
- **Gán platform team làm owner mặc định:** incident routing sai nhưng record trông có vẻ đầy đủ.
- **Chỉ có một field status:** lifecycle, deployment và health bị trộn.
- **Không có last updated time:** người dùng không biết dữ liệu stale.
- **Giữ last known healthy vô thời hạn:** tạo cảm giác hệ thống đang hoạt động.
- **Map unknown status thành healthy:** che giấu lỗi integration.
- **Tin webhook tuyệt đối:** event mất mà không được phát hiện.
- **Polling quá dày:** gây rate limit và làm source quá tải.
- **Replay event không idempotent:** trạng thái bị ghi lùi hoặc side effect lặp.
- **Commit checkpoint trước projection write:** event bị mất khi consumer crash.
- **Chỉ sửa UI projection:** lần sync tiếp theo ghi đè lỗi.
- **Tự động chuyển owner theo CODEOWNERS:** nhầm reviewer với owning team.
- **Không có ownership acceptance:** team mới chưa sẵn sàng nhưng đã bị gán trách nhiệm.
- **Không reconcile cache/search index:** API mới nhưng catalog page vẫn cũ.
- **Không đo DLQ và projection lag:** lỗi đồng bộ kéo dài mà không ai biết.
- **Không có fallback routing:** incident bị gửi vào team inactive.
- **Không giữ ownership history:** khó xác định trách nhiệm tại thời điểm incident.

## Checklist kiểm soát catalog ownership và source freshness

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Data model | Owner, lifecycle, desired state, observed state và health có tách biệt không? |
| Source of truth | Mỗi field có system of record được công bố không? |
| Ownership | Có stable team ID, owner acceptance và transfer history không? |
| Validation | Write boundary có kiểm tra caller, team và reference không? |
| Freshness | Mỗi field có freshness window và timestamp không? |
| Eventing | Có event ID, source version, retry, DLQ và idempotency không? |
| Polling | Có rate limit handling, checkpoint và pagination completeness không? |
| Projection | Update và checkpoint có atomicity phù hợp không? |
| Cache | Cache/search index có version hoặc invalidation không? |
| Reconciliation | Có phát hiện missing, orphan, drift, stale và conflict không? |
| Incident | Có containment, fallback routing và runbook cho owner/status sai không? |
| Security | Chỉ source identity có thẩm quyền mới được ghi observed status không? |
| UX | UI có hiển thị source, last updated và freshness rõ ràng không? |
| Metrics | Có ownership completeness, stale ratio, projection lag và DLQ age không? |
| Governance | Có owner cho catalog, SLA remediation và attestation không? |
| Recovery | Có replay, rebuild projection và kiểm tra sau sửa không? |

## Kết luận

Catalog sai chủ sở hữu hoặc hiển thị trạng thái nguồn đã cũ là sự cố chất lượng dữ liệu có thể lan sang incident routing, access control, approval, cost allocation và quyết định vận hành. Cách xử lý bền vững bắt đầu từ việc xác định source of truth theo từng field, tách ownership/lifecycle/desired state/observed state/health và đưa freshness vào contract của dữ liệu.

Đội platform engineering nên kết hợp validation tại write boundary, event-driven sync, polling dự phòng, idempotent projection, reconciliation và ownership attestation. Khi phát hiện lỗi, cần đánh dấu dữ liệu không còn được xác minh, kiểm tra nguồn authoritative, sửa source, đồng bộ lại projection và xác nhận các workflow phụ thuộc. Catalog khi đó trở thành một bản đồ đáng tin cậy có thể giải thích nguồn gốc và độ mới của dữ liệu, thay vì một giao diện hiển thị những giá trị cũ như sự thật hiện tại.

