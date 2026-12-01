# Quản lý nguồn tin cậy và quyền thực thi của template

## 1. Vì sao template là một ranh giới bảo mật quan trọng của IDP?

Trong **Internal Developer Platform (IDP)**, project template giúp lập trình viên tự tạo repository, bộ khung ứng dụng, pipeline, cấu hình triển khai, metadata service catalog và đôi khi cả tài nguyên đám mây. Điều đó làm giảm công việc lặp lại nhưng cũng tạo ra một điểm tập trung quyền lực: **một template được chạy với quyền cao có thể ảnh hưởng đến nhiều kho mã, tài nguyên và nhóm người dùng**.

Một template không nhất thiết chỉ chứa văn bản để thay tên biến. Nó có thể khai báo các bước gọi API, chạy action của scaffolder, cài dependency, tạo repository, cấu hình CI, đăng ký catalog và yêu cầu cấp namespace hoặc database. Vì vậy câu hỏi “template ở đâu?” phải đi cùng “**ai được xuất bản, ai được gọi, chạy với danh tính nào, được làm gì và bằng chứng nào cho biết đúng phiên bản đã được chạy?**”.

Ví dụ: Developer thuộc `team-checkout` muốn tạo `orders-api`. Portal hiển thị mẫu `node-http-service`. Nếu người dùng được thay nguồn mẫu bằng một URL Git bất kỳ, họ có thể đưa vào mã generator hoặc CI nguy hiểm. Nếu mọi action chạy bằng cùng một token quản trị với quyền tạo/xóa tài nguyên production, một bước tưởng chừng chỉ có nhiệm vụ “tạo repo” có thể thay đổi tài nguyên thuộc các nhóm khác.

**Bài học này tập trung vào nguồn tin cậy và quyền thực thi của template.** Đây là nền tảng bảo vệ cho trải nghiệm self-service: developer được tự tạo dịch vụ theo golden path, còn platform kiểm soát được nguồn mã được sử dụng và phạm vi hành động thật sự của mỗi operation.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Vẽ luồng tin cậy từ portal, template registry, generator, action plugin đến Git/cloud/catalog providers.
2. Phân biệt template được duyệt với input của developer, mã chạy trong runner và artifact được sinh ra.
3. Thiết kế registry, quy trình ký/kiểm chứng provenance và tham chiếu phiên bản bất biến.
4. Khai báo capability và quyền tối thiểu cho từng action, người gọi, đội sở hữu và môi trường.
5. Cô lập quá trình render/chạy code, bảo vệ secret và ngăn injection qua tham số template.
6. Thiết kế audit, kiểm thử chính sách, thu hồi quyền và phản ứng khi phát hiện template bị xâm phạm.

## 2. Xác định những bên tham gia và các ranh giới tin cậy

Một operation tạo dịch vụ thường đi qua nhiều hệ thống, mỗi nơi có danh tính, nguồn cấu hình và quyền riêng.

| Thành phần | Nguồn dữ liệu / hành động | Không nên tự động tin vào điều gì? |
| --- | --- | --- |
| Developer / portal | Tên dịch vụ, owner được chọn, workload, environment | Input từ form, trường ẩn và giá trị mà client tự gửi |
| Self-service API | Xác thực, kiểm tra policy, ghi trạng thái operation | Quyền đã kiểm tra ở client hoặc quyết định cũ đã hết hiệu lực |
| Template registry | Bản template được phê duyệt, manifest, version và nguồn | Tag có thể bị dịch chuyển, repository chủ quản bị đổi quyền |
| Renderer / scaffolder | Đọc template, thay biến, điều phối các bước | Nội dung render và script từ mẫu chưa được kiểm chứng |
| Action / plugin | Gọi Git provider, CI, catalog, cluster hoặc cloud | Plugin có mặt trong runtime không có nghĩa mọi request đều được gọi |
| Git/CI provider | Tạo repository, branches, workflows và chạy mã | Workflow được commit có thể được chỉnh sau đó |
| Cloud/Kubernetes | Cấp tài nguyên, triển khai workload | Manifest hoặc `plan` đạt lint là đủ quyền apply |
| Catalog / telemetry | Đăng ký dịch vụ, gán owner, xuất observability | Metadata do người dùng tự khai hoặc link chưa được provider trả về |

Có ba câu hỏi phải trả lời tách biệt:

- **Nguồn có được tin cậy?** Artifact template đến từ repository và tác giả/phát hành nằm trong tập cho phép, đúng digest/version được duyệt?
- **Yêu cầu có được cho phép?** Developer đã xác thực, được ủy quyền tạo dự án cho owner và tài nguyên đã chọn?
- **Hành động có được thực thi đúng phạm vi?** Runner và action chỉ có credential, network, filesystem và API scope cần thiết cho operation đó?

Một template được ký hợp lệ **không thay thế** authorization của người gọi. Ngược lại, một developer có quyền tạo dịch vụ **không tự có quyền chạy mã generator từ bất kỳ nguồn nào**.

### Sơ đồ luồng tin cậy

~~~mermaid
flowchart TD
    U[Developer / CLI / Portal] -->|Request + identity| A[Self-service API]
    A -->|Authorize request| P[Policy + Identity + Quota]
    A -->|Resolve approved template| R[Template Registry]
    R -->|Artifact digest + provenance| V[Verification Gate]
    V -->|Verified bytes| S[Isolated Scaffolder]
    A -->|Narrow capability grant| S
    S -->|Scoped action| G[Git Provider]
    S -->|Scoped action| C[Service Catalog]
    S -->|Scoped action| I[Provisioning API]
    I -->|Authorize again| P
    I -->|Provider identity| K[Cloud / Cluster]
    S -->|Logs + outputs| O[Operation Store / Audit]
    G -->|Real repository ID| O
    C -->|Real catalog ref| O
    K -->|Real resource IDs| O
~~~

**Mỗi mũi tên qua ranh giới cần một hợp đồng rõ ràng.** Ví dụ dữ liệu từ portal sang API là input chưa tin cậy; template từ registry sang scaffolder cần được kiểm chứng danh tính và nội dung; scaffolder sang Git provider cần authorization riêng cho đúng tổ chức; provisioning API sang cluster không nên dùng quyền chung của renderer.

## 3. Mô hình đe dọa trước khi thiết kế quyền

Không thể thiết kế quyền chỉ từ danh sách các nút trong giao diện. Hãy xác định tác nhân, tài sản và đường có thể bị lạm dụng.

### Những tài sản quan trọng

- Token hoặc workload identity có quyền tạo repository, pipeline và tài nguyên.
- Mã nguồn, dependency, secret references, build artifacts và tài nguyên đã cấp.
- Metadata owner, phân loại dữ liệu, quyền Git, IAM, quota và billing labels.
- Audit log, provenance, template registry và bộ policy xác định nguồn được tin cậy.
- Hạ tầng vận hành IDP: runner, queue, API, action plugins, artifact cache.

### Các tình huống lạm dụng có thực tế

| Tình huống | Đường tấn công | Điều phải ngăn |
| --- | --- | --- |
| **Nguồn template giả mạo** | Caller thay template URL bằng repo cá nhân | Chỉ resolve template ID/version từ registry được duyệt |
| **Tag bị di chuyển** | Template từng được review nhưng tag trỏ commit khác | Pin digest/commit bất biến, kiểm tra lại khi thực thi |
| **Plugin bị chiếm quyền** | Action chung có thể gọi API không giới hạn | Plugin allowlist, capability scope, review và sandbox |
| **Mạo danh owner** | Caller đặt `ownerTeam=platform-team` | Authorization dựa trên identity thực, không dựa form |
| **Injection qua tham số** | Tên/mô tả được chèn vào shell/YAML/action expression | Validate theo loại, serialize theo ngữ cảnh, không eval input |
| **Rò rỉ secret** | Generator in token vào file, log hoặc workflow | Secret manager, runtime identity, log redaction |
| **Lạm dụng quyền cloud** | Template tạo role cluster-wide hoặc tài nguyên production | Deny-by-default, quota, approval, provider/admission |
| **Tấn công supply chain** | Skeleton hoặc dependency nguồn không kiểm soát | Pin nguồn, provenance/scan và kiểm tra artifact sinh |
| **Chiếm runner** | Script cài package chạy với filesystem/cloud credential rộng | Runner tạm thời, cô lập network/filesystem/credentials |
| **Tạo trùng tài nguyên** | Retry sau timeout chạy action lần hai | Idempotency, resource reservation, readback thực tế |

Đây là các **khả năng cần phòng vệ**, không phải khẳng định một công cụ nào đang có lỗ hổng. Mức ưu tiên phụ thuộc vào môi trường: tổ chức có multi-tenant cloud, runner dùng chung và cho phép template tùy biến cần hàng rào chặt hơn hệ thống chỉ render vài file tĩnh.

## 4. Định nghĩa thế nào là nguồn template được tin cậy

Một registry đáng tin không chỉ là danh sách repository URL. Nó phải là nơi công bố **template identity, owner, version, trạng thái phê duyệt và bằng chứng nguồn**.

### Thông tin tối thiểu của một template release

| Thuộc tính | Ví dụ | Vai trò bảo vệ |
| --- | --- | --- |
| `templateId` | `node-http-service` | Định danh ổn định, không để user tự trỏ URL |
| `version` | `2.3.0` | Phiên bản phát hành có thể kiểm kê |
| `sourceRepository` | `example-org/platform-templates` | Nguồn được quản trị bởi đội sở hữu |
| `sourceRevision` | Full Git commit SHA | Revision cụ thể của cây nguồn |
| `artifactDigest` | SHA-256 của gói đã đóng | Kiểm tra bytes lấy về không bị thay |
| `publisherIdentity` | Identity của pipeline release được duyệt | Biết ai/cơ chế nào phát hành |
| `provenance` | Bằng chứng nguồn, builder và workflow | Kiểm tra chuỗi phát hành |
| `declaredActions` | `repo:create`, `catalog:register` | Căn cứ so khớp quyền cần thiết |
| `approvalStatus` | `approved` hoặc `revoked` | Ngăn template hết hỗ trợ hoặc bị thu hồi |
| `ownerRef` | `group:default/platform-team` | Trách nhiệm phát hành và xử lý sự cố |

Không nên coi giá trị `version` là bằng chứng bất biến: một tag hoặc release name có thể bị sửa nếu nơi lưu không bảo vệ. Cần lưu mapping từ version tới digest/commit và **kiểm tra nội dung lấy về đúng mapping** khi chạy.

### Phân loại nguồn được phép

Có thể thiết kế ba mức:

1. **Official/managed:** đội platform sở hữu; được phép dùng các action theo hợp đồng đã kiểm chứng.
2. **Approved delegated:** đội ứng dụng được phép phát hành template ở một phạm vi riêng; quyền mặc định hẹp hơn và cần review capability.
3. **Experimental:** thử nghiệm trong sandbox không có credential đặc quyền, giới hạn network và khả năng xuất bản; chưa được cấp resource production.

Tránh quy tắc “bất kỳ repo nào trong cùng Git organization đều được tin cậy” khi organization có nhiều nhóm có quyền ghi. **Trust phải gắn với owner, nơi phát hành, phiên bản và quy trình review**, không chỉ tên miền Git.

## 5. Phát hành và kiểm chứng provenance

**Provenance** trả lời template được tạo từ nguồn nào, bởi pipeline nào, với revision và artifact nào. Chữ ký chứng minh một artifact gắn với signer/identity nhất định; nó **không tự chứng minh nội dung là an toàn hoặc signer được phép phát hành**.

Một chuỗi kiểm soát hợp lý:

1. Chỉ một số repo/nhánh release được phép cung cấp template chính thức.
2. Thay đổi vào repo qua pull request, CODEOWNERS, review theo phạm vi và checks bắt buộc.
3. Pipeline release dùng identity được kiểm soát, build artifact từ revision xác định, tính digest và xuất provenance/attestation khi được hỗ trợ.
4. Registry nhận manifest, artifact digest và chỉ đánh dấu `approved` khi các cổng phê duyệt đạt.
5. Scaffolder khi chạy resolve version thành digest, tải đúng artifact và kiểm chứng checksum/chữ ký/provenance theo policy trước khi sử dụng.
6. Operation record lưu template ID, revision, digest và policy version thực sự đã được dùng.

~~~mermaid
sequenceDiagram
    participant M as Template Maintainer
    participant CI as Release Pipeline
    participant R as Approved Registry
    participant S as Scaffolder
    M->>CI: Merge PR đã qua review
    CI->>CI: Test, package, compute digest
    CI->>R: Publish artifact + provenance
    R-->>CI: Version + approved digest
    S->>R: Resolve templateId@version
    R-->>S: Digest + verification metadata
    S->>S: Verify exact artifact bytes + signer policy
    S->>S: Chỉ render/execute khi PASS
~~~

Một ví dụ registry manifest **trung lập công cụ**:

~~~yaml
# Ví dụ schema do tổ chức tự định nghĩa, không phải cấu hình Backstage có sẵn
apiVersion: idp.example/v1
kind: ApprovedTemplateRelease
metadata:
  templateId: node-http-service
  version: 2.3.0
  ownerRef: group:default/platform-team
spec:
  source:
    repository: example-org/platform-templates
    revision: "<full-commit-sha>"
  artifact:
    digest: "sha256:<actual-64-hex-digest>"
    provenanceRef: "registry://provenance/node-http-service/2.3.0"
  publishing:
    allowedBuilder: platform-template-release
  state: approved
~~~

Các giá trị trong ngoặc nhọn là **placeholder phải được thay bằng dữ liệu thực**, không phải giá trị có thể đem vào production. Với công cụ dùng OCI, Git hoặc kho object riêng, cần kiểm tra semantics digest, signer, builder identity và chính sách truy cập tương ứng. Không chỉ kiểm tra checksum rồi bỏ qua nơi checksum được công bố: một kẻ tấn công sửa được cả artifact và checksum có thể vượt qua kiểm tra đơn thuần.

### Tránh time-of-check/time-of-use ở nguồn

Nếu lúc review dùng tag `release-2.3` rồi lúc thực thi tải tag đó lần nữa, tag có thể đã dịch chuyển. Nên **resolve một lần sang content digest/commit bất biến**, xác minh ở lúc lấy artifact, và dùng đúng bytes đã xác minh cho cả render lẫn execution. Không thay đổi source revision giữa kiểm định và thao tác tạo tài nguyên.

## 6. Ai được xuất bản và duyệt thay đổi template?

Quyền **publish template** khác hoàn toàn quyền **use template**. Nếu mọi developer có thể phát hành một template vào danh mục chính thức mà không review, registry sẽ mất ý nghĩa là nguồn đã được duyệt.

| Vai trò | Quyền nên có | Không mặc nhiên có |
| --- | --- | --- |
| Template maintainer | Mở PR, sửa source thuộc template mình quản lý | Publish ngay hoặc mở rộng quyền action |
| Template reviewer | Review source, test và output contract | Cấp quyền cloud production |
| Release pipeline | Ký/đưa artifact đã kiểm định vào registry | Đọc secret hay sửa repo ngoài phạm vi |
| Registry approver | Chuyển trạng thái version thành approved/revoked | Bypass kiểm tra nguồn/provenance |
| Developer consumer | Chọn template version được hỗ trợ và gửi request | Sửa template chính thức, dùng template từ URL tùy ý |
| Policy administrator | Quyết định allowed capabilities và ngoại lệ | Tự triển khai mã ứng dụng của mọi đội |
| Platform operator | Vận hành engine, runner, revoke release | Mặc nhiên sở hữu các repository ứng dụng |

Quy trình review cần chặt hơn khi thay đổi **mã được thực thi**, **action plugin**, **quyền CI** hoặc **khả năng cấp tài nguyên**. Một thay đổi README thuần túy có thể chỉ cần review thông thường; thay template từ tạo repo private sang cấp role có quyền ghi production phải được thẩm định mức quyền và tác động.

Nên có cơ chế phân biệt **người viết template**, **người phê duyệt quyền**, và **danh tính pipeline phát hành**. Nếu quy mô tổ chức nhỏ, các vai trò có thể trùng con người nhưng phải có audit và kiểm soát sửa đổi đủ rõ.

## 7. Khai báo capability trước khi chạy action

Một cơ chế tốt là để mỗi template công bố **những năng lực tối đa nó có thể sử dụng**. Workflow thực thi vẫn phải kiểm tra authorization theo từng request, vì developer không tự động có quyền với mọi resource chỉ nhờ chọn template đó.

Ví dụ hợp đồng capability nội bộ:

~~~yaml
# Pseudocode policy/manifest, không phải schema của sản phẩm cụ thể
templateId: node-http-service
templateVersion: 2.3.0
capabilities:
  - action: repository.create
    scope:
      organizations: [example-org]
      visibility: [private, internal]
  - action: repository.configure
    scope:
      policyProfile: standard-service
  - action: catalog.register
    scope:
      kinds: [Component]
      namespaces: [default]
  - action: environment.request
    scope:
      environments: [dev]
      resourceProfiles: [small, medium]
deniedCapabilities:
  - repository.delete
  - cloud.iam.admin
  - environment.production.apply
~~~

Đây là **ví dụ thiết kế** để minh họa “quyền yêu cầu” của template; một hệ thống thật phải có schema và policy engine thực thi được. Quyền cho phép nên dựa trên **intersection** giữa:

- Capabilities được platform phê duyệt cho **template version**;
- Quyền và nhóm của **người gọi đã xác thực**;
- Policy theo **owner team, loại tài nguyên, classification và environment**;
- Quyền thực tế của **service identity được cấp cho action**;
- Quyền do **provider hoặc admission controller** quyết định tại thời điểm áp dụng.

Nếu một lớp từ chối, operation phải dừng hoặc chuyển qua luồng phê duyệt được xác định. Không lấy một cờ `approved: true` do template tự khai là giấy phép cấp quyền.

### Không trao quyền theo tên action quá chung

Một action `run:command` có thể làm rất nhiều thứ nếu có shell, filesystem, network và credential rộng. Với nhiệm vụ tạo repository, nên ưu tiên action **có ngữ nghĩa hẹp** như `repository.create` nhận tên tổ chức đã resolve, quyền theo policy và idempotency key. Cấu trúc này dễ audit hơn việc chạy chuỗi `gh repo create ...` do template lắp từ input người dùng.

Khi cần action chung mạnh, chỉ những template được phê duyệt riêng mới được dùng; action phải chạy trong sandbox không có quyền truy cập ngoài hợp đồng và có resource limits.

## 8. Xác thực người gọi và ủy quyền theo tài nguyên

Một request self-service thường gồm developer đã đăng nhập và những giá trị họ chọn: tên dịch vụ, đội sở hữu, môi trường, loại workload. **Không được lấy giá trị `ownerTeam` từ request làm bằng chứng quyền sở hữu**.

Giả sử caller Alice thuộc `team-checkout`, yêu cầu tạo `orders-api` cho `group:default/team-checkout`:

1. API xác thực danh tính qua SSO/OIDC hoặc cơ chế IAM được tổ chức hỗ trợ.
2. API resolve group từ identity/catalog; kiểm tra caller có quyền tạo cho group đó.
3. Policy xác định Git organization, namespace, region và quota có thể sử dụng.
4. API resolve template version từ approved registry, không dùng URL hoặc script do caller gửi.
5. Action cấp phát tài nguyên được giới hạn đúng scope đã được phê duyệt.
6. Provider đọc lại kết quả; operation lưu resource ID thực tế, caller và các quyết định chính sách.

Ví dụ bảng quyết định:

| Request | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| Alice tạo private repo cho nhóm mình, template approved | Cho phép nếu quota/constraints đạt | Quyền và capability phù hợp |
| Alice đặt owner là `platform-team` mà không được ủy quyền | Từ chối | Không được mạo danh owner |
| Alice yêu cầu repo public nhưng classification confidential | Từ chối | Vi phạm policy dữ liệu |
| Alice dùng một template experimental để cấp database production | Từ chối hoặc cần quy trình phê duyệt riêng | Template và caller thiếu capability |
| Cùng request retry sau timeout | Trả operation cũ hoặc tiếp tục an toàn | Idempotency và reservation |
| Alice gửi tham số `templateSource=https://random.example` | Từ chối field hoặc bỏ qua theo hợp đồng nghiêm ngặt | Không cho caller thay nguồn được duyệt |

Phần quyền thường thay đổi theo thời gian: người dùng có thể rời nhóm, team quota có thể hết, môi trường production bị khóa tạm thời. Vì vậy **authorization cần được kiểm tra lại trước hành động có tác dụng bên ngoài**, không dựa mãi vào kết quả form preview.

## 9. Danh tính thực thi, credential ngắn hạn và least privilege

Một template có thể cần nhiều quyền khác nhau: tạo repo, gắn nhóm Git, đăng ký catalog, yêu cầu tài nguyên dev. Dùng **một token quản trị toàn tổ chức** cho mọi action tạo ra rủi ro không cần thiết.

### Ba loại danh tính cần phân biệt

- **Requester identity:** ai đã gửi yêu cầu và thay mặt team nào? Dùng cho authorization, audit và ownership.
- **Execution identity:** worker/runner nào thực hiện operation? Dùng để truy cập registry, gọi action và ghi trạng thái.
- **Provider-scoped identity:** credential cụ thể để thao tác lên Git host, cloud account, cluster hoặc catalog theo quyền tối thiểu.

Có thể thực hiện **delegation**: action nhận credential ngắn hạn, scope theo resource/organization/environment và thời gian sống đủ ngắn. Với cloud federation/OIDC, phải giới hạn trust theo issuer, audience, repository/workflow/subject hoặc claims thực sự được provider hỗ trợ. Chỉ dùng OIDC **không tự làm credential an toàn** nếu trust policy chấp nhận mọi workflow hoặc mọi branch.

### Ví dụ mapping action → quyền

| Action | Cần quyền gì? | Không cần quyền gì? |
| --- | --- | --- |
| `renderSkeleton` | Đọc approved artifact, ghi thư mục output tạm | Cloud IAM, secret production |
| `createRepository` | Tạo repo trong org đã cho, visibility đã duyệt | Xóa repo khác, admin toàn org |
| `configurePipeline` | Chỉnh settings/ruleset thuộc repo mới theo policy | Chạy deploy production |
| `registerCatalog` | Đăng ký entity đúng namespace/owner | Quản trị catalog toàn cục |
| `requestDevNamespace` | Gọi provisioning API cấp profile dev | Quyền trực tiếp cluster-admin |
| `publishArtifact` | Ghi đúng registry/path, môi trường đã bảo vệ | Đọc secret không liên quan |
| `applyProduction` | Quyền production theo luồng phê duyệt riêng | Được kích hoạt bởi template tạo repo thông thường |

Tách tác vụ tạo môi trường dev khỏi deploy production. Nếu business cần tự phục vụ production, hãy định nghĩa một golden path khác với policy, approval, evidence và service identity thích hợp. Không nên nâng tất cả quyền của scaffolder để hỗ trợ một trường hợp đặc biệt.

### Quy tắc vận hành credential

- Không đặt token trong template source, YAML của repository được sinh, file `.env.example`, stdout hoặc metadata catalog.
- Không truyền toàn bộ secrets vào process chỉ thực hiện render tĩnh.
- Cấp token theo action hoặc bước, ưu tiên danh tính tạm thời và có thể thu hồi.
- Secret references phải trỏ tới secret manager theo quyền; template không được sao chép giá trị secret vào Git.
- Audit có thể ghi **ID/loại credential và thời điểm sử dụng**, không ghi raw token.
- Sau operation, đóng session, xóa workspace tạm và thu hồi quyền được cấp tạm khi cơ chế hỗ trợ.

## 10. Sandbox và isolation cho phần mã được thực thi

Template có thể chạy renderer, action plugins, package install và một số hook. Đó là điểm dễ bị lạm dụng nếu engine xử lý code chưa tin cậy với nhiều quyền.

### Mức cô lập cần xem xét

| Bề mặt | Kiểm soát | Vấn đề được giảm |
| --- | --- | --- |
| Filesystem | Workspace tạm riêng, cấm path traversal, mount tối thiểu | Không đọc file/secret từ job khác hoặc host |
| Process | Container/VM tạm thời, user không đặc quyền, capability hạn chế | Giảm khả năng thao tác lên host |
| Network | Egress allowlist, tách internal metadata endpoints, DNS policy | Giảm exfiltration và gọi API ngoài ý muốn |
| Credentials | Chỉ inject credential cho bước cần, scope ngắn hạn | Giảm phạm vi thiệt hại nếu một bước bị chiếm quyền |
| Resources | Timeout, CPU/memory/disk/process quota, concurrency limits | Ngăn vòng lặp vô hạn và chiếm tài nguyên |
| Dependencies | Artifact/package mirror được duyệt, kiểm chứng checksum | Hạn chế mã độc trong nguồn build |
| Logs/output | Redaction, giới hạn kích thước, retention và phân quyền | Giảm rò rỉ dữ liệu nhạy cảm |
| Cross-tenant isolation | Không chia sẻ cache ghi, token hoặc workspace giữa teams | Giảm ảnh hưởng chéo giữa các đội |

Không nên mount Docker socket hoặc cloud credential quản trị vào renderer chỉ để chạy một shell script tiện lợi. Runner có thể render file mà **không cần network ra internet**; chỉ mở kết nối từng bước qua service API cụ thể.

Cơ chế cô lập phải phản ánh thực tế của môi trường. Container tạm thời và quyền non-root giảm rủi ro, nhưng **không đồng nghĩa cách ly hoàn toàn**; workload mã tùy ý có mức rủi ro cao có thể cần VM/microVM, policy kernel và egress kiểm soát chặt hơn.

### Tách render với provisioning

~~~mermaid
flowchart LR
    A[Verified Template] --> B[Renderer Sandbox]
    B -->|Generated files + manifest| C[Static Validation]
    C -->|Requested actions| D[Authorization Engine]
    D -->|Scoped credentials| E[Provisioning Worker]
    E --> F[Git / Catalog / Cloud Providers]
    E --> G[Audit + Readback]
~~~

Một thiết kế tách rời giúp renderer **không sở hữu sẵn quyền hạ tầng**. Nó xuất ra kế hoạch và nội dung đã kiểm tra; provisioning worker xem xét quyền và thực hiện từng action có ngữ nghĩa rõ. Đây không phải cấu trúc bắt buộc của mọi IDP, nhưng là một ranh giới hữu ích khi có nhiều template hoặc multi-tenant.

## 11. Input không tin cậy: tránh template injection và command injection

Ngay cả khi template được duyệt, **input do developer nhập vẫn là untrusted data**. Giá trị `displayName`, `description`, branch name hoặc environment có thể đi vào YAML, JSON, Markdown, shell, URL, đường dẫn file, Helm values hoặc SQL. Mỗi ngữ cảnh cần quy tắc xử lý riêng.

### Nguyên tắc xử lý input

1. **Schema validation:** type, length, enum, allowed characters; backend tự validate lại.
2. **Semantic validation:** owner tồn tại, region được hỗ trợ, tên không trùng, quota đủ.
3. **Context-aware encoding:** tạo YAML/JSON qua serializer; escape dữ liệu Markdown/HTML/URL theo ngữ cảnh.
4. **Không eval input:** không coi string nhập vào là template expression, JavaScript hoặc shell command.
5. **Không cho input quyết định source/code:** template URL, action ID, plugin class và executable command phải thuộc allowlist của version đã duyệt.
6. **Đường dẫn an toàn:** resolve canonical path dưới workspace, từ chối `../`, symlink thoát root và tên file bị cấm.
7. **Không log nội dung nhạy cảm:** request có thể chứa mô tả nội bộ, nhưng credential không nên xuất hiện dưới dạng input công khai.

### Ví dụ nguy hiểm và hướng xử lý

Giả sử một action ghép chuỗi shell để tạo repository:

~~~typescript
// Pseudocode phản ví dụ: KHÔNG dùng cho dữ liệu người dùng.
const cmd = "git clone " + input.templateUrl + " " + input.serviceName;
await shell(cmd);
~~~

Nếu `templateUrl` hoặc `serviceName` không được kiểm soát, input có thể biến thành một phần lệnh. Giải pháp an toàn hơn là **không cho user chọn source** và tránh shell khi API/SDK provider đã có:

~~~typescript
// Pseudocode trung lập công cụ: các hàm là interface minh họa.
const approved = await registry.resolveApproved(
  request.templateId,
  request.templateVersion
);

await verifier.assertArtifactMatchesPolicy(approved);

const input = validateAndNormalize(request.parameters);
const owner = await identity.resolveOwner(input.ownerTeam);
await authorization.assertCanCreate(caller, owner, approved.capabilities);

const repo = await gitProvider.createRepository({
  organization: policy.resolveOrganization(owner),
  name: input.serviceName,
  visibility: policy.resolveVisibility(input.dataClassification),
  idempotencyKey: request.idempotencyKey
});
~~~

Đây là **pseudocode**, không phải API dùng được ngay. Nó thể hiện nguyên tắc: source lấy từ approved registry, input được validate, quyền được kiểm tra trên identity thật và provider nhận tham số có cấu trúc. Nếu buộc dùng process bên ngoài, truyền argument vector rõ ràng, không nối shell expression và vẫn cần sandbox/quyền tối thiểu.

### Không nhầm placeholder hợp lệ với injection

Workflow được sinh có thể chứa biểu thức runtime như `${{ github.sha }}` hoặc cú pháp template framework. Kiểm tra unresolved tokens phải phân biệt cú pháp của **scaffolder renderer** với cú pháp **CI/Helm/ứng dụng** được phép tồn tại. Phép “thay mọi dấu ngoặc nhọn” có thể phá workflow hoặc tạo injection mới.

## 12. Kiểm soát action plugin và thành phần dùng chung

Nhiều IDP sử dụng **scaffolder actions/plugins**: ví dụ action tạo repo, đăng ký catalog, gửi request cấp cluster, push mã hoặc chạy workflow. Đây là các điểm mở rộng có khả năng thực hiện thao tác bên ngoài.

### Quy trình đưa action vào danh sách được duyệt

| Cổng | Câu hỏi |
| --- | --- |
| Chủ sở hữu | Plugin thuộc đội nào, ai review và xử lý incident? |
| Mã nguồn | Code, dependency, package và provenance đến từ đâu? |
| Hợp đồng | Input/output schema, error, idempotency và side effects thế nào? |
| Phạm vi quyền | Action thật sự cần Git/cloud/catalog scopes nào? |
| Isolation | Chạy trong process chung hay worker riêng? Network/file access ra sao? |
| An toàn input | Có dùng shell, eval, template engine, HTTP URL tùy ý không? |
| Audit | Có ghi caller, resource ID, action version, kết quả và policy decision không? |
| Khả năng thử lại | Timeout hoặc thất bại sau khi tạo resource có gây trùng không? |
| Versioning | Có support window, compatibility test và rollback không? |
| Revocation | Nếu bị phát hiện độc hại, có thể vô hiệu hóa action/version nhanh không? |

Một plugin chỉ có tên “create-service” chưa đủ để cấp quyền. Cần xem chi tiết những API nó gọi và mức credential. **Plugin được phê duyệt cũng phải chịu kiểm tra quyền lúc thực thi**, vì phạm vi tài nguyên của mỗi request khác nhau.

### Rủi ro từ dependency bắc cầu

Action an toàn hôm nay có thể cài package mới ngày mai, hoặc template tham chiếu reusable CI workflow trỏ tới branch trôi. Nên version/pin action, package và workflow, duy trì lockfile, quét dependency và theo dõi provenance. Có cơ chế cập nhật version tự động bằng PR và kiểm thử giúp giảm nguy cơ giữ mã cũ không được vá.

### Khi dùng Backstage hoặc công cụ cụ thể

Nhiều platform sử dụng catalog và scaffolder dạng plugin. **Không suy ra cú pháp chính xác của một sản phẩm từ manifest minh họa ở bài này.** Khi triển khai Backstage Scaffolder, phải kiểm tra phiên bản thực tế, các built-in/custom actions đang được bật, phương thức authorize template/action và policy quyền catalog/Git do tổ chức cấu hình. Khai báo template có thể chứa action ID hợp lệ vẫn chưa chứng minh action đủ hoặc đúng quyền ở provider đích.

## 13. Quyền CI/CD trong repository được sinh là lớp bảo vệ thứ hai

Template có thể tạo một repo với CI workflow. Chính workflow này sẽ chạy trong tương lai, thường dưới danh tính khác với scaffolder ban đầu. **Quyền CI/CD của repo được sinh phải được kiểm soát riêng**, vì mã do đội ứng dụng thay đổi sau khi tạo.

### Ví dụ workflow kiểm định tối thiểu

~~~yaml
name: Verify service

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version-file: .nvmrc
          cache: npm
      - run: npm ci
      - run: npm test
      - run: npm run build
~~~

Đoạn YAML **minh họa cấu trúc**, không phải file production đã được phê duyệt. Trong triển khai thật, nên pin các action bằng **commit SHA đã kiểm duyệt** và giữ phiên bản runtime/lockfile tương thích. Pipeline verify không cần token ghi registry, `id-token: write` hoặc secret production.

Với publish/deploy, nên dùng job/workflow và environment được bảo vệ, kiểm tra branch/tag/review theo policy, chỉ cấp OIDC token và quyền nhà cung cấp tương ứng ở bước thực sự cần. Chú ý luồng từ pull request chưa tin cậy, fork và các cơ chế chạy workflow có đặc quyền. Một policy CI phải được thực thi tại Git host/ruleset/provider nơi có thể; file YAML do repo sở hữu có thể bị sửa.

### Các trường hợp không nên cho template thao tác tùy tiện

- Chuyển repo sang public nếu dữ liệu được phân loại `internal` hoặc `confidential`.
- Vô hiệu hóa branch protection hoặc bắt buộc scan để pipeline “xanh nhanh”.
- Bật untrusted PR chạy với credential phát hành.
- Gắn cloud role có quyền wildcard cho toàn tổ chức.
- Tạo secret tĩnh trong repository và đưa token vào file mẫu.
- Thêm workflow tự động chạy deploy production khi vừa scaffold một repo.

## 14. Xây lớp policy độc lập với file template

**File template là nội dung được duyệt; policy engine là cơ chế quyết định quyền.** Không nên đặt tất cả luật trong template để developer hoặc maintainer có thể vô tình bỏ qua.

Ví dụ policy cần kiểm tra:

| Giai đoạn | Điều kiện | Nơi nên thực thi |
| --- | --- | --- |
| Chọn template | ID/version approved, không bị revoked | Template registry và self-service API |
| Render | Input thuộc schema, source digest hợp lệ | Backend + verifier |
| Tạo repository | Caller có quyền, org/visibility đúng policy | API authorization + Git provider |
| Cấu hình CI | Branch protection, quyền mặc định, trusted runner | Git settings/rulesets, CI provider |
| Tạo hạ tầng | Environment, quota, allowed region/resource profile | Provisioning API + policy engine |
| Deploy | Image registry/provenance, workload security context | CD system + admission/provider |
| Đăng ký catalog | Owner hợp lệ, entity schema và quyền đăng ký | Catalog API/policy |
| Xuất telemetry | Secret/PII handling, retention và quyền truy cập | App/collector/backend policy |

Những kiểm tra tĩnh có giá trị phản hồi nhanh, nhưng **authorization phải được thực thi ở điểm thao tác**. Chẳng hạn một pipeline đã qua IaC lint không có quyền tạo namespace production chỉ vì nó được tạo từ template chuẩn.

### Khi cần phê duyệt bổ sung

Một hành động có thể vượt khỏi capability mặc định mà không nhất thiết phải bị cấm vĩnh viễn. Ví dụ tạo database production có thể yêu cầu nhóm sở hữu được ủy quyền, change request và policy phê duyệt theo phân loại dữ liệu.

Quy trình phê duyệt nên hiển thị **kế hoạch cụ thể** gồm loại tài nguyên, môi trường, owner, chi phí/quota và quyền phát sinh. Sau khi phê duyệt, backend vẫn cần xác minh request/resource/version không bị thay đổi; không cho phép một approval cũ được tái sử dụng cho payload khác.

Không nên tạo phê duyệt thủ công cho thao tác hợp lệ vốn nằm trong golden path dev, vì nó làm mất giá trị self-service. Hãy thiết kế capability để các tác vụ rủi ro thấp chạy tự động trong ranh giới được duyệt.

## 15. Kiểm tra nguyên tử, idempotency và các bước có tác dụng phụ

Authorization hợp lệ ở lúc người dùng mở form không đảm bảo mọi điều kiện còn đúng khi provision. Ví dụ quota bị một operation khác sử dụng hoặc tên repo đã tồn tại. Cần đưa kiểm tra quyền và đặt giữ chỗ sát thời điểm hành động.

### Trình tự điều phối an toàn

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant A as IDP API
    participant R as Approved Registry
    participant P as Policy / Identity
    participant W as Scoped Worker
    participant G as Git Provider
    U->>A: Create orders-api + idempotency key
    A->>P: Authorize caller, owner, quota
    P-->>A: Scoped decision
    A->>R: Resolve immutable template digest
    R-->>A: Approved artifact
    A->>A: Reserve name / create operation atomically
    A->>W: Execution plan + approved capabilities
    W->>P: Recheck sensitive action before call
    W->>G: Create repo with scoped identity
    G-->>W: Actual repository ID
    W->>A: Save step output + audit
    A-->>U: Operation status + real URL
~~~

**Idempotency:** retry cùng key và cùng payload phải nhận lại cùng operation/result. Tái sử dụng key với payload khác phải bị từ chối. Kiểm tra tên trống rồi tạo mà không có reservation nguyên tử dễ gặp race condition khi hai request đồng thời.

**Partial failure:** nếu repo đã tạo nhưng catalog thất bại, action nên lưu `repositoryId` và cho phép retry bước đăng ký catalog. Không được dùng token admin để xóa hàng loạt tài nguyên “rollback cho sạch”. Xóa tài nguyên chỉ được thực hiện theo phạm vi ownership, điều kiện và quyền bù trừ đã được xác định.

**Time-of-check/time-of-use:** nếu policy, template approval hoặc team membership đã đổi giữa lúc request được chấp nhận và lúc worker chạy, action quan trọng cần kiểm tra lại, đặc biệt với resource production và credential cấp tạm thời. Operation có thể bị hủy hoặc chuyển sang trạng thái yêu cầu kiểm tra lại.

## 16. Audit và khả năng giải thích quyết định bảo mật

Khi một template tạo repo hoặc tài nguyên sai, đội nền tảng cần biết **ai yêu cầu, template nào được chạy, action nào dùng quyền gì và provider thực sự tạo ra gì**.

### Mẫu event audit

~~~json
{
  "operationId": "op-8127",
  "eventType": "action.authorized",
  "timestamp": "2026-12-01T09:00:00Z",
  "requester": "identity:example/developer-123",
  "ownerRef": "group:default/team-checkout",
  "templateId": "node-http-service",
  "templateVersion": "2.3.0",
  "templateDigest": "sha256:<verified-digest>",
  "action": "repository.create",
  "resourceScope": "example-org/orders-api",
  "policyDecision": "ALLOW",
  "policyVersion": "repo-policy-v5",
  "requestId": "req-8127"
}
~~~

Đây là **ví dụ event nội bộ**, không phải chuẩn bắt buộc của OpenTelemetry hay một cloud provider. Các placeholder digest và identity cần thay bằng dữ liệu thật. Đối với thực tế, có thể log thêm execution identity ID, action/plugin version, signature verification result, provider request ID, resource ID, kết quả cuối cùng và thời gian xử lý.

### Nguyên tắc audit

- Audit bất biến hoặc chống chỉnh sửa trái phép theo khả năng hạ tầng.
- Lưu dấu vết đủ để nối `operationId` qua API, registry, runner, provider và catalog.
- Ghi policy ID/version và nguyên nhân deny hoặc approval ID, không chỉ cờ ALLOW.
- Không ghi token, private key, request body chứa bí mật hoặc dữ liệu cá nhân không cần thiết.
- Có quyền truy cập và retention thích hợp cho log; chỉ những vai trò được phép mới xem được dữ liệu nhạy cảm.
- Ghi nhận khi template bị thu hồi hoặc quyền action thay đổi để truy vết các operation liên quan.

Một log “create succeeded” mà không có repo ID, digest/version và danh tính thực thi sẽ khó hỗ trợ điều tra. Trái lại, ghi toàn bộ biến môi trường của runner để “debug cho dễ” có thể làm lộ bí mật.

## 17. Kiểm thử nguồn tin cậy và quyền thực thi

Kiểm tra “template render được” là cần thiết nhưng không đủ. Bộ test phải chứng minh **template không thể thực thi nguồn hoặc quyền ngoài hợp đồng**.

### Ma trận kiểm thử đề xuất

| Tình huống | Kỳ vọng |
| --- | --- |
| Template version approved, digest và signer hợp lệ | Có thể chạy nếu caller/resource cũng được phép |
| Source revision không tồn tại hoặc tag bị di chuyển | Từ chối hoặc lấy đúng immutable digest đã phê duyệt |
| Artifact bị thay byte so với digest | Chặn trước render/execution |
| Signature hợp lệ nhưng signer không thuộc allowlist | Từ chối theo publisher policy |
| Template đã bị `revoked` | Từ chối yêu cầu mới và xử lý operation đang chờ theo policy |
| User gửi `templateUrl` ngoài registry | Từ chối field hoặc từ chối request |
| Caller không thuộc owner team | Từ chối tại authorization |
| Template chỉ có quyền dev nhưng xin production | Từ chối hoặc qua approval hợp lệ, không tự nâng quyền |
| Action cố gọi API ngoài declared capabilities | Chặn tại action/backend/provider |
| Renderer cố đọc filesystem host hoặc cloud metadata | Sandbox/ngăn egress từ chối |
| Input chứa `../`, shell metacharacters hoặc template expression | Validate/escape; không chèn lệnh hoặc thoát output root |
| Template chứa token thật | Secret scan chặn phát hành |
| CI workflow chứa quyền ghi trên untrusted PR | Policy chặn template release |
| Retry cùng idempotency key | Không sinh resource trùng |
| Mất kết nối sau khi tạo repository | Readback và resume đúng bước, audit đầy đủ |
| Thay policy/revoke membership giữa queue và execute | Re-evaluate trước action nhạy cảm |
| Plugin được nâng version trái allowlist | Không chạy plugin ngoài phiên bản được chấp thuận |

Những test này cần chạy ở nhiều tầng: unit cho policy/schema, integration với registry giả và identity test, và sandbox end-to-end với Git/catalog/cloud test tenants. Không dùng credential production trong môi trường chạy mã nguồn chưa được tin cậy.

### Test phủ định quan trọng hơn “có check”

Ví dụ test cho rule deny production:

~~~text
Given: template node-http-service@2.3.0 được duyệt
And:   template chỉ có capability environment.request cho dev
And:   developer hợp lệ thuộc team-checkout
When:  request yêu cầu environment=production
Then:  policy từ chối trước khi gọi cloud provider
And:   không có tài nguyên production nào được tạo
And:   audit ghi DENY, rule ID và operation ID
And:   phản hồi chỉ ra quyền còn thiếu và kênh được hỗ trợ
~~~

Cần kiểm tra **side effect thật sự không xảy ra**: một API trả lỗi sau khi provider đã tạo resource vẫn có thể gây rủi ro. Tương tự, test “renderer exit code 0” không chứng minh không có exfiltration nếu sandbox không được quan sát.

## 18. Thu hồi template, xử lý sự cố và giảm phạm vi ảnh hưởng

Một template hoặc plugin từng được phê duyệt có thể trở nên không an toàn do credential lộ, dependency bị chiếm quyền, signer bị thay, lỗi validation hoặc chính sách mới. IDP cần có **cơ chế revoke và điều tra ảnh hưởng**.

### Quy trình ứng phó

1. **Phát hiện và phân loại:** xác định template ID/version/digest, action/plugin, credential và phạm vi ảnh hưởng; Security và Platform phối hợp đánh giá.
2. **Chặn việc chạy mới:** chuyển release sang `revoked`/`quarantined` trong registry; không cho resolve bằng version đó. Nếu cần, tắt capability/plugin có liên quan.
3. **Xem operation đang chờ:** hủy hoặc kiểm tra lại các job chưa chạy; với job đang chạy, thu hồi credential hoặc dừng worker theo khả năng hệ thống.
4. **Thu hồi bí mật/role bị ảnh hưởng:** rotate hoặc revoke token nếu xác định bị lộ; kiểm tra quyền provider và service identity.
5. **Inventory các tài nguyên đã tạo:** dựa audit tìm repository, pipeline, catalog entity, cloud resource và thời điểm có thể bị ảnh hưởng.
6. **Điều tra và khắc phục:** quét file/CI được sinh, kiểm tra Git history/artifact, policy drift và audit hành vi bất thường; xử lý theo nguồn sự cố thực tế.
7. **Phát hành phiên bản an toàn:** review, kiểm thử, attest và approve version/digest mới; không đổi tag cũ âm thầm làm mất dấu vết.
8. **Migration consumers:** gửi PR hoặc kế hoạch cập nhật cho repo đã sinh; xác minh source và runtime, không giả định release mới tự sửa repo cũ.
9. **Post-incident:** cập nhật rules, tests, runner isolation, detection, support documentation và metrics.

**Không tự xóa toàn bộ repo từng được tạo từ template bị thu hồi.** Một số repo có thể chứa dữ liệu và mã nghiệp vụ hợp pháp. Cần xác định phạm vi bị ảnh hưởng, owner và cách khắc phục; hành động destructive phải dựa trên quyền và bằng chứng cụ thể.

### Phạm vi ảnh hưởng phụ thuộc cơ chế phân phối

| Thành phần bị lỗi | Ảnh hưởng có thể xảy ra | Hướng giảm thiểu |
| --- | --- | --- |
| Template release đã dùng tạo repo | Repo mới trong giai đoạn version đó có thể chứa file lỗi | Stop release, inventory lineage, migration PR |
| Reusable workflow được pin SHA | Chủ yếu repo nâng tới ref bị lỗi | Thu hồi phiên bản, PR revert/pin bản an toàn |
| Workflow dùng branch di chuyển | Những lần chạy tiếp theo có thể bị ảnh hưởng diện rộng | Khóa branch/pin, dừng workflow, kiểm tra run |
| SDK được lockfile pin | Repo/image nào chứa version lỗi | Update dependency, rebuild, redeploy |
| Plugin chạy trong scaffolder | Các operation gọi plugin với quyền liên quan | Disable plugin, revoke credential, audit side effects |
| Runtime platform API | Consumers đang gọi API trực tiếp | Rollback/canary phía provider, bảo vệ tương thích |

## 19. Đo hiệu quả quản lý nguồn và quyền dưới góc nhìn sản phẩm

Kiểm soát bảo mật có ích khi đủ chặt để bảo vệ tài nguyên, nhưng vẫn giúp developer hoàn thành lộ trình self-service mà không phải xin quyền lặp đi lặp lại.

| Chỉ số | Cách đo | Điều cần phân tích |
| --- | --- | --- |
| Trusted-source coverage | % operation dùng approved digest và provenance hợp lệ | Có fallback nguồn không kiểm chứng? |
| Template verification failures | Tỷ lệ fail theo digest, signer, version, policy | Lỗi pipeline release hay rủi ro thực? |
| Permission denial rate | DENY/requests hợp lệ, theo rule và template | Form/permission model có gây ma sát? |
| Privilege overgrant | Số action/service identity có quyền rộng hơn hợp đồng | Giảm quyền và tách bước |
| Credential exposure incidents | Sự cố token/secret trong template, logs hoặc artifact | Cần sửa ở source, runner hay process |
| Time to first safe repository | Từ request đến repo qua các guardrail bắt buộc | Ảnh hưởng DX của verification/auth |
| Sandbox escape / blocked attempts | Test/telemetry phát hiện hành động vượt phạm vi | Độ hiệu quả của isolation |
| Template revocation lead time | Từ phát hiện rủi ro đến ngăn chạy mới | Khả năng phản ứng |
| Remediation coverage | % consumers bị ảnh hưởng đã xác minh được sửa | Khoảng cách giữa template fix và fleet fix |
| False-positive / exception age | Các deny hợp lệ, ngoại lệ tồn đọng | Chất lượng policy và luồng hỗ trợ |

Không gắn user email/token hoặc request payload làm **metric label** có cardinality cao; dùng ID/rule được kiểm soát và audit có phân quyền. Có thể phỏng vấn developer sau một số lần bị deny để xem họ có hiểu lý do, quyền yêu cầu và đường tự khắc phục không.

**Một guardrail tốt** trả lỗi theo field và rule, chỉ rõ quyền thực sự còn thiếu, cung cấp lộ trình xin quyền chính thức và không yêu cầu lập trình viên chạy lệnh thủ công có đặc quyền để “vượt qua” platform.

## 20. Tình huống thực hành: cho phép `team-checkout` tạo `orders-api` an toàn

**Bối cảnh:** Developer thuộc nhóm Checkout chọn `node-http-service@2.3.0` trong portal. Template có ba hành động: render source, tạo private repo trong `example-org` và đăng ký catalog. Tạo database production không thuộc golden path này.

### Thiết kế trước khi chạy

**Bước 1 — Nguồn tin cậy.** Portal chỉ hiển thị version được duyệt. Self-service API lấy `templateId` và `version`, resolve digest và metadata signer qua registry, kiểm chứng đúng artifact trước khi render. Caller không được gửi URL Git ngoài registry làm nguồn thay thế.

**Bước 2 — Input và identity.** API xác thực người gọi, kiểm tra membership/ủy quyền với `group:default/team-checkout`. `serviceName=orders-api` phải hợp lệ theo naming schema; kiểm tra trùng tên và quota tại điểm tạo.

**Bước 3 — Tạo execution plan.** Kế hoạch chỉ có `renderSkeleton`, `repository.create`, `repository.configure` và `catalog.register`. Mọi hành động nằm trong capabilities đã approved; môi trường production hoặc quyền xóa repo không có trong kế hoạch.

**Bước 4 — Render cô lập.** Runner tải artifact đã kiểm chứng, render dưới workspace riêng, không dùng token provider cho bước render. Các file được scan placeholder/secret và kiểm tra cú pháp; input không thể thoát output root hoặc chạy lệnh tùy ý.

**Bước 5 — Cấp repo bằng quyền hẹp.** Provisioning action dùng credential ngắn hạn chỉ có quyền cần thiết trong `example-org`. Repository được tạo private và áp policy branch. Operation ghi repository ID/URL thực tế; retry cùng idempotency key không tạo repo thứ hai.

**Bước 6 — Catalog.** Action đăng ký entity `orders-api` với owner đã xác thực. Nếu catalog thất bại, operation là `PARTIAL_FAILURE`, lưu repo đã có và chỉ retry bước cần thiết.

**Bước 7 — Bàn giao.** Portal trả repository URL, catalog ref, pipeline link có thật và trạng thái theo output contract. Audit giữ template digest, action versions, requester, policy decisions và provider results.

**Bước 8 — Theo dõi sau tạo.** Khi template mới được phát hành hoặc phát hiện nguồn cũ có rủi ro, inventory tìm `orders-api` theo lineage và ref đang dùng; Platform Team đề xuất bản sửa, Service Owner review/deploy theo quyền.

### Ví dụ kết quả API (dữ liệu minh họa)

~~~json
{
  "operationId": "op-8127",
  "status": "READY",
  "template": {
    "id": "node-http-service",
    "version": "2.3.0",
    "verifiedDigest": "sha256:<actual-digest>"
  },
  "resources": {
    "repositoryUrl": "https://github.com/example-org/orders-api",
    "catalogRef": "component:default/orders-api"
  },
  "policy": {
    "decision": "ALLOW",
    "version": "repo-policy-v5"
  }
}
~~~

`READY` chỉ hợp lệ nếu **mọi bước bắt buộc của contract đã đạt**. Các link/digest ở đây không có thật; production phải lấy từ provider, không dựng string rồi mặc định thành công.

### Câu hỏi thảo luận

1. Nếu một template đã được ký nhưng người ký không thuộc đội phát hành được phê duyệt, có nên chạy không? Vì sao?
2. Tại sao quyền dùng template và quyền tạo database production là hai quyết định riêng?
3. Vì sao action `run:shell` có mức rủi ro khác action `repository.create` với scope cố định?
4. Khi Git tag của template bị dịch chuyển sau review, kiểm soát nào đảm bảo worker vẫn dùng đúng nguồn?
5. Nếu token provider bị lộ trong log, ngoài rotate token cần điều tra những tài nguyên và operation nào?
6. Nếu CI repo mới có `contents: read` nhưng bước deploy yêu cầu OIDC, nên tổ chức quyền thế nào?
7. Template an toàn nhưng một developer cố tạo resource cho nhóm khác: ranh giới nào phải chặn?
8. Một template đã bị revoke nhưng đã tạo 50 repo: phải phân biệt ngừng tạo mới với remediation repo cũ như thế nào?

## 21. Checklist nghiệm thu nguồn tin cậy và quyền thực thi

### Trước khi công bố template

- [ ] Template có ID, owner, version, nguồn chính thức, commit/digest và trạng thái phê duyệt.
- [ ] Publish qua PR/review và pipeline có identity phù hợp; có provenance/chữ ký theo policy của tổ chức.
- [ ] Registry kiểm chứng artifact, publisher và revision, không tin tag trôi hoặc URL tùy ý.
- [ ] Mỗi action/plugin có contract, owner, version, capabilities, timeout, idempotency và điều kiện revoke.
- [ ] Render và execution tách quyền phù hợp; runner tạm, filesystem/network/credential giới hạn.
- [ ] Schema/renderer xử lý input theo ngữ cảnh, không cho input trở thành code/command/path nguy hiểm.
- [ ] Không hard-code secret trong skeleton, CI, tài liệu, output hoặc audit.
- [ ] CI/CD của repo được sinh có quyền tối thiểu và hành động publish/deploy được bảo vệ.
- [ ] Policy backend và provider/admission enforce quyền thật, không chỉ lint YAML.
- [ ] Có test nguồn giả mạo, signer sai, digest lệch, injection, overgrant, timeout và retry.

### Trước và sau một operation tạo dịch vụ

- [ ] Người gọi đã được xác thực; owner team, quota, environment và data policy được đối chiếu.
- [ ] Template version được resolve thành immutable digest và kiểm chứng ở thời điểm sử dụng.
- [ ] Execution plan chỉ gồm actions nằm trong capabilities được duyệt và phạm vi request cho phép.
- [ ] Credential được cấp theo bước, thời hạn ngắn; không bị lưu vào repo hoặc log.
- [ ] Resource IDs và trạng thái được đọc lại từ provider; retry không tạo trùng tài nguyên.
- [ ] Audit liên kết operation ID, requester, template digest, action, policy và provider results.
- [ ] Khi phát hiện rủi ro có cách revoke release, tắt action, thu hồi credential và inventory consumers.
- [ ] Developer nhận thông báo đủ cụ thể và đường khắc phục khi policy từ chối.

**Một project template đáng tin cậy phải có nguồn được xác minh và quyền thực thi phù hợp với từng request.** Trong một Internal Developer Platform được vận hành như sản phẩm nội bộ, lớp tin cậy đó cho phép developer tạo dịch vụ và tài nguyên nhanh qua self-service API, đồng thời giới hạn tác động của template lỗi, nguồn giả mạo, tham số độc hại hoặc quyền quá rộng. Giá trị của golden path không chỉ nằm ở việc khởi tạo thành công, mà còn ở khả năng chứng minh **đúng mã đã được chạy, đúng người đã yêu cầu và đúng hành động đã được phép**.
