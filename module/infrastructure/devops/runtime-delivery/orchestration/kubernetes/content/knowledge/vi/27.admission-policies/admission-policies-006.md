# Thực thi quy tắc label, registry, quyền chạy và cấu hình bắt buộc

Một nhóm phát triển gửi Deployment lên Kubernetes. Manifest hoạt động trên máy cá nhân, nhưng không khai báo nhãn người chịu trách nhiệm, sử dụng image lấy từ registry bất kỳ, chạy container bằng tài khoản root và không có CPU/memory requests. Nếu API server nhận mọi manifest như vậy, tổ chức khó xác định ai sở hữu tài nguyên, khó kiểm soát nguồn phần mềm, tăng nguy cơ container bị khai thác và mất khả năng dự báo tài nguyên cluster.

**Admission policy** cho phép tổ chức đặt những “hàng rào” ở cửa Kubernetes API: yêu cầu **labels hợp lệ**, kiểm soát **image registry**, từ chối **securityContext không an toàn** và bắt buộc **một số cấu hình** trước khi đối tượng được lưu hoặc workload được tạo. Tuy nhiên, policy có hiệu quả chỉ khi được áp đúng **loại tài nguyên, phiên bản API, hành động CREATE/UPDATE, namespace và đường đi controller**. Một policy kiểm tra Pod có thể chặn Pod mới mà không hề chặn việc tạo Deployment trước đó; một quy tắc về chuỗi tên image không tự xác minh chữ ký hoặc nội dung image thực tế.

> **Admission policy kiểm soát yêu cầu gửi tới kube-apiserver; nó không thay chứng thực người dùng, RBAC, scheduler, container runtime, image scanning hoặc kiểm tra ứng dụng đang chạy.** Thiết kế an toàn phải kết hợp chính sách khai báo, xác minh thực thi, cách triển khai từng bước và ngoại lệ được kiểm soát.

Bài này nằm trong chương **Admission và chính sách** của mô-đun Kubernetes `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Phạm vi mô-đun là cơ chế điều phối từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát, khắc phục sự cố workload theo trạng thái mong muốn và vận hành an toàn. Nội dung tập trung trực tiếp vào **thực thi quy tắc label, registry, quyền chạy và cấu hình bắt buộc** theo cách có thể quan sát, kiểm thử và rollback.

Sau khi học, bạn có thể:

1. Chỉ rõ vị trí của **mutating admission**, **validating admission** và **Pod Security Admission (PSA)** trong luồng yêu cầu Kubernetes API.
2. Viết chính sách label cho metadata của Pod, Deployment và Pod template, phân biệt controller labels với Pod labels.
3. Hiểu các mức kiểm soát image: cho phép registry, namespace/repository, tag/digest, provenance/signature và image pull thực tế.
4. Buộc Pod chạy non-root, không privileged, bỏ Linux capabilities, dùng Seccomp phù hợp qua Pod Security Standards hoặc policy bổ sung.
5. Kiểm tra cấu hình bắt buộc như CPU/memory requests/limits, probes, ServiceAccount/token handling và các ràng buộc riêng theo loại workload.
6. Đọc mẫu `ValidatingAdmissionPolicy` dùng **CEL** và `ValidatingAdmissionPolicyBinding`, phân biệt `Deny`, `Warn` và `Audit`.
7. Biết khi nào phải dùng mutating/validating webhooks hoặc policy engine thay vì một CEL expression đơn giản.
8. Thiết kế vòng **observe → warn/audit → sửa manifest → deny có kiểm soát**, tránh làm ngừng Deployment hoặc hệ thống controllers.
9. Thực hành với **server-side dry-run** và workload giả trong namespace cô lập, không tự cài policy cluster-scoped.
10. Điều tra lỗi `Forbidden`/webhook timeout/invalid policy, tách admission khỏi RBAC, image pull và runtime errors.

## 1. Một yêu cầu Kubernetes đi qua những lớp nào?

~~~mermaid
flowchart TD
    C["kubectl / GitOps / Controller"] --> API["kube-apiserver"]
    API --> AUTHN["Authentication: ai gọi API?"]
    AUTHN --> AUTHZ["Authorization: có quyền verb/resource?"]
    AUTHZ --> MUT["Mutating admission + built-in defaulting"]
    MUT --> VAL["Validating admission / policy"]
    VAL --> STORE["Lưu API object (etcd)"]
    STORE --> CTRL["Deployment/ReplicaSet controller"]
    CTRL -->|CREATE Pod| API
    STORE --> SCH["Scheduler / kubelet / CRI"]
    AUTHZ -.->|Deny| ERR["Request bị từ chối"]
    VAL -.->|Deny| ERR
~~~

Sơ đồ mang tính khái quát, không liệt kê toàn bộ cơ chế request processing hoặc thứ tự chi tiết giữa mọi built-in và webhook. **Mỗi lần controller tạo Pod là một yêu cầu API riêng**, có thể đi qua admission dù Deployment trước đó đã được tạo.

### 1.1. Authentication, authorization và admission khác nhau

| Lớp | Câu hỏi | Ví dụ bị từ chối |
| --- | --- | --- |
| **Authentication (AuthN)** | API server nhận diện principal nào? | Token/kubeconfig không hợp lệ |
| **Authorization (AuthZ)** | Principal có được `create deployments.apps` không? | RBAC không cấp verb/resource trong namespace |
| **Mutating admission** | Có bổ sung/thay field theo chính sách không? | Thêm nhãn mặc định, set resources, inject sidecar khi hệ thống hỗ trợ |
| **Validating admission** | Object cuối cùng có thỏa quy tắc không? | Thiếu `owner` label, image sai registry, `privileged: true` |
| **Scheduler/kubelet/runtime** | Pod được đặt ở đâu và container chạy được không? | `Insufficient memory`, `ImagePullBackOff`, seccomp profile thiếu |
| **Application** | Workload có phục vụ đúng và an toàn không? | Readiness fail, HTTP 401/403, lỗi cấu hình nghiệp vụ |

**Admission không cấp quyền cho principal đã bị RBAC từ chối.** Một user có quyền tạo Deployment cũng chưa chắc được tạo **mọi Deployment**: admission có thể từ chối manifests không đạt policy.

### 1.2. Admission xét CREATE/UPDATE và nhiều loại request khác nhau

Ví dụ:

~~~text
Developer:
  CREATE Deployment/orders-api
    → Validating policy cho Deployment có thể kiểm tra spec.template.
    → Deployment được lưu nếu được phép.

Deployment controller:
  CREATE ReplicaSet/orders-api-xxxx
    → Admission đánh giá ReplicaSet request nếu có rule phù hợp.

ReplicaSet controller:
  CREATE Pod/orders-api-xxxx-yyyy
    → Admission đánh giá Pod + Pod Security Admission.
    → Pod có thể bị từ chối dù Deployment đã được lưu.
~~~

Khi tạo policy, phải xác định **resourceRules** chứa `pods`, `deployments`, `statefulsets`, `jobs`, `cronjobs`, `replicasets`, hay tổ hợp phù hợp. Mỗi loại có **đường dẫn Pod template khác nhau**:

| Resource | Đường dẫn Pod spec |
| --- | --- |
| `Pod` | `spec` |
| `Deployment` / `StatefulSet` / `DaemonSet` / `ReplicaSet` | `spec.template.spec` |
| `Job` | `spec.template.spec` |
| `CronJob` | `spec.jobTemplate.spec.template.spec` |

**Không copy cùng một CEL expression truy cập `object.spec.containers` cho mọi kind.** Với Deployment, containers nằm dưới `object.spec.template.spec.containers`. Một expression không tương thích schema có thể gây evaluation error, deny hoặc warnings tùy failure policy và actions.

### 1.3. Policy khai báo khác thực tế runtime

Validating admission có thể kiểm tra một chuỗi image bắt đầu bằng prefix được duyệt hoặc `runAsNonRoot: true`. Nhưng nó **không chứng minh** image có chữ ký hợp lệ, phần mềm không có CVE, UID thực tế chạy đúng ý định trong mọi đường đi hay application không bị lỗi sau khi start.

Để kiểm tra toàn diện cần thêm:

- **Registry/access control, image signing/attestation và vulnerability scanning** nếu chuỗi cung ứng yêu cầu.
- **Pod Security Admission** và runtime/container securityContext.
- **Scheduler/resource quotas** để đặt Pod và quản lý capacity.
- **Monitoring/audit** để phát hiện policy violations, drift và lỗi controller.
- **Application smoke tests** để xác minh rollout và tính đúng đắn nghiệp vụ.

## 2. Chọn cơ chế thực thi policy

Không phải mọi quy tắc đều cần viết admission webhook tùy chỉnh. Kubernetes có các cơ chế built-in và mở rộng:

| Công cụ | Tác dụng chính | Khi cân nhắc |
| --- | --- | --- |
| **Pod Security Admission (PSA)** | Enforce/warn/audit bộ Pod Security Standards cho những rủi ro Pod phổ biến | Cấm privileged, yêu cầu non-root/seccomp/capabilities theo level |
| **ValidatingAdmissionPolicy + CEL** | Kiểm tra khai báo theo biểu thức trên request object, không cần webhook HTTP riêng | Mandatory labels, prefix image, presence checks, các quy tắc thuần trên object |
| **Validating admission webhook** | Chạy logic kiểm tra ở service riêng | Cần logic phức tạp, tích hợp hệ thống ngoài hoặc thư viện/policy engine |
| **Mutating admission webhook** | Điều chỉnh object theo policy khi request được tạo/cập nhật | Default/inject labels, image rewrite, sidecar, resources; cần quản lý side effects |
| **Policy engine** như <escape>Kyverno</escape> hoặc <escape>OPA Gatekeeper</escape> | Trải nghiệm viết, audit, policy library, governance theo implementation | Tổ chức có nhiều quy tắc, workflow exceptions và reporting |
| **Validating admission policies từ provider** | Policy built-in/managed theo nhà cung cấp cluster | Khi cluster managed đã có guardrails |
| **CI lint / GitOps policy as code** | Kiểm tra sớm trước khi gửi API | Feedback nhanh, nhưng không phải chốt chặn cho mọi API clients |

**Việc nêu tên công cụ không có nghĩa chúng được cài sẵn.** Kiểm tra cluster thực và version hỗ trợ; không tự cài một controller cluster-scoped chỉ để hoàn thành lab.

### 2.1. Pod Security Admission: baseline cho quyền chạy

Pod Security Admission có thể dùng namespace labels:

~~~yaml
# METADATA namespace minh họa, KHÔNG apply lên namespace dùng chung
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

Các mức thường gặp là **`privileged`**, **`baseline`** và **`restricted`**. Các modes:

- **`enforce`:** từ chối Pod không đạt chính sách khi thao tác được đánh giá.
- **`warn`:** phát cảnh báo cho API client nhưng không tự deny chỉ vì mode warn.
- **`audit`:** bổ sung thông tin audit khi có policy violation theo cấu hình audit.

**PSA enforcement chủ yếu tác động trực tiếp tới Pod admission**, trong khi warning/audit có thể áp lên workload resources chứa Pod template để giúp phát hiện sớm. Không giả định CREATE Deployment luôn bị PSA deny trước khi controller tạo Pod; cần kiểm chứng behavior theo resource, mode và version.

### 2.2. ValidatingAdmissionPolicy dựa trên CEL

`ValidatingAdmissionPolicy` là API resource cluster-scoped ở `admissionregistration.k8s.io/v1` trên Kubernetes versions hỗ trợ; cơ chế CEL validation được đưa tới trạng thái stable trong các phiên bản Kubernetes hiện đại (từ v1.30). **Chính cluster đang dùng mới là nguồn xác nhận served API và feature support**.

Cần **hai object**:

1. **`ValidatingAdmissionPolicy`**: định nghĩa match rules, CEL validations, failurePolicy, optional variables/parameters.
2. **`ValidatingAdmissionPolicyBinding`**: nối policy với phạm vi target và actions **`Deny`, `Warn`, `Audit`**.

Chỉ tạo Policy mà không có Binding phù hợp thì **không tự áp lên mọi request**. Cả hai là cluster-scoped; không được tạo chúng trong namespace của app như Deployment.

### 2.3. Khi nào dùng mutate?

Hai yêu cầu:

~~~text
Quy tắc A:
  "Pod bắt buộc có nhãn owner."
  → Validating admission có thể từ chối nếu thiếu.

Quy tắc B:
  "Nếu thiếu nhãn owner thì thêm mặc định dựa trên namespace."
  → Cần mutation/defaulting, thường qua mutating webhook
    hoặc cơ chế mutating admission phù hợp phiên bản/platform.
~~~

**ValidatingAdmissionPolicy không tự thêm nhãn**. Trong các bản Kubernetes hỗ trợ MutatingAdmissionPolicy/CEL mutation hoặc các cơ chế admission khác, cần kiểm tra **feature/API/version** và tính chất riêng; không giả định luôn có ở mọi cluster.

Mutation cũng có rủi ro: nếu giá trị mặc định sai owner/tenant, một resource có thể được gắn metadata không trung thực. Với thông tin chịu trách nhiệm và phân loại dữ liệu, nhiều tổ chức chọn **require explicit values** thay vì tự gán bừa.

## 3. Quy tắc label bắt buộc phải đúng chỗ

Labels là metadata dạng key/value dùng cho **selector, tổ chức, billing/ownership, inventory và policy**. Admission có thể yêu cầu các labels như:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/part-of: commerce
    owner: team-orders
    environment: staging
    cost-center: demo-ops
~~~

Các nhãn chỉ là ví dụ. Chuẩn Kubernetes có những recommended application labels như `app.kubernetes.io/name` và `app.kubernetes.io/part-of`, còn `owner`, `environment`, `cost-center` trong ví dụ là **quy ước nội bộ**, không mặc định có giá trị ngữ nghĩa thống nhất trên mọi cluster.

### 3.1. Label Deployment không tự đồng nghĩa Pod có label đó

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
    owner: team-orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        owner: team-orders
    spec:
      containers:
        - name: app
          image: registry.example.invalid/team/orders@sha256:REPLACE_WITH_VALID_DIGEST
~~~

Ở đây:

- `metadata.labels` ở gốc thuộc **Deployment object**.
- `spec.template.metadata.labels` là labels được đưa vào **Pod template**, sau đó Pod/ReplicaSet controller sử dụng.
- `spec.selector.matchLabels` ràng buộc cách Deployment nhận diện Pod của mình; không được tùy tiện thay selector sau khi Deployment đã tạo.
- Một policy chỉ kiểm tra Deployment root labels **không đủ bảo đảm Pod mới có `owner`** nếu template thiếu.
- Một policy chỉ kiểm tra Pod labels có thể chặn Pod mới nhưng tạo Deployment vẫn thành công, khiến rollout không hoàn tất.

Image/digest trong ví dụ là **placeholder không chạy được**. Các manifests minh họa trong bài không được áp cho production nếu chưa thay bằng nguồn và digest đã được phê duyệt.

### 3.2. Chọn labels theo mục đích thay vì bắt tất cả tài nguyên

| Loại nhãn | Ví dụ | Khi cần validate |
| --- | --- | --- |
| Nhận diện ứng dụng | `app.kubernetes.io/name` | Deployment, Pod template, Service selector |
| Chủ sở hữu | `owner` | Workloads có lifecycle/chi phí cần ownership |
| Môi trường | `environment` | Khi tổ chức cần rõ dev/staging/prod nhưng namespace/cluster context mới là nguồn tin đáng tin |
| Cost attribution | `cost-center` | Workloads có chargeback/showback |
| Data classification | `data-classification` | Khi cần policy trên workload và được quản lý đáng tin |
| Release/revision | `app.kubernetes.io/version` | Trace rollout, không nhất thiết chốt ở mọi object |

Không gắn nhãn `environment: production` vào namespace staging rồi coi nó đã tạo ranh giới thực. **Labels thường do người gửi manifest đặt, nên không mặc định đáng tin cho quyết định bảo mật nhạy cảm** nếu không có policy kiểm soát ai được gắn/sửa nhãn.

### 3.3. Validate tên và giá trị label

Kubernetes có quy tắc cú pháp cho label keys/values. Admission bổ sung có thể yêu cầu:

- `owner` không rỗng và thuộc một danh sách nhóm hợp lệ.
- `cost-center` theo mã phòng ban.
- `app.kubernetes.io/name` nhất quán với selector/template.
- Không cho user tự đặt các protected labels dành riêng platform controller.

**Không dùng validation expression quá chặt khiến built-in controllers không thể tạo Pods**. Với Deployment, ServiceAccount, CronJob và các controllers, phải kiểm tra metadata nào được kế thừa và metadata nào chỉ có ở template; nếu bắt nhãn không được propagation, Pod CREATE sẽ bị từ chối.

### 3.4. Nhãn động không phải lúc nào nên bị kiểm tra trên UPDATE

Khi policy đòi `owner` trên mọi `UPDATE`, một Pod cũ thiếu owner có thể bị **block ngay cả khi chỉ đổi một field hợp lệ**. Trước khi bật Deny:

1. Inventory resource cũ và mức thiếu nhãn.
2. Chạy `Warn/Audit` để thấy tác động.
3. Sửa templates/controllers trước, sau đó migrate existing objects.
4. Quyết định xử lý UPDATE có xét `oldObject`/migration window hay không.
5. Cân nhắc metadata được controllers tự bổ sung/điều chỉnh.

Không dùng một quy tắc deny “từ hôm nay mọi UPDATE đều phải có 20 labels” mà thiếu kế hoạch cho legacy workloads.

## 4. Kiểm soát image registry và nguồn phần mềm

Một image reference có thể có nhiều dạng:

~~~text
nginx
nginx:1.27
docker.io/library/nginx:1.27
registry.internal.example/team/orders:v2
registry.internal.example:5000/team/orders@sha256:<64 hex chars>
~~~

Những giá trị trên **không tương đương về mặt kiểm soát nguồn**. Image `nginx` hoặc `nginx:1.27` dùng quy tắc tên registry mặc định của runtime và có thể không xuất phát từ registry nội bộ. Image `:latest` hoặc tag khác có thể bị cập nhật theo chính sách registry, còn image reference có digest pin nội dung manifest cụ thể hơn — nhưng **digest không chứng minh image đáng tin nếu không xác minh provenance/signature**.

### 4.1. Các mức yêu cầu khác nhau

| Mức kiểm soát | Quy tắc ví dụ | Bảo đảm và giới hạn |
| --- | --- | --- |
| **Allowlist registry host** | Chỉ chấp nhận host `registry.company.example` | Giảm nguồn image, chưa kiểm tra repository hoặc chữ ký |
| **Allowlist project/repository** | Chỉ `registry.company.example/approved/` | Giới hạn namespace image; cần kiểm tra canonical host/reference |
| **Cấm floating tags** | Không cho `:latest` hoặc bắt digest | Giảm drift; không loại bỏ image độc hại có digest hợp lệ |
| **Pin digest** | `@sha256:...` | Gắn với manifest digest; cần bảo vệ quyền push/retention |
| **Ký image / attestation** | Verify signature/provenance bằng policy engine được duyệt | Cần verify đúng identity, trusted keys, attestations, registry access |
| **Quét lỗ hổng** | Image scanning trong CI/registry/runtime | CVE findings tùy độ mới dữ liệu và exception management |
| **Runtime image pull** | ImagePullSecret/registry auth, TLS/CA, digest tồn tại | Chỉ được biết khi kubelet/CRI pull image; admission không tự đảm bảo pull thành công |

Một policy chỉ dùng `startsWith("registry.company.example")` có thể cho lọt host `registry.company.example.attacker.invalid` vì thiếu dấu phân cách. Một quy tắc prefix chặt hơn như `startsWith("registry.company.example/")` giảm nhầm lẫn cơ bản, nhưng vẫn cần canonical image parsing, registry ports/mirrors, case/reference rules và threat model.

### 4.2. Minh họa allowlist bằng CEL cho Pod image strings

Đoạn CEL sau dùng để giải thích logic, **không phải rule đầy đủ cho toàn bộ loại image reference**:

~~~cel
object.spec.containers.all(c,
  c.image.startsWith('registry.example.invalid/approved/')
)
~~~

Giải thích:

- `object` là Pod object trong ngữ cảnh `ValidatingAdmissionPolicy`.
- `containers.all(c, ...)` yêu cầu **mọi** regular container thỏa điều kiện.
- Nếu thêm init containers hoặc ephemeral containers, cần **viết chính sách xét cả chúng** theo API/schema thực; không được bỏ qua sidecars/init có image từ nguồn khác.
- Host `registry.example.invalid` là **placeholder dành cho bài học**, không nên dùng làm registry hợp lệ ngoài lab.
- Prefix chỉ là kiểm tra chuỗi, không thay parser/verification của image references.

Đoạn kiểm tra thiếu:

- Kiểm tra image thật có tồn tại/pull được không.
- Xác minh chữ ký, SLSA provenance hoặc SBOM.
- Kiểm tra image tag có bị mutable hay không.
- Kiểm tra registry mirror và runtime có resolve reference đúng host không.
- Xác minh security posture của image đã chạy.

### 4.3. Bắt digest đúng mức

Nếu nhóm muốn bắt digest, một biểu thức đơn giản:

~~~cel
object.spec.containers.all(c,
  c.image.contains('@sha256:')
)
~~~

**Chưa đủ an toàn cho production.** Một chuỗi tùy ý chứa `@sha256:` vẫn có thể không phải image reference hợp lệ; cần anchor/pattern phù hợp hoặc parser đáng tin, và vẫn phải xác minh nguồn/chữ ký nếu chính sách yêu cầu.

Với một policy nghiêm túc, nên:

1. Định nghĩa registry/repository được phép bằng **canonical reference**.
2. Bắt `@sha256:<64 ký tự hex>` theo parser hoặc regex có anchor được kiểm chứng.
3. Xử lý host port, subpaths, image index/multi-architecture manifests và OCI digests.
4. Kiểm soát quyền push, tag immutability, image retention và garbage collection.
5. Bổ sung signature/provenance verification khi cần.
6. Ghi exception cho image platform/system controllers và registry migration có thời hạn.

**Không tự động chuyển tất cả image từ tag sang digest trong admission nếu chưa có cơ chế resolve đáng tin**. Một mutating webhook có thể rewrite image reference, nhưng cần registry lookup, caching, TLS/auth, failure behavior và xác nhận source → target mapping để tránh supply-chain confusion.

### 4.4. Vì sao Pod và Pod template phải được kiểm tra

Ví dụ Deployment có image hợp lệ ở Pod template, nhưng một CronJob dùng image ngoại lệ:

~~~yaml
# Đoạn CronJob.spec: containers nằm sâu hơn Deployment
jobTemplate:
  spec:
    template:
      spec:
        containers:
          - name: batch
            image: docker.io/library/busybox:1.36
        restartPolicy: OnFailure
~~~

Policy dành cho `pods` có thể chặn Pod do Job controller tạo, nhưng CronJob vẫn tồn tại và lịch chạy thất bại. Muốn **feedback sớm tại manifest của người triển khai**, policy cũng phải kiểm tra `CronJob` ở đường dẫn `spec.jobTemplate.spec.template.spec.containers`, hoặc dùng policy engine hiểu Pod templates.

### 4.5. Tên registry không phải bằng chứng nguồn gốc

Nếu registry nội bộ cho phép push từ mọi nguồn mà không kiểm soát quyền, một image độc hại vẫn có thể nằm đúng prefix. Bởi vậy nên có **Build provenance → signed artifact → admission verification → runtime monitoring**, chứ không chỉ điều kiện string startsWith.

## 5. Thực thi quyền chạy container và Pod Security Standards

Một Pod có thể hợp lệ về cấu trúc nhưng sử dụng quyền quá rộng:

~~~yaml
# ANTI-PATTERN minh họa; không apply
securityContext:
  privileged: true
  runAsUser: 0
  allowPrivilegeEscalation: true
~~~

Admission có thể cấm những cấu hình đó. **Kubernetes Pod Security Standards (PSS)** cung cấp baseline đáng dùng trước khi tự viết hàng loạt quy tắc giống nhau.

### 5.1. Những trường thường phải kiểm soát

| Field / hành vi | Nguy cơ hoặc mục tiêu | Cơ chế áp |
| --- | --- | --- |
| `privileged: true` | Container có đặc quyền rộng, tăng rủi ro với node | PSS Baseline/Restricted hoặc custom validation |
| `allowPrivilegeEscalation: false` | Giảm khả năng nâng quyền process | PSS Restricted trên Linux, validation bổ sung |
| `runAsNonRoot: true` | Yêu cầu chạy non-root | PSS Restricted, image/UID compatibility |
| `runAsUser: 0` | Chạy root trong container | PSS Restricted hoặc policy tổ chức |
| `capabilities.drop: ["ALL"]` | Loại bỏ Linux capabilities không cần | PSS Restricted |
| `seccompProfile: RuntimeDefault` | Giảm syscall attack surface | PSS Restricted/validation, node runtime support |
| `readOnlyRootFilesystem: true` | Giảm writable container layer | Thường cần policy riêng, không suy mọi PSS level tự bắt buộc |
| `hostNetwork`, `hostPID`, `hostIPC` | Giảm cô lập namespaces | PSS và policy tương ứng |
| `hostPath` | Có thể truy cập host filesystem | PSS, admission validation |
| `hostPort` | Ràng buộc cổng host, giảm tính linh hoạt node | PSS/policy theo tổ chức |
| `automountServiceAccountToken: false` | Giảm bề mặt lộ API token nếu app không cần | Policy theo workload; không thể bắt false cho mọi controller cần K8s API |

**Một policy tổ chức không được coi các giá trị trên là áp dụng giống hệt cho mọi Pod**. Hệ thống platform có controllers, CNI, CSI drivers hoặc DaemonSets cần những quyền đặc thù. Cần exception scope hẹp và trust quản lý rõ.

### 5.2. Namespace PSA enforcement

Ví dụ metadata namespace:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

**Không apply ví dụ này lên namespace có workloads đang chạy** khi chưa có migration plan. `enforce-version: latest` có thể thay cách đánh giá khi cluster upgrade; production thường cần version pin/upgrade review phù hợp mục tiêu. Namespace labels do platform quản lý phải được bảo vệ, nếu không người dùng có quyền đổi namespace metadata có thể nới policy.

### 5.3. Mẫu Pod chạy non-root phù hợp tinh thần Restricted

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-demo
  labels:
    app.kubernetes.io/name: restricted-demo
    owner: demo-team
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/approved/demo@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          memory: 128Mi
~~~

**Chỉ là mẫu**, image/digest không tồn tại thực tế. Nếu app cần ghi file, thêm writable volume được phép và quyền UID phù hợp. Một Pod hợp PSS chưa chắc hợp với policy nội bộ bắt probe, digest, ResourceQuota hoặc cost-center.

### 5.4. Đừng tự viết policy khiến securityContext ở Pod-level bị bỏ qua

Trong Kubernetes, một số thuộc tính có thể đặt ở Pod-level **hoặc container-level**, ví dụ `runAsNonRoot` và `seccompProfile`. Nếu policy CEL chỉ chấp nhận `container.securityContext.runAsNonRoot == true` mà không xét Pod-level effective setting, một Pod an toàn theo policy Pod-level vẫn có thể bị từ chối không cần thiết.

Ngược lại, **container override** có thể làm một container chạy khác Pod default. Khi thiết kế validation, phải hiểu inheritance và precedence theo API schema; đồng thời kiểm tra `containers`, `initContainers`, `ephemeralContainers` và các ngoại lệ platform cho phép.

### 5.5. Admission policy không thay security verification ở node

PSA có thể chấp nhận `seccompProfile: RuntimeDefault` vì manifest đúng. Điều đó **không tự chứng minh** kernel/CRI/node đang áp seccomp filter như kỳ vọng. AppArmor/SELinux cũng phụ thuộc node LSM, profile và labels thực; mount CSI còn có chính sách volume riêng.

Các policy kiểm tra trạng thái mong muốn; đội vận hành vẫn cần **node runtime validation**, audit, readiness, logs và security testing phù hợp.

## 6. Quy tắc cấu hình bắt buộc: chọn điều gì đáng enforce?

Một bộ policy phổ biến bắt workload khai các trường:

- **Resources requests/limits**: CPU/memory để scheduler, quota và chi phí có thông tin.
- **Readiness probe**: giúp Service/EndpointSlice biết Pod đã sẵn sàng nhận traffic.
- **Liveness/startup probe**: chỉ dùng khi ý nghĩa ứng dụng và startup behavior phù hợp; đặt sai có thể gây restart loop.
- **ServiceAccount**: dedicated identity khi cần Kubernetes API; tắt automount cho ứng dụng không cần.
- **SecurityContext**: non-root, seccomp, capabilities, filesystem controls theo platform.
- **Labels/annotations**: owner, part-of, cost-center, data classification khi policy yêu cầu.
- **Image policy**: registry/digest/supply-chain verification.
- **Storage controls**: cấm hostPath tùy tiện, chỉ allow PVC/CSI StorageClass phù hợp dữ liệu.
- **Placement controls**: nodeSelector/tolerations/affinity khi workload có hardware/security requirements.

Không phải mọi yêu cầu đúng với **mọi loại Pod**. Một batch Job ngắn hạn không nhất thiết cần readiness HTTP probe; một CronJob không serve network, một sidecar proxy có lifecycle riêng, còn kube-system controllers có security needs khác workload nghiệp vụ.

### 6.1. Resources requests/limits

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 128Mi
  limits:
    memory: 512Mi
~~~

Ở đây CPU request dùng cho scheduling/accounting, memory request giúp scheduler placement, còn memory limit có thể dẫn đến OOM khi vượt. **Không nhất thiết cần CPU limit cho mọi dịch vụ**; một policy bắt limits.cpu cứng có thể gây throttling khi CPU burst. Phải thống nhất với mục tiêu cluster, ResourceQuota/LimitRange, workload SLO và VPA/HPA.

Nếu một mutating webhook tự thêm requests/limits, cần xác định nguồn default và không tạo conflict với LimitRange hay VPA mutation. Một validating policy có thể **bắt trường tồn tại**, nhưng không tự tính resource values phù hợp.

### 6.2. Mandatory probe phải theo loại workload

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
~~~

Một policy đơn giản `containers.all(c, has(c.readinessProbe))` có thể từ chối sidecars, init containers hoặc batch workers vốn không cung cấp HTTP traffic. Cần scoped policy cho **serving workloads**, hoặc cho phép alternative probes/semantic exceptions theo resource/kind.

**Probe tồn tại không chứng minh probe đúng**: endpoint `/ready` có thể luôn trả 200 dù DB/backend đang lỗi. Phải test readiness semantics trong ứng dụng.

### 6.3. ServiceAccount và token mount

~~~yaml
spec:
  automountServiceAccountToken: false
~~~

Đây là baseline tốt cho app không cần gọi Kubernetes API. Tuy nhiên controllers/operators có thể cần ServiceAccount credential. Một validating rule bắt false trên **mọi Pod** có thể làm platform controllers thất bại. Chọn policy theo workload namespace, ServiceAccount allowlist hoặc phân loại tài nguyên đã được platform xác minh.

Không dùng admission để thay Kubernetes RBAC: Pod có token vẫn phải được cấp quyền `get/list/watch/create` theo Role/RoleBinding phù hợp.

### 6.4. Không yêu cầu “có Secret” bằng cách in Secret value

Để buộc dùng credential đúng cách, policy có thể kiểm tra **tham chiếu** tới Secret hoặc nguồn external secret theo kiến trúc, không đọc/in nội dung Secret trong CEL/validation message.

Ví dụ:

~~~yaml
# Trích đoạn container
env:
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db
        key: password
~~~

Admission kiểm tra cấu trúc tham chiếu không đảm bảo Secret đã tồn tại hoặc key đúng; container có thể fail lúc kubelet resolve env. Đừng dùng admission rules để đưa secret plaintext vào logs, warnings hay error messages.

### 6.5. Rule quan trọng phải xác định resource path và exception

| Yêu cầu | Lớp phù hợp | Ngoại lệ thường cần xem |
| --- | --- | --- |
| Owner label | Pod/Controller metadata và Pod template | System-created Pods, jobs ngắn hạn, resources legacy |
| Registry allowlist | Pod và workload Pod templates | Platform images, migration registry, CSI/CNI controllers |
| Non-root/capabilities | PSA Restricted và Pod/container fields | Hạ tầng cần đặc quyền có phê duyệt |
| Requests/limits | Pod template và Quota/LimitRange | Các container đặc biệt, init containers, VPA mutations |
| Readiness probe | Serving Deployment/StatefulSet | Batch Job, init container, sidecar không serve |
| Automount false | App workloads không cần API access | Controller/operator dùng ServiceAccount |
| Storage restrictions | Pod volumes, PVC/StorageClass policies | CSI/storage workload do platform quản lý |
| Naming conventions | Deployment/Service/resource metadata | Generated names, controllers, third-party operators |

## 7. ValidatingAdmissionPolicy + Binding: mẫu CEL có thể đọc được

Phần này trình bày **cặp tài nguyên cluster-scoped** làm ví dụ cụ thể. Bởi vì một policy áp không đúng có thể chặn cả controller, **không áp nó lên cluster dùng chung**. Mục tiêu là hiểu syntax, phạm vi, hành vi và cách kiểm thử trước khi Deny.

### 7.1. Policy kiểm tra nhãn owner trên Pods

~~~yaml
# VÍ DỤ POLICY CLUSTER-SCOPED; CHỈ ĐỌC, KHÔNG APPLY VÀO SHARED CLUSTER
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-pod-owner-label
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >-
        has(object.metadata.labels) &&
        'owner' in object.metadata.labels &&
        object.metadata.labels['owner'] != ''
      message: "Pod must define a non-empty owner label"
      reason: Invalid
~~~

Điểm cốt lõi:

- `apiGroups: [""]` là **core API group**, không phải `apps`.
- `operations: ["CREATE","UPDATE"]` xét cả Pod mới và một số cập nhật Pod; cần migration plan cho legacy Pods.
- `resources: ["pods"]` **chỉ match Pod** theo rule này, không tự kiểm tra Deployment template lúc tạo.
- CEL kiểm tra `metadata.labels` tồn tại, có key `owner` và giá trị không rỗng.
- `reason: Invalid` chỉ là cách phân loại denial; không giải quyết rollback.
- `failurePolicy: Fail` xử lý các lỗi evaluation/config theo semantics version; không phải công tắc “luôn deny mọi Pod” nếu chưa có Binding.

Biểu thức cần được kiểm tra với **CEL type/schema** của version thực. Một yêu cầu phức tạp hơn, ví dụ `owner` phải thuộc directory công ty, không thể giải quyết an toàn chỉ bằng việc kiểm tra chuỗi khác rỗng.

### 7.2. Binding bước đầu chỉ Warn và Audit

~~~yaml
# VÍ DỤ BINDING CLUSTER-SCOPED; platform review trước khi dùng
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-pod-owner-label-observe
spec:
  policyName: require-pod-owner-label
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        admission.example.invalid/owner-label-lab: "true"
~~~

**Binding mới là nơi chọn enforcement action**. `Warn` phát thông báo tới client trên các yêu cầu vi phạm phù hợp; `Audit` thêm thông tin vào audit records khi logging policy có hỗ trợ. Chúng **không tự từ chối yêu cầu chỉ vì violation**. Khi chuyển sang deny, một Binding có thể dùng `validationActions: ["Deny"]` hoặc kết hợp `Deny` với `Audit` theo constraints version; **không kết hợp `Deny` và `Warn` trong cùng binding khi API validation không cho phép**.

Phạm vi trong mẫu chỉ là namespaces có nhãn `admission.example.invalid/owner-label-lab=true`. **Không tự thêm nhãn này vào namespace của người khác hoặc kube-system**. Một namespace được label sai có thể khiến policy áp nhầm lên workload production.

### 7.3. Quan hệ hai object

~~~text
ValidatingAdmissionPolicy "require-pod-owner-label"
  └── spec.matchConstraints: Pods, CREATE/UPDATE
  └── spec.validations: owner label nonempty
          |
          v
ValidatingAdmissionPolicyBinding "require-pod-owner-label-observe"
  └── spec.policyName: require-pod-owner-label
  └── spec.matchResources.namespaceSelector: chỉ lab được chọn
  └── spec.validationActions: Warn, Audit
          |
          v
Kube API request vào phạm vi đã match
  → CEL evaluates
  → warning/audit nếu vi phạm
~~~

Nếu Binding chưa tạo, binding không match, cluster API version không hỗ trợ hoặc CEL expression invalid, kết quả khác kỳ vọng. **Không coi `kubectl get validatingadmissionpolicy` có một object là bằng chứng quy tắc đang enforce.**

### 7.4. Quan sát policy đang tồn tại (chỉ đọc)

~~~bash
kubectl config current-context
kubectl api-resources --api-group=admissionregistration.k8s.io
kubectl get validatingadmissionpolicies.admissionregistration.k8s.io
kubectl get validatingadmissionpolicybindings.admissionregistration.k8s.io
~~~

Các lệnh này cần RBAC đọc tài nguyên cluster-scoped; `Forbidden` nghĩa principal thiếu quyền đọc, **không chứng minh cluster không có admission policy**. Nếu API không hỗ trợ resource type, cần hỏi platform version/feature support, không tự cài CRDs hay webhook controller.

## 8. CEL thực thi các loại quy tắc cụ thể

CEL (Common Expression Language) hỗ trợ kiểm tra có điều kiện trên các trường của object phù hợp schema. Với Kubernetes `ValidatingAdmissionPolicy`, một policy rule có thể dùng `object` (object mới hoặc đang được gửi trong request), `oldObject` khi phù hợp, `request` và các dữ liệu được API hỗ trợ. Không phải mọi field đều có mặt ở mọi operation.

**Mỗi biểu thức trong phần này là minh họa riêng**, không tự kết hợp thành một policy áp mọi Pod. Mỗi quy tắc phải được kiểm chứng theo schema/CRD của Kubernetes version triển khai và đặc tính workload.

### 8.1. Label bắt buộc trên Pod và giới hạn giá trị

~~~cel
has(object.metadata.labels) &&
'owner' in object.metadata.labels &&
object.metadata.labels['owner'].matches('^[a-z0-9][a-z0-9-]*$')
~~~

Ở đây:

- `has(...)` kiểm tra trường optional đã xuất hiện.
- `'owner' in ...` kiểm tra key của map.
- `matches('^[a-z0-9][a-z0-9-]*$')` áp regex ví dụ cho giá trị owner đơn giản.
- Không lấy `owner` từ user-provided annotation rồi cho là principal đáng tin. Nếu ownership phải xác thực từ directory, cần mapping/kiểm soát ngoài map label thuần.

### 8.2. Labels trong Deployment: root và template

Một expression riêng dành cho `apps/v1 Deployment`:

~~~cel
has(object.metadata.labels) &&
'owner' in object.metadata.labels &&
has(object.spec.template.metadata.labels) &&
'owner' in object.spec.template.metadata.labels &&
object.metadata.labels['owner'] ==
  object.spec.template.metadata.labels['owner']
~~~

Điều này buộc Deployment root và Pod template cùng owner. Nếu tổ chức cho phép owner của Pod khác owner Deployment, cần chính sách rõ thay vì ép equality.

**Không lấy expression trên và thay resourceRules thành `pods`**; Pod object không có `spec.template`. Tương tự, `CronJob` cần đường dẫn `jobTemplate.spec.template`.

### 8.3. Image registry trên regular containers

~~~cel
object.spec.containers.all(c,
  c.image.startsWith('registry.example.invalid/approved/')
)
~~~

Những container khai trong `object.spec.initContainers` có thể tồn tại hoặc vắng; một cách minh họa để kiểm tra cả init containers là:

~~~cel
object.spec.containers.all(c,
  c.image.startsWith('registry.example.invalid/approved/')
) &&
(!has(object.spec.initContainers) ||
  object.spec.initContainers.all(c,
    c.image.startsWith('registry.example.invalid/approved/')
  ))
~~~

Đối với môi trường có ephemeral containers hoặc sidecar đặc biệt, cần đánh giá tiếp `ephemeralContainers` và logic update/subresource. Không dùng `.all` trên một field optional mà chưa xét trường hợp nó không hiện diện trong schema.

### 8.4. Require CPU/memory requests cho regular containers

~~~cel
object.spec.containers.all(c,
  has(c.resources) &&
  has(c.resources.requests) &&
  'cpu' in c.resources.requests &&
  'memory' in c.resources.requests
)
~~~

Biểu thức yêu cầu cả CPU và memory requests tồn tại; **không quyết định giá trị tối thiểu/tối đa**. Để kiểm tra quantity, phải dùng cách biểu diễn/kiểu dữ liệu mà CEL/Kubernetes schema hỗ trợ và thử trực tiếp trên version đó; không so sánh chuỗi `"512Mi"` và `"1Gi"` theo thứ tự chữ cái.

**Lưu ý:** requests có thể chịu ảnh hưởng LimitRange, mutation, init containers, PodOverhead và scheduling; nếu admission đã default một số values, cần biết thứ tự mutation/validation. Không viết rule khiến update một Pod legacy bị deny khi chỉ thêm annotation.

### 8.5. Require explicit `allowPrivilegeEscalation: false` cho containers

~~~cel
object.spec.containers.all(c,
  has(c.securityContext) &&
  has(c.securityContext.allowPrivilegeEscalation) &&
  c.securityContext.allowPrivilegeEscalation == false
)
~~~

Đây là **policy strict** buộc field hiện ở *mỗi container*. PSS có thể kiểm tra các security requirements dựa trên giá trị effective và version-specific rules. Trong tổ chức, nên ưu tiên PSA Restricted cho baseline, chỉ dùng CEL bổ sung nếu yêu cầu nội bộ thực sự đòi explicit declaration.

Quy tắc cần mở rộng cho init/ephemeral containers khi cần; platform-critical Pods có thể cần exemptions được kiểm soát.

### 8.6. Require non-root với tính đến Pod-level fallback

Pseudo-CEL diễn đạt điều kiện mong muốn:

~~~text
Với mỗi container:
  nếu container.runAsNonRoot đã khai → phải true;
  nếu chưa khai → Pod-level runAsNonRoot phải true;
  nếu runAsUser được khai là 0 → từ chối;
  kiểm tra thêm init/ephemeral containers;
  trường hợp image USER không tương thích phải giải quyết ở build/runtime.
~~~

Không nên dùng một biểu thức khẳng định mọi container bắt buộc có `securityContext.runAsNonRoot` mà bỏ qua Pod-level fallback. Một cách minh họa logic trên regular containers:

~~~cel
object.spec.containers.all(c,
  (has(c.securityContext) && has(c.securityContext.runAsNonRoot)
    ? c.securityContext.runAsNonRoot
    : (has(object.spec.securityContext) &&
       has(object.spec.securityContext.runAsNonRoot) &&
       object.spec.securityContext.runAsNonRoot))
)
~~~

Đoạn trên **chưa** xử lý mọi tình huống `runAsUser: 0`, Windows nodes hay init/ephemeral containers và không thay PSS Restricted. Dùng policy engine/PSA phù hợp thay vì tự nhận đây là đầy đủ cho production.

### 8.7. Require readiness probe đúng loại workload

Với Pod **được phân loại là dịch vụ HTTP có trách nhiệm trả traffic**:

~~~cel
object.spec.containers.all(c, has(c.readinessProbe))
~~~

Điều này chỉ xác minh presence. Nó không biết mỗi container có serve traffic không, readiness semantics đúng không hoặc Pod có phải batch job không. Nên **giới hạn phạm vi** qua labels/namespace/controller được bảo vệ, hoặc kết hợp rule theo workload kind.

Một sidecar logging container hoặc Job không cần HTTP readiness không nên bị chặn chỉ vì rule quá rộng.

### 8.8. Require `automountServiceAccountToken: false` cho app-only Pods

~~~cel
has(object.spec.automountServiceAccountToken) &&
object.spec.automountServiceAccountToken == false
~~~

Quy tắc này phù hợp **khi đã xác định nhóm workload không cần Kubernetes API**. Không áp cluster-wide vì operators, controllers, kube-system agents có thể cần ServiceAccount token. Với Pod bỏ field, token behavior phụ thuộc Pod/ServiceAccount default; policy strict nêu trên chủ động yêu cầu false tại Pod-level.

### 8.9. Kết hợp quá nhiều rule có thể khó vận hành

Một ValidatingAdmissionPolicy có thể chứa nhiều `validations`, nhưng nên nhóm theo **chủ sở hữu/threat model và cách khắc phục**. Ví dụ:

~~~text
require-business-owner-label:
  chủ sở hữu: platform governance
  message: thêm owner label có thật

require-approved-image-registry:
  chủ sở hữu: supply-chain security
  message: dùng approved registry/mirror + digest theo quy trình

require-container-resource-requests:
  chủ sở hữu: capacity management
  message: khai CPU/memory requests theo workload class

pod-security-restricted:
  chủ sở hữu: platform security
  message: sửa Pod securityContext phù hợp PSS
~~~

Tách chính sách giúp debug nguyên nhân denial, rollback từng phần và đánh giá exceptions. Một rule “siêu dài” với nhiều điều kiện không rõ có thể khiến đội ứng dụng chỉ biết Pod bị từ chối mà không biết cần sửa chỗ nào.

## 9. Scoping policy: matchConstraints, Binding và namespaceSelector

Một chính sách tốt không chỉ có **điều kiện**, mà còn xác định **áp cho ai, ở đâu, lúc nào và ngoại lệ nào có thể xảy ra**.

### 9.1. resourceRules và scope

~~~yaml
# Ví dụ trích một phần ValidatingAdmissionPolicy.spec
matchConstraints:
  resourceRules:
    - apiGroups: [""]
      apiVersions: ["v1"]
      operations: ["CREATE", "UPDATE"]
      resources: ["pods"]
~~~

Các điểm cần xác minh:

- `apiGroups: [""]` cho core Pod API, còn Deployment thuộc `apps`.
- `apiVersions: ["v1"]` theo API served.
- `operations: ["CREATE","UPDATE"]` có thể chặn tạo/sửa; không tự bao phủ DELETE hoặc CONNECT.
- `resources` có thể chứa tên subresource cụ thể nếu muốn xử lý, nhưng không thêm `pods/exec`/`pods/ephemeralcontainers` bừa bãi.
- `matchPolicy` và các quy tắc equivalent API versions cần kiểm tra theo schema/version.
- `scope` namespaced/cluster-scoped cũng ảnh hưởng việc match; tránh áp rule namespace cho đối tượng cluster-scoped.

Các thao tác `UPDATE` có `oldObject` hữu ích để hỗ trợ migration/immutability, nhưng expression phải bảo vệ trường hợp oldObject không có ở CREATE. Không buộc controllers phải sửa những trường bị Kubernetes coi là immutable.

### 9.2. namespaceSelector không phải security boundary tự thân

Nếu Binding có:

~~~yaml
matchResources:
  namespaceSelector:
    matchLabels:
      policy.example.invalid/guardrails: "enforced"
~~~

thì policy áp vào tài nguyên thuộc namespace được chọn theo labels phù hợp. Nhưng nếu một nhóm ứng dụng có quyền sửa label namespace để bỏ `guardrails=enforced`, họ có thể **thoát phạm vi policy**.

Đội platform cần bảo vệ **quyền tạo/sửa namespace và labels dùng để lựa chọn policy** bằng RBAC/admission khác. Với quy tắc thật sự bắt buộc toàn cluster, cần cân nhắc chính sách match rộng cùng exemptions được platform review, thay vì dựa vào nhãn user tự thay.

### 9.3. objectSelector cũng có thể bị giả mạo

Policy/webhook có thể chọn object qua labels. Nếu label quyết định “bỏ qua kiểm tra image” nằm ở Pod metadata mà developer có quyền đặt, họ có thể tự gán để bypass. Do đó:

- Không để nhãn exception tự quản lý bởi chính người muốn được exempt.
- Ràng buộc exception với namespace/policy object do platform sở hữu, ServiceAccount hoặc admission context đáng tin khi phù hợp.
- Audit các thay đổi tới protected labels.
- Cân nhắc trường hợp controller thêm hoặc sửa labels.

**Dùng selector là một cách chọn phạm vi, không tự chứng minh ai có quyền sửa selector.**

### 9.4. Quy tắc exclusion cho kube-system và platform workloads

Một policy cấm mọi `hostNetwork`/privileged Pod toàn cluster có thể làm CNI, CSI, monitoring hoặc node agents không hoạt động. Hướng tốt hơn:

1. Định danh **workload class** và namespace owner.
2. Quy định PSS levels thích hợp theo namespace.
3. Giữ policy áp chặt cho application namespaces.
4. Quản lý exception platform namespaces theo change approval.
5. Vẫn audit/expose đặc quyền và giới hạn namespace access.
6. Test trên cluster staging có controllers tương tự production.

Không khuyến nghị exempt cả namespace `production` chỉ vì một Pod legacy cần sửa. Một ngoại lệ nên có **đối tượng, lý do, người sở hữu và thời hạn**.

### 9.5. Controller-created objects và generated names

ReplicaSet/Job controllers thường tạo Pods tên sinh động. Chính sách tên Pod kiểu `object.metadata.name.startsWith('orders-')` không phải cách đáng tin để phân loại ownership/security, vì tên có thể thay theo rollout và generatedName. Dựa trên workload class và labels/tags **được bảo vệ**, đồng thời kiểm tra Pod template để feedback sớm.

### 9.6. Không tạo lỗ hổng qua namespace mới

Nếu yêu cầu “mọi namespace mới phải được bảo vệ”, cần kiểm tra:

- Who can create namespaces?
- PSA enforcement labels được default/bắt như thế nào?
- Namespace mới có được chọn bởi admission policies hay không?
- Label selection có thể bị thay?
- Team có thể deploy workload trước khi policy activation không?

Một quy trình namespace provisioning qua GitOps/platform có thể giảm khoảng trống giữa việc tạo namespace và bật policy, nhưng **vẫn cần API enforcement** để bảo vệ trường hợp người dùng bypass pipeline.

## 10. Validation action và failurePolicy: chặn hay quan sát?

Một policy không chỉ có CEL expression mà còn cần chiến lược vận hành:

| Cấu hình | Mục đích | Cảnh báo |
| --- | --- | --- |
| `Warn` | Cảnh báo client khi vi phạm | Client/automation có thể bỏ qua warning; không chặn request |
| `Audit` | Đưa vi phạm vào audit annotations/records theo pipeline | Cần audit policy/retention để thực sự quan sát |
| `Deny` | Từ chối request vi phạm trong phạm vi Binding | Có thể làm rollout/scale/recovery thất bại |
| `failurePolicy: Fail` | Lỗi đánh giá/match phù hợp có thể dẫn tới từ chối theo semantics cấu hình | Phải kiểm thử policy expression và xử lý errors |
| `failurePolicy: Ignore` | Trong các trường hợp evaluation failure, có thể bỏ qua kết quả lỗi theo cơ chế API | Tăng tính sẵn sàng nhưng có thể làm lỏng enforcement |

**Không nhầm validationActions và failurePolicy.** `Deny`/`Warn`/`Audit` quyết định xử lý validation violation; `failurePolicy` nói cách ứng xử với lỗi trong quá trình đánh giá policy, không phải giá trị mặc định cho phép/chặn của mọi request.

### 10.1. Lộ trình 4 bước tránh sự cố

~~~mermaid
flowchart LR
    A["Inventory và dry-run mẫu"] --> B["Binding Warn/Audit<br/>scope hẹp"]
    B --> C["Sửa app templates + policies<br/>và kiểm tra metrics"]
    C --> D["Enforce Deny ở canary scope"]
    D --> E["Mở rộng có kiểm soát<br/>theo namespace/workload class"]
    E -.->|"SLO/rollout lỗi"| R["Rollback binding/policy<br/>theo change plan"]
~~~

Một lộ trình có trách nhiệm:

1. **Observe:** liệt kê vi phạm hiện có mà không chặn mọi thao tác.
2. **Warn/Audit:** thu feedback thực từ GitOps, kubectl, controllers.
3. **Deny canary:** dùng namespace/app thử nghiệm và runbook rollback.
4. **Deny production:** mở rộng dần khi violation rate giảm và đã bảo vệ controllers/namespace permissions.

Thời gian quan sát phụ thuộc chu kỳ rollout và loại workload; không có mốc cố định “chờ 24 giờ là an toàn”.

### 10.2. “Fail-closed” có nghĩa đánh đổi availability

Với validating webhook bên ngoài, `failurePolicy: Fail` có thể khiến API requests bị từ chối khi webhook Service/CA/network không hoạt động. Một policy engine outage có thể chặn scale-up, node recovery hoặc deployment của cả cluster nếu webhook match quá rộng.

Ngược lại, `failurePolicy: Ignore` có thể cho phép object không được validation khi webhook unreachable, giảm sự đảm bảo bảo mật. Phải cân nhắc:

- Mức độ rủi ro của rule.
- Blast radius nếu admission service lỗi.
- SLA webhook và high availability.
- Monitoring timeouts/errors.
- Emergency rollback/exception được phê duyệt.

**Đừng thay webhook failurePolicy từ Fail sang Ignore để “cứu cluster” nếu chưa xác định quyền, tác động và kế hoạch khôi phục bảo mật.** Đây là quyết định incident/change control.

### 10.3. Một policy có thể gây lock-out khi UPDATE

Ví dụ bạn bắt mọi Pod UPDATE phải có owner label, nhưng một Pod cũ thiếu owner và metadata của nó không thể sửa được theo mong muốn. Controller cần cập nhật status/metadata hoặc operator cần dọn workload có thể gặp lỗi do policy match. Trước khi Deny, kiểm thử **lifecycle operations**, bao gồm apply, rolling update, scale, drain, recovery và deletion path.

Nên dự tính **break-glass** hẹp được platform phê duyệt, được audit và có thời hạn, thay vì gỡ policy toàn cluster vì một case đặc thù.

## 11. Webhooks và policy engines: khả năng, rủi ro và thứ tự

Kubernetes admission webhooks dùng **MutatingWebhookConfiguration** hoặc **ValidatingWebhookConfiguration** để API server gọi HTTPS Service/URL được cấu hình. Policy engines như Kyverno hoặc Gatekeeper có thể cung cấp admission webhook, policy CRDs và công cụ báo cáo tùy implementation/version.

### 11.1. Khác biệt giữa mutation và validation

~~~mermaid
sequenceDiagram
    participant C as API client / controller
    participant API as kube-apiserver
    participant M as Mutating admission
    participant V as Validating admission
    participant ETCD as Persisted object
    C->>API: CREATE Pod
    API->>API: Authenticate + authorize
    API->>M: Request object
    M-->>API: Optional JSONPatch / mutation
    API->>V: Object after relevant mutation/defaulting
    alt Policy satisfied
      V-->>API: Allow
      API->>ETCD: Persist
      API-->>C: Created
    else Policy violated
      V-->>API: Deny with message
      API-->>C: Forbidden / Invalid / policy response
    end
~~~

Ví dụ:

- Mutation có thể thêm label mặc định khi thiếu.
- Validation yêu cầu label thật nằm trong danh sách được phép.
- Nếu mutation điền “unknown”, validation có thể vẫn deny.

**Đừng dựa vào một thứ tự cố định giữa nhiều mutating webhooks không được platform kiểm soát.** Webhook reinvocation, API defaulting, internal controllers và các policy engines có thể tạo interactions phức tạp; nên viết mutation **idempotent**, không gây vòng lặp và kiểm thử combinations.

### 11.2. Những trường quan trọng của webhook

| Trường/khái niệm | Vai trò |
| --- | --- |
| `rules.operations/resources/apiGroups` | Match loại request |
| `namespaceSelector` | Chọn namespaces theo labels |
| `objectSelector` | Chọn objects theo labels; không dùng như security boundary tự thân |
| `clientConfig.service/url` | Endpoint API server gọi |
| `caBundle` | Xác minh TLS của webhook service |
| `failurePolicy` | Cách xử lý khi webhook lỗi/timeout |
| `timeoutSeconds` | Giới hạn thời gian gọi; cần cân bằng latency/availability |
| `sideEffects` | Khai báo side effects; liên quan server-side dry-run |
| `admissionReviewVersions` | AdmissionReview API version tương thích |
| `reinvocationPolicy` | Cho mutating webhooks khi được hỗ trợ |
| `matchPolicy` | Xử lý các API versions tương đương trong match |

Webhook Service phải có **TLS đúng hostname và CA bundle**, replicas đủ availability, network path API server → Service, readiness/health và upgrade/rollback. Đừng coi chỉ có Pod controller Running là admission đã an toàn.

### 11.3. Server-side dry-run và sideEffects

`kubectl apply --dry-run=server` gửi request tới API server để xét validation/admission mà không lưu object như một lần apply thông thường. Với admission webhooks, chỉ những webhooks có `sideEffects` tương thích dry-run, thường `None` hoặc `NoneOnDryRun`, mới xử lý theo semantics cho phép.

Nếu một webhook không khai báo/không tương thích, server-side dry-run **có thể bị từ chối do cấu hình webhook**, không nhất thiết do manifest của ứng dụng sai. Và **dry-run không phải môi trường sandbox tuyệt đối** nếu webhook triển khai sai side effects: cần tuân quy trình platform, không dùng dry-run để gửi dữ liệu bí mật tới webhook chưa tin cậy.

### 11.4. Tránh policy engines trở thành single point of failure

Nếu dùng một engine:

- Chạy replicas/PodDisruptionBudget hoặc HA pattern phù hợp.
- Chứng thực TLS/CA rotation và service discovery.
- Quản lý policy versions bằng GitOps/change control.
- Theo dõi latency, request error rate, denials, timeouts và controller restarts.
- Thử tình huống thiếu webhook endpoints trên staging.
- Phân nhóm critical cluster controllers/namespace exemptions.
- Có rollback khi policy version sai, không chỉ restart webhook.

Không tự cài Gatekeeper/Kyverno cluster-scoped từ repo ngoài để “thử” trên cluster do người khác quản trị. Policy engine thêm CRDs, webhooks và quyền cluster-wide; cài đặt cần platform approval.

### 11.5. Không kiểm tra registry bằng gọi mạng đồng bộ tùy tiện

Một validating webhook kiểm tra image signature có thể cần gọi registry/verification service. Nếu mỗi Pod CREATE phải chờ kết nối ngoài và registry timeout, admission latency có thể gây sự cố diện rộng. Đội supply-chain security cần thiết kế:

- Trust roots, signature/provenance requirements.
- Timeout/caching theo digest và consistency.
- Registry credentials/CA, no-leak logs.
- Failure modes, outage budgets và retry.
- Bảo vệ khỏi policy bypass qua mirrors/tags/image reference aliases.

Thay vì để một webhook tự “tin nhãn signed=true”, phải kiểm chứng cryptographic provenance theo policy được duyệt.

## 12. Bài lab A — Quan sát admission mà không tạo workload thật

Mục tiêu là hiểu **các bước kiểm tra khác nhau**, không phải thử phá policy. Người học sẽ kiểm tra API support, namespace policy, quyền tạo Pod và chạy **client-side/server-side dry-run** với manifests **dữ liệu giả**. Không tạo policy cluster-scoped hoặc sửa namespace của đội khác.

### 12.1. Điều kiện thực hiện

- Cluster thử nghiệm hoặc namespace riêng **được phép**.
- Quyền `get namespace` và ít nhất quyền thử `create pods` qua API trong namespace lab; không cần quyền admin cluster.
- Có `kubectl` tương thích cluster.
- Không gửi Secret credentials, token thật hoặc Pod image nội bộ nhạy cảm trong mẫu thử.
- Biết rằng server-side dry-run **vẫn đi qua một số admission webhooks** và có thể sinh audit/warnings; dùng namespace/manifest được phép.
- Không thực sự tạo container privileged, hostPath, hostNetwork hoặc ServiceAccount quyền cao.

### 12.2. Preflight context và quyền

~~~bash
kubectl config current-context
kubectl version --client
kubectl get namespace admission-policy-lab
kubectl auth can-i create pods -n admission-policy-lab
kubectl auth can-i get pods -n admission-policy-lab
kubectl auth can-i get namespace admission-policy-lab
~~~

Nếu namespace không tồn tại, chỉ tạo khi có phê duyệt và namespace `admission-policy-lab` chưa được dùng bởi người khác:

~~~bash
kubectl create namespace admission-policy-lab
~~~

**Nếu namespace đã tồn tại mà không thuộc quyền quản lý của bạn, không sử dụng hoặc xóa nó.** Hãy chọn namespace lab khác và thay đồng nhất đường dẫn/tên trong manifests. Nếu không có quyền namespace creation, dùng namespace thử nghiệm được nền tảng cấp.

Đọc namespace policy metadata:

~~~bash
kubectl get namespace admission-policy-lab --show-labels
kubectl get namespace admission-policy-lab \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'
~~~

Đường `jsonpath` có các dấu chấm/ký tự đặc biệt trong label key, nên khả năng escape khác nhau theo shell; nếu lệnh thứ hai không trả giá trị mong đợi, dùng `--show-labels` hoặc `-o yaml` để xác minh trực tiếp. **Không tự thêm `pod-security.kubernetes.io/enforce=privileged`** để đi qua bài lab.

### 12.3. Manifest A — Pod baseline không đặc quyền

Lưu `admission-good-pod.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-demo-good
  namespace: admission-policy-lab
  labels:
    app.kubernetes.io/name: admission-demo
    owner: demo-platform-team
    environment: lab
    cost-center: demo-only
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Những labels/values chỉ là demo. Image `busybox:1.36` phù hợp khi cluster **cho phép registry mặc định**, nhưng nếu cluster yêu cầu registry nội bộ/digest, manifest này **có thể không đạt một chính sách hợp lệ**. Đó là điểm cần quan sát, không phải lý do vô hiệu hóa policy. Nếu thử trên cluster có allowlist riêng, thay image bằng reference **được tổ chức phê duyệt** và phù hợp mục tiêu lab.

Pod này chưa có liveness/readiness probe vì chỉ chạy `sleep`, **không phục vụ traffic**. Một policy bắt probe toàn bộ Pod sẽ từ chối cả workload không serve, minh họa lý do phải scope rules cẩn thận.

### 12.4. Client dry-run và server dry-run khác nhau

~~~bash
# Client-side: kiểm tra/phân tích cục bộ, KHÔNG enforce admission server
kubectl apply --dry-run=client -f admission-good-pod.yaml

# Server-side: gửi API request nhưng không lưu Pod mới
kubectl apply --dry-run=server -f admission-good-pod.yaml
~~~

Đọc kết quả:

| Tình huống | Cách hiểu |
| --- | --- |
| Client dry-run thành công | YAML/command qua phần kiểm tra local; **chưa** chứng minh RBAC/admission |
| Server dry-run thành công | Request được API server tiếp nhận qua đường kiểm tra phù hợp; **chưa** chứng minh image pull, scheduling, runtime |
| Server dry-run báo `Forbidden` RBAC | Principal không được create/update Pod tương ứng |
| Server dry-run báo PSS violation | Pod security admission từ chối một rule |
| Server dry-run báo VAP policy violation | Custom validation từ chối theo match/action |
| Server dry-run báo `webhook does not support dry run` | Webhook `sideEffects` hoặc behavior không tương thích |
| Server dry-run báo webhook TLS/timeout | Admission infrastructure gặp lỗi, không vội kết luận Pod YAML sai |
| Server dry-run báo `AlreadyExists`/patch conflict | Tên object đã tồn tại; đổi sang tên lab khác sau xác minh, không overwrite object người khác |

**Không dùng server-side dry-run thành công làm chứng nhận container security đã enforce đầy đủ**. Không có Pod thật được scheduler/CRI chạy.

### 12.5. Manifest B — Thiếu owner label để kiểm tra rule

Lưu `admission-missing-owner.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-demo-missing-owner
  namespace: admission-policy-lab
  labels:
    app.kubernetes.io/name: admission-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

Lệnh thử **chỉ dry-run**:

~~~bash
kubectl apply --dry-run=server -f admission-missing-owner.yaml
~~~

Kết quả:

- Nếu cluster có chính sách require `owner` **được bind vào namespace lab** với action `Deny`, request có thể bị từ chối và trả policy message.
- Nếu binding là `Warn/Audit`, request có thể vẫn được chấp nhận ở chế độ dry-run nhưng có warning/audit.
- Nếu **không có custom owner policy**, Pod hoàn toàn có thể được API chấp nhận vì Kubernetes không mặc định yêu cầu key `owner`.
- Một controller/webhook khác có thể mutate owner label trước validation; khi đó phải kiểm tra response/mutation behavior và policy architecture.

**Không báo “FAIL của cluster” chỉ vì thiếu owner nhưng dry-run được chấp nhận.** Lab nhằm khám phá policy đang tồn tại; không tự giả định tổ chức đã cài rule của bài.

### 12.6. Manifest C — Cố ý không phù hợp Pod Security Restricted, chỉ dry-run

Lưu `admission-bad-security.yaml`:

~~~yaml
# INTENTIONALLY NON-COMPLIANT. NEVER APPLY WITHOUT --dry-run=server.
apiVersion: v1
kind: Pod
metadata:
  name: admission-demo-bad-security
  namespace: admission-policy-lab
  labels:
    app.kubernetes.io/name: admission-demo
    owner: demo-platform-team
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 600"]
      securityContext:
        privileged: true
        runAsUser: 0
        allowPrivilegeEscalation: true
~~~

**Tuyệt đối không chạy `kubectl apply -f admission-bad-security.yaml`**, kể cả khi cluster thử nghiệm hiện không có PSA. File chỉ dùng quan sát server-side policy mà **không tạo Pod có đặc quyền**:

~~~bash
kubectl apply --dry-run=server -f admission-bad-security.yaml
~~~

Nếu namespace có `enforce: restricted`, bạn thường thấy yêu cầu bị từ chối vì `privileged`, non-root, capabilities/seccomp và/hoặc các điều kiện liên quan. Với `warn: restricted`, có thể nhận warning nhưng không bị Deny bởi riêng mode warn. Nếu namespace không enforce, dry-run có thể được chấp nhận — **không biến kết quả đó thành lý do thử chạy thật**.

### 12.7. Tổng hợp kết quả A

| Input | Điều kiểm tra | Kết luận hợp lệ |
| --- | --- | --- |
| Good Pod + client dry-run | Manifest syntax và command local | Không nói được admission server |
| Good Pod + server dry-run | RBAC/admission trên cluster thực | Có thể pass hoặc bị policy hợp lệ từ chối |
| Missing owner + server dry-run | Có owner rule đang áp không? | Deny/Warn/Audit/không có rule, tùy cluster |
| Bad security + server dry-run | PSA/policy security chặn gì? | Không tạo privileged Pod thật |
| Không có quyền tạo namespace | Preflight | BLOCKED, không tự cấp quyền |
| Webhook lỗi khi dry-run | Admission infrastructure | Báo platform owner, không bypass toàn cluster |

**PASS lab A** là phân biệt được client/server dry-run, đọc chính sách đang có và không tạo tài nguyên nguy hiểm. Không cần đạt đúng một HTTP/status cố định vì cluster policy có thể khác nhau.

## 13. Bài lab B — Thiết kế Binding Warn/Audit cho platform sandbox

**Tùy chọn, chỉ cho đội platform hoặc người được cấp quyền cluster-scoped**. Không dành cho app developer trong namespace thông thường, vì tạo `ValidatingAdmissionPolicy` và `Binding` có thể ảnh hưởng mọi Pods đúng match.

### 13.1. Xem capability trước khi đề xuất rollout

~~~bash
kubectl api-resources --api-group=admissionregistration.k8s.io
kubectl auth can-i create validatingadmissionpolicies.admissionregistration.k8s.io
kubectl auth can-i create validatingadmissionpolicybindings.admissionregistration.k8s.io
kubectl get namespace admission-policy-lab --show-labels
~~~

Nếu không có API/resources hoặc RBAC, **không tự cài CRD/cấp ClusterRoleBinding**. Có thể hoàn thành bài bằng cách review hai mẫu YAML phần 7 và nhận xét kết quả lab A.

### 13.2. Kế hoạch platform canary

Đội platform có thể:

1. Tạo **bản Policy/Binding tên riêng** theo change ticket và tên namespace thử nghiệm cụ thể.
2. Chọn namespace label do **platform nắm quyền quản lý**, không do app tự bật/tắt.
3. Đặt `validationActions: ["Warn","Audit"]` trong giai đoạn đầu.
4. Kiểm tra `kubectl apply --dry-run=server` cho Pod có/không có owner.
5. Kiểm tra một controller-created Pod (Deployment/Job) trong môi trường **staging**, không production.
6. Thu warnings/audit policy metrics theo cluster logging.
7. Sửa manifests/labels trước khi chuyển `Deny` trên canary namespace.
8. Kiểm tra phản ứng khi policy CEL lỗi hoặc webhook hết hạn.
9. Review việc protected namespace labels không thể bị nhóm app sửa.
10. Có runbook rollback policy Binding và xác minh controller health.

Đây là **kế hoạch hành động có approval**, không phải lệnh tự động áp policy.

### 13.3. Ví dụ Binding Deny sau khi canary đã ổn

~~~yaml
# TRÍCH ĐOẠN spec của Binding theo change review
spec:
  policyName: require-pod-owner-label
  validationActions:
    - Deny
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        admission.example.invalid/owner-label-lab: "true"
~~~

Phạm vi phải được kiểm chứng trước; **đừng thay selector bằng {} hoặc bỏ selector ở production** nếu chưa biết tất cả namespaces match và ngoại lệ system workloads.

### 13.4. Kết quả quan sát dự kiến

~~~text
Phase 1 — Warn/Audit:
  Pod thiếu owner → request có thể được chấp nhận + warning/audit
  Pod có owner   → request được đánh giá và không violation rule owner

Phase 2 — Deny (chỉ namespace canary được platform bảo vệ):
  Pod thiếu owner → admission từ chối theo policy
  Pod có owner   → vượt owner rule, nhưng vẫn chịu các policies khác
~~~

**Không coi một Pod có owner đã được phép chạy**: nó vẫn phải qua image policy, PSS, ResourceQuota, registry pull và runtime.

## 14. Bài lab C — Soát Deployment template và đường đi controller

Bài này là **review manifests**, không cần tạo Deployment thật. Mục tiêu là tìm sai sót khi áp rule ở Pod nhưng không kiểm tra Pod template.

### 14.1. Manifest controller có owner ở sai chỗ

~~~yaml
# CHỈ DÙNG ĐỂ REVIEW, image chưa được phê duyệt
apiVersion: apps/v1
kind: Deployment
metadata:
  name: template-owner-demo
  namespace: admission-policy-lab
  labels:
    owner: team-a
spec:
  replicas: 2
  selector:
    matchLabels:
      app: template-owner-demo
  template:
    metadata:
      labels:
        app: template-owner-demo
    spec:
      containers:
        - name: app
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 600"]
~~~

Ở đây `metadata.labels.owner` chỉ thuộc Deployment object; Pod template thiếu owner. Nếu cluster có policy trên `pods` bắt owner, Deployment có thể được tạo, ReplicaSet tạo Pods và **Pods bị admission reject**, khiến Deployment không Ready.

### 14.2. Sửa đúng Pod template

~~~yaml
# Phần cần bổ sung vào Deployment.spec.template.metadata.labels
template:
  metadata:
    labels:
      app: template-owner-demo
      owner: team-a
~~~

Nhưng chưa đủ cho production nếu image registry, securityContext và resources cũng bị chính sách kiểm soát. Một lần sửa policy có thể lộ tiếp violations khác; hệ thống cần error messages rõ ràng và feedback ở CI.

### 14.3. Điểm quan sát khi rollout bị kẹt

Đối với Deployment **thật của chính bạn trong namespace được phép**, có thể đọc:

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get replicasets
kubectl -n TEN_NAMESPACE describe replicaset TEN_REPLICASET
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Nếu ReplicaSet controller bị admission chặn khi tạo Pod, Events có thể ghi `FailedCreate` hoặc message vi phạm. **Không dùng `kubectl delete replicaset` để sửa nguyên nhân**; sửa Deployment template/policy rồi để controller reconcile theo trạng thái mong muốn.

### 14.4. Phân biệt controllers và Policy early feedback

| Chính sách kiểm tra | Kết quả CREATE Deployment | Kết quả CREATE Pod bởi ReplicaSet |
| --- | --- | --- |
| Chỉ Pod label owner | Có thể được chấp nhận | Bị từ chối nếu template không tạo owner |
| Chỉ Deployment root owner | Bị từ chối nếu root thiếu owner | Chưa chắc Pod owner được kiểm tra |
| Deployment template owner + Pod owner | Có feedback sớm và fallback protection | Cả hai được kiểm tra theo phạm vi |
| PSA Restricted | Controller object có thể nhận warning/audit, Pod enforce theo PSA | Pod mới có thể bị từ chối |
| Admission image policy trên Pod | Deployment có thể tạo thành công | Pod thiếu approved image bị từ chối |

Thiết kế tốt thường gồm **validation trên templates để báo lỗi sớm** và **validation trên Pods để bảo vệ đường tạo Pod trực tiếp hoặc controller phát sinh**. Không chỉ một trong hai nếu yêu cầu bảo mật cần chốt chặn chắc chắn.

## 15. GitOps, Helm và quyền sở hữu policy

Policy enforcement tác động tới **quy trình triển khai** nhiều hơn một lần `kubectl apply`:

~~~text
Git repository → CI lint → Policy check
              → GitOps controller / Helm operator
              → Kubernetes API + admission
              → Resource stored → controller reconciles
              → Pod admission → scheduler/runtime
~~~

### 15.1. Admission là chốt chặn cuối, CI là feedback sớm

CI có thể chạy:

- YAML/schema validation.
- Kiểm tra required labels/templates.
- Registry/digest/attestation validation.
- Policy tests trên manifests đã được render.
- Unit tests cho CEL/policy engine rules nếu có framework hỗ trợ.
- Server-side dry-run trên test cluster để đánh giá admission như thực tế.

Nhưng **CI không kiểm soát mọi API clients**: một operator có quyền `kubectl apply` trực tiếp, một controller có thể tạo Pod, hoặc một admission mutation thay fields sau CI. Admission ở kube-apiserver giúp bảo vệ tại runtime control plane entrypoint.

### 15.2. Helm charts có resources phát sinh

Một Helm chart có thể tạo:

- Deployment, StatefulSet, DaemonSet.
- CronJobs, Jobs trong hooks.
- ConfigMaps/Secrets.
- ServiceAccounts, RoleBindings.
- Optional sidecars và init containers.

Chỉ kiểm tra Deployment chính có owner label mà bỏ Job hook hoặc init container image có thể dẫn tới helm install/upgrade thất bại. Nên **render chart cho từng values/environment** rồi chạy policy checks trên toàn bộ generated manifests.

### 15.3. GitOps reconcile khi admission Deny

Nếu desired state trong Git thiếu label hoặc image sai registry, GitOps controller sẽ cố áp lại và tiếp tục nhận admission rejection. Điều đó có thể gây alert/retry nhưng **không có nghĩa controller hỏng**. Cần sửa manifest source of truth, không tạm gỡ policy để đạt trạng thái Synced giả.

Nếu controller đã tạo Deployment nhưng Pods bị chặn, status Synced của một đối tượng không có nghĩa workload Healthy. Phải đọc **Deployment conditions/ReplicaSet Events/Pod readiness**.

### 15.4. Policy rollout cũng phải là thay đổi có version

Chính sách admission bản thân là **một tài nguyên điều khiển quan trọng**. Nên lưu:

~~~text
policy_name: require-approved-registry
version: 2026-11-lab-v1
owner: platform-security
target: application-namespaces
action: Warn/Audit → Deny after approval
tests: compliant + violating manifests, controllers, UPDATE, dry-run
exceptions: list with owner/expiration
rollback: prior binding/version
observability: denied requests, audit, webhook latency
~~~

Không cho một app team tự sửa policy Binding cluster-scoped để vượt registry image review. RoleBinding có quyền tạo Pods không đồng nghĩa quyền sửa admission policies; giới hạn API permissions của policy resources và các namespace labels dùng để scope.

## 16. Xử lý ngoại lệ mà không phá mô hình chính sách

Trong cluster thực tế, quy tắc “mọi image phải từ registry nội bộ” có thể xung đột với CNI/CSI agents, image signing migration hoặc một công cụ diagnostic đã được platform phê duyệt. Nếu policy cho phép mọi người tự bỏ qua, thì nó không còn là hàng rào đáng tin. Nếu không cho ngoại lệ nào, platform có thể không phục hồi được khi sự cố.

### 16.1. Tiêu chí một ngoại lệ hợp lệ

Mỗi exception nên có:

| Trường | Ví dụ |
| --- | --- |
| **Policy ID** | `require-approved-image-registry` |
| **Workload cụ thể** | `namespace=platform-storage`, `serviceAccount=csi-controller` |
| **Lý do** | Driver được vendor cung cấp, đang chuyển registry |
| **Người phê duyệt** | Platform security + storage owner |
| **Ngày hết hạn** | Thời hạn theo change ticket, không để “mãi mãi” vô chủ |
| **Phạm vi tối thiểu** | Chỉ resource/kind/namespace/image đã duyệt |
| **Compensating controls** | Image digest/signature, node isolation, monitoring |
| **Kế hoạch loại bỏ** | Upgrade/mirror driver rồi bỏ exception |
| **Audit** | Ai cấp, ai dùng, số request được exempt |

**Không đánh nhãn `policy-skip=true` từ chính manifest của developer** rồi để policy tự loại trừ. Nếu người dùng có quyền đặt nhãn thì cũng có quyền tự bypass. Exception identity phải dựa trên nguồn được platform kiểm soát; namespace selectors/labels phải được RBAC và policy bảo vệ.

### 16.2. Một ngoại lệ không nên mở rộng mọi policy

Ví dụ CSI controller cần `hostPath` và `privileged` có thể được exempt khỏi một số PSS checks dưới policy quản trị của platform. Điều đó **không đồng nghĩa** controller cũng được phép image từ registry bất kỳ, dùng ServiceAccount cluster-admin ngoài nhu cầu hoặc bỏ image scanning.

Nên quản lý exceptions theo **policy rule**, không phải “tắt hết admission cho namespace platform”.

### 16.3. Emergency rollback không phải bypass âm thầm

Khi policy mới làm controller không tạo Pod được:

1. Xác nhận thay đổi policy nào trùng thời điểm lỗi và có evidence.
2. Dừng rollout của policy, không liên tục xóa Pods.
3. Giới hạn rollback ở Binding/rule/scope gây lỗi, theo approval của platform incident commander.
4. Khôi phục workload/reconciliation, quan sát Pod readiness, API errors và audit.
5. Ghi lại security gap tạm thời và thời hạn khôi phục enforcement.
6. Sửa policy/tests rồi rollout lại qua Warn/Audit/canary.

Không khuyến nghị ai đó tự `kubectl delete validatingwebhookconfiguration` hoặc xóa toàn bộ Pod Security labels trên namespace production để “giải cứu”.

## 17. Vì sao policy trên UPDATE cần migration strategy

Kubernetes có các field bất biến, field được controller thay đổi và objects đã tồn tại trước khi tổ chức triển khai policy. Một rule mới có thể vô tình **ngăn sự thay đổi an toàn**, ví dụ gắn thêm owner label cho Pod legacy hoặc thay annotation của controller.

### 17.1. Đánh giá khác nhau giữa CREATE và UPDATE

~~~text
CREATE Pod mới:
  Mọi trường bắt buộc có thể được yêu cầu ngay.

UPDATE Pod cũ:
  Pod cũ thiếu trường bắt buộc.
  Nếu policy ép một trạng thái không thể sửa trực tiếp do immutability,
  mọi UPDATE liên quan có thể bị deny.
  Cần migration hoặc replacement hợp pháp.
~~~

Một ValidationPolicy có thể dùng `oldObject` ở UPDATE để áp dụng quy tắc tăng dần, nhưng phải thiết kế rõ điều kiện: **không được cho phép người dùng xóa một nhãn đã tồn tại** chỉ vì resource cũ được miễn; cũng không gây chặn vô lý cho bản cập nhật phục hồi.

### 17.2. Mẫu suy nghĩ về grandfathering

~~~text
Nếu CREATE:
  - Bắt required labels và security constraints mới.

Nếu UPDATE:
  - Nếu object đã compliant: không cho downgrade.
  - Nếu object legacy: cho phép những thay đổi an toàn để migrate,
    không nới quyền chạy/image mà không review.
  - Có ngày kết thúc legacy exemption.
~~~

Đây là **quy tắc thiết kế**, không phải CEL code copy-paste. Kubernetes không tự biết “thay đổi an toàn” theo nghiệp vụ; platform phải viết expression/tests có xét `oldObject`, operation và resource immutability.

### 17.3. UPDATE vào subresources và status

Một Pod/Deployment có các subresources như `status`, `scale` hoặc những API operations khác. Policy resourceRules phải xác định rõ có match chúng không. Đừng giả định mọi update status đều tương đương update top-level resource hoặc `oldObject` có cùng shape cho mọi subresource.

Nếu vô tình chặn controller cập nhật status hoặc scale, autoscaling/monitoring có thể bị ảnh hưởng. **Test cụ thể các luồng HPA, Deployment rollout, Jobs và CronJobs**, không chỉ một lệnh kubectl create.

### 17.4. Policy ngăn Pod chưa compliant khác policy sửa Pod đang chạy

Validating admission thường đánh giá **các API requests mới được gửi**. Thêm policy hôm nay **không retroactively xóa hoặc sửa mọi Pod cũ** đang Running. Muốn đạt compliance đầy đủ cần:

- Inventory existing objects.
- Sửa desired state trong GitOps/Helm.
- Rollout/recreate Pod có kiểm soát nếu cần.
- Reconcile controllers và validate requests mới.
- Audit/report drift trên objects hiện có.

Không coi Binding `Deny` mới là bằng chứng tất cả workload hiện hành đã compliant.

## 18. Observability: chứng minh policy thật sự hoạt động

Một security control có thể khai báo nhưng không được áp vì Binding không match, CRD/version lỗi, webhook không reachable hoặc namespace label sai. Cần bốn loại bằng chứng:

1. **Cấu hình:** Policy, Binding, matching rules, validationActions/failurePolicy và webhook configs.
2. **Phép thử:** một request compliant và một request deliberately non-compliant trong môi trường có scope/approval.
3. **Kết quả API:** warning/denial/acceptance với policy reason được gắn rõ.
4. **Hệ thống vận hành:** audit logs, webhook latency/errors, controller Events, workload readiness.

### 18.1. API policy objects (chỉ đọc)

~~~bash
kubectl config current-context
kubectl get validatingadmissionpolicies.admissionregistration.k8s.io
kubectl get validatingadmissionpolicybindings.admissionregistration.k8s.io
kubectl describe validatingadmissionpolicy TEN_POLICY
kubectl describe validatingadmissionpolicybinding TEN_BINDING
~~~

Nếu cluster không có VAP hoặc thiếu RBAC, các lệnh trả lỗi. Nhờ platform owner cung cấp policy inventory; không tự tạo object khác chỉ để thực hiện readback.

### 18.2. Đọc webhook configs nếu được cấp quyền

~~~bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
~~~

**Danh sách webhook configs có thể chứa thông tin nội bộ về Service/CA/URL**. Không in raw manifest vào ticket/chat công khai nếu không được phép; cũng không tự patch/delete webhook configs ngoài vai trò platform.

### 18.3. Events và audit logs: đừng nhầm

Khi Deployment không tạo được Pod vì policy:

~~~bash
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get replicasets
kubectl -n TEN_NAMESPACE describe replicaset TEN_REPLICASET
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Events thường có thông tin controller `FailedCreate` hoặc policy rejection. **Audit annotations của ValidatingAdmissionPolicy là nguồn riêng trong API audit records**, không bảo đảm xuất hiện đầy đủ trong `kubectl get events`. Nếu cần audit evidence, làm việc với đội vận hành logging/audit pipeline.

### 18.4. Các chỉ số nên theo dõi

| Chỉ số | Dùng để làm gì |
| --- | --- |
| Admission request count theo operation/resource/namespace | Biết phạm vi ảnh hưởng |
| Policy violations theo rule | Xác định quy tắc nào khó tuân thủ |
| Denied requests và nguyên nhân | Phát hiện rollout bị chặn |
| Warnings/audit annotations | Đo trước khi chuyển sang Deny |
| Webhook latency p95/p99 | Sự cố admission làm chậm API |
| Webhook timeout/error rate | Phân biệt policy violation và infrastructure error |
| Pod `FailedCreate` events | Controller không thể reconcile workload |
| Deployment rollout success/availability | Tác động tới SLO khi policy bật |
| Namespace label/exception changes | Phát hiện bypass hoặc scope drift |
| Image registry policy exception usage | Đo supply-chain migration |

Không đặt alert chỉ dựa tổng số violations: 100 warnings từ một canary test và 1 denial chặn kube-system có mức nghiêm trọng khác nhau. Dùng workload criticality, policy action, namespace, owner và trend.

### 18.5. Error message phải có thể sửa được

Một denial tốt:

~~~text
Pod rejected by require-pod-owner-label:
metadata.labels['owner'] is required and must not be empty.
See internal policy guide ID: ADMISSION-OWNER-001.
~~~

Một denial khó vận hành:

~~~text
admission denied
~~~

Policy message nên chỉ **field, kỳ vọng và hướng xử lý**, tránh in toàn bộ manifest chứa env/Secret, token hoặc thông tin cá nhân. Với nhiều policy rules, message rõ giúp đội ứng dụng sửa một lần thay vì lặp đi lặp lại retry không có thông tin.

## 19. Chẩn đoán vấn đề admission: luồng quyết định

~~~mermaid
flowchart TD
    A["Apply/rollout bị lỗi"] --> B{"Lỗi xảy ra khi API request?"}
    B -->|Không, Pod tồn tại| C["Scheduler, kubelet, registry pull,<br/>runtime, app readiness"]
    B -->|Có| D{"Unauthorized / Forbidden?"}
    D -->|Unauthorized| E["Authentication: kubeconfig/token/expiry"]
    D -->|Forbidden| F{"Message RBAC hay admission?"}
    F -->|RBAC user/verb/resource| G["Kubernetes authorization"]
    F -->|Policy/webhook deny| H["Đọc policy ID, rule, namespace scope"]
    D -->|Webhook timeout/TLS| I["Webhook availability/CA/network/failurePolicy"]
    D -->|Unknown/invalid field| J["API schema/version/manifest"]
    H --> K{"Request là Deployment hay Pod?"}
    K -->|Deployment| L["Đọc root/template CEL path"]
    K -->|Pod từ controller| M["ReplicaSet/Job Events và Pod template"]
    I --> N["Platform incident & rollback plan"]
~~~

### 19.1. 401 không phải policy violation

~~~text
error: You must be logged in to the server (Unauthorized)
~~~

Đây thường là **Kubernetes authentication** (token, client certificate, exec plugin, audience, expiration), không phải CEL rule image/owner. Không sửa bằng cách tự thêm labels hoặc thay `validationActions`.

### 19.2. RBAC Forbidden khác admission Forbidden

RBAC:

~~~text
deployments.apps is forbidden:
User "developer-a" cannot create resource "deployments"
in API group "apps" in namespace "team-a"
~~~

Admission:

~~~text
admission webhook "policy.example.invalid" denied the request:
Pod must define a non-empty owner label
~~~

**Cả hai có thể trả `Forbidden`**, nhưng hướng sửa khác hẳn:

- RBAC: xác minh principal, verb/resource/namespace và RoleBinding cần thiết; request permission review.
- Admission: sửa manifest/policy rule/Binding scope theo security governance.

Đừng cấp `cluster-admin` để chữa một CEL owner label denial. Đừng bỏ owner label để chữa một RBAC denial.

### 19.3. Webhook timeout hoặc TLS failure

Ví dụ:

~~~text
failed calling webhook ...
x509: certificate signed by unknown authority
no endpoints available for service ...
context deadline exceeded
~~~

Đội platform điều tra:

1. Webhook Service/Endpoints/Pod readiness.
2. Admission webhook clientConfig, TLS SAN/CA bundle và certificate rotation.
3. API server → webhook network path, DNS/service routing.
4. `timeoutSeconds` và controller latency.
5. `failurePolicy`, match rules, namespace/object selectors.
6. Sự kiện upgrade/rollout mới nhất.

Không yêu cầu app developer sửa Deployment labels nếu admission service đang lỗi TLS. Không tắt webhook toàn cluster mà thiếu incident approval.

### 19.4. Pod bị PSS Restricted từ chối

Ví dụ:

~~~text
violates PodSecurity "restricted":
privileged, allowPrivilegeEscalation, runAsNonRoot, seccompProfile ...
~~~

Sửa Pod/container `securityContext` theo version/OS constraints, kiểm tra privileged/hostPath/host namespaces và app compatibility. Nếu Pod là CNI/CSI/system component thực sự cần quyền đặc thù, platform quyết định namespace/policy exemptions; không biến cả app namespace thành privileged.

### 19.5. Image policy Deny khác ImagePullBackOff

~~~text
Admission Deny:
  CREATE Pod bị từ chối vì image reference không được phép.
  Pod có thể chưa tồn tại.

ImagePullBackOff:
  Pod object đã được tạo và scheduler/kubelet cố pull image,
  nhưng registry auth/TLS/tag/digest/availability lỗi.
~~~

Vì thế:

- Với admission Deny, sửa image reference/policy exception theo yêu cầu.
- Với ImagePullBackOff, kiểm tra registry endpoint, imagePullSecret, DNS/TLS, digest tồn tại, rate limit và kubelet Events.
- Một policy allowlist thành công **không bảo đảm image pull thành công**.

### 19.6. Deployment đã tạo nhưng không có Pods

Nếu Deployment status không tiến triển:

~~~bash
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get replicaset -o wide
kubectl -n TEN_NAMESPACE describe replicaset TEN_REPLICASET
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Nếu thấy `FailedCreate` từ ReplicaSet controller vì Pod admission, sửa **Deployment.spec.template** và xác minh controllers có thể tạo Pods mới. Đừng xóa Deployment/PVC hoặc ReplicaSet bừa bãi khi workload có dữ liệu.

### 19.7. Policy chỉ chặn ở production, không chặn staging

Có thể do:

- Namespace labels khác nhau.
- Binding `namespaceSelector` match khác.
- PSA level/version khác.
- Policy engine webhook selectors khác.
- Image registry allowlist theo environment.
- Workload template khác do Helm values/kustomize overlays.

Để so sánh, xem **effective manifests đã render** và namespace scope được platform quản lý. Không sửa `pod-security.../enforce` của production để làm cho nó giống staging nếu staging yếu hơn.

### 19.8. CEL policy evaluation error

Ví dụ policy dùng `object.spec.template.spec.containers` nhưng resourceRules lại match `pods`. CEL có thể gặp lỗi field path. Hướng xử lý:

1. Xác minh `resourceRules` và API group/kind.
2. Xem typed object shape của Pod/Deployment/CronJob.
3. Bảo vệ optional fields bằng `has(...)`/logic phù hợp.
4. Thử compliant và non-compliant manifests trên test cluster.
5. Đọc `failurePolicy`/Binding actions và audit.
6. Sửa version policy qua review, không disable trên production theo phản xạ.

Đây là lý do một policy chuyên dụng cho mỗi resource shape thường dễ bảo trì hơn một expression chung quá phức tạp.

## 20. Những hiểu lầm thường gặp

**“Admission policy là một RoleBinding.”** Không. RBAC xác định ai được gọi API; admission kiểm tra request được phép gửi có đáp ứng quy tắc hay không.

**“Có quyền create Pod thì mọi Pod đều được phép.”** Sai. PSA, ValidatingAdmissionPolicy và webhooks có thể reject Pod manifest.

**“Tạo ValidatingAdmissionPolicy nghĩa policy đã enforce.”** Không. Còn cần Binding/matching scope/actions phù hợp.

**“ValidationActions Warn/Audit ngăn mọi manifest sai.”** Không. Warn/Audit phục vụ quan sát; Deny mới từ chối theo Binding behavior.

**“FailurePolicy Fail đồng nghĩa mọi request đều bị deny.”** Sai. Nó điều khiển cách xử lý lỗi đánh giá/webhook theo semantics, không thay policy rules và Binding.

**“ValidatingAdmissionPolicy có thể tự thêm nhãn owner.”** Không. Validation kiểm tra; mutation/defaulting là cơ chế khác.

**“Các labels trên Deployment chắc chắn sẽ có trên Pod.”** Sai. Pod lấy labels từ `spec.template.metadata.labels`, không phải toàn bộ root metadata labels.

**“Policy kiểm tra Pod containers cũng kiểm tra Deployment template.”** Không. `Pod.spec.containers` và `Deployment.spec.template.spec.containers` là hai đường dẫn khác nhau.

**“Policy chỉ trên Deployment đủ bảo vệ mọi Pod.”** Không. Pod có thể được tạo trực tiếp, bởi Job/CronJob hoặc controller khác.

**“PSA Restricted luôn deny CREATE Deployment nếu Pod template sai.”** Không thể mặc định kết luận; Pod enforce và workload warn/audit có phạm vi riêng theo PSA/version.

**“Nếu Deployment đã tồn tại thì Pods chắc chắn sẽ chạy.”** Không. ReplicaSet tạo Pod mới có thể bị admission deny, image pull fail hoặc scheduler Pending.

**“Registry prefix allowlist chứng minh image đã được ký.”** Sai. Prefix chỉ kiểm tra chuỗi tham chiếu; cần signature/provenance verification riêng.

**“Cứ có `@sha256:` trong image reference là mọi thứ an toàn.”** Sai. Cần canonical valid digest, trusted registry, quyền push, provenance, scanning và runtime verify.

**“Tag `:latest` đảm bảo luôn chạy image bảo mật mới nhất.”** Sai. Tag có thể mutable và không chứng minh security posture; digest giúp pin nhưng không đủ.

**“Admission biết trước kubelet có pull image thành công hay không.”** Không. `ImagePullBackOff` xảy ra ở runtime sau khi API chấp nhận Pod.

**“Policy chỉ cần kiểm tra regular containers, init containers luôn đáng tin.”** Sai. Init/ephemeral containers cũng có image và security exposure riêng.

**“Chỉ cần `runAsNonRoot: true` là Pod không có lỗ hổng.”** Sai. Còn privileged/capabilities, syscall, image, ServiceAccount, network, app và node runtime.

**“PSS Restricted bắt buộc `readOnlyRootFilesystem: true` cho mọi Pod.”** Không mặc định coi đây là yêu cầu chung của Restricted; có thể là policy tổ chức bổ sung.

**“Yêu cầu probe cho mọi container luôn đúng.”** Sai. Batch Jobs, init containers, sidecars có lifecycle/health semantics khác.

**“VPA sẽ tự sửa mọi thiếu CPU/memory request khi admission bắt buộc.”** Không. VPA có update modes/metrics/installation riêng; mutation/LimitRange/policy có thể xung đột.

**“Bắt `automountServiceAccountToken: false` toàn cluster luôn an toàn.”** Không. Controllers/operators cần gọi kube-apiserver có thể bị hỏng.

**“Các labels như `owner` luôn đáng tin vì hiện diện trong Pod.”** Không. Developer có thể tự đặt/sửa nếu không có guardrail bảo vệ giá trị và ownership.

**“namespaceSelector là boundary không thể bypass.”** Sai nếu người dùng được sửa namespace labels mà selector dựa vào.

**“`objectSelector` gắn nhãn exempt là ngoại lệ an toàn mặc định.”** Không nếu người được kiểm tra có quyền tự đặt nhãn.

**“Chạy server dry-run nghĩa là cluster không có thay đổi hay side effects nào có thể xảy ra ở webhook.”** Dry-run không lưu resource theo đường bình thường, nhưng vẫn gọi admission thích hợp và phải tin webhook implementation khai `sideEffects` đúng.

**“Client dry-run thành công là admission pass.”** Không. Client dry-run không thay được server validation.

**“Webhooks nên mặc định Ignore để Kubernetes không bao giờ bị chặn.”** Không. Đây là đánh đổi giữa security guarantee và availability, phải có threat model.

**“Webhooks nên mặc định Fail mà không cần HA/monitoring.”** Nguy hiểm. Admission service outage có thể chặn API operations trên diện rộng.

**“Một policy cluster-wide luôn tốt hơn scope có kiểm soát.”** Không. Có thể chặn kube-system/platform controllers; scope và exceptions cần review.

**“Muốn rollback policy chỉ cần xóa toàn bộ webhook configs.”** Không. Cần change/incident process, rollback đúng phạm vi và khôi phục enforcement.

**“Deny CREATE hôm nay làm mọi Pods cũ tự compliant.”** Không. Admission không retroactively sửa toàn bộ runtime objects.

**“Một rule cho CREATE luôn hợp với UPDATE.”** Không. Legacy resources, immutability, oldObject và controller operations cần tính tới.

**“Mọi lỗi Forbidden đều do RBAC.”** Sai. Admission cũng có thể trả Forbidden/Invalid.

**“Mọi lỗi Pod Pending là do admission.”** Không. Admission denial thường khiến Pod không được tạo; Pending có thể là scheduler/storage/capacity.

**“Warning trong kubectl sẽ luôn hiển thị trong GitOps UI.”** Không mặc định. Phụ thuộc client/controller forwarding, logging và audit pipeline.

**“Nếu policy engine Pod Running thì webhook chắc chắn hoạt động.”** Không. Service, TLS, CA bundle, match rules và API server connectivity có thể vẫn lỗi.

**“Image registry allowlist có thể thay image scanning và SBOM.”** Không. Kiểm soát nguồn và kiểm tra nội dung/provenance bổ sung nhau.

**“Namespace production có policy chặt thì staging không cần.”** Nguy hiểm. Staging cần đại diện để test policy, tránh sự cố chỉ xuất hiện khi production rollout.

**“Pod compliant theo admission thì ứng dụng sẽ Ready.”** Không. Probes, image pulls, dependencies, filesystem, quota và code vẫn có thể lỗi.

## 21. Case studies ngắn: quyết định chính sách thực tế

### 21.1. Case A — Yêu cầu nhãn `owner` nhưng Pod không có

**Bối cảnh:** Deployment `orders-api` có `metadata.labels.owner=team-orders`, nhưng template thiếu owner. Namespace production có Pod policy `Deny` yêu cầu owner.

**Diễn biến:**

~~~text
Deployment CREATE → được lưu
ReplicaSet CREATE  → được lưu
Pod CREATE         → bị policy deny: missing owner
Deployment Ready   → 0/3 hoặc không đạt số replica mong muốn
~~~

**Cách xử lý:** sửa `Deployment.spec.template.metadata.labels.owner`, kiểm tra selector không bị đổi bất hợp pháp, rollout theo GitOps và xác minh ReplicaSet Events/Pod readiness. Đồng thời thêm Deployment template validation để báo lỗi sớm hơn.

### 21.2. Case B — Image registry hợp lệ nhưng `ImagePullBackOff`

**Bối cảnh:** Pod dùng `registry.company.example/approved/web@sha256:...`, admission image prefix policy cho phép, nhưng Pod không khởi động.

**Điều tra:** image digest có tồn tại ở repository không, kubelet/node có CA trust/network access/registry credential đúng không, imagePullSecret được cấp đúng ServiceAccount/Pod không, registry có rate limit không. **Không sửa CEL allowlist** vì policy đã allow, lỗi ở image pull/runtime.

### 21.3. Case C — App cần privileged init container

**Bối cảnh:** Một init container chạy migration cũ yêu cầu privileged, trong khi team namespace dùng PSS Restricted.

**Không làm:** đổi `pod-security.kubernetes.io/enforce=privileged` cho toàn namespace production.

**Cách thiết kế:** điều tra vì sao migration yêu cầu privileged; chuyển migration vào build/controller/node bootstrap hoặc workload platform được quản lý; chỉ cân nhắc exception hẹp có threat model, approval và thời hạn. **Một app init step không phải lý do làm mất guardrails của toàn namespace.**

### 21.4. Case D — Policy bắt readiness probe cho CronJob

**Bối cảnh:** Policy tổng quát bắt mọi container có `readinessProbe`. Một CronJob báo cáo chạy ngắn, exit code 0 và không mở HTTP port, bị admission từ chối.

**Nguyên nhân:** quy tắc không phân biệt serving workload với batch workload. Sửa scope/condition theo loại workload và yêu cầu health semantics. **Không thêm fake readiness probe chỉ để lừa policy**, vì nó làm manifest ít trung thực và có thể ảnh hưởng runtime behavior.

### 21.5. Case E — Label exception bị user tự gắn

**Bối cảnh:** Một webhook loại trừ Pod có `metadata.labels.policy-exempt=true`. Người dùng được quyền tạo Pods và tự đặt label đó.

**Rủi ro:** ai cũng có thể bypass registry/privilege policy. Cần chuyển exemption sang nguồn được platform kiểm soát, giới hạn quyền sửa nhãn lựa chọn, ghi audit và có approval/expiry.

### 21.6. Case F — Webhook unavailable khi node pool autoscale

**Bối cảnh:** API server cần gọi webhook fail-closed; webhook endpoints đều không Ready. Scale-up controllers tiếp tục tạo Pods nhưng request bị từ chối.

**Tác động:** không phải scheduler thiếu nodes mà là admission infrastructure blocking. Platform phải khôi phục webhook Service/TLS/replicas hoặc kích hoạt rollback được phê duyệt; đo latency/errors và tránh policy trở thành single point of failure.

### 21.7. Case G — Phát hành policy mới chỉ chặn các Pod cập nhật

**Bối cảnh:** Một số Pods cũ thiếu `cost-center`, policy mới match CREATE/UPDATE. Một automation định thêm annotation phục vụ logging nhưng bị từ chối.

**Nguyên nhân:** policy chưa có kế hoạch legacy migration. Hướng sửa là sửa source manifests, phân loại grandfathering theo `oldObject` nếu thật sự cần và có expiry; không xóa tất cả Pods cũ ngay khi có stateful data/availability constraints.

### 21.8. Case H — Image quay về tag sau webhook mutation

**Bối cảnh:** CI đã render digest-pinned image, nhưng một mutating webhook rewrite image reference để đi qua registry mirror; validating rule chỉ nhìn prefix sau mutation.

**Câu hỏi:** source đã được verify ở đâu, mirror mapping có preserve digest/signature không, final Pod spec là gì và scanner/audit có ghi lại provenance không? Một thay đổi chuỗi image có thể hợp syntax mà vẫn phá bất biến nguồn gốc nếu không có verification pipeline.

## 22. Bài tập tự đánh giá

1. Authentication, authorization và admission khác nhau ở câu hỏi nào trong Kubernetes API?
2. Tại sao một user có RBAC `create deployments.apps` vẫn có thể bị từ chối khi apply Deployment?
3. Mutating admission và validating admission khác nhau thế nào?
4. Pod Security Admission có các levels/modes phổ biến nào?
5. Tại sao PSA `enforce: restricted` không đồng nghĩa CREATE Deployment luôn bị từ chối khi template vi phạm?
6. Vì sao cần kiểm tra cả Deployment root labels và Pod template labels?
7. Nếu Deployment root có owner nhưng template thiếu, controller có thể gặp tình huống gì?
8. `apiGroups: [""]` trong VAP rule có nghĩa gì?
9. Deployment, Pod và CronJob chứa containers ở những field paths nào?
10. ValidatingAdmissionPolicy một mình không có Binding phù hợp có đảm bảo enforce không?
11. `validationActions: [Warn, Audit]` có từ chối Pod thiếu owner không?
12. Khi nào nên chuyển từ Warn/Audit sang Deny?
13. `failurePolicy: Fail` xử lý điều gì khác validationActions?
14. Tại sao kiểm tra `startsWith("registry.example")` là không đủ khi allowlist image registry?
15. Digest image có chứng minh image đã ký và không chứa lỗ hổng không?
16. Vì sao policy chỉ kiểm tra `containers` có thể bỏ sót rủi ro?
17. Một policy yêu cầu `runAsNonRoot` tại container nhưng Pod chỉ khai ở Pod-level. Điều gì có thể xảy ra?
18. `allowPrivilegeEscalation: false` và `readOnlyRootFilesystem: true` có cùng tác dụng không?
19. PSA Restricted và quy tắc custom read-only root filesystem khác nhau ở đâu?
20. Một Job batch không có readiness probe. Có nên chặn mặc định bằng rule yêu cầu probe cho mọi Pod không?
21. CPU request, memory request và memory limit có ý nghĩa gì đối với scheduling/runtime?
22. Tại sao `automountServiceAccountToken: false` không nên bắt cho tất cả operators?
23. Khi nào admission kiểm tra Secret references vẫn không bảo đảm Pod start được?
24. `namespaceSelector` dùng nhãn do app team tự đổi có phải boundary đáng tin không?
25. Vì sao `objectSelector` có label `policy-exempt=true` là anti-pattern nếu developer tự gắn được?
26. Client dry-run khác server-side dry-run thế nào?
27. Một server-side dry-run thất bại do webhook `sideEffects`. Có thể kết luận workload manifest sai không?
28. App được admission allow nhưng Pod ở `ImagePullBackOff`. Nên kiểm tra gì?
29. Pod được API tạo nhưng scheduler `Insufficient memory`. Admission có thể tự tạo node không?
30. Vì sao không bật Deny cluster-wide ngay khi vừa viết CEL expression?
31. Một policy CREATE/UPDATE mới làm update Pods cũ bị deny. Có những chiến lược migration nào?
32. `oldObject` có thể hỗ trợ tình huống nào trong validation UPDATE?
33. Tại sao phải kiểm tra subresources `status`/`scale` khi thiết kế policy match UPDATE?
34. Một webhook timeout với `failurePolicy: Fail` có thể gây hậu quả gì?
35. Những vấn đề TLS nào khiến API server không gọi được webhook?
36. Tại sao CI policy lint không thể thay admission ở kube-apiserver?
37. Tại sao kiểm tra only Pod mà không kiểm tra Helm-generated Job hooks là chưa đủ?
38. Một ReplicaSet báo `FailedCreate` nhưng Deployment được tạo thành công. Nên tìm bằng chứng ở đâu?
39. Một policy kiểm soát registry có thể thay image scanning/attestation không? Vì sao?
40. Liệt kê tám thông tin bắt buộc của một policy exception có trách nhiệm.
41. Không có `owner` nhưng server dry-run vẫn thành công. Nêu ít nhất ba cách giải thích.
42. Khi nào policy enforcement có thể tác động tới node recovery/scale-up?
43. Nếu Pod có `privileged: true` và namespace PSA Restricted, nên làm gì để sửa đúng?
44. Vì sao một compliant Pod không đồng nghĩa ứng dụng đáp ứng SLO?
45. Đề xuất lộ trình production rollout policy label, registry và quyền chạy.

### Gợi ý đáp án

- **Câu 1:** AuthN nhận diện principal; AuthZ kiểm tra quyền verb/resource; admission kiểm tra/mutate object đã qua các bước phù hợp.
- **Câu 2:** Admission validation/PSA/webhook có thể từ chối manifest dù RBAC đã allow.
- **Câu 3:** Mutation thay/bổ sung field; validation cho phép hoặc reject dựa trên quy tắc, không tự default.
- **Câu 4:** Levels Privileged/Baseline/Restricted; modes enforce/warn/audit theo version/namespace.
- **Câu 5:** PSA enforce tập trung Pod admission; controller resource có thể được lưu rồi Pods do controller tạo bị chặn.
- **Câu 6:** Root labels mô tả Deployment, template labels được kế thừa cho Pod, dùng cho selectors/policy/ownership.
- **Câu 7:** Deployment/ReplicaSet tồn tại nhưng Pod CREATE bị deny, rollout không Ready.
- **Câu 8:** Core API group, ví dụ Pods/Services, khác `apps` và `batch`.
- **Câu 9:** Pod `spec.containers`; Deployment `spec.template.spec.containers`; CronJob `spec.jobTemplate.spec.template.spec.containers`.
- **Câu 10:** không; cần Binding match và validationActions phù hợp.
- **Câu 11:** không từ riêng Warn/Audit; nó phát warning/audit khi vi phạm, request còn chịu policy khác.
- **Câu 12:** sau kiểm kê và sửa legacy, test canary/rollout, exception governance, SLO/rollback sẵn.
- **Câu 13:** evaluation errors/failure behavior; khác deny/warn/audit khi rule trả false.
- **Câu 14:** prefix thiếu dấu phân cách dễ chấp nhận hostname tương tự/attacker; cần canonical references.
- **Câu 15:** không; digest pin manifest, cần trusted publisher, ký/attestation, scan và governance.
- **Câu 16:** initContainers, ephemeralContainers và sidecars có image/quyền riêng; phải xét theo schema.
- **Câu 17:** có thể false denial nếu rule không xét Pod-level inheritance.
- **Câu 18:** không; một cái giảm privilege escalation, cái kia cấm ghi root filesystem.
- **Câu 19:** PSS có tập yêu cầu chuẩn versioned; read-only root filesystem thường là policy bổ sung.
- **Câu 20:** không nên; batch không serve traffic nên cần scope theo workload class.
- **Câu 21:** requests phục vụ scheduler/accounting, memory limit kiểm soát usage và OOM behavior.
- **Câu 22:** operators/controllers cần ServiceAccount token để gọi Kubernetes API; cần phân loại.
- **Câu 23:** Secret/key có thể thiếu, RBAC/kubelet mount hoặc runtime config lỗi; kiểm tra tham chiếu không đủ.
- **Câu 24:** không; app có thể bỏ/đổi label để thoát scope nếu không được bảo vệ.
- **Câu 25:** người dùng tự exempt; ngoại lệ phải gắn nguồn tin cậy và audit.
- **Câu 26:** client không áp admission server; server đi qua API/admission phù hợp mà không lưu object.
- **Câu 27:** không; có thể do cấu hình webhook không hỗ trợ dry-run hoặc infrastructure error.
- **Câu 28:** registry auth/TLS/DNS, digest/tag tồn tại, imagePullSecret, node/kubelet Events.
- **Câu 29:** không; scheduler/node autoscaler/ResourceQuota là các cơ chế riêng.
- **Câu 30:** có thể chặn production controllers, Pods legacy, scale-up, lifecycle và availability.
- **Câu 31:** warn/audit, sửa desired manifests, migration staged, grandfathering có hạn, canary.
- **Câu 32:** so sánh trạng thái cũ/mới, ngăn downgrade và hỗ trợ legacy transition.
- **Câu 33:** không được chặn controller/status/HPA vì expression sai shape hoặc match scope quá rộng.
- **Câu 34:** API requests bị reject, rollout và controller recovery có thể bị gián đoạn.
- **Câu 35:** CA bundle sai, cert hết hạn, SAN hostname sai, service endpoint/TLS chain lỗi.
- **Câu 36:** user/controller có thể gọi API ngoài CI, và mutation có thể thay object sau CI.
- **Câu 37:** Jobs/CronJobs/hooks được controller tạo Pods; còn init containers và resource path khác.
- **Câu 38:** ReplicaSet describe, namespace Events, deployment conditions và policy audit logs.
- **Câu 39:** không; registry allowlist chỉ giới hạn source string, không xác minh code/provenance.
- **Câu 40:** policy ID, scope, lý do, owner, approver, expiry, compensation, audit, removal plan.
- **Câu 41:** không có Binding/match, action Warn/Audit, mutation đã thêm owner, rule không áp namespace/operation.
- **Câu 42:** webhook unavailable/fail-closed hoặc Pod policy quá rộng có thể chặn controllers tạo Pods khi node recovery.
- **Câu 43:** sửa Pod spec để không privileged; nếu platform exception thật sự cần thì review riêng, không gỡ PSS toàn namespace.
- **Câu 44:** image pull, scheduling, quota, probes, network, dependencies và app code có thể lỗi sau admission.
- **Câu 45:** inventory → policy tests/CI → Warn/Audit → sửa template/exceptions → Deny canary → monitor → mở rộng dần → rollback plan.

## 23. Checklist trước khi bật Admission Deny

Một chính sách có thể “đúng về bảo mật” nhưng **không thể triển khai** vì chặn workload controller, khiến Pod không được tạo hoặc ngăn người vận hành khôi phục sự cố. Bảng dưới đây dành cho người viết policy và người duyệt thay đổi.

| Mục kiểm tra | Cần có bằng chứng |
| --- | --- |
| **Owner của policy** | Platform/security lead, on-call và change ticket |
| **Mục tiêu** | Quy tắc label, registry, quyền chạy hoặc cấu hình bắt buộc được mô tả rõ |
| **Threat model** | Rủi ro policy giải quyết và các lớp khác vẫn phải bảo vệ |
| **Version support** | Kubernetes server, served admission API, policy engine/webhook compatibility |
| **RBAC tạo/sửa policy** | Chỉ principal được phê duyệt có quyền cluster-scoped |
| **Rule syntax** | CEL/schema expressions được kiểm tra với API version thật |
| **Resource kinds** | Pod, Deployment, StatefulSet, Job, CronJob, DaemonSet và các loại cần thiết |
| **Pod template paths** | Đúng shape của mỗi kind, không dùng Pod path cho Deployment |
| **Operations** | CREATE, UPDATE, DELETE/subresources được xét có chủ đích |
| **Legacy objects** | Số lượng, migration plan, quy tắc grandfathering và expiry |
| **Container coverage** | Regular/init/ephemeral containers theo scope phù hợp |
| **Label rules** | Root/template/selector đúng và giá trị owner đáng tin |
| **Protected labels** | App team không thể sửa label để tự exempt |
| **Image references** | Canonical registry host, repository, tag/digest, architecture |
| **Image verification** | Chữ ký/provenance/scanning nếu bắt buộc, không chỉ prefix |
| **Run permissions** | PSS/PSA, UID, privilege escalation, capabilities, seccomp |
| **Runtime requirements** | Linux/Windows, kernel/CRI, node admission compatibility |
| **Mandatory resources** | CPU/memory requests/limits phù hợp Quota/LimitRange/VPA |
| **Probes** | Chỉ bắt cho đúng workload có serving semantics |
| **ServiceAccount** | Token mount và RBAC theo app/controller needs |
| **Storage/network** | hostPath/CSI/network policies không bị phá trái ý muốn |
| **Namespace scope** | Binding namespaceSelector/matchConstraints đúng và protected |
| **Object selector scope** | Không dùng untrusted labels để bypass |
| **System workload exceptions** | Kube-system/CNI/CSI/monitoring có runbook kiểm chứng |
| **Warn/Audit phase** | Dữ liệu vi phạm, nguyên nhân, owner và timeline |
| **Compliant test** | Ít nhất một manifest hợp lệ qua server-side admission |
| **Non-compliant test** | Mỗi rule có input vi phạm với lỗi dễ hiểu |
| **Controller test** | Deployment → ReplicaSet → Pod, Job/CronJob và rollout |
| **Dry-run support** | Webhook `sideEffects` tương thích; không có side effects trái quy định |
| **PSA version** | Labels enforce/warn/audit và version được pin/review |
| **Validation action** | Deny/Warn/Audit được chọn theo pha và không cấu hình invalid combo |
| **Failure policy** | Fail/Ignore trade-off được duyệt |
| **Webhook HA** | Replicas, TLS rotation, network, timeout và endpoint readiness |
| **Error messages** | Có policy ID, field thiếu và cách khắc phục |
| **GitOps integration** | Source manifests, Helm render, Kustomize overlays và CI checks |
| **Observability** | Warnings, audit, denial rate, webhook latency, failed Pod creates |
| **SLO impact** | Rollout success, Pod availability, node recovery và autoscaling |
| **Emergency playbook** | Rollback đúng Binding/rule, on-call, approval, expiry |
| **Post-change review** | Không mất workload/data; policy còn enforce như mong muốn |

### 23.1. Policy acceptance test nên có cả phép thử âm

Ví dụ đối với `require-pod-owner-label`:

~~~text
Expected Allow:
  CREATE Pod có owner nonempty, đúng namespace và schema.

Expected Violation:
  CREATE Pod thiếu owner.
  CREATE Pod có owner rỗng.
  CREATE Pod có owner sai định dạng, nếu rule cấm.

Expected Not Applicable:
  Object khác kind/scope mà policy không match.

Expected Controller Behavior:
  Deployment template có owner → Pods được tạo có owner.
  Deployment template thiếu owner → feedback sớm qua controller policy
  hoặc Pod CREATE deny với ReplicaSet FailedCreate được quan sát.

Expected Recovery:
  Sửa manifest đúng rule → rollout tiếp tục, không cần tắt policy.
~~~

Nếu rule yêu cầu registry, thêm positive/negative tests cho:

~~~text
registry.company.example/approved/web@sha256:<valid-digest>
registry.company.example.attacker.invalid/approved/web:latest
docker.io/library/web:latest
registry.company.example/unapproved/web@sha256:<valid-digest>
registry.company.example:5000/approved/web@sha256:<valid-digest>
~~~

Các dòng là **chuỗi tham chiếu minh họa**, không bảo đảm image tồn tại. Test chỉ dùng để kiểm tra parser/rule, không pull hoặc chạy image lạ. Đặc biệt phải quyết định chính sách cho registry port/alias/mirrors để tránh false positives và bypasses.

### 23.2. Phép thử từ chối và chấp nhận không được dùng dữ liệu nhạy cảm

Một manifest chứa giá trị plaintext Secret, internal auth token hoặc customer data nếu bị admission webhook ghi vào logs sẽ tạo rủi ro. Hãy dùng **fake/test values**, giới hạn request body logging, bảo vệ audit/trace pipelines và không đưa credentials vào error message.

## 24. Dọn dẹp lab đúng phạm vi

Nếu bạn chỉ chạy **server-side dry-run** của các manifests phần 12 và các lệnh read-only, **không có Pod mới nào được lưu** bởi những lệnh dry-run. Tuy nhiên namespace `admission-policy-lab` có thể đã được tạo nếu bạn thực hiện bước setup.

### 24.1. Kiểm tra trước khi dọn

~~~bash
kubectl config current-context
kubectl get namespace admission-policy-lab --show-labels
kubectl -n admission-policy-lab get pods,deployments,replicasets,jobs,cronjobs
kubectl -n admission-policy-lab get pvc
kubectl -n admission-policy-lab get secrets,configmaps,serviceaccounts
~~~

Nếu namespace không tồn tại, lệnh `get` có thể trả `NotFound`; không tạo namespace chỉ để dọn. Nếu namespace có tài nguyên người khác, **không xóa namespace**.

### 24.2. Chỉ xóa namespace nếu bạn là người sở hữu duy nhất

Nếu namespace **do chính bạn tạo cho lab**, không có resources cần giữ, không có người khác đang dùng và đã được cho phép:

~~~bash
kubectl delete namespace admission-policy-lab
~~~

**Namespace deletion có thể xóa Secrets, PVC và nhiều resource types không được liệt kê bởi `kubectl get all`.** Đừng chạy lệnh này cho namespace dùng chung; nếu không chắc, yêu cầu platform owner xác nhận.

Nếu đội platform đã triển khai **policy/binding canary cluster-scoped** ở phần 13, cần **runbook cleanup riêng của đội platform**:

1. Xác định chính xác Policy/Binding tên và UID theo change ticket.
2. Xác minh không có namespaces/clients vẫn phụ thuộc rule.
3. Ghi lại audit/monitoring results.
4. Rollback/cleanup **đúng policy/binding canary**, không xóa policy dùng chung.
5. Xác minh compliance enforcement chính còn hoạt động.

**Không có lệnh `kubectl delete validatingadmissionpolicy --all` hoặc `delete validatingwebhookconfiguration --all` trong bài học**, vì những thao tác này có thể làm mất hàng rào bảo mật toàn cluster. Không tự thay namespace labels PSA để bỏ kiểm tra.

### 24.3. Báo cáo lab có bằng chứng, không điền số giả

~~~text
CONTEXT:                    <cluster thử nghiệm được phép>
NAMESPACE:                  admission-policy-lab
KUBERNETES_SERVER_VERSION:  <giá trị thật nếu được phép xem>
CURRENT_USER_CAN_CREATE:    yes / no / blocked
PSA_ENFORCE_LABEL:          <restricted/baseline/không có/unknown>
VAP_API_SUPPORTED:          yes / no / cannot read
POLICY_BINDING_SCOPE:       <lab/không có/unknown>

CLIENT_DRY_RUN_GOOD:        accepted / rejected / blocked
SERVER_DRY_RUN_GOOD:        accepted / rejected / blocked
SERVER_DRY_RUN_NO_OWNER:    accepted / warn / denied / blocked
SERVER_DRY_RUN_PRIVILEGED:  accepted / warn / denied / blocked

DENIAL_POLICY_ID:           <nếu thấy, không bịa>
ERROR_LAYER:                RBAC / admission / webhook / schema / unknown
REAL_PRIVILEGED_PODS_RUN:   no
CLUSTER_POLICY_CHANGED:     no (theo scope lab A)
WEBHOOK_GLOBAL_EDIT:        no
NAMESPACE_CLEANUP:          completed / owned by platform / not created
RESULT:                     PASS / BLOCKED / FAILED + evidence
~~~

Đối với phần B platform-only, bổ sung policy/binding version, actions, approved scope, warning/denial metrics, exception list, rollback owner và cleanup ticket. Không báo “đã enforce toàn cluster” chỉ vì YAML mẫu tồn tại trong bài hoặc một dry-run thành công.

## 25. Ghi nhớ

**Thực thi quy tắc label, registry, quyền chạy và cấu hình bắt buộc là bài toán xác định chính sách *và* phạm vi áp dụng.** Kubernetes xác thực người gọi, kiểm tra RBAC, xử lý mutation và validating admission trước khi lưu object; mỗi controller sau đó có thể gửi các request tạo Pod riêng. Vì thế cần phân biệt **Deployment metadata**, **Pod template metadata** và **Pod object**; kiểm tra trên Pod giúp bảo vệ chốt cuối, còn kiểm tra workload templates cho feedback sớm.

**Labels** hỗ trợ ownership và chargeback nhưng có thể bị giả mạo nếu người dùng tự sửa; **registry allowlist** hạn chế image references nhưng không thay digest pinning, chữ ký/provenance và scanning; **quyền chạy** nên bắt đầu từ Pod Security Admission và hardening securityContext phù hợp OS/runtime; **cấu hình bắt buộc** như requests/limits, probes, ServiceAccount và volumes cần khác nhau theo loại workload. Với policy CEL, **`ValidatingAdmissionPolicy` định nghĩa quy tắc, `ValidatingAdmissionPolicyBinding` quyết định scope/actions**, và `Warn/Audit` không đồng nghĩa `Deny`. Mutating/validating webhooks cần quản trị TLS, availability, dry-run side effects và failurePolicy riêng.

**Triển khai an toàn theo vòng lặp:** inventory → viết policy có version → kiểm tra trên manifests/CI → server-side dry-run → Warn/Audit có đo lường → sửa GitOps/Helm/templates → Deny canary → mở rộng theo namespace được quản lý → monitor và rollback có kiểm soát. Khi có lỗi, tách **RBAC Forbidden**, **admission Deny**, **webhook TLS/timeout**, **ImagePullBackOff**, **scheduler Pending** và **application readiness** trước khi sửa. Không bỏ policy cluster-wide vì một Pod không compliant, không tự tạo exception bằng label dễ giả mạo, và không coi Pod được API chấp nhận là đã an toàn ở runtime. **Chính sách chỉ đáng tin khi đúng đối tượng, đúng phạm vi, có thể kiểm chứng và không phá khả năng vận hành workload.**
