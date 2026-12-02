# ErrImagePull, ImagePullBackOff và lỗi xác thực registry trong Kubernetes

## Mục tiêu học tập

Một Deployment đã được API server chấp nhận nhưng Pod mãi không chạy. `kubectl get pods` hiển thị `ErrImagePull`, ít phút sau chuyển thành `ImagePullBackOff`. Người vận hành thường thử xóa Pod, restart Deployment hoặc tạo lại image pull Secret mà chưa đọc nguyên nhân từ kubelet. Những thao tác đó có thể **không giải quyết lỗi gốc**, đồng thời làm tăng số lần gọi registry và gây gián đoạn rollout.

Bài thuộc chương **Chẩn đoán workload** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Mục tiêu là vận hành Kubernetes từ Pod, Deployment, Service, networking, lưu trữ, scheduling và RBAC đến autoscaling theo nguyên tắc **trạng thái mong muốn, quan sát trạng thái thực và sửa đúng tầng lỗi**.

Chủ đề trực tiếp: **ErrImagePull, ImagePullBackOff và lỗi xác thực registry**. Trọng tâm không chỉ là nhớ một câu lệnh tạo Secret, mà là phân biệt **danh tính kéo image**, **đường truy cập registry**, **image reference** và **lỗi runtime**, để đưa workload về trạng thái Ready mà vẫn bảo vệ credentials.

Sau bài học, bạn có thể:

1. Giải thích luồng Pod được schedule → kubelet yêu cầu container runtime kéo image → registry trả manifest/layers → container khởi động.
2. Phân biệt `ErrImagePull`, `ImagePullBackOff`, `InvalidImageName`, `ErrImageNeverPull`, `CreateContainerConfigError` và `CrashLoopBackOff`.
3. Đọc `Pod.status.containerStatuses[].state.waiting.reason/message` và Events có `Failed`/`BackOff` để xác định nguyên nhân **theo request thật**.
4. Phân loại lỗi image name/tag/digest, quyền repository, expired/incorrect credentials, Secret sai namespace, DNS/egress/proxy, TLS/x509, registry rate limit, architecture và registry outage.
5. Hiểu `imagePullSecrets` ở Pod hoặc ServiceAccount, Secret type `kubernetes.io/dockerconfigjson`, sự khác nhau với ServiceAccount token và node-level credential provider.
6. Giải thích `imagePullPolicy: Always`, `IfNotPresent`, `Never` và ảnh hưởng của cache; không dùng cache để che lỗi credential trong production.
7. Sửa hoặc rollback Deployment theo phiên bản image đã được kiểm chứng, không để rollout bị kẹt hoặc làm lộ credential.
8. Thực hành trên namespace lab: một Pod dùng image công khai hợp lệ, một Pod có **tag cố tình không tồn tại**, quan sát `ErrImagePull`/`ImagePullBackOff` và cleanup an toàn.
9. Thiết kế checklist CI/CD, registry access, image pinning và operational runbook ngăn lỗi tái diễn.

## 1. Image pull nằm ở đâu trong vòng đời Pod?

### 1.1. Từ desired state tới container runtime

~~~mermaid
flowchart LR
    A["Deployment/Job/Pod<br/>được khai báo"]
    B["API server<br/>lưu PodSpec"]
    C["Scheduler<br/>gán Pod vào node"]
    D["Kubelet trên node"]
    E["CRI container runtime<br/>containerd/CRI-O..."]
    F["Registry<br/>auth + manifest + layers"]
    G["Container được tạo"]
    H["Startup/readiness<br/>ứng dụng"]
    A --> B --> C --> D --> E
    E <--> F
    E --> G --> H
~~~

Điểm quan trọng:

- **API server** thường không chủ động tải image cho Pod. Nó kiểm tra object theo authorization/admission và lưu PodSpec.
- **Scheduler** chọn node dựa trên requests, constraints và trạng thái cluster; việc schedule thành công không đồng nghĩa node kéo được image.
- **Kubelet** trên node được chọn thực hiện yêu cầu kéo image thông qua **Container Runtime Interface (CRI)**.
- **Registry** cung cấp image manifest, metadata và layers, có thể yêu cầu xác thực và quyền truy cập repository.
- Sau khi image khả dụng tại runtime, kubelet mới tiếp tục tạo/start container theo cấu hình Pod.

Vì vậy một Pod có `spec.nodeName` và phase `Pending` vẫn có thể mắc lỗi image pull. Pod chưa chạy không có nghĩa scheduler vẫn đang chọn node.

### 1.2. Phân biệt ba loại kết nối

| Kết nối | Thực hiện bởi | Dùng để làm gì? | Lỗi thường gặp |
|---|---|---|---|
| `kubectl` → Kubernetes API server | Máy người dùng hoặc CI | Apply Pod/Deployment, đọc status | RBAC, kubeconfig, API TLS. |
| **Node/kubelet/runtime** → image registry | Node chạy Pod | Authenticate và kéo manifest/layers | Registry DNS, node egress, token, x509, rate limit. |
| **Container đang chạy** → downstream Service/API | App process trong Pod | Gọi DNS, database, HTTP API | NetworkPolicy, app auth, downstream timeout. |

Một ứng dụng **chưa được tạo container** thì không thể dùng `kubectl exec` bên trong container đó để thử `curl registry`. Lệnh kiểm tra kết nối từ **máy laptop** cũng không chứng minh node có thể truy cập registry, bởi routing, DNS, proxy và danh tính của hai nơi khác nhau.

### 1.3. Image reference có cấu trúc gì?

Một image tham chiếu đến registry, repository và version:

~~~text
registry.example.com/team/api:1.4.2
└───────────────┘ └──────┘ └───┘
   Registry host   repository tag

registry.example.com/team/api@sha256:<digest>
                                    └─ manifest/content digest
~~~

Các yếu tố cần kiểm tra:

- `registry.example.com` là host/port của registry, có thể gồm project path ở phần repository.
- `team/api` phải khớp **chính xác** tên repo và quyền pull; nhiều registry xử lý tên path/tag có phân biệt chữ hoa/thường theo quy tắc của chúng.
- `:1.4.2` là tag; tag có thể bị di chuyển nếu chính sách registry cho phép, và có thể chưa được publish.
- `@sha256:...` là digest; giúp chỉ đến nội dung manifest nhất định, nhưng phải đúng loại digest và registry có nội dung đó.
- Nếu image không ghi registry host, runtime áp dụng quy tắc tên/registry mặc định của nó; **đừng đoán** image được lấy từ registry nội bộ chỉ vì tổ chức thường dùng nó.

**Bảo vệ supply chain:** trong CI/CD production nên ưu tiên image đã được build, scan và publish; dùng digest/immutable release reference phù hợp thay cho tag `latest` hoặc tag bị ghi đè tùy tiện.

### 1.4. Không nhầm image pull với application start

~~~text
Pod scheduling
    |
    +-- Pending, chưa có node
    |     → FailedScheduling / insufficient resources
    |
    +-- Pod đã có node, kubelet thử lấy image
          |
          +-- Reference/registry/pull thất bại
          |     → ErrImagePull → ImagePullBackOff
          |
          +-- Image đã có
                |
                +-- Tạo container/config thất bại
                |     → CreateContainerConfigError / CreateContainerError
                |
                +-- Process đã chạy rồi thoát
                |     → Error / CrashLoopBackOff / Completed ...
                |
                +-- Process chạy, không Ready
                      → probes/app/dependency
~~~

Hãy phân tầng bằng trạng thái Pod và Events trước khi chọn lệnh sửa. Không tăng CPU requests, mở NetworkPolicy của **Pod** hoặc thêm RoleBinding của ứng dụng một cách máy móc khi lỗi xảy ra ở **node → registry**.

## 2. Phân biệt ErrImagePull và ImagePullBackOff

### 2.1. `ErrImagePull`: thất bại ở một lần thử kéo image

Khi kubelet/runtime không thể kéo image theo cấu hình, trạng thái container đang chờ có thể hiển thị:

~~~text
NAME                 READY   STATUS         RESTARTS   AGE
preview-api-abc123   0/1     ErrImagePull   0          15s
~~~

`ErrImagePull` là **reason hiển thị ở trạng thái chờ** cho một lỗi image pull. Nó không chỉ rõ lỗi là **401 Unauthorized**, **404 Manifest Unknown**, DNS failure hay TLS handshake.

**Không kết luận thiếu imagePullSecret chỉ từ chữ ErrImagePull.** Cần đọc `waiting.message` và Events.

### 2.2. `ImagePullBackOff`: kubelet đang trì hoãn lần thử tiếp theo

Nếu kéo image tiếp tục thất bại, kubelet dùng **exponential backoff** để không gọi registry liên tục:

~~~text
NAME                 READY   STATUS             RESTARTS   AGE
preview-api-abc123   0/1     ImagePullBackOff   0          2m
~~~

`ImagePullBackOff` phản ánh việc **chờ trước khi retry**; nguyên nhân gốc vẫn có thể là cùng lỗi đã ghi trong sự kiện `Failed` trước đó. Trong Kubernetes thông thường, thời gian backoff tăng dần và có giới hạn, nhưng hành vi chính xác phụ thuộc kubelet/version/configuration.

Đừng xóa rồi tạo lại Pod hàng chục lần chỉ để tránh backoff; điều này làm mất dấu vết, tăng requests tới registry, có thể khiến rate limit tồi hơn và không giải quyết sai token/tag.

### 2.3. Kết nối giữa hai trạng thái

~~~mermaid
flowchart TD
    A["Kubelet cần image"]
    B{"Runtime pull được?"}
    C["Có image, tiếp tục<br/>tạo/start container"]
    D["Pull failed<br/>ErrImagePull"]
    E["Ghi Events: Failed<br/>chi tiết nguyên nhân"]
    F["Backoff trước retry<br/>ImagePullBackOff"]
    G{"Thông tin lỗi đã được<br/>khắc phục chưa?"}
    A --> B
    B -->|"Có"| C
    B -->|"Không"| D --> E --> F --> G
    G -->|"Chưa"| B
    G -->|"Rồi"| B
~~~

Sơ đồ là vòng lặp khái niệm: kubelet liên tục reconcile để đạt PodSpec, nhưng **reason có thể đổi theo thời điểm đọc**. Quan sát một snapshot `kubectl get pods` không thay thế dữ liệu Events.

### 2.4. Các trạng thái hay bị nhầm

| Reason / trạng thái | Bản chất | Đầu mối |
|---|---|---|
| `ErrImagePull` | Kéo image thất bại, container chưa được tạo/chạy | `kubectl describe pod`, Events `Failed`, image reference. |
| `ImagePullBackOff` | Đang backoff giữa các lần kéo image lỗi | Events cũ, waiting.message, registry/auth/node. |
| `InvalidImageName` | Tên image không đúng định dạng mà runtime chấp nhận | Sửa chuỗi `image:`, template hoặc mutation. |
| `ErrImageNeverPull` | `imagePullPolicy: Never` nhưng image không sẵn trên node | Kiểm tra policy và image cache/node; không phải cách sửa auth chung. |
| `CreateContainerConfigError` | Image có thể đã có, nhưng config container thiếu/không hợp lệ (ví dụ Secret key) | Pod Events, env/volume references, SecurityContext. |
| `CreateContainerError` | Runtime không tạo/start được container sau khi image sẵn | Runtime/node errors, mounts, permissions. |
| `CrashLoopBackOff` | Container **đã khởi động rồi** và thoát lặp lại | `kubectl logs --previous`, exit code, probes, app. |
| `FailedScheduling` | Chưa đặt Pod lên node | Scheduler Events, requests, taints, PVC topology. |
| `ImageInspectError` hoặc lỗi image metadata runtime | Kubelet/runtime không đọc được metadata image sau khi xử lý | Runtime/node diagnostics; không mặc định do auth. |

`STATUS` của `kubectl get pods` là **cột hiển thị tổng hợp**, không phải lúc nào cũng là giá trị Pod `status.phase`. Trong nhiều trường hợp Pod phase vẫn `Pending` dù cột STATUS là `ImagePullBackOff`; cần xem `containerStatuses[].state.waiting` để hiểu chính xác.

### 2.5. Vì sao restart count có thể bằng 0?

Khi image chưa pull được, process container **chưa từng khởi động**, nên `RESTARTS=0` là bình thường. `ImagePullBackOff` không tính là một lần process crash. Đừng dựa vào số lần restart để xác định có lỗi image pull hay không.

## 3. Quy trình chẩn đoán trong 60 giây đầu

### 3.1. Giữ nguyên bối cảnh trước khi sửa

Thu thập:

~~~bash
# Luôn xác minh cluster/context và namespace trước.
kubectl config current-context
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get deployment,replicaset

# Chọn đúng Pod từ danh sách; không đoán tên.
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Chú ý:

- Pod đã được gán **NODE** chưa? Nếu chưa, có thể cần chẩn đoán scheduler trước.
- Container nào fail: app, init hoặc sidecar? Một Pod nhiều container có thể có một image kéo được, image khác lỗi.
- `Image:` ở Pod thực là gì, có giống manifest/CI output hay bị webhook rewrite?
- `Events` có `Pulling`, `Failed`, `BackOff` hay thông điệp khác?
- Pod được tạo từ Deployment/ReplicaSet revision nào? Chỉ một Pod lỗi hay mọi Pod cùng image?

Không đưa output `kubectl describe`/Events ra ticket công khai khi chưa rà soát tên registry nội bộ, repository path, danh tính, URL có token hoặc dữ liệu nhạy cảm có thể xuất hiện.

### 3.2. Lấy waiting reason/message theo API Pod

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD -o jsonpath='{range .status.containerStatuses[*]}{.name}{" | "}{.state.waiting.reason}{" | "}{.state.waiting.message}{"\n"}{end}'
~~~

Kết quả có thể tương tự:

~~~text
api | ImagePullBackOff | Back-off pulling image "registry.example.com/team/api:1.4.2"
sidecar |  | 
~~~

**Kiểm tra cả init container** nếu Pod có init/sidecar kiểu init:

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{" | "}{.state.waiting.reason}{" | "}{.state.waiting.message}{"\n"}{end}'
~~~

Với những container chưa có status (do Pod đang chờ scheduling hoặc admission khác), danh sách có thể rỗng; đừng mặc định đó là “không có lỗi”.

### 3.3. Đọc image đã được lưu trong PodSpec

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD -o jsonpath='{range .spec.initContainers[*]}INIT {.name}{" -> "}{.image}{"\n"}{end}{range .spec.containers[*]}APP {.name}{" -> "}{.image}{"\n"}{end}'
~~~

Kiểm tra image ở Pod đang lỗi và so với:

- Deployment/StatefulSet/Job template hiện tại.
- Revision/commit image digest mà CI vừa publish.
- Ngày/giờ registry tag xuất hiện hoặc bị garbage-collected.
- Architecture của node được schedule (ví dụ `linux/amd64` hoặc `linux/arm64`).

Nếu PodSpec thực khác manifest GitOps hoặc Dockerfile kỳ vọng, cần điều tra **template render, mutating admission, image rewrite policy, chart values hoặc controller revision**, không vội tạo Secret.

### 3.4. Events: đọc chi tiết của `Failed` trước `BackOff`

Ví dụ minh họa:

~~~text
Type     Reason   Message
Normal   Pulling  Pulling image "registry.example.com/team/api:1.4.2"
Warning  Failed   Failed to pull image "...": unauthorized: authentication required
Warning  Failed   Error: ErrImagePull
Normal   BackOff  Back-off pulling image "..."
Warning  Failed   Error: ImagePullBackOff
~~~

**Đọc chuỗi sự kiện theo thời gian**, không chỉ dòng cuối:

- `unauthorized`, `authentication required` → có thể do không có/bị sai credential hoặc quyền repo.
- `manifest unknown`/`not found` → tag/digest/repository không có; đôi khi registry che “not found” vì thiếu quyền.
- `dial tcp`/`no such host`/`i/o timeout` → DNS, routing, proxy, registry availability.
- `x509: certificate signed by unknown authority` → node runtime không tin CA/registry certificate.
- `toomanyrequests`/`429` → rate limit/quota registry.
- `no match for platform` → image manifest không hỗ trợ OS/architecture của node.

**Events có thời hạn lưu giữ và có thể được gộp**, vì vậy incident dài có thể cần node/kubelet/runtime logs do platform owner truy xuất nếu Events không đủ. Đừng giả định các Events ngày trước vẫn còn mãi.

### 3.5. Một bảng phân nhánh chẩn đoán

~~~mermaid
flowchart TD
    A["Pod ErrImagePull / ImagePullBackOff"]
    B["Đọc NODE, image, waiting.message và Failed Events"]
    C{"Nhóm thông báo?"}
    D["401/403/denied<br/>secret, scope, repo, node identity"]
    E["404/manifest unknown<br/>name/tag/digest/publish"]
    F["DNS/timeout/TLS<br/>node egress, proxy, CA"]
    G["429/quota<br/>rate limit, concurrency, mirror"]
    H["platform/architecture<br/>manifest OS/CPU node"]
    I["Fix đúng nguồn + kiểm thử<br/>image pull và rollout"]
    A --> B --> C
    C -->|"Auth"| D --> I
    C -->|"Not found"| E --> I
    C -->|"Network/TLS"| F --> I
    C -->|"Throttling"| G --> I
    C -->|"Manifest platform"| H --> I
~~~

Quy trình thực tế: **phân nhóm bằng evidence** rồi mới thay image reference, registry credentials hoặc network. Một thông báo `pull access denied` có thể là thiếu quyền hoặc sai repository; phải kiểm tra registry-side log/permissions trong kênh được phép để phân biệt.

## 4. Nguyên nhân từ tên image, tag, digest và manifest

### 4.1. Sai repository hoặc image path

Ví dụ:

~~~yaml
containers:
  - name: api
    image: registry.example.com/prod/payments-ap:1.4.2
~~~

Nếu repository thật là `prod/payments-api`, image reference sai một ký tự sẽ khiến registry không tìm được manifest, hoặc trả thông báo che giấu thông tin tồn tại repository theo quyền của credential.

**Quy trình an toàn:**

1. Đọc image reference từ Pod thực và rendered manifest.
2. So khớp với artifact registry **ở pipeline đã publish**, không chỉ với tài liệu hoặc tên Dockerfile.
3. Xác minh **repository path + tag/digest + registry host** là cùng một release.
4. Nếu cần đổi tên, sửa source-of-truth Deployment/Helm/Kustomize/GitOps và tạo rollout có kiểm soát.
5. Không thử hàng loạt tên repository private bằng credential của tài khoản khác.

### 4.2. Tag chưa được push, bị xóa hoặc đã bị di chuyển

Một CI build có thể tạo Deployment trước khi image push hoàn tất:

~~~text
CI timeline:
  10:01 Build image -> registry.example.com/team/api:git-abc
  10:02 Apply Deployment api:git-abc
  10:03 Push manifest/layers hoàn tất

Kết quả:
  Pod tạo lúc 10:02 gặp manifest unknown.
  Kubelet retry sau khi registry có image và Pod có thể tự hồi phục.
~~~

Điều đáng sửa là **dependency trong pipeline**: đợi push thành công, xác minh manifest availability (qua công cụ registry được cấp quyền) rồi mới promote Deployment.

Ngược lại, khi registry đã garbage-collect image/tag bị xóa, kubelet retry mãi không giúp. Cần restore artifact theo retention policy hoặc rollback sang **digest đã được xác minh còn tồn tại**.

### 4.3. Digest immutable nhưng vẫn cần đúng registry và platform

~~~yaml
# Minh họa cú pháp; giá trị digest bên dưới là placeholder, KHÔNG apply.
image: registry.example.com/team/api@sha256:<DIGEST_DUNG_64_KY_TU_HEX>
~~~

Digest pinning giúp tránh tag thay đổi không dự kiến, nhưng:

- Digest có thể trỏ tới **multi-architecture index** hoặc một **platform-specific manifest**.
- Node `arm64` không chạy được manifest chỉ có `linux/amd64` nếu runtime không có kiến trúc tương thích.
- Registry có thể vẫn yêu cầu auth và repository permission đối với digest.
- Nếu registry xóa/không còn index hoặc manifest tương ứng, pull vẫn thất bại.
- Không gõ tay digest không có thật; lấy từ CI/registry và kiểm tra manifest đã publish.

Lỗi như `no match for platform in manifest`, `no matching manifest for linux/arm64` hoặc `image operating system ... cannot be used` cần xem **OS và architecture của node**, không nên tạo lại pull Secret khi xác thực đã qua.

### 4.4. Kiểm tra architecture của node

Khi đã có `NODE` từ `kubectl get pods -o wide`:

~~~bash
# Chỉ khi có quyền đọc Node.
kubectl get node TEN_NODE \
  -o jsonpath='{.metadata.labels.kubernetes\.io/arch}{" "}{.metadata.labels.kubernetes\.io/os}{"\n"}'

# Hoặc xem object node/labels trong phạm vi RBAC được cấp.
kubectl get node TEN_NODE --show-labels
~~~

Những nhãn thường gặp gồm `kubernetes.io/arch` và `kubernetes.io/os`; một số registry/client cũng báo `linux/amd64` hoặc `linux/arm64` trong lỗi. Người dùng namespaces hạn chế có thể **không có quyền đọc Node**, khi đó nhờ platform cung cấp architecture qua kênh phù hợp, không xin `cluster-admin`.

### 4.5. Lỗi reference syntax khác registry response

| Tín hiệu | Nhận định ban đầu | Hành động đầu tiên |
|---|---|---|
| `InvalidImageName` | Định dạng image reference không hợp lệ | Kiểm tra dấu `:`/`@`, ký tự và Helm template đã render. |
| `manifest unknown` | Reference không tìm thấy tại registry | Xác minh release đã push, repo/tag/digest. |
| `name unknown`/`repository does not exist` | Sai path hoặc thiếu quyền hiển thị | Đối chiếu repo và quyền đọc theo registry owner. |
| `no match for platform` | Node OS/architecture không có image phù hợp | Build multi-arch hoặc chọn node hợp lệ theo scheduling policy. |
| `unsupported media type` | Registry/runtime/manifest format không tương thích | Kiểm tra runtime version, registry support và manifest type. |
| `content digest mismatch` | Registry/cache/artifact bị lỗi hoặc nội dung không nhất quán | Escalate supply-chain/registry integrity; không bỏ qua kiểm tra digest. |

**Không** tắt signature verification, digest checks hoặc cho phép image nguồn lạ chỉ để vượt lỗi integrity.

## 5. Xác thực registry: ai cung cấp credential cho kubelet?

### 5.1. Registry private yêu cầu cả “đúng danh tính” và “đúng quyền”

Một registry có thể xác thực qua username/password, robot token, scoped repository token, cloud IAM node identity hoặc cơ chế credential provider của kubelet. Sau khi xác thực, token vẫn phải có **quyền pull/read** đối với repository path cụ thể.

Phân biệt:

| Thành phần | Nó đại diện cho | Có dùng để pull image không? |
|---|---|---|
| **Kubeconfig của người dùng** | Danh tính gọi Kubernetes API | Không tự cung cấp quyền registry cho kubelet. |
| **Pod ServiceAccount** | Danh tính workload gọi Kubernetes API | Không tự là credential hợp lệ của mọi registry. |
| **Pod `imagePullSecrets`** | Tham chiếu Secret chứa registry credentials | Có, khi runtime/kubelet dùng credential tương ứng và registry chấp nhận. |
| **ServiceAccount `imagePullSecrets`** | Cách khai báo pull secrets mặc định cho Pods dùng SA | Có thể được đưa vào Pod lúc tạo, tùy cấu hình và cơ chế admission. |
| **Kubelet/node credential provider** | Identity/credential từ node/plugin/cloud provider | Có thể dùng để auth registry, không cần Pod imagePullSecret ở vài nền tảng. |
| **Image cache trên node** | Nội dung image đã có sẵn | Có thể tránh tải layers, nhưng không phải quyền truy cập registry bền vững. |

**Kết luận:** `kubectl apply` thành công với một user có quyền admin **không chứng minh** kubelet được phép kéo image từ private registry.

### 5.2. Đọc tham chiếu imagePullSecrets trên Pod

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.spec.imagePullSecrets[*].name}{"\n"}'

kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
~~~

Nếu Pod không khai báo `serviceAccountName`, thường sử dụng ServiceAccount `default` của namespace, theo Kubernetes defaulting/admission. Nếu `imagePullSecrets` trống, vẫn có thể có **node-level credentials** hoặc image public; không kết luận pull chắc chắn thất bại.

**Không** lấy `status: Error` của ServiceAccount token mount hoặc ứng dụng để suy trực tiếp lỗi registry. Pull được thực hiện **trước khi container chạy**, thông qua kubelet/CRI.

### 5.3. Khai báo imagePullSecrets đúng namespace

Ví dụ cấu hình Pod:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-api-example
  namespace: app-demo
spec:
  imagePullSecrets:
    - name: registry-pull
  containers:
    - name: api
      image: registry.example.com/team/api:1.4.2
~~~

Đây là **manifest minh họa**, không tạo Pod với reference private không có thật. Secret `registry-pull` phải có trong **namespace `app-demo`**, nơi Pod chạy; một Secret cùng tên ở `dev` hoặc `default` **không được Pod ở app-demo tham chiếu xuyên namespace**.

Sai lầm phổ biến:

~~~text
Secret registry-pull ở namespace tools
Pod private-api ở namespace app-demo
Pod.imagePullSecrets = registry-pull

=> kubelet/PullImage không tự đi tìm tools/registry-pull.
~~~

Tham chiếu Secret trong `imagePullSecrets` chỉ ghi **tên**, không ghi namespace của Secret, vì Pod và Secret phải cùng namespace.

### 5.4. Secret type `kubernetes.io/dockerconfigjson`

Kubernetes hỗ trợ Secret chứa Docker registry config:

~~~yaml
# SƠ ĐỒ CẤU TRÚC — không copy thành credential thật.
apiVersion: v1
kind: Secret
metadata:
  name: registry-pull
  namespace: app-demo
type: kubernetes.io/dockerconfigjson
data:
  .dockerconfigjson: BASE64_CUA_CONFIG_JSON_CO_CREDENTIAL_DUOC_BAO_VE
~~~

Nội dung `.dockerconfigjson` là JSON config có trường `auths` để gắn registry hosts/credentials, dưới dạng Base64 khi lưu ở `data`. **Base64 là encoding, không phải encryption.** Secret API object có thể chứa dữ liệu nhạy cảm; xem/đọc Secret phải qua RBAC, encryption at rest và audit thích hợp.

Các kiểu Secret khác như `kubernetes.io/dockercfg` có tồn tại phục vụ định dạng cũ; khi triển khai mới thường ưu tiên `kubernetes.io/dockerconfigjson` theo hướng dẫn hiện hành của nền tảng.

### 5.5. Cách kiểm tra Secret **không in credential**

~~~bash
# Chỉ với RBAC được phép trong namespace đích.
kubectl -n TEN_NAMESPACE get secret registry-pull \
  -o custom-columns=NAME:.metadata.name,TYPE:.type

# Đọc metadata tổng quát, không xuất data/auth/token:
kubectl -n TEN_NAMESPACE get secret registry-pull \
  -o jsonpath='{.metadata.name}{" "}{.type}{"\n"}'
~~~

Không dùng:

~~~bash
# PHẢN VÍ DỤ — KHÔNG CHẠY / KHÔNG DÁN VÀO TICKET
kubectl -n TEN_NAMESPACE get secret registry-pull -o yaml
kubectl -n TEN_NAMESPACE get secret registry-pull -o jsonpath='{.data.\.dockerconfigjson}'
~~~

Nếu cần kiểm tra `auths`/host hoặc token scope, platform/security owner nên thực hiện trong môi trường được phép, **không hiển thị chuỗi auth/password**, không gửi decoded JSON qua chat/CI logs. Đối với sự cố 401/403, log từ registry IAM/audit có thể cung cấp nguyên nhân chính xác mà không tiết lộ token.

### 5.6. Tạo Secret bằng automation an toàn

Một cách dành cho **người quản trị có quyền, sau khi nhận config đã được tạo/bảo vệ trong secret manager**, có thể triển khai mà **không xuất credential ra stdout**:

~~~bash
# MINH HỌA QUY TRÌNH, CHỈ THỰC HIỆN SAU PHÊ DUYỆT TRÊN MÔI TRƯỜNG TIN CẬY
kubectl -n TEN_NAMESPACE create secret generic registry-pull \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/SECURE_PATH/dockerconfig.json
~~~

**Cảnh báo:** lệnh trên sẽ **tạo Secret thực** và cần một file Docker config chứa credential thật, vì vậy **không chạy trong lab công khai** hoặc khi chưa có quyền/phê duyệt. Không dùng các biến thể `--dry-run=client -o yaml` hay `get secret -o yaml` để in Base64 credential ra stdout/CI logs. Trong vận hành thật, ưu tiên secrets provisioning đã được tổ chức phê duyệt (ví dụ external secret operator hoặc CI secret manager), không lưu config trong repository, không xuất manifest `data` ra PR và xóa file tạm theo quy trình bảo mật.

Nếu tổ chức dùng `kubectl create secret docker-registry`, tránh đặt password/token trực tiếp ở command-line args hoặc shell history. Ưu tiên môi trường CI secret management và cơ chế cung cấp credentials cấp node/short-lived nếu được nền tảng hỗ trợ.

**Đừng dùng ứng dụng Pod để truyền thông tin đăng nhập vào chính imagePullSecret**, vì container cần pull image **trước khi nó có thể chạy**. Việc cấp credential phải được provision trước.

### 5.7. ServiceAccount có thể đặt imagePullSecrets mặc định

Ví dụ:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-puller
  namespace: app-demo
imagePullSecrets:
  - name: registry-pull
~~~

Pod dùng:

~~~yaml
spec:
  serviceAccountName: app-puller
  containers:
    - name: api
      image: registry.example.com/team/api:1.4.2
~~~

Kubernetes có cơ chế admission/defaulting để đưa pull secrets từ ServiceAccount vào Pod nếu trường Pod chưa được cấu hình, nhưng hãy **đọc Pod object thực** để xác nhận. Khi cập nhật `ServiceAccount.imagePullSecrets`, Pods đã tồn tại **không nhất thiết được tự chỉnh PodSpec**; triển khai lại workloads qua controller/source-of-truth nếu cần.

**Không nhầm `automountServiceAccountToken: false` với tắt `imagePullSecrets`.** Flag automount điều khiển việc mount token Kubernetes API vào container; kubelet vẫn có thể dùng pull secret qua PodSpec để lấy image.

### 5.8. Chọn Pod-level hay ServiceAccount-level?

| Cách | Phù hợp khi | Nguy cơ |
|---|---|---|
| `spec.imagePullSecrets` trên Pod template | Chỉ một workload dùng registry private | Cần khai báo ở mọi template/Helm chart liên quan. |
| `ServiceAccount.imagePullSecrets` | Một nhóm workloads dùng cùng pull identity theo policy | SA bị chia sẻ quá rộng → mọi Pod dùng nó có thể lấy thêm image không cần thiết. |
| **Node credential provider/cloud identity** | Cloud-managed registry và node pool được cấu hình hỗ trợ | Quyền IAM node quá rộng có thể cho nhiều Pods trên cùng node truy cập repos không cần thiết. |

**Principle of least privilege:** tách credential theo team/environment/registry/repository scope, có rotation và audit; không dùng một global robot account pull tất cả production images cho mọi sandbox.

## 6. Chẩn đoán 401/403 và lỗi xác thực registry theo tầng

### 6.1. Authentication và authorization trên registry khác nhau

Một luồng registry thông thường:

~~~mermaid
sequenceDiagram
    participant K as Kubelet / runtime
    participant R as Registry
    participant A as Auth/token service
    K->>R: Yêu cầu manifest của repository/tag
    R-->>K: 401 + auth challenge (nếu cần)
    K->>A: Gửi credential, xin pull scope
    A-->>K: Token hoặc lỗi auth/scope
    K->>R: Gửi token và yêu cầu manifest/layers
    R-->>K: 200 manifest/layers hoặc 401/403/404
~~~

Đây là sơ đồ khái niệm của token-based registry authentication; cách làm chi tiết có thể khác theo registry, proxy, credential provider và token flow.

- **401 Unauthorized** thường gợi ý chưa có hoặc không hợp lệ credential/token, nhưng cũng có thể là auth challenge bình thường khi client bắt đầu request.
- **403 Forbidden** thường gợi ý danh tính đã được nhận nhưng **không có quyền** trên repository/scope, tuy có registry thể hiện lỗi khác.
- **404/manifest unknown** có thể là tên/tag/digest không tồn tại, hoặc registry cố ý che tài nguyên khi người dùng thiếu quyền.
- Một error có thể bọc nhiều tầng: `failed to authorize: failed to fetch oauth token ...` hoặc `insufficient_scope: authorization failed`.

**Không suy từ mã HTTP đơn lẻ**. Lấy đầy đủ `waiting.message`/Events rồi đối chiếu registry audit/IAM logs từ người có quyền, tuyệt đối không gửi token thực lên ticket.

### 6.2. Ma trận lỗi registry authentication

| Dấu hiệu | Nguyên nhân cần kiểm tra | Hành động ưu tiên |
|---|---|---|
| `no basic auth credentials` | Pull secret không được áp dụng, sai registry host, provider không trả token | Đọc Pod `imagePullSecrets`, Secret metadata và node credential provider. |
| `unauthorized: authentication required` | Thiếu/hết hạn/sai credential | Xác minh identity/expiry qua secret manager/registry audit; rotate theo chính sách. |
| `denied: requested access to the resource is denied` | Repo path sai hoặc không có quyền pull | So tên repo và grant `pull/read` của identity. |
| `insufficient_scope` | Token không có scope repo:pull | Registry IAM/token scope và service identity, không mở wildcard. |
| `403 Forbidden` | Policy repository/org/project/IP, token hoặc cloud IAM | Kiểm tra registry audit, repo policy, node identity/egress IP. |
| `pull access denied, repository does not exist` | Repo không tồn tại hoặc registry che tài nguyên | So artifact sau publish và permission trong cùng một nhóm kiểm chứng. |
| `invalid username/password` | Credential cũ, bị rotate, typo | Secret provisioning, rotation, expiry, không in password. |
| `401` chỉ ở vài nodes | Node credential provider/IAM hoặc cache/proxy khác | So node pools, service account binding/instance profile và rollout. |
| Credential hoạt động local, fail trong cluster | Local Docker config khác node/Kubernetes Secret | Kiểm tra credential path mà **kubelet** dùng, không dựa trên `docker login` laptop. |

### 6.3. Kiểm tra Secret đúng type/namespace/name

Ví dụ Pod đang dùng `registry-pull` trong namespace `orders-preview`:

~~~bash
kubectl -n orders-preview get pod TEN_POD \
  -o jsonpath='{.spec.imagePullSecrets[*].name}{"\n"}'

kubectl -n orders-preview get secret registry-pull \
  -o custom-columns=NAME:.metadata.name,TYPE:.type

kubectl -n orders-preview get serviceaccount TEN_SA \
  -o jsonpath='{.imagePullSecrets[*].name}{"\n"}'
~~~

Kỳ vọng Secret type `kubernetes.io/dockerconfigjson` nếu dùng cấu trúc Docker JSON hiện đại. Secret type đúng **không chứng minh** credential bên trong hợp lệ, match đúng registry hostname hoặc có scope pull; xác minh các bước đó trong pipeline/secret manager an toàn.

Nếu thấy Event dạng `FailedToRetrieveImagePullSecret`, hoặc message cho biết Secret không tồn tại:

1. Kiểm tra **namespace của Pod**, không namespace của operator deployment.
2. Kiểm tra tên Secret chính xác, typo và trạng thái provisioning.
3. Kiểm tra ServiceAccount được dùng đúng name và namespace.
4. Kiểm tra credential source-of-truth/ExternalSecret synchronization nếu tổ chức có.
5. Không copy Secret từ production sang sandbox chỉ để thử.

### 6.4. Một Pod có nhiều imagePullSecrets

~~~yaml
spec:
  imagePullSecrets:
    - name: registry-internal
    - name: vendor-registry
~~~

Kubernetes/runtime có thể xem xét nhiều nguồn credentials phù hợp với image registry; thứ tự/thứ tự thử và cách ghép credentials có sắc thái theo kubelet/runtime/credential provider. **Không dựa vào thứ tự liệt kê để đoán secret nào được chọn**, và tránh một Secret có credential bao phủ registry hosts quá rộng.

Điều quan trọng là image host thực (bao gồm port và repository pattern theo provider) có credential phù hợp, token chưa hết hạn và được phép pull artifact.

### 6.5. Auth ở cloud-managed registries

Trong cluster dùng managed registries, image pull có thể dựa vào:

- Identity của **node pool/VM/instance** với quyền pull trên registry.
- Credential provider plugin của kubelet lấy token ngắn hạn.
- Managed Kubernetes integration giữa cluster/node identity và registry.
- Một `imagePullSecret` do external secret workflow cung cấp, được rotate.

**Không mặc định** cloud workload identity mà app dùng để gọi storage/queue tự được kubelet áp cho image pull. Một Pod workload identity có thể được cấp **sau khi container chạy**, trong khi registry auth phải hoạt động **trước khi container chạy**. Cơ chế node/plugin cụ thể phụ thuộc cloud provider và cluster config.

Ví dụ câu hỏi cần chuyển cho platform:

- Node identity của pool `sandbox` có quyền `pull` với đúng registry/project/repository không?
- Cluster/credential provider có hỗ trợ short-lived auth và rotation không?
- Node mới khi autoscale có cùng identity và DNS/proxy/CA trust như node cũ không?
- Egress IP của node có bị registry firewall/allowlist chặn không?
- Có phân vùng private registry/private endpoint khiến node pool mới không tới được không?

### 6.6. Credential hết hạn và sự cố chỉ sau node restart

Một Pod chạy lâu có image đã cache, nên mọi thứ trông ổn. Sau node drain, scheduler đưa Pod lên node mới, kubelet phải xác thực và pull image, nhưng token đã hết hạn:

~~~text
Node A: image cache + Pod đang Running
Node B: mới autoscale, chưa có image
Token registry: đã hết hạn

New Pod trên Node B → ImagePullBackOff
~~~

Đây là lý do kiểm thử rollout/failover với **node mới và image chưa cache** quan trọng hơn việc nhìn Pods cũ Running.

Biện pháp:

- Credential ngắn hạn có **rotation tự động** trước expiry.
- Giám sát pull failures theo node pool/repository.
- Đảm bảo image digest còn được giữ trong retention window cần cho rollback/recovery.
- Kiểm tra node credential provider/managed identity khi scale-out.
- Không vô hiệu hóa token expiry hoặc dùng credential quyền cao vô thời hạn để tránh sự cố.

### 6.7. Tại sao không dùng một “registry admin token”?

Token admin có thể che mất sai permission nhưng làm blast radius tăng:

- Một Pod/Secret bị lộ có thể đọc/push/xóa nhiều repositories.
- Sandbox có thể truy cập image private chứa phần mềm/dữ liệu nhạy cảm.
- Rotation ảnh hưởng mọi workload.
- Audit không phân biệt team/namespace theo identity.

Thiết kế tốt là **pull-only**, hạn chế repo/path và môi trường; có expiry/rotation, không in credential và dùng node plugin hoặc secret delivery theo năng lực nền tảng.

## 7. Lỗi mạng, DNS, proxy, TLS và rate limit

### 7.1. Node egress mới là đường cần kiểm tra

Nếu Pod chưa chạy container, các thử nghiệm từ trong container không thực hiện được. Hãy phân biệt:

~~~text
Laptop/CI -> registry          Có thể OK
Node kubelet/runtime -> registry Có thể FAIL
App Pod -> registry            Chưa tồn tại / không liên quan
~~~

Một NetworkPolicy áp vào network namespace của **Pod** thường không phải kiểm soát trực tiếp cho chính quá trình image pull của kubelet trên **host/node**, mặc dù một CNI/cloud network/firewall/node egress policy có thể ảnh hưởng đường đi đến registry.

**Đừng mở NetworkPolicy egress của Pod** khi Events cho thấy kubelet không resolve được registry. Cần điều tra node DNS, firewall, route, NAT, private endpoint và proxy thực tế.

### 7.2. Phân loại lỗi node → registry

| Event/message ví dụ | Nhóm nguyên nhân | Cần xác minh |
|---|---|---|
| `lookup registry... no such host` | DNS không resolve | Node resolver, private DNS zone, host typo. |
| `dial tcp ... i/o timeout` | Egress/network/registry unreachable | Node route, firewall, NAT, proxy, registry status. |
| `connection refused` | Registry endpoint không nghe/port sai | Host/port, load balancer, firewall. |
| `TLS handshake timeout` | TLS/network/proxy/endpoint quá chậm | Proxy, network latency, registry availability. |
| `x509: certificate signed by unknown authority` | Node runtime không tin CA | Registry cert chain, container runtime trust store. |
| `x509: certificate is valid for ... not ...` | Registry certificate hostname mismatch | DNS alias/hostname/SNI/cert SAN. |
| `server gave HTTP response to HTTPS client` | Registry/proxy dùng HTTP khi client mong HTTPS | Registry endpoint/proxy config, tránh tắt TLS vội. |
| `toomanyrequests` hoặc `429 Too Many Requests` | Registry rate limit | Pull quota, concurrent CI deploys, mirror/cache, credential policy. |
| `503 Service Unavailable` | Registry hoặc dependency tạm hỏng | Provider status, retry budget, failover registry. |
| `unexpected EOF`/layer download interrupted | Truyền tải blob bị gián đoạn, proxy/cache hoặc registry | Network reliability, blob availability, storage integrity. |

Không kết luận chính xác nguyên nhân chỉ từ từ khóa. Một proxy hỏng có thể trả `401`, một firewall trả `timeout`, một registry mirror trả `404` dù origin có artifact. Cần so đường đi **node → endpoint được runtime cấu hình** với artifact origin thực.

### 7.3. Proxy và registry mirror

Một cluster có thể sử dụng:

- Corporate HTTP(S) proxy cho node outbound.
- Container runtime registry mirror/cache thay cho registry origin.
- Private image registry với private DNS và private network endpoint.
- Pull-through cache tại edge, không phải registry gốc.

Vì thế “CI có thể pull image” không chứng minh kubelet truy cập cùng endpoint. Platform owner nên kiểm tra:

1. Node/container runtime registry configuration và mirror mapping.
2. Proxy environment/systemd service settings của kubelet/runtime theo hệ điều hành.
3. `NO_PROXY` cho endpoints nội bộ và cluster/registry hosts theo cấu hình mạng.
4. DNS resolution trên **node**, không chỉ Pod DNS.
5. Trusted CA trên node, cert chain và hostname.

**Không sửa thủ công container runtime config trên một node production** khi chưa có runbook/owner; node pool managed thường sẽ ghi đè khi nâng cấp/recreate.

### 7.4. Lỗi chứng chỉ registry x509

Thông báo `x509: certificate signed by unknown authority` gợi ý node/runtime không tin certificate chain, có thể do CA nội bộ chưa được phân phối cho node mới hoặc proxy TLS interception.

Cách xử lý:

- Xác minh registry hostname, SAN và certificate validity/rotation với security owner.
- Phân phối CA certificate qua node bootstrap/managed image theo phương án được phê duyệt.
- Kiểm tra lại bằng một node test cùng image/runtime configuration.
- Không thêm `insecure_skip_verify` hay cấu hình registry insecure một cách tùy tiện.
- Không nhúng private key, token hoặc CA private material trong ConfigMap/Pod log.

**Phân biệt:** lỗi Kubernetes API TLS trên laptop và lỗi **registry TLS trên node** là hai đường kết nối khác; sửa kubeconfig `certificate-authority-data` của người dùng thường không sửa CA trust cho containerd.

### 7.5. Rate limit và registry abuse

Registry công khai và private có thể giới hạn pull requests hoặc băng thông theo:

- IP/NAT egress: nhiều nodes dùng chung một public IP.
- Token/account hoặc repository access quota.
- Concurrent manifest/layer downloads.
- Băng thông, storage backend hoặc API request budgets.

`ImagePullBackOff` lúc này là cơ chế kubelet tránh retry dồn dập, **không phải lý do để restart Pods hàng loạt**. Thay vì chạy nhiều `kubectl delete pod`:

1. Dừng rollout đồng loạt gây áp lực registry nếu an toàn cho ứng dụng.
2. Xác nhận `429`/registry limit và quota window từ provider/registry owner.
3. Dùng registry mirror/cache tin cậy hoặc pull-through cache nếu nền tảng có.
4. Điều tiết CI deploy concurrency và image pre-pull theo change control.
5. Dùng image hợp lệ, tag/digest có retention ổn định; không pull liên tục chỉ để “làm nóng”.
6. Nếu dùng registry private, xác minh token scope/rate tier và không dùng credential admin để bypass.

### 7.6. Không nhầm `NetworkPolicy` với lưu lượng từ kubelet

Ví dụ một namespace có default-deny egress; Pod không gọi được Internet, nhưng kubelet vẫn có thể pull image nhờ node egress. Ở chiều ngược lại, NetworkPolicy cho Pod egress đầy đủ **không sửa** node firewall/private DNS mà kubelet sử dụng.

Một số cluster có egress enforcement ở lớp host/CNI/cloud mạnh hơn thông thường, nên cần kiểm chứng theo implementation. Tuy nhiên bước điều tra đầu tiên vẫn là **từ node/runtime và Events**, không phải chạy Pod khác cùng namespace rồi suy đoán.

## 8. ImagePullPolicy, image cache và vì sao lỗi có thể không ổn định

### 8.1. Ba giá trị chính

| `imagePullPolicy` | Ý nghĩa | Khi nào phù hợp | Điều không nên làm |
|---|---|---|---|
| `Always` | Mỗi lần container khởi động, kubelet xác minh image reference/digest theo semantics pull và dùng cached layers nếu phù hợp | Production với policy luôn kiểm tra tag/digest hoặc yêu cầu rollout latest theo thiết kế | Không dùng để kéo đi kéo lại một image tag sai. |
| `IfNotPresent` | Chỉ cố tải image khi image chưa có sẵn trên node | Immutable tags/digests và môi trường có cache hợp lệ | Không lấy cache thành bằng chứng credentials/registry còn hoạt động. |
| `Never` | Không cố tải image; runtime chỉ dùng local image | Môi trường hoàn toàn offline/preloaded theo thiết kế được quản lý | Không dùng để che lỗi auth nếu node mới không có image. |

Khi `imagePullPolicy` bị bỏ trống ở lúc object được tạo, Kubernetes áp default theo image tag/reference (ví dụ `:latest` thường dùng `Always`, tag không phải latest thường `IfNotPresent`). **Giá trị đã được default vào object không nhất thiết tự thay đổi** khi sau này đổi image tag; hãy đọc PodSpec/Deployment template thực.

### 8.2. `Always` không có nghĩa luôn tải lại mọi layer

Nếu image đã có layers và digest phù hợp, runtime có thể dùng cached content. Tuy nhiên nó vẫn phải thực hiện những bước xác minh/resolve image theo semantics, nên registry availability/auth vẫn có thể ảnh hưởng khi cần xác nhận tag.

Không mặc định `Always` là giải pháp cho `ImagePullBackOff`. Nếu token sai, manifest không tồn tại hoặc node không truy cập được registry, buộc pull mỗi lần **có thể làm lỗi lặp lại**.

### 8.3. `IfNotPresent` có thể làm một số nodes chạy được, node khác không

~~~text
Node A: image image@sha256:abc đã cache
Node B: node mới, chưa cache image
imagePullPolicy: IfNotPresent

Pod ở A: có thể start được từ cache
Pod ở B: phải pull image và gặp 401/timeout
~~~

Hiện tượng này thường xuất hiện sau:

- Cluster Autoscaler thêm node mới.
- Pod bị evict/drain sang node khác.
- Kubelet/image garbage collection xóa cached image.
- Thay node pool OS/runtime hoặc chuyển architecture.

Một Pod chạy được trên node A **không chứng minh** image access đã sẵn sàng cho recovery. Nên kiểm thử khả năng kéo image từ **một node mới không có cache** trong staging, không chỉ canary trên node đã ấm.

### 8.4. Vì sao không đổi thành `Never` để “chữa” sự cố?

`imagePullPolicy: Never` có thể biến lỗi pull thành `ErrImageNeverPull` trên nodes chưa có image. Nó làm workload phụ thuộc vào node cache và phá tính lặp lại của scheduling/rollback. Chỉ dùng khi môi trường offline/preloaded **có cơ chế phân phối và xác minh image rõ ràng**.

### 8.5. Tên tag `latest` không phải chiến lược versioning

Với mutable tag `latest`:

- Hai Pods tạo cách nhau có thể nhận **hai image khác nhau** nếu tag bị di chuyển.
- Rollback khó tái hiện vì tag không còn trỏ đến nội dung cũ.
- Registry cache/mirror có thể khiến thời điểm thấy tag mới khác nhau.
- Việc kiểm chứng release qua CI không gắn chắc với manifest đang chạy.

Sử dụng version/tag immutable và digest phù hợp; ghi lại release artifact, thời điểm push, platform manifests và retention, để có thể rollback về image **còn tồn tại và truy cập được**.

## 9. Deployment, StatefulSet, Job và init container: xác định nơi phải sửa

### 9.1. Pod do controller sở hữu thì sửa template, không sửa Pod riêng lẻ

Giả sử một Deployment có hai replicas với tag image sai:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: orders-preview
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/payments-api:missing-release
~~~

Đây là **manifest minh họa lỗi**, không phải manifest production đầy đủ; không apply trực tiếp. Deployment controller quản lý ReplicaSet, ReplicaSet quản lý Pods. Nếu chỉ xóa Pod lỗi, controller sẽ tạo Pod mới với **cùng image sai**.

**Đúng hướng:** sửa `spec.template.spec.containers[].image` ở source-of-truth Deployment/Helm/Kustomize/GitOps, hoặc rollback một revision đã được chứng minh có image tốt.

### 9.2. Xác định lỗi ở rollout/revision nào

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE rollout status \
  deployment/TEN_DEPLOYMENT --timeout=120s

kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get replicasets \
  -l app=TEN_APP -o wide
kubectl -n TEN_NAMESPACE get pods \
  -l app=TEN_APP -o wide
~~~

Chọn đúng labels của workload thực, không mặc định mọi chart dùng `app=TEN_APP`. Khi không chắc, đọc `spec.selector` của Deployment và `metadata.ownerReferences` của Pod.

Hãy đối chiếu:

- Revision/ReplicaSet mới có image tag/digest nào?
- ReplicaSet cũ có bao nhiêu Pod còn Ready?
- `maxSurge`/`maxUnavailable` của Deployment là gì? Có đảm bảo availability khi bản mới pull lỗi không?
- `ProgressDeadlineExceeded` có xuất hiện không? Đây là tín hiệu rollout không tiến triển, không tự chỉ ra nguyên nhân image pull.
- HPA đang thay đổi desired replicas trong lúc rollout không?

### 9.3. Sửa image reference theo GitOps/source-of-truth

Ví dụ nếu bản phát hành đúng đã được registry xác minh:

~~~yaml
# Trích đoạn Pod template đã sửa trong source-of-truth.
spec:
  containers:
    - name: api
      image: registry.example.com/team/payments-api:1.4.2
      imagePullPolicy: IfNotPresent
~~~

Trên production, thay ảnh qua commit/release có review, và để controller/GitOps apply. Không cần force-restart toàn bộ Pod nếu đã đổi Pod template; controller tự tạo revision mới theo strategy.

### 9.4. Rollback Deployment là lựa chọn khi release mới sai

Lệnh đọc trước:

~~~bash
kubectl -n TEN_NAMESPACE rollout history deployment/TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get replicasets -l app=TEN_APP
~~~

Nếu tổ chức **cho phép kubectl vận hành trực tiếp**, đã xác minh revision trước còn được registry lưu và credentials còn hoạt động, có thể rollback:

~~~bash
# LỆNH CÓ TÁC ĐỘNG — chỉ sau approval, đúng namespace/context.
kubectl -n TEN_NAMESPACE rollout undo deployment/TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE rollout status \
  deployment/TEN_DEPLOYMENT --timeout=180s
~~~

**Cảnh báo:** GitOps/Helm release controller có thể đưa image sai trở lại nếu source-of-truth chưa được sửa. Rollback API mà không sửa commit/chart/values có thể tạo “reconciliation war”.

Nếu revision cũ dùng image đã bị registry xóa hoặc token hết hạn, rollout undo vẫn có thể **ImagePullBackOff**. Luôn kiểm tra image **còn tồn tại và có thể kéo từ node** trước khi coi rollback là đường cứu.

### 9.5. StatefulSet: không dùng máy móc thao tác của Deployment

StatefulSet có identity, PVC và update ordering riêng. Một Pod kẹt image pull khi update có thể làm các Pods còn lại không được cập nhật theo OrderedReady, tùy update strategy.

Quy trình:

1. Kiểm tra `kubectl describe statefulset` và Pod ordinal nào bị ảnh hưởng.
2. Đối chiếu `updateRevision`/`currentRevision`, partition và Pod template.
3. Chỉ sửa image/credential ở source-of-truth StatefulSet khi đã hiểu chiến lược rollout.
4. Nếu cần xóa Pod kẹt sau khi sửa template, làm theo runbook ứng dụng/statefulset có owner, biết rủi ro với PVC và thứ tự bootstrap.
5. Không force-delete nhiều stateful Pods hoặc xóa PVC để “kéo lại image”.

### 9.6. Job/CronJob: Pod image sai có thể làm tác vụ bị lỡ lịch

Một Job có `parallelism` và `backoffLimit`, nhưng lỗi image pull có thể khiến Pod không bắt đầu thực thi, rồi Job chạm deadline. CronJob tiếp tục lịch chạy mới có thể tạo nhiều Jobs bị lỗi hoặc bị giới hạn bởi quota.

~~~bash
kubectl -n TEN_NAMESPACE get cronjob,job,pod
kubectl -n TEN_NAMESPACE describe job TEN_JOB
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Khi sửa image CronJob, phải chú ý:

- `CronJob.spec.jobTemplate` mới chỉ áp cho Jobs **được tạo sau khi sửa**.
- Jobs/Pods đã tạo có template cũ, thường không tự được cập nhật như Deployment.
- Retry có thể tạo tác vụ trùng nếu một phần công việc đã chạy; phải thiết kế idempotency.
- Không tạo lại Job xử lý tiền/dữ liệu production chỉ để test image pull nếu chưa có cơ chế chống duplicate.

### 9.7. Một Pod có nhiều image khác nhau

Ví dụ:

~~~yaml
spec:
  initContainers:
    - name: migrate-schema
      image: registry.example.com/team/migrator:1.4.2
  containers:
    - name: api
      image: registry.example.com/team/api:1.4.2
    - name: telemetry
      image: vendor.example.org/agent:3.0
~~~

Một image vendor bị `401` trong sidecar có thể làm Pod không Ready dù image API chính được pull thành công. Một init container image lỗi có thể khiến app containers **chưa từng được start**.

Vì vậy luôn đọc:

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE describe pod TEN_POD
~~~

Nếu cần automation, lấy cả `.status.initContainerStatuses`, `.status.containerStatuses` và `.spec.*Containers[].image`. Đừng giả định container đầu tiên là nguồn lỗi.

### 9.8. Ephemeral debug container cũng cần image

Một công cụ debug muốn thêm ephemeral container vào Pod vẫn phải pull debug image ở node khi nó chưa có sẵn. Nếu registry/debug image không truy cập được, debug container có thể không chạy. Với Pod đang ImagePullBackOff, không thể dựa vào exec vào app chưa chạy để sửa lỗi.

Node-level debug có thể yêu cầu quyền đặc biệt và có rủi ro host access; chỉ platform owner thực hiện theo runbook. Ưu tiên Events và registry/backend diagnostics trước khi xin quyền debug node.

## 10. Lab an toàn: phân biệt image hợp lệ và tag không tồn tại

### 10.1. Mục tiêu, phạm vi và điều kiện

Lab tạo hai Pods trong **namespace `image-pull-lab` riêng**, không cần private registry, Secret, Kubernetes API token trong container hoặc network exposure:

1. `pull-ok` dùng image public `registry.k8s.io/pause:3.10` có tag đã được công bố.
2. `pull-bad-tag` dùng cùng repository nhưng tag `training-tag-khong-ton-tai-20261129` để tạo một lỗi **manifest/tag not found** trong môi trường registry có thể truy cập.
3. Dùng `kubectl describe pod` và waiting reason/message để đối chiếu.
4. Không kéo hàng loạt image, không tạo load generator và không in credentials.
5. Cleanup cả namespace sau khi thu bằng chứng và xác nhận sở hữu.

**Chỉ chạy ở cluster sandbox/staging đã được phép.** Không tạo thêm failed Pod trong production chỉ để học; registry rate limits có thể áp cho mọi tenant dùng chung NAT IP.

### Bước 1 — Xác minh context và quyền

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Sau khi chắc chắn đúng sandbox:

~~~bash
kubectl create namespace image-pull-lab
kubectl auth can-i create pods -n image-pull-lab
kubectl -n image-pull-lab get pods
~~~

Nếu không có quyền tạo namespace, xin **namespace lab chuyên dụng**; không tự thay quyền RBAC hoặc dùng namespace đang vận hành.

### Bước 2 — Pod dùng image hợp lệ

Lưu thành `pull-ok.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: pull-ok
  namespace: image-pull-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      imagePullPolicy: IfNotPresent
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 50m
          memory: 32Mi
~~~

Đây là Pod `pause` không phục vụ lưu lượng và không tự tạo Service. Trong cluster có PSS Restricted, image `pause`/securityContext mặc định có thể không đáp ứng policy, nên **không tự hạ nhãn PSA**; nhờ platform cung cấp image/demo Pod được phê duyệt hoặc bỏ qua lab chạy thật.

~~~bash
kubectl apply --dry-run=server -f pull-ok.yaml
kubectl apply -f pull-ok.yaml
kubectl -n image-pull-lab get pod pull-ok -o wide
kubectl -n image-pull-lab describe pod pull-ok
~~~

Nếu cluster cho phép image từ `registry.k8s.io`, Node DNS/egress đúng, image hỗ trợ architecture và quota có capacity, Pod thường sẽ Running. Nhưng **server-side dry-run không kéo image**, nên dry-run thành công không chứng minh `registry.k8s.io` truy cập được.

### Bước 3 — Pod có tag sai, chỉ một instance

Lưu `pull-bad-tag.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: pull-bad-tag
  namespace: image-pull-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: pause
      image: registry.k8s.io/pause:training-tag-khong-ton-tai-20261129
      imagePullPolicy: Always
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 50m
          memory: 32Mi
~~~

Tag được chọn cố tình không trùng một release chính thức; đây là bài tập **lỗi image không tồn tại**, không phải thử sai password/token. Không tạo thêm Pods tương tự hoặc retry ở nhiều namespaces.

Kiểm tra và tạo **chỉ sau khi dry-run được policy của lab chấp nhận**:

~~~bash
kubectl apply --dry-run=server -f pull-bad-tag.yaml
kubectl apply -f pull-bad-tag.yaml
kubectl -n image-pull-lab get pod pull-bad-tag -o wide
kubectl -n image-pull-lab describe pod pull-bad-tag
~~~

**Kỳ vọng:** kubelet thử pull image, Events có `Pulling` rồi `Failed` do tag/manifest không tồn tại, `ErrImagePull` hoặc `ImagePullBackOff`. Nếu lỗi mạng/CA/rate-limit xảy ra trước, message có thể thuộc nhóm khác; **không được chỉnh kết quả thử để ép một trạng thái**.

### Bước 4 — Đọc chính xác lý do chờ

~~~bash
kubectl -n image-pull-lab get pod pull-bad-tag \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" | "}{.state.waiting.reason}{" | "}{.state.waiting.message}{"\n"}{end}'

kubectl -n image-pull-lab get events \
  --field-selector involvedObject.name=pull-bad-tag \
  --sort-by=.lastTimestamp
~~~

Nếu API events implementation không trả các Events với field selector trên, dùng:

~~~bash
kubectl -n image-pull-lab describe pod pull-bad-tag
kubectl -n image-pull-lab get events --sort-by=.lastTimestamp
~~~

Ghi lại **reason, message, node, image, timestamps**; không cần chờ quá lâu để thấy số retry lớn. Có thể kiểm tra lại sau một khoảng ngắn để nhận `ImagePullBackOff` khi kubelet áp backoff.

### Bước 5 — Hiểu vì sao không dùng logs/exec

~~~text
Pod pull-bad-tag:
  container state: Waiting
  image: chưa có
  process: chưa từng chạy

kubectl logs: không có app logs vì container chưa start
kubectl exec: không có process/container để exec
kubectl describe pod + Events: dữ liệu chẩn đoán chính
~~~

Không diễn giải việc `kubectl logs` báo “container waiting” là lỗi logging. Đây là kết quả tự nhiên của image pull thất bại **trước khi container process tồn tại**.

### Bước 6 — Kiểm tra phản ví dụ về authentication

Hai Pods sử dụng **image public** và không có pull secrets:

- `pull-ok` có thể chạy nếu cluster có node egress và image hợp lệ.
- `pull-bad-tag` fail vì tag không tồn tại, **không mặc nhiên vì thiếu imagePullSecret**.

Không tạo Secret giả, không sử dụng credential của registry công ty vào bài lab, không cố đoán tài khoản/token bằng nhiều requests. Với private registry error 401/403 ở hệ thống thật, dùng quy trình mục 6 có owner và audit.

### Bước 7 — Cleanup có kiểm soát

~~~bash
kubectl config current-context
kubectl -n image-pull-lab get pod -o wide
kubectl get namespace image-pull-lab
~~~

Chỉ khi namespace **do bạn tạo riêng cho lab**:

~~~bash
kubectl delete namespace image-pull-lab
~~~

Nếu namespace lab được cấp dùng chung, chỉ xóa đúng `pull-ok` và `pull-bad-tag` do bài học sở hữu, không xóa namespace hoặc thay policies của team.

### 10.2. Bảng nghiệm thu

| Kiểm tra | Kết quả mong đợi | Ý nghĩa |
|---|---|---|
| Context/namespace được phép | Đúng sandbox, chỉ hai Pods demo | Không gây sự cố production. |
| `pull-ok` | Có thể Running khi network/image/PSA cho phép | Node → registry có khả năng pull image công khai. |
| `pull-bad-tag` | Waiting với Failed Events | Tag/repo không tồn tại hoặc một lỗi registry khác được quan sát. |
| Waiting reason | `ErrImagePull` rồi `ImagePullBackOff` có thể xuất hiện | Phân biệt failure và retry backoff. |
| Pod logs | Không có khi container chưa start | Biết nguồn bằng chứng đúng. |
| No credentials | Không tạo/in dockerconfigjson/token | Không biến lab thành rủi ro lộ Secret. |
| Cleanup | Xóa đúng hai Pods/namespace thuộc sở hữu | Không để retry tới registry vô hạn. |

**Không coi lab thất bại nếu cluster chặn image registry công khai theo policy.** Khi đó, ghi nguyên nhân từ Events, dùng image allowlisted theo hướng dẫn platform hoặc thực hành phân tích các thông báo mẫu mà không tạo Pod thật.

## 11. Runbook xử lý ImagePullBackOff trong sản xuất

### 11.1. Bước 0 — Đánh giá tác động trước khi thay đổi

Trước khi chạy bất kỳ lệnh sửa nào:

- Namespace và cluster nào đang ảnh hưởng? Dev, staging hay production?
- Một Pod, một ReplicaSet hay **toàn bộ workload** không pull được image?
- Có Pods của revision cũ vẫn Ready để phục vụ traffic không?
- Service/Ingress/Gateway còn endpoints Ready không, error rate/latency đã vượt SLO chưa?
- Có vừa rollout image mới, rotate Secret, nâng node pool, đổi egress firewall hoặc registry certificate không?
- HPA/Job/CronJob đang làm số Pod lỗi tăng nhanh không?
- Platform/registry owner nào có quyền kiểm tra auth/network mà không phải lộ credential?

Nếu nhiều services cùng fail pull từ một registry, đây có thể là **sự cố registry/node infrastructure**, không phải lỗi của từng ứng dụng; tránh để các team cùng restart tất cả workloads.

### 11.2. Bước 1 — Khóa hiện trạng bằng các lệnh chỉ đọc

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp

kubectl -n TEN_NAMESPACE get deployment,replicaset
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
~~~

Ghi lại Pod UID/name, Node, image string, container name, failure timestamps, Events. Nếu báo cáo ra ngoài đội platform, **sanitise** registry private hostname/path, token URLs và thông tin IAM theo chính sách.

### 11.3. Bước 2 — Phân loại lỗi gốc

| Tín hiệu cụ thể | Nhóm chẩn đoán | Hướng xử lý |
|---|---|---|
| `manifest unknown`/`not found` | Image reference/artifact | Kiểm tra CI push/tag/digest/garbage collection. |
| `unauthorized`/`no basic auth credentials` | Credential provision/registry auth | Pod/SA imagePullSecrets, Secret same namespace, token expiry, node plugin. |
| `denied`/`insufficient_scope` | Repo permissions/identity | Registry IAM scoped pull, repo path và project policy. |
| `x509` | Node runtime CA/trust | Certificate chain, hostname, node bootstrap, platform owner. |
| `no such host`/`i/o timeout` | Node DNS/egress/network | Route, proxy, firewall, NAT, private endpoints. |
| `429`/`toomanyrequests` | Rate limit | Giảm rollout concurrency, dùng mirror/cache, provider quota. |
| `no matching manifest for platform` | Node OS/architecture | Multi-arch build hoặc scheduling đúng node. |
| `InvalidImageName` | Image reference syntax | Helm values/chart rendering/image rewrite. |

Nếu error không thuộc các nhóm trên, **không tự gắn nhãn auth**. Đọc nguyên văn `waiting.message` và kubelet/runtime logs được platform cung cấp.

### 11.4. Bước 3 — Xác định phạm vi: node, image, repo, namespace

Thực hiện một vài đối chiếu có kiểm soát, không chạy test hàng loạt:

| Quan sát | Hướng ưu tiên |
|---|---|
| **Mọi Pod cùng image** lỗi trên nhiều nodes | Reference/registry outage/repo access/credential chung. |
| Chỉ Pod ở **node pool mới** lỗi | Node IAM/credential provider/CA/DNS/proxy/platform. |
| Chỉ **một namespace** lỗi | Pull Secret provisioning, ServiceAccount, policy namespace, repo identity. |
| Chỉ **một repository** lỗi, các repo khác được | Repo name, token scope, artifact retention/manifest, repo policy. |
| Chỉ **một tag/digest** lỗi | Artifact chưa publish/đã xóa/architecture mismatch. |
| Chỉ sau **rotate credentials** | Secret version, expiry, sync, node token cache/refresh. |
| Chỉ khi **HPA scale hoặc node drain** | Image cache che lỗi trước đó; node mới phải pull. |

**Không suy chắc chắn:** nhiều nodes fail có thể do shared NAT/proxy, một namespace fail cũng có thể do selector đưa toàn Pods sang node pool riêng. Ma trận này giúp chọn bước kiểm tra tiếp, không thay bằng chứng trực tiếp.

### 11.5. Bước 4 — Sửa đúng nguồn

**Nhánh A: image reference sai**

1. Xác minh release artifact đã publish và manifest digest còn tồn tại.
2. Sửa tag/digest trong GitOps/Helm/Deployment template.
3. Apply/rollout có kiểm soát ở staging/canary trước production.
4. Theo dõi Ready replicas và Registry pull events.

**Nhánh B: registry 401/403**

1. Xác nhận Pod/SA tham chiếu pull Secret đúng namespace, hoặc node credential provider phù hợp.
2. Nhờ registry/security owner xác minh token expiry, scopes và repo policy **không lộ credential**.
3. Rotate/regenerate credential theo secret manager/approved automation.
4. Cập nhật Secret provisioning và workload template/SA nếu cần; kiểm chứng Pod mới.
5. Không dán token vào `kubectl describe` output, chat, ticket, command-line history hoặc config được commit.

**Nhánh C: TLS/network**

1. Nhờ platform đo kết nối **từ node/runtime** tới registry endpoint thật.
2. Đối chiếu DNS, proxy, CA chain, firewall, NAT, private endpoint và mirror.
3. Thử trên node canary/managed node image, sau đó rollout node config theo policy.
4. Không bỏ kiểm tra TLS hoặc mở Internet toàn cluster chỉ để “fix nhanh”.

**Nhánh D: registry 429/outage**

1. Dừng bớt rollout/CI đồng thời nếu có thể mà không phá SLO.
2. Kiểm tra status/limit window với provider.
3. Dùng mirror/cache/registry redundancy/retention đã được thiết kế.
4. Chỉ tiếp tục rollout khi pull error rate giảm và image có sẵn tại node canary.

### 11.6. Bước 5 — Chọn rollout/rollback theo availability

| Trạng thái | Quyết định khuyến nghị |
|---|---|
| Revision mới fail, revision cũ vẫn Ready | Giữ capacity cũ; rollback/chỉnh template sau kiểm chứng artifact. |
| Mọi Pods đều fail sau node replacement | Ưu tiên sửa registry/node auth/CA và giữ Pods đang chạy, không xóa ồ ạt. |
| Một Pod của StatefulSet không thể start | Xem update ordering/Pod ordinal/PVC, làm theo runbook StatefulSet. |
| Job chưa từng chạy do image lỗi | Sửa image trong source CronJob/Job scheduling và quyết định retry business an toàn. |
| HPA muốn tăng replicas nhưng Pods lỗi pull | Giảm rủi ro tải, kiểm tra Service endpoints/SLO, sửa pull rồi mới tăng capacity kỳ vọng. |

Nếu tạm dừng rollout bằng công cụ deployment controller, cần ghi lại thao tác và bảo đảm nó không ngăn hotfix đến khi resume. Không tự động xóa toàn bộ ReplicaSet cũ hoặc force-rollout khi không có image sẵn.

### 11.7. Bước 6 — Kiểm chứng hồi phục bằng Pod mới

Các phép kiểm chứng:

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE rollout status \
  deployment/TEN_DEPLOYMENT --timeout=180s
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Ghi nhận:

- Containers không còn reason `ErrImagePull`/`ImagePullBackOff`.
- Pods mới được tạo trên node phù hợp và đã Ready.
- Deployment `availableReplicas` đạt nhu cầu; ReplicaSet mới ổn định.
- Service/EndpointSlices chứa các endpoints Ready thực, nếu workload expose Service.
- SLO/latency/errors trở về mức bình thường.
- HPA scale-out/rollout trên node mới không tái hiện lỗi auth/registry.
- Lỗi Pulling/Failed cũ trong Events có thể còn một thời gian; **đừng đếm một event cũ là incident còn đang xảy ra** nếu trạng thái đã hồi phục.

### 11.8. Nếu sự cố vẫn tiếp diễn

Đề nghị platform owner cung cấp evidence của:

- Kubelet logs quanh thời điểm PullImage.
- Container runtime logs/CRI error code và cấu hình registry mirror.
- Node DNS/CA/proxy/egress connectivity.
- IAM/registry audit denial code, token service trace ID đã được redacted.
- Artifact metadata (manifest digest, platform index, retention).

Node-level commands như `crictl pull`, `journalctl -u kubelet`, đọc runtime config hoặc inspect credential providers có thể yêu cầu quyền host và mang rủi ro lộ Secret. **Chỉ dùng trong runbook node diagnostics được cấp phép**, không yêu cầu người dùng ứng dụng SSH vào worker node chỉ vì Pod báo ImagePullBackOff.

## 12. Ngăn lỗi image pull trong CI/CD và thiết kế vận hành

### 12.1. Chỉ deploy sau khi registry đã có artifact

~~~mermaid
flowchart LR
    A["Build + Unit tests"]
    B["Scan + provenance/signature checks"]
    C["Push image manifest/layers"]
    D["Verify tag/digest available<br/>với quyền pull dự kiến"]
    E["Promote immutable reference"]
    F["Canary Deployment"]
    G["Ready/SLO + scale/failover check"]
    H["Full rollout"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

Một pipeline tốt bảo đảm:

1. Build thành công **không phải đã publish**; phải xác nhận push manifest/layers hoàn tất.
2. CI ghi image digest từ registry và gắn với release artifact/commit.
3. Registry retention không xóa image còn cần cho rollback.
4. Cơ chế pull có token/repository scope tương ứng với **node/workload môi trường đích**, không chỉ credential của CI build.
5. Canary pull từ một node chưa có cache, nếu có thể trong staging.
6. Deployment và readiness/SLO được theo dõi; rollout thất bại không bị coi là thành công chỉ vì lệnh apply exit code 0.

### 12.2. Credential lifecycle phải có owner

| Câu hỏi | Cơ chế cần có |
|---|---|
| Ai tạo token registry? | Secret manager/registry IAM owner rõ ràng. |
| Token được dùng ở đâu? | Node credential provider hoặc Secret namespaced, đúng repo scope. |
| Token hết hạn khi nào? | Expiry inventory và rotation tự động. |
| Token bị thu hồi đột ngột? | Registry audit/incident response, canary pull test, rollback plan. |
| Ai có thể đọc Secret? | RBAC tối thiểu, Secret encryption at rest và audit. |
| Khi workload đổi namespace? | Provision Secret/SA ở namespace mới trước deploy. |
| Khi node pool tăng/đổi OS? | Verify IAM, DNS, CA, proxy, mirror và runtime. |

**Không dùng** registry admin account dùng chung mọi namespace. Việc phân tách credentials theo repo/team giúp giảm tác động nếu một Pull Secret bị lộ hoặc một CI token bị thu hồi.

### 12.3. Immutable image references và retention

Nếu release dùng digest, kiểm tra:

- Digest trỏ đúng build đã qua security checks.
- Registry có multi-arch index/manifest tương thích với node pools.
- Tất cả môi trường rollout/rollback có thể pull image theo digest.
- Garbage collection/retention không xóa image đang cần.
- Promotion giữa registry staging/production có tính toàn vẹn và provenance.

Một digest pinned giảm lỗi tag bị di chuyển nhưng **không chữa được 401, DNS hoặc x509**. Supply-chain policy là bổ sung cho registry access policy, không thay thế.

### 12.4. Tách pull availability khỏi app availability

Quan sát:

- **Pull failure rate** theo node pool/registry/repository và lỗi auth/network.
- **Image pull latency** và số lần retry.
- **Pod time to Ready** sau rollout/scale-out, và phần thời gian chờ image.
- **Ready replicas** và Deployment rollout progress.
- **Service endpoints** và 5xx/p95 latency trong lúc rollout.
- **Registry audit/429** và token expiration forecast.
- **Node scale-out tests** từ pool mới/không cache image.

Metrics names/labels thay theo Kubernetes version, runtime, provider và telemetry stack. Đừng tự gán một metric chuẩn chưa xác minh; định nghĩa dashboard từ nguồn thực hiện có permission.

### 12.5. Giới hạn tác động của một registry outage

Trong kế hoạch DR:

- Giữ đủ Pods hiện hữu để phục vụ traffic khi có thể; không force-redeploy toàn hệ thống.
- Có lịch bảo trì và capacity headroom để không cần tạo Pods mới đồng loạt khi registry lỗi.
- Xem xét registry mirror/redundancy trong cùng trust boundary, với kiểm tra integrity.
- Tách CI build identity với node pull identity.
- Bảo đảm rollback image vẫn còn ở registry và trust chain hợp lệ.
- Thử node pool replacement/cluster recovery ở staging trước khi cần DR thật.

Cache có ích cho resilience nhưng **không phải chiến lược DR duy nhất**: node mới/replacement sẽ cần tải image, và một cluster có cache cũ không bảo đảm tự phục hồi sau khi toàn bộ nodes bị thay.

## 13. Các tình huống thực tế và cách suy luận

### 13.1. Tình huống A — CI deploy trước khi image được push

**Bối cảnh:** pipeline tạo Deployment với image `registry.example.com/payments/api:pr-125` ngay sau build, nhưng job push image là tác vụ bất đồng bộ. Pod tạo sớm bị `ErrImagePull` với `manifest unknown`; sau vài phút image được push và một số Pods bắt đầu chạy.

**Suy luận:**

- Vấn đề gốc nằm ở **ordering của CI/CD**, không phải node IAM hay ServiceAccount.
- Bởi manifest cuối cùng có thể tồn tại, việc retry của kubelet làm lỗi có vẻ “tự khỏi”, nhưng khi registry chậm, lỗi tái diễn.
- Rollout có thể hết thời gian và báo ProgressDeadlineExceeded trước khi image xuất hiện.

**Khắc phục bền vững:** pipeline chỉ promote sau khi push hoàn tất và verify manifest/digest với quyền pull của môi trường đích; ghi image digest vào deployment artifact; tránh mutable tag race.

### 13.2. Tình huống B — Secret đúng tên nhưng sai namespace

**Bối cảnh:** nhóm ứng dụng tạo `registry-pull` ở namespace `tools`, trong khi Deployment chạy ở `payments-staging` và Pod spec cũng tham chiếu `registry-pull`. Events có `FailedToRetrieveImagePullSecret` hoặc `unauthorized`.

**Suy luận:**

- `imagePullSecrets` là tham chiếu tới Secret **cùng namespace với Pod**.
- Registry credentials không được tự copy xuyên namespace.
- ServiceAccount `default` của namespace khác không giúp giải quyết nếu Pod không dùng identity đó.

**Khắc phục:** secret provisioning workflow có owner tạo đúng Secret tại `payments-staging`, đúng type/host/scope và rotation; kiểm tra PodSpec mới, không hiển thị Base64 token.

### 13.3. Tình huống C — Pod cũ chạy, node mới báo 401

**Bối cảnh:** HPA tăng replicas khi tải tăng, scheduler đặt Pod mới lên node Autoscaler mới tạo. Pods cũ đều Running; chỉ Pods mới gặp `ImagePullBackOff` với `unauthorized`.

**Các khả năng:**

1. Pods cũ dùng image đã cache; node mới bắt buộc auth/pull.
2. Node IAM/credential provider của pool mới khác pool cũ.
3. Registry token hết hạn, node cũ có cached content.
4. Node mới có proxy/CA/DNS khác, thông báo có thể là lỗi auth bọc từ proxy.

**Cách kiểm tra:** so node pool và runtime image pull events; kiểm tra quyền pull read-only của node identity qua platform owner; xác minh token rotation/registry audit; thử một canary Pod trên node test theo đúng risk controls.

**Không** tăng HPA `maxReplicas` thêm nữa để chữa lỗi auth, vì replicas mong muốn lớn hơn nhưng Pod mới vẫn không Ready.

### 13.4. Tình huống D — Registry trả 429 sau rollout hàng loạt

**Bối cảnh:** hàng chục namespaces deploy cùng lúc sau một base image update, tất cả nodes đi Internet qua một NAT IP. Registry báo `429 Too Many Requests`.

**Khắc phục:**

- Điều tiết rollout concurrency theo team/region.
- Dùng internal mirror/pull-through cache/registry proxy đã được duyệt.
- Kiểm tra authenticated rate tier và registry provider limits.
- Triển khai image release một cách tuần tự có giám sát.
- Không xóa Pods liên tục để “restart pull”, tránh tạo thêm requests.

Đây là **sự cố capacity/registry access**, không phải mỗi namespace cần một ClusterRoleBinding mới.

### 13.5. Tình huống E — Private registry dùng CA nội bộ trên node mới

**Bối cảnh:** node pool được nâng OS image. Pod mới fail với:

~~~text
failed to do request: Head "https://registry.internal.example/v2/...":
x509: certificate signed by unknown authority
~~~

**Suy luận:** registry certificate chain không được container runtime của node tin. `kubectl` trên laptop vẫn hoạt động với Kubernetes API server là chuyện độc lập.

**Khắc phục:** platform kiểm tra node bootstrap CA bundle, runtime registry trust config và hostname/cert chain; áp cấu hình qua managed node image/provisioner; test trên node canary.

**Không** đặt registry thành insecure, tắt TLS verify hoặc copy private CA keys vào Pod để né lỗi.

### 13.6. Tình huống F — Image chỉ hỗ trợ amd64, Pod được schedule lên arm64

**Bối cảnh:** registry auth thành công nhưng kubelet báo `no matching manifest for linux/arm64`. Deployment chạy trên một số node amd64, lỗi khi scale sang node arm64.

**Giải pháp:**

- Build/publish multi-platform image index đã ký và verify cho architectures cần dùng.
- Nếu app không hỗ trợ arm64, điều chỉnh `nodeSelector`/affinity đúng chính sách scheduling, **không** giả mạo architecture label.
- Cân đối capacity của node pool đủ cho HPA/rollout; constraint chỉ amd64 có thể khiến Pods Pending nếu pool không đủ.
- Kiểm tra init/sidecar images cũng có manifest cho platform.

**Không** lấy một image amd64 rồi chạy trên arm64 nếu runtime không hỗ trợ; sửa image build/scheduling thay vì thêm registry password.

### 13.7. Tình huống G — Deploy “thành công” nhưng ReplicaSet không Ready

**Bối cảnh:** `kubectl apply -f deployment.yaml` trả `configured`, CI coi xanh. Sau đó Deployment Available replicas bằng 0 vì Pod `ImagePullBackOff`.

**Nguyên nhân:** apply chỉ bảo đảm object được API server nhận, **không bảo đảm image có thể được node pull và process Ready**.

**Cải thiện pipeline:**

~~~bash
kubectl -n TEN_NAMESPACE apply -f deployment.yaml
kubectl -n TEN_NAMESPACE rollout status \
  deployment/TEN_DEPLOYMENT --timeout=180s
~~~

Pipeline phải xử lý exit code/status thật, kết hợp health probes/SLO phù hợp. Nếu rollout timeout, giữ/rollback đúng release và ghi Events. Không bỏ qua timeout chỉ vì exit code của bước apply bằng 0.

### 13.8. Tình huống H — Secret được rotate nhưng Pods không được tạo mới

**Bối cảnh:** `registry-pull` bị đổi credentials, mọi Pods hiện tại vẫn Running. Team cho rằng lỗi đã được sửa vì không thấy Pod nào `ErrImagePull`.

**Vấn đề:** Pods đang chạy không cần thực hiện pull lại ngay. Kết quả không chứng minh Secret mới đúng, node provider đã cập nhật hay registry còn cho phép pull.

**Kiểm chứng:** thông qua canary Pod hoặc controlled rollout trên node test không cache, dùng đúng ServiceAccount/template; đọc waiting reasons và verify registry audit. Giữ nguyên Pods cũ đang khỏe, không restart toàn cluster.

### 13.9. Tình huống I — Image private pull được ở máy dev, fail trong cluster

**Bối cảnh:** developer chạy `docker pull registry.example.com/team/api:2.0` từ laptop thành công, nhưng Pod vẫn `ImagePullBackOff`.

**Suy luận:** Docker CLI sử dụng **credential local** trong máy developer, không đồng nghĩa kubelet/CRI đang có cùng credential, trust store hoặc network.

**Cách xử lý:** kiểm tra Pod `imagePullSecrets`/SA, node identity và host name trong Secret được cấp phép; registry audit/token scope; node DNS/TLS. Không copy file `~/.docker/config.json` có credential thật vào Git repository hoặc ticket.

### 13.10. Tình huống J — Sidecar image lỗi dù app image tốt

**Bối cảnh:** Container `api` dùng image public, nhưng sidecar observability dùng private registry bị 403. Pod Ready 0/2 hoặc init container sidecar ngăn app start tùy cấu hình.

**Cách xử lý:** kiểm tra **tên container** tại `containerStatuses` và `initContainerStatuses`, images thực sau admission injection, SA/registry credentials cho đúng host và policy sidecar. Không thay image chính khi Events chỉ rõ sidecar.

### 13.11. Tình huống K — Registry mirror cũ trả 404, origin vẫn có image

**Bối cảnh:** CI kiểm tra digest trên registry origin thấy tồn tại, nhưng Kubernetes trên cluster báo `manifest unknown` vì container runtime được cấu hình pull qua mirror chưa đồng bộ.

**Cách xử lý:** platform xác minh mirror mapping/caching/retention, khả năng fallback/replication, namespace credentials và registry response source. Không tự cấu hình containerd trên node production hoặc thử mirror không tin cậy có thể thay nội dung image.

### 13.12. Tình huống L — Lỗi pull và lỗi admission xuất hiện cùng thời điểm

**Bối cảnh:** namespace vừa bật PSA Restricted, image release mới cũng bị thiếu. Một số Pods không được tạo do `violates PodSecurity`; một số Pods đã tạo trước đó chờ `ImagePullBackOff`.

**Suy luận:** đây là **hai lỗi ở hai tầng**. Pod bị admission từ chối sẽ không có containerStatus để xem ErrImagePull; Pod đã được tạo/schedule mới có image pull.

**Runbook:** tách nhóm theo API errors/owner Events và Pod waiting status. Sửa securityContext/PodSpec cho admission, xác minh image/registry cho pull; không hạ PSA toàn namespace chỉ vì image chưa tồn tại.

## 14. Checklist điều tra và vận hành an toàn

### 14.1. Trước khi thay đổi

- [ ] Đã xác minh `kubectl config current-context` và đúng namespace/workload.
- [ ] Có Pod name, Node, container name, image reference thực và controller owner.
- [ ] Đã đọc `kubectl describe pod`, Events `Failed` trước `BackOff`, `waiting.reason/message`.
- [ ] Đã phân biệt `Pending/FailedScheduling` với image pull ở Pod đã schedule.
- [ ] Đã phân biệt `ErrImagePull` với `ImagePullBackOff` và `CrashLoopBackOff`.
- [ ] Biết ảnh hưởng tới Deployment replicas, Service endpoints, HPA, Job schedules và SLO.
- [ ] Đã tránh xóa/rollout lại Pods đang khỏe khi chưa biết registry issue.

### 14.2. Khi kiểm tra image reference

- [ ] Registry hostname/port và repository path đúng với artifact đã publish.
- [ ] Tag/digest có tồn tại và chưa bị retention/GC xóa.
- [ ] CI đã **push hoàn tất trước deploy**.
- [ ] Image index có đúng node `kubernetes.io/os` và `kubernetes.io/arch`.
- [ ] Init/sidecar/ephemeral container images cũng đã được kiểm tra.
- [ ] `imagePullPolicy` và cache semantics đã được hiểu; không dùng `Never` để che auth.
- [ ] Release image có digest/immutable reference và rollback artifact còn truy cập được.

### 14.3. Khi kiểm tra registry authentication

- [ ] Pod `imagePullSecrets` tham chiếu Secret đúng tên **cùng namespace**.
- [ ] Secret metadata type đúng, provisioning/sync không lỗi.
- [ ] ServiceAccount mà Pod dùng có pull secret phù hợp nếu tổ chức triển khai theo SA.
- [ ] Không nhầm Kubernetes API token với registry pull token.
- [ ] Node credential provider/IAM có quyền pull đúng repository và node pool.
- [ ] Credential chưa hết hạn, có rotation và bị hạn chế pull-only/scope tối thiểu.
- [ ] Không in `.dockerconfigjson`, Base64 auth, password, token hoặc registry URL có token vào logs.
- [ ] Không gán registry admin token hoặc ClusterRoleBinding `cluster-admin` để chữa lỗi.

### 14.4. Khi kiểm tra mạng/TLS/registry

- [ ] Lỗi DNS/timeout/x509/429 đã được phân loại theo thông báo thực.
- [ ] Đã kiểm tra node → registry, không suy từ kết nối laptop hay Pod egress.
- [ ] Node DNS, proxy, NAT, private endpoint, firewall/CA trust được platform xác minh.
- [ ] Nếu có mirror, đã xác định endpoint thực của container runtime và tình trạng đồng bộ.
- [ ] Rate limit được xử lý bằng concurrency control/cache thay vì delete Pod lặp lại.
- [ ] Không bỏ TLS verification hoặc mở Internet rộng khi chưa có security approval.

### 14.5. Khi hồi phục

- [ ] Sửa image/credential ở source-of-truth phù hợp (GitOps/Helm/Deployment/SA).
- [ ] Rollback chỉ dùng revision đã xác minh image còn ở registry và có thể pull.
- [ ] Pod mới trên node phù hợp đã start và Ready, không chỉ Pod cũ còn Running.
- [ ] Deployment/StatefulSet/Job có trạng thái đúng và owner Events không còn lỗi mới.
- [ ] Service endpoints và SLO/latency/5xx bình thường.
- [ ] Không còn drift từ GitOps hoặc credential rotation controller.
- [ ] Đã ghi postmortem: nguyên nhân gốc, thông báo lỗi, blast radius và ngăn tái diễn.

## 15. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “ErrImagePull chỉ xảy ra vì thiếu imagePullSecret.” | Có thể do tag/digest sai, registry/network/TLS, 429, architecture và auth. |
| “ImagePullBackOff là ứng dụng crash liên tục.” | Image chưa pull được, kubelet đang trì hoãn retry; khác CrashLoopBackOff. |
| “ImagePullBackOff là trạng thái `Pod.status.phase`.” | Thường là `state.waiting.reason` của một container; Pod phase có thể vẫn Pending. |
| “RESTARTS=0 nghĩa không có lỗi.” | Container chưa chạy nên restart count có thể bằng 0 dù pull thất bại. |
| “Chỉ cần chạy `kubectl logs`.” | Container chưa start thì không có application logs; dùng Events/waiting.message. |
| “`kubectl exec` vào container lỗi để xem DNS.” | Không thể exec vào container chưa được tạo/start. |
| “`kubectl apply deployment` thành công thì image đã hợp lệ.” | API nhận Deployment nhưng kubelet kéo image sau đó; ReplicaSet Pods có thể fail. |
| “Image tên đúng ở Helm values nghĩa Pod thực đúng.” | Mutating admission/template/revision có thể thay image; đọc PodSpec thực. |
| “Tag `latest` luôn là phiên bản mới nhất giống nhau trên mọi node.” | Tag có thể đổi và cache/registry mirror khác nhau; nên pin immutable release/digest. |
| “Pin digest là không còn cần registry auth.” | Registry vẫn có thể yêu cầu credential/permission cho digest. |
| “Tag tồn tại thì image chạy trên mọi node.” | Multi-arch manifest/platform support cần khớp OS và architecture. |
| “Có thể kéo image trên laptop thì cluster cũng kéo được.” | Laptop và kubelet dùng DNS/network/credential/trust store khác nhau. |
| “Pod default ServiceAccount token là token registry.” | Kubernetes API identity khác credential để pull private registry. |
| “imagePullSecret ở namespace khác vẫn dùng được.” | Secret được tham chiếu phải ở **cùng namespace Pod**. |
| “Tên Secret tồn tại là credential chắc chắn hợp lệ.” | Có thể sai type/registry host, hết hạn, thiếu scope hoặc token revoked. |
| “Base64 trong dockerconfigjson nghĩa đã encrypt an toàn.” | Base64 chỉ mã hóa biểu diễn; Secret vẫn cần RBAC/encryption/audit. |
| “Đọc Secret YAML là bước debug không rủi ro.” | Có thể lộ username/password/token; ưu tiên metadata và registry audit. |
| “`automountServiceAccountToken: false` sẽ ngăn kubelet dùng imagePullSecrets.” | Nó điều khiển mount API token vào container, không đồng nghĩa tắt pull Secret của Pod. |
| “403 chỉ do password sai.” | Có thể là repo/project IAM, token scope, registry policy hoặc proxy/firewall. |
| “404 lúc nào cũng nghĩa artifact không tồn tại.” | Registry có thể che repository khi thiếu permission; kiểm tra quyền và artifact. |
| “`failurePolicy` của admission có thể sửa 401 registry.” | Admission và registry authorization là hai tầng hoàn toàn khác. |
| “Tăng RBAC `get secrets` cho app giúp kubelet pull.” | Kubelet pull dùng Secret/node credential provider theo cơ chế riêng; không tự cấp app thêm quyền đọc Secrets. |
| “Thêm ClusterRoleBinding `cluster-admin` là cách sửa registry 401.” | Không; rất nguy hiểm, không cấp pull permission trong registry đúng cách. |
| “Pod NetworkPolicy default-deny luôn làm image pull fail.” | Pull thường diễn ra từ node/runtime; phải kiểm tra node egress/network. |
| “Lỗi x509 nên tắt TLS verify.” | Cần sửa certificate chain/CA trust và hostname ở node runtime. |
| “429 thì xóa Pods để kubelet thử lại nhanh hơn.” | Làm tăng requests và có thể khiến rate limit kéo dài. |
| “`imagePullPolicy: Always` luôn tải lại từng layer.” | Runtime có thể dùng cache theo digest; vẫn cần resolve/kiểm tra reference theo semantics. |
| “`IfNotPresent` chứng minh registry đang khỏe vì Pod chạy được.” | Pod có thể start từ cache, node mới vẫn fail pull. |
| “`Never` sửa được ImagePullBackOff vĩnh viễn.” | Node mới thiếu image sẽ lỗi `ErrImageNeverPull`, phá khả năng phục hồi. |
| “Deployment rollout undo luôn thành công.” | Revision cũ có thể không còn image/permission, GitOps có thể ghi đè rollback. |
| “Một init container đã pull được nghĩa mọi image của Pod đều đúng.” | Mỗi app/init/sidecar có image riêng; một image lỗi vẫn có thể giữ Pod chưa Ready. |
| “Registry outage chỉ là lỗi của developer, không ảnh hưởng availability.” | Scale-out, rescheduling và DR có thể cần image pull từ node mới. |
| “Chỉ có một node lỗi chắc chắn không phải registry.” | Node pool/IAM/CA/proxy/cache và route khác nhau có thể giải thích. |
| “Không còn Events cũ nghĩa chưa từng có lỗi pull.” | Events có retention/gộp theo hệ thống, cần logs/metrics và timeline. |
| “Pod Ready trên node A bảo đảm node B sẽ pull được.” | Node B có thể thiếu cache, credentials, trust hoặc platform image. |

## 16. Câu hỏi tự kiểm tra

1. Vì sao `kubectl apply deployment.yaml` có thể thành công nhưng Pod xuất hiện `ImagePullBackOff`?
2. Kubelet, scheduler và container runtime có vai trò gì trong quá trình image pull?
3. `ErrImagePull` khác `ImagePullBackOff` thế nào? Vì sao backoff không phải process restart?
4. Vì sao Pod có phase `Pending` nhưng cột STATUS là `ImagePullBackOff`?
5. Những trường Pod API nào dùng để xem waiting reason/message và image reference thực?
6. Vì sao `kubectl logs` và `kubectl exec` không phải công cụ đầu tiên khi image chưa được kéo?
7. Một Event báo `manifest unknown` gợi ý những khả năng nào? Khi nào cần kiểm tra registry permissions dù là 404?
8. Registry trả `unauthorized` và `insufficient_scope` khác nhau ra sao về giả thuyết ban đầu?
9. Nếu một Pod có imagePullSecret `registry-pull` ở namespace A, Secret ở namespace B có được sử dụng không?
10. Khi kiểm tra Secret, làm sao xác minh tên/type mà không in credentials?
11. `kubernetes.io/dockerconfigjson` chứa kiểu dữ liệu gì và vì sao Base64 không phải encryption?
12. ServiceAccount token cho Kubernetes API có tự dùng được với mọi private registry không? Vì sao?
13. Cơ chế ServiceAccount.imagePullSecrets và Pod.imagePullSecrets khác nhau ở điểm nào?
14. Nếu sửa ServiceAccount pull secrets, Pods hiện hữu có tự động nhận PodSpec mới không?
15. `automountServiceAccountToken: false` có ảnh hưởng gì đến việc kubelet dùng imagePullSecret?
16. Khi cluster dùng cloud-managed registry, vì sao cần kiểm tra node identity/credential provider chứ không chỉ app workload identity?
17. Vì sao image pull có thể thành công trên node cũ nhưng thất bại sau HPA scale-out hoặc node drain?
18. Registry x509 error khác lỗi Kubernetes API TLS của laptop như thế nào?
19. Một lỗi DNS `no such host` trên kubelet nên được điều tra tại Pod network hay node/runtime?
20. HTTP 429 xuất hiện khi deploy hàng loạt qua NAT IP. Kế hoạch giảm rate limit an toàn gồm gì?
21. `imagePullPolicy: Always`, `IfNotPresent` và `Never` có ý nghĩa khác nhau thế nào?
22. Tại sao chọn `imagePullPolicy: Never` không phải cách sửa private registry credentials?
23. Việc dùng digest thay tag giải quyết rủi ro gì và **không** giải quyết rủi ro nào?
24. Nếu image chỉ có `linux/amd64`, khi nào Pod được schedule lên `linux/arm64` sẽ thất bại?
25. Làm sao xác định image lỗi nằm ở init container, app container hay sidecar?
26. Lỗi image pull của Job/CronJob khác Deployment ở phần cập nhật template và idempotency ra sao?
27. Khi rollback Deployment trong GitOps, cần đảm bảo những gì để bản lỗi không bị reconcile lại?
28. Khi thấy một namespace fail pull còn namespace khác không fail, những yếu tố Secret/SA/IAM/selector nào cần xét?
29. Trong lab với `pull-ok` và `pull-bad-tag`, tại sao không cần tạo Secret hoặc token giả?
30. Hãy thiết kế runbook 6 bước cho một sự cố production khi image của release mới báo 401 trên node mới, trong khi 3 Pods cũ vẫn Ready.

## 17. Tài liệu tham khảo và giới hạn phiên bản

Các nguồn chính thức nên đối chiếu theo phiên bản Kubernetes/CRI và registry đang dùng:

1. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image names, tags/digests, imagePullPolicy, credentials và runtime behavior.
2. [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): Docker config Secret, Pod `imagePullSecrets` và kiểm chứng.
3. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `serviceAccountName`, `imagePullSecrets` của ServiceAccount và token automount.
4. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): danh tính của workload và API token lifecycle.
5. [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): `kubectl describe`, Events và phân loại lỗi của container.
6. [Kubernetes — Debug Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/): debug Pod chưa chạy và resource status.
7. [Kubernetes — Container Images (Kubelet Credential Provider)](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/): node-level credential provider cho image registry.
8. [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/): quan hệ kubelet/CRI và container runtime.
9. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout status, history, undo, controller reconcile.
10. [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): update strategy, ordinals và phục hồi workload có state.
11. [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/): retry, deadlines và cleanup của batch tasks.
12. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): phạm vi network policies và sự khác nhau với node egress.
13. [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): scheduling, requests/limits và runtime resource constraints khác pull.
14. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): phases, container states, Waiting/Running/Terminated.
15. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry API, manifests, blobs và error classes.
16. [OCI Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md): manifest/index hỗ trợ nhiều architectures.

**Giới hạn:** `ErrImagePull`/`ImagePullBackOff` và các container waiting reasons là tín hiệu Kubernetes phổ biến, nhưng **cụ thể message, thời gian backoff, registry auth challenge, token scopes, CRI implementation, kubelet credential providers, caching, node CA/proxy và registry rate limits** phụ thuộc Kubernetes minor, runtime, cloud provider và registry. Tài liệu đưa ra **quy trình phân loại và biểu mẫu lab**, không thay thế registry IAM audit hoặc runbook node do platform quản trị. Chưa chạy vòng Content QA chuyên môn STEP 6.

**Ghi nhớ:** `ErrImagePull` cho biết một lần thử kéo image thất bại; `ImagePullBackOff` cho biết kubelet đang **chờ trước khi thử lại**. Hai trạng thái **không cho biết nguyên nhân gốc**. Bắt đầu từ **PodSpec thực + waiting.message + Events Failed**, rồi phân loại **reference/tag/digest**, **registry 401/403 và credential đúng namespace/scope**, **node DNS/proxy/TLS/429**, hoặc **architecture/platform**. Sửa ở đúng **source-of-truth** và kiểm chứng bằng **Pod mới trên node phù hợp**, không in credentials, không xóa/restart ồ ạt và không dùng `cluster-admin` hay tắt TLS để che một lỗi registry.
