# Xác định nguồn có thẩm quyền cho danh tính, catalog và trạng thái triển khai

Internal Developer Platform (IDP) thường kết nối nhiều hệ thống: HRIS quản lý thông tin nhân sự, Identity Provider (IdP) xác thực người dùng, directory quản lý group, service catalog mô tả service và owner, Git lưu cấu hình mong muốn, CI/CD tạo release, artifact registry lưu binary, còn Kubernetes hoặc cloud control plane phản ánh tài nguyên đang chạy. Mỗi hệ thống nắm một phần dữ liệu có giá trị. Nếu không xác định rõ hệ thống nào có thẩm quyền cho từng thuộc tính, các bản ghi dễ mâu thuẫn: email khác nhau giữa hai nơi, service catalog ghi owner cũ, pipeline báo deploy thành công nhưng workload đã crash, hoặc portal hiển thị một release không còn chạy.

Tích hợp hệ thống đáng tin cậy bắt đầu từ việc xác định nguồn có thẩm quyền (authoritative source) cho từng loại dữ liệu và từng trường dữ liệu. Một hệ thống có thể là nơi ghi nhận chính thức cho một thuộc tính, trong khi các hệ thống khác giữ bản sao phục vụ tìm kiếm, dashboard hoặc workflow. Bản sao cần biết nguồn gốc, thời điểm cập nhật và cách phát hiện khi dữ liệu đã lỗi thời. Khi có thay đổi, IDP phải đồng bộ có kiểm soát, xử lý event trùng hoặc đến sai thứ tự, và đối soát trạng thái thực tế với trạng thái mong muốn.

Bài viết tập trung vào ba miền dữ liệu quan trọng: danh tính và quan hệ làm việc; service catalog và ownership; trạng thái triển khai và runtime. Nội dung cũng trình bày cách lập source-of-truth matrix, thiết kế integration contract, phân biệt desired state với observed state, xử lý xung đột, bảo đảm freshness và xây dựng quy trình reconciliation.

## Authoritative source là gì?

Authoritative source là hệ thống được tổ chức chỉ định làm nơi có thẩm quyền ghi nhận hoặc xác nhận một dữ liệu cụ thể. Nguồn có thẩm quyền chịu trách nhiệm về quy tắc tạo, sửa, hiệu lực và vòng đời của dữ liệu đó. Các hệ thống khác có thể tiêu thụ, cache hoặc tạo read model, nhưng không tự ý ghi đè dữ liệu gốc nếu không có hợp đồng đồng bộ rõ ràng.

Không nên chỉ định một hệ thống làm nguồn chuẩn cho toàn bộ domain. Ví dụ, HRIS có thể là nguồn chuẩn về tình trạng employment, IdP là nguồn chuẩn về trạng thái xác thực, directory là nguồn chuẩn về group membership đã đồng bộ, còn authorization service quyết định quyền truy cập cuối cùng vào một resource. Những dữ liệu liên quan nhưng khác ngữ nghĩa cần có authority riêng.

### Phân biệt các vai trò dữ liệu

| Vai trò | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Authoritative source | Nơi có thẩm quyền cho một field hoặc domain | HRIS cho employment status |
| System of record | Hệ thống ghi nhận chính thức theo quy trình nghiệp vụ | Service catalog cho service ownership đã được phê duyệt |
| System of action | Hệ thống thực thi thay đổi | IAM connector thêm group membership; deployment controller rollout workload |
| Read model / replica | Bản sao tối ưu cho truy vấn hoặc hiển thị | Portal index service metadata để tìm kiếm |
| Observed-state provider | Nguồn quan sát trạng thái thực tế | Kubernetes API hoặc cloud resource API |
| Derived data producer | Hệ thống tính dữ liệu suy ra từ nhiều nguồn | Dashboard tính deployment health từ rollout và telemetry |

Một hệ thống có thể đảm nhiệm nhiều vai trò. Điều quan trọng là ghi rõ vai trò theo từng dữ liệu. Portal có thể hiển thị service owner nhưng không nên trở thành nơi tự quyết định owner nếu catalog mới là system of record.

### Authority được xác định theo field

Ví dụ, một bản ghi service có thể chứa:

- `service_id`: do service registry cấp và quản lý;
- `display_name`: do service owner cập nhật qua catalog workflow;
- `owner_team`: do service catalog quản lý sau approval;
- `repository_url`: có thể lấy từ catalog hoặc repository metadata theo quy tắc đã chọn;
- `desired_version`: được xác định từ release/configuration source;
- `running_digest`: được quan sát từ runtime workload;
- `deployment_health`: được tính từ rollout controller và health signals.

Không nên giả định tất cả field trong cùng một JSON object có cùng nguồn chuẩn. Cần có field-level ownership và quy tắc đồng bộ cho từng trường.

## Lập source-of-truth matrix

Source-of-truth matrix là tài liệu nền tảng để thiết kế connector và xử lý xung đột. Mỗi dòng nên xác định field, nguồn chuẩn, hệ thống tiêu thụ, write path, read path, thời gian đồng bộ, owner và hành vi khi nguồn không khả dụng.

### Ma trận gợi ý cho IDP

| Domain / field | Nguồn có thẩm quyền | Hệ thống tiêu thụ | Ghi chú |
| --- | --- | --- | --- |
| Person immutable ID | HRIS hoặc identity governance | IdP, directory, IDP, ứng dụng | Không dùng email làm khóa chính |
| Employment status / effective date | HRIS hoặc contractor management | IdP, provisioning, access governance | Kích hoạt joiner/mover/leaver |
| Authentication state | IdP | Portal, API gateway, ứng dụng | Disable login không tự thu hồi mọi session ở target |
| Group membership | Directory/group management hoặc governance service | Git, CI/CD, cloud IAM, Kubernetes | Cần phân biệt group nguồn và group đích |
| Application entitlement | IAM/authorization service hoặc application owner theo domain | Các hệ thống đích | Gắn với action và resource scope |
| Service ID | Service registry/catalog | Portal, CI/CD, observability, inventory | ID ổn định, không phụ thuộc display name |
| Service owner team | Service catalog sau approval | On-call, repository, cost, access policy | Ownership khác với người tạo service |
| Service metadata/dependencies | Catalog hoặc source repo theo field ownership | Portal, architecture map, policy engine | Quy định field nào do catalog hay repo quản lý |
| Desired deployment config | Git/GitOps repository hoặc release configuration service | Deployment controller | Đây là trạng thái mong muốn |
| Build/release evidence | CI/CD và artifact registry | Promotion workflow, catalog | Commit, digest, provenance, test evidence |
| Running workload state | Kubernetes/cloud control plane | Deployment view, inventory | Phản ánh trạng thái đã quan sát |
| Runtime health | Monitoring/telemetry system và health controller | Portal, alerting | Dữ liệu suy ra, có freshness và sampling |
| Resource inventory | Cloud inventory/control plane hoặc resource registry | Catalog, cost, policy | Cần đối soát resource orphan |
| Cost and billing usage | Cloud billing/FinOps platform | Budget dashboard, catalog | Catalog có thể giữ cost center, không phải billing total |

Ma trận trên là mẫu khởi đầu. Tổ chức cần chỉ định owner và authority thực tế cho từng field. Nếu hai hệ thống cùng có khả năng ghi, phải nêu rõ hệ thống nào được phép ghi trong trường hợp nào và cách giải quyết xung đột.

### Các thuộc tính cần ghi trong ma trận

Ngoài tên nguồn, nên ghi:

- field name và schema/type;
- business definition và allowed values;
- authoritative system và accountable owner;
- write path và actor có quyền thay đổi;
- consumer và cách đọc;
- effective time, updated time và source version;
- expected freshness hoặc synchronization SLA;
- behavior khi source unavailable;
- conflict resolution rule;
- retention và audit requirement;
- cách reconcile với hệ thống đích.

Ma trận cần được version hóa và review khi thêm integration mới. Nếu một connector mới tạo thêm write path, cần cập nhật ma trận trước khi triển khai để tránh xuất hiện một nguồn ghi không được kiểm soát.

## Quản lý nguồn chuẩn cho danh tính

Danh tính thường bắt đầu từ HRIS hoặc hệ thống quản lý contractor, nhưng xác thực và authorization được thực hiện qua nhiều lớp. Cần phân biệt person record, digital identity, authentication state, group membership và entitlement.

### Tách person, identity và principal

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Person | Con người hoặc cá nhân có quan hệ làm việc/hợp tác | Nhân viên, contractor, vendor |
| Identity | Hồ sơ số dùng để xác thực trong một identity domain | Account trong IdP |
| Principal | Định danh được hệ thống dùng để kiểm tra quyền | OIDC subject, user ID, service principal |
| Group | Tập principal có chung membership rule | `team-payments-platform` |
| Entitlement | Quyền được cấp cho principal/group trên resource | Deploy staging của `ledger-api` |

Một person có thể có nhiều identity trong các tenant hoặc hệ thống khác nhau. Một workload không phải person; workload identity cần có owner là team/service và lifecycle riêng. Mapping giữa các ID phải dựa trên immutable identifier hoặc federation subject ổn định, không dựa vào display name.

### Authority theo từng lớp identity

- HRIS hoặc vendor management quản lý employment/contract status, manager, sponsor, team assignment và effective date.
- IdP quản lý authentication, MFA, federation, session và trạng thái account đăng nhập.
- Directory/group service quản lý group membership được provision.
- IAM/authorization service quản lý entitlement hoặc policy decision theo resource/action.
- IDP service catalog quản lý service owner, team contact và workload identity association.
- Hệ thống đích như Git, cloud IAM và Kubernetes thực thi permission đã provision.

Khi một người chuyển team, HRIS có thể phát event thay đổi team; directory cập nhật group; connector thay đổi permission ở hệ thống đích. Việc cập nhật HRIS không tự động chứng minh quyền cũ đã được gỡ khỏi mọi nơi. Cần acknowledgement và reconciliation.

### Dùng immutable identifier

Email hoặc username có thể đổi khi đổi tên, domain hoặc đơn vị. Một địa chỉ email có thể được tái sử dụng theo policy của tổ chức. Vì vậy, dùng email làm khóa join giữa HRIS, IdP và ứng dụng có thể tạo mapping sai.

Nên lưu:

- person ID ổn định từ nguồn chuẩn;
- IdP issuer/tenant và subject;
- principal ID ở hệ thống đích;
- source version hoặc event sequence;
- trạng thái và effective date;
- mapping owner và thời điểm xác minh.

Nếu không tìm thấy mapping, hệ thống nên đưa record vào trạng thái cần đối soát thay vì tự tạo một principal mới dựa trên email. Điều này đặc biệt quan trọng với leaver/rehire và external identity.

### Identity lifecycle và đồng bộ quyền

Joiner, mover và leaver là các event nghiệp vụ. IDP có thể orchestrate provisioning, nhưng cần giữ rõ nguồn chuẩn và trạng thái từng target:

1. Nhận lifecycle event từ nguồn có thẩm quyền.
2. Xác minh event ID, source version và effective time.
3. Tính desired identity/group/entitlement state.
4. Provision hoặc revoke ở IdP, directory và ứng dụng đích.
5. Nhận acknowledgement và ghi kết quả.
6. Retry lỗi tạm thời, xử lý dead-letter và reconciliation.
7. Chỉ báo hoàn tất khi các target quan trọng đã đạt trạng thái yêu cầu hoặc có ngoại lệ được phê duyệt.

Không nên để portal trở thành nơi sửa employment status. Portal có thể cho phép request quyền hoặc cập nhật profile không authoritative, nhưng thay đổi HR data phải đi qua nguồn có thẩm quyền.

## Quản lý nguồn chuẩn cho service catalog

Service catalog là nơi tổ chức hiểu service nào tồn tại, ai sở hữu, phụ thuộc vào đâu, đang ở lifecycle nào và có mức criticality ra sao. Catalog có thể là system of record cho metadata ownership, nhưng một số thông tin kỹ thuật có thể được đồng bộ từ repository hoặc runtime inventory.

### Service identity ổn định

Mỗi service cần một `service_id` ổn định. Display name, repository hoặc team có thể thay đổi mà không làm thay đổi định danh service. Nếu dùng tên repository làm ID, rename hoặc chuyển repository có thể làm đứt dashboard, alert, dependency map và deployment history.

Một record catalog có thể gồm:

| Nhóm field | Ví dụ | Authority gợi ý |
| --- | --- | --- |
| Identity | `service_id`, `display_name`, aliases | Service catalog/registry |
| Ownership | `owner_team`, technical contact, escalation | Catalog sau owner approval |
| Source | Repository, code path, CODEOWNERS reference | Catalog hoặc source control theo quy ước |
| Lifecycle | Experimental, active, deprecated, retired | Catalog workflow |
| Classification | Criticality, data classification, compliance tags | Owner + security/data governance |
| Dependencies | Upstream/downstream service, database, queue | Catalog, IaC hoặc discovery có validation |
| Runtime | Cluster, namespace, cloud account, region | Runtime inventory/control plane |
| Delivery | Pipeline, artifact, release channel | CI/CD và registry |
| Observability | Dashboard, SLO, alert route | Monitoring/catalog integration |
| Cost | Cost center, budget owner | Catalog/FinOps master data |

Không nên để mọi field đều do catalog operator nhập thủ công. Metadata kỹ thuật có thể được sync tự động từ Git hoặc runtime; ownership và classification thường cần approval. Mỗi field cần source và write policy riêng.

### Git as source of truth hay catalog as source of truth?

Hai mô hình đều có thể phù hợp, nhưng cần tránh hai nguồn cùng chỉnh một field mà không có quy tắc.

**Catalog-first:** catalog là nơi chuẩn cho owner, lifecycle, classification và dependency declaration. Repository chứa metadata tham chiếu `service_id`; pipeline đọc catalog để áp dụng policy.

**Git-first:** metadata dạng code trong repository là nguồn chuẩn cho một số field kỹ thuật; catalog index và hiển thị từ repository. Ownership hoặc lifecycle có thể vẫn được quản lý qua catalog workflow.

**Hybrid theo field:** catalog quản lý owner và lifecycle; Git quản lý build/deployment configuration; runtime provider phản ánh resource đang chạy. Đây thường là mô hình rõ ràng nếu ma trận field-level authority được duy trì.

Không nên dùng `last write wins` giữa Git và catalog cho mọi field. Một bot sync có thể ghi đè owner đã được phê duyệt bằng giá trị cũ trong repository. Thay đổi owner nên đi qua workflow có authorization và audit.

### Xử lý service rename, split và merge

Service có thể đổi tên, chuyển repository hoặc tách thành nhiều service. Catalog cần hỗ trợ alias và lifecycle relationship:

- rename: giữ nguyên service ID, cập nhật display name và alias;
- repository transfer: cập nhật source reference, giữ lịch sử release;
- split: tạo service ID mới cho thành phần mới và xác định dependency/ownership;
- merge: deprecate service cũ, liên kết successor và giữ lịch sử;
- retirement: ngừng nhận release mới, cleanup resource và giữ metadata/audit theo retention.

Không tái sử dụng service ID đã retired cho một ứng dụng khác. Điều đó làm lịch sử deployment và audit trở nên không thể diễn giải.

## Quản lý nguồn chuẩn cho trạng thái triển khai

“Deployment status” thường bị dùng như một trường duy nhất, nhưng thực tế có nhiều trạng thái khác nhau: cấu hình mong muốn, pipeline đã chạy, artifact đã tạo, rollout đang diễn ra và workload đang hoạt động. Các trạng thái này có nguồn có thẩm quyền khác nhau.

### Phân biệt desired, released và observed state

| Trạng thái | Câu hỏi | Nguồn có thẩm quyền gợi ý |
| --- | --- | --- |
| Desired state | Hệ thống được yêu cầu chạy cấu hình/version nào? | Git/GitOps repo hoặc deployment configuration service |
| Build state | Pipeline đã tạo artifact nào và kết quả ra sao? | CI/CD build record |
| Release state | Artifact nào đã được kiểm chứng/phê duyệt để promotion? | Release/promotion service và artifact registry evidence |
| Deployment operation state | Lệnh deploy/promotion đang queued, validating, deploying hay failed? | CD controller/orchestrator operation record |
| Observed runtime state | Workload/resource thực tế đang chạy phiên bản nào? | Kubernetes/cloud control plane hoặc runtime agent |
| Health state | Workload có đáp ứng health/SLO không? | Health controller, monitoring và telemetry |

Ví dụ, pipeline có thể báo `deploy succeeded` vì API đã chấp nhận manifest; sau đó Kubernetes rollout thất bại vì image pull error. Build record vẫn thành công, deployment operation có thể failed, observed state cho thấy replica chưa sẵn sàng và health state degraded. Một dashboard chỉ có `status=success` sẽ che khuất khác biệt này.

### Nguồn chuẩn theo mô hình GitOps

Trong GitOps, Git chứa desired configuration; reconciliation controller đọc commit đã được phê duyệt và áp dụng vào cluster. Kubernetes API phản ánh observed resource state. Hai nguồn không cạnh tranh:

- Git trả lời “muốn chạy gì?”;
- controller trả lời “đã áp dụng revision nào và có drift không?”;
- cluster API trả lời “resource hiện đang ở trạng thái nào?”;
- monitoring trả lời “ứng dụng có khỏe theo tín hiệu đã định nghĩa không?”.

Nếu người dùng sửa trực tiếp cluster, observed state có thể lệch desired state. GitOps controller có thể revert thay đổi hoặc đánh dấu drift tùy policy. Không nên cập nhật Git tự động từ mọi thay đổi runtime nếu không có quy trình review; điều đó có thể biến drift ngoài ý muốn thành desired state mới.

### Không suy ra running version từ pipeline cuối cùng

Pipeline cuối cùng thành công chưa chắc là version đang chạy. Một deployment có thể bị rollback, canary chỉ rollout một phần, một region cập nhật chậm hoặc một workload cũ vẫn còn tồn tại. Portal nên hiển thị theo workload/region/replica hoặc deployment target, kèm thời điểm quan sát và rollout state.

Artifact digest là định danh tốt để so sánh. Tag có thể mutable; version string có thể được tái sử dụng nếu registry không enforce immutability. Nên lưu digest, source revision, release ID, config revision và target environment trong deployment record.

## Thiết kế integration contract giữa các hệ thống

Khi đã xác định authority, cần định nghĩa cách hệ thống trao đổi dữ liệu. Contract bao gồm schema, semantics, authentication, versioning, event delivery, error handling và freshness.

### API và event

| Cơ chế | Phù hợp khi | Điều cần quản lý |
| --- | --- | --- |
| Synchronous API | Cần kiểm tra hoặc thay đổi ngay và caller cần response | Timeout, retry, rate limit, idempotency và authorization |
| Webhook | Một hệ thống cần thông báo thay đổi tới consumer | Signature, replay protection, retry và delivery status |
| Event bus | Nhiều consumer cần nhận lifecycle hoặc deployment event | Schema registry, ordering key, duplicate và dead-letter |
| Polling | Source không hỗ trợ event hoặc cần periodic refresh | Cursor, rate limit, freshness và missed update |
| Reconciliation job | Cần so desired state với actual state | Scope, diff, repair policy và audit |

Event thường phù hợp để truyền thay đổi nhanh; API phù hợp để đọc snapshot hoặc thực hiện command; reconciliation bảo đảm hội tụ sau lỗi. Không nên chỉ dựa vào webhook mà không có cách lấy lại snapshot đầy đủ.

### Event envelope

Một event chuẩn nên có metadata dùng chung:

```json
{
  "event_id": "evt-01JXYZ",
  "event_type": "service.owner.changed",
  "schema_version": "1.2",
  "source": "service-catalog",
  "subject": "service:ledger-api",
  "occurred_at": "2026-12-01T10:30:00Z",
  "published_at": "2026-12-01T10:30:01Z",
  "source_version": 42,
  "correlation_id": "transfer-2026-014",
  "data": {
    "previous_owner": "payments-core",
    "new_owner": "payments-platform"
  }
}
```

Consumer dùng `event_id` để deduplicate và `source_version` để bỏ qua event cũ. `occurred_at` biểu thị thời điểm thay đổi nghiệp vụ; `published_at` biểu thị lúc event được phát. Hai thời điểm khác nhau giúp đo event lag.

Không dùng timestamp đơn lẻ làm cơ chế ordering tuyệt đối vì clock skew và event replay có thể gây sai. Nếu source hỗ trợ sequence/version monotonic, ưu tiên dùng version. Nếu không, cần quy tắc xử lý conflict rõ và có thể lấy snapshot mới từ source.

### Idempotency và retry

Provisioning hoặc synchronization command có thể được gửi lại do timeout. API mutation nên hỗ trợ idempotency key hoặc operation ID. Consumer event cần idempotent để cùng một event xử lý hai lần không tạo duplicate account, duplicate service hoặc lặp side effect.

Retry chỉ phù hợp với lỗi tạm thời như timeout, rate limit hoặc service unavailable. Lỗi schema, permission hoặc mapping cần đưa vào trạng thái cần xử lý thay vì retry vô hạn. Dead-letter queue phải có owner, alert và quy trình replay sau khi sửa lỗi.

## Giải quyết xung đột và thay đổi ngoài luồng

Xung đột xảy ra khi hai hệ thống cùng sửa dữ liệu, event đến sai thứ tự hoặc target state bị thay đổi thủ công. Cách giải quyết phụ thuộc loại field và authority, không nên áp dụng một quy tắc chung cho mọi domain.

### Các loại xung đột

| Loại | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Competing writes | Catalog và Git cùng sửa owner | Chỉ một write path được phép; field còn lại read-only hoặc đề xuất change |
| Stale event | Event team cũ tới sau event team mới | So source version/effective time và lấy snapshot authoritative |
| Duplicate event | Webhook được gửi nhiều lần | Deduplicate bằng event ID và idempotent handler |
| Target drift | Kubernetes resource sửa ngoài GitOps | Phát hiện drift; alert, revert hoặc tạo change request theo policy |
| Missing target update | Directory đã đổi group nhưng Git chưa cập nhật | Reconciliation và retry connector |
| Partial failure | Catalog owner đổi nhưng on-call route chưa đổi | Trạng thái transfer partial, action item và repair workflow |
| Unknown owner/source | Resource không map được về service | Quarantine hoặc needs-owner; không tự gán tùy ý |

### Field ownership thay cho last-write-wins

`Last-write-wins` có thể hữu ích cho dữ liệu ít rủi ro như cache metadata, nhưng không phù hợp với employment status, service owner, security classification hoặc production deployment approval. Một bản sao cập nhật muộn có thể ghi đè quyết định có thẩm quyền.

Quy tắc tốt hơn:

1. Xác định field authority.
2. Chỉ chấp nhận mutation từ actor/write path được phép.
3. Kiểm tra source version và effective date.
4. Ghi nhận conflict thay vì âm thầm ghi đè.
5. Lấy snapshot mới từ authoritative source khi cần.
6. Áp dụng desired state tới target bằng operation idempotent.
7. Lưu before/after và audit decision.

Với thay đổi ownership hoặc quyền production, có thể cần approval trước khi cập nhật source of record. Với observed runtime state, target provider là nguồn quan sát; không sửa observed state trong catalog chỉ để làm dashboard trông nhất quán.

### Manual override và emergency change

Đôi khi operator phải thay đổi trực tiếp target trong incident. Override cần có incident/change reference, actor, scope, reason và expiry. Sau khi sự cố kết thúc, cần quyết định:

- giữ thay đổi bằng cách cập nhật desired source qua review;
- revert target về desired state;
- tạo exception có thời hạn;
- hoặc mở remediation task.

Không để manual override tồn tại mà không có owner. Reconciliation có thể phát hiện drift nhưng không tự quyết định mọi thay đổi thủ công đều sai; policy cần phân biệt emergency change được phê duyệt với drift trái phép.

## Độ mới dữ liệu và trạng thái đồng bộ

Một read model có thể đúng tại thời điểm cập nhật nhưng đã cũ khi người dùng xem. Vì vậy, portal nên hiển thị freshness và sync health cho dữ liệu quan trọng.

### Các mốc thời gian cần phân biệt

- `occurred_at`: thời điểm thay đổi xảy ra ở source;
- `published_at`: thời điểm source phát event;
- `received_at`: thời điểm integration nhận event;
- `processed_at`: thời điểm consumer xử lý xong;
- `observed_at`: thời điểm target state được đọc;
- `last_successful_sync_at`: lần đồng bộ gần nhất thành công.

Các mốc này giúp xác định độ trễ nằm ở source, event bus, connector hay target API. Không nên chỉ lưu một `updated_at` do consumer ghi lại vì nó không cho biết dữ liệu gốc đã cũ bao lâu.

### Freshness theo loại dữ liệu

Freshness SLA phụ thuộc rủi ro:

| Dữ liệu | Mức freshness thường cần | Vì sao |
| --- | --- | --- |
| Leaver/disable event | Rất nhanh, theo SLA security nội bộ | Giảm cửa sổ truy cập sau khi rời tổ chức |
| Group/entitlement change | Nhanh và có reconciliation | Quyền mới/cũ cần phản ánh đúng trách nhiệm |
| Service owner | Theo workflow change và catalog sync | Incident route và accountability cần chính xác |
| Desired deployment config | Theo commit/reconciliation interval | Target cần hội tụ về revision được duyệt |
| Observed deployment state | Gần thời gian thực hoặc polling interval công bố | Portal cần phản ánh rollout và drift |
| Cost/billing usage | Theo chu kỳ provider/FinOps | Dữ liệu billing có thể trễ hơn runtime |

Không nên gắn nhãn “real-time” nếu dữ liệu thực tế cập nhật theo batch. Hãy hiển thị `last_synced_at`, source status hoặc stale indicator khi quá freshness threshold.

### Khi source unavailable

Nếu authoritative source không khả dụng, hệ thống cần xác định hành vi theo dữ liệu:

- dữ liệu đọc có thể hiển thị bản sao gần nhất kèm stale marker;
- quyền mới không nên được cấp dựa trên snapshot quá cũ nếu rủi ro cao;
- leaver/revocation có thể cần fail-safe hoặc emergency path;
- deployment promotion có thể bị chặn nếu không xác minh được approval/policy;
- resource cleanup cần tránh hành động phá hủy dựa trên owner metadata không chắc chắn.

Không có một fallback chung. Chính sách phải nêu rõ availability, freshness và risk trade-off cho từng workflow.

## Bảo mật, audit và lineage của dữ liệu tích hợp

Integration có thể mang dữ liệu nhân sự, owner, deployment và resource qua nhiều hệ thống. Cần bảo vệ cả nội dung lẫn quyền thực hiện thay đổi.

### Service identity và least privilege

- Mỗi connector có identity riêng theo source/target và operation.
- Read-only sync không dùng credential có quyền admin nếu không cần.
- Write connector chỉ được phép cập nhật field/resource được giao.
- Token có audience, scope và TTL phù hợp.
- Secret connector được cấp từ secret manager hoặc workload identity.
- Không truyền user credential qua nhiều integration hop.
- Tách quyền đọc dữ liệu nhạy cảm khỏi quyền thay đổi ownership hoặc deployment.

### Audit và data lineage

Một thay đổi nên truy vết được:

- source system và source record/version;
- event/request ID và correlation ID;
- actor hoặc service principal;
- field/resource được thay đổi;
- giá trị trước/sau ở mức được phép ghi;
- policy/approval reference;
- target system và kết quả thực thi;
- thời điểm, retry và reconciliation outcome.

Không ghi secret hoặc dữ liệu cá nhân không cần thiết vào audit. Với identity event, có thể dùng immutable ID hoặc reference thay vì sao chép toàn bộ hồ sơ nhân sự vào mọi hệ thống.

### Không biến read model thành nơi rò rỉ dữ liệu

Portal index, search cache và analytics store có thể chứa bản sao dữ liệu owner, email, team hoặc deployment metadata. Chúng cần access control, retention và deletion propagation. Khi người dùng bị disable hoặc service chuyển owner, read model phải được cập nhật theo SLA; không để cache cũ duy trì quyền truy cập.

## Reconciliation: đưa hệ thống về trạng thái nhất quán

Reconciliation là quá trình so sánh desired state từ nguồn có thẩm quyền với actual state ở hệ thống đích, rồi xác định hành động cần thiết. Đây là lớp bảo đảm sau event-driven sync vì event có thể bị mất, target có thể thay đổi ngoài luồng hoặc connector có thể lỗi.

### Các bước reconciliation

1. Đọc snapshot authoritative cùng version và thời điểm.
2. Đọc actual state từ target hoặc API quan sát.
3. Chuẩn hóa schema và định danh để so sánh.
4. Tính diff: missing, extra, outdated, conflicting hoặc unknown.
5. Phân loại mức rủi ro và policy action.
6. Tự sửa các drift được phép và an toàn.
7. Tạo approval/remediation cho thay đổi nhạy cảm.
8. Xác minh target sau khi áp dụng.
9. Ghi audit và cập nhật sync status.

Ví dụ với group membership: desired state nói user không còn thuộc `payments-admin`; actual state của cloud IAM vẫn có role admin. Reconciliation phát hiện extra entitlement và thực hiện revoke theo policy hoặc tạo urgent action nếu target cần approval. Với deployment, desired digest là `sha256:abc...` nhưng cluster đang chạy `sha256:def...`; controller xác định đây là drift hoặc rollout chưa hoàn tất và báo đúng trạng thái.

### Không tự động sửa mọi drift

Một số drift cần được sửa tự động, ví dụ xóa group membership không còn hợp lệ. Một số drift cần human review, ví dụ owner field thay đổi do service split chưa được phê duyệt. Một số drift chỉ là trạng thái quan sát tạm thời trong rollout. Reconciliation cần hiểu domain semantics và policy, không chỉ so sánh JSON rồi overwrite.

### Sync state trong portal

Portal có thể hiển thị:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `IN_SYNC` | Target khớp desired state trong lần đối soát gần nhất |
| `SYNCING` | Đang áp dụng hoặc xác minh thay đổi |
| `STALE` | Dữ liệu vượt freshness threshold |
| `DRIFTED` | Actual state khác desired state |
| `PARTIAL` | Một số target/field đã cập nhật, một số chưa |
| `FAILED` | Đồng bộ thất bại và cần xử lý |
| `UNKNOWN` | Không đủ thông tin để xác định trạng thái |

Không nên hiển thị `IN_SYNC` nếu chỉ event handler trả success mà chưa kiểm tra target. Với operation bất đồng bộ, cần phân biệt accepted, applied và verified.

## Ví dụ end-to-end: identity, service catalog và deployment

Team `payments-platform` tiếp nhận developer mới và phát hành một phiên bản mới của `ledger-api`.

1. **Identity source:** HRIS ghi nhận person ID, team, manager và effective start date.
2. **Authentication:** IdP tạo/activate identity; directory đồng bộ group `payments-platform`.
3. **Entitlement:** IAM policy tính quyền repository, development workspace và observability scope. Production deploy chưa được cấp mặc định.
4. **Catalog:** service catalog giữ `service_id=ledger-api`, owner team, lifecycle, criticality và dependency declaration.
5. **Source revision:** developer merge commit đã review; GitOps repository chứa desired deployment config và image digest.
6. **Build/release:** CI tạo artifact, lưu digest và provenance; release service ghi test evidence và trạng thái promotion.
7. **Deployment:** CD controller nhận desired revision, áp dụng vào staging rồi production sau gate/approval.
8. **Observed state:** Kubernetes API báo image digest, replica readiness và rollout condition; monitoring cung cấp health signals.
9. **Portal read model:** IDP hiển thị owner từ catalog, identity status từ IdP, desired revision từ GitOps, running digest từ cluster và health từ monitoring.
10. **Reconciliation:** connector kiểm tra group, owner và deployment state; nếu một target lệch, portal hiển thị `PARTIAL` hoặc `DRIFTED` thay vì báo hoàn tất.

Trong ví dụ này, không hệ thống nào có quyền ghi đè tất cả dữ liệu. HRIS không quyết định deployment health; Git không quyết định employment status; catalog không thể khẳng định image đang chạy chỉ từ release tag; Kubernetes không tự quyết định owner team. Mỗi nguồn chịu trách nhiệm cho dữ liệu mà nó có thẩm quyền xác nhận.

## Chỉ số đánh giá chất lượng tích hợp

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Authority coverage | Tỷ lệ field quan trọng có source và owner được khai báo | Độ rõ ràng về nguồn chuẩn |
| Freshness | Event lag và last successful sync age | Dữ liệu có đủ mới không |
| Provisioning | Target sync success rate và time to converge | Thay đổi có được áp dụng đầy đủ không |
| Reconciliation | Drift count, unresolved drift age | Sai lệch tồn tại bao lâu |
| Identity | Leaver revoke latency và stale entitlement count | Quyền có được cập nhật kịp thời không |
| Catalog | Owner coverage, unknown service/resource count | Service có owner và metadata đáng tin cậy không |
| Deployment | Desired/observed digest mismatch, rollout verification latency | Portal phản ánh đúng trạng thái runtime không |
| Reliability | Connector error rate, retry/dead-letter count | Integration có ổn định không |
| Audit | Tỷ lệ mutation có source, actor, approval và target outcome | Có thể truy vết quyết định không |
| Developer experience | Time to discover service, time to resolve sync issue | Integration có giảm thao tác thủ công không |

Metric cần có định nghĩa, mẫu số và phân loại theo source/target. Một tỷ lệ sync thành công cao nhưng dữ liệu sai do mapping lỗi vẫn là vấn đề. Cần kết hợp automated validation, reconciliation, audit sampling và phản hồi của team sử dụng.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chọn một hệ thống làm nguồn chuẩn cho mọi thứ | Sai ngữ nghĩa và ghi đè dữ liệu domain khác | Xác định authority theo field/domain |
| Dùng email làm khóa identity | Mapping hỏng khi email đổi hoặc tái sử dụng | Dùng immutable person/principal ID |
| Coi IdP là nguồn chuẩn cho employment | Trạng thái nhân sự và account state có thể lệch | Tách HRIS employment với IdP authentication |
| Cho portal tự sửa owner ngoài workflow | Catalog và ownership mất tính kiểm soát | Catalog workflow, approval và audit |
| Dùng pipeline cuối cùng làm running state | Không phát hiện rollback hoặc rollout một phần | Lấy observed state từ runtime controller |
| Chỉ dùng webhook, không reconciliation | Event mất hoặc connector lỗi khiến drift kéo dài | Event + snapshot API + reconciliation |
| Dùng last-write-wins cho mọi field | Event cũ ghi đè quyết định mới | Source version và field-level conflict rule |
| Báo sync thành công khi target mới accepted | Portal hiển thị trạng thái chưa được xác minh | Phân biệt accepted, applied và verified |
| Không hiển thị freshness | Developer tin dữ liệu cũ là trạng thái hiện tại | `last_synced_at` và stale indicator |
| Tự động sửa mọi drift | Emergency change hợp lệ bị revert hoặc dữ liệu sai bị lan | Domain-aware policy và approval |
| Không ghi lineage/audit | Khó biết ai thay đổi field và từ nguồn nào | Event ID, source version, actor và target outcome |
| Read model không nhận deletion/update | Người dùng vẫn thấy dữ liệu hoặc quyền cũ | Propagate lifecycle và reconcile cache/index |

## Checklist thiết kế system integration cho IDP

Trước khi kết nối một domain mới, platform team nên xác nhận:

- source-of-truth matrix được lập theo field, không chỉ theo hệ thống;
- authoritative owner, write path và consumer được xác định;
- person, identity, principal, service và resource dùng định danh ổn định;
- employment, authentication, group membership và entitlement được phân biệt;
- service catalog có service ID ổn định và field ownership rõ;
- desired deployment, build/release, operation, observed runtime và health state được tách;
- schema, API/event version và semantics được công bố;
- event có ID, source version, correlation ID và timestamp semantics;
- consumer idempotent, retry có giới hạn và dead-letter có owner;
- freshness SLA và behavior khi source unavailable được định nghĩa;
- conflict rule theo field, không dùng last-write-wins mặc định;
- reconciliation phát hiện và xử lý drift theo policy;
- mutation dùng service identity least privilege và audit;
- read model hiển thị freshness, sync state và nguồn dữ liệu;
- manual override có reason, owner, expiry và reconciliation path;
- dashboard theo dõi sync lag, drift, failure và unresolved conflict.

IDP tích hợp đáng tin cậy khi mỗi hệ thống có một vai trò dữ liệu rõ ràng và các bản sao có thể truy ngược về nguồn chuẩn. Xác định authority theo từng field giúp tránh ghi đè sai; phân biệt desired với observed state giúp portal phản ánh đúng deployment; event sync kết hợp reconciliation giúp hệ thống hội tụ sau lỗi. Nhờ vậy, developer có thể dựa vào danh tính, catalog và trạng thái triển khai nhất quán để tự phục vụ, còn platform team có thể kiểm soát thay đổi và điều tra sai lệch một cách minh bạch.
