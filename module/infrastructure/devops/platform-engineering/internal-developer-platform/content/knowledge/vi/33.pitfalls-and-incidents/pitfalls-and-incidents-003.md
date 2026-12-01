# Catalog sai chủ sở hữu hoặc hiển thị trạng thái nguồn đã cũ

> **Chương:** Sai lầm và sự cố  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template, self-service API, policy guardrails và golden paths. Catalog là lớp ngữ cảnh để tìm service, xác định owner, hiểu dependency, xem trạng thái vận hành và khởi tạo workflow. Nếu catalog gán sai owner hoặc hiển thị trạng thái cũ như thể còn đúng, platform có thể route incident sai người, cấp quyền sai team, triển khai nhầm môi trường hoặc bỏ sót tài nguyên đã bị thay đổi ở provider.

## 1. Dấu hiệu: catalog nói một đằng, hệ thống thực tế nói một nẻo

Một service invoice-api đã chuyển từ team Payments sang team Billing sau một đợt tái tổ chức. Repository CODEOWNERS đã đổi, nhóm on-call cũng đã đổi, nhưng catalog vẫn hiển thị Payments là owner. Khi incident xảy ra, alert được gửi tới team cũ. Một developer khác nhìn thấy database là Ready trong catalog và tiếp tục deploy, trong khi provider đã chuyển resource sang trạng thái maintenance.

Những biểu hiện thường gặp:

- Service owner không còn tồn tại hoặc không còn chịu trách nhiệm.
- Catalog hiển thị team cũ sau khi service chuyển giao.
- Repository, cloud resource, Kubernetes namespace và catalog có owner khác nhau.
- Catalog báo Ready dù provider đã xóa, suspend hoặc thay đổi resource.
- Catalog báo Healthy dù health check mới nhất đã quá hạn.
- Dependency list thiếu resource mới hoặc vẫn giữ dependency đã retired.
- Approval được route tới team không còn authority.
- Access policy dựa vào owner/team membership đã cũ.
- Search và dashboard đưa người dùng tới endpoint hoặc runbook không còn hợp lệ.
- Không biết dữ liệu nào là authoritative và ai được phép sửa khi nguồn xung đột.

Đây không chỉ là lỗi hiển thị. Catalog có thể tham gia quyết định authorization, routing, incident response, cost allocation và lifecycle. Metadata sai có thể trở thành lỗi điều khiển platform.

**Catalog phải thể hiện nguồn dữ liệu, thời điểm cập nhật, mức độ tin cậy và owner của từng thuộc tính.** Một trạng thái cũ không được trình bày như trạng thái hiện tại đã xác minh.

## 2. Catalog là control-plane metadata, không chỉ là danh sách service

Service catalog tập hợp các thực thể và quan hệ giúp platform hiểu hệ thống nội bộ. Một catalog hữu ích có thể chứa:

- Service, application, component và system/domain.
- Team, individual contact, on-call schedule và escalation.
- Repository, artifact, deployment và runtime workload.
- Cloud account/project, cluster, namespace và resource.
- Database, queue, API, network và secret reference.
- Environment, lifecycle, criticality và data classification.
- SLO, dashboard, alert, runbook và incident references.
- Template version, capability profile và operation history.

### Catalog hỗ trợ nhiều quyết định

| Use case | Metadata được dùng |
|---|---|
| Service discovery | Name, description, tags, domain |
| Ownership routing | Owner team, on-call, escalation |
| Authorization | Owner, tenant, environment, resource scope |
| Provisioning | Runtime profile, dependencies, capability |
| Incident response | Service map, dependency, runbook, contacts |
| Cost allocation | Team, cost center, resource references |
| Governance | Lifecycle, data class, criticality, exceptions |
| Retirement | Consumers, resources, owner, retention |

Catalog sai có thể ảnh hưởng nhiều workflow cùng lúc. Vì vậy cần quản trị metadata như một sản phẩm dữ liệu có schema, authority, freshness và reconciliation.

## 3. Phân biệt source of truth, catalog projection và observed state

Một lỗi phổ biến là coi catalog là nguồn duy nhất cho mọi thuộc tính. Thực tế, mỗi domain có thể có một hệ thống authoritative khác nhau.

| Dữ liệu | Nguồn có thể authoritative | Catalog nên làm gì |
|---|---|---|
| Team membership | Identity provider / HRIS | Lưu reference và projection |
| Service ownership | Service registry hoặc ownership workflow | Hiển thị owner và provenance |
| Repository permissions | Git provider | Đồng bộ observed access |
| Deployment status | Deployment controller/provider | Hiển thị condition và last observed |
| Cloud resource state | Cloud API/inventory | Lưu resource reference và observation |
| Kubernetes workload health | Cluster/controller/health observer | Tổng hợp condition có timestamp |
| On-call schedule | Paging/on-call system | Link và cache có TTL |
| Data classification | Data governance registry | Áp policy theo authoritative classification |
| Cost | Billing provider | Hiển thị kỳ dữ liệu và ingest time |

### Source of truth không đồng nghĩa catalog vô dụng

Catalog là projection có thể join dữ liệu từ nhiều nguồn và cung cấp một góc nhìn thống nhất. Nhưng mỗi field phải biết nguồn nào có quyền quyết định. Catalog không được âm thầm ghi đè team membership hoặc provider status bằng dữ liệu do người dùng nhập.

### Desired và observed là hai loại thông tin khác nhau

Desired state mô tả điều platform hoặc owner mong muốn. Observed state mô tả điều provider/observer thực sự thấy tại một thời điểm. Catalog cần giữ cả hai khi chúng có ý nghĩa, cùng condition và timestamp. Không suy ra observed Ready từ desired profile đã được lưu.

## 4. Ownership là một quan hệ có lifecycle và bằng chứng

Một field owner không nên chỉ là chuỗi tên team. Ownership liên quan đến authority, trách nhiệm vận hành, data stewardship và khả năng nhận escalation.

### Phân biệt các vai trò

- Business owner: chịu trách nhiệm business purpose và quyết định vòng đời.
- Service owner: team chịu trách nhiệm service và acceptance.
- Technical owner: đầu mối kỹ thuật hiện tại.
- On-call owner: nhóm nhận page và xử lý incident.
- Data owner/steward: authority cho data access, retention và classification.
- Platform capability owner: chịu trách nhiệm adapter/provider capability.
- Resource owner: chịu trách nhiệm resource cụ thể nếu khác service owner.

Một team có thể giữ nhiều vai trò, nhưng catalog phải thể hiện semantics rõ. Không suy ra on-call owner từ repository creator hoặc data owner từ cloud billing tag.

### Ownership cần reference ổn định

Dùng team ID từ team registry thay vì display name tự do. Display name có thể đổi; stable ID vẫn giữ liên kết. Ghi source, valid-from, valid-to, last-verified và transfer event. Với service critical, yêu cầu team owner và backup contact thay vì một cá nhân.

## 5. Vì sao ownership trong catalog bị sai?

Các nguyên nhân phổ biến:

- Team tái tổ chức nhưng catalog không nhận event.
- Repository chuyển group nhưng service metadata không đổi.
- Service được fork/rename và record mới trùng tên record cũ.
- Người tạo project mặc định thành owner vĩnh viễn.
- Team bị disable nhưng record vẫn active.
- Ownership chỉ cập nhật ở một hệ thống, không có transfer workflow.
- Nhiều nguồn cùng ghi owner nhưng không có precedence.
- Team registry hoặc identity sync bị gián đoạn.
- Manual edit bypass approval và audit.
- Service merge/split không cập nhật quan hệ component/system.
- On-call schedule đổi nhưng catalog giữ cache cũ.
- Resource được chuyển tenant/account nhưng reference cũ vẫn còn.

### Root cause thường là thiếu lifecycle event

Ownership thay đổi là một sự kiện nghiệp vụ cần được xử lý. Nếu chỉ dựa vào người dùng nhớ sửa một field trong portal, catalog sẽ drift theo thời gian. Cần ownership transfer workflow, source authority và reconciliation.

## 6. Ownership transfer phải có quy trình acceptance

Chuyển owner không chỉ là đổi team string. Team mới cần nhận trách nhiệm, hiểu dependency, có quyền cần thiết và xác nhận support readiness.

### Transfer workflow

1. Initiator yêu cầu chuyển service/resource và nêu lý do/effective date.
2. Catalog resolve current owner và proposed owner từ team registry.
3. Policy kiểm tra authority, service criticality, tenant và data ownership.
4. Current owner xác nhận handoff; team mới accept responsibility.
5. Chuyển on-call route, escalation và operational contacts.
6. Review repository/cloud/Kubernetes/resource access.
7. Cập nhật cost center, data steward và support contracts nếu cần.
8. Reconcile các nguồn authoritative và ghi transfer event.
9. Xác minh alert route, access và catalog projection.
10. Đóng transfer chỉ khi evidence bắt buộc đã đạt.

### Không khóa transfer vào một người đã rời tổ chức

Nếu current owner team không còn hoạt động, dùng fallback authority theo policy: domain owner, platform governance hoặc designated service steward. Ghi rõ exception, approver và evidence; không để record vô chủ vô thời hạn.

### Transfer không tự động chuyển mọi quyền

Resource owner, data owner, cloud account boundary và compliance responsibility có thể khác nhau. Mỗi quyền phải được đánh giá riêng; tránh copy toàn bộ quyền cũ sang team mới.

## 7. Freshness: trạng thái đúng cũng có thể trở thành sai theo thời gian

Một dữ liệu chính xác lúc 10:00 có thể không còn đúng lúc 10:30. Catalog cần biểu diễn freshness, không chỉ giá trị.

### Freshness metadata

Mỗi field/observation nên có:

- sourceSystem và sourceRecordRef.
- observedAt hoặc sourceUpdatedAt.
- ingestedAt.
- lastVerifiedAt.
- freshnessTTL hoặc policy class.
- syncStatus và lastSyncError.
- confidence/verification state nếu có.
- sourceVersion/ETag/resource generation.
- validFrom/validTo khi dữ liệu có hiệu lực theo thời gian.

### Không dùng một TTL cho mọi field

| Dữ liệu | Freshness cần cân nhắc |
|---|---|
| Team membership | Đồng bộ nhanh theo joiner/mover/leaver event |
| On-call schedule | Cache ngắn, refresh trước khi route critical page |
| Deployment health | Observation liên tục hoặc gần thời gian thực |
| Cloud resource state | Poll/event theo criticality và provider capability |
| Cost allocation | Theo billing period và ingest delay |
| Service description | Có thể chấp nhận refresh chậm hơn |
| Data classification | Thay đổi cần governance workflow và effective date |
| Owner transfer | Cần event-driven update và verification |

TTL là chính sách hiển thị và hành động, không phải bằng chứng dữ liệu vẫn đúng. Field critical hết freshness phải chuyển sang Unknown/Stale và có thể chặn workflow phụ thuộc.

## 8. State model: Ready, Stale, Unknown và Unavailable không giống nhau

Nếu UI chỉ có xanh/đỏ, người dùng sẽ hiểu nhầm dữ liệu cũ thành trạng thái tốt hoặc xem outage của source như service failure.

| State | Ý nghĩa | Hành vi |
|---|---|---|
| Current | Observation mới trong freshness policy | Có thể dùng theo policy |
| Stale | Có giá trị nhưng quá TTL | Hiển thị tuổi dữ liệu; hạn chế quyết định nhạy cảm |
| Unknown | Chưa có observation đáng tin | Không suy diễn Ready/Healthy |
| Unavailable | Source tạm thời không truy cập được | Giữ last-known value kèm cảnh báo |
| Conflict | Các nguồn authoritative mâu thuẫn | Chuyển review/reconciliation |
| Deleted/Tombstoned | Source xác nhận record đã bị xóa | Giữ tombstone và xử lý liên kết |
| Unverified | Có dữ liệu nhưng chưa kiểm tra | Không dùng làm evidence cho policy |
| Current-Degraded | Source báo trạng thái degraded nhưng observation mới | Hiển thị condition thực tế |

### Last-known-good không phải current

Khi source outage, có thể hiển thị last-known-good để hỗ trợ discovery, nhưng phải ghi rõ timestamp và trạng thái unavailable. Không cho phép last-known-good tự động cấp production access hoặc xác nhận readiness nếu policy yêu cầu current observation.

## 9. Synchronization: event-driven, polling và reconciliation

Catalog có thể cập nhật từ webhook/event bus, polling API hoặc kết hợp cả hai. Mỗi phương pháp có giới hạn riêng.

### Event-driven sync

Ưu điểm:
- Độ trễ thấp khi source phát event đáng tin.
- Có thể phản ứng nhanh với owner transfer, revoke hoặc resource change.
- Giảm polling không cần thiết.

Rủi ro:
- Event có thể duplicate, reorder, trễ hoặc mất.
- Webhook có thể bị giả mạo hoặc retry.
- Consumer có thể down trong thời gian source phát event.
- Event payload có thể thiếu field hoặc schema thay đổi.

### Polling sync

Ưu điểm:
- Có thể phát hiện thay đổi bị miss.
- Không phụ thuộc hoàn toàn vào webhook.
- Hỗ trợ periodic full reconciliation.

Rủi ro:
- Có ingest lag và rate limit.
- Có thể tạo tải lớn.
- Snapshot giữa các lần poll không phản ánh thay đổi tạm thời.
- Pagination/incremental cursor có thể bị dùng sai.

### Mô hình kết hợp

Dùng event để cập nhật nhanh và polling/reconciliation để phát hiện gap. Consumer cần idempotency, sequence/version checks, retry/backoff, dead-letter queue và metrics cho lag. Không coi webhook delivery thành công là bằng chứng catalog đã cập nhật đúng.

## 10. Event ordering, duplicate và stale update

Một event cũ có thể đến sau event mới và ghi đè giá trị đúng nếu consumer chỉ xử lý theo thời điểm nhận.

### Ví dụ

- 09:00: event owner = team Payments, version 41.
- 09:05: transfer hoàn tất, owner = team Billing, version 42.
- 09:07: webhook version 42 tới catalog.
- 09:09: retry chậm của event version 41 tới catalog.
- Catalog ghi Payments trở lại nếu không kiểm tra source version.

### Kiểm soát

- Dùng source version, sequence hoặc generation làm ordering key.
- Chỉ apply update mới hơn theo semantics của source.
- Dedupe theo event ID và source record version.
- Không so sánh timestamp của hai clock không đồng bộ như nguồn ordering duy nhất.
- Với event thiếu version, đọc lại authoritative source trước khi overwrite field critical.
- Giữ audit event bị reject vì stale để điều tra.
- Xử lý out-of-order theo entity key để tránh race giữa consumers.

### Idempotency

Apply cùng một event nhiều lần phải cho cùng một projection. Dùng event ID/version, transactional upsert và deterministic mapping. Duplicate event không được tạo duplicate service/resource hoặc gửi nhiều approval task.


## 11. Reconciliation: sửa drift bằng cách đối chiếu nguồn authoritative

Event sync giúp cập nhật nhanh, nhưng không thể bảo đảm mọi event đều được nhận. Reconciliation định kỳ so sánh catalog projection với source of truth và observed provider state.

### Reconciliation loop

1. Chọn entity/domain và source authority.
2. Lấy snapshot hoặc incremental cursor từ source.
3. Chuẩn hóa ID, field semantics và source version.
4. So sánh projection với authoritative record.
5. Phân loại difference: missing, stale, conflict, invalid mapping hoặc deleted.
6. Áp dụng update tự động khi policy cho phép.
7. Đưa conflict nhạy cảm vào review queue.
8. Ghi reconciliation result, source version và action.
9. Xác minh projection sau update.
10. Theo dõi unresolved drift theo owner và age.

Không overwrite mọi khác biệt. Một field khác nhau có thể do source lag, manual override hợp lệ hoặc mapping bug. Trước khi sửa, xác định authority và policy. Provider observed state không nên ghi đè desired state; nó phải cập nhật condition tương ứng.

Reconciliation phải idempotent: chạy lại cùng snapshot không tạo thêm event nghiệp vụ, duplicate task hoặc side effect. Dùng source version, projection version và deterministic diff.

## 12. Conflict resolution: khi nhiều nguồn cùng khai một giá trị

Một service owner có thể xuất hiện trong service registry, repository metadata, team registry và cloud tags. Khi các nguồn không khớp, catalog cần rule precedence và quy trình giải quyết.

| Thuộc tính | Authority chính | Nguồn phụ | Khi xung đột |
|---|---|---|---|
| Team identity/status | Team registry | HRIS/IdP projection | Theo registry, đánh dấu sync lag |
| Service owner | Ownership workflow/registry | Repository CODEOWNERS | Review transfer hoặc mapping |
| Repository path | Git provider | Catalog link | Refresh source reference |
| Runtime health | Runtime observer/provider | Dashboard cache | Current observer có precedence |
| Resource existence | Provider inventory/API | IaC state | Reconcile, không dựa riêng IaC |
| Desired configuration | Approved platform config/IaC | Provider observed config | Giữ desired, tạo drift finding |
| Data classification | Governance registry | Repository label | Governance authority quyết định |
| On-call schedule | Paging system | Catalog cache | Refresh schedule trước routing |

### Field-level authority

Không nhất thiết một source thắng cho toàn bộ entity. Service registry có thể là authority cho owner, Git provider cho repository existence và runtime observer cho health. Cần authority matrix theo field/domain.

### Manual override có kiểm soát

Một số nguồn chưa có API hoặc workflow transfer. Có thể cho phép override có lý do, requester, approver, expiry và source reference. Override phải được lưu riêng; không giả làm dữ liệu authoritative. Khi source chính thức sẵn sàng, reconciliation xử lý override theo policy.

## 13. Rename, merge, split và delete: quản lý identity ổn định

Tên service, repository hoặc team có thể thay đổi. Nếu catalog dùng display name làm primary key, rename có thể tạo duplicate record hoặc làm đứt dependency.

### Stable identity

- Dùng immutable service ID/resource ID khi source hỗ trợ.
- Display name và slug là thuộc tính có thể thay đổi.
- Lưu alias và redirect từ identifier cũ.
- Ghi rename event với previous/current value.
- Giữ lineage khi service merge hoặc split.
- Không tái sử dụng ID đã retire cho service mới.

### Merge và split

Khi hai service hợp nhất, cần xác định canonical service, chuyển dependency, ownership, dashboard, cost và resource references. Khi một service tách thành hai, tạo identity mới và xác định resource/data nào thuộc service nào. Không chỉ đổi tên một record để biểu diễn mọi thay đổi.

### Delete và tombstone

Nếu source báo record bị xóa, catalog nên ghi tombstone với source, deletion time, reason/version và retention policy. Tombstone giúp xử lý event cũ đến trễ và ngăn record bị resurrect ngoài ý muốn.

### Không xóa liên kết ngay khi source mất tạm thời

404, permission denied và timeout có semantics khác nhau. Một lần fetch 404 có thể do eventual consistency hoặc sai endpoint; cần confirm theo provider contract trước khi tombstone. Không biến outage thành deletion.

## 14. Data contract và schema evolution

Catalog integration cần contract rõ giữa producer và consumer. Nếu mỗi adapter tự đặt tên field hoặc diễn giải trạng thái khác nhau, dữ liệu sẽ mất nhất quán.

### Contract cần định nghĩa

- Entity type và stable identifier.
- Field name, type, semantics và sensitivity.
- Authority/source system cho từng field.
- Required/optional và default behavior.
- Timestamp/version/freshness semantics.
- Allowed values và enum evolution.
- Deletion/tombstone semantics.
- Compatibility và deprecation policy.
- Error/retry behavior và rate limits.
- Ownership của producer, consumer và mapping.

### Schema versioning

Breaking change cần version mới và migration window. Consumer phải bỏ qua field mới không bắt buộc nhưng không được hiểu sai field cũ. Thay đổi enum cần quy định unknown value behavior; không map unknown state thành Ready.

### Contract tests

Producer kiểm tra payload đúng schema. Consumer kiểm tra backward compatibility, null/missing fields, unknown enum, duplicate event, out-of-order version và deletion semantics. Schema registry hoặc contract test pipeline giúp phát hiện thay đổi trước production.

## 15. Cache và degraded mode: giữ khả dụng mà không đánh lừa người dùng

Cache giúp portal nhanh và giảm tải source APIs. Nhưng cache có thể khiến dữ liệu cũ tiếp tục được dùng sau khi owner hoặc resource state đã đổi.

### Cache metadata

Mỗi cache entry nên có value, source reference, fetchedAt/observedAt, sourceVersion/ETag, TTL, freshness class, last refresh status/error, staleSince, refresh attempt và invalidation key/event.

### Stale-while-revalidate

Với discovery metadata ít rủi ro, portal có thể hiển thị last-known value trong lúc refresh. UI phải đánh dấu Stale và cho biết timestamp. Với authorization, owner routing critical hoặc destructive operation, phải revalidate authoritative source hoặc từ chối/chuyển pending nếu dữ liệu quá hạn.

### Không dùng cache để cấp quyền

Cache của group membership hoặc owner có thể trễ sau offboarding/transfer. Authorization engine cần freshness policy riêng, authoritative lookup hoặc event-driven revocation. Cache hit không phải bằng chứng current membership.

### Degraded mode phải theo risk

- Discovery: có thể hiển thị last-known data kèm warning.
- Documentation: có thể dùng cache dài hơn.
- Incident routing: refresh on-call source; nếu unavailable dùng escalation fallback.
- Production authorization: fail closed hoặc require explicit approved fallback.
- Destructive operation: yêu cầu current ownership/resource state.
- Billing: hiển thị period/source lag thay vì tuyên bố số liệu real-time.

## 16. Ownership và status không được cập nhật bằng một transaction tưởng tượng

Catalog thường tổng hợp nhiều hệ thống độc lập. Không thể giả định cập nhật owner, IAM, on-call và provider resources xảy ra atomically.

### Saga cho ownership transfer

- Tạo transfer operation và ghi snapshot current state.
- Validate owner mới và approval.
- Cập nhật catalog authority.
- Đồng bộ repository teams/permissions.
- Cập nhật on-call/escalation.
- Review resource access và data stewardship.
- Reconcile từng system và verify.
- Nếu một step fail, giữ operation Partial/RecoveryRequired và giao owner xử lý.

### Không rollback về owner cũ một cách mù quáng

Nếu catalog update thành công nhưng Git permission update lỗi, có thể cần giữ owner transfer ở trạng thái partial và tiếp tục remediation. Rollback có thể tạo thêm drift nếu team mới đã bắt đầu nhận trách nhiệm. Quyết định compensation phải dựa trên current observed state và authority.

### Effective date

Một transfer có thể có effectiveAt trong tương lai. Cần phân biệt proposed owner, accepted owner và active owner. Trước effectiveAt, current owner vẫn chịu trách nhiệm; sau effectiveAt, policy áp dụng owner mới theo workflow đã xác nhận.

## 17. Data quality: đo độ đầy đủ, chính xác và freshness

Catalog quality không thể đánh giá chỉ bằng số lượng record. Một record đầy đủ field nhưng owner sai hoặc health cũ vẫn gây rủi ro.

- Completeness: field bắt buộc có giá trị.
- Validity: giá trị đúng schema và allowed set.
- Accuracy: khớp authoritative source hoặc evidence.
- Consistency: không mâu thuẫn giữa các projection có authority.
- Freshness: được cập nhật trong TTL.
- Uniqueness: không có duplicate entity.
- Lineage: biết nguồn và biến đổi dữ liệu.
- Timeliness: độ trễ từ source change tới catalog update.
- Accountability: có owner xử lý quality issue.

### Quality rules

- Service production phải có active owner team và on-call route.
- Owner team phải tồn tại trong team registry.
- Critical service phải có verified dependency graph.
- Runtime status phải có observedAt trong freshness window.
- Retired service không được có active deployment hoặc credential mà chưa có exception.
- Mọi resource reference phải map tới tenant/account đúng.
- Duplicate stable IDs phải được quarantine.

Không dùng completeness thay accuracy. Một field owner luôn có giá trị không có nghĩa owner đúng. Quality score nên tách từng chiều và gắn evidence.

## 18. Authorization và workflow phải phản ứng với metadata stale

Catalog metadata có thể được dùng để quyết định ai được approve, ai được deploy và resource thuộc tenant nào. Vì vậy, stale metadata phải có semantics trong policy.

### Policy theo freshness

- Owner field stale: không tự route approval tới owner cũ.
- Team membership stale: revalidate với IdP hoặc hold request.
- Resource tenant conflict: deny/hold operation và mở reconciliation.
- Health stale: không tuyên bố service Ready; kiểm tra observer.
- Data classification unknown: áp mức bảo vệ cao hơn hoặc yêu cầu steward review.
- On-call cache stale: dùng paging source/fallback escalation.

### Revalidation points

Revalidate khi tạo hoặc thay đổi production resource, cấp/renew privileged access, approve/execute operation, chuyển ownership, xóa/retire resource, cross-tenant access hoặc destructive action.

Không biến mọi stale field thành hard failure. Description stale có thể chỉ cần cảnh báo; owner stale khi cấp production permission cần hold. Policy nên ghi reason code, freshness threshold và fallback path để developer hiểu bước tiếp theo.

## 19. Observability cho catalog synchronization

Catalog cần tự quan sát chất lượng ingestion và reconciliation, không chỉ hiển thị trạng thái của service được catalog hóa.

### Metrics

- Sync lag theo source/domain.
- Event delivery success/retry/dead-letter rate.
- Stale field/entity count và age.
- Conflict count và unresolved conflict age.
- Reconciliation drift count.
- Duplicate/orphan entity count.
- Tombstone/resurrection attempts.
- Source API error/rate-limit.
- Projection update latency.
- Owner routing failure.
- Critical action blocked vì stale metadata.
- Last successful full reconciliation.

### Dashboard và alert

Phân đoạn theo source, entity type, criticality và team. Hiển thị oldest stale record, conflict queue, source outage, event lag và reconciliation backlog. Alert khi critical source vượt freshness SLO, owner transfer không propagate, event sequence gap không được reconcile, production service không có active owner/on-call hoặc provider state khác catalog quá ngưỡng.

## 20. Catalog API và user experience

Portal nên giúp người dùng phân biệt dữ liệu hiện tại, dữ liệu cache và dữ liệu chưa xác minh. Không che giấu uncertainty sau một badge xanh.

### UI cần hiển thị

- Owner team và role của owner.
- Source/provenance cho field quan trọng.
- Last verified/observed time.
- Freshness state: Current, Stale, Unknown, Unavailable, Conflict.
- Desired state tách khỏi observed state.
- Dependency và source links.
- Ownership transfer action hoặc report issue workflow.
- Error/next action khi sync bị lỗi.

### API response nên mang freshness

~~~json
{
  "serviceId": "svc-271",
  "owner": {
    "teamId": "team://billing",
    "source": "ownership-registry",
    "sourceVersion": 42,
    "observedAt": "2026-12-01T11:00:00Z",
    "freshness": "CURRENT"
  },
  "runtime": {
    "desired": "RUNNING",
    "observed": "HEALTHY",
    "observedAt": "2026-12-01T10:59:30Z",
    "freshness": "STALE"
  }
}
~~~

Ví dụ này cho thấy owner hiện tại nhưng runtime observation đã stale. Consumer phải dùng freshness theo từng field; không suy luận toàn bộ service Current chỉ từ một field.

### Error message

Thông báo cần nêu source nào không đồng bộ, field nào bị ảnh hưởng, timestamp gần nhất, workflow nào đang bị hold và ai chịu trách nhiệm. Không đưa provider token hoặc dữ liệu nhạy cảm vào UI.


## 21. Sự cố 1: incident được route tới team owner cũ

### Triệu chứng

Service invoice-api đã chuyển từ Payments sang Billing. Catalog vẫn hiển thị Payments, nên alert, access request và incident ticket được gửi tới team cũ. Team cũ không còn trực service; team mới không thấy sự kiện.

### Nguyên nhân gốc

- Ownership transfer chỉ đổi trong repository hoặc chat.
- Catalog không có authoritative ownership registry.
- Team rename/disable không phát event tới consumer.
- On-call schedule và service owner bị gộp thành một field.
- Không có freshness check khi route alert hoặc approval.

### Khôi phục

1. Xác định business/service owner có authority tại thời điểm incident.
2. Đối chiếu ownership workflow, team registry và on-call source.
3. Route incident tới team đang chịu trách nhiệm, dùng escalation fallback nếu cần.
4. Sửa ownership bằng transfer workflow có acceptance.
5. Đồng bộ repository, access bindings, cost allocation và support route.
6. Reconcile catalog projection và xác minh owner/on-call.
7. Ghi audit event về sai lệch và các request/alert bị route sai.

### Phòng ngừa

Ownership transfer phải là workflow có effective date, acceptance, audit và reconciliation. Critical routing phải đọc nguồn on-call hiện tại hoặc dùng fallback rõ ràng khi source unavailable.

## 22. Sự cố 2: catalog báo Ready nhưng resource đã bị xóa ở provider

### Triệu chứng

Catalog hiển thị database Ready. Developer tiếp tục deploy và ứng dụng lỗi kết nối. Provider inventory cho thấy database đã bị xóa trong một thao tác cleanup trước đó.

### Nguyên nhân gốc

- Catalog cập nhật Ready khi nhận response create, không có observer verification.
- Provider deletion event bị mất.
- Polling job dừng nhưng UI không đánh dấu data stale.
- Cache không có timestamp/freshness state.
- Workflow downstream tin catalog boolean mà không revalidate resource existence.

### Khôi phục

- Chuyển observed state thành Unknown/Stale hoặc Deleted sau khi xác minh provider.
- Chặn workflow phụ thuộc database cho tới khi resource được khôi phục hoặc tạo lại theo policy.
- Kiểm tra backup/restore và data loss exposure.
- Reconcile IaC, catalog, provider inventory và dependency graph.
- Gửi incident tới resource owner và service owner.
- Cập nhật Ready chỉ sau khi connectivity và postconditions được verify.

### Phòng ngừa

Tách desired/observed state, ghi observedAt và source. Production workflow phải kiểm tra freshness/existence tại thời điểm dùng; không dựa vào badge Ready không có timestamp.

## 23. Sự cố 3: event owner cũ đến muộn ghi đè transfer mới

### Triệu chứng

Ownership transfer sang Billing hoàn tất. Vài phút sau catalog hiển thị lại Payments. Mỗi lần reconciliation chạy, owner lại đổi qua lại và approval task được gửi sai team.

### Nguyên nhân gốc

- Consumer xử lý event theo receivedAt thay vì source version.
- Không deduplicate event.
- Các worker cập nhật cùng entity song song không có per-entity ordering.
- Manual edit và webhook cùng ghi một field.
- Không giữ audit event stale bị reject.

### Khôi phục

1. Pause consumer gây ghi đè nếu đang tạo thêm side effect.
2. Xác định authoritative owner/version hiện tại.
3. Sửa projection bằng source version mới nhất.
4. Dọn approval/notification duplicate theo operation state.
5. Reprocess event sau khi thêm version guard và idempotency.
6. Chạy reconciliation full cho entity bị ảnh hưởng.
7. Kiểm tra các workflow đã dùng owner sai trong khoảng thời gian đó.

### Phòng ngừa

Dùng monotonic version/generation, per-entity ordering, deduplication và conflict queue. Timestamp nhận event không được dùng thay source ordering khi clock hoặc delivery không đảm bảo.

## 24. Sự cố 4: source identity outage làm catalog cấp quyền theo membership cũ

### Triệu chứng

Một thành viên đã bị remove khỏi team nhưng identity sync bị outage. Catalog cache vẫn cho thấy người đó là service owner/approver. Request production được approve dựa trên membership cũ.

### Nguyên nhân gốc

- Authorization dùng catalog projection làm nguồn duy nhất.
- Membership cache không có TTL/freshness policy theo risk.
- Sync failure không phát cảnh báo.
- Workflow không revalidate trước privileged action.
- UI không thể hiện membership đang stale.

### Khôi phục

- Hold/revoke grant và pending operations phụ thuộc membership cũ.
- Revalidate actor/approver trực tiếp với identity authority khi phục hồi.
- Kiểm tra provider actions đã thực hiện và đánh giá impact.
- Cập nhật owner/membership projection từ authoritative source.
- Thu hồi session/credential theo provider semantics nếu cần.
- Mở incident audit và ghi lại thời gian source stale.

### Phòng ngừa

Membership dùng cho authorization phải có freshness policy nghiêm. Khi source unavailable, production privilege request fail closed hoặc chuyển PendingRevalidation; discovery có thể dùng last-known value kèm cảnh báo.

## 25. Runbook xử lý catalog drift và stale state

### Triage

1. Xác định entity ID, field sai và workflow/incident bị ảnh hưởng.
2. Xem source, source version, observedAt, ingestedAt và sync status.
3. Kiểm tra authority matrix cho field đó.
4. So sánh source record, catalog projection và provider observed state.
5. Xác định event gap, out-of-order, mapping bug, manual override hay source outage.
6. Đánh giá risk: discovery, routing, authorization, destructive action hay billing.
7. Hold workflow nhạy cảm nếu evidence không đủ mới.
8. Sửa mapping/consumer hoặc cập nhật qua authoritative workflow.
9. Chạy reconciliation và verify projection.
10. Kiểm tra side effects đã phát sinh từ metadata sai.
11. Thông báo owner/requester và cập nhật incident record.
12. Đóng incident khi freshness, consistency và downstream workflow đã được xác minh.

### Không sửa projection trực tiếp để đóng incident

Manual database edit có thể che symptom nhưng không sửa nguồn hoặc mapping. Nếu cần emergency override, ghi reason, actor, approver, expiry và remediation task; sau đó reconcile với authority.

### Evidence cần giữ

Lưu source snapshot/version, event IDs, timestamps, rejected stale updates, before/after projection, affected decisions/operations, provider state và verification result. Không lưu raw secret/token.

## 26. Lộ trình xây catalog đáng tin cậy

### Giai đoạn A — Inventory và authority

- Liệt kê entity types và field đang được catalog hóa.
- Gán authoritative source theo từng field.
- Xác định owner, consumer và risk khi dữ liệu sai.
- Đo baseline stale, conflict, duplicate và orphan records.
- Chọn critical fields: owner, tenant, membership, resource existence, runtime health.

**Đầu ra:** Authority matrix và data quality baseline.

### Giai đoạn B — Contract và freshness

- Chuẩn hóa stable IDs, schema, enum và timestamps.
- Thêm source reference, version, observedAt và ingestedAt.
- Định nghĩa freshness class/TTL theo use case.
- Chuẩn hóa event ID, sequence, idempotency và tombstone.
- Thêm contract tests và schema compatibility.

**Đầu ra:** Catalog projection có provenance và freshness.

### Giai đoạn C — Sync và reconciliation

- Kết hợp event-driven update với periodic polling.
- Thêm per-entity ordering, deduplication và retry/DLQ.
- Xây reconciliation loop và conflict queue.
- Tách desired state khỏi observed state.
- Thêm owner transfer workflow và audit.
- Alert sync lag, stale critical fields và reconciliation gap.

**Đầu ra:** Drift được phát hiện và sửa có kiểm soát.

### Giai đoạn D — Policy và operations integration

- Enforce freshness policy tại authorization và privileged workflows.
- Revalidate owner/membership/resource trước action nhạy cảm.
- Hiển thị Current/Stale/Unknown/Conflict trong portal/API.
- Route incident/approval theo authority và on-call source.
- Diễn tập source outage, out-of-order event và provider mismatch.
- Đo SLO cho catalog freshness và owner routing.

**Đầu ra:** Catalog đáng tin cậy cho discovery, workflow và operations.

## 27. Developer experience: hiển thị nguồn và độ mới đúng ngữ cảnh

Developer cần biết liệu họ có thể tin dữ liệu đang xem và phải làm gì khi catalog chưa xác minh được.

### Trải nghiệm nên có

- Owner hiển thị team ID/name và role rõ ràng.
- Field quan trọng có source/provenance và last verified time.
- Desired state và observed state tách riêng.
- Stale/Unknown/Conflict có lời giải thích và next action.
- Nút report issue hoặc request ownership transfer tạo workflow có audit.
- Deep link tới authoritative source nếu người dùng có quyền.
- Search không trả record tombstoned như service active.
- Catalog API trả freshness metadata để CLI và automation xử lý giống portal.

### Không bắt developer tự làm data steward

Developer có thể báo owner sai hoặc resource stale. Platform/data owner chịu trách nhiệm xác minh, sửa mapping và reconcile. Không yêu cầu developer đi sửa bốn hệ thống chỉ để cập nhật một ownership field.

### Không che giấu uncertainty

Nếu source không truy cập được, nói rõ catalog đang hiển thị last-known value tại thời điểm nào. Người dùng có thể tiếp tục đọc docs, nhưng action nhạy cảm phải tuân freshness policy.

## 28. Metrics: đo chất lượng catalog và tác động downstream

| Metric | Cách đo | Ý nghĩa |
|---|---|---|
| Critical field freshness | Tỷ lệ field critical trong TTL | Độ mới dữ liệu |
| Owner accuracy | Tỷ lệ owner khớp authority | Chất lượng routing |
| Owner transfer propagation | Thời gian từ accepted transfer tới mọi projection | Hiệu quả handoff |
| Sync lag p50/p95 | Source update tới catalog ingest | Độ trễ |
| Reconciliation drift rate | Entity/field lệch mỗi kỳ | Mức drift |
| Conflict resolution age | Thời gian conflict còn mở | Khả năng xử lý |
| Duplicate/orphan rate | Entity duplicate hoặc thiếu owner | Chất lượng identity |
| Event gap/reorder rate | Sequence gap và stale event bị reject | Độ tin cậy pipeline |
| Source availability | Uptime/latency/rate-limit của source | Dependency health |
| Stale-data authorization blocks | Workflow bị hold do stale evidence | Tác động policy |
| Misrouted incident rate | Incident gửi sai owner/on-call | Tác động vận hành |
| False Ready rate | Catalog Ready nhưng provider/health không đạt | Độ tin cậy status |
| Tombstone resurrection | Record deleted bị tạo lại ngoài ý muốn | Chất lượng delete handling |
| Manual correction volume | Số override/edit thủ công | Toil và automation gap |
| Catalog issue resolution time | Từ report tới verified fix | Developer experience |

### Phân đoạn metric

Theo source, field, entity type, criticality, tenant và consumer workflow. Một tỷ lệ freshness tổng thể cao vẫn có thể che việc owner hoặc production membership của một nhóm service quan trọng đang stale.

### Đặt SLO theo risk

Owner/on-call routing và authorization metadata cần freshness SLO nghiêm hơn service description. Nếu source provider không đáp ứng, ghi dependency limitation và thiết kế fallback; không hứa real-time khi kiến trúc chỉ polling mỗi giờ.

## 29. Anti-pattern và dấu hiệu trưởng thành

| Anti-pattern | Dấu hiệu | Cách cải thiện |
|---|---|---|
| Catalog as source of everything | Mọi field đều được sửa trực tiếp trong portal | Authority matrix theo field |
| Owner as free text | Team name không resolve được | Stable team ID và registry |
| Creator owns forever | Creator rời team nhưng vẫn là owner | Transfer lifecycle |
| Ready without timestamp | Status không có source/observedAt | Observed state và freshness |
| One TTL for all | Description và membership cùng cache policy | Risk-based freshness |
| Webhook is truth | Event mất làm projection sai vĩnh viễn | Polling/reconciliation |
| Last event wins | Event cũ ghi đè event mới | Source version/sequence |
| 404 means delete | Source outage xóa record | Tombstone confirmation |
| Cache authorizes | Membership stale vẫn cấp quyền | Authoritative revalidation |
| Manual edit hides drift | Sửa catalog nhưng không sửa source | Audited override + reconcile |
| Green badge hides unknown | UI không phân biệt stale/unavailable | Explicit freshness states |
| No data owner | Conflict tồn đọng không ai xử lý | Quality owner và SLA |

### Maturity progression

1. **Directory:** catalog lưu service names và links.
2. **Owned catalog:** entity có stable ID, owner và lifecycle.
3. **Provenance-aware:** field có source, version và timestamps.
4. **Freshness-aware:** stale/unknown/conflict có semantics và UI.
5. **Reconciled:** event sync, polling, ordering và drift correction.
6. **Policy-integrated:** authorization/workflow revalidate critical metadata.
7. **Operational data product:** có SLO, owner, quality metrics, incident process và feedback loop.

## 30. Checklist nghiệm thu: catalog đúng owner và trạng thái có thể tin cậy

- [ ] Mỗi entity có stable ID; display name không được dùng làm primary key.
- [ ] Authority matrix được định nghĩa theo từng field/domain.
- [ ] Service owner, business owner, data owner, on-call và capability owner được phân biệt.
- [ ] Owner reference resolve tới team registry và có lifecycle.
- [ ] Ownership transfer có requester, approver, acceptance, effective date và audit.
- [ ] Team disable/rename và membership changes propagate tới consumer.
- [ ] Mỗi field quan trọng có source, source version, observedAt và ingestedAt.
- [ ] Freshness TTL được phân loại theo risk/use case.
- [ ] Current, Stale, Unknown, Unavailable, Conflict và Tombstoned có semantics rõ.
- [ ] Desired state tách khỏi observed provider state.
- [ ] Last-known value được gắn timestamp và không được giả làm current.
- [ ] Event sync có signature/authentication, event ID, version/sequence và idempotency.
- [ ] Out-of-order/duplicate events không ghi đè projection mới.
- [ ] Polling/reconciliation phát hiện event gap và stale projection.
- [ ] Field-level conflict có precedence, owner và review path.
- [ ] Manual override có reason, approver, expiry và audit.
- [ ] Rename/merge/split/delete giữ lineage và stable references.
- [ ] Tombstone không bị resurrect bởi event cũ.
- [ ] 404, permission denied và timeout được phân biệt trước khi delete.
- [ ] Cache có TTL, source version, refresh status và invalidation.
- [ ] Degraded mode khác nhau theo discovery, routing, authorization và destructive action.
- [ ] Authorization revalidate owner/membership/resource metadata khi cần.
- [ ] Catalog Ready dựa trên observed evidence có timestamp.
- [ ] Dashboard theo dõi sync lag, stale fields, conflicts và reconciliation backlog.
- [ ] Alert khi owner/on-call critical stale hoặc production resource mismatch.
- [ ] Runbook xử lý source outage, event gap, owner drift và false Ready.
- [ ] Incident response kiểm tra downstream decisions/operations bị ảnh hưởng.
- [ ] Catalog API trả provenance/freshness cho portal, CLI và automation.
- [ ] Data quality metrics tách completeness, validity, accuracy, freshness và uniqueness.
- [ ] Có owner/SLO cho catalog data product và từng source integration.

### Kết luận

**Catalog sai chủ sở hữu hoặc hiển thị trạng thái nguồn đã cũ** có thể làm hỏng nhiều quyết định của Internal Developer Platform: route incident sai team, cấp quyền theo membership cũ, triển khai dựa trên resource không còn tồn tại hoặc bỏ sót drift. Vấn đề cốt lõi là catalog thường tổng hợp dữ liệu từ nhiều hệ thống nhưng không chỉ rõ nguồn authoritative, thời điểm quan sát, semantics của trạng thái và trách nhiệm xử lý xung đột.

Một catalog đáng tin cậy cần **stable identity, field-level authority, ownership lifecycle, provenance, freshness metadata, desired/observed separation, event ordering, idempotent sync, reconciliation, tombstones, risk-based degraded mode và quality SLO**. Khi catalog thể hiện cả giá trị lẫn độ tin cậy của giá trị đó, portal, authorization, provisioning và incident response có thể dùng chung ngữ cảnh mà không biến dữ liệu cũ thành sự thật hiện tại.



