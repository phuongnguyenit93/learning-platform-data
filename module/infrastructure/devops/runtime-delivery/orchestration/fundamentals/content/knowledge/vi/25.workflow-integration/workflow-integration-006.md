# Tách quyền build, xuất bản artifact và thay đổi môi trường

## Vì sao cần tách ba loại quyền?

Một thay đổi ứng dụng thường đi qua nhiều bước: lấy mã nguồn, build image, chạy kiểm thử, quét lỗ hổng, xuất bản image lên registry, chọn phiên bản để phát hành và cập nhật môi trường chạy. Nếu tất cả bước dùng cùng một credential có quyền đọc/ghi source, push mọi image và triển khai production, một lỗi trong build script hoặc một token bị lộ có thể chiếm quyền trên toàn bộ chuỗi phát hành.

Separation of duties (SoD) phân chia quyền theo mục đích và ranh giới trách nhiệm. Trong quy trình triển khai Kubernetes, nên phân biệt ít nhất ba hoạt động:

1. **Build:** biến mã nguồn đã được kiểm soát thành artifact có thể kiểm thử, chẳng hạn container image.
2. **Publish artifact:** đưa artifact đã được tạo và kiểm tra vào registry hoặc kho artifact chính thức, kèm metadata, chữ ký và bằng chứng nguồn gốc.
3. **Change environment:** chọn artifact đã được phê duyệt và thay đổi cấu hình của staging, production hoặc môi trường khác để sử dụng artifact đó.

Ba hoạt động có thể được tự động hóa trong cùng một hệ thống CI/CD, nhưng không nên mặc định dùng chung quyền. Quy trình cần bảo đảm build không tự có quyền production, publisher không có quyền sửa cluster, và người hoặc pipeline thay đổi môi trường chỉ có thể triển khai artifact đã được xác minh.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, việc tách quyền này giúp kiểm soát vòng đời workload từ image đến Deployment, đồng thời giảm rủi ro supply chain, giới hạn phạm vi ảnh hưởng khi credential bị lộ và tạo bằng chứng kiểm toán cho từng lần phát hành.

## 1. Ba giai đoạn và ranh giới trách nhiệm

| Giai đoạn | Đầu vào | Đầu ra | Quyền cần có |
|---|---|---|---|
| Build | Source commit, dependency, build definition | Image hoặc package tạm, test results, SBOM/provenance ban đầu | Đọc source, lấy dependency, chạy build/test; không cần quyền production |
| Publish artifact | Artifact đã build, kết quả kiểm tra và metadata | Artifact chính thức trong registry, digest, chữ ký và attestations | Ghi vào repository/package path được giao; không sửa cluster |
| Change environment | Artifact digest đã publish, release manifest và approval | Thay đổi môi trường hoặc GitOps configuration | Đọc artifact, ghi đúng environment config hoặc gọi deployment API có giới hạn |

~~~mermaid
flowchart LR
    S[Source repository] --> B[Build and test]
    B --> A[Artifact candidate]
    A --> V[Verify scans, SBOM and provenance]
    V --> P[Publish immutable artifact]
    P --> R[Release selection by digest]
    R --> G[Environment approval]
    G --> E[Change environment]
    E --> K[Kubernetes reconciles workload]
~~~

Build tạo ra candidate. Publish biến candidate thành artifact chính thức có định danh ổn định. Promotion/change environment chọn đúng artifact đó cho một môi trường. Việc tách này giúp cùng một image digest được kiểm thử ở staging rồi phát hành lên production mà không cần build lại.

## 2. Build: tạo artifact từ source đã xác định

Build pipeline nên chạy từ một commit hoặc revision cụ thể. Kết quả cần liên kết được với source, build definition và dependency đã sử dụng.

Các trách nhiệm chính:

- Checkout đúng commit hoặc tag được bảo vệ.
- Resolve dependency theo lockfile hoặc version đã xác định.
- Chạy unit test, integration test và các kiểm tra chất lượng cần thiết.
- Build container image hoặc package.
- Tạo SBOM để mô tả thành phần phần mềm trong artifact.
- Ghi nhận source commit, builder identity, build ID và thời điểm build.
- Có thể tạo provenance/attestation mô tả cách artifact được tạo.

Build job thường cần quyền đọc source và quyền truy cập dependency registry. Nó không cần quyền sửa Deployment production, tạo IAM role hoặc thay đổi firewall. Nếu build cần truy cập private dependency, hãy cấp read-only token có phạm vi repository/package cụ thể và thời hạn ngắn.

### Build phải có đầu vào xác định

Một build có thể không tái lập được nếu sử dụng dependency không pin version, base image dùng tag mutable, build script tải nội dung không kiểm soát hoặc lấy secret tùy ý từ môi trường chạy.

Nên ghi nhận:

| Thuộc tính | Mục đích |
|---|---|
| Source commit SHA | Xác định chính xác source |
| Build definition revision | Xác định pipeline/build script |
| Base image digest | Xác định image nền |
| Dependency lockfile/checksum | Xác định dependency |
| Builder identity/version | Xác định môi trường tạo artifact |
| Build ID/time | Đối chiếu lần chạy và log |
| Test result | Chứng minh các bước kiểm tra đã chạy |

Build tái lập được (reproducible build) giúp kiểm tra hai lần build từ cùng đầu vào có tạo ra nội dung tương đương hay không. Không phải mọi build đều mặc định tái lập được; timestamp, file ordering, dependency download hoặc compiler environment có thể làm artifact khác nhau.

## 3. Publish artifact: đưa candidate vào kho chính thức

Publish là ranh giới giữa artifact được tạo trong pipeline và artifact được phép dùng làm đầu vào cho release. Publisher cần kiểm tra artifact đến từ build hợp lệ, đạt policy và được gắn metadata đúng trước khi ghi vào registry chính thức.

Các bước thường có:

1. Nhận artifact candidate và metadata từ build job.
2. Kiểm tra kết quả test, scan và policy bắt buộc.
3. Tạo hoặc xác minh SBOM, provenance và chữ ký theo quy trình.
4. Push artifact vào repository chính thức.
5. Lấy digest do registry trả về và lưu vào release metadata.
6. Xác minh artifact có thể được pull và chữ ký/attestation có thể kiểm tra.

Publisher chỉ nên có quyền push vào repository được giao. Nó không cần quyền xóa toàn bộ registry, quản lý user, thay đổi retention hoặc deploy workload. Quyền quản trị registry nên thuộc nhóm platform/security riêng.

### Dùng digest thay cho tag mutable

Tag như latest, stable hoặc prod có thể được trỏ sang nội dung khác theo thời gian. Nếu manifest chỉ tham chiếu tag, cùng một cấu hình có thể chạy image khác ở lần deploy sau.

Image digest xác định nội dung image:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.internal/catalog/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          ports:
            - name: http
              containerPort: 8080
~~~

Digest ở trên là giá trị minh họa, không phải image có thể pull. Trong release thật, pipeline phải lấy digest thực từ registry và cập nhật manifest bằng giá trị đó. Không tự tính digest từ tên tag.

Tag có thể vẫn hữu ích cho con người, ví dụ v2.7.1, nhưng tag nên được bảo vệ khỏi việc ghi đè. Deployment production nên tham chiếu digest để bảo đảm nội dung bất biến.

## 4. Change environment: promotion và triển khai

Change environment là hoạt động chọn một artifact đã publish và thay đổi cấu hình của môi trường. Nó có thể thực hiện bằng CD pipeline trực tiếp gọi Kubernetes API hoặc cập nhật Git repository mà GitOps controller theo dõi.

Các trách nhiệm:

- Chọn release version/digest đã được kiểm tra.
- Xác định môi trường đích và cấu hình riêng của môi trường đó.
- Kiểm tra approval, change window hoặc policy nếu được yêu cầu.
- Cập nhật đúng Deployment/Helm values/Kustomize overlay/GitOps manifest.
- Theo dõi rollout, health check và smoke test.
- Ghi nhận kết quả, release ID và người/pipeline phê duyệt.

Pipeline promotion cần quyền thay đổi đúng môi trường. Quyền staging không tự động bao gồm production. Nếu dùng GitOps, pipeline promotion có thể chỉ cần quyền tạo pull request hoặc cập nhật một nhánh cấu hình được bảo vệ; GitOps controller mới là thành phần có quyền reconcile Kubernetes resource.

### Cùng artifact qua nhiều môi trường

Một luồng phát hành an toàn thường là:

1. Build image một lần từ source commit.
2. Publish image và ghi lại digest.
3. Deploy đúng digest vào development hoặc test.
4. Chạy integration, acceptance, performance hoặc security verification theo yêu cầu.
5. Promote cùng digest sang staging.
6. Thu thập kết quả và xin phê duyệt production.
7. Promote cùng digest sang production bằng thay đổi cấu hình có thể audit.

Không build lại image chỉ để đưa từ staging lên production. Nếu build lại, artifact có thể khác với artifact đã được kiểm thử. Thay đổi môi trường nên chủ yếu thay cấu hình triển khai, không thay nội dung binary đã được phê duyệt.

## 5. Ma trận quyền cho pipeline và con người

Một mô hình quyền tham khảo:

| Danh tính | Source repository | Artifact registry | Kubernetes/GitOps | Environment approval |
|---|---|---|---|---|
| Build job | Read source | Không ghi repository release hoặc chỉ ghi candidate riêng | Không có quyền | Không |
| Publisher job | Đọc metadata cần thiết | Push vào repository được giao | Không có quyền | Không |
| Release/promotion job | Đọc release metadata | Pull/read artifact | Ghi đúng config environment hoặc quyền deploy hẹp | Chỉ khởi tạo/đính kèm approval |
| GitOps controller | Read-only config source | Pull artifact theo digest | Reconcile resource trong phạm vi được giao | Không tự phê duyệt release |
| Application operator | Theo quyền repo | Thường read-only | Quyền vận hành trong namespace | Theo chính sách tổ chức |
| Platform administrator | Quản trị platform repo | Quản trị registry theo vai trò | Quản trị cluster/platform | Quản lý policy và nhóm approver |
| Security/release approver | Review source/policy khi cần | Verify signature/attestation | Không cần quyền deploy thường trực | Approve theo môi trường |

Ma trận thực tế phụ thuộc CI/CD provider và mô hình tổ chức. Điểm quan trọng là mỗi danh tính có phạm vi tối thiểu và không dùng một token quản trị cho tất cả job.

## 6. Credential riêng cho từng giai đoạn

Credential là một trong những ranh giới quan trọng nhất. Không truyền một token có thể đọc source, push image, sửa GitOps repository và gọi Kubernetes API vào mọi job.

### Build credentials

Build job có thể cần:

- Token đọc source repository.
- Token read-only cho package/dependency registry.
- Credential tạm để lấy base image private.

Không đưa credential production, registry admin token hoặc kubeconfig cluster-admin vào build environment. Build script đến từ source có thể bị sửa bởi pull request; nếu job có secret rộng, mã nguồn không tin cậy có thể đánh cắp secret.

Với pull request từ fork hoặc nguồn không tin cậy, hạn chế secrets, quyền ghi và quyền truy cập network. Tách workflow kiểm thử không đặc quyền khỏi workflow phát hành có quyền cao.

### Publisher credentials

Publisher cần quyền push vào repository hoặc namespace artifact được chỉ định. Nếu registry hỗ trợ repository-scoped token, workload identity hoặc credential ngắn hạn, hãy dùng chúng.

Không cấp quyền xóa image hoặc sửa retention nếu không cần. Có thể tách quyền push và quyền quản trị cleanup để giảm khả năng xóa nhầm artifact đang được production sử dụng.

### Promotion credentials

Promotion job cần đọc artifact và thay đổi môi trường đích. Có hai cách phổ biến:

- Cập nhật GitOps repository/branch/path được bảo vệ.
- Gọi Kubernetes API bằng ServiceAccount hoặc identity có RBAC giới hạn.

Nếu dùng GitOps, promotion job không nhất thiết cần kubeconfig. Nếu triển khai trực tiếp, dùng identity riêng cho từng cluster/namespace và chỉ cấp verbs/resources cần thiết.

### Credential rotation

Credential pipeline nên có owner, thời hạn và quy trình thu hồi. Ưu tiên OIDC/workload identity để đổi token ngắn hạn lấy quyền cần thiết thay cho secret dài hạn. Nếu bắt buộc dùng secret tĩnh, lưu trong secret manager, giới hạn người đọc, rotate định kỳ và không ghi ra log.

## 7. Pull permission khác với deploy permission

Một workload cần pull image từ registry, nhưng quyền pull đó không đồng nghĩa với quyền thay đổi Kubernetes object.

- Kubelet/container runtime hoặc cơ chế identity của cluster cần quyền pull image.
- GitOps controller/CD identity cần quyền tạo hoặc cập nhật workload resource.
- Ứng dụng đang chạy không nên nhận registry push credential chỉ để tự pull image.

Tùy cluster, image pull có thể dùng imagePullSecrets, node identity hoặc cơ chế workload/registry integration của provider. Cần tách quyền đọc image khỏi quyền push và quyền quản trị registry.

Ví dụ ServiceAccount không tự động mount Kubernetes API token:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-runtime
  namespace: catalog
automountServiceAccountToken: false
~~~

Đây là danh tính runtime minh họa. Cách xác thực để pull image phụ thuộc cấu hình cluster và registry; không gắn push credential vào Pod application.

## 8. Tách quyền theo GitOps workflow

GitOps giúp giảm số pipeline có quyền trực tiếp vào cluster. Thay vì CD job chạy kubectl apply, job có thể cập nhật repository chứa desired state. Controller trong cluster đọc repository và reconcile resource.

~~~mermaid
flowchart TD
    C[CI build and test] --> P[Publisher pushes image]
    P --> D[Digest and release metadata]
    D --> M[Promotion job opens config change]
    M --> A[Protected review and approval]
    A --> G[Merge environment config]
    G --> R[GitOps controller reads config]
    R --> K[Kubernetes API: reconcile workload]
    K --> H[Rollout and health verification]
~~~

Trong mô hình này:

- CI không có quyền cluster.
- Publisher chỉ ghi image vào registry.
- Promotion job có quyền ghi đúng repository/path môi trường.
- Reviewer phê duyệt thay đổi theo policy.
- GitOps controller có quyền reconcile các resource được giao trong cluster.

GitOps controller thường cần quyền đọc source và quyền ghi Kubernetes API. Hãy giới hạn phạm vi reconcile theo cluster/namespace và tách controller hoặc project khi cần boundary mạnh hơn. Không cấp cluster-admin cho mọi repository chỉ vì controller cần reconcile.

### Quy tắc bảo vệ repository môi trường

- Bảo vệ branch production khỏi push trực tiếp.
- Yêu cầu pull request và review từ người có vai trò phù hợp.
- Có thể yêu cầu hai người phê duyệt cho thay đổi rủi ro cao.
- Dùng CODEOWNERS hoặc cơ chế ownership tương đương cho thư mục production.
- Bắt buộc CI validation, policy check và signature/provenance verification.
- Lưu lịch sử commit và liên kết commit với release ID.

Approval cần là quyết định của danh tính độc lập theo policy. Một job không nên tự tạo thay đổi rồi tự phê duyệt thay đổi đó bằng cùng một identity nếu quy trình yêu cầu separation of duties.

## 9. Tách quyền trong mô hình CD trực tiếp

Không phải tổ chức nào cũng dùng GitOps. CD pipeline có thể deploy trực tiếp bằng Kubernetes API. Khi đó, cần giới hạn quyền:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-release-writer
  namespace: catalog
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch", "update"]
  - apiGroups: [""]
    resources: ["services", "configmaps"]
    verbs: ["get", "list", "watch"]
~~~

Role này minh họa quyền cập nhật Deployment và đọc Service/ConfigMap trong namespace catalog. Nó không bao gồm quyền tạo Role, đọc Secret, xóa namespace hoặc quản trị cluster. Quyền cần thiết phụ thuộc công cụ deploy: Helm, Kustomize hoặc controller có thể cần thêm resource/verb. Hãy kiểm tra quyền thực tế thay vì cấp rộng ngay từ đầu.

Binding cho ServiceAccount của pipeline:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deployment-release-writer
  namespace: catalog
subjects:
  - kind: ServiceAccount
    name: release-deployer
    namespace: delivery
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: deployment-release-writer
~~~

Ví dụ giả định ServiceAccount release-deployer tồn tại trong namespace delivery. Trong môi trường thật, identity có thể được ánh xạ từ OIDC hoặc hệ thống CI provider. Không lưu token ServiceAccount dài hạn trong repository.

## 10. Xác minh artifact trước khi promotion

Artifact registry chứa image không có nghĩa image đó đã được phê duyệt. Trước khi promote, release process nên xác minh:

- Digest đúng với release metadata.
- Source repository và commit được phép phát hành.
- Build chạy từ workflow/builder được tin cậy.
- Test bắt buộc đã thành công.
- Vulnerability scan đáp ứng policy.
- SBOM được tạo và gắn với đúng digest.
- Provenance/attestation có chữ ký và builder identity được tin cậy.
- Image signature hợp lệ và chưa bị thu hồi theo policy.
- Artifact được phép dùng trong môi trường đích.

### SBOM, provenance và signature

| Bằng chứng | Trả lời câu hỏi |
|---|---|
| SBOM | Artifact chứa những package/thành phần nào? |
| Provenance | Artifact được tạo từ source, builder và quy trình nào? |
| Signature | Ai hoặc hệ thống nào ký artifact? Nội dung có bị thay đổi sau khi ký không? |
| Scan result | Các công cụ đã phát hiện lỗ hổng hoặc vi phạm nào tại thời điểm kiểm tra? |
| Release approval | Ai đã cho phép đưa artifact vào môi trường này? |

Các bằng chứng cần được liên kết bằng digest, không chỉ bằng tag. Signature xác minh tính toàn vẹn và danh tính signer theo trust policy; nó không tự chứng minh image an toàn. Scan result cũng có thời điểm và phạm vi, nên cần quy định khi nào phải scan lại.

### Admission policy tại cluster

Có thể dùng admission controller hoặc policy engine để từ chối image không đáp ứng yêu cầu, ví dụ:

- Chỉ chấp nhận image từ registry được phê duyệt.
- Bắt buộc image tham chiếu bằng digest.
- Bắt buộc signature hợp lệ từ signer tin cậy.
- Bắt buộc provenance/attestation đạt policy.
- Chặn image có mức độ rủi ro vượt ngưỡng đã định.

Admission policy tạo lớp kiểm soát cuối tại cluster, nhưng cần thiết kế exception, cache và khả năng xử lý khi verification service tạm thời không sẵn sàng. Không dựa hoàn toàn vào pipeline nếu người dùng vẫn có thể kubectl set image bằng identity khác.

## 11. Promotion không phải build lại

Promotion là thay đổi môi trường sử dụng artifact đã tồn tại. Artifact digest giữ nguyên, còn các giá trị cấu hình có thể thay đổi theo môi trường:

| Thuộc tính | Có thể khác theo môi trường? |
|---|---|
| Image digest | Không, nếu đang promote cùng artifact |
| Replica count | Có |
| Resource requests/limits | Có, theo capacity và SLO |
| Hostname/Ingress route | Có |
| Endpoint database/API | Có |
| Secret reference | Có, theo identity và secret của môi trường |
| NetworkPolicy | Có thể, theo luồng được phép ở môi trường |
| Feature flag | Có thể, theo release plan |

Không đóng gói secret production vào image hoặc artifact. Image nên bất biến; cấu hình và secret được cung cấp khi deploy theo môi trường.

### Release manifest

Một release manifest có thể ghi lại artifact và thông tin promotion:

~~~yaml
release:
  id: catalog-api-2026.12.02-rc3
  source:
    repository: platform/catalog-api
    commit: 4a1b2c3d4e5f
  artifact:
    image: registry.example.internal/catalog/api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
    sbom: sbom/catalog-api-2026.12.02-rc3.spdx.json
    provenance: attestations/catalog-api-2026.12.02-rc3.json
  target:
    environment: staging
    namespace: catalog
  approval:
    change: CHG-2026-1202
~~~

Các giá trị là ví dụ. Release manifest nên được lưu ở nơi có kiểm soát truy cập và liên kết với chữ ký hoặc commit đã được review. Không đưa secret value hoặc kubeconfig vào manifest.

## 12. Approval và change management theo rủi ro

Không phải mọi lần deploy đều cần phê duyệt thủ công. Có thể tự động promotion giữa môi trường thử nghiệm nếu đáp ứng policy, trong khi production hoặc thay đổi rủi ro cao cần approval bổ sung.

Các yếu tố quyết định:

- Môi trường đích và mức độ ảnh hưởng.
- Mức độ rủi ro của thay đổi, ví dụ database migration hoặc network policy.
- Kết quả test, scan và SLO của môi trường trước.
- Change window, yêu cầu khách hàng hoặc compliance.
- Khả năng rollback và blast radius.

Một approval record nên có release ID, digest, môi trường, change/ticket ID, approver identity, thời điểm, lý do và điều kiện đi kèm. Không chỉ ghi một trường approved=true không có danh tính hoặc lịch sử.

### Separation of duties trong phê duyệt

Với thay đổi production nhạy cảm, người tạo release có thể không phải người duyệt. Có thể yêu cầu:

- Người tạo PR không tự approve PR của mình.
- CODEOWNER hoặc application owner review thay đổi ứng dụng.
- Platform/security owner review thay đổi policy, identity hoặc cluster-scoped resource.
- Change approver xác nhận thời điểm và phạm vi production.
- Emergency change có break-glass record và retrospective.

Mức phê duyệt cần tương xứng với rủi ro. Quy trình quá nặng cho mọi thay đổi nhỏ có thể tạo đường tắt không được kiểm soát; quy trình quá nhẹ cho production có thể làm mất separation of duties.

## 13. Promotion nhiều môi trường và kiểm soát drift

Một release thường đi qua development, test, staging và production. Mỗi môi trường có cấu hình riêng nhưng phải tham chiếu cùng artifact digest nếu muốn bảo đảm nội dung đã được kiểm thử là nội dung được phát hành.

~~~text
Build once
   |
   v
Publish digest sha256:...
   |
   v
Deploy to development
   |
   v
Integration and security verification
   |
   v
Promote same digest to staging
   |
   v
Acceptance and release approval
   |
   v
Promote same digest to production
~~~

Khi có emergency fix, quy trình có thể cần bỏ qua một số môi trường nhưng phải ghi rõ lý do, kiểm tra tối thiểu và người phê duyệt. Không thay digest âm thầm trong một manifest production đã được approve.

Nếu môi trường được quản lý bằng GitOps, drift do thay đổi thủ công có thể bị controller sửa lại. Thay đổi khẩn cấp phải được ghi nhận và đồng bộ về nguồn cấu hình sau khi xử lý. Không để pipeline promotion và operator cùng sửa một Deployment liên tục mà không có ownership rõ.

## 14. Rollback và phát hành an toàn

Rollback nên tham chiếu artifact digest trước đó đã được lưu trong release history. Không dùng tag mutable như previous nếu tag có thể bị ghi đè.

Một quy trình rollback:

1. Xác định release ID và digest đang gây lỗi.
2. Chọn digest trước đó đã được xác minh và còn trong registry.
3. Kiểm tra compatibility với cấu hình và database schema hiện tại.
4. Tạo change record/approval theo mức khẩn cấp.
5. Promote digest cũ vào đúng môi trường.
6. Theo dõi rollout, error rate, latency và business health.
7. Ghi lại lý do rollback và trạng thái cuối.

Rollback image không tự đảo ngược database migration, message đã xử lý hoặc dữ liệu nghiệp vụ. Với thay đổi schema, nên dùng migration tương thích ngược (expand/contract) để phiên bản cũ và mới có thể cùng hoạt động trong thời gian chuyển đổi.

### Progressive delivery

Canary hoặc blue/green deployment có thể giảm blast radius:

- Canary chuyển một phần traffic tới digest mới và theo dõi SLI.
- Blue/green duy trì hai phiên bản và chuyển traffic khi phiên bản mới đạt điều kiện.
- Rollout pause hoặc analysis gate có thể dừng promotion khi error rate/latency vượt ngưỡng.

Các chiến lược này cần controller hoặc routing capability phù hợp. Việc có nhiều replica trong Deployment không tự tạo canary traffic split.

## 15. Audit trail và bằng chứng phát hành

Mỗi lần phát hành nên có thể trả lời:

- Source commit nào tạo ra artifact?
- Build workflow và builder identity nào đã chạy?
- Test, scan và policy nào đã đạt?
- Artifact digest nào được publish?
- Ai hoặc hệ thống nào đã ký artifact?
- Ai đã yêu cầu và phê duyệt promotion?
- Môi trường/namespace nào đã thay đổi?
- Deployment revision nào đã được rollout?
- Kết quả smoke test và SLO sau deploy ra sao?

Liên kết các thông tin bằng release ID và digest. Có thể lưu pipeline run, artifact metadata, signed provenance, PR/commit, approval record, GitOps sync revision và Kubernetes rollout status.

Kubernetes Events giúp xem điều phối nhưng không thay thế audit logs của API server. Nếu cần xác định ai đã thay đổi resource trực tiếp, bật và lưu Kubernetes audit logs theo policy. CI/CD provider cũng cần audit log cho thay đổi workflow, secret và environment protection.

## 16. Xử lý sự cố credential và pipeline

Khi nghi ngờ credential bị lộ:

1. Xác định identity và quyền của credential.
2. Thu hồi hoặc rotate token/secret theo mức độ rủi ro.
3. Kiểm tra audit log của source, registry, CI/CD và Kubernetes API.
4. Xác định artifact hoặc môi trường nào có thể đã bị thay đổi.
5. Xác minh chữ ký, digest và provenance của image đang chạy.
6. Tạm dừng pipeline hoặc khóa promotion nếu chưa xác định được tính toàn vẹn.
7. Phát hành lại bằng identity mới và ghi nhận incident.

Nếu build job bị xâm nhập, publisher credential không nên có sẵn trong build environment để kẻ tấn công không thể trực tiếp ghi đè artifact chính thức. Nếu publisher bị lộ, quyền push giới hạn repository giúp thu hẹp phạm vi. Nếu promotion token bị lộ, RBAC/environment protection phải giới hạn cluster và namespace có thể bị thay đổi.

### Break-glass

Break-glass là quyền khẩn cấp để xử lý sự cố khi quy trình thường không đáp ứng được. Quyền này nên:

- Được cấp theo thời hạn ngắn và có người chịu trách nhiệm.
- Yêu cầu xác thực mạnh và lý do/ticket.
- Ghi audit đầy đủ.
- Giới hạn resource và environment nếu có thể.
- Được rà soát sau sự cố và thu hồi ngay khi không còn cần.

Không dùng break-glass như tài khoản deploy thường ngày hoặc cách né approval.

## 17. Ví dụ workflow ba giai đoạn

Đoạn giả mã dưới đây minh họa việc truyền digest và metadata giữa các job. Cú pháp cụ thể phụ thuộc CI/CD platform:

~~~yaml
stages:
  - build
  - verify
  - publish
  - promote

build:
  stage: build
  permissions:
    source: read
  script:
    - build-image
    - run-unit-tests
    - generate-sbom
  outputs:
    - image-candidate
    - sbom
    - build-metadata

verify:
  stage: verify
  needs: [build]
  script:
    - scan-image
    - verify-tests
    - create-provenance

publish:
  stage: publish
  needs: [verify]
  permissions:
    registry: push:catalog/api
  script:
    - publish-image
    - capture-registry-digest
    - sign-image-and-attestations
  outputs:
    - release-digest
    - signature-reference

promote-staging:
  stage: promote
  needs: [publish]
  permissions:
    registry: read:catalog/api
    environment-config: write:staging/catalog
  script:
    - verify-signature-and-provenance
    - update-staging-config-with-digest
    - wait-for-rollout
    - run-smoke-tests

promote-production:
  stage: promote
  needs: [promote-staging]
  environment:
    name: production
    approval: required
  permissions:
    registry: read:catalog/api
    environment-config: write:production/catalog
  script:
    - verify-same-digest-as-staging
    - update-production-config-with-digest
    - wait-for-rollout
    - verify-service-sli
~~~

Đây là pseudocode mô tả ranh giới quyền, không phải file cấu hình chạy trực tiếp của một CI provider. Trong triển khai thật, dùng syntax permission và environment protection của nền tảng CI/CD, đồng thời bảo đảm mỗi job có identity độc lập. Output từ build/publish phải được truyền qua artifact hoặc metadata có integrity, không qua biến có thể bị job không tin cậy sửa.

## 18. Checklist review trước khi phát hành

**Build**

- Source commit và build definition đã được xác định.
- Pull request không tin cậy không truy cập secret hoặc quyền ghi nhạy cảm.
- Dependency/base image được pin và kiểm tra.
- Test và scan bắt buộc đã chạy.
- SBOM/provenance được tạo hoặc có kế hoạch tạo.

**Publish**

- Publisher dùng credential riêng, ngắn hạn và scope theo repository.
- Artifact được ghi vào registry chính thức.
- Digest được lấy từ registry và lưu vào release metadata.
- Tag không bị ghi đè hoặc production không phụ thuộc tag mutable.
- Signature/attestation có thể verify.

**Change environment**

- Promotion tham chiếu digest đã publish.
- Cấu hình đúng environment và namespace.
- Approval được thực hiện bởi danh tính độc lập khi policy yêu cầu.
- Pipeline chỉ có quyền sửa đúng repository/path hoặc Kubernetes resource.
- Rollout, smoke test và SLI được xác minh.
- Rollback digest trước đó và compatibility đã được xem xét.

**Audit và vận hành**

- Release ID liên kết source, build, artifact, approval và deployment.
- Audit logs được giữ theo retention phù hợp.
- Credential rotation và break-glass có quy trình.
- Có owner cho từng pipeline/job và resource.

## 19. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Một token dùng cho build, publish và deploy | Credential bị lộ có thể chiếm toàn chuỗi | Identity riêng và least privilege cho từng job |
| Build job có kubeconfig production | Mã build không tin cậy có thể thay đổi môi trường | Không cấp quyền cluster cho build |
| Publisher có quyền registry admin | Có thể xóa repository hoặc thay đổi policy | Chỉ cấp push vào repository được giao |
| Deploy bằng tag mutable | Cùng manifest có thể chạy nội dung khác nhau | Pin image digest và bảo vệ tag |
| Build lại khi promote production | Artifact production khác artifact đã test | Build once, promote same digest |
| Promotion tự phê duyệt | Mất kiểm soát độc lập | Protected environment và approver identity riêng |
| GitOps controller có cluster-admin toàn cluster | Lỗi repository có thể ảnh hưởng nhiều tenant | Tách project/controller và giới hạn RBAC |
| Secret được in ra log | Credential có thể bị lấy từ log lưu lâu dài | Masking, redaction và secret manager |
| Không lưu provenance/SBOM | Khó truy nguồn và đánh giá rủi ro dependency | Gắn bằng chứng với digest |
| Rollback chỉ đổi image nhưng bỏ qua schema | Phiên bản cũ không tương thích dữ liệu mới | Migration tương thích ngược và rollback plan |

## 20. Tự kiểm tra mức độ hiểu

1. Vì sao build job không nên có quyền deploy production? **Vì mã build và dependency có thể không tin cậy; tách quyền giới hạn tác động khi job hoặc token bị xâm nhập.**
2. Publisher cần quyền gì? **Quyền push artifact vào repository được giao và ghi metadata cần thiết; không cần quyền sửa Kubernetes cluster.**
3. Vì sao nên deploy image bằng digest? **Digest xác định nội dung bất biến, tránh tag bị trỏ sang image khác.**
4. Promotion khác build ở điểm nào? **Promotion chọn artifact đã publish và thay đổi môi trường sử dụng artifact đó; không tạo lại binary/image.**
5. GitOps giúp tách quyền deploy ra sao? **Pipeline cập nhật repository cấu hình; GitOps controller reconcile resource trong cluster theo quyền riêng.**
6. SBOM, provenance và signature có vai trò gì? **SBOM liệt kê thành phần; provenance mô tả nguồn gốc/cách build; signature xác minh signer và tính toàn vẹn.**
7. Approval production cần ghi nhận điều gì? **Release ID/digest, môi trường, approver identity, thời điểm, change record và quyết định.**
8. Image pull permission có giống deploy permission không? **Không. Pull cho phép runtime lấy image; deploy cho phép thay đổi Kubernetes resources.**
9. Rollback image có đảo ngược database migration không? **Không. Cần migration và recovery strategy tương thích riêng.**
10. Vì sao cần release ID xuyên suốt? **Để liên kết source, build, artifact, approval, environment change và kết quả rollout trong audit trail.**

Tách quyền build, publish artifact và change environment giúp chuỗi phát hành có ranh giới rõ. Build tạo candidate từ source đã xác định; publisher đưa artifact đạt policy vào registry và ghi lại digest cùng bằng chứng; promotion chọn đúng digest để thay đổi môi trường qua GitOps hoặc quyền deploy giới hạn. Dùng identity riêng, credential ngắn hạn, approval độc lập theo rủi ro và audit trail xuyên suốt để giảm blast radius, bảo đảm artifact đã kiểm thử là artifact được phát hành và giúp điều tra chính xác khi có sự cố.
