# Quản lý registry, quyền xuất bản và quyền tải artifact

Một developer vừa hoàn tất thay đổi trong <code>booking-api</code>. Pipeline CI chạy kiểm thử thành công, tạo OCI image và chuẩn bị phát hành sang staging. Câu hỏi tiếp theo không chỉ là “image nằm ở đâu?”, mà còn là: **ai được xuất bản nó, ai được tải về, ai được thay thế tag, môi trường nào được phép chạy digest này, và làm cách nào chứng minh artifact tải xuống đúng với artifact đã kiểm chứng?**

Trong một **Internal Developer Platform (IDP)**, artifact registry là điểm giao giữa **build**, **software supply chain** và **runtime deployment**. Cấu hình sai có thể gây tác động lớn: một workflow từ pull request chưa đáng tin ghi đè image production, một team đọc package riêng của team khác, một cluster dùng chung credential có quyền rộng, hoặc hệ thống dọn dẹp xóa mất bản image cần rollback.

Bài thuộc chương **Phân phối phần mềm** trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mục tiêu module là thiết kế IDP như sản phẩm nội bộ giúp developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua golden path, kết hợp service catalog, template, self-service API, chính sách bảo vệ, vận hành nền tảng và phép đo trải nghiệm nhà phát triển. Ở đây, chúng ta thiết kế **registry như một platform product có hợp đồng và ranh giới quyền rõ** thay vì một địa chỉ server để ai cũng có thể push/pull tùy ý.

Các kiểu đối tượng, lệnh và endpoint gắn tiền tố <code>idp.example</code> trong bài là **mô hình tham khảo**, không phải API chính thức của OCI registry, Kubernetes hoặc nhà cung cấp cloud. Những hành vi cụ thể phải được xác nhận theo registry, client và runtime thực tế.

> **Nguyên tắc:** Artifact chỉ có thể được coi là sẵn sàng sử dụng khi có **định danh nội dung đáng tin**, **nguồn và bằng chứng phù hợp**, **quyền phân phối chính xác** và **chính sách giữ/xóa kiểm soát được**. Publish thành công không đồng nghĩa mọi người đều được pull, cũng không đồng nghĩa artifact được phép chạy production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của registry trong đường đi **source → build/test → artifact → release → deployment**.
2. Phân biệt **artifact repository**, **namespace**, **registry instance**, **artifact record**, **tag**, **digest** và **release eligibility**.
3. Thiết kế quyền riêng cho **push/publish**, **pull/read**, **promote/copy**, **retag**, **delete**, **manage policy** và **quản trị registry**.
4. Phân biệt danh tính developer, CI workload, CD controller và runtime workload khi cấp credentials.
5. Xác định ranh giới tenant/team/environment và ngăn một principal phát hành hoặc tải artifact ngoài quyền.
6. Thiết lập bất biến artifact, kiểm chứng digest, provenance, SBOM và chữ ký theo chính sách.
7. Thiết kế cách promotion **build once, deploy same artifact** mà không tạo đường phát hành né gate.
8. Xử lý quyền tải ở runtime, token ngắn hạn, credential rotation, cache, mirror và outage.
9. Thiết kế retention, garbage collection, legal hold, replication, audit, backup và khả năng khôi phục.
10. Đo registry reliability, pull success, policy denials, thời gian publish, chi phí và ma sát của developer.
11. Xây dựng kiểm thử âm tính, runbook sự cố và một hành trình tự phục vụ cho <code>booking-api</code>.

## 2. Tình huống xuyên suốt: phát hành booking-api

Giả sử tổ chức có:

- **System** <code>rental-core</code>, **Service** <code>booking</code>, **Component** <code>booking-api</code>, owner <code>team-rentals</code>.
- CI hiện hữu được platform tích hợp, chạy build/test và publish artifact từ protected branch.
- Một registry nội bộ phục vụ OCI images của nhiều team; có thể còn các loại package khác.
- Staging/production dùng CD hoặc GitOps controller triển khai digest xác định.
- Security policy yêu cầu nguồn build đáng tin và evidence phù hợp với môi trường.
- Runtime production phải pull image qua identity được cấp quyền, không dùng CI publish credential.

Một mô hình hành trình:

~~~mermaid
flowchart TD
    DEV["Developer / Source commit"] --> CI["Trusted CI build + tests"]
    CI --> GATE["Build and supply-chain policy"]
    GATE -->|"Allowed"| PUSH["Scoped publishing identity"]
    PUSH --> REG["Artifact registry: repository booking-api"]
    REG --> RECORD["Artifact catalog: digest + evidence"]
    RECORD --> STAGE["Staging release approval"]
    RECORD --> PROD["Production release gate"]
    STAGE --> CD1["CD staging: pull identity"]
    PROD --> CD2["CD production: pull identity"]
    CD1 --> RUN1["Staging workload"]
    CD2 --> RUN2["Production workload"]
    REG --> CD1
    REG --> CD2
~~~

Trách nhiệm cần phân biệt:

- **Developer/team-rentals:** mã nguồn, tests, dependencies và quyết định release trong quyền.
- **Trusted CI:** tạo artifact từ source đã xác minh và publish vào đúng namespace.
- **Registry:** giữ bytes, metadata lưu trữ và cơ chế xác thực/quyền đọc ghi của object.
- **Release service/policy:** quyết định digest nào đủ điều kiện cho staging/production.
- **CD/runtime:** chỉ tải artifact thuộc quyền và đã được phê duyệt, rồi xác nhận rollout.
- **Platform registry operator:** availability, namespace policy, backup, replication, quota, incident và retention.
- **Security owner:** trust root, signing, exception, vulnerability/attestation policy.

Nếu tất cả cùng dùng một tài khoản <code>registry-admin</code>, khó biết ai đã publish, không thu hồi riêng được quyền và toàn bộ ranh giới trên mất ý nghĩa.

## 3. Registry là gì và không phải là gì?

**Artifact registry** là dịch vụ lưu trữ và phân phối artifact có địa chỉ, danh tính, quyền và chính sách vòng đời. Nó có thể lưu container images, OCI artifacts hoặc package theo giao thức khác; không phải registry nào cũng hỗ trợ cùng loại artifact và cùng bộ metadata.

| Đối tượng | Chức năng | Điều không nên suy ra |
| --- | --- | --- |
| **Registry instance/service** | Endpoint lưu trữ, API và control plane quản trị | Không phải một service developer sở hữu |
| **Namespace/project** | Phạm vi tổ chức và policy của artifact | Không nhất thiết cô lập vật lý hoàn toàn |
| **Artifact repository** | Tập các artifact cùng tên logic | Không đồng nghĩa Git repository |
| **Artifact manifest/index** | Mô tả nội dung hoặc các platform variants | Không phải bằng chứng build được tin cậy |
| **Digest** | Content-addressed identity của đối tượng cụ thể | Không tự nói artifact an toàn hay được phép chạy |
| **Tag** | Tên tham chiếu thuận tiện, có thể mutable nếu không khóa | Không mặc nhiên là identity bất biến |
| **Artifact record** | Catalog metadata nối source, build, digest, evidence | Không thay registry làm nguồn lưu bytes |
| **Release record** | Quyết định digest được phép dùng trong phạm vi | Không đồng nghĩa đã deploy |
| **Deployment record** | Intent và observed runtime revision | Không làm artifact thành trusted chỉ vì đã chạy |

Ví dụ biểu diễn image theo registry/repository/tag:

~~~text
registry.internal.example/org-rental/booking-api:release-1.4.0
~~~

Biểu diễn bằng digest:

~~~text
registry.internal.example/org-rental/booking-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
~~~

Đây là các chuỗi **ví dụ**, không phải artifact có thật. Digest định danh một object cụ thể theo giao thức/nội dung. Với image multi-platform, cần xác định digest của **image index** và các manifest thành phần; đừng đánh đồng digest của một platform image với digest của toàn bộ image index.

### 3.1. Ba vấn đề registry cần giải quyết

1. **Integrity:** client nhận được bytes tương ứng với tham chiếu đáng tin.
2. **Access control:** principal có đúng quyền đọc/ghi/delete trên phạm vi đang truy cập.
3. **Distribution and lifecycle:** có thể publish, tìm, pull, giữ, mirror và thu hồi artifact theo hợp đồng.

Build và runtime cũng phải áp dụng policy riêng; một registry không tự đánh giá mọi điều kiện để ứng dụng được chạy production.

### 3.2. Registry khác artifact catalog

Registry xác nhận blob/manifest/digest tồn tại. Catalog mô tả artifact thuộc component nào, được build từ commit/profile nào, ai sở hữu, có report/signature/SBOM nào và release policy nào đã chấp thuận. Cả hai phải **đối soát**, không coi record trong catalog là bằng chứng bytes còn nằm trong registry.

## 4. Mô hình đối tượng và quan hệ

~~~mermaid
erDiagram
    TEAM ||--o{ COMPONENT : owns
    COMPONENT ||--o{ BUILD_RUN : built_in
    BUILD_RUN ||--o{ ARTIFACT_RECORD : produces
    REGISTRY_INSTANCE ||--o{ ARTIFACT_REPOSITORY : hosts
    ARTIFACT_REPOSITORY ||--o{ ARTIFACT_RECORD : stores
    ARTIFACT_RECORD ||--o{ EVIDENCE : attested_by
    ARTIFACT_RECORD ||--o{ RELEASE_RECORD : allowed_by
    RELEASE_RECORD ||--o{ DEPLOYMENT : used_by
    PRINCIPAL ||--o{ REGISTRY_GRANT : receives
    ARTIFACT_REPOSITORY ||--o{ REGISTRY_GRANT : scoped_to
~~~

### 4.1. Những ID cần tách

- <code>componentRef</code>: định danh logic component.
- <code>buildRunId</code>: một lần CI thực thi, có thể retry/rebuild cùng commit.
- <code>artifactRecordId</code>: bản ghi catalog nối artifact và evidence.
- <code>repositoryRef</code>: artifact repository trong registry.
- <code>artifactDigest</code>: định danh nội dung bytes/manifest.
- <code>releaseId</code>: một quyết định sử dụng/promotion.
- <code>deploymentId</code>: một lần rollout tới environment.
- <code>principalRef</code>: workload/user identity được cấp quyền.
- <code>grantId</code>: một quyết định phân quyền có scope và lifecycle.

Một source commit có thể tạo nhiều build run; một build run có thể tạo nhiều artifact (image, migration bundle, chart); một artifact digest có thể phục vụ nhiều release hoặc deployment. Không dùng tag làm primary key của mọi bản ghi.

### 4.2. Một artifact có thể được dùng chung mà không cấp quyền publish chung

Team notification có thể được quyền **pull** một library package do team rentals công bố, nhưng không được **push** phiên bản mới vào namespace của rentals. Việc sử dụng chung cần một **distribution policy**, không tự mở write permission cho consumer.

### 4.3. Chủ sở hữu dữ liệu và operator registry khác nhau

Team platform vận hành registry, nhưng không tự trở thành owner nghiệp vụ của mọi artifact. Team tạo component chịu trách nhiệm chất lượng và lifecycle release; đội security sở hữu tiêu chí trust; operator sở hữu dịch vụ lưu trữ và phục hồi.

## 5. Các hành động cần phân quyền riêng biệt

Một lỗi nghiêm trọng là gộp mọi quyền thành <code>registry:read</code> và <code>registry:write</code> mà không định nghĩa tác động cụ thể.

| Hành động | Ý nghĩa | Ai thường được phép? |
| --- | --- | --- |
| **List/discover** | Tìm repository/tag/metadata | Người được đọc catalog/phạm vi |
| **Pull/read** | Tải manifest, blob, package | CD/runtime, developer được phép |
| **Push/upload** | Tải blob/manifest mới lên repository | Trusted CI publishing identity |
| **Tag/retag** | Thay alias trỏ digest | Trusted release process theo policy |
| **Promote/copy** | Cho phép/copy artifact sang phạm vi khác | Release service được ủy quyền |
| **Delete** | Xóa tag/manifest hoặc yêu cầu cleanup | Lifecycle service/operator theo guardrail |
| **Manage grants** | Cấp/thu hồi quyền đọc/ghi | Registry access controller/administrator được ủy quyền |
| **Manage policy** | Sửa immutability, retention, scanning | Platform/security policy owner |
| **Admin registry** | Cấu hình hệ thống, storage, replication | Operator chuyên trách |
| **Read audit/security evidence** | Điều tra lịch sử và quyết định | Owner/operator/security theo scope |

Một principal có quyền push **không mặc nhiên** có quyền xóa immutable release hay đổi retention. Một runtime có quyền pull **không mặc nhiên** có quyền liệt kê mọi repository.

### 5.1. Quyền tạo repository khác quyền push

Có thể cho developer tự yêu cầu một artifact repository qua template, nhưng **platform provisioner** thực hiện tạo namespace/repository sau kiểm tra owner, naming, tenant và quota. Sau đó, CI workload được cấp quyền push đúng repository. Không cần cấp registry project-admin cho mỗi developer.

### 5.2. Quyền đọc cũng cần policy

Artifact có thể chứa code độc quyền, source maps, symbols, binary nội bộ hoặc thông tin chưa công bố. “Chỉ pull” không phải quyền vô hại. Khi truy cập cross-team, cross-tenant hoặc từ runner/CD bên thứ ba, cần xác định **mục đích, trust boundary và khả năng tái phân phối**.

## 6. Mô hình danh tính: ai publish, ai pull?

Một hành trình an toàn có nhiều identity:

| Principal | Vai trò | Quyền registry điển hình |
| --- | --- | --- |
| **Developer người thật** | Tạo code, yêu cầu build, quan sát | Read trong phạm vi; không mặc định push release |
| **Untrusted PR CI job** | Kiểm tra mã chưa đáng tin | Không có production registry write; pull hạn chế nếu cần |
| **Trusted CI publish job** | Xuất bản artifact sau checks | Push vào repository được chỉ định; không admin |
| **Release/promotion service** | Verify và promote digest | Read source, write/promote vào target được duyệt |
| **CD controller** | Triển khai revision được phép | Read artifact trong environment scope |
| **Runtime/node pull identity** | Kéo layers khi chạy workload | Read đúng repository/scope; không push |
| **Registry operator** | Duy trì storage/service | Admin vận hành theo quy trình |
| **Security verifier** | Kiểm tra evidence/trust | Read metadata/artifact/evidence cần thiết |
| **Incident responder** | Break-glass theo ticket | Quyền tạm thời có scope/audit |

### 6.1. Quyền không được suy ra từ việc biết URL

Biết <code>registry.internal.example/org-rental/booking-api</code> hoặc digest không đồng nghĩa có quyền tải. Registry và mọi cache/mirror có liên quan phải **thực thi authn/authz**; các proxy không nên biến repository riêng thành public chỉ vì cache ở một domain nội bộ.

### 6.2. CI publish identity khác runtime pull identity

Nếu Kubernetes cluster hoặc CD runner giữ credential có thể **push**, việc compromise một workload có thể cho phép thay artifact. Cần tách quyền ngay cả khi các token đều truy cập cùng registry endpoint.

### 6.3. Registry operator không mặc định là developer của các service

Operator cần xử lý hệ thống, quota, replication và incident; quyền đọc nội dung artifact nhạy cảm phải theo nguyên tắc least privilege, logging và separation of duties. Không lấy lý do “sở hữu hạ tầng” để bỏ mọi ranh giới dữ liệu.

## 7. Thiết kế quyền theo scope và điều kiện

Một quyết định phân quyền có thể xem như:

~~~text
ALLOW(action, principal, repository, artifact, context) khi:
  principal được xác thực và còn hiệu lực;
  principal có entitlement cho action tại scope này;
  repository và tenant nằm trong phạm vi hợp lệ;
  environment/trust level đáp ứng chính sách;
  artifact/build provenance đáp ứng gate nếu cần;
  resource lifecycle cho phép thao tác;
  quota/rate-limit/storage policy không bị vi phạm;
  approval/exception có hiệu lực nếu thao tác yêu cầu.

DENY mặc định khi không chứng minh được các điều kiện trên.
~~~

### 7.1. Granularity thường gặp

- Registry instance.
- Project/namespace/tenant.
- Repository.
- Artifact reference/digest.
- Hành động cụ thể: pull, push, delete, manage.
- Context: environment, source trust, CI profile, issuer, expiry, network boundary.

Không phải registry nào cũng có **native per-digest authorization**. Khi backend thiếu capability, IDP có thể tổ chức repository tách biệt, dùng proxy token service hoặc release/promotion flow phù hợp. Phải kiểm thử backend thực tế, không coi một policy document của portal là enforcement.

### 7.2. Quyền tập trung và quyền ở provider phải khớp

IDP có thể nói caller không được push, nhưng CI identity gắn token registry wildcard vẫn có quyền push trực tiếp. Khi đó guardrail chỉ chặn ở UI. Cần đồng bộ entitlement tới registry/token issuer, chạy tests bằng principal thực và phát hiện drift.

### 7.3. Mô hình Grant minh họa

~~~yaml
# Hop dong quyen noi bo, khong phai native registry policy
apiVersion: idp.example/v1
kind: RegistryGrant
metadata:
  id: grant-booking-api-ci-publish
  tenant: org-rental
spec:
  principalRef: workload-identity:org-rental/booking-api-protected-build
  repositoryRef: artifact-repo:org-rental/booking-api
  actions:
    - push
    - pull
  constraints:
    sourceTrust: protected-branch
    buildProfileRef: build-profile:go-http-v3
    maxCredentialTtlMinutes: 30
    deleteAllowed: false
  ownerTeamRef: team:org-rental/team-rentals
status:
  phase: Active
  observedGeneration: 1
  conditions:
    - type: ProviderPolicyApplied
      status: "True"
      reason: RegistryPermissionVerified
~~~

<code>sourceTrust</code> cần được kiểm chứng bằng identity/claims và CI attestation đáng tin, không chỉ một chuỗi do job tự gửi. Các giá trị thời hạn là ví dụ, không phải chuẩn chung.

## 8. Namespace, tenancy và khả năng tách biệt

Một registry dùng chung nhiều team cần **quy ước tên**, **entitlement** và **quota** rõ ràng.

### 8.1. Một naming model ví dụ

~~~text
registry.internal.example/
  org-rental/
    booking-api
    notification-worker
    reporting-job
  org-platform/
    approved-build-tools
    base-images
~~~

Có thể tách theo tenant/team hoặc environment tùy quản trị. Tên path **không tự bảo đảm** cô lập; quyền thật nằm ở registry authz và các lớp hạ tầng.

### 8.2. Các ranh giới cần xem xét

| Ranh giới | Rủi ro | Biện pháp |
| --- | --- | --- |
| **Team** | Team A ghi đè image team B | Repository-scoped publish grant |
| **Tenant/business unit** | Đọc/tải package bí mật | Tenant isolation và read ACL |
| **Environment** | Job dev thay artifact production | Trusted source, promotion gate và scoped target |
| **CI trust level** | Fork PR có token publish | Separate untrusted/trusted jobs |
| **Artifact type** | Package/plugin được phép chạy mà không qua scan phù hợp | Policy theo media type/capability |
| **Network** | Registry endpoint bị expose ngoài vùng cho phép | TLS, network restriction và auth |
| **Storage/capacity** | Một team lấp đầy backend | Quota, alerts, cleanup policy |
| **Operations** | Một user xóa project chung | Admin separation, approval và audit |

### 8.3. Environment-specific repository có cần thiết?

Hai lựa chọn phổ biến:

- **Một repository bất biến, promotion bằng release metadata/entitlement:** staging và production pull cùng digest, không cần copy bytes.
- **Tách repository cho từng trust zone/environment:** promotion có thể copy/replicate artifact đã xác minh từ vùng build sang vùng production, với chính sách quyền mạnh hơn.

Chọn theo khả năng backend, yêu cầu mạng/tuân thủ và mô hình release. Dù tách repository, **build once** vẫn nên giữ: promotion chuyển **cùng nội dung đã xác minh**, không rebuild từ branch. Nếu registry chuyển đổi manifest khiến digest thay, phải đối chiếu nội dung, giải thích identity mới và tạo/xác minh lại evidence phù hợp; không giả định digest xuyên registry luôn giống trong mọi cơ chế copy.

## 9. Luồng xuất bản artifact từ trusted CI

Một luồng publish điển hình:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant CI as Trusted CI
    participant IDP as IDP Access/Policy
    participant REG as Artifact Registry
    participant VERIFY as Verifier/Catalog
    Dev->>CI: Merge protected commit
    CI->>CI: Build + tests + package
    CI->>IDP: Xin publish entitlement theo build identity
    IDP->>IDP: Validate component, branch, profile, policy
    IDP-->>CI: Scoped short-lived credential / token reference
    CI->>REG: Push blobs và manifest
    REG-->>CI: Manifest digest và kết quả publish
    CI->>VERIFY: Test/evidence refs + claimed digest
    VERIFY->>REG: Verify manifest digest/object
    VERIFY->>VERIFY: Check provenance/signature/SBOM policy
    VERIFY-->>IDP: ArtifactRecord Published/Verified
    IDP-->>Dev: Artifact digest, status và diagnostics
~~~

Thứ tự kiểm tra có thể khác: một số policy chỉ cho publish vào **quarantine repository** trước khi scan/verify và sau đó promote; một số scan trên artifact ở build stage rồi push vào trusted repository. Chọn một mô hình **không có cửa bypass** và nêu rõ ý nghĩa <code>Published</code>, <code>Verified</code>, <code>ReleaseEligible</code>.

### 9.1. Publish gate ở những điểm nào?

1. **Admission trước build/publish:** caller/team/component có quyền với repository?
2. **Trusted source:** commit/repository được xác minh, không phải PR không đáng tin.
3. **Build/test quality:** profile và required checks đạt.
4. **Credential issuance:** chỉ CI workload đáng tin có token publish scope hẹp.
5. **Registry enforcement:** token không thể push ngoài namespace/không thể delete.
6. **Post-publish verification:** digest, bytes và evidence được đối chiếu.
7. **Release gate:** policy độc lập quyết định artifact được phép triển khai ở đâu.

Không nên cho developer tự đặt <code>testsPassed: true</code> hoặc <code>signatureVerified: true</code> để tạo artifact record.

### 9.2. Không cho phép “push từ laptop” vào release repository mặc định

Developer có thể build local để debug, nhưng **release namespace** nên chỉ nhận artifact từ trusted pipeline hoặc một cơ chế ngoại lệ đã quản trị. Nếu cần artifact thử nghiệm do developer push, dùng sandbox scope khác với quota/retention rõ; không tự xem chúng tương đương trusted release artifact.

### 9.3. Registry write credential không nên nằm trong source repo

Không commit plaintext token vào Git, không bake vào image và không in trong job logs. Ưu tiên workload identity/token ngắn hạn scoped cho repository/action, hoặc cơ chế credential được tổ chức phê duyệt. Cần rotation/revocation và audit.

## 10. Định danh bất biến: tag, manifest và digest

Các tags như <code>latest</code>, <code>main</code>, <code>staging</code> rất tiện để con người tìm, nhưng có thể thay đổi điểm trỏ.

~~~text
T0: booking-api:staging → digest A
T1: booking-api:staging → digest B
T2: một runtime dùng cache có thể vẫn chạy digest A

Tag giống nhau không chứng minh tất cả workload chạy cùng bytes.
~~~

Để triển khai có thể truy vết, nên resolve và lưu **digest đã được duyệt**.

### 10.1. Quy tắc release tag

- Xác định tag nào **mutable** (ví dụ <code>dev</code>) và tag nào phải **immutable** (ví dụ release tag).
- Kiểm thử registry thực sự enforce immutability; không chỉ viết trong chính sách.
- Một thay đổi alias/tag phải có audit về old digest/new digest.
- Deployment nên pin digest sau khi release policy chấp thuận.
- Nếu registry có quyền xóa tag/manifest riêng, cần hiểu hệ quả GC và cách khôi phục.

### 10.2. Digest chứng minh gì?

Digest cho phép client kiểm tra đối tượng nhận được tương ứng nội dung có địa chỉ đó. Nó **không tự chứng minh**:

- Source commit là commit được review.
- Builder là builder đáng tin.
- Dependencies không có lỗ hổng.
- Test suite đã pass.
- Artifact đã có quyền production.

Những thuộc tính đó cần provenance, test evidence, SBOM, chữ ký/attestation và policy.

### 10.3. Multi-architecture images

Một OCI index có thể trỏ tới nhiều manifests cho <code>linux/amd64</code>, <code>linux/arm64</code>, v.v. Định danh release có thể là digest của **index**, còn runtime sẽ chọn manifest theo platform. Phải kiểm tra rằng tất cả platform được phê duyệt đều có evidence phù hợp; đừng kiểm tra duy nhất một architecture rồi tuyên bố toàn bộ index đáng tin.

## 11. Artifact record và source of truth

Một bản ghi trong catalog có thể như sau:

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRecord
metadata:
  id: artifact-booking-api-build-381
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  artifactType: oci-image
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  build:
    buildRunRef: build-run:org-rental/build-381
    buildProfileRef: build-profile:go-http-v3
  registry:
    repositoryRef: artifact-repo:org-rental/booking-api
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  evidence:
    testReportRefs:
      - test-report:org-rental/booking-api-381
    sbomRef: sbom:org-rental/booking-api-381
    provenanceRef: provenance:org-rental/booking-api-381
    signatureRef: signature:org-rental/booking-api-381
status:
  phase: Published
  lastVerifiedAt: "2026-12-01T08:30:00Z"
  conditions:
    - type: RegistryObjectExists
      status: "True"
      reason: DigestVerified
    - type: ReleasePolicySatisfied
      status: "Unknown"
      reason: PromotionNotEvaluated
~~~

Bản ghi catalog là **projection/quyết định logic**. Chỉ registry thực tế xác nhận object còn tồn tại; verifier mới kết luận evidence/trust đạt; release service quyết định promotion; runtime chứng minh digest được triển khai. Không gộp toàn bộ thành một Boolean <code>available</code>.

### 11.1. Ghi cả giá trị mong muốn và đã quan sát

- **Desired:** build đã yêu cầu publish artifact type X vào repository Y.
- **Effective:** platform chấp thuận target Y, policy của build profile và quota.
- **Observed:** manifest digest D tồn tại và registry xác nhận; chữ ký/evidence được verifier xác nhận riêng.

Nếu pipeline trả success nhưng registry lookup không tìm thấy D, không nên báo <code>Published=True</code> chỉ dựa trên exit code của job.

### 11.2. Một artifact record không thay thế tag history

Giữ audit mapping tag → digest theo thời điểm, biết CI run nào thực hiện và actor nào thay alias. Khi điều tra release, tag hiện tại có thể trỏ tới đối tượng khác so với thời điểm deploy; **deployment record phải lưu digest đã resolve khi thực hiện**.

## 12. Quyền tải artifact khi triển khai và ở runtime

Thường có hai giai đoạn truy cập:

1. **Deployment admission/CD:** xác minh rằng digest được phép dùng cho target environment.
2. **Runtime pull:** node/runtime hoặc workload identity thật tải manifest/layers qua registry theo credentials và network thực tế.

Cả hai cần đúng nhưng **khác nhau**. Một CD controller có thể được quyền đọc metadata mà node runtime lại không được quyền tải image. Kết quả là PR GitOps merged, release approved nhưng pod vẫn <code>ImagePullBackOff</code> hoặc trạng thái tương đương.

### 12.1. Các quyền runtime tối thiểu

| Principal | Nên có | Không nên có |
| --- | --- | --- |
| Staging runtime pull identity | Pull repository/digest được phép cho staging | Push/delete/admin hoặc đọc rộng production |
| Production runtime pull identity | Pull artifact release được phép cho production | Build/publish role, cross-tenant read |
| CD controller | Verify/resolve release and deployment metadata | Registry admin không cần thiết |
| Developer CLI | Pull debug artifacts theo quyền và data policy | Pull mọi image riêng của team khác |
| Shared build runner | Pull trusted base images/dependencies | Pull tất cả release artifacts không thuộc job |

Trong Kubernetes, cơ chế pull có thể do node identity hoặc image pull secret/service account được runtime sử dụng tùy hạ tầng. Không giả định Pod runtime identity luôn tự động là identity thực hiện image pull; cần kiểm tra cách cluster/container runtime lấy credential.

### 12.2. Khi dùng pull secrets

- Secret nằm đúng namespace và scope.
- Không dùng chung một secret wildcard cho toàn bộ cluster nếu có thể tách.
- Rotation phải đồng bộ với workload scheduling và cache.
- Không để plaintext credentials trong manifest GitOps.
- Theo dõi lỗi token hết hạn, scope sai hoặc registry unreachable.
- Kiểm thử pod mới có thể pull khi không có cache sẵn.

Một deployment chạy được trên node đã cache image **không chứng minh** quyền pull hiện tại vẫn hợp lệ. Test trên node sạch hoặc workflow không phụ thuộc cache khi xác minh quyền.

### 12.3. Dùng digest trong deployment

~~~yaml
# Kubernetes Deployment minh hoa, chua bao gom policies/probes
apiVersion: apps/v1
kind: Deployment
metadata:
  name: booking-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: booking-api
  template:
    metadata:
      labels:
        app: booking-api
    spec:
      containers:
        - name: booking-api
          image: registry.internal.example/org-rental/booking-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - containerPort: 8080
~~~

Manifest này không thể tự bảo đảm digest được ký đúng hay authorization phù hợp. CD/admission và registry cần kiểm tra quyền, attestations và runtime thực tế.

## 13. Phát hành và promotion không đồng nghĩa mở quyền push

Hành trình mong muốn:

~~~mermaid
flowchart LR
    CI["Trusted CI"] --> BUILD["Build/test image D"]
    BUILD --> PUB["Publish D vào build repository"]
    PUB --> VERIFY["Verify digest + evidence"]
    VERIFY --> STAGE["Allow staging deployment of D"]
    STAGE --> TEST["Staging smoke/contract checks"]
    TEST --> PROD["Production promotion approval for D"]
    PROD --> PULL["Production runtime pull D"]
~~~

Một promotion chỉ nên thay đổi **eligibility/phạm vi phân phối** của artifact đã được xây dựng và xác minh. Không cần cấp quyền push production cho developer hoặc rebuild lại image chỉ vì môi trường khác.

### 13.1. Hai kiểu promotion

**Policy-based promotion:** một immutable repository chứa digest D; release service tạo record “D đủ điều kiện production”, CD được phép pull và chạy D khi có approval.

**Copy-based promotion:** artifact D được copy/mirror từ build/trust zone sang target registry/repository. Promotion service phải verify source D, bytes/manifest ở target, và evidence phù hợp. Nếu image rewrite hoặc compression làm digest khác, phải có **mapping và chứng cứ tương đương đã xác thực**, không báo cùng digest nếu không đúng.

### 13.2. Mức trust tăng theo bước

Một artifact không nên được gắn <code>production-eligible</code> chỉ vì tag <code>prod</code> tồn tại. Release service phải kiểm tra:

- Approved source commit và trusted build identity.
- Bài test/evidence bắt buộc gắn đúng artifact.
- Signature/provenance được xác thực theo trust policy.
- Vulnerability/license gate theo service class/environment.
- Deployment target/owner và approval hợp lệ.
- Artifact còn tồn tại, digest không thay và không bị revoke/quarantine.

### 13.3. Nếu policy thay đổi sau release?

Một digest từng đủ điều kiện có thể không còn đạt khi phát hiện vulnerability hoặc signing identity bị revoke. Hệ thống cần **reevaluate eligibility** và có quy trình thông báo/incident phù hợp; không tự xóa ngay artifact đang chạy production khi chưa đánh giá khả năng phục hồi và tác động.

## 14. SBOM, provenance, signature và verification

Đây là bốn khái niệm liên quan nhưng không thể thay nhau.

| Bằng chứng | Câu hỏi giúp trả lời | Điều nó không tự chứng minh |
| --- | --- | --- |
| **SBOM** | Thành phần/dependency nào có trong phạm vi quét? | Không có lỗ hổng |
| **Provenance** | Ai/engine nào đã build, từ inputs nào? | Builder đó tự động đáng tin |
| **Signature** | Ai ký digest hoặc statement? Có toàn vẹn không? | Chính sách có chấp nhận signer ấy không |
| **Test report** | Suite nào đã chạy và kết quả gì? | Những suites chưa chạy đã đạt |
| **Vulnerability scan** | Những lỗ hổng nào được tool phát hiện tại thời điểm quét? | Không còn rủi ro chưa biết |
| **Release decision** | Artifact được dùng ở scope nào theo policy nào? | Runtime đã deploy thành công |

### 14.1. Một attestation subject minh họa

~~~json
{
  "subject": {
    "name": "registry.internal.example/org-rental/booking-api",
    "digest": {
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    }
  },
  "predicate": {
    "sourceRef": "repository:org-rental/booking-api",
    "commit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
    "builderIdentity": "ci-builder:org-rental/trusted-pool",
    "profile": "build-profile:go-http-v3",
    "buildRunRef": "build-run:org-rental/build-381"
  }
}
~~~

Đây là representation tối giản **không phải định dạng attestation chuẩn hoàn chỉnh**. Trong thực tế, cần định dạng được hệ thống hỗ trợ, issuer/trust root, signature validation, subject digest, builder identity và chính sách kiểm chứng.

### 14.2. Chữ ký phải được kiểm tra tại nơi ra quyết định

Ký ở CI nhưng không verify khi promotion/deploy không đủ. Ngược lại, để từng developer tự đánh giá signature thủ công là ma sát không cần thiết. IDP nên cung cấp **policy-driven verification** có mã lỗi và hướng sửa.

### 14.3. Quarantine và revocation

Nếu một artifact bị phát hiện không đáng tin, có thể:

1. Đánh dấu <code>Quarantined</code> trong release policy/catalog.
2. Ngăn **promotion/deployment mới** và chặn pull nếu chính sách yêu cầu/có khả năng thực thi.
3. Tìm deployment đang dùng digest, phân loại mức độ rủi ro.
4. Tổ chức thay thế bằng digest đã kiểm chứng và kiểm tra rollback.
5. Chỉ xóa bytes khi dependency/retention/forensic policy cho phép.

Không giả định đổi một cờ trong catalog lập tức chặn mọi runtime pull, đặc biệt nếu image đã được cache. Cần đối soát cả registry enforcement lẫn deployment/runtime policy.

## 15. Credential lifecycle: phát hành, sử dụng, thu hồi

Registry access cần được quản lý như một sản phẩm quyền với vòng đời đầy đủ.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Authorized: Policy approved
    Authorized --> Issued: Credential generated
    Issued --> Active: Access verified
    Active --> Expiring: TTL nearing end
    Expiring --> Active: Rotated
    Active --> Revoked: Explicit revocation
    Expiring --> Expired: TTL elapsed
    Revoked --> [*]
    Expired --> [*]
    Requested --> Denied: Policy violation
~~~

### 15.1. Những thuộc tính của một credential

- Principal/issuer/audience.
- Repository/namespace scope.
- Actions: read/pull, push, delete nếu thật sự cần.
- TTL và rotation/revocation mechanism.
- Source identity claim: trusted CI, workload, user.
- Thời điểm và người cấp, policy version.
- Audit reference và cảnh báo bất thường.

Tùy registry, có thể dùng IAM, workload federation, token service, robot accounts hoặc credentials dài hạn có kiểm soát. Không áp đặt một cơ chế cho mọi nhà cung cấp khi capability khác nhau.

### 15.2. Token service không nên bỏ qua scope của repository

Với OCI Distribution/registry auth, việc trao đổi credential/token có thể dựa trên resource scope và challenge. Thiết kế authorization server phải xác minh quyền thực **ở từng scope được yêu cầu**, không tin client gửi <code>repository:org-rental/*:push</code> và tự cấp như vậy.

### 15.3. Rotation khi có nhiều runtime

Thay token trong secret store **chưa đủ** nếu node hoặc CI runner còn dùng credential cũ. Quy trình rotation cần:

1. Tạo credential mới theo đúng scope.
2. Cập nhật nơi phân phối secret/identity.
3. Kiểm tra job và pod mới pull thành công.
4. Thu hồi credential cũ trong thời gian chuyển đã phê duyệt.
5. Kiểm tra logs/metrics để phát hiện principal còn dùng token cũ.
6. Audit kết quả và xử lý cache/credential leak.

Không để credential mới ở log kiểm thử. Việc xác nhận nên dựa trên quyền/pull success và telemetry đã lọc bí mật.

## 16. Self-service API cho quyền registry

Portal và template không nên buộc developer thao tác trực tiếp console admin để xin repository hoặc pull credential. Một bộ endpoint giả định:

~~~http
POST /api/v1/artifact-repositories
POST /api/v1/registry-grants
POST /api/v1/registry-grants/{grantId}:revoke
GET  /api/v1/artifact-repositories/{repositoryId}
GET  /api/v1/artifacts/{artifactRecordId}
POST /api/v1/releases:promote
GET  /api/v1/operations/{operationId}
~~~

Những đường dẫn này chỉ minh họa API IDP, không phải OCI Distribution API thật.

### 16.1. Request tạo repository logic

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRepositoryClaim
metadata:
  name: booking-api
spec:
  componentRef: component:org-rental/booking-api
  productRef: platform-product:org-rental/oci-registry-standard
  visibility: private
  retentionClass: service-release
  expectedArtifactTypes:
    - oci-image
~~~

IDP xác minh component/owner, tenant, class, quota, naming và capability; controller tạo mapping trong registry. Developer **không chọn** tùy ý provider admin account, storage bucket hoặc encryption keys.

### 16.2. Request grant read-only cho runtime

~~~json
{
  "principalRef": "workload-identity:org-rental/staging-booking-puller",
  "repositoryRef": "artifact-repo:org-rental/booking-api",
  "actions": ["pull"],
  "environmentRef": "environment:org-rental/staging",
  "reason": "Triển khai booking-api staging"
}
~~~

Server phải xác minh principal thực sự thuộc environment/component và quyền của caller. Một service owner không tự được cấp quyền vào bất kỳ runtime principal nào chỉ bằng cách gõ ref.

### 16.3. Phản hồi bất đồng bộ

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-registry-grant-02

{
  "operationId": "op-registry-grant-02",
  "grantId": "grant-staging-booking-pull",
  "phase": "Provisioning",
  "links": {
    "operation": "/api/v1/operations/op-registry-grant-02",
    "grant": "/api/v1/registry-grants/grant-staging-booking-pull"
  }
}
~~~

**Accepted không phải Active.** Controller phải xác nhận backend policy/token delivery đã có hiệu lực. Client theo dõi operation/grant status và test pull ở phạm vi an toàn nếu product contract yêu cầu.

### 16.4. Đừng trả plaintext token trong resource status

Nếu hệ thống có bước cấp credential cho machine, nên dùng cơ chế trao đổi bảo mật và token reference có thời hạn, không đưa token vào response catalog/logs dài hạn. Status chỉ mô tả quyền và nguồn kiểm chứng, không chứa bí mật.

## 17. Error taxonomy và hướng xử lý

Một API tốt trả mã lỗi dễ phân biệt để developer biết sửa quyền, sửa source hay cần platform hỗ trợ.

| Code minh họa | Khi nào gặp | Retry/next action |
| --- | --- | --- |
| <code>REPOSITORY_NOT_FOUND</code> | Repository không tồn tại hoặc không hiển thị được theo policy | Kiểm tra ref/permission; không lộ existence nếu trái quyền |
| <code>PULL_NOT_AUTHORIZED</code> | Principal không có read grant | Xin entitlement đúng scope |
| <code>PUBLISH_NOT_AUTHORIZED</code> | CI/user không có push grant | Dùng trusted workflow hoặc xem role |
| <code>UNTRUSTED_BUILD_IDENTITY</code> | Job đến từ source/trust level không được phép | Chạy protected build |
| <code>ARTIFACT_TAG_IMMUTABLE</code> | Cố overwrite protected tag | Tạo release tag mới |
| <code>ARTIFACT_DIGEST_MISMATCH</code> | Dữ liệu/evidence không khớp digest | Chặn, điều tra integrity |
| <code>ARTIFACT_QUARANTINED</code> | Digest bị policy chặn | Xem security remediation |
| <code>RELEASE_POLICY_BLOCKED</code> | Chưa đủ evidence/approval | Xem violations và next actions |
| <code>REGISTRY_QUOTA_EXCEEDED</code> | Storage/bandwidth quota vượt giới hạn | Cleanup an toàn hoặc xin quota |
| <code>TOKEN_EXPIRED</code> | Credential hết hạn | Rotate/exchange token |
| <code>REGISTRY_RATE_LIMITED</code> | Quá hạn mức request | Backoff, tối ưu pulls |
| <code>REGISTRY_UNAVAILABLE</code> | Service/backend lỗi | Retry có giới hạn, platform incident |
| <code>PUBLISH_RESULT_UNKNOWN</code> | Timeout sau upload, không biết commit thành công chưa | Read/HEAD digest trước retry |
| <code>ARTIFACT_NOT_REPLICATED</code> | Target registry/mirror chưa có digest | Theo replication status, không deploy sớm |
| <code>RETENTION_HOLD_ACTIVE</code> | Artifact không được xóa | Xem deployment/hold references |
| <code>CROSS_TENANT_ACCESS_DENIED</code> | Scope tenant không hợp lệ | Xem sharing workflow và approval |

Các mã là **đề xuất**, không phải chuẩn HTTP. Mapping HTTP cần nhất quán: 401 khi chưa xác thực hợp lệ, 403 khi bị từ chối (hoặc 404 để tránh lộ sự tồn tại), 409 cho xung đột, 422 cho dữ liệu hợp lệ cú pháp nhưng vi phạm ràng buộc, 429 cho rate limit, 5xx cho lỗi backend phù hợp.

### 17.1. Error envelope minh họa

~~~json
{
  "error": {
    "code": "PUBLISH_NOT_AUTHORIZED",
    "category": "authorization",
    "message": "Build identity chưa được phép xuất bản vào repository yêu cầu.",
    "retryable": false,
    "repositoryRef": "artifact-repo:org-rental/booking-api",
    "fieldErrors": [
      {
        "path": "publish.repositoryRef",
        "reason": "WRITE_SCOPE_NOT_GRANTED"
      }
    ],
    "nextActions": [
      {
        "action": "USE_TRUSTED_BUILD_PROFILE",
        "label": "Xuất bản bằng trusted CI workflow đã đăng ký"
      }
    ],
    "requestId": "req-registry-381"
  }
}
~~~

Trả thông tin đủ sửa lỗi nhưng không tiết lộ registry secrets, danh sách repository của tenant khác hay cấu hình bảo mật nội bộ.

### 17.2. Pull lỗi có thể thuộc nhiều lớp

Một pod không kéo được image có thể do:

1. Tag/digest không tồn tại.
2. Runtime identity thiếu quyền.
3. Token hết hạn hoặc imagePullSecret không được phân phối.
4. DNS/TLS/network path lỗi.
5. Registry outage hoặc rate limiting.
6. Image architecture không phù hợp node.
7. Admission policy chặn chữ ký/provenance.
8. Manifest/index không tương thích với container runtime.

Không mặc định mọi <code>ImagePullBackOff</code> là “sai password”. Runbook cần đọc event có kiểm soát, registry logs, policy decision và artifact digest.

## 18. Retention, tag cleanup và garbage collection

Artifact storage không vô hạn, nhưng xóa nhầm một image đang chạy hoặc bản rollback có thể làm sự cố kéo dài.

### 18.1. Các loại reference cần kiểm tra trước khi xóa

- Deployment đang dùng digest.
- Release đang được phê duyệt cho staging/production.
- Artifact thuộc rollback candidate trong cửa sổ hỗ trợ.
- Incident/forensic hold, compliance/legal hold.
- SBOM, signature/provenance và test evidence phải giữ theo chính sách.
- Replication target hoặc mirror chưa hoàn tất.
- Artifact được các team khác tiêu thụ hợp pháp.
- Image index và các child manifests/layers cần được giữ nhất quán.

### 18.2. Tag xóa chưa chắc bytes đã được xóa

Một số registry sử dụng content-addressed blob store và garbage collection riêng. Xóa tag không đồng nghĩa mọi manifest/layer đã biến mất; ngược lại, GC sai có thể loại bỏ content còn cần bởi reference khác. Cần hiểu semantics của provider thực tế và kiểm thử trong sandbox trước khi tự động hóa cleanup.

### 18.3. Retention class theo mục đích

| Class minh họa | Artifact | Quy tắc cần công bố |
| --- | --- | --- |
| **Ephemeral PR** | Artifact cho build thử nghiệm | TTL ngắn, không dùng cho production |
| **CI candidate** | Build từ branch nhưng chưa release | Giữ cho điều tra trong cửa sổ hợp lý |
| **Staging release** | Artifact đã được thử staging | Giữ theo rollout/rollback requirements |
| **Production release** | Digest đã deploy/eligible production | Giữ theo lifecycle, audit và rollback |
| **Security hold** | Artifact liên quan incident | Không GC khi hold còn hiệu lực |
| **Shared dependency** | Base image/library dùng nhiều team | Kiểm tra reverse dependencies trước delete |

Không đưa ra ngày TTL cố định mà không có yêu cầu sản phẩm và pháp lý. Với artifact production, kiểm tra **real references và retention policy** quan trọng hơn tuổi tính từ tag.

### 18.4. Delete workflow có chặn bảo vệ

~~~mermaid
flowchart TD
    ASK["Delete/GC candidate"] --> AUTH["Kiểm tra quyền và class"]
    AUTH --> REFS["Truy catalog + registry + runtime references"]
    REFS --> HOLD{"Còn deployment, rollback, hold hoặc consumer?"}
    HOLD -->|"Có"| BLOCK["Blocked + reason + owner"]
    HOLD -->|"Không"| MARK["Mark eligible + grace period"]
    MARK --> VERIFY["Đối soát refs lần cuối"]
    VERIFY --> SAFE{"Không còn reference?"}
    SAFE -->|"Không"| BLOCK
    SAFE -->|"Có"| DELETE["Delete/GC theo provider contract"]
    DELETE --> OBS["Verify removal + audit/tombstone"]
~~~

Một hệ thống có nhiều registry replicas cần kiểm tra trạng thái replication và khả năng khôi phục trước khi cleanup; “không thấy tag trên một node” chưa đủ kết luận artifact an toàn để xóa.

## 19. Replication, mirror và phân phối đa vùng

Một registry trung tâm có thể tạo độ trễ hoặc điểm lỗi đối với cluster ở vùng khác. Mirror/replication giúp tăng hiệu năng và khả năng sẵn sàng, nhưng cũng tạo bài toán nhất quán và quyền.

### 19.1. Source và replica

- Xác định **authoritative source** của artifact và policy release.
- Định nghĩa replica read-only hay cho phép publish trong tình huống đặc biệt.
- Không cấp write hai chiều tùy tiện khi chưa có conflict resolution.
- Giữ mapping digest và metadata đủ để xác minh artifact trên replica.
- Đồng bộ security policy, visibility, entitlement và quarantine.
- Theo dõi replication lag và condition cho từng digest cần triển khai.

### 19.2. Không coi “đã release” là “đã tới mirror”

~~~yaml
# Status phan phoi artifact, minh hoa
artifactRef: artifact:org-rental/artifact-booking-api-build-381
sourceRegistryRef: registry:org-rental/primary
targetRegistryRef: registry:org-rental/production-region-b
status:
  phase: Replicating
  conditions:
    - type: SourceVerified
      status: "True"
    - type: TargetDigestAvailable
      status: "False"
      reason: ReplicationPending
    - type: TargetSignatureVerified
      status: "Unknown"
      reason: AwaitingArtifact
~~~

Nếu production runtime nằm ở target region, deployment không nên báo Ready trước khi target có digest và quyền pull hợp lệ. Tuy nhiên có thể có fallback theo policy nếu runtime được phép pull từ source; cần ghi rõ network và trust constraints.

### 19.3. CDN/cache không tự giải quyết authz

Một caching proxy có thể tối ưu pull layers lặp lại, nhưng phải tôn trọng cache keys và quyền. Không để private artifact được trả cho caller thiếu quyền chỉ vì content tồn tại trong cache. Nếu sử dụng shared cache, cần xem xét cách xử lý authentication ở manifest/metadata, thông tin tenant và cache invalidation.

### 19.4. Di chuyển registry backend

Khi đổi provider registry, developer-facing <code>ArtifactRecord</code> và component ID có thể giữ nguyên nếu contract không đổi, nhưng runtime image references và distribution endpoints có thể cần thay đổi. Phải kiểm chứng digest/evidence, kéo thử từ target, đảm bảo retention và rollback, rồi cutover identity/authority. Đừng chỉ thay DNS mà chưa thử auth và manifest compatibility.

## 20. Availability, backup và khôi phục registry

**Registry outage** có thể ảnh hưởng build/publish, rollout mới và autoscaling/cluster rescheduling; workload đã chạy có thể tiếp tục phục vụ nếu không cần pull lại. Tác động phải đánh giá theo loại hành động.

### 20.1. Những điều cần bảo vệ

- Artifact blobs/manifests và metadata cần để resolve.
- Repository/name/digest mappings.
- Access policies và identity configuration.
- Tag history, release records và audit logs.
- SBOM/provenance/signature references và trust policies.
- Replication configuration, backup snapshots và recovery procedures.

### 20.2. Tối thiểu một recovery drill

Một bài diễn tập có thể mô phỏng:

1. Primary registry không truy cập được.
2. Kiểm tra những deployment hiện chạy, scale-out nào cần pull.
3. Failover theo quy trình đã công bố, không mở anonymous pull.
4. Xác minh digest D từ replica; kiểm tra quyền và chữ ký.
5. Thực hiện rollout test ở staging qua new endpoint.
6. Khôi phục primary và đối soát consistency.
7. Ghi thời gian, điểm nghẽn và artifact bị thiếu.

Không khẳng định có DR chỉ vì có backup tồn tại. Phải kiểm chứng **restore và pull thực** theo mục tiêu recovery của sản phẩm.

### 20.3. Đường emergency không được vô hiệu hóa guardrail âm thầm

Trong incident, có thể cần tạm tăng quyền, chuyển mirror hoặc dùng break-glass credential. Mọi ngoại lệ phải có scope, owner, phê duyệt phù hợp, thời hạn, audit và cơ chế thu hồi; không cấp công khai quyền push production để “giải quyết nhanh”.

## 21. Audit, truy vết và forensics

Khi một digest bất thường xuất hiện trong production, cần trả lời:

- Ai/identity nào yêu cầu build?
- Trusted CI run nào publish manifest?
- Source commit, profile/toolchain và pipeline version?
- Artifact được ký/xác minh bởi ai, theo trust policy nào?
- Tag alias đã thay đổi bao nhiêu lần?
- Release/promotion nào cho phép production?
- CD controller nào deploy digest, lúc nào, ở đâu?
- Runtime nào đã pull, bằng principal và quyền gì (nếu backend có dữ liệu)?
- Artifact có bị rotate/quarantine/revoke hay xóa sau đó không?

### 21.1. Một audit record minh họa

~~~json
{
  "eventType": "ArtifactPublished",
  "timestamp": "2026-12-01T08:30:00Z",
  "actor": "workload-identity:org-rental/booking-api-protected-build",
  "onBehalfOfTeam": "team:org-rental/team-rentals",
  "artifactRepositoryRef": "artifact-repo:org-rental/booking-api",
  "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "buildRunRef": "build-run:org-rental/build-381",
  "policyVersion": "registry-publish-policy-v3",
  "decision": "Allowed",
  "requestId": "req-build-381"
}
~~~

Audit nên có **correlation IDs** giữa IDP, CI, registry, release và CD; không ghi credentials, plaintext tokens hoặc private application data vào log.

### 21.2. Phân quyền đọc audit

Audit liên quan các security incidents có thể chứa IP, service identity và workflow metadata nhạy cảm. Cần policy cho developer xem phần họ sở hữu, operator/security xem phạm vi phục vụ điều tra, và ghi lịch sử những ai truy cập dữ liệu quan trọng theo quy định.

### 21.3. Audit không thay trạng thái hiện tại

Một event <code>Published</code> hôm qua không chứng minh artifact còn được giữ hôm nay. Trạng thái hiện tại cần registry readback; audit giúp truy vết lịch sử.

## 22. Chia sẻ artifact giữa nhiều team

Một platform product có thể cung cấp **approved base images**, packages hoặc build tools cho nhiều team. Cần phân biệt **owner publish** với **nhóm tiêu thụ**.

~~~mermaid
flowchart TD
    OWNER["Platform base-image owner"] --> REPO["approved-base-images repository"]
    REPO --> B1["Pull grant: booking-api CI"]
    REPO --> B2["Pull grant: notification CI"]
    REPO --> B3["Pull grant: reporting CI"]
    B1 --> BUILDA["Trusted build profile A"]
    B2 --> BUILDB["Trusted build profile B"]
    B3 --> BUILDC["Trusted build profile C"]
~~~

Các consumer được pull base image theo policy, nhưng không được retag hoặc push bản mới vào namespace owner. Nếu image bị phát hiện vulnerability, owner thông báo thông qua catalog dependency graph và cung cấp bản thay thế; các team phải rebuild artifact của mình theo quy trình.

### 22.1. Phạm vi read access và data sensitivity

Một shared library có thể phân phối cho toàn bộ tổ chức, nhưng một package nội bộ chứa proprietary schemas hoặc source maps có thể cần allowlist. Policy đọc nên gắn với **purpose, data classification và tenant**, không áp một giá trị <code>visibility=internal</code> vô điều kiện cho mọi thứ.

### 22.2. Đường yêu cầu access

Consumer owner gửi <code>RegistryGrant</code> với repository, action pull, principal và purpose. Server kiểm tra:

- Owner của repository cho phép phân phối không?
- Principal có thuộc service/tenant hợp lệ?
- Artifact type và môi trường có phù hợp?
- Có approval của owner/security khi cần?
- Access có thời hạn/quota không?
- Provider policy đã được cập nhật/quan sát?

Nếu quyền hết hạn, cần thu hồi mà không xóa artifact; hai vòng đời **grant** và **artifact** là khác nhau.

## 23. Quota, hiệu năng và phân bổ chi phí

Một registry dùng chung chịu tải từ nhiều team và môi trường.

| Nguồn tải | Chỉ số | Guardrail gợi ý |
| --- | --- | --- |
| Push từ CI | Bytes uploaded, concurrent pushes | Quota theo repository/team, giới hạn concurrency |
| Pull tại runtime | Requests, throughput, p95/p99 latency | Cache/mirror, rate-limit fairness |
| Storage | Total bytes, blob/manifest counts | Retention class và GC an toàn |
| Replication | Bytes pending, lag, failures | Capacity và alert per region |
| Scanning/evidence | Scan backlog, verify latency | Queue/capacity và policy timeout |
| Authentication | Token grants, failure rates | Abuse detection và credential hygiene |
| Garbage collection | Eligible bytes, GC duration | Maintenance windows/chunking |
| Egress/cost | Bytes theo zone/region/tenant | Local mirror và allocation policy |

### 23.1. Capacity và noisy neighbor

Nếu một team chạy 1.000 builds khiến registry bị throttled, team khác không thể deploy gấp. Platform cần quota, scheduling, cache, rate-limit fairness và khả năng mở rộng phù hợp. Không chỉ tăng storage mà bỏ qua connection/metadata API bottleneck.

### 23.2. Cost allocation

Chi phí registry có thể gồm storage, request/throughput, replication, inter-region egress và scanning. Có thể phân bổ theo bytes và request được đo, hoặc phần fixed theo reservation/cost center. Cần tránh **double counting** cùng một blob được nhiều repository tham chiếu; nguyên tắc phân bổ phải công bố rõ.

### 23.3. Metrics quan trọng với trải nghiệm developer

| Metric | Ý nghĩa |
| --- | --- |
| **Time to published artifact** | Từ build completion tới digest có thể resolve |
| **Time to verified artifact** | Bao gồm policy/evidence validation |
| **Publish failure rate by cause** | Phân biệt code/policy/quota/registry outage |
| **Pull success rate by environment** | Runtime có lấy được artifact không |
| **Pull latency/cache hit** | Tốc độ deploy/scale-out |
| **Token issuance latency/failure** | Ma sát quyền |
| **Unauthorized attempt rate** | Security signal, cần phân tích bối cảnh |
| **Registry availability** | Sẵn sàng của read/write endpoints |
| **Replication lag** | Khả năng triển khai vùng đích |
| **Stale catalog vs registry objects** | Độ đúng của artifact metadata |
| **Artifact retention safety violations** | Lỗi GC xóa artifact còn tham chiếu |
| **Support tickets/100 operations** | Nhu cầu trợ giúp thủ công |

Đo theo class/tenant/environment và gắn reason code. Tăng tỷ lệ pull denied có thể do security đang phát hiện abuse, hoặc do cấu hình credential sai diện rộng; không đánh đồng hai nguyên nhân.

## 24. Các sự cố và playbook cần có

### 24.1. Trường hợp A — CI publish bị 403

**Kiểm tra:** component→repository mapping, principal CI, source trust, token scope/TTL, policy version và registry native grant. Không phản xạ cấp registry admin cho job.

**Khắc phục:** cập nhật grant hợp lệ/rotation hoặc sửa workflow nguồn; xác minh bằng test push trong repository được phép và test push ngoài scope bị chặn.

### 24.2. Trường hợp B — Production không pull được digest

**Kiểm tra:** digest/repository tồn tại; release eligibility; target mirror replication; runtime/node identity và pull secret; TLS/DNS/network; architecture compatibility; registry rate limit. Nếu image đã cache trên vài node, kiểm tra trên node mới.

**Khắc phục:** sửa credential/network/mirror và thử deploy digest đã phê duyệt. Không sửa tag sang một artifact khác để che lỗi.

### 24.3. Trường hợp C — Artifact digest mismatch

**Tác động:** có thể do tham chiếu nhầm, transport/rewrite hoặc vi phạm integrity. Dừng promotion liên quan; so registry object và evidence, kiểm tra builder/CI run/replication và audit. Nếu nghi ngờ compromise, kích hoạt security incident. Không tiếp tục deploy chỉ vì image “chạy được”.

### 24.4. Trường hợp D — Lộ credential publish

1. Thu hồi/token rotation theo incident procedure.
2. Xác định phạm vi repository/action/time window.
3. Đối soát manifests/tags đã được thay, logs và CI run correlation.
4. Quarantine artifact không xác minh được.
5. Xác định deployment/consumer có thể bị ảnh hưởng.
6. Restore hoặc republish artifact đáng tin; reverify release.
7. Rà soát lý do credential bị lộ và thu hẹp scope.

**Không** chỉ đổi password rồi coi incident kết thúc; những artifact đã bị publish hoặc tag bị chuyển có thể tiếp tục được sử dụng.

### 24.5. Trường hợp E — Garbage collection xóa mất rollback image

Cần dừng GC job gây lỗi, xác minh bản sao/backup, khôi phục digest/evidence hoặc chọn rollback candidate khác đã kiểm chứng. Điều tra dependency graph, retention class và race giữa release/promotion với cleanup. Không tự push một image mới gắn tag cũ rồi cho rằng đây là artifact lịch sử tương đương.

### 24.6. Trường hợp F — Registry outage khi scale-out production

Workload đang chạy có thể vẫn phục vụ, nhưng nodes mới không pull được. Cần đánh giá availability/impact, dùng mirror/failover có thẩm quyền nếu có, giữ trust/authz, khôi phục registry và test pull. Không bật anonymous global pull trong emergency nếu chưa có approval và hạn chế rõ.

## 25. Kiểm thử hợp đồng quyền và vòng đời

| Test | Kỳ vọng |
| --- | --- |
| Trusted CI của booking push đúng repository | Thành công theo profile và quota |
| Untrusted PR cố push release repository | Bị từ chối bởi registry/issuer |
| CI booking push repository notification | Bị từ chối, không chỉ bởi portal |
| Runtime staging pull digest được phép | Thành công bằng scoped identity |
| Runtime staging cố push | Bị từ chối |
| Tenant khác biết image URL/digest | Không tự có quyền đọc |
| Token hết hạn | Pull/push mới bị chặn; rotation có quy trình |
| Repo protected tag bị overwrite | Bị từ chối hoặc yêu cầu quy trình có kiểm soát |
| Artifact thiếu provenance bắt buộc | Không release eligible |
| Signature gắn digest khác | Verification failed, block |
| CI job exit 0 nhưng manifest không có | Không ghi Published/Verified |
| Registry timeout sau push | Reconcile object/digest trước retry |
| Registry event đến lặp/đến trễ | Không nhân đôi artifact record hoặc lùi status sai |
| Copy sang mirror làm digest khác | Phát hiện, xác minh mapping/evidence |
| Release approved nhưng target mirror chưa sync | Deployment chưa Ready nếu không có nguồn pull hợp lệ |
| Pull thành công từ cached node nhưng node sạch thất bại | Phát hiện lỗi credential/network |
| Artifact đang dùng production bị yêu cầu GC | Block vì reference/retention |
| Artifact orphan hết retention và không có hold | Có thể GC sau policy/verification |
| Revoke consumer grant | Consumer không còn pull mới; artifact vẫn còn |
| Incident break-glass grant hết hạn | Quyền thu hồi và audit |
| Image multi-arch chỉ có evidence một platform | Không giả toàn bộ index đã verified |
| Registry read API unavailable | Trả Unknown/Stale, không tự báo object đã xóa |

**Quan trọng:** test phải đi tới **backend thực với principal thực**, không chỉ gọi API mock của IDP. Đường âm tính có giá trị không kém happy path.

### 25.1. Kiểm thử cross-tenant

Tạo ít nhất hai service thuộc hai team/tenant với quyền chéo bị chặn. Xác minh list, read, pull, push, delete, grant và audit endpoints đều giới hạn scope. Không chỉ test “push forbidden”; các API list/tag metadata cũng có thể làm lộ tên project hoặc thông tin phát hành.

### 25.2. Kiểm thử release promotion

Dùng digest D trong build repository, verify provenance/SBOM/signature, promote theo policy và deploy chính D. Thử một digest chưa được verify, một digest đã quarantine, một artifact từ untrusted builder và một release thiếu approval; tất cả phải bị chặn đúng reason.

## 26. Ví dụ end-to-end: booking-api từ build tới production

### 26.1. Khai báo artifact repository

Team rentals yêu cầu artifact repository gắn với component trong catalog. Platform tạo repository <code>org-rental/booking-api</code> với visibility private, retention class và quotas đã công bố. CI publishing identity được cấp quyền push scoped; production runtime được cấp pull-only identity theo environment.

### 26.2. Build và publish

Trusted CI chạy trên protected commit C:

~~~text
Component: booking-api
Source commit: 2e7b4a8...
Build profile: go-http-v3
Test suites: required checks Passed
Artifact: registry.internal.example/org-rental/booking-api@sha256:aaa...
Registry object: Verified present
SBOM/provenance/signature: Present and verified by policy
~~~

CI publish digest D. Catalog ghi ArtifactRecord nối source, build run, evidence và digest. Portal hiển thị **Published/Verified**, không đánh đồng thành ProductionReady.

### 26.3. Staging deployment

Release service kiểm tra staging eligibility. CD triển khai **digest D** và runtime dùng pull identity staging. Trạng thái có thể:

~~~yaml
deployment:
  desiredDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
status:
  phase: Progressing
  observedDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  conditions:
    - type: ArtifactPullAllowed
      status: "True"
      reason: RegistryGrantVerified
    - type: DesiredRevisionReady
      status: "False"
      reason: RolloutPending
~~~

Ở thời điểm này, runtime có thể vẫn đang phục vụ digest cũ B. Chưa được báo “staging đang chạy D” trước khi controller quan sát đủ điều kiện.

### 26.4. Production promotion

Sau staging verification và approval, release service cho phép D ở production. Nếu target region có registry mirror, phải chờ mirror xác nhận D hoặc phương án pull được phép. CD triển khai D, kiểm tra digest và runtime readiness. **Không rebuild từ cùng commit** chỉ vì chuyển environment.

### 26.5. Khi phát hiện vulnerability mới

Security policy đánh giá lại D. Nếu cần ngăn phát hành mới, mark release eligibility bị thu hồi/quarantine theo workflow. Tra catalog để biết production/staging còn dùng D; phối hợp owner build bản D2 và deploy có kiểm soát. Không xóa D khỏi registry khi vẫn cần forensic/rollback mà chưa có kế hoạch.

### 26.6. Đọc hành trình trên portal

~~~text
Component              booking-api
Source                 commit 2e7b4a8...
Build                  build-381 / Succeeded
Artifact               sha256:aaa... / Published and Verified
Registry repository    org-rental/booking-api / Private
Staging release        Eligible / Running digest D
Production release     Approved / Running digest D
CI publish identity    Scoped to booking-api repository
Runtime pull identity  Scoped read-only, per environment
Retention              Protected by active deployments
~~~

Mỗi dòng cần liên kết nguồn và thời điểm kiểm chứng; dashboard chỉ là projection, không thay registry/CI/CD làm source of truth.

## 27. Anti-pattern và giải pháp

| Anti-pattern | Hậu quả | Giải pháp |
| --- | --- | --- |
| Mọi team dùng registry admin password | Vượt quyền, khó audit | Per-workload scoped identity |
| Dev tự push vào production repo | Bypass trusted build | Release publish qua trusted CI |
| Cluster pull token có quyền push | Compromise runtime ảnh hưởng supply chain | Pull-only credential |
| Chỉ ẩn push button trong portal | API/registry vẫn cho phép | Enforce tại issuer và registry |
| Dùng <code>latest</code> làm deploy identity | Không truy vết bytes | Pin digest |
| Coi tag release tự bất biến | Overwrite ngoài policy | Registry immutability rules và tests |
| Coi digest là bằng chứng an toàn | Không biết nguồn build | Provenance/signature/policy |
| Ký artifact nhưng không verify | False trust | Enforce verification tại release/admission |
| SBOM có nhưng không gắn digest | Evidence không khớp artifact | Subject linkage + verification |
| Production promotion rebuild lại image | Không cùng artifact đã test | Build once, promote same content |
| Mirror copy mà không kiểm chứng | Digest/evidence lệch | Verify target object/trust |
| Runtime dùng credential của CI | Quyền không đúng mục đích | Identity separation |
| Mọi tenant có quyền list repository | Lộ metadata | Tenant-aware listing/authz |
| Không có quota | Noisy neighbor và chi phí tăng | Per-team storage/rate limit |
| GC dựa chỉ vào tuổi tag | Xóa image cần rollback | Dependency-aware retention |
| Quarantine chỉ trong catalog | Runtime vẫn có thể pull/deploy | Enforce registry/CD/admission |
| Xóa artifact khi revoke pull grant | Consumer khác mất artifact | Tách grant lifecycle khỏi artifact |
| Token rotation không kiểm tra node mới | Cache che lỗi pull | Fresh-node pull test |
| Không lưu audit tag→digest | Điều tra release không chính xác | Tag history và correlation |
| Registry outage → mở anonymous pull | Mất kiểm soát truy cập | DR/failover có policy |
| Mọi lỗi pull được giải thích “sai token” | Chậm xử lý sự cố | Layered diagnostics |
| Published = ReleaseEligible = Running | False green | Tách trạng thái theo cấp |

## 28. Bài thực hành: thiết kế registry product của IDP

**Bối cảnh:** doanh nghiệp có registry OCI dùng chung cho 12 team. CI hiện hữu build/test image và publish; runtime staging/production nằm trên các cụm khác nhau. Hai team phát triển <code>booking-api</code> và <code>notification-worker</code>. Tổ chức muốn cung cấp artifact registry qua service catalog và template, thay việc cấp một password chung bằng self-service permissions có kiểm soát.

### 28.1. Bài tập A — Mô hình và ownership

1. Vẽ sơ đồ **Component → BuildRun → ArtifactRecord → Repository → Registry Instance** và **ArtifactRecord → Release → Deployment**.
2. Xác định platform product owner, registry operator, component owner và security policy owner.
3. Tách canonical artifact record ID, artifact repository ref, tag và digest.
4. Nêu ranh giới khi một repository dùng chung cho nhiều artifact types hoặc nhiều producer.
5. Thiết kế namespace cho booking và notification với tenant/team isolation.
6. Xác định nơi lưu owner và nguồn thực xác nhận bytes/digest.

### 28.2. Bài tập B — Phân quyền

1. Lập ma trận quyền cho developer, untrusted PR CI, trusted CI publish, release service, CD controller và production runtime.
2. Viết RegistryGrant cho trusted booking CI chỉ được push/pull repository booking.
3. Viết pull-only grant cho production runtime theo đúng environment.
4. Kiểm tra team booking không được push notification image.
5. Thiết kế cơ chế cấp/rotate/revoke token, xử lý untrusted PR không có production secrets.
6. Nêu cách ngăn principal tự xin project admin role bằng API.
7. Thiết kế error response <code>PUBLISH_NOT_AUTHORIZED</code> và <code>PULL_NOT_AUTHORIZED</code>.

### 28.3. Bài tập C — Publish và promotion

1. Thiết kế luồng protected commit → CI tests → OCI image → registry digest D.
2. Chọn policy cho tag immutable, digest verification và provenance.
3. Định nghĩa trạng thái Published, Verified, ReleaseEligible, DeploymentReady.
4. Mô tả staging và production cùng dùng D; cấu hình môi trường gắn ở runtime.
5. Nếu dùng mirror, nêu điều kiện kiểm chứng target digest/manifest/evidence trước deployment.
6. Xử lý tình huống registry push timeout sau khi object đã được ghi.
7. Chặn release khi signer identity không nằm trong trust policy.

### 28.4. Bài tập D — Vòng đời và vận hành

1. Đề xuất retention cho PR candidate, staging release và production digest còn chạy.
2. Viết dependency checks trước GC để không xóa rollback candidate.
3. Thiết kế response khi một operator muốn delete artifact đang có security hold.
4. Mô tả cách khôi phục nếu primary registry outage lúc production autoscale.
5. Tạo runbook khi runtime pull thất bại do token hoặc network.
6. Chọn 5 metric về tốc độ, độ sẵn sàng, security và trải nghiệm developer.

### 28.5. Đáp án định hướng

**Ownership:** registry operator quản lý storage/endpoints/quota; team rentals quản lý code và lifecycle của booking artifact; security owner quản lý trust/policy; release service quyết định production eligibility. Không đánh đồng quyền administrator với quyền sở hữu dữ liệu/package.

**Access:** untrusted PR không push protected repository; trusted CI có push scoped; runtime chỉ pull; CD chỉ có đúng quyền cần thiết. API/registry cùng enforce authz theo principal, repository, action và environment.

**Publish:** CI tạo D, registry xác nhận content, verifier kiểm tra evidence gắn đúng D, release policy quyết định eligibility; portal không cho developer tự khai <code>signatureVerified</code>.

**Promotion:** cùng D được dùng staging và production; nếu mirror làm manifest/digest thay đổi phải xác minh mapping hoặc xử lý theo quy định, không nói hai bytes là giống khi chưa chứng minh.

**Retention:** kiểm tra deployment/rollback/security hold/replication trước GC; rotate token độc lập với xóa artifact.

**Metrics:** time to verified artifact, pull success per environment, publish authorization errors, stale artifact-record rate và hỗ trợ thủ công/100 operations.

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Một developer có quyền xem repository trong catalog thì đã được quyền pull artifact?  
**Đáp án:** Chưa chắc. Quyền xem metadata và quyền tải bytes có thể khác nhau.

**Câu 2.** CI publish credential có nên được dùng làm runtime image pull secret?  
**Đáp án:** Không. Runtime cần identity chỉ đọc, scoped và có vòng đời riêng.

**Câu 3.** Tag <code>v1.4.0</code> luôn bất biến?  
**Đáp án:** Không. Registry phải enforce tag immutability và cần kiểm thử.

**Câu 4.** Digest chứng minh artifact đã qua security scan?  
**Đáp án:** Không. Digest định danh nội dung; scan/evidence/trust được kiểm tra riêng.

**Câu 5.** OCI image đa kiến trúc có một digest duy nhất cho mọi manifest con?  
**Đáp án:** Image index có digest riêng, còn từng platform manifest có digest khác; cần xác định chủ thể release và evidence tương ứng.

**Câu 6.** Publish thành công có nghĩa production deployment được phép pull/chạy?  
**Đáp án:** Không. Cần release eligibility, authorization, mirror availability và runtime rollout.

**Câu 7.** Một credential scoped read có tự được quyền list mọi repository?  
**Đáp án:** Không nên; list/discover cũng cần quyền theo scope của backend.

**Câu 8.** Pod đang chạy trên node có cache image chứng minh token pull còn hợp lệ?  
**Đáp án:** Không. Cần kiểm tra fresh pull.

**Câu 9.** CI publish gặp timeout. Nên retry push mù ngay?  
**Đáp án:** Không. Đối soát manifest/digest/operation trước để tránh trùng hoặc xung đột.

**Câu 10.** SBOM tự xác nhận phần mềm không có lỗ hổng?  
**Đáp án:** Không. Nó liệt kê thành phần trong phạm vi tool; cần policy/scanning/triage.

**Câu 11.** Registry mirror có cùng tag đã đủ chứng minh cùng artifact?  
**Đáp án:** Không. Cần kiểm chứng digest/bytes và metadata/evidence đúng.

**Câu 12.** Có thể xóa digest production chỉ vì không có tag <code>latest</code>?  
**Đáp án:** Không. Phải kiểm tra deployment/rollback/retention/hold references.

**Câu 13.** Xóa binding pull của notification có xóa artifact booking shared không?  
**Đáp án:** Không. Quyền sử dụng và artifact lifecycle tách biệt.

**Câu 14.** Operator registry có thể tự đọc mọi nội dung artifact vì là admin hạ tầng?  
**Đáp án:** Quyền kỹ thuật cần được quản trị theo purpose, least privilege và audit; không tự tương đương owner dữ liệu.

**Câu 15.** 401, 403 và 404 khi pull có luôn cùng nguyên nhân?  
**Đáp án:** Không. Cần xét authentication, authorization và quy tắc che existence theo API.

**Câu 16.** Khi artifact bị quarantine, chỉ đổi cờ trong catalog đã đủ bảo vệ?  
**Đáp án:** Chưa chắc. Cần enforce tại release/CD/admission/registry và xem cache/runtime.

**Câu 17.** Vì sao phải bảo vệ quyền delete riêng với push?  
**Đáp án:** Xóa có thể phá deployment/rollback hoặc audit; không nằm trong quyền phát hành thông thường.

**Câu 18.** Runtime pull thành công có nghĩa application Ready?  
**Đáp án:** Không. Còn cần deployment/health/dependency checks theo contract.

## 30. Checklist triển khai registry như platform product

- [ ] Xác định artifact types, registry backend, namespace và support owner.
- [ ] Gắn ArtifactRepositoryClaim với component, owner, environment/tenant policy.
- [ ] Có naming convention, quota và visibility rules rõ.
- [ ] Có identity riêng cho untrusted PR, trusted CI, release service, CD và runtime.
- [ ] Enforce push/pull/delete/manage tách biệt tại registry/backend.
- [ ] Tránh credentials admin dùng chung và secrets nằm trong Git/log/image.
- [ ] Có short-lived scoped tokens hoặc cơ chế credential an toàn được phê duyệt.
- [ ] Kiểm thử cả positive/negative access với principal thực.
- [ ] Artifact content được định danh bằng digest, không chỉ tag.
- [ ] Tag immutability và history được thực thi/theo dõi.
- [ ] Build/test evidence, SBOM, provenance và signature gắn đúng digest.
- [ ] Release/promotion policy kiểm tra trust/evidence, không tin Boolean do client nhập.
- [ ] Staging/production dùng cùng artifact nếu contract là build once–deploy many.
- [ ] CD/runtime có pull-only credentials và test pull từ node không cache.
- [ ] Mirror/replication có target verification và visibility về lag.
- [ ] Artifact lifecycle/GC kiểm tra deployment, rollback, shared consumer và holds.
- [ ] Có backup/restore, registry failover và drill kiểm chứng pull.
- [ ] Có quarantine, revocation, emergency access và incident runbook.
- [ ] Audit nối principal, buildRun, digest, release, deployment và policy version.
- [ ] Có error taxonomy, request/operation ID và hướng xử lý.
- [ ] Có metrics về publish/pull availability, latency, quota và developer support.
- [ ] Không xem STEP 4 Markdown completion là bằng chứng production control đã triển khai.

## 31. Tổng kết

Quản lý artifact registry trong IDP không dừng ở việc cung cấp một URL lưu image. Đó là thiết kế **một sản phẩm lưu trữ và phân phối phần mềm có ranh giới tin cậy**: trusted CI được quyền **publish** đúng repository; runtime/CD có quyền **pull** đúng artifact; release service kiểm tra eligibility; operator kiểm soát hạ tầng, storage, retention và incident; developer nhìn được artifact, trạng thái và lỗi mà không cần quyền admin.

**Digest bất biến, phân quyền theo principal–action–scope, provenance/SBOM/signature verification, promotion không rebuild, retention an toàn, replication có kiểm chứng và audit end-to-end** là những nguyên tắc giúp một registry dùng chung phục vụ nhiều team mà không phá guardrail. Mỗi quyền và mỗi trạng thái đều cần được quan sát ở backend thực tế, không chỉ thể hiện trong portal.

Khi **service catalog** liên kết component–build–artifact–release–deployment, **template** và **self-service API** tự tạo repository/grant chuẩn, CI/CD hiện hữu thực thi theo quyền, còn platform đo được thời gian tới artifact đã kiểm chứng và khả năng pull ổn định, IDP trở thành một **Internal Developer Platform vận hành như sản phẩm nội bộ đáng tin cậy**, hỗ trợ các nhóm đưa phần mềm tới đúng môi trường mà không buộc họ trở thành chuyên gia registry hoặc quản trị secrets.
