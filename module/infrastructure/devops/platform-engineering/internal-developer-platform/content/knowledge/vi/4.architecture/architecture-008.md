# Xác định dữ liệu có thẩm quyền và các bản chiếu phục vụ giao diện

## 1. Bài toán: một service có nhiều sự thật ở nhiều hệ thống

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Để mang lại trải nghiệm thống nhất, IDP thường hiển thị một trang chi tiết dịch vụ với owner, repository, tài liệu, trạng thái pipeline, môi trường đang chạy, chi phí, quota và những operation gần đây.

Nhưng những thông tin này **không đến từ cùng một nơi**:

- **Directory/identity provider** biết người dùng hiện thuộc nhóm nào.
- **Service catalog hoặc Git metadata** biết service do nhóm nào sở hữu.
- **Git** lưu mã nguồn và cấu hình mong muốn.
- **CI/CD** biết lần build hoặc release nào đã chạy và kết quả ra sao.
- **IaC state/cloud management API** cung cấp địa chỉ tài nguyên quản lý và trạng thái cấp phát.
- **Kubernetes/GitOps** biết cấu hình đã áp và điều kiện Ready của workload.
- **Observability** biết mức lỗi, độ trễ và trạng thái ứng dụng tại thời điểm đo.
- **IDP operation store** biết một yêu cầu tự phục vụ đã được nhận, chạy đến bước nào và có hoàn tất không.

Nếu sao chép mọi thứ vào một bảng services rồi coi bảng ấy là **nguồn sự thật duy nhất**, nền tảng có thể báo “Ứng dụng khỏe” dù deployment lỗi, cấp quyền cho người đã rời nhóm hoặc tạo thêm database vì bản ghi catalog chưa kịp cập nhật.

Bài học của chương **Kiến trúc**, thuộc module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, tập trung vào hai khái niệm:

1. **Dữ liệu có thẩm quyền (authoritative data/source of truth):** nơi có trách nhiệm xác nhận hoặc quyết định một thông tin cụ thể theo phạm vi và thời điểm rõ ràng.
2. **Bản chiếu phục vụ giao diện (projection/read model):** dữ liệu được sao chép, chuyển đổi, tổng hợp hoặc lập chỉ mục từ một hay nhiều nguồn để portal, CLI và API đọc nhanh, dễ hiểu.

Mục tiêu không phải xây một database lớn chứa tất cả, mà là **tổ chức quyền sở hữu dữ liệu và đường đồng bộ** để developer có một trải nghiệm nhất quán trong khi mỗi hệ thống vẫn chịu trách nhiệm về sự thật thuộc miền của nó.

> **Nguyên tắc nền tảng:** “Source of truth” không phải danh hiệu áp cho toàn bộ một sản phẩm. Phải xác định **nguồn có thẩm quyền cho từng thuộc tính, thao tác, môi trường và thời điểm**. Projection dùng để đọc và khám phá; không tự động trở thành nguồn được phép ghi hoặc nguồn ra quyết định bảo mật.

## 2. Phân biệt nguồn có thẩm quyền với bản chiếu

### 2.1. Dữ liệu có thẩm quyền

Một nguồn được coi là **có thẩm quyền** cho thuộc tính khi tổ chức đã xác định:

- **Ai có quyền ghi và phê duyệt** giá trị đó?
- **Quy tắc hợp lệ** và vòng đời thay đổi là gì?
- **Cách đọc phiên bản mới nhất đáng tin** ra sao?
- **Cách audit, sửa sai và khôi phục** khi nguồn gặp sự cố?
- **Khi nhiều nơi mâu thuẫn**, quyết định cuối thuộc nơi nào?

Ví dụ: nếu service owner được quản lý bằng file metadata trong Git có code review, Git có thể là nguồn có thẩm quyền cho trường owner. Catalog importer đọc metadata từ Git rồi lập chỉ mục để tìm kiếm. Ngược lại, nếu tổ chức cho phép thay owner qua API catalog và Git chỉ nhận export, thì **catalog write API và database của nó** có thể mới là nguồn có thẩm quyền. Không thể khẳng định Git luôn thắng hoặc catalog luôn thắng mà không có quyết định kiến trúc.

### 2.2. Bản chiếu phục vụ đọc

Projection là **dạng xem được tối ưu cho một hành trình người dùng**. Có thể là:

- Search index giúp tìm service theo tên, team, domain, tag.
- Danh sách “Các service của tôi” đã ghép metadata với quyền xem.
- Trang service detail đã tổng hợp repository, docs, pipeline và environment.
- Timeline operation từ nhiều workflow steps và provider events.
- Dashboard trạng thái triển khai có link Kubernetes, GitOps và metrics.
- Báo cáo quota/cost hoặc mức độ sử dụng golden path theo nhóm.

Projection có thể ở **PostgreSQL read tables, materialized view, search engine, cache hoặc in-memory view**, tùy tải và yêu cầu. Lựa chọn công nghệ không thay đổi bản chất: projection **được xây từ những nguồn khác**, có quy tắc làm mới và chấp nhận mức độ trễ nhất định.

### 2.3. So sánh hai vai trò

| Thuộc tính | Nguồn có thẩm quyền | Projection/read model |
| --- | --- | --- |
| Mục đích | Ghi nhận/quyết định một sự thật trong miền sở hữu | Phục vụ truy vấn UX nhanh và thuận tiện |
| Người ghi | Owner được ủy quyền, API hoặc controller của miền | Importer, projector, CDC consumer, indexing job |
| Kiểu cập nhật | Tuân thủ invariant và business rules | Xử lý event, đồng bộ định kỳ, rebuild |
| Mức nhất quán | Theo hợp đồng của nguồn gốc | Có thể eventual consistent hoặc snapshot |
| Cách sửa lỗi | Thay giá trị ở nguồn đúng quy trình | Sửa pipeline hoặc rebuild từ nguồn; không sửa tay làm nguồn mới |
| Quyền truy cập | Theo security model của miền dữ liệu | Cần authorization/filtering riêng để không lộ thông tin |
| Cách sử dụng | Ra quyết định quan trọng theo ngữ cảnh | Hiển thị, tìm kiếm, tổng hợp, hỗ trợ điều tra |
| Khả năng khôi phục | Theo backup/audit và cơ chế của nguồn | Có thể xây dựng lại từ nguồn và checkpoint |

**Một projection có thể chính xác ở thời điểm cuối đồng bộ nhưng không còn mới ở hiện tại.** Vì vậy giao diện cần hiểu data freshness, version và nguồn chứng cứ, nhất là khi hiển thị trạng thái thay đổi nhanh.

## 3. Chọn nguồn có thẩm quyền theo từng loại dữ liệu

Không nên bắt đầu bằng một danh sách “database nào là master”. Hãy lập bảng theo **khái niệm và thuộc tính**, rồi xác định người chịu trách nhiệm.

| Dữ liệu hoặc thuộc tính | Nguồn có thẩm quyền thường phù hợp | Projection trong IDP | Quy tắc cần lưu ý |
| --- | --- | --- | --- |
| User active, group membership | Identity provider/directory | User/team summary cho portal | Bản sao stale không được mặc nhiên cấp quyền |
| Service ID, display name, owner, lifecycle | Metadata source được tổ chức chỉ định: Git hoặc catalog write model | Service search index, service detail | Phải có một quy trình thay owner chính thức |
| Team contact, on-call, escalation | Directory/on-call system được chỉ định | Owner card, support link | Không tự suy ra quyền cấp phát từ contact |
| Template ID, version, input schema | Template registry/versioned source | Form model, template search | Operation phải pin phiên bản đã chọn |
| Source code, repository settings | Git provider | Repo link, default branch, commit | Link/index có thể trễ so với Git |
| Build/test result | CI engine | Build badge, run summary | Phân biệt commit/artifact/release |
| Image/binary artifact | Artifact registry | Immutable artifact digest, provenance link | Không dựa duy nhất vào tag có thể thay đổi |
| IaC configuration | Versioned IaC source | Module/profile summary | Định nghĩa owner của từng nhóm resource |
| IaC state/address | IaC state backend | State/run reference, external binding | Không phơi state thô có secret |
| Cloud resource tồn tại/phase | Cloud provider management API | Database/VM summary, last observed status | Create accepted chưa có nghĩa resource Ready |
| Kubernetes actual conditions | Kubernetes API/controllers | Workload status, ready replica count | Condition phải gắn observed generation |
| GitOps desired revision/sync | Git và GitOps controller | Deployment revision và sync summary | Synced khác Healthy |
| Operation/request history | IDP operation store | Operation list, timeline, progress view | Operation success khác runtime health |
| Policy definitions/versions | Policy registry có quyền quản trị | Policy description, action help | Quyết định phải ghi policy version |
| Approval | Hệ approval được chỉ định | Pending approval badge, approver link | Không tin nhãn approved do client tự gửi |
| Quota reservation và sử dụng | Quota ledger/nguồn kiểm soát concurrency | Quota remaining display | Không dùng số liệu dashboard stale để giữ suất |
| Chi phí đã phát sinh | Billing/cost source được chỉ định | Cost dashboard theo owner/project | Dữ liệu chi phí thường đến muộn |
| Service availability/SLO | Monitoring và nguồn telemetry runtime | Health chart, incident banner | Cần cửa sổ đo và độ mới của metric |

**Không đồng nhất IaC state với trạng thái runtime hoàn toàn chính xác.** State của IaC ghi những resource mapping và kết quả lần làm việc mà nó quản lý; tài nguyên thực tế có thể bị thay đổi ngoài luồng. Khi quyết định một database có available hay không, cần xem authoritative provider status hoặc tín hiệu quan sát được thiết kế cho mục đích đó.

### 3.1. Ví dụ “owner” có hai ý nghĩa khác nhau

- **Owner service:** team có trách nhiệm về code, vận hành và chi phí, được lưu ở catalog/Git metadata.
- **Membership của một developer:** người dùng có phải thành viên team đó hay không, do identity directory xác nhận.

Hai trường có thể đều hiển thị từ catalog, nhưng **nguồn quyền là khác nhau**. Khi developer bấm “Xóa database của team”, API phải xác minh membership và policy bằng dữ liệu đủ mới, không dùng một trường team name do browser gửi và một index đã đồng bộ từ hôm qua.

### 3.2. “Authoritative” có thể thay đổi theo hành trình

Với action tạo môi trường, **operation store** có thẩm quyền về tiến độ và kết quả **lần tạo đó**. Với câu hỏi “môi trường hiện khỏe không?”, nguồn thẩm quyền là hệ thống quan sát runtime/cluster. Với câu hỏi “môi trường nên chạy image nào?”, nguồn thẩm quyền có thể là Git desired configuration. Cả ba có thể trả trạng thái khác nhau mà **không mâu thuẫn**, vì chúng trả lời **ba câu hỏi khác nhau**.

## 4. Bản đồ ownership ở cấp trường dữ liệu

Nhiều IDP gặp lỗi khi gán owner theo entity quá rộng. Chẳng hạn một bảng services có thể chứa ownerTeam, repositoryUrl, lastBuildStatus, activeEnvironment và runtimeHealth. Nếu toàn bộ bảng được coi là “do catalog sở hữu”, khó phân biệt giá trị nào nhập thủ công, giá trị nào sync và giá trị nào chỉ là kết quả quan sát.

Hãy ghi metadata ở **cấp field/field group**:

| Field trong trang service | Nguồn | Người ghi vào nguồn | SLA/freshness mục tiêu | Phương thức cập nhật projection |
| --- | --- | --- | --- | --- |
| serviceId, name | Catalog metadata source | Service owner qua quy trình duyệt | Khi onboarding/rename | Git event/import |
| ownerTeam | Catalog metadata source | Team có quyền chuyển ownership | Khi ownership đổi | Event hoặc rescan |
| verifiedTeamMembership | Identity directory | IAM/group admins | Đủ mới cho AuthZ nhạy cảm | API lookup hoặc cache TTL nghiêm |
| repositoryUrl | Catalog source/Git | Repo owner/importer | Sau tạo repo hoặc di chuyển | Git event + reconcile |
| latestBuildStatus | CI | Pipeline | Sau run hoàn tất | Webhook/poll CI |
| deployedArtifactDigest | CD/Git desired config | Release workflow | Theo release revision | Git/CD event |
| observedImageDigest | Kubernetes | Controller/observer | Theo giám sát | Watch/poll, timestamp |
| databaseAvailable | Provider database API | Provider | Trong thời hạn read model công bố | Poll/event |
| currentErrorRate | Monitoring | Telemetry pipeline | Theo cửa sổ đo | Metrics query/rollup |
| operationStatus | IDP operation store | Workflow | Gần thời gian thực cho UX | DB read/event projection |

Thêm **field ownership registry** vào kiến trúc hoặc tài liệu có thể giúp xác định ai sửa, ai duyệt migration, ai xử lý khi chỉ số lệch và cách kiểm thử contract.

### Nguyên tắc “một người ghi có thẩm quyền”

Với một trường có thể sửa, phải chọn một đường ghi chính. Nếu team sửa owner ở catalog UI và cũng có bot ghi owner từ Git mà không có chiều đồng bộ rõ, hai nơi có thể **ghi đè qua lại**. Có thể có nhiều client, nhưng chúng cần đi qua **cùng API/nguồn thẩm quyền hoặc cùng quy trình thay đổi được phân xử**.

## 5. Kiến trúc tổng quan: đường ghi, đường đọc và projection

Một IDP có thể tách **write model** và **read model** về mặt logic. Cách làm này gần với **CQRS (Command Query Responsibility Segregation)**, nhưng không bắt buộc triển khai thành hai database hay hai service riêng.

~~~mermaid
flowchart TB
    Dev["Developer / Portal / CLI"] --> Command["Self-service command API"]
    Dev --> Read["Catalog / dashboard query API"]
    Command --> Auth["AuthN, AuthZ, policy"]
    Auth --> Ops["IDP operation + desired state"]
    Ops --> Outbox["Durable outbox / event"]
    Outbox --> WF["Workflow / provider adapters"]
    WF --> Git["Git / CI / CD / IaC"]
    WF --> Cloud["Cloud / Kubernetes"]
    Git --> Events["Events, CDC, webhooks, polling"]
    Cloud --> Events
    Ops --> Events
    IdP["Identity directory"] --> Events
    Metadata["Catalog metadata source"] --> Events
    Events --> Projector["Projectors + schema mapping + dedup"]
    Projector --> ReadStore["Read tables / search index / cache"]
    ReadStore --> Read
    Read --> Dev
    Observability["Runtime telemetry"] --> Read
    Read -. "Fresh read for sensitive operation" .-> Auth
~~~

Sơ đồ thể hiện ba điều:

1. **Command path** đi qua xác thực, policy và **nguồn ghi có thẩm quyền**, không ghi trực tiếp vào search index như thể index là database nghiệp vụ.
2. **Projection pipeline** đọc sự kiện/nguồn bên ngoài rồi xây một hoặc nhiều read models.
3. **Query path** dùng read model để phản hồi nhanh; khi quyết định có rủi ro, backend có thể đọc lại nguồn thẩm quyền hoặc dùng reservation/transaction được thiết kế phù hợp.

Mũi tên từ query API đến observability minh họa lựa chọn **kết hợp read model với truy vấn live**. Không phải mọi thông tin phải được index trước; dữ liệu thay đổi nhanh hoặc có rủi ro stale cao có thể được lấy theo demand, với timeout và degraded UX rõ.

### 5.1. Tách đường đọc không có nghĩa eventual consistency cho mọi thứ

IDP có thể dùng strong consistency cho **operation creation**, **quota reservation**, **idempotency** và cập nhật owner nhạy cảm trong nguồn ghi. Projection cho trang tìm kiếm có thể chấp nhận eventual consistency. Việc chọn mức nhất quán tùy **use case và invariant**, không chỉ tùy công nghệ.

## 6. Thiết kế các bản chiếu theo hành trình người dùng

Một mô hình đọc tốt xuất phát từ những câu hỏi cụ thể của developer, không chỉ sao chép nguyên entity có thẩm quyền.

### 6.1. Search index: tìm service nhanh

Một bản chiếu tìm kiếm có thể gồm service ID, display name, aliases, owner, domain, tags, lifecycle, repository link và docs link. Các trường được chuẩn hóa để hỗ trợ full-text search, filter, autocomplete và faceting.

**Không cần** đưa access token, cloud database connection string, Terraform state hoặc toàn bộ logs vào search index. Dữ liệu tìm kiếm có thể được người dùng xem nhiều hơn so với database nguồn, nên phân loại dữ liệu cẩn thận.

### 6.2. Service detail: tổng hợp dữ liệu từ nhiều nguồn

Trang chi tiết có thể hiển thị:

| Khối UI | Nguồn gốc | Cách trình bày khi chưa có dữ liệu |
| --- | --- | --- |
| Tên, mô tả, owner | Catalog metadata source | Không tìm thấy metadata, hiển thị link khắc phục |
| Repository, docs, runbook | Git/catalog | Link không xác minh hoặc cần đồng bộ |
| Latest build | CI | Chưa có build / chưa đồng bộ / CI không khả dụng |
| Staging deployment | GitOps/Kubernetes | Đang áp revision / lỗi / chưa quan sát |
| Database resources | Cloud inventory/IaC bindings | Pending, Ready, Unknown hoặc not managed |
| SLO và error rate | Observability | Dữ liệu đã quá hạn, không khẳng định Healthy |
| Recent self-service actions | IDP operation store | Không có operation hoặc không có quyền xem |

Đặc biệt, **Unknown không giống False**. Khi Kubernetes/CI đang không truy cập được, không nên biến trạng thái không biết thành “ứng dụng down” hay “không có deployment”.

### 6.3. “My services”: projection có yếu tố danh tính

Danh sách “Dịch vụ của tôi” có thể dùng ownerTeam từ catalog, team membership từ directory và ACL của service. Nhưng cần phân biệt:

- **Danh sách gợi ý cho UX:** có thể dùng projection/cached membership với freshness được công bố.
- **Quyền xem metadata nhạy cảm và thực hiện action:** phải được backend kiểm tra theo policy và dữ liệu quyền phù hợp, không lấy việc có tên trên danh sách làm quyết định.
- **Trạng thái tài khoản vừa bị thu hồi:** cơ chế authorization phải có chiến lược invalidation/TTL hoặc truy vấn authority, không dựa vào read index cũ.

### 6.4. Operation timeline: bản chiếu theo sự kiện

Một action có thể kích hoạt tạo repository, IaC apply, GitOps sync, smoke test và đăng ký catalog. Developer không cần thấy hàng nghìn log lines, nhưng cần một **timeline dễ hiểu**, ví dụ:

- 10:00: API nhận yêu cầu.
- 10:00: Policy permit và quota được giữ.
- 10:01: Git repository sẵn sàng.
- 10:02: Database vẫn provisioning.
- 10:04: Database available.
- 10:06: GitOps đã áp revision.
- 10:07: Smoke test pass.
- 10:07: Operation hoàn tất.

**Operation store** có thẩm quyền về lịch sử workflow. UI projection có thể sắp xếp steps và ghép links; không nên tự kết luận “thành công” chỉ vì có sự kiện cuối đến từ provider.

## 7. Mô hình dữ liệu cho nguồn và projection

Thiết kế hai schema khác nhau sẽ làm rõ trách nhiệm.

### 7.1. Bản ghi metadata có thẩm quyền

Ví dụ một entity logic có chủ sở hữu được xác định tại metadata source:

~~~yaml
# Metadata service minh họa; không phải schema bắt buộc.
apiVersion: idp.example.internal/v1
kind: Service
metadata:
  id: payments/billing-api
  revision: metadata-42
spec:
  name: billing-api
  ownerTeam: payments
  system: payment-platform
  lifecycle: production
  repository: https://git.example.internal/payments/billing-api
  documentation: https://docs.example.internal/payments/billing-api
~~~

Tổ chức cần quy định **ai có quyền sửa field** và cập nhật revision nào. Nếu Git là nơi quản lý metadata, revision có thể là commit SHA hoặc version được ánh xạ; không cần bịa ra một transaction xuyên Git/catalog.

### 7.2. Bản chiếu service detail có nguồn gốc từng trường

~~~json
{
  "serviceId": "payments/billing-api",
  "projectionSchemaVersion": 3,
  "indexedAt": "2026-12-01T03:10:00Z",
  "metadata": {
    "name": "billing-api",
    "ownerTeam": "payments",
    "lifecycle": "production",
    "source": "catalog-metadata",
    "sourceRevision": "metadata-42",
    "observedAt": "2026-12-01T03:08:00Z"
  },
  "build": {
    "status": "PASSED",
    "commitSha": "commit-a1b2",
    "source": "ci",
    "sourceRunId": "build-603",
    "observedAt": "2026-12-01T03:09:00Z"
  },
  "deployment": {
    "desiredRevision": "git-c914",
    "observedRevision": "git-c913",
    "phase": "RECONCILING",
    "source": "gitops",
    "observedAt": "2026-12-01T03:09:40Z"
  },
  "runtimeHealth": {
    "phase": "UNKNOWN",
    "source": "monitoring",
    "observedAt": null,
    "reason": "NO_RECENT_DATA"
  }
}
~~~

Đây là schema **minh họa**. Những trường giúp diễn giải data freshness gồm:

- **source:** dữ liệu xuất phát từ đâu, không chỉ được đọc qua API nào.
- **sourceRevision:** bản ghi nguồn ở version nào.
- **observedAt:** nguồn hoặc observer kiểm tra trạng thái tại thời điểm nào.
- **indexedAt:** projection được cập nhật/ghi nhận tại thời điểm nào.
- **projectionSchemaVersion:** bản dựng read model theo schema nào.
- **phase/condition:** trạng thái đã chuẩn hóa, phân biệt Unknown với Ready/Failed.

Lưu ý: **indexedAt mới không bảo đảm observedAt mới**. Một projector vừa xử lý lại event cũ vẫn có thể ghi indexedAt hiện tại. UI cần dùng thời điểm dữ liệu thật sự được quan sát và version nguồn khi hiển thị độ mới.

### 7.3. Schema đơn giản cho provenance theo field

Có thể tách provenance khỏi nội dung bằng một cấu trúc như:

~~~sql
-- DDL minh họa cho metadata lineage; không phải schema production hoàn chỉnh.
CREATE TABLE projection_field_lineage (
    service_id            TEXT NOT NULL,
    field_path            TEXT NOT NULL,
    source_system         TEXT NOT NULL,
    source_entity_id      TEXT NOT NULL,
    source_revision       TEXT,
    source_observed_at    TIMESTAMP,
    projected_at          TIMESTAMP NOT NULL,
    projector_version     TEXT NOT NULL,
    PRIMARY KEY (service_id, field_path)
);
~~~

Không nhất thiết mỗi field cần một dòng SQL riêng. Với hệ nhỏ có thể lưu provenance theo nhóm (metadata, build, deployment, health), miễn vẫn có khả năng truy vết thông tin nào được xem là authoritative.

## 8. Các cơ chế tạo projection: event, CDC, polling và snapshot

### 8.1. Event và webhook

Nguồn phát sự kiện khi metadata đổi, CI run kết thúc, deployment chuyển phase hoặc operation thay đổi. Projector tiêu thụ event và cập nhật read model.

**Ưu điểm:** độ trễ cập nhật thấp, giảm polling. **Rủi ro:** event trùng, đến muộn, không đúng thứ tự hoặc mất qua sự cố tích hợp. Vì vậy event thường là **tín hiệu cần đồng bộ**, không phải lúc nào cũng là bằng chứng cuối đủ để ghi state.

### 8.2. Change Data Capture (CDC)

CDC đọc thay đổi đã commit từ log database của nguồn, sau đó chuyển thành event/read model. Hữu ích khi cần đưa dữ liệu từ write store tới search index và khi nguồn hỗ trợ cơ chế này.

**Lưu ý:** CDC không thay authorization và schema contract. Không nên để consumer của IDP đọc một database nội bộ tùy ý mà bỏ qua owner, chính sách bảo vệ dữ liệu và khả năng tương thích schema.

### 8.3. Transactional outbox

Khi IDP ghi một operation và muốn phát event cho projector, có điểm rơi: database đã commit nhưng message chưa được gửi. Một giải pháp là **ghi operation và outbox event trong cùng transaction**, rồi dispatcher gửi event.

- Đảm bảo operation không bị “mất tín hiệu phát event” khi API crash ở giữa.
- Không tự bảo đảm event chỉ được tiêu thụ một lần.
- Projector phải deduplicate và chịu được retry.

### 8.4. Polling/periodic sync

Với provider chỉ có read API hoặc webhook không đủ tin cậy, sync job có thể quét thay đổi theo timestamp/cursor hoặc đồng bộ snapshot định kỳ. Cần:

- Rate limit và retry/backoff theo provider.
- Phân trang, incremental cursor/checkpoint.
- Kiểm soát quyền và lượng dữ liệu đọc.
- Xử lý resource đã bị xóa.
- Quy định thời gian đồng bộ tối đa.

### 8.5. Full snapshot và rebuild

Search index có thể hỏng hoặc schema projection thay đổi. Cần khả năng **rebuild read model từ nguồn có thẩm quyền** và đối soát với dữ liệu hiện có, thay vì coi index là bản sao duy nhất.

| Cơ chế | Khi dùng | Lưu ý |
| --- | --- | --- |
| Domain event/webhook | Metadata/operation đổi liên tục | Dedup, ordering, missing events |
| CDC | Sao chép thay đổi write model | Schema evolution, privacy, retention |
| Polling | Provider không có event đáng tin | Freshness và API quota |
| Reconciliation scan | Sửa sai lệch read model so với authority | Phát hiện orphan, missing, stale records |
| Full snapshot rebuild | Migration hoặc sự cố index | Tài nguyên xử lý, version/cutover và atomic alias swap |

Thực tế thường dùng **event cho cập nhật nhanh + định kỳ reconcile/snapshot để sửa mất event**.

## 9. Xử lý event trùng, đến muộn và không đúng thứ tự

Trong hệ phân tán, không nên giả định “event đến cuối luôn là mới nhất”. Giả sử CI có run 100 (FAILED) và run 101 (PASSED). Webhook 101 tới trước webhook 100. Nếu projector dùng last-write-wins theo thời điểm **nhận** event, trang service có thể hiển thị FAILED dù run mới hơn đã pass.

Cần xác định rõ:

1. **Aggregate key:** event thuộc service, environment, pipeline hay operation nào?
2. **Version/sequence:** nguồn có run number, revision, commit, updatedAt hoặc event sequence không?
3. **Điều kiện cập nhật:** chỉ nhận bản ghi nguồn mới hơn hoặc cùng version với dữ liệu bổ sung hợp lệ.
4. **Duplicate detection:** event ID hoặc tổ hợp source+entity+revision/sequence.
5. **Out-of-order handling:** đệm sự kiện, so sánh version hoặc truy vấn lại nguồn để xác minh.
6. **Deletion semantics:** tombstone và version xóa để event cũ không tạo lại entity đã xóa.
7. **Recovery:** khi có gap/uncertainty, chạy resync theo authoritative API.

~~~mermaid
sequenceDiagram
    participant Source as CI / Git / Provider
    participant Bus as Event bus / webhook
    participant Projector as Projection worker
    participant Index as Read model
    participant Read as IDP query API

    Source->>Bus: Event run 101 PASSED
    Bus->>Projector: run 101
    Projector->>Index: Upsert if source version newer
    Source->>Bus: Delayed event run 100 FAILED
    Bus->>Projector: run 100
    Projector->>Index: Reject older version
    Read->>Index: Query latest build
    Index-->>Read: run 101 PASSED + observedAt
~~~

**Một chi tiết:** run number mới hơn chưa luôn tương đương “đang deploy production”. Pipeline build mới và release đang chạy có thể thuộc hai dòng trạng thái khác nhau. Không gom mọi event vào một trường latestStatus; nên giữ các khóa **service + branch/commit + pipeline kind** và khi cần **environment + deployment revision**.

## 10. Nhất quán và độ mới: chọn theo rủi ro của hành động

Không phải UI nào cũng cần đọc live mọi trường. Tuy nhiên, có những quyết định không an toàn nếu dựa trên dữ liệu stale.

### 10.1. Các mức nhất quán thường gặp

- **Strong/read-after-write trong cùng write model:** thích hợp với ghi operation, giữ quota, đổi ownership theo transaction hoặc cập nhật idempotency.
- **Eventual consistency:** phù hợp với search index, danh sách service, thống kê onboarding và một số dashboard.
- **Bounded staleness:** hệ thống cam kết hoặc giám sát bản sao không được cũ vượt ngưỡng quy định.
- **Snapshot consistency theo version/cut:** một trang/báo cáo lấy dữ liệu ở cùng revision hoặc watermark, tránh trộn các phiên bản không tương thích.
- **Live read with timeout:** đọc provider/authority khi người dùng cần trạng thái mới, nhưng phải có fallback và hiển thị Unknown khi không thể xác minh.

Chọn mức này theo **consequence of stale data** chứ không dựa vào mong muốn tất cả màn hình đều “real-time”.

### 10.2. Ma trận chọn nguồn đọc cho từng hành động

| Hành động | Có thể dùng projection? | Cần thêm kiểm tra nào? |
| --- | --- | --- |
| Tìm service theo tên/tag | Có | Filter quyền đọc, freshness indicator khi cần |
| Xem tài liệu và runbook | Có | Links theo policy, có thể stale |
| Xem latest build | Có | Run/commit version và observedAt |
| Xem deployment health | Có nếu độ mới đủ | Nếu stale, hiển thị Unknown hoặc live fetch có timeout |
| Tạo database staging | Không chỉ dựa vào catalog | AuthZ, quota reservation nguyên tử, provider/resource lookup |
| Đổi owner team | Không ghi vào index | Đi qua authoritative write API, version/approval |
| Xóa môi trường production | Không dùng projection làm bằng chứng duy nhất | Xác minh quyền, retention, external resource IDs và trạng thái hiện hành |
| Duyệt thay đổi nhạy cảm | Không dựa vào cached membership quá hạn | Recheck identity/approval/policy theo quy tắc |
| Tính chi phí tham khảo | Có | Đánh dấu chu kỳ billing và độ trễ |
| Truy vết operation vừa tạo | Read từ operation source hoặc read-your-writes | Không để trang 404 do projector chưa chạy |

### 10.3. Read-your-writes cho trải nghiệm self-service

Một lỗi UX thường gặp: developer POST tạo service, API trả **202 Accepted**, sau đó portal chuyển ngay sang trang tìm kiếm nhưng service chưa xuất hiện vì search projector đang chậm. Người dùng dễ nghĩ action không hoạt động rồi nhấn “Tạo” lần nữa.

Giải pháp:

1. API trả **operation ID** và status URL ngay sau khi ghi operation.
2. Portal chuyển sang **trang operation authoritative**, không phụ thuộc search index phải cập nhật tức thì.
3. Hiển thị metadata tạm theo operation cùng trạng thái “Đang đăng ký catalog”.
4. Khi catalog có entity đúng ID/revision, portal chuyển liên kết sang service detail.
5. Nếu đồng bộ lỗi, giữ operation và tiến độ; không tự tạo resource mới để “khắc phục”.

**Read-your-writes** có thể được cung cấp bằng cách đọc trực tiếp write store, optimistic UI được đánh dấu pending hoặc một consistency token, nhưng phải phân biệt **dữ liệu đã ghi** với **resource đã Ready**.

## 11. Source revision, watermark và staleness indicator

### 11.1. Một timestamp đơn lẻ là chưa đủ

Có ít nhất ba mốc thời gian:

- **Source updatedAt/observedAt:** thời điểm nguồn thay đổi hoặc xác nhận điều kiện thực tế.
- **Event receivedAt:** thời điểm projector nhận tín hiệu.
- **Projection indexedAt:** thời điểm read model được ghi hoặc build.

Nếu một event cũ được replay hôm nay, indexedAt có thể rất mới nhưng trạng thái vẫn lỗi thời. Cần **version/revision và last observed time** của nguồn.

### 11.2. Watermark cho pipeline

Mỗi source partition hoặc aggregate có thể có **watermark**: sequence, commit offset hoặc cursor cuối đã xử lý thành công. Với sự kiện có thứ tự theo khóa, projector có thể đảm bảo không cập nhật lùi.

Ví dụ bảng trạng thái projector:

~~~json
{
  "projection": "service-search-v3",
  "source": "catalog-metadata",
  "partition": "payments",
  "lastAppliedRevision": "metadata-42",
  "lastSuccessfulSyncAt": "2026-12-01T03:10:00Z",
  "hasDetectedGap": false,
  "projectionSchemaVersion": 3
}
~~~

Nếu provider không hỗ trợ sequence có nghĩa hoặc clock của các nguồn không đồng bộ, không so timestamp giữa hai hệ một cách mù quáng. Có thể dùng **etag/version của chính nguồn**, hoặc full refresh rồi thay snapshot với phiên bản do IDP tạo.

### 11.3. Trình bày trạng thái stale cho người dùng

Một UI có ích nên phân biệt:

- **Ready:** dữ liệu đã xác minh đủ mới theo tiêu chí và đúng revision.
- **Reconciling:** desired và observed revision chưa khớp hoặc provisioning vẫn chạy.
- **Degraded:** nguồn xác nhận lỗi/suy giảm.
- **Stale:** có bản ghi nhưng vượt thời gian làm mới kỳ vọng.
- **Unknown:** không có bằng chứng gần đây hoặc nguồn không truy vấn được.
- **Not configured:** service chưa được khai báo có resource tương ứng.

Ví dụ:

| Hiển thị | Ý nghĩa trung thực |
| --- | --- |
| “Deployment Ready, cập nhật 20 giây trước” | Có bằng chứng gần đây theo health source |
| “Đang áp revision 72 (đã quan sát revision 71)” | Chưa hội tụ |
| “Trạng thái chưa xác minh — dữ liệu cuối cách đây 15 phút” | Không đủ thông tin hiện tại |
| “Không có môi trường production được khai báo” | Thiếu desired resource, không phải runtime down |
| “Operation đã hoàn tất 10:00; runtime hiện Degraded” | Lịch sử yêu cầu khác sức khỏe hiện tại |

Các ngưỡng thời gian chỉ nên công bố khi đã đo và có khả năng vận hành thực tế.

## 12. Nguồn sự thật mâu thuẫn: xác định loại tranh chấp trước khi giải quyết

Có những mâu thuẫn thật và có những dữ liệu nhìn khác nhau vì trả lời câu hỏi khác nhau.

### 12.1. Mâu thuẫn do nhiều nơi cùng ghi

Ví dụ ownerTeam ở Git là payments còn catalog UI vừa sửa thành finance. Nếu cả hai được phép ghi nhưng không có quyền ưu tiên, sync job sẽ ghi đè qua lại.

**Giải pháp:** xác định authoritative write path, version/expectedRevision và migration để đưa mọi thao tác đổi owner qua đường ghi được duyệt.

### 12.2. Khác biệt do projection trễ

Git metadata đã đổi owner sang finance, nhưng search index còn payments. Đây là **replication lag**, không phải hai nguồn authority ngang hàng.

**Giải pháp:** projector cập nhật theo revision, hiển thị freshness, cảnh báo nếu lag vượt ngưỡng, và không dùng index stale làm quyết định quyền.

### 12.3. Desired state khác observed state

GitOps desired image là version mới, nhưng Kubernetes workload đang chạy version cũ. Đây là **reconciliation đang diễn ra** hoặc lỗi hội tụ, không phải một mâu thuẫn metadata cần “chọn bản ghi thắng”.

**Giải pháp:** hiển thị cả desired revision và observed revision, conditions và nguyên nhân; không sửa trang catalog để che giấu drift.

### 12.4. Operation history khác runtime health

Operation tạo service đã thành công hôm qua; hôm nay service có error rate cao. Hai bản ghi đều có thể đúng vì **thời gian và khái niệm khác nhau**.

**Giải pháp:** tách trang lịch sử operation và widget trạng thái runtime, đồng thời nối chúng bằng deployment/resource references.

### 12.5. Cách ưu tiên khi có tranh chấp thật

Một chính sách phân xử nên ghi:

1. **Field owner** và authoritative write API.
2. **Expected revision** hoặc compare-and-swap để chống ghi đè khi dữ liệu đã đổi.
3. **Quy tắc hòa giải** nếu nhiều nguồn bắt buộc đóng góp (ví dụ chi phí từ nhiều account): đó là phép tổng hợp, không phải ghi đè.
4. **Lịch sử thay đổi**, actor, reason, timestamp và approval.
5. **Quy trình sửa dữ liệu nguồn**, rồi rebuild projection; không chữa triệu chứng bằng update tay trên index.

Không nên sử dụng “bản ghi nào cập nhật gần đây nhất thì thắng” nếu timestamps đến từ đồng hồ khác nhau hoặc bản ghi mới hơn không có thẩm quyền.

## 13. Bảo mật dữ liệu đọc: projection không làm mất ranh giới phân quyền

Projection thường tổng hợp nhiều nguồn. Một bản ghi có thể chứa trường công khai nội bộ, trường chỉ dành cho team owner và trường nhạy cảm chỉ dành cho platform on-call.

### 13.1. Read authorization phải được thực thi ở query API

- Xác minh caller khi truy vấn read API, không chỉ lúc render portal.
- Áp **row-level/field-level filtering** theo team, role, environment và classification.
- Cẩn trọng với search snippets, autocomplete, facet counts, exports và logs vì có thể rò rỉ dữ liệu ngay cả khi trang chi tiết bị chặn.
- Không lấy việc user có tên trong cached team projection làm bằng chứng duy nhất để mở resource nhạy cảm.
- Không cho browser nhận toàn bộ projection rồi chỉ ẩn các field không được phép bằng JavaScript.

Ví dụ một người có thể được xem tên service, mô tả và tài liệu công khai nội bộ, nhưng không được xem database external IDs, policy enforcement chi tiết hoặc đường dẫn console admin.

### 13.2. Tránh gộp bí mật vào index

**Không lưu** trong catalog/search projection những dữ liệu như:

- Access token, API key, kubeconfig, private key.
- Database password hoặc connection string chứa credentials.
- Terraform state thô có thể chứa sensitive values.
- Nội dung logs có dữ liệu khách hàng hoặc secrets.
- Toàn bộ HR/user directory fields nếu không cần để tìm service.

Thay vào đó dùng **reference** đến secret manager, provider console hoặc logs với phân quyền của hệ đích. URL cũng có thể nhạy cảm nếu chứa signed token hoặc query string truy cập tạm thời.

### 13.3. Xóa và quyền bị thu hồi

Giả sử một developer rời team payments. Identity directory đã xóa membership, nhưng projection “my services” vẫn còn cache đến ngày hôm sau.

- UI có thể vẫn hiển thị một danh sách cũ nếu thiết kế chấp nhận stale; cần làm rõ khả năng này.
- API hành động phải **từ chối** nếu người đó không còn quyền theo nguồn auth phù hợp.
- Các signed links/tokens đã phát cần có expiry và cơ chế revocation khi yêu cầu.
- Khi entity bị xóa, projector phải xử lý tombstone, deindex và retention để không còn hiển thị dữ liệu không được phép.

Độ trễ của projection không thể được dùng như một ngoại lệ để bỏ qua authorization.

## 14. Một luồng end-to-end: từ tạo service đến hiển thị trên portal

### 14.1. Bối cảnh

Developer thuộc team **payments** tạo service **billing-api** trên staging. Golden path chuẩn bị repository, CI pipeline, PostgreSQL và Kubernetes deployment. Trong lúc workflow hoạt động, portal cần hiển thị tiến độ đáng tin, còn service catalog sẽ lập chỉ mục dần để phục vụ tìm kiếm.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as IDP Command API
    participant Operation as Authoritative operation store
    participant WF as Workflow / adapters
    participant Git as Git metadata source
    participant CI as CI / CD
    participant Cloud as Cloud / Kubernetes
    participant Events as Event / CDC / polling
    participant Projector as Projector
    participant Read as Service read model
    participant Query as IDP Query API

    Dev->>API: Create billing-api staging
    API->>Operation: Persist operation + desired inputs
    API-->>Dev: 202 + operationId
    Operation-->>WF: Durable trigger
    WF->>Git: Create repo and service metadata
    Git-->>WF: Repo ID + metadata revision
    WF->>CI: Build and deploy
    CI-->>WF: Build / release run ID
    WF->>Cloud: Ensure DB and workload
    Cloud-->>WF: External IDs + conditions
    WF->>Operation: Update steps and completion evidence
    Git-->>Events: Metadata changed
    CI-->>Events: Build status event
    Cloud-->>Events: Resource status / observed data
    Events->>Projector: Consume, deduplicate, verify versions
    Projector->>Read: Upsert service detail and search
    Dev->>Query: Search billing-api
    Query->>Read: Read projection with ACL filtering
    Read-->>Query: Metadata + provenance + freshness
    Query-->>Dev: Search/detail result
    Dev->>API: GET /operations/{id}
    API->>Operation: Read authoritative operation
    Operation-->>API: Progress / result
    API-->>Dev: Operation status
~~~

**Quan trọng:** developer có thể tra cứu operation **ngay cả khi** entity chưa xuất hiện ở search index. Nếu query model chậm, portal nên hiển thị “đang đăng ký catalog” thay vì báo “dịch vụ không tồn tại”.

### 14.2. Tình huống cập nhật không đồng thời

| Thời điểm minh họa | Sự kiện | Nguồn sự thật | Portal nên hiển thị |
| --- | --- | --- | --- |
| T+0 | API nhận yêu cầu | Operation store | Operation PENDING |
| T+10 giây | Repo được tạo | Git | Repo ready, catalog có thể chưa index |
| T+30 giây | Database đang provisioning | Cloud API | Resource PROVISIONING |
| T+1 phút | CI build pass | CI | Build result theo commit |
| T+3 phút | Database available | Cloud API | DB Ready theo observedAt |
| T+4 phút | Deployment chưa Ready | Kubernetes/GitOps | Reconciling/Degraded tùy condition |
| T+5 phút | Workload Ready, smoke test pass | Observer + operation | Operation SUCCEEDED |
| T+5 phút 20 giây | Search index cập nhật service | Catalog projection | Service xuất hiện trên search |

Các thời gian trên chỉ minh họa, không phải SLA thực. Hãy thấy rằng **operation thành công và search visibility không nhất thiết xảy ra cùng lúc**. Nếu yêu cầu sản phẩm bắt buộc search visibility trước khi kết thúc, cần đưa điều kiện ấy vào completion contract và theo dõi riêng.

## 15. Khi projection sai: rebuild, reconciliation và disaster recovery

Một search index hoặc materialized view có thể sai do bug mapping, event thất lạc, consumer outage, migration schema hoặc dữ liệu nguồn bị sửa.

### 15.1. Tách sửa nguồn khỏi sửa projection

Nếu ownerTeam sai **ngay tại nguồn authoritative**, cần sửa nguồn theo quyền/approval rồi phát sự kiện. Nếu nguồn đúng nhưng index sai, cần sửa projector hoặc rebuild. **Không chỉnh tay index** rồi coi vấn đề đã xong; lần đồng bộ sau có thể ghi đè hoặc làm sai dữ liệu khác.

### 15.2. Quy trình rebuild an toàn

1. Xác định **nguồn và schema version** cho projection cần rebuild.
2. Chụp snapshot/cursor theo quyền hợp lệ và ghi watermark.
3. Tạo **index/table phiên bản mới** bên cạnh bản đang phục vụ nếu quy mô cho phép.
4. Backfill dữ liệu từ nguồn, theo thứ tự/partition được kiểm soát.
5. Áp những delta/event phát sinh sau snapshot bằng checkpoint phù hợp.
6. Kiểm tra row/entity counts, sample field mapping, ACL, tombstone và freshness.
7. Chuyển traffic/query sang read model mới bằng alias/routing hoặc migration có rollback.
8. Theo dõi lỗi/lag, giữ khả năng quay lại và dọn bản cũ theo retention.

Không nên dừng toàn bộ portal chỉ vì cần rebuild một widget không quan trọng nếu có thể phục vụ dữ liệu còn an toàn hoặc thể hiện trạng thái tạm suy giảm.

### 15.3. Reconciliation phát hiện missing và orphan

Event-driven sync có thể bỏ lỡ thao tác xóa. Một periodic reconciliation có thể so sánh:

- Service tồn tại ở authority nhưng thiếu trong index: **missing projection**.
- Entity còn trong index nhưng đã bị xóa ở source: **stale/orphan projection**.
- Owner/version khác nhau: **mismatch** cần truy nguồn.
- Links trỏ tới repo/resource đã bị thu hồi: **dangling reference** cần phân loại.

Cần cẩn trọng: source lookup trả lỗi 503 không có nghĩa entity đã bị xóa. Không được deindex hàng loạt chỉ vì provider tạm không truy cập được; cần phân biệt **not found có thẩm quyền** với **unknown do lỗi truy vấn**.

## 16. Đo lường tính đúng và độ mới của read model

Độ tin cậy của projection phải được đo như một năng lực sản phẩm. Một index trả query nhanh nhưng thông tin stale lâu dài cũng làm developer mất niềm tin.

| Chỉ số | Cách hiểu | Hướng xử lý khi xấu |
| --- | --- | --- |
| Source-to-projection lag | Khoảng thời gian từ source update đến read model áp version đó | Kiểm tra queue/projector và nguồn events |
| Oldest unapplied event age | Event cũ nhất đang chờ xử lý | Cảnh báo backlog hoặc partition bị kẹt |
| Projection freshness | Thời gian từ last verified source observation đến hiện tại | Cảnh báo stale, làm mới source |
| Read query latency | p50/p95/p99 query time | Index/caching/query tuning |
| Projection error rate | Tỷ lệ event mapping/apply lỗi | Schema evolution, poison event |
| Rebuild duration | Thời gian tạo index hoàn chỉnh | Năng lực recovery |
| Missing/orphan entity rate | Chênh lệch so với authoritative snapshot | Reconciliation, tombstone |
| ACL test failures | Tỷ lệ test truy cập sai quyền | Khắc phục ưu tiên bảo mật |
| Unknown health proportion | Phần service không có dữ liệu health đủ mới | Cải thiện telemetry hoặc UX |
| User-reported incorrect metadata | Ticket về owner/link/status sai | Cải thiện quy trình ownership hoặc importer |
| Time-to-service-discoverable | Từ tạo service tới search thấy | Đo trải nghiệm onboarding |
| Submit-to-ready | Từ yêu cầu tới resource verified Ready | Đo kết quả golden path, không nhầm với index lag |

### 16.1. SLO gắn với hành trình cụ thể

Ví dụ **minh họa**:

- 99% thay đổi metadata owner được phản ánh trong search index trong vòng 2 phút, với nguồn và event pipeline hoạt động.
- 95% thao tác tìm service có response trong một ngưỡng latency do nhóm IDP thỏa thuận.
- Một operation tạo service xuất hiện **ngay** trong status API sau khi 202 Accepted được trả, dù catalog index chưa cập nhật.
- Runtime health quá 60 giây không có quan sát đáng tin thì UI chuyển **Unknown/Stale**, không giữ nhãn Healthy vô hạn.

Các con số phải được chọn từ dữ liệu vận hành và nhu cầu sản phẩm, không phải tiêu chuẩn chung.

### 16.2. Phân biệt freshness SLO và runtime SLO

Projection có thể được cập nhật ngay trong khi ứng dụng vẫn down. Ngược lại, ứng dụng có thể chạy tốt nhưng chỉ số health trên portal đã stale vì metric pipeline hỏng. Hai vấn đề cần có dashboard và owner riêng:

- **Data pipeline SLO:** thông tin phản ánh nguồn đúng, đủ mới và có thể rebuild.
- **Application runtime SLO:** ứng dụng phục vụ request thành công, đúng latency và correctness.

Một badge “Healthy” trên catalog chỉ có ý nghĩa nếu nói rõ **nguồn, cửa sổ đo, điều kiện và độ mới**.

## 17. Kiểm thử tính đúng, bảo mật và thay đổi schema

### 17.1. Các lớp kiểm thử cần có

1. **Source contract test:** schema và quyền đọc/ghi của authoritative source.
2. **Mapping unit test:** raw record/event sang canonical model, nhất là missing/null/unknown.
3. **Version ordering test:** event trùng, out-of-order, delayed, old revision không được ghi đè mới.
4. **Deletion/tombstone test:** entity bị xóa không tái xuất hiện do replay event cũ.
5. **Read-your-writes test:** POST trả operation ID rồi GET operation hoạt động dù projector chưa chạy.
6. **Authorization test:** search, autocomplete, facet count, service detail và export không lộ field/row nhạy cảm.
7. **Source outage test:** UI đánh dấu stale/unknown, không biến 503 thành “không tồn tại”.
8. **Rebuild test:** backfill + delta + cutover không mất record, không mở lộ quyền.
9. **Schema evolution test:** producer thêm trường, đổi enum, bỏ field hoặc nâng projection version.
10. **Data quality test:** missing owner, invalid resource bindings, broken links và dupe service IDs.
11. **Concurrency test:** hai operation đổi owner/quota cùng lúc không làm mất invariant.
12. **Performance test:** search query, pagination, index cardinality và projection throughput theo dữ liệu lớn.

### 17.2. Ma trận lỗi thường bị bỏ qua

| Tình huống | Kỳ vọng đúng |
| --- | --- |
| User rời team nhưng catalog membership cache còn cũ | API action không dùng cache stale để cho phép |
| Source metadata đã đổi owner, index chưa đổi | Search có thể stale tạm, policy vẫn tham chiếu authority |
| CI event run cũ đến sau run mới | Latest build không bị lùi nếu version semantics rõ |
| Kubernetes provider timeout | Health Unknown/Stale, không mặc định Healthy |
| Operation vừa tạo chưa có entity catalog | Status API vẫn đọc được operation |
| Event service delete đến trước update cũ | Tombstone ngăn entity sống lại |
| Read model version đổi giữa rebuild | Query không trộn schema không tương thích |
| Search index còn object team khác | Authorization kiểm tra và lọc field/row |
| Provider trả 503 khi reconcile inventory | Không suy ra tất cả tài nguyên đã bị xóa |
| IaC state ghi resource, cloud inventory chưa đồng bộ | Hiển thị trạng thái cần đối chiếu, không tự tạo trùng |
| Query API cache bản ghi operation đã terminal từ trước | Operation endpoint dùng nguồn/chính sách consistency thích hợp |
| Dashboard billing cập nhật chậm | Hiển thị kỳ dữ liệu và mức chậm, không gọi số liệu “chi phí thời gian thực” |

## 18. Mẫu triển khai theo quy mô: tối giản rồi mở rộng

### 18.1. Giai đoạn MVP

Một IDP nhỏ không cần kiến trúc CQRS phức tạp ngay từ đầu. Có thể dùng:

- **Một write API + database** cho operations, template selections và những metadata do IDP thực sự sở hữu.
- **Service metadata source rõ ràng**, có thể là Git, catalog write model hoặc một dịch vụ nội bộ.
- **Một projector worker** đồng bộ metadata vào read tables/search index.
- **Một query API** trả dữ liệu đã lọc quyền và freshness.
- **Live lookup có timeout** cho một số trạng thái nhạy với thời gian như Kubernetes Ready.
- **Job reconciliation định kỳ** để sửa missing/orphan records.
- **Sổ đăng ký field ownership đơn giản** để không ai sửa nhầm projection như nguồn authoritative.

Nếu UI có ít service, ngay cả một bảng read model trong cùng database với operation store vẫn có thể đủ. **Tách logic ownership quan trọng hơn tách hạ tầng vật lý sớm.**

### 18.2. Khi mở rộng đa team, đa môi trường và đa vùng

Có thể cần:

- Search engine riêng để phục vụ full-text, filter và facet có tải cao.
- Projector theo từng nguồn (Git, CI, Kubernetes, cloud, metrics), xử lý lỗi cô lập.
- Event/CDC pipeline có partition, offsets, checkpoints, retry và dead-letter.
- Bounded staleness SLO theo từng field/resource class.
- View theo environment/region nhưng vẫn giữ canonical service ID.
- Read model versioning, blue-green index cutover và automated rebuild.
- Row/field-level security và integration với policy/identity system.
- Lineage/provenance đủ rõ để phân tích dữ liệu sai.
- Báo cáo data quality và các đường self-service sửa metadata tại nguồn.
- Cơ chế bảo vệ khỏi event storm và consumer quá tải.

Nên **tránh fan-out vô hạn** trong mỗi request trang service: nếu query API phải đồng bộ gọi 12 hệ bên ngoài, chỉ một provider chậm sẽ làm UI rất khó dùng. Có thể precompute projection cho trường ổn định, lazy load widget cần live data và dùng timeout/fallback theo độ quan trọng.

## 19. Bài tập kiến trúc: thiết kế trang “Service 360”

**Bối cảnh:** Công ty có 200 service thuộc 25 nhóm. IDP cần một trang **Service 360** gồm owner, repository, latest build, staging/production deployment, PostgreSQL bindings, health/SLO, chi phí tháng này và các operation gần đây. User có thể tìm theo team, tag, lifecycle và cần được phép bấm **Tạo môi trường mới** ngay từ trang ấy.

### 19.1. Nhiệm vụ

1. Lập **field ownership matrix**: nguồn có thẩm quyền cho owner, membership, build, image, GitOps revision, observed state, database resource, cost và operation.
2. Vẽ **command path** cho thao tác tạo môi trường và **query path** cho trang Service 360. Tách write model với read model theo mức hợp lý.
3. Thiết kế ít nhất ba projection: search index, service detail và operation timeline. Mỗi projection gồm các trường nào, nguồn nào và mức độ stale chấp nhận được?
4. Chọn **event/webhook, CDC, polling hoặc snapshot** cho từng nguồn. Giải thích cách xử lý source không có event.
5. Nêu schema lưu **sourceRevision, sourceObservedAt, indexedAt, projectionSchemaVersion và lastSuccessfulSyncAt**.
6. Giải quyết event CI run 102 đến trước run 101; một event delete đến trước event update cũ.
7. Thiết kế UX khi developer vừa tạo service nhưng search index chưa thấy entity.
8. Phân quyền trang service theo team; làm sao không lộ dữ liệu nhạy cảm trong search snippet, facet counts và export?
9. Thiết kế **rebuild/cutover** cho search index khi schema version nâng từ 2 lên 3.
10. Chọn ít nhất bốn phép đo độ tin cậy projection và hai phép đo trải nghiệm developer.

### 19.2. Gợi ý lời giải

Một thiết kế hợp lý:

- **Owner service** lấy từ Git/catalog metadata source; **membership** từ directory; **build** từ CI; **desired deployment** từ Git; **actual deployment** từ Kubernetes/GitOps; **operation** từ IDP operation store; **cost** từ billing source.
- Projector dùng source revision/event ID để cập nhật **search index** và **service detail read model**. Một worker đối soát định kỳ bảo vệ trước lost events.
- Query API áp authorization trước khi trả trường nhạy cảm; hoạt động nhạy quyền như xóa database phải **recheck authority và policy**, không tin cached view.
- Trang operation đọc nguồn operation đáng tin ngay sau khi API trả 202. Catalog có thể hiển thị “đang đồng bộ”.
- CI events cập nhật theo **run sequence trong scope pipeline/branch**; delete event có tombstone/version để update cũ không hồi sinh entity.
- Runtime health có observedAt và ngưỡng stale; nếu gián đoạn nguồn metric thì báo Unknown, không để Healthy mãi.
- Rebuild tạo index v3 song song, backfill từ nguồn và apply delta theo checkpoint; validate ACL/data quality rồi atomic switch alias.
- Đo source-to-projection lag, missing/orphan records, read latency, stale health proportion, time-to-discoverable và số ticket về metadata sai.

## 20. Checklist review kiến trúc dữ liệu IDP

Trước khi đưa một read model mới lên portal, hãy tự hỏi:

1. **Ý nghĩa dữ liệu:** trường này nói về mong muốn, lịch sử operation hay thực tế hiện tại?
2. **Authority:** hệ và nhóm nào có quyền ghi/quyết định giá trị này?
3. **Ownership granularity:** ranh giới theo entity hay theo từng field/field group?
4. **Source revision:** có version/etag/commit/generation để biết dữ liệu mới hơn không?
5. **Projection schema:** query model có mục tiêu UX rõ, không sao chép dữ liệu vô tội vạ?
6. **Write path:** lệnh tạo/sửa/xóa đi tới authoritative API, không ghi thẳng vào index?
7. **Freshness:** các trường có observedAt, indexedAt, sync watermark và SLO phù hợp?
8. **Consistency:** hành động nhạy quyền/quota/deletion có tránh dựa vào dữ liệu stale?
9. **Event handling:** dedup, ordering, tombstone, replay và lost-event recovery được thiết kế?
10. **Security:** row/field filtering, search snippet/facet/export, secrets và privacy được kiểm tra?
11. **Failure semantics:** Unknown, Stale, Not Found, Degraded và Ready được phân biệt?
12. **Read-your-writes:** người dùng thấy operation ngay cả khi catalog index trễ?
13. **Rebuild:** có nguồn để xây lại projection và quy trình cutover/rollback?
14. **Observability:** có lag, missing/orphan, error rate, ACL failures và data quality dashboard?
15. **DevEx:** read model có giúp developer tìm đúng service, hiểu owner và biết action tiếp theo?
16. **Governance:** khi thêm trường hoặc đổi authority, ai duyệt và thông báo cho producer/consumer?

## 21. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, dữ liệu có thẩm quyền và bản chiếu phục vụ giao diện có trách nhiệm khác nhau. **Nguồn có thẩm quyền** định nghĩa ai có quyền thay đổi một giá trị và bằng chứng nào đáng tin; **projection** ghép, lập chỉ mục và trình bày thông tin từ nhiều nguồn để service catalog, self-service API và developer portal dễ sử dụng.

Một kiến trúc dữ liệu tốt không cần ép mọi thông tin vào cùng một cơ sở dữ liệu. Thay vào đó, hãy **xác định authority theo field và mục đích → dùng định danh/phiên bản ổn định → tách command path và query path → xây projection có provenance/freshness → chống event trùng hoặc đến muộn → phân quyền dữ liệu đọc → theo dõi, đối soát và rebuild khi lệch**.

Nhờ vậy, lập trình viên có thể khám phá dịch vụ, sử dụng golden paths, theo dõi tài nguyên và triển khai tự phục vụ với trải nghiệm nhất quán, trong khi nhóm platform vẫn biết **giá trị nào phải tin, giá trị nào có thể trễ và khi nào phải xác minh lại trước một hành động quan trọng**.
