# Kiểm soát nguồn image, gói manifest và phụ thuộc được đưa vào triển khai

Một Application có thể đọc đúng Git repository đã cho phép nhưng vẫn render một chart dependency chưa được review, một init container từ registry khác hoặc một image tag đã bị gán lại. Vì vậy, kiểm soát nguồn triển khai phải theo toàn bộ chuỗi đầu vào, không chỉ `spec.source.repoURL`.

Bài này xây dựng các lớp kiểm soát cho image, gói manifest và phụ thuộc trong luồng Argo CD. Ta phân biệt vị trí lưu trữ, định danh nội dung, bằng chứng người/build đã tạo artifact và quyết định có được triển khai hay không; sau đó thực hành một nguồn Git có image pin digest và admission guard trong namespace lab.

## 1. Bốn thuộc tính cần kiểm tra riêng

| Thuộc tính | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| Nguồn được phép | Artifact đến từ đâu và ai được đưa nó vào? | Repository/registry allowlist, quyền publish và PR |
| Tính toàn vẹn | Đang dùng đúng nội dung đã chọn không? | Git commit, OCI/image digest, checksum gói đối chiếu với nguồn tin cậy |
| Nguồn gốc | Ai/kênh build nào tạo nội dung này từ đầu vào nào? | Chữ ký và provenance/attestation được xác minh theo trust policy |
| Chấp nhận phát hành | Nội dung ấy có được phép vào môi trường này lúc này không? | Review, kiểm thử, policy, quyết định promotion và ngoại lệ có thời hạn |

Digest cố định nội dung nhưng không tự chứng minh nội dung tốt. Chữ ký hợp lệ của một danh tính ngoài danh sách tin cậy không tự cho quyền phát hành. Registry nội bộ cũng có thể chứa image chưa được chấp nhận nếu bất kỳ pipeline nào đều được push vào cùng kho.

Argo CD Synced/Healthy thể hiện những khía cạnh đối soát và sức khỏe, không thay thế kiểm tra supply chain. Muốn kết luận một release được phép, cần gắn bằng chứng với đúng artifact và cấu hình đã được triển khai.

## 2. Lập bản đồ toàn bộ đầu vào

```mermaid
flowchart LR
    S[Source code và build definition] --> B[Build đã được xác thực]
    B --> I[Container image và bằng chứng theo digest]
    G[Config Git được review] --> R[Render bằng tool/version đã biết]
    H[Chart hoặc OCI manifest package] --> R
    D[Dependencies và values/bases bổ sung] --> R
    I --> M[Manifest image reference cuối cùng]
    R --> M
    M --> P[Policy CI và review]
    P --> A[Argo CD đối soát nguồn đã chấp nhận]
    A --> K[Admission tại cluster]
    K --> W[Workload và quan sát runtime]
```

Bảng inventory phải bao gồm nguồn gián tiếp:

| Nhóm đầu vào | Những thứ dễ bỏ sót |
| --- | --- |
| Image workload | containers, initContainers, sidecar, ephemeral container, Job/CronJob/hook, custom workload tạo Pod |
| Git config | Submodules/LFS, remote bases, file generator, scripts/plugin, source overrides |
| Helm | Chart chính, subcharts/dependencies, values file, parameter override, hook images và CRDs |
| Kustomize | resources/components, remote refs, patches, image transformations, generator/plugin |
| OCI manifest package | Artifact digest, media type/layer/path, nội dung YAML/chart nằm trong gói |
| Renderer | Image/version Helm/Kustomize/CMP, plugin code và các kết nối ngoài lúc generate |
| Cluster admission | Mutating webhook thêm sidecar/image, policy exemptions và controller tiếp tục tạo tài nguyên |

Không chỉ grep một thư mục tìm dòng `image:` rồi coi đã đủ. Template có thể ghép chuỗi image từ values, hook chỉ xuất hiện trong một cấu hình khác hoặc webhook thêm image sau render. Dùng parser/render đúng công cụ và quan sát Pod sau admission theo phạm vi cần kiểm chứng.

## 3. AppProject giới hạn nguồn, nhưng không phải allowlist image

Dùng project riêng với repository/destination/kinds rõ ràng, tránh để ứng dụng thông thường được tự chọn project mạnh hơn hoặc sửa project của nó. `sourceRepos` kiểm soát nguồn Application được phép sử dụng; `namespaceResourceWhitelist` kiểm soát kind, không kiểm tra từng trường image của Deployment.

Ví dụ một project cho lab:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: source-policy-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/source-policy-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: source-policy-workload
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
```

Thay Git URL theo repository lab thật. Đây là lớp giới hạn source/kind/destination theo [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/); nó chưa nói image trong Deployment phải thuộc registry nào, có digest hay chữ ký hay không.

Cũng không coi sourceRepos là tường lửa cho mọi dependency. Tài liệu Argo CD lưu ý repository allowlist chỉ giới hạn nguồn ban đầu, trong khi Helm/Kustomize có thể theo nguồn bổ sung như chart dependencies và remote bases. Xem [Remote bases and Helm chart dependencies](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#remote-bases-and-helm-chart-dependencies).

Kết hợp review dependency, credential scope và egress của renderer. Một NetworkPolicy cho HTTPS tới nhiều IP không biết URL/path/trust của artifact; nó là lớp bổ sung, không thay thế xác minh nội dung.

## 4. Image: tên đủ điều kiện, digest và danh tính tạo artifact

### 4.1. Tránh để runtime tự suy nguồn

Dùng tên đầy đủ, chẳng hạn `registry.example.com/approved/lab-web`, thay vì `lab-web` khiến runtime áp dụng registry/namespace mặc định. Allowlist phải phân tích/so khớp đúng registry và repository; kiểm tra `startsWith("registry.example.com")` đơn giản có thể chấp nhận hostname dài hơn ngoài ý định.

Nếu dùng regex, anchor toàn chuỗi và escape dấu chấm. Nếu policy engine có parser image reference chuyên dụng, ưu tiên sử dụng đúng khả năng của engine. Không để cú pháp tag/digest bất thường làm bộ kiểm tra hiểu khác runtime.

### 4.2. Pin nội dung đã kiểm tra

Dạng triển khai theo nội dung:

```yaml
containers:
  - name: web
    image: registry.example.com/approved/lab-web@sha256:DIGEST_THUC_TE_64_KY_TU_HEX
```

Đây là placeholder, phải thay digest thật của artifact được chấp nhận trước render/apply. Tag như `1.8.2` hữu ích cho con người, nhưng có thể bị di chuyển nếu registry cho phép. `imagePullPolicy: Always` không làm tag trở thành bất biến. Kubernetes mô tả digest cố định nội dung trong [Images](https://kubernetes.io/docs/concepts/containers/images/).

Không lấy checksum file tar tùy ý, local image ID hay config digest làm manifest digest để Kubernetes pull. Với image đa kiến trúc, xác định pin image index hay manifest của platform, và kiểm tra platform node được hỗ trợ. `imageID` báo từ runtime có thể là digest platform khác digest index đã pin; không kết luận sai chỉ vì chuỗi khác nhau mà chưa hiểu đối tượng được băm.

### 4.3. Registry nội bộ cần phân tách vùng phát hành

Có thể tách vùng build/quarantine khỏi vùng approved/release. Quy trình promotion chuyển/copy nội dung đã kiểm tra vào đích được phép, xác minh lại digest và bằng chứng liên quan sau thao tác registry.

Đừng mặc định mọi công cụ mirror giữ nguyên bytes/digest, chữ ký hoặc OCI referrers. Kiểm tra output thực. Nếu digest hoặc cách gắn bằng chứng đổi, phải xác minh artifact đích theo trust policy, không ghi “đã ký ở upstream” rồi bỏ qua đích mới.

Credential nên tách theo chức năng: build publisher, promoter, verifier và node pull. Node có quyền pull không nên được quyền push; người sửa Git không mặc nhiên được sửa artifact dưới digest/retention policy.

### 4.4. Xác minh chữ ký theo key hoặc identity đã tin cậy

Ví dụ kiểm tra một image digest bằng public key do nền tảng phân phối qua kênh đã xác thực:

```powershell
$imageRef = 'registry.example.com/approved/lab-web@sha256:DIGEST_THUC_TE_64_KY_TU_HEX'
if ($imageRef.Contains('DIGEST_THUC_TE')) { throw 'Resolve the approved artifact digest first' }
cosign verify --key C:/lab-trust/image-release.pub $imageRef
if ($LASTEXITCODE -ne 0) { throw 'Image signature verification failed' }
```

Đây là ví dụ xác minh, không tạo chữ ký hay publish image. Không lấy public key do chính artifact không tin cậy cung cấp rồi mặc định đó là key của bên phát hành. Lệnh thành công chứng minh điều kiện chữ ký mà verifier kiểm tra, chưa chứng minh kiểm thử nghiệp vụ hoặc toàn bộ provenance đạt policy.

Với keyless, giới hạn certificate identity và OIDC issuer theo workflow phát hành mong muốn. Không dùng mọi identity/mọi issuer để làm verify pass. Theo [Cosign verification](https://docs.sigstore.dev/cosign/verifying/verify/), digest trong payload và danh tính là các điều kiện phải được xác minh phù hợp.

Provenance còn cần kiểm tra subject digest, builder, source revision, build parameters/materials và các kỳ vọng của tổ chức. Chỉ thấy có một file SBOM hoặc một attestation không đồng nghĩa đã đánh giá nội dung chúng. Xem [SLSA artifact verification](https://slsa.dev/spec/v1.2/verifying-artifacts).

## 5. Gói manifest, Helm chart và OCI artifact

### 5.1. Package không đồng nghĩa container image

Một OCI artifact làm Application source có thể chứa YAML hoặc Helm chart. Digest của gói manifest cố định nội dung gói, không cố định tất cả image được manifest tham chiếu nếu chúng vẫn là tag mutable.

Ví dụ source OCI theo digest khi bản Argo CD hỗ trợ:

```yaml
source:
  repoURL: oci://registry.example.com/approved/manifests/lab-web
  targetRevision: sha256:DIGEST_GOI_MANIFEST_THUC_TE
  path: .
```

Placeholder cần thay bằng digest artifact thật. Kiểm tra media type/layer/path và khả năng hỗ trợ của release. Không trộn cấu hình source OCI tổng quát với mọi cấu hình Helm repository credential, vì chúng có quy ước khác. Xem [Argo CD OCI sources](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Artifact gói cần được quét/review: resource kinds, namespaces, privileges, hooks, webhooks, CRDs, image references và thay đổi so với phiên bản được chấp nhận trước. “Nguồn tải là HTTPS” chỉ xác thực transport/server theo trust, không thay thế package verification.

### 5.2. Helm chart version và dependency lock

Pin chart version chính xác giúp giới hạn lựa chọn, nhưng registry/repository có thể cho republish cùng tên/version. Cần chính sách immutability hoặc kiểm tra gói/checksum/signature theo bằng chứng được tin cậy.

Ví dụ Chart.yaml trong một chart nội bộ đã được review:

```yaml
apiVersion: v2
name: lab-stack
version: 0.1.0
dependencies:
  - name: approved-cache
    version: 3.2.1
    repository: https://charts.example.com/approved
```

Tạo/review Chart.lock trong bước cập nhật dependency có chủ ý. Trong bước tái tạo, dùng `helm dependency build` với lock đã chấp nhận thay vì cập nhật lại toàn bộ khoảng version. Nếu không có lock, build có thể hành xử như update; xem [helm dependency build](https://helm.sh/docs/helm/helm_dependency_build/).

Chart.lock không tự chứng minh mỗi byte của mọi gói là nội dung đã được tin cậy. Đừng diễn giải trường digest của lock như chữ ký hoặc một content hash đầy đủ cho mọi tarball. Ghi nhận checksum/package digest và kiểm tra provenance/nguồn package theo policy riêng.

Nếu dùng Helm provenance, verify gói với public keyring đã được kiểm soát và file provenance tương ứng. Xem [Helm Provenance and Integrity](https://helm.sh/docs/topics/provenance/). Không suy rằng Argo CD render chart là tự chạy mọi bước `helm verify` mà CI từng dùng; kiểm tra integration/version và chỗ thực sự enforce.

### 5.3. Review manifest cuối cùng, không chỉ values chính

Chart có thể thêm hook Job, init container hoặc sidecar ở một nhánh values khác. Kiểm tra full rendered inventory với values/parameters/namespace/Kubernetes version thực tế. Một khóa `image.repository` trong values không đảm bảo tất cả subcharts dùng cùng registry.

Nếu source nhiều repository, ghi lại thứ tự/identity từng source cùng chart version, values Git SHA và override hiệu lực. Một nguồn values thay đổi có thể thay image hoặc quyền mà chart version không đổi. Chữ ký của source chart không tự bao phủ giá trị đến từ repository khác.

## 6. Dependency của Kustomize, Git và renderer

Với Kustomize, ưu tiên base/component đã review và pin remote ref theo commit bất biến khi phải dùng nguồn ngoài. Branch hoặc tag có thể thay đổi theo chính sách upstream. Một commit config cố định vẫn có thể render khác nếu remote base còn theo nhánh.

Có thể vendor dependency vào nguồn kiểm soát hoặc mirror nội bộ, kèm thông tin upstream revision/checksum và quy trình cập nhật. Vendoring giúp ổn định đầu vào nhưng không tự làm dependency đáng tin; phải kiểm tra nội dung và license/retention theo quy trình tổ chức.

Review thêm Git submodules/LFS, Helm dependency URLs, OCI layers và download do CMP/plugin thực hiện. Chỉ cho renderer truy cập nguồn thực sự cần; không cho plugin tải rồi chạy công cụ từ URL mutable khi generate.

Pin và quản lý version/image renderer. Helm/Kustomize/CMP khác bản có thể tạo kết quả khác dù source revision giống nhau. CI nên dùng phiên bản/cấu hình render tương thích Argo CD và so sánh đúng đầu vào, không dựa vào bản tool tình cờ có trên laptop.

Một gói YAML được render trước trong CI có thể giảm dependency phát sinh lúc Argo CD generate. Khi chọn mô hình này, vẫn cần liên kết rõ source code, renderer, artifact đầu ra, chữ ký/provenance và commit/package được deploy. Đừng commit một output lớn mà không biết pipeline nào đã tạo nó.

## 7. Source Integrity của Git trong Argo CD

### 7.1. Khả năng theo phiên bản

Tài liệu hiện mô tả `.spec.sourceIntegrity` của AppProject và phương thức Git GnuPG, có từ dòng Argo CD 3.5. Cấu hình `signatureKeys` cũ đang được thay thế và không dùng đồng thời với sourceIntegrity. Kiểm tra controller/server/CRD đang cài và tài liệu release; không dựa vào tên apiVersion `v1alpha1` để suy mọi field có mặt.

```powershell
argocd version --client
kubectl --context gitops-lab explain appprojects.spec.sourceIntegrity --api-version=argoproj.io/v1alpha1
```

Binary local không chứng minh server/controller cùng bản. Nếu chưa hỗ trợ, dùng đường xác minh nguồn đã thiết kế cho release cũ hoặc xử lý nâng cấp riêng; không bỏ policy để gọi đó là đã enforce. Xem [Source Integrity overview](https://argo-cd.readthedocs.io/en/stable/user-guide/source-integrity/).

### 7.2. Ví dụ policy Git được chọn rõ ràng

Fragment sau dành cho project lab trên bản hỗ trợ, sau khi nền tảng đã đưa public key được tin cậy vào Argo CD keyring:

```yaml
spec:
  sourceIntegrity:
    git:
      policies:
        - repos:
            - url: https://git.example.com/lab/source-policy-config.git
          gpg:
            mode: head
            keys:
              - KEY_ID_LAB_DA_XAC_THUC
```

Thay key ID thật; không import private signing key vào repo-server. Fragment cần hợp nhất vào project hiện có mà vẫn giữ source/destination/kind restrictions. Review ai được sửa policy và keyring, vì họ thay đổi danh tính được tin cậy.

Mode head kiểm tra target commit/tag theo semantics tương ứng; strict kiểm tra lịch sử theo chính sách của công cụ, có tác động khi lịch sử cũ chưa ký hoặc key thay đổi. Không bật strict trên repository lâu năm rồi sửa lỗi bằng cách rewrite history hàng loạt. Chọn mức theo threat model và thử bằng repository lab trước.

Policy phải match URL source thực tế. Source không match policy không nên được xem là đã được xác minh. Với multi-source, lập mapping từng source với policy, không lấy một Git signature thành công làm bằng chứng cho mọi nguồn.

Git GPG áp cho nguồn Git được kiểm tra, không xác minh image trong manifest hoặc gói Helm/OCI bằng cách tự động. Tài liệu hiện cũng có giới hạn đối với ApplicationSet Git generator khi project được templated và sync local khi enforce source integrity. Đối chiếu [Git GnuPG verification](https://argo-cd.readthedocs.io/en/stable/user-guide/source-integrity-git-gpg/) trước áp dụng.

Chữ ký head không có nghĩa mọi thay đổi bên trong tree đã qua review đúng người; signer vẫn có thể ký nội dung sai hoặc merge đầu vào chưa phù hợp. Git branch protection, PR review và quyền người ký vẫn là phần của quyết định chấp nhận.

## 8. Đặt điểm kiểm soát ở CI và cluster

CI phản hồi sớm khi PR còn đang review; admission là hàng rào cho request tới API cluster, kể cả request không đi qua Argo CD. Hai lớp bổ sung nhau, nhưng phải cùng hiểu artifact và policy hiệu lực.

| Điểm kiểm soát | Điều nên kiểm tra | Giới hạn cần hiểu |
| --- | --- | --- |
| PR/CI | Nguồn, locks, render, full image inventory, signature/provenance và policy | Có thể bị bỏ qua nếu người dùng có đường deploy khác hoặc sửa chính workflow |
| Argo CD | Source/destination/kind, revision và integrity được cấu hình | Không mặc nhiên kiểm tra mọi container image/chart dependency |
| Admission | Đối tượng cuối được gửi tới API, sau các mutation liên quan | Phụ thuộc kind/subresource được match, exemptions và policy thực thi |
| Runtime | Image được chạy, readiness, hành vi và nguồn truy cập | Không thay thế quyết định cho phép trước đó |

Policy Pod kiểm tra được image của Pod tạo bởi Deployment/controller, nhưng Deployment có thể đã được API nhận trước khi Pod bị từ chối. Vì vậy Argo CD có thể sync resource khai báo thành công trong khi Deployment không khỏe. Cần nhìn trạng thái rollout/events, không chỉ phase của operation.

Để kiểm tra chữ ký/provenance ngay ở admission, cần engine/controller có khả năng xác minh theo trust policy đã triển khai và vận hành. Một CEL regex kiểm tra tên image không gọi registry, không kiểm chữ ký và không biết kết quả scan. Đừng gọi ví dụ kiểm tra chuỗi là “xác minh image”.

Ngoại lệ phải có người sở hữu, lý do, phạm vi artifact/namespace/thời gian và đường audit. Không cấp quyền tự gắn annotation `skip-verification=true` cho cùng người mà policy đang định kiểm soát.

## 9. Lab: pin image từ nguồn được phép và chặn reference ngoài policy

### 9.1. Phạm vi và điều kiện

Lab dùng một Git repo/config namespace riêng, không thử bằng production hoặc thay policy dùng chung. Nền tảng chuẩn bị Argo CD, registry lab, trust/credential đọc, một image HTTP lab được phát hành theo quy trình và quyền tạo admission policy dành riêng cho bài.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Kubernetes / Argo CD CLI context | `gitops-lab` / `lab-control` |
| Config repo | `https://git.example.com/lab/source-policy-config.git` |
| Application/project | `source-policy-lab` |
| Namespace Application | `argocd` |
| Namespace workload | `source-policy-workload` |
| Image repository duy nhất được guard cho phép | `registry.example.com/approved/lab-web` |
| Image digest | Digest thật đã xác minh, thay tất cả placeholder |
| Admission API | ValidatingAdmissionPolicy v1 được cluster hỗ trợ |

Image lab phải chạy HTTP 8080, `GET /` trả thành công, phù hợp platform node, có tài nguyên/probe phù hợp và có pull credentials nếu cần. Giá trị “approved” trong tên repository là một phần quy ước của lab; quyền publisher/promoter và verification phải làm cho quy ước ấy có ý nghĩa.

Kiểm tra API trước, theo [Kubernetes Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/). Tính năng stable từ Kubernetes 1.30, nhưng vẫn phải xác nhận khả năng phục vụ và cấu hình cluster thực tế:

```powershell
kubectl --context gitops-lab api-resources --api-group=admissionregistration.k8s.io
kubectl --context gitops-lab explain validatingadmissionpolicies.spec --api-version=admissionregistration.k8s.io/v1
```

Nếu cluster không có khả năng này, chọn policy engine đã được nền tảng vận hành hoặc chỉ hoàn tất CI analysis. Không tự cài controller/CRD hay đổi cấu hình API server dùng chung để làm demo chạy.

### 9.2. Chuẩn bị namespace và quyền sở hữu

Người quản trị xác nhận tên namespace/target chưa thuộc app khác rồi tạo riêng và gắn label để bật policy lab:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace source-policy-workload
kubectl --context gitops-lab label namespace source-policy-workload learning.example.com/image-source-policy=enforced-lab
```

Nếu namespace đã có, kiểm tra ownership và workloads trước; không xóa để tạo lại. Quyền thay namespace label, policy và binding thuộc nền tảng, không thuộc Application workload. Lab sẽ match cả tên namespace và opt-in label để tránh ảnh hưởng namespace khác vô tình dùng cùng label.

Nguồn cấu hình tách rõ:

```text
source-policy-config/
├── apps/lab-web/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── service.yaml
├── control/
│   ├── project.yaml
│   └── application.yaml
└── platform-lab/
    ├── image-source-policy.yaml
    └── image-source-binding.yaml
```

Application chỉ đọc apps/lab-web. Platform-lab có tài nguyên cluster-scoped, được quản trị qua nguồn nền tảng/quyền riêng; không cho project workload triển khai admission policy của chính nó.

## 10. Admission guard cho repository và cú pháp digest

### 10.1. Policy kiểm tra cả container thường, init và ephemeral

`platform-lab/image-source-policy.yaml`:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: lab-image-source-policy
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: [v1]
        operations: [CREATE, UPDATE]
        resources:
          - pods
          - pods/ephemeralcontainers
  validations:
    - expression: >-
        object.spec.containers.all(c,
          c.image.matches('^registry[.]example[.]com/approved/lab-web@sha256:[0-9a-f]{64}$'))
      message: 'Containers must use the approved lab repository with an explicit sha256 digest.'
    - expression: >-
        !has(object.spec.initContainers) ||
        object.spec.initContainers.all(c,
          c.image.matches('^registry[.]example[.]com/approved/lab-web@sha256:[0-9a-f]{64}$'))
      message: 'Init containers must use the approved lab repository with an explicit sha256 digest.'
    - expression: >-
        !has(object.spec.ephemeralContainers) ||
        object.spec.ephemeralContainers.all(c,
          c.image.matches('^registry[.]example[.]com/approved/lab-web@sha256:[0-9a-f]{64}$'))
      message: 'Ephemeral containers must use the approved lab repository with an explicit sha256 digest.'
```

Thay registry/repository literal trong cả ba biểu thức nếu lab dùng tên khác. Anchor `^...$` và dấu chấm literal tránh chấp nhận hostname giả có cùng prefix. Lab cố ý yêu cầu dạng không tag, chỉ repository@sha256; đây là quy tắc cú pháp hẹp, không phải toàn bộ grammar của mọi image reference hợp lệ trong Kubernetes.

Policy này chỉ kiểm tra reference. Mọi chuỗi digest đúng hình dạng trong repository đó đều qua phần điều kiện này, kể cả artifact chưa tồn tại hoặc chưa được verify. Việc chọn digest được chấp nhận vẫn dựa trên verification/PR của lab; production muốn enforce danh sách digest hoặc chữ ký cần lớp policy tương ứng.

Mở rộng nhiều repository bằng cấu trúc policy phù hợp sau review, không nới thành `.*` chỉ để sidecar mới qua được. Nếu mutating webhook thêm image ngoài quy tắc này, Pod có thể bị từ chối; dependency sidecar cũng phải được xét trong inventory và lộ trình triển khai.

### 10.2. Binding chỉ áp cho namespace lab

`platform-lab/image-source-binding.yaml`, ban đầu chạy quan sát:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: lab-image-source-binding
spec:
  policyName: lab-image-source-policy
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: source-policy-workload
        learning.example.com/image-source-policy: enforced-lab
```

Policy/binding là cluster-scoped nhưng điều kiện namespace thu hẹp request workload. Nếu không có binding match, sự tồn tại của policy chưa có nghĩa request đã được kiểm tra. Audit action còn cần hệ thống audit được cấu hình/thu thập để người vận hành quan sát được; nó không tự tạo dashboard.

Nền tảng review và apply qua nguồn sở hữu:

```powershell
kubectl --context gitops-lab apply --dry-run=server -f platform-lab/image-source-policy.yaml
kubectl --context gitops-lab apply --dry-run=server -f platform-lab/image-source-binding.yaml
kubectl --context gitops-lab apply -f platform-lab/image-source-policy.yaml
kubectl --context gitops-lab apply -f platform-lab/image-source-binding.yaml
kubectl --context gitops-lab get validatingadmissionpolicy lab-image-source-policy -o jsonpath='{.status.typeChecking.expressionWarnings}'
kubectl --context gitops-lab get validatingadmissionpolicybinding lab-image-source-binding -o yaml
```

Kiểm tra type warnings và các phép thử request trước khi chuyển chế độ. API chấp nhận object policy chưa chứng minh biểu thức đúng hoặc binding đang match. Không sửa `failurePolicy` thành Ignore chỉ để che một CEL error.

Sau khi quan sát đúng trên lab, đổi duy nhất action của binding trong nguồn sở hữu sang:

```yaml
validationActions:
  - Deny
```

Apply lại binding rồi thực hiện negative test. Warn/Audit ghi nhận vi phạm nhưng không chặn; chỉ kết quả Deny đúng policy mới chứng minh hàng rào đang từ chối. Không kết hợp Deny và Warn trong cùng binding. Xem [validation actions](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/#validation-actions).

## 11. Workload source và Application dùng digest đã chọn

### 11.1. Kustomization không kéo dependency ngoài

`apps/lab-web/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

`apps/lab-web/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lab-web
  template:
    metadata:
      labels:
        app: lab-web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/approved/lab-web@sha256:DIGEST_THUC_TE_64_KY_TU_HEX
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
```

`apps/lab-web/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: lab-web
spec:
  selector:
    app: lab-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Thay digest/registry thật, cấu hình pull identity/probe/resource theo fixture đã hoạt động. Chưa có artifact đã xác minh thì dừng phần rollout, không thay bằng image ngẫu nhiên chỉ để Pod Ready.

Render dùng version Kustomize tương thích Argo CD:

```powershell
kubectl kustomize apps/lab-web
```

Kỳ vọng đúng Deployment/Service, đúng image digest, không có placeholder, hook/sidecar/remote dependency ngoài inventory. Đây là fixture nhỏ do bạn kiểm soát; với chart phức tạp cần render đúng values và parser/policy có khả năng duyệt full inventory.

### 11.2. Application manual sync

Lưu AppProject đầy đủ ở phần 3 vào `control/project.yaml`. `control/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: source-policy-lab
  namespace: argocd
spec:
  project: source-policy-lab
  source:
    repoURL: https://git.example.com/lab/source-policy-config.git
    targetRevision: main
    path: apps/lab-web
  destination:
    server: https://kubernetes.default.svc
    namespace: source-policy-workload
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Commit qua PR với evidence của digest và render, merge vào main theo branch policy, rồi ghi Git SHA đã được chấp nhận. Git source vẫn theo main trong lab để quan sát promotion qua commit; image đã pin digest. Nếu chọn pin Application Git SHA, cập nhật pin qua nguồn sở hữu và ghi đúng revision được duyệt.

Khi namespace/admission guard đã được nền tảng xác nhận, seed Project/Application:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get source-policy-lab --refresh --argocd-context lab-control
argocd app manifests source-policy-lab --argocd-context lab-control
argocd app diff source-policy-lab --argocd-context lab-control
```

Fixture không chứa Secret; với nguồn có giải mã secret, không xuất toàn bộ manifest vào log dùng chung. Kiểm tra repo/path/destination/revision, image sau mọi override và inventory trước sync.

Chỉ khi nguồn/diff đúng mới sync:

```powershell
argocd app sync source-policy-lab --argocd-context lab-control
argocd app wait source-policy-lab --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n source-policy-workload rollout status deployment/lab-web --timeout=240s
```

Không dùng force/replace hoặc sửa policy để vượt lỗi admission chưa hiểu. Nếu Deployment được apply nhưng Pod bị chặn, xem events/status và nguyên nhân của guard hoặc policy khác.

### 11.3. Gắn bằng chứng với nguồn và Pod cuối cùng

```powershell
$app = argocd app get source-policy-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.status.sync.revision
$app.status.sync.status
$app.status.health.status
kubectl --context gitops-lab -n source-policy-workload get deployment lab-web -o jsonpath='{.spec.template.spec.containers[*].image}'
kubectl --context gitops-lab -n source-policy-workload get pods -l app=lab-web -o 'custom-columns=NAME:.metadata.name,IMAGES:.spec.containers[*].image,INIT_IMAGES:.spec.initContainers[*].image,IMAGE_IDS:.status.containerStatuses[*].imageID'
```

Đối chiếu commit main đã chấp nhận, manifest hiệu lực và Pod sau mutation. Chỉ đọc Deployment template sẽ bỏ sót sidecar do admission thêm ở Pod. Nếu runtime imageID dùng manifest platform, đối chiếu quan hệ index/platform theo artifact evidence, không sửa desired image cho khớp một chuỗi chưa hiểu.

Ghi nhận readiness và test HTTP theo giao kèo lab. Lệnh wait không tự xác minh digest có chữ ký; cosign pass cũng không tự chứng minh workload hoạt động. Hai nhóm bằng chứng cần được nối bằng cùng image reference/digest và revision.

## 12. Kiểm tra điều kiện chặn bằng server dry-run

### 12.1. Một fixture Pod để test admission

Tạo `tests/pod-approved.yaml` trong workspace lab riêng, ngoài source path của Application. Đây là request thử dry-run, không đưa Pod độc lập vào inventory workload:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-source-check
  namespace: source-policy-workload
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: registry.example.com/approved/lab-web@sha256:DIGEST_THUC_TE_64_KY_TU_HEX
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: [ALL]
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 128Mi
```

Thay digest thật, giữ namespace/name riêng chưa có object. Người chạy cần quyền create Pod lab cho phép gửi request; dry-run vẫn qua authentication/authorization/admission. Những policy khác của cluster cũng có thể từ chối, nên đọc đúng nguyên nhân thay vì coi mọi lỗi là image guard đã hoạt động.

```powershell
kubectl --context gitops-lab create --dry-run=server -f tests/pod-approved.yaml
if ($LASTEXITCODE -ne 0) { throw 'The approved fixture was rejected; inspect the actual policy/error' }
```

Kỳ vọng request được chấp nhận qua các điều kiện lab. Không có Pod được tạo và không có image pull trong phép thử này. Nó không chứng minh image tồn tại, chữ ký hợp lệ hay container chạy được.

### 12.2. Các biến thể phải bị từ chối

Từ fixture hợp lệ, tạo từng file riêng và chỉ thay điều kiện cần kiểm tra:

| File thử | Thay đổi image | Điều kiện mong đợi |
| --- | --- | --- |
| `pod-tag-only.yaml` | `registry.example.com/approved/lab-web:1.8.2` | Bị chặn vì thiếu digest theo quy tắc lab |
| `pod-wrong-repo.yaml` | Repository khác, giữ digest đúng hình dạng | Bị chặn vì ngoài repository được phép |
| `pod-lookalike-host.yaml` | `registry.example.com.evil.invalid/approved/lab-web@sha256:...` | Bị chặn vì hostname không khớp toàn chuỗi |
| `pod-unapproved-init.yaml` | Container thường hợp lệ, thêm initContainer dùng tag hoặc repo khác | Bị chặn bởi điều kiện initContainers |

Dấu ba chấm ở bảng chỉ biểu diễn phần digest; trong file dùng 64 hex thực tế, không dùng chuỗi placeholder không hợp lệ làm nguyên nhân chặn ngoài ý định.

Ví dụ lệnh cho một trường hợp âm:

```powershell
kubectl --context gitops-lab create --dry-run=server -f tests/pod-tag-only.yaml
$testExitCode = $LASTEXITCODE
if ($testExitCode -eq 0) { throw 'Tag-only request unexpectedly passed; verify binding mode/scope' }
```

Exit code khác 0 chưa đủ: thông báo phải chỉ ra policy/binding lab và validation bị vi phạm. Lỗi namespace không tồn tại, thiếu quyền hoặc schema sai không chứng minh admission guard từ chối image. Chạy lại fixture hợp lệ để có phép thử dương cùng điều kiện.

Với ephemeral container, rule đã match `pods/ephemeralcontainers` nhưng cần xác minh request UPDATE đúng subresource trên một Pod lab được phép. Dùng server dry-run của request đó theo client/runbook cluster, không thêm image debug thật ngoài policy rồi mới kiểm tra. Kiểm tra ở đường cập nhật Pod thông thường không thay thế phép thử subresource.

Không dùng `kubectl apply --dry-run=client` để chứng minh admission đang enforce: client dry-run không gọi validation server như phép thử trên. Cũng không lấy dry-run Deployment thành công làm bằng chứng tất cả Pod tương lai sẽ pass, vì controller chưa tạo Pod trong request đó.

### 12.3. Kiểm tra nguồn Git và integrity riêng

AppProject phải từ chối source repo ngoài danh sách, nhưng request thử cần dùng repository lab vô hại và Application riêng do người quản trị kiểm soát. Không đổi repo của app đang chạy sang nguồn không tin cậy để tạo negative test.

Nếu bật Source Integrity, chuẩn bị commit được ký đúng key và commit unsigned/khóa ngoài policy trong repo lab, kiểm tra comparison/sync bị ngăn theo bản cấu hình đã chọn. Ghi policy match, target revision và trạng thái lỗi thực. Không biến mode none thành cách sửa phép thử âm.

Thất bại xác minh nguồn mới không tự xóa hoặc rollback workload đã triển khai trước đó. Nó ngăn đường triển khai mới theo cơ chế tương ứng; response sự cố phải có hành động desired state/runtime riêng.

## 13. Chuỗi bằng chứng cho một release

Một record release hữu ích liên kết các đối tượng sau:

```text
Dịch vụ/môi trường: lab-web / lab
Config repository + commit được chấp nhận: URL và SHA thực tế
Nguồn package: không dùng package ngoài trong fixture này
Dependencies: danh sách hoặc xác nhận fixture không có remote dependency
Renderer: tool/version/cấu hình thực tế
Image: repository@sha256:digest đã xác minh
Signature/trust: key fingerprint hoặc identity/issuer và kết quả verification
Provenance: subject/builder/source/policy result nếu hệ thống yêu cầu
Admission: policy/binding revision, scope và các trường hợp dương/âm
Deployment: Application identity, revision hiệu lực, Pod image/imageID và rollout result
```

Đây là cấu trúc evidence, không phải lời tự khai “đã pass” để chép vào PR. Điền bằng kết quả thực và giữ liên kết tới run/artifact/commit có quyền truy cập phù hợp. Không lưu token, registry credential hoặc manifest secret vào record.

Nếu dùng chart/OCI, thêm chart version/package digest và values revision. Nếu dùng nguồn nhiều repository, ghi vector nguồn thay vì một SHA chung. Nếu source override thay đổi ngoài Git, ghi đầu vào đó và xử lý ownership; cùng Git SHA có thể không còn tạo cùng manifest.

CI report nên gắn với head/merge result cụ thể. Approval/check cũ không tự áp dụng cho PR đã đổi image, lockfile, values hoặc policy. Khi merge queue/rebase làm kết quả khác, thực hiện kiểm tra theo policy của hệ thống trên nội dung cuối được chấp nhận.

## 14. Promotion, ngoại lệ và thu hồi artifact

### 14.1. Promotion dùng lại artifact đã kiểm tra

Đưa cùng digest đã chấp nhận qua các môi trường nếu thiết kế cho phép, cùng cấu hình môi trường được review. Không rebuild cùng version cho mỗi môi trường rồi chỉ so tên tag; khi bytes khác nhau cần evidence mới.

Image updater có thể đề xuất digest/tag mới qua Git write-back/PR, nhưng filter SemVer/regex chỉ giới hạn ứng viên. Quy trình vẫn phải xác minh artifact, render và chấp nhận thay đổi. Nếu bot trực tiếp thay source override ngoài Git, phải có cơ chế tương đương được thiết kế rõ, không để nó lách gate PR đang áp dụng.

Với package/mirror, xác định thời điểm verification và nguồn tin cậy cuối cùng. Một proxy cache lưu nội dung không tự là vùng approved; cache có thể lấy artifact theo reference mutable hoặc lưu metadata cũ.

### 14.2. Ngoại lệ phải có phạm vi nhỏ

Có trường hợp cần image khẩn cấp chưa đạt một bước thông thường. Một ngoại lệ được quản trị nên chỉ rõ service/environment, digest cụ thể, lý do, người chấp nhận, hạn dùng và điều kiện gỡ. Giữ audit và kiểm tra bù phù hợp, không tắt admission toàn cluster.

Quyền sửa namespace label, AppProject integrity/sourceRepos, trust keyring, policy/binding và workflow kiểm tra là quyền thay ranh giới triển khai. Không để cùng người nhận policy tự tạo ngoại lệ rộng bằng một label/annotation tùy ý.

Khi dùng webhook xác minh ảnh, phải quyết định hành vi khi verifier/registry/transparency service lỗi và vận hành tính sẵn sàng của nó. Fail-open tạo đường đi khác với yêu cầu “phải verify”; fail-closed cần kế hoạch phục hồi có người sở hữu. Không đổi chế độ âm thầm giữa một incident rồi quên trả lại.

### 14.3. Thu hồi không đồng nghĩa admission đã dừng mọi thứ

Một digest từng được phép có thể về sau không còn được chấp nhận. Cập nhật trust/revocation/deny policy theo thiết kế, xác định workload đang dùng và xử lý chúng qua Git/vận hành. Admission thông thường áp vào request mới, không tự chấm dứt Pod đã chạy.

Pin digest ngăn thay nội dung dưới cùng reference, nhưng không ngăn artifact đó có lỗi. Chữ ký hợp lệ cũng không đảm bảo signer/build system không bị xâm phạm. Khi builder/key bị lộ, đánh giá toàn bộ scope artifact liên quan và không ký lại cùng nội dung đáng ngờ chỉ để gate tiếp tục pass.

Rollback cần artifact cũ còn pull được và phù hợp dữ liệu/config hiện tại. Giữ retention cho images, packages, signature/provenance và dependency của release được hỗ trợ. Xóa một tag bị lỗi không chắc ngăn pull theo digest hoặc xóa cache node; response phải dựa trên policy/runtime thật.

## 15. Chẩn đoán theo từng lớp kiểm soát

| Hiện tượng | Kiểm tra trước | Cách hiểu/hướng xử lý |
| --- | --- | --- |
| Repo đúng nhưng xuất hiện image ngoài dự định | Full render, subchart/hook/init và mutation | Tìm nguồn gián tiếp; sourceRepos không phải image allowlist |
| Cùng Git SHA render khác | Remote refs, lock/package bytes, values/override và renderer | Cố định/ghi nhận mọi đầu vào, không chỉ Git commit chính |
| Dependency build chọn phiên bản mới | Lock có tồn tại/đúng và bước update/build | Không dùng bước cập nhật lại để tái tạo release cũ |
| Chart version giống nhưng bytes khác | Repo immutability/package checksum/provenance | Xác minh nội dung đích, không chỉ version string |
| Cosign verify pass nhưng artifact không được phép | Trust identity/key và policy provenance/promotion | Chữ ký và quyết định phát hành là điều kiện riêng |
| Source Integrity không có tác dụng | Version/schema, repo URL match và policy mode/keyring | Không match policy không có nghĩa đã verify |
| Admission policy có object nhưng request vẫn qua | Binding/scope/actions, subresource và exclusions | Warn/Audit chưa Deny; kiểm tra namespace labels và request thực |
| Deployment sync xong nhưng không có Pod | Pod admission/events và controller status | API nhận template chưa chứng minh Pod được phép tạo |
| Pod bị chặn sau thêm service mesh | Image sidecar/init bị mutation | Bổ sung inventory/approval đúng dependency, không mở mọi registry |
| Image digest đúng nhưng ImagePullBackOff | Artifact/manifest tồn tại, registry auth/trust/platform và network | Lỗi pull không được sửa bằng bỏ pin digest |
| Runtime imageID khác digest desired | Index đa kiến trúc so với manifest platform | Đối chiếu quan hệ artifact, không so chuỗi đơn giản |
| Rollback không chạy được | Retention/dependencies/credential và compatibility | Chuẩn bị đường khôi phục đủ artifact/config, không chỉ Git revert |

Không sửa một lỗi registry permission bằng mở sourceRepos, không sửa chữ ký sai bằng đổi trust thành mọi key, và không sửa typo CEL bằng fail-open vô thời hạn. Xác định lớp quyết định nào từ chối rồi sửa đúng nguyên nhân trong nguồn sở hữu.

## 16. Tiêu chí hoàn thành và dọn lab

Bạn đạt mục tiêu khi inventory được image/package/dependency trực tiếp lẫn gián tiếp, phân biệt digest với signature/provenance và chỉ ra từng lớp enforce. Phải giải thích được vì sao repo được phép, chart version cố định hoặc app Healthy riêng lẻ chưa chứng minh toàn bộ chuỗi được chấp nhận.

Với lab, cần có evidence image digest đã xác minh, manifest/source revision đúng, guard áp đúng namespace, request hợp lệ pass và request sai bị chính policy lab từ chối ở Deny. Sau sync, Pod cuối cùng và rollout phải khớp nguồn đã chấp nhận. Phần Source Integrity/verification nâng cao chỉ được ghi đã hoàn thành khi thực sự cấu hình và kiểm chứng trên bản hỗ trợ.

Khi dọn, xác nhận namespace/app/record nào dành riêng cho lab. Xử lý workload/Application theo ownership/finalizer/cascade, sau đó policy binding/policy riêng của lab qua nguồn nền tảng. Không xóa policy hoặc public trust key dùng chung cho release khác.

Bỏ binding hoặc label opt-in có thể làm namespace mất hàng rào; không dùng thao tác đó như cách dọn khi workload vẫn cần được bảo vệ. Không xóa images/packages/signatures đang phục vụ môi trường khác hoặc còn trong retention rollback. Thu hồi credential/identity lab qua hệ thống cấp phát thay vì chỉ xóa file khỏi checkout.