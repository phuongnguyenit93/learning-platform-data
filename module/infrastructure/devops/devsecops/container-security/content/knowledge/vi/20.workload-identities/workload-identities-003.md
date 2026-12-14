# Tắt tự động mount token khi workload không cần

> **Chương:** Danh tính workload  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Chủ đề trọng tâm:** Kiểm soát việc Kubernetes tự đưa ServiceAccount token vào Pod bằng `automountServiceAccountToken`, giảm nguy cơ lộ danh tính workload qua container compromise, nhưng vẫn bảo đảm các ứng dụng và tích hợp thật sự cần xác thực hoạt động đúng.  
> **Đối tượng:** Developer, DevOps, SRE, Platform Security, người review Kubernetes manifest, Helm/Kustomize và chính sách admission.  
> **Phạm vi:** Kubernetes Pods, ServiceAccounts (SA), projected bound tokens, API server, RBAC, identity federation, image pull, sidecar/operator, audit và chính sách CI/CD. Các ví dụ Docker chỉ dùng để đối chiếu mô hình, **không** khẳng định Docker có ServiceAccount token.

Một Pod Kubernetes thường được gắn với một ServiceAccount. Trừ khi có cấu hình hoặc chính sách khác, cơ chế admission có thể tự thêm một volume chứa **ServiceAccount API token** và các dữ liệu hỗ trợ truy cập API server vào Pod. Điều này thuận tiện cho controller, operator và ứng dụng dùng Kubernetes API; nhưng một web server, batch job hoặc backend chỉ giao tiếp với database thường **không cần** dùng Kubernetes API.

Khi ứng dụng không cần danh tính Kubernetes API, token tự mount là **credential dư thừa**: nếu container bị thực thi mã trái phép (RCE), bị lộ file hoặc có người truy cập shell/debug quá rộng, attacker có thể tìm và sử dụng token đó trong thời hạn và quyền còn hiệu lực. Thay vì chỉ giảm quyền RBAC, chúng ta có thể giảm cả khả năng **tiếp xúc với credential**: đặt `automountServiceAccountToken: false` ở đúng phạm vi, rồi xác minh Pod không có token mount ngoài ý muốn.

**Điểm phân biệt quan trọng:** Tắt *automatic mount* không xóa ServiceAccount, không vô hiệu hóa RBAC, không ngăn Pod gọi network tới API server và **không ngăn một volume token được khai báo hoặc inject thủ công**. Đây là một lớp giảm bề mặt tấn công trong kiến trúc nhiều lớp, không phải công tắc “cấm Kubernetes API” tuyệt đối.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt `ServiceAccount`, API server bearer token, Kubernetes RBAC, projected volume, TokenRequest API và các identity liên kết bên ngoài.
2. Trình bày luồng mặc định đưa ServiceAccount token vào Pod, vị trí mount thường gặp và vai trò của kubelet/admission.
3. Xác định workload nào **không cần** Kubernetes API, workload nào thực sự cần và trường hợp có sidecar/agent/webhook.
4. Áp dụng chính xác `automountServiceAccountToken: false` ở Pod và ServiceAccount, giải thích quy tắc ưu tiên Pod > ServiceAccount.
5. Hiểu khác biệt giữa **không auto-mount**, **RBAC tối thiểu**, **network restriction**, **TokenRequest/projected token có audience riêng**, và **imagePullSecrets**.
6. Review Pod/Deployment/Job/CronJob/DaemonSet/StatefulSet, Helm/Kustomize và manifest sau admission để tránh cấu hình chỉ có vẻ an toàn trên Git.
7. Xác minh bằng lệnh chỉ đọc rằng một Pod cụ thể không có volume/mount chứa default API token, **không in token** ra terminal hay log.
8. Chẩn đoán lỗi sau khi tắt mount mà không chữa bằng cách cấp `cluster-admin` hoặc đưa token dài hạn vào môi trường.
9. Thiết kế ngoại lệ có căn cứ cho Kubernetes API client, controller, CSI/monitoring sidecars và workload identity federation.
10. Tạo policy-as-code/CI gates có coverage với cả Pod template, kiểm soát override, annotation và mutation từ admission webhook.
11. Thực hành lab an toàn với YAML và dữ liệu giả, không truy cập Secrets hoặc tokens thật.
12. Thiết kế audit, incident response và checklist giảm blast radius khi Kubernetes ServiceAccount token bị lộ.

## 1. Threat model: vì sao token “mặc định tiện lợi” lại là rủi ro?

### 1.1. Chuỗi tấn công có thể xảy ra

Một tình huống điển hình:

1. Web application có lỗi RCE, path traversal hoặc endpoint cho phép đọc file.
2. Pod chạy với ServiceAccount mặc định; một token Kubernetes API đã tự mount vào container.
3. Attacker lấy được token hoặc dùng nó từ trong container.
4. Attacker gọi Kubernetes API với tư cách ServiceAccount trong giới hạn token, audience, thời hạn và RBAC.
5. Nếu RBAC rộng, attacker có thể xem tài nguyên nội bộ, truy cập Secrets thông qua quyền trực tiếp/gián tiếp hoặc sửa workloads.
6. Nếu RBAC hẹp, rủi ro có thể giảm nhưng vẫn tồn tại những thông tin/discovery permissions hoặc cơ hội lateral movement tùy cluster.

```mermaid
flowchart LR
  WEB["Web app vulnerable to RCE"]
  FILE["Auto-mounted ServiceAccount token"]
  API["Kubernetes API server"]
  AUTH["Authentication (token, audience, expiry)"]
  RBAC["Authorization/RBAC"]
  DATA["Allowed API operations"]
  WEB -->|"read token file"| FILE
  FILE -->|"Bearer token"| API --> AUTH --> RBAC --> DATA
```

Kịch bản trên không có nghĩa mọi Pod sẽ bị chiếm quyền hoặc mọi token có admin rights. Điểm cần loại bỏ là **credential không có nhu cầu công việc**; một khai thác ở application layer không nên mặc nhiên cho attacker thêm một danh tính để thử truy cập control plane.

### 1.2. Những tài sản liên quan

| Tài sản | Giá trị | Nếu token lộ |
|---|---|---|
| Kubernetes API | Điều khiển trạng thái cluster | Có thể gọi API bằng identity của SA trong phạm vi được phép |
| Secret objects | Credential ứng dụng và nền tảng | Có thể bị đọc nếu RBAC hoặc đường gián tiếp cho phép |
| Workload objects | Pod, Deployment, Job, ConfigMap | Có thể bị quan sát/thay đổi nếu được cấp quyền |
| Namespace metadata | Names, labels, endpoints, events | Có thể tiết lộ cấu trúc hệ thống |
| Identity federation | Quyền nhận cloud/service token | Có thể bị lạm dụng qua projected token/integration khác |
| Audit/telemetry | Truy vết actor, source, API operation | Có thể giúp phát hiện dấu hiệu dùng token bất thường |

### 1.3. Các lớp phòng thủ khác nhau

| Lớp | Câu hỏi kiểm soát | Có phải `automountServiceAccountToken` không? |
|---|---|---|
| Credential exposure | Container có sẵn token trên filesystem không? | **Có**, đối với cơ chế auto-mount chuẩn |
| Authentication | Token còn hiệu lực và đúng audience không? | Không; xử lý bởi API server/token issuer |
| Authorization | Identity được làm gì? | Không; do RBAC và authorization plugins |
| Network reachability | Container có gửi được request tới API server không? | Không; NetworkPolicy/firewall/egress |
| Workload identity federation | App có thể nhận cloud token qua kênh nào? | Tùy integration; cần review riêng |
| Runtime hardening | Code trong container có thể đọc mount hoặc thoát isolation không? | Không; user/caps/seccomp/LSM/host policy |
| Token lifecycle | Token được cấp bao lâu, rotate/bound khi nào? | Không; TokenRequest/projected token logic |

**Nguyên tắc:** Credential exposure thấp + quyền RBAC tối thiểu + network controls + runtime hardening + monitoring mới tạo thế phòng thủ nhiều lớp.

### 1.4. Phân loại workload theo nhu cầu thực tế

| Loại workload | Thường cần Kubernetes API token? | Mặc định nên chọn |
|---|---|---|
| Web server phục vụ HTTP | Không, trừ khi có chức năng gọi Kubernetes API | Tắt auto-mount |
| API backend chỉ dùng DB/cache/HTTP upstream | Không | Tắt auto-mount |
| CronJob gửi email hoặc xử lý dữ liệu | Không, nếu chỉ dùng dịch vụ bên ngoài | Tắt auto-mount |
| Data worker đọc message queue | Không | Tắt auto-mount |
| Controller/operator quản lý Pods/CRDs | Có, thường cần xác thực Kubernetes API | Cấp token theo nhu cầu với SA/RBAC riêng |
| Autoscaler/agent đọc Kubernetes resources | Có thể | Review code và token audience/permissions |
| Job chạy `kubectl` nội bộ | Có, nếu thực sự gọi cluster API | Không tắt bừa; thiết kế SA/RBAC tối thiểu |
| Admission webhook server | Không nhất thiết; nhiều webhook chỉ nhận admission requests | Kiểm tra client thực sự cần API hay không |
| Sidecar service mesh/monitoring | Tùy tích hợp và phương thức identity | Kiểm tra token mounts sau mutation |
| Cloud workload identity client | Tùy provider và token federation | Review cơ chế projected token/metadata server |

Mỗi câu trả lời phải dựa trên **hành vi workload và tích hợp**, không chỉ dựa trên tên image hoặc namespace.

## 2. Kubernetes ServiceAccount: danh tính khác credential

### 2.1. ServiceAccount là gì?

`ServiceAccount` là tài nguyên identity cấp namespace dành cho tiến trình/workload, khác với user account của con người. Pod có thể xác định identity bằng `spec.serviceAccountName`. Khi không chỉ định, admission thường gán ServiceAccount tên `default` trong namespace đó (nếu có), nhưng chính sách cluster có thể thay đổi hay từ chối một số cấu hình.

Một ServiceAccount có thể được tham chiếu bởi nhiều Pods. Kubernetes RBAC Roles/RoleBindings hoặc ClusterRoles/ClusterRoleBindings liên kết quyền với subject SA. **Bản thân SA không đồng nghĩa quyền admin**; quyền hiệu lực phụ thuộc các bindings và các authorizers khác.

### 2.2. Danh tính gắn với Pod ngay cả khi không mount token

Ví dụ:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: reports-worker
  namespace: identity-lab
spec:
  serviceAccountName: reports-worker
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.invalid/team/reports@sha256:REPLACE_WITH_VALID_DIGEST
```

Pod vẫn chỉ ra ServiceAccount `reports-worker`, nhưng yêu cầu **không tự gắn** token API vào Pod. Từ đó:

- RBAC bindings của SA không bị xóa hoặc sửa.
- Pod spec vẫn có `serviceAccountName` để admission/identity systems có thể tham chiếu.
- Một operator có quyền thay Pod, inject token volume hoặc cấp credential qua kênh khác cần được giám sát riêng.
- Workload có thể dùng phương thức xác thực khác như cloud metadata hoặc static credential; phải review tất cả.

**Không kết luận:** “ServiceAccount đã biến mất”, “Pod không thể liên lạc API server” hoặc “không có bất cứ credential nào”.

### 2.3. Kubernetes API token có những thông tin gì?

ServiceAccount API token thường là bearer token được API server chấp nhận nếu:

- Chữ ký/issuer/key verification hợp lệ.
- Audience đúng với API server hoặc relying party được chỉ định.
- Token chưa hết hạn và binding của token còn hợp lệ theo cơ chế tương ứng.
- Identity được nhận diện và không bị từ chối bởi các kiểm tra khác.

Sau authentication, RBAC/authorization quyết định quyền gọi API. **Authentication thành công không bảo đảm authorization thành công**.

Token là credential nhạy cảm; không in, copy, commit hoặc decode token đang hoạt động trong các bài lab. Nếu cần xem thông tin lý thuyết về claims, dùng JWT giả tạo không có giá trị xác thực, không dùng production token.

### 2.4. Legacy long-lived tokens và bound projected tokens

Trong Kubernetes đời cũ, ServiceAccount tokens thường được tạo/lưu dưới dạng Secret `kubernetes.io/service-account-token` với thời hạn dài hoặc không được bound theo Pod. Các phiên bản hiện đại chủ yếu sử dụng `TokenRequest` và projected ServiceAccount tokens có **thời hạn và ràng buộc** với Pod hoặc object theo API cơ chế hiện hành. Kubelet có thể yêu cầu và làm mới token trong projected volume.

Điểm cần nhớ:

- Token tự mount hiện đại **thường không phải** một Secret token lâu dài được tạo tự động riêng cho mỗi SA.
- Token ngắn hạn vẫn có thể bị lạm dụng trong thời gian còn hiệu lực.
- Legacy Secret-based tokens có thể vẫn tồn tại do migration/manual creation; cần inventory và xử lý theo version/provider.
- Tắt auto-mount không tự revoke một token đã bị lộ trước đó.
- Các trường audience, expiry, bound object và refresh cần được kiểm tra theo phiên bản cluster.

### 2.5. Vị trí mount thông thường

Trên Pod được auto-mount token với các setting mặc định phổ biến, đường dẫn thường là:

```text
/var/run/secrets/kubernetes.io/serviceaccount/
  token       # bearer token, TUYỆT ĐỐI không in nội dung
  ca.crt      # CA trust data dùng cho API
  namespace   # namespace của Pod
```

Các file này thường nằm trong projected volume do admission/kubelet tổ chức. Tên volume có thể có prefix như `kube-api-access-...`. **Không dựa duy nhất vào tên volume:** một token có thể được mount ở đường dẫn khác khi khai báo thủ công hoặc được webhook inject.

### 2.6. Token không phải điều kiện để pull private image

`imagePullSecrets`, node/kubelet credential provider và cloud registry identity là các cơ chế phục vụ việc **kubelet tải image**, không phải ServiceAccount token mount vào application filesystem. ServiceAccount có thể chứa `imagePullSecrets` và Pod vẫn dùng chúng khi `automountServiceAccountToken: false`, tùy admission/config.

Không bật lại API token automount chỉ để sửa một lỗi `ImagePullBackOff` trước khi phân tích registry authentication riêng.

## 3. Cơ chế auto-mount và quy tắc ưu tiên

### 3.1. Hai vị trí cấu hình chính xác

Trong `ServiceAccount`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: reports-worker
  namespace: identity-lab
automountServiceAccountToken: false
```

Trong `Pod` (hoặc `spec.template.spec` của workload controller):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: reports-worker
  namespace: identity-lab
spec:
  serviceAccountName: reports-worker
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.invalid/team/reports@sha256:REPLACE_WITH_VALID_DIGEST
```

Hai field có tên giống nhau nhưng ở **đường dẫn YAML khác nhau**. Field ở Pod đặt trong `spec`; field ở ServiceAccount là field trực tiếp của tài nguyên SA.

### 3.2. Bảng ưu tiên Pod và ServiceAccount

Giả sử admission ServiceAccount chuẩn được bật và không có webhook can thiệp khác:

| Pod `spec.automount...` | SA `automount...` | Kết quả tự mount mặc định |
|---|---|---|
| `false` | `false` | **Không** |
| `false` | `true` | **Không** — Pod ghi đè |
| `false` | Không khai báo | **Không** |
| `true` | `false` | **Có** — Pod ghi đè |
| `true` | `true` | **Có** |
| `true` | Không khai báo | **Có** |
| Không khai báo | `false` | **Không** — thừa kế SA |
| Không khai báo | `true` | **Có** |
| Không khai báo | Không khai báo | **Có** theo mặc định thông thường |

**Quy tắc:** Khi Pod chỉ định `automountServiceAccountToken`, giá trị của Pod có ưu tiên hơn giá trị trên ServiceAccount. Nếu Pod không chỉ định thì xét ServiceAccount, nếu cả hai không chỉ định thì admission thông thường tự mount.

### 3.3. Vì sao nên đặt cả SA và Pod?

Không phải luôn cần lặp đôi, nhưng với workload không gọi Kubernetes API, cấu hình phòng thủ rõ ràng có thể gồm:

- **ServiceAccount mặc định false**: những Pod mới sử dụng SA mà bỏ quên field Pod sẽ không tự mount.
- **Pod template false**: chính workload thể hiện ý định và không vô tình bật mount khi đổi ServiceAccount.
- **Admission policy**: không cho phép Pod chủ ý override sang true nếu không có ngoại lệ.

Vì Pod field `true` có thể ghi đè SA `false`, chỉ cấu hình SA **chưa đủ** để enforce policy tổ chức. Dùng cả CI/policy admission và review runtime.

### 3.4. Thay ServiceAccount không tự sửa Pod đã chạy

Mutation/defaulting của ServiceAccount thường diễn ra **khi tạo Pod**. Nếu SA được đổi sang `automountServiceAccountToken: false` sau khi Pod đã được tạo, các Pod cũ không tự mất token volume/mount vì field SA đổi.

Quy trình đúng:

1. Sửa ServiceAccount và **Pod template** của workload owner.
2. Validate những manifest hiệu lực và admission mutations.
3. Rollout/recreate Pods mới trong staging rồi kiểm tra mount thực tế.
4. Với production, dùng rollout strategy được duyệt, kiểm tra availability và không xóa Pods hàng loạt.
5. Xử lý old token exposure/risk theo policy và lifecycle của token.

**Không thử xử lý bằng cách sửa trực tiếp `Pod.spec.volumes` của Pod đã chạy:** nhiều field Pod là immutable hoặc chỉ update hạn chế; quản lý thay đổi qua Deployment/StatefulSet/Job template.

### 3.5. Tắt auto-mount không chặn token khai báo thủ công

Một Pod có thể đặt `automountServiceAccountToken: false` mà vẫn **chủ động** khai báo projected token volume:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-identity-client
  namespace: identity-lab
spec:
  serviceAccountName: example-identity
  automountServiceAccountToken: false
  containers:
    - name: client
      image: registry.example.invalid/team/client@sha256:REPLACE_WITH_VALID_DIGEST
      volumeMounts:
        - name: external-identity-token
          mountPath: /var/run/secrets/tokens
          readOnly: true
  volumes:
    - name: external-identity-token
      projected:
        sources:
          - serviceAccountToken:
              path: identity-token
              audience: external-service.example.invalid
              expirationSeconds: 3600
```

Ví dụ **chỉ dùng để giải thích** một projected token có audience cho relying party cụ thể; image/digest giả, không deploy. Đây **không** phải Pod “không có token”: dù auto-mount false, container `client` vẫn có một token theo cấu hình rõ ràng. Phải audit cả `volumes[*].projected.sources[*].serviceAccountToken` và `volumeMounts`, không chỉ field automount.

### 3.6. Tên field và giá trị boolean

- Đúng: `automountServiceAccountToken: false` (boolean YAML).
- Không nên để string `"false"` hoặc `"true"` nếu schema yêu cầu boolean.
- Đúng ở Pod template: `spec.template.spec.automountServiceAccountToken`.
- Với `CronJob`: `spec.jobTemplate.spec.template.spec.automountServiceAccountToken`.
- Với standalone `Pod`: `spec.automountServiceAccountToken`.
- Với `ServiceAccount`: `automountServiceAccountToken` (top-level).

Tránh đặt field ở `metadata.annotations` hoặc `spec.containers[*]` rồi nghĩ Kubernetes đã áp dụng.

## 4. Cấu hình đúng trên các loại Kubernetes workload

### 4.1. Deployment — đường dẫn là Pod template

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: web-frontend
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-frontend
  namespace: identity-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-frontend
  template:
    metadata:
      labels:
        app: web-frontend
    spec:
      serviceAccountName: web-frontend
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: registry.example.invalid/team/web@sha256:REPLACE_WITH_REAL_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
          ports:
            - name: http
              containerPort: 8080
```

Mẫu này **không thể deploy nguyên xi** vì digest là placeholder, image chưa được xác minh và ứng dụng có thể cần các writable paths. Nó minh họa **đúng vị trí field** và một số control bổ sung:

- `automountServiceAccountToken: false` nằm dưới `spec.template.spec`, không phải `Deployment.spec` trực tiếp.
- Pod vẫn có `serviceAccountName: web-frontend` để gắn một identity riêng.
- Non-root, seccomp, read-only rootfs và resource limits bổ sung bảo vệ runtime nhưng **không thay** auto-mount control.
- ServiceAccount được đặt `false` như một baseline rõ ràng; Pod cũng đặt `false` để tránh thay đổi khi đổi ServiceAccount.
- Không có `RoleBinding` nào vì ứng dụng giả định **không cần gọi Kubernetes API**. Tránh tự cấp permissions để “đề phòng”.

### 4.2. StatefulSet — đúng vị trí tương tự Deployment

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: data-worker
  namespace: identity-lab
spec:
  serviceName: data-worker
  replicas: 1
  selector:
    matchLabels:
      app: data-worker
  template:
    metadata:
      labels:
        app: data-worker
    spec:
      serviceAccountName: data-worker
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: registry.example.invalid/team/worker@sha256:REPLACE_WITH_REAL_DIGEST
```

StatefulSet thường dùng PVC để lưu trạng thái, nhưng quyền đọc PVC không đòi **application container** phải có Kubernetes API token. CSI controller/kubelet xử lý storage provision/mount theo identity riêng của platform. Đừng bật auto-mount cho app chỉ vì nó sử dụng PVC.

### 4.3. DaemonSet — kiểm tra lý do chạy trên node

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-metrics
  namespace: identity-lab
spec:
  selector:
    matchLabels:
      app: node-metrics
  template:
    metadata:
      labels:
        app: node-metrics
    spec:
      serviceAccountName: node-metrics
      automountServiceAccountToken: false
      containers:
        - name: agent
          image: registry.example.invalid/team/node-metrics@sha256:REPLACE_WITH_REAL_DIGEST
```

Một DaemonSet chỉ đọc Linux host metrics qua một mechanism được cấp có thể không cần Kubernetes API. Nhưng nhiều node agents dùng client-go để watch Nodes/Pods hoặc gọi TokenReview/SubjectAccessReview. **Không suy từ loại DaemonSet rằng phải bật/tắt token**; kiểm tra dependency thực, RBAC và host mounts. Mẫu trên chỉ thể hiện đường dẫn YAML.

### 4.4. Job — task ngắn hạn không mặc nhiên cần token

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-export
  namespace: identity-lab
spec:
  backoffLimit: 2
  template:
    spec:
      serviceAccountName: report-export
      automountServiceAccountToken: false
      restartPolicy: Never
      containers:
        - name: job
          image: registry.example.invalid/team/report-export@sha256:REPLACE_WITH_REAL_DIGEST
```

Job đọc dữ liệu qua API ứng dụng/database và ghi object storage **không cần** token Kubernetes API, dù có thể cần cloud workload identity theo cơ chế provider. Không tự coi `restartPolicy` hay `backoffLimit` liên quan đến quyền ServiceAccount.

### 4.5. CronJob — Pod template nằm sâu hơn

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: cleanup-report
  namespace: identity-lab
spec:
  schedule: "15 3 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          serviceAccountName: cleanup-report
          automountServiceAccountToken: false
          restartPolicy: OnFailure
          containers:
            - name: job
              image: registry.example.invalid/team/report-cleanup@sha256:REPLACE_WITH_REAL_DIGEST
```

Với CronJob, field chính xác là `spec.jobTemplate.spec.template.spec.automountServiceAccountToken`. Việc tắt token có thể khiến CronJob dùng `kubectl` thất bại; cần phân biệt job chỉ xử lý dữ liệu với job điều khiển Kubernetes resources.

### 4.6. Pod/Job chưa chạy vẫn có thể có sidecar được inject

Admission webhooks, service mesh injector, monitoring agent hoặc security agent có thể thêm containers/volumes vào Pod khi tạo. Do đó:

1. Review source manifest.
2. Review Helm/Kustomize rendered output.
3. Kiểm tra admission policy/mutating webhook liên quan.
4. Kiểm tra **Pod được lưu sau admission** trong namespace lab.
5. Review từng `initContainer`, `container`, sidecar và manually projected token volume.

Nếu Pod template false, default ServiceAccount token injection của Kubernetes thường bị tắt; **webhook khác vẫn có thể chèn credential riêng**. Kiểm tra hành vi thực, đừng khẳng định một field kiểm soát mọi webhook.

### 4.7. ServiceAccount không đồng nghĩa process user

`spec.serviceAccountName` gắn danh tính Kubernetes; `securityContext.runAsUser` chọn Linux UID trong container. Một Pod có `runAsUser: 10001` vẫn có thể auto-mount ServiceAccount token. Ngược lại, Pod auto-mount false vẫn có thể chạy process root. Cả hai control cần review độc lập.

### 4.8. Khi nào cần `imagePullSecrets`?

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: private-app
  namespace: identity-lab
automountServiceAccountToken: false
imagePullSecrets:
  - name: registry-pull-only
```

Pod dùng ServiceAccount này có thể nhận credential dùng **kubelet pull image** qua admission, nhưng không vì vậy mà ứng dụng nhận default ServiceAccount API token mount. Secret `registry-pull-only` phải tồn tại đúng namespace và được quản lý riêng, không commit credential vào YAML. Với cluster có kubelet credential provider/cloud integration, có thể không cần imagePullSecret.

## 5. Cách xác định workload thực sự cần Kubernetes API

### 5.1. Bắt đầu từ code và behavior, không bắt đầu từ tên SA

Tìm trong design/code/dependencies:

- Client libraries: `client-go`, `kubernetes` Python client, Fabric8, official SDKs.
- API calls như list/watch Pods, read ConfigMaps/Secrets, patch Deployment, create Jobs.
- `kubectl` trong entrypoint, script/migration/bootstrap.
- Token path `/var/run/secrets/kubernetes.io/serviceaccount/token`.
- `InClusterConfig()` (Go), `load_incluster_config()` (Python) hoặc SDK tương đương.
- Library tự đọc `KUBERNETES_SERVICE_HOST`/`KUBERNETES_SERVICE_PORT` và token path.
- Sidecar cần TokenReview, admission callbacks, metrics discovery hoặc node discovery.
- Vault Kubernetes auth, cloud identity webhook và các integration dùng projected SA token.

Chỉ “đã import Kubernetes client” chưa chứng minh production path có dùng nó; cần rà soát code path, feature flags và runtime logs. Mặt khác, app không gọi API trực tiếp vẫn có thể có **sidecar** phụ thuộc token.

### 5.2. Decision tree

```mermaid
flowchart TD
  A["Workload chuẩn bị deploy"]
  B{"Có gọi Kubernetes API?"}
  C["Dùng SA riêng + RBAC tối thiểu + token bound/audience phù hợp"]
  D{"Có sidecar/agent/cloud federation dùng token?"}
  E["Kiểm tra integration: cần token nào, mount ở container nào?"]
  F["Tắt auto-mount ở SA và Pod template"]
  G["Audit mounts sau admission + smoke tests"]
  H["Nếu cần, dùng explicit projected token scoped"]
  A --> B
  B -->|"Có"| C --> E
  B -->|"Không"| D
  D -->|"Có/Chưa rõ"| E --> H
  D -->|"Không"| F --> G
  H --> G
```

### 5.3. Khi API access thực sự cần thiết

Thiết kế:

1. Một ServiceAccount riêng cho một controller/job có identity và owner rõ.
2. RBAC chỉ cho resource/verb/namespace/`resourceNames` nếu dùng được.
3. Token projected, bound và có TTL/audience đúng theo cơ chế Kubernetes hiện hành.
4. Không dùng static long-lived SA Secret token nếu không có nhu cầu/exception.
5. Không chia sẻ token cho containers khác trong cùng Pod nếu không cần; review `volumeMounts`.
6. Giám sát API audit: user `system:serviceaccount:<namespace>:<name>`, verb, resource, namespace, result.
7. Test authorization failures trong lab, phân biệt `401 Unauthorized` và `403 Forbidden`.

**Không phải lúc nào cũng cần bật auto-mount** khi API access cần thiết: ứng dụng có thể dùng explicit projected token ở path riêng, nhưng thiết kế đó phải phù hợp client library và admission/provider.

### 5.4. Ví dụ Role và RoleBinding với quyền đọc một ConfigMap

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: identity-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: identity-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: identity-lab
roleRef:
  kind: Role
  name: configmap-reader
  apiGroup: rbac.authorization.k8s.io
```

Đây là identity/authorization mẫu **không tạo token mount**. Nếu một Pod cần thực sự đọc ConfigMap qua Kubernetes API, phải cấp token có scope/audience/TTL phù hợp (ví dụ bằng projected token được cấu hình rõ) và kiểm thử. Role này không cấp `list/watch secrets`, `create pods` hay quyền cluster-level.

### 5.5. Không dùng `cluster-admin` để sửa lỗi 403

`403 Forbidden` thường nghĩa là authentication đã diễn ra nhưng identity không được phép thực hiện thao tác; tăng lên `cluster-admin` có thể tạo escalation path rất lớn nếu token lộ.

Thay vào đó:

- Xác định exact `verb`, `apiGroup`, `resource`, `namespace`, `subresource` và `resourceName`.
- Tạo/giảm Role và RoleBinding tương ứng.
- Dùng `kubectl auth can-i` với impersonation chỉ khi reviewer được cấp quyền; không yêu cầu đọc token.
- Test allow và deny trên namespace lab.
- Đưa policy RBAC vào Git/IaC có review độc lập.

### 5.6. `401` không phải `403`

| Kết quả | Diễn giải thường gặp | Kiểm tra |
|---|---|---|
| `401 Unauthorized` | Không có credential hợp lệ, token expired/audience sai, auth không thành công | Token mount, issuer, client config, API endpoint, identity |
| `403 Forbidden` | Authenticated identity thiếu quyền hoặc authorizer từ chối | Effective RoleBindings, policy, namespace/resource |
| Network timeout/refused | Không tới API endpoint hoặc DNS/TLS/network lỗi | NetworkPolicy, DNS, API server health, TLS trust |
| SDK `in-cluster configuration not found` | Client không tìm token/CA/service host theo dự kiến | App thật có cần API? Nếu có, explicit supported auth path |

Các status codes có thể được proxy/API gateway xử lý khác; dùng audit/request IDs để xác minh nguyên nhân. Không bật auto-mount trở lại chỉ vì có lỗi network chưa được phân tích.

## 6. Identity federation và projected tokens: tránh phá luồng hợp lệ

### 6.1. Kubernetes token không phải cloud access token

Một ServiceAccount token được cấp bởi Kubernetes có thể là **subject token** dùng trong federation để nhận identity khác, chẳng hạn cloud IAM credential hoặc Vault token. Tích hợp có thể:

- Dùng Kubernetes TokenRequest và projected token có `audience` riêng.
- Dùng mutating webhook chèn một projected volume và environment variables chỉ tới token file.
- Dùng node metadata/proxy/credential provider để cung cấp credentials không trực tiếp qua default API token path.
- Dùng service mesh/identity agent có lifecycle riêng.

Không thể giả định mọi tích hợp dùng `/var/run/secrets/kubernetes.io/serviceaccount/token` hay mọi tích hợp vẫn chạy khi tắt auto-mount. Phải đọc **tài liệu provider và version cụ thể**.

### 6.2. AWS, Azure, Google Cloud và hệ thống nội bộ

Những ví dụ cần review (không phải cấu hình có thể copy nguyên):

| Môi trường | Cơ chế liên quan | Điều cần xác minh |
|---|---|---|
| AWS EKS IAM Roles for Service Accounts | Web identity token và AWS SDK exchange | Token projection/injection, audience, trust policy subject, role ARN, SDK token path |
| Azure Workload Identity | Workload identity webhook/federated credential | Pod labels/SA annotations, token audience, env/volume injection, identity binding |
| GKE Workload Identity Federation | GKE metadata server/Kubernetes identity mapping tùy chế độ | Cơ chế cấp credential, KSA/GSA/IAM policies, audience/token dependence |
| Vault Kubernetes auth | Kubernetes JWT authentication | Token path, `audience`, bound SA/namespace, TokenReview/auth config |
| SPIFFE/SPIRE | Workload identity và attested identity | Socket/agent mounts, node/workload attestation, cần hay không cần SA token |

**Cảnh báo:** Một webhook có thể vẫn inject token vào Pod đã đặt `automountServiceAccountToken: false`, hoặc ngược lại việc tắt mount có thể phá một client trông đợi default token. Tắt automount không phải policy cấm mọi projected token; phải review manifests **sau admission** và thực tế SDK sử dụng.

### 6.3. Đúng audience là giới hạn bảo vệ

Token dành cho Kubernetes API không nên được lạm dụng như universal credential cho registry, Vault hoặc cloud services. Nếu relying party hỗ trợ TokenRequest:

- Xin token với audience cụ thể cho relying party.
- Thiết lập TTL phù hợp và bound identity theo support.
- Kiểm tra relying party **xác minh issuer, signature, audience, expiry, subject và trust conditions**.
- Cấu hình mount vào đúng container/path; không tự thêm vào mọi containers.
- Không in token trong CI/debug logs hoặc HTTP headers.

Một audience khai báo riêng không thay RBAC Kubernetes cho calls tới API server. Ranh giới authorization của relying party và của Kubernetes là hai lớp khác nhau.

### 6.4. Token projection thủ công có thể tồn tại khi auto-mount false

Ví dụ ở mục 3.5 chủ động mount token `external-identity-token` vào một container. Điều này hợp lệ khi workload **thực sự** cần identity federation; người review phải phân biệt:

- Default API token auto-mount đã tắt.
- Explicit projected token vẫn tồn tại, có audience/expiry phù hợp.
- Token có mặt trong filesystem của container nhận mount và do đó vẫn chịu rủi ro credential exfiltration.
- RBAC, cloud IAM/trust conditions và network access vẫn phải giới hạn.
- Việc rotate projected token không tự xóa bản sao đã bị lấy khỏi container.

### 6.5. Khi nào không nên đổi ngay `automountServiceAccountToken`?

Trước khi đổi một workload production, xem:

1. Có Kubernetes client hoặc operator reconciliation loop không?
2. Có sidecar cần TokenReview, metadata discovery, service mesh identity hoặc policy agent không?
3. Có cloud federation/webhook đã được triển khai không?
4. Có startup/migration script gọi `kubectl` không?
5. Có CronJob gọi API chỉ vào giờ hiếm hoặc khi failure recovery không?
6. Có healthcheck/metrics agent đọc Kubernetes API không?
7. Có test end-to-end cho cold start, reschedule, HPA rollout và restart không?
8. Nếu dùng token projection thay thế, client có được cấu hình đúng token file path/audience/refresh không?

Nếu chưa rõ, ghi `NEEDS_REVIEW` và kiểm thử staging. Không auto-approve exception vĩnh viễn chỉ vì “application failed once”.

## 7. Phòng thủ nhiều lớp khi tắt automatic mount

### 7.1. RBAC không biến mất khi mount bị tắt

Một SA có ClusterRoleBinding rộng vẫn giữ quyền trên control plane ngay cả khi Pod được đặt `automountServiceAccountToken: false`. Nếu token được cấp qua con đường khác, quyền ấy vẫn nguy hiểm. Vì vậy:

- Audit mọi RoleBinding/ClusterRoleBinding của SA.
- Tránh bind `cluster-admin` vào `default` ServiceAccount.
- Dùng SA riêng cho controller và workload thông thường.
- Không để Pod có thể mượn SA quyền cao chỉ bằng sửa `serviceAccountName` nếu admission/tenant policy cần hạn chế.
- Giảm `get/list/watch secrets`, `create pods`, `pods/exec`, `impersonate` và quyền thay workloads theo nhu cầu thực.

### 7.2. ServiceAccount mặc định `default`

Pod không chỉ định `serviceAccountName` thường dùng `default` ServiceAccount ở namespace. Phương án quản trị:

1. Đặt `automountServiceAccountToken: false` cho `default` ở namespace áp dụng policy (nếu không có workload ngoại lệ cần hành vi mặc định).
2. Vẫn yêu cầu từng workload có SA riêng, mục đích rõ và `automount... false` trong Pod template nếu không gọi API.
3. Dùng admission để chặn Pod override `true` ngoài allowlist.
4. Theo dõi các namespace mới tạo và lifecycle của `default` SA.

Việc patch `default` SA ở production có thể tác động Pod tạo mới; cần inventory dependency và rollout plan, không áp dụng hàng loạt mà không kiểm tra.

### 7.3. NetworkPolicy là bổ sung, không phải thay token

Chính sách network có thể hạn chế đường đi từ Pod tới Kubernetes API endpoint khi CNI triển khai hỗ trợ. Tuy nhiên:

- NetworkPolicy không xóa credential đang mount.
- API server có thể được truy cập qua ClusterIP, IP host, load balancer hoặc đường mạng đặc biệt; cần hiểu CNI, host networking và các ngoại lệ.
- Một số network-policy engines xử lý egress tới node/API/control plane khác nhau.
- Chặn mạng tới API có thể phá webhook callback/identity federation hoặc telemetry tùy workload.

Không thay `automountServiceAccountToken: false` bằng “chặn cổng 443 là đủ”, và không xem NetworkPolicy mặc định deny đã đủ nếu không kiểm tra đường actual reachability.

### 7.4. Pod Security và Linux runtime

`runAsNonRoot`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, `seccompProfile: RuntimeDefault` và `capabilities.drop: ["ALL"]` giúp giảm bề mặt container compromise. Nhưng token được mount ở chế độ read-only vẫn có thể bị đọc bởi process có quyền truy cập file; `readOnlyRootFilesystem` **không** khiến token không đọc được.

Pod Security Admission `restricted` có thể kiểm soát một số đặc quyền runtime; nó **không mặc nhiên đảm bảo automount false**. Cần policy chuyên biệt hoặc tổ chức đảm bảo field này.

### 7.5. Secret management và image pull không giải quyết API token exposure

Không dùng:

- Registry credential để gọi Kubernetes API.
- Database password làm ServiceAccount token.
- ImagePullSecret như “bằng chứng Pod không có SA token”.
- Kubernetes Secret tĩnh chứa legacy API token làm workaround khi disable auto-mount.

Mỗi credential có audience, scope, issuer và consumer riêng. Nếu workload cần Kubernetes API, dùng ServiceAccount identity có RBAC tối thiểu và cơ chế token được hỗ trợ; nếu không cần, tránh cấp credential.

### 7.6. API server audit và token misuse

Khi có audit integration, theo dõi:

- `user.username` dạng `system:serviceaccount:<ns>:<sa>`.
- Verb, resource, subresource, namespace và response status.
- Source IP, user agent, request URI và timestamp (tùy audit policy).
- Token use từ Pod/workload không mong đợi hoặc ngoài lịch.
- RBAC binding changes làm rộng quyền SA.
- Việc tạo projected tokens/TokenRequest bất thường nếu API audit cung cấp.

Audit policy phải tránh log raw Authorization header, token, Secret values hoặc body nhạy cảm; phân quyền SIEM và retention. Không tự khẳng định audit log luôn chứa Pod name khi gọi API: mapping actor→Pod có thể cần correlation với network/telemetry.

## 8. Kiểm tra Kubernetes manifest và Pod thực tế **không đọc token**

### 8.1. Thứ tự kiểm tra được khuyến nghị

1. Xác định namespace, workload controller, Pod template, ServiceAccount và những containers/sidecars.
2. Đọc Pod-level và ServiceAccount-level `automountServiceAccountToken` bằng metadata.
3. Đối chiếu bảng ưu tiên ở mục 3 để biết ý định auto-mount.
4. Xem `volumes` và `volumeMounts` sau admission, không dựa vào một field duy nhất.
5. Tìm projected `serviceAccountToken` volumes được khai báo thủ công hoặc webhook inject.
6. Kiểm tra RBAC/RoleBindings và những identity federation mounts khác.
7. Đối chiếu application smoke tests/API audit sau khi rollout.
8. Lưu evidence **đã lọc**: tên Pod/SA, volume names, mount paths, boolean và ticket; không lưu token value.

### 8.2. Xem trường automount của Pod và ServiceAccount

Chỉ với quyền đọc trong namespace lab được cấp:

```bash
# POD_NAME là Pod đã tồn tại trong namespace identity-lab.
# Chỉ đọc tên service account và trường boolean; không in Secret value.
kubectl get pod POD_NAME -n identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}'

# SA_NAME lấy từ Pod; có thể là default.
kubectl get serviceaccount SA_NAME -n identity-lab \
  -o jsonpath='{.automountServiceAccountToken}{"\n"}'
```

**Giải thích kết quả:**

- `false` trên Pod: Pod yêu cầu không tự mount; vẫn cần kiểm tra volumes thực.
- `true` trên Pod: Pod ghi đè setting của SA nếu SA false.
- **Dòng trống:** Field không được khai báo, **không phải false**. Cần xem SA và default behavior.
- `false` ở SA với Pod field trống: thường không auto-mount nhờ setting của SA.
- Cả hai trống: mặc định phổ biến là tự mount trừ khi có policy khác.

Không kết luận thiếu token chỉ vì JSONPath in ra trống. Không chỉnh SA/Pod production để thử trực tiếp.

### 8.3. Xem tên Pod volumes, không xem token bytes

```bash
# Hiển thị tên và loại projected source. Không đọc filesystem token.
kubectl get pod POD_NAME -n identity-lab \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{range .projected.sources[*]}{.serviceAccountToken.path}{" "}{.serviceAccountToken.audience}{" "}{end}{"\n"}{end}'

# Hiển thị mount name/path của các container thông thường.
kubectl get pod POD_NAME -n identity-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{range .volumeMounts[*]}{.name}{":"}{.mountPath}{" "}{end}{"\n"}{end}'
```

Nếu Pod có init containers/sidecars, phải kiểm tra mounts của `.spec.initContainers` và các loại container áp dụng; ví dụ:

```bash
kubectl get pod POD_NAME -n identity-lab \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{"\t"}{range .volumeMounts[*]}{.name}{":"}{.mountPath}{" "}{end}{"\n"}{end}'
```

Trong Pod thực tế có thể xuất hiện một projected volume như `kube-api-access-xxxxx`; kiểm tra nguồn volume và mount. **Tên volume khác** không chứng minh an toàn, vì webhook có thể mount token theo đường dẫn riêng; `volumeMounts` chỉ ra container nào có quyền thấy volume.

Các lệnh chỉ trả metadata, nhưng metadata vẫn có thể chứa hostname/audience hoặc path nội bộ; chỉ lưu evidence vào nơi được phân quyền. Không dùng lệnh `kubectl exec ... cat /var/run/secrets/kubernetes.io/serviceaccount/token` — đây là cách làm rò credential.

### 8.4. Kiểm tra workload controller/template

Ví dụ với Deployment:

```bash
kubectl get deployment web-frontend -n identity-lab \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}{.spec.template.spec.automountServiceAccountToken}{"\n"}'
```

Với CronJob:

```bash
kubectl get cronjob cleanup-report -n identity-lab \
  -o jsonpath='{.spec.jobTemplate.spec.template.spec.serviceAccountName}{"\n"}{.spec.jobTemplate.spec.template.spec.automountServiceAccountToken}{"\n"}'
```

Chỉ kiểm tra controller template chưa đủ: Pod đã tồn tại có thể sinh từ revision cũ. Đối chiếu ReplicaSet/Pod labels, rollout revision và actual Pod volume/mount metadata.

### 8.5. Kiểm tra RBAC ở đúng identity

Khi reviewer có quyền impersonation trong namespace lab:

```bash
# Chỉ đánh giá authorization; không yêu cầu token value.
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:identity-lab:config-reader \
  -n identity-lab

kubectl auth can-i list secrets \
  --as=system:serviceaccount:identity-lab:config-reader \
  -n identity-lab
```

Lưu ý:

- `--as` dùng impersonation qua API server; user chạy lệnh phải **được phép impersonate** subject đó, không mặc nhiên có.
- `can-i` trả lời quyền tại thời điểm/đối tượng truy vấn, không chứng minh ứng dụng thực đang dùng token đó.
- Các admission/webhook policy có thể bổ sung điều kiện khi tạo/sửa resource; RBAC simulation không thay end-to-end integration tests.
- Kết quả `yes` cho `get configmaps` có thể quá rộng so với Role mẫu nếu dùng `resourceNames`; kiểm tra resource cụ thể trong policy/review.

### 8.6. Không in token để kiểm tra “token đã được tắt”

**Không làm:**

```bash
# SAI — minh họa lệnh không được chạy:
kubectl exec POD_NAME -n identity-lab -- \
  cat /var/run/secrets/kubernetes.io/serviceaccount/token
```

Nếu token tồn tại, lệnh sẽ tiết lộ bearer credential vào terminal/history/recording/CI logs. Chỉ kiểm tra **volume declarations/mount paths** và app behavior. Trong sandbox, có thể dùng cơ chế probe kiểm tra tồn tại file mà không in nội dung nhưng phải xin quyền chạy trong Pod và chỉ khi cần; đối với hầu hết review, metadata của Pod đã đủ cho việc kiểm tra cấu hình.

### 8.7. Server-side dry run và admission mutations

Khi đã có manifest không chứa secrets và cluster sandbox cho phép:

```bash
# Dry-run server: gọi API/admission nhưng không persist object, tùy
# API server/webhook hỗ trợ dry-run. Chỉ dùng manifest dummy.
kubectl apply --dry-run=server -f pod-no-token.lab.yaml -o yaml
```

**Giới hạn:** Server-side dry run có thể bị từ chối nếu admission webhook không hỗ trợ dry-run hoặc có chính sách không phù hợp. Output vẫn có thể tiết lộ metadata và các defaulted fields. Với manifests thực chứa `environment` nhạy cảm, không in nguyên output vào log/ticket. Server dry-run là cơ hội kiểm tra mutation, nhưng **Pod persisted sau admission** mới là evidence cho workload đã thực sự triển khai.

### 8.8. Sau rollout kiểm tra thêm gì?

| Kiểm tra | Bằng chứng | Kết luận có thể |
|---|---|---|
| Pod/SA flags | JSONPath booleans | Ý định auto-mount theo precedence |
| Pod volumes | Tên và projected source type | Có/không có volume SA token như đã review |
| VolumeMounts mọi containers | Mount path/name | Container cụ thể có thể thấy token |
| Sidecar injection | Pod stored spec/admission audit | Credential do webhook đưa vào |
| Application smoke tests | Healthy, no kube-api client regression | Chức năng chính hoạt động |
| RBAC bindings | Roles/RoleBindings/can-i | Authorization scope không bị mở rộng |
| API audit | SA username, verbs, resource | SA có API usage không mong đợi? |

Không kết luận “token không thể tồn tại ở bất cứ đâu” chỉ vì không thấy default mount; một credential khác có thể được cấp qua secret volume, env, hostPath, metadata server hoặc sidecar.

## 9. Lab A — Static YAML review và precedence (không cần cluster)

### 9.1. Mục đích và phạm vi an toàn

Lab A dùng các manifest **giả định**, không chứa token thật, không tạo Pod và không cần cluster. Người học có thể đọc trực tiếp hoặc dùng YAML/schema linter trong môi trường lab. Tất cả `registry.example.invalid`/digest placeholder là **không dùng được cho deployment**, nên **không chạy** các manifests mẫu.

Hãy quyết định có auto-mount default API token hay không theo hai field và sau đó tìm explicit projections.

### 9.2. Bộ fixture ServiceAccounts

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-deny
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-allow
  namespace: identity-lab
automountServiceAccountToken: true
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-unspecified
  namespace: identity-lab
```

### 9.3. Sáu trường hợp cần giải

| Case | Pod automount | ServiceAccount | SA automount | Kết quả dự kiến |
|---|---|---|---|---|
| A | `false` | `sa-allow` | `true` | Không auto-mount |
| B | Không khai báo | `sa-deny` | `false` | Không auto-mount |
| C | `true` | `sa-deny` | `false` | **Có auto-mount** |
| D | Không khai báo | `sa-unspecified` | Không khai báo | Có auto-mount theo default |
| E | `false` | `sa-unspecified` | Không khai báo | Không auto-mount |
| F | Không khai báo | `sa-allow` | `true` | Có auto-mount |

**Giải thích bắt buộc:** Case C cho thấy chỉ set SA `false` không đủ nếu Pod chủ động set `true`. Case D minh họa “không khai báo” không phải false.

### 9.4. Trường hợp G — field false nhưng vẫn có explicit token

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: manual-token
  namespace: identity-lab
spec:
  serviceAccountName: sa-deny
  automountServiceAccountToken: false
  containers:
    - name: federation-client
      image: registry.example.invalid/team/client@sha256:REPLACE_WITH_REAL_DIGEST
      volumeMounts:
        - name: projected-identity
          mountPath: /var/run/secrets/external
          readOnly: true
  volumes:
    - name: projected-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: external-service.example.invalid
              expirationSeconds: 3600
```

Đáp án: **Default automatic mount bị tắt; explicit projected token vẫn được mount** cho container `federation-client`. Nếu mục tiêu chính sách là “container không được có bất kỳ SA token nào”, trường hợp G phải được coi là ngoại lệ hoặc **BLOCK** tùy mục đích công việc và policy.

### 9.5. Trường hợp H — kiểm tra ngữ nghĩa imagePullSecrets

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-private
  namespace: identity-lab
automountServiceAccountToken: false
imagePullSecrets:
  - name: registry-pull-only
```

Đáp án: Kubelet vẫn có thể dùng credential registry theo ServiceAccount/imagePullSecrets để pull image, không cần auto-mount Kubernetes API token vào application container. Không kết luận `imagePullSecrets` đã được an toàn chỉ vì `automount` false; review Secret type, scope/rotation và registry role.

### 9.6. Bài nộp và tiêu chí

Học viên lập bảng cho A–H:

- Auto mount default API token? `YES/NO`.
- Có explicit projected token? `YES/NO`.
- Container nào nhận volume/token?
- RBAC cần gì nếu có API client?
- Quyết định `PASS/NEEDS_REVIEW/BLOCK` theo policy?

Chưa cần dùng `kubectl`. Bài tập đánh giá cách đọc manifest và reasoning, không yêu cầu thao tác với token thực.

## 10. Lab B — Kubernetes sandbox: so sánh hai Pod có và không có auto-mount

### 10.1. Điều kiện và giới hạn

Lab B **tùy chọn**, chỉ thực hiện nếu có namespace `identity-lab` do platform owner cấp, quyền tạo Pod/ServiceAccount trong namespace đó và chính sách cluster cho phép. Nếu không có, dùng các outputs giả định trong mục 10.5 và phân tích theo metadata.

Không dùng namespace production, không đọc raw token, không tạo ClusterRoleBinding hoặc cấp cluster-admin, không sửa SA `default` của namespace dùng chung. Worker soạn bài **không chạy** bất kỳ lệnh Kubernetes nào.

### 10.2. Hai ServiceAccounts

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-no-token
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-default-token
  namespace: identity-lab
automountServiceAccountToken: true
```

Không tạo RoleBindings; cả hai SA không được cấp thêm quyền ở lab. **Lưu ý:** Cluster có thể có ClusterRoleBindings tồn tại sẵn, nên không được mặc nhiên khẳng định effective permissions hoàn toàn bằng không. Kiểm tra nếu chính sách lab yêu cầu.

### 10.3. Hai Pod kiểm tra cấu hình

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-auto-token
  namespace: identity-lab
  labels:
    lab: token-mount
spec:
  serviceAccountName: lab-no-token
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: with-default-token
  namespace: identity-lab
  labels:
    lab: token-mount
spec:
  serviceAccountName: lab-default-token
  # Không khai báo automount tại Pod: thừa kế từ SA (true).
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

Image `pause:3.10` chỉ để test admission/Pod metadata trong sandbox, **không phải image production được pin digest**. Image policy có thể yêu cầu signed/pinned digest hoặc registry mirror; nếu không được phép pull, thay bằng image sandbox đã duyệt. Không đưa token vào image, file `env` hoặc container arguments.

### 10.4. Hai mức thực hành

**Mức 1 — Không tạo bất kỳ Pod nào:** Lưu manifests trong thư mục lab không chứa secrets và chỉ chạy linter/dry-run nếu được phép:

```bash
kubectl apply --dry-run=client -f sa.lab.yaml
kubectl apply --dry-run=client -f pods.lab.yaml
```

Đây là kiểm tra cú pháp phía client; **không** chứng minh đã có mutation của API server hoặc volume thực. Với cluster cho phép server dry-run, có thể so sánh output trong phạm vi lab, nhưng không dùng production logs để lưu manifest có credential.

**Mức 2 — Sandbox được cấp quyền tạo tài nguyên:** Platform owner/học viên theo permission được cấp có thể apply manifests riêng trong namespace lab và xem **chỉ metadata**:

```bash
# Chỉ chạy khi được phép tạo đúng các tài nguyên lab.
kubectl apply -f sa.lab.yaml
kubectl apply -f pods.lab.yaml

# Chỉ đọc fields, không in token.
kubectl get pod no-auto-token -n identity-lab \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\n"}{end}'
kubectl get pod with-default-token -n identity-lab \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\n"}{end}'
```

Với Pod có token mặc định, reviewer thường thấy `kube-api-access-...`; với Pod `no-auto-token` thường không thấy volume đó. Nhưng admission webhooks tùy cluster có thể inject volumes khác, nên cần kiểm tra `projected.sources` và `volumeMounts`, không chỉ tên.

**Giới hạn của test:** Không có `RoleBinding` mới không có nghĩa token không hoạt động để authenticate. Lab này không kiểm tra khai thác API; chỉ kiểm tra identity exposure trong Pod spec.

### 10.5. Expected observations

| Pod | SA setting | Pod setting | Kỳ vọng default token mount |
|---|---|---|---|
| `no-auto-token` | `false` | `false` | Không có default token volume/mount |
| `with-default-token` | `true` | Không khai báo | Có default projected token volume/mount nếu admission chuẩn |

Nếu results khác kỳ vọng, tìm admission webhook, API server version, cấu hình ServiceAccount admission, Pod spec thực và policy. Không tự kết luận cluster “bị hack”.

### 10.6. Dọn tài nguyên trong sandbox

Chỉ sau khi xác minh namespace và resource owner:

- Xóa **đúng tên** hai Pods và hai ServiceAccounts do lab tạo, theo policy của sandbox.
- Không xóa namespace dùng chung hoặc SA `default`.
- Không chạy lệnh xóa toàn namespace, `kubectl delete all --all` hay dùng label selector rộng chưa xác minh.
- Nếu lab dùng shared namespace, việc cleanup phải được operator/học viên có quyền duyệt.

Bài viết không thực thi cleanup. Nếu không được phép thao tác cluster, dừng ở mức 1/static review là đủ.

## 11. Lab C — Mô phỏng policy và bảng ưu tiên bằng Python standard library

### 11.1. Mục tiêu

Không cần Docker, Kubernetes, mạng, token, Secret hay account. Script chỉ sử dụng **danh sách fixture trong bộ nhớ**, không đọc file hay gọi API.

Người học kiểm tra:

- Pod explicit false luôn chặn **automatic** token mount dù SA true.
- Pod explicit true ghi đè SA false.
- Pod unspecified thừa kế setting của SA.
- Pod + SA đều unspecified sử dụng default behavior.
- Explicit projected token vẫn có thể xuất hiện khi automount false.
- SA metadata không có trong inventory phải được đánh dấu **UNKNOWN**, không tự suy PASS.
- ImagePullSecret không đồng nghĩa Kubernetes API token.

### 11.2. Script mô phỏng

Lưu vào `automount_review_lab.py` trong thư mục lab cá nhân. Code không yêu cầu cài thư viện ngoài và không được dùng làm Kubernetes admission policy production:

```python
#!/usr/bin/env python3
"""Kubernetes SA token exposure model (fixtures only; no API/network)."""

# True/False = field được khai báo; None = field không được khai báo.
SERVICE_ACCOUNTS = {
    ("identity-lab", "sa-deny"): False,
    ("identity-lab", "sa-allow"): True,
    ("identity-lab", "sa-unspecified"): None,
    ("identity-lab", "sa-private"): False,  # Has imagePullSecrets in lab.
}

PODS = [
    dict(id="A", ns="identity-lab", sa="sa-allow", pod=False),
    dict(id="B", ns="identity-lab", sa="sa-deny", pod=None),
    dict(id="C", ns="identity-lab", sa="sa-deny", pod=True),
    dict(id="D", ns="identity-lab", sa="sa-unspecified", pod=None),
    dict(id="E", ns="identity-lab", sa="sa-unspecified", pod=False),
    dict(id="F", ns="identity-lab", sa="sa-allow", pod=None),
    dict(id="G", ns="identity-lab", sa="sa-deny",
         pod=False, projected=True),
    dict(id="H", ns="identity-lab", sa="sa-private",
         pod=None, image_pull_secret=True),
    dict(id="I", ns="identity-lab", sa="sa-not-in-inventory", pod=None),
]

def decide(pod):
    """Return default token mount policy & explicit token review status."""
    # Reviewer không đoán khi inventory thiếu thông tin.
    key = (pod["ns"], pod["sa"])
    if pod["pod"] is None and key not in SERVICE_ACCOUNTS:
        return "UNKNOWN_SA"

    pod_setting = pod["pod"]
    sa_setting = SERVICE_ACCOUNTS.get(key)

    if pod_setting is not None:
        default_mount = pod_setting
    elif sa_setting is not None:
        default_mount = sa_setting
    else:
        default_mount = True  # Admission default phổ biến.

    if pod.get("projected"):
        # False không xóa volume token khai báo thủ công.
        return "EXPLICIT_TOKEN_REVIEW" if not default_mount else "DEFAULT_AND_EXPLICIT"

    return "AUTO_ON" if default_mount else "AUTO_OFF"

results = {pod["id"]: decide(pod) for pod in PODS}
for case, decision in results.items():
    print(case, decision)

assert results == {
    "A": "AUTO_OFF",
    "B": "AUTO_OFF",
    "C": "AUTO_ON",
    "D": "AUTO_ON",
    "E": "AUTO_OFF",
    "F": "AUTO_ON",
    "G": "EXPLICIT_TOKEN_REVIEW",
    "H": "AUTO_OFF",
    "I": "UNKNOWN_SA",
}

assert sum(value == "AUTO_ON" for value in results.values()) == 3
assert sum(value == "AUTO_OFF" for value in results.values()) == 4
print("LAB PASS")
```

### 11.3. Expected output

```text
A AUTO_OFF
B AUTO_OFF
C AUTO_ON
D AUTO_ON
E AUTO_OFF
F AUTO_ON
G EXPLICIT_TOKEN_REVIEW
H AUTO_OFF
I UNKNOWN_SA
LAB PASS
```

Script phân loại trạng thái cơ bản; **không chứng minh actual Pod admission**, không đọc projected volumes, không kiểm tra RBAC/IAM hoặc provider-specific injection. Một CI checker thực cần kiểm tra cấu trúc manifests và rendered/admitted Pods, không chỉ bảng precedence.

### 11.4. Negative tests để hiểu precedence

Trong bản sao script:

1. Đổi case C `pod=True` thành `pod=False` → kết quả phải chuyển từ AUTO_ON sang AUTO_OFF, bất kể SA false.
2. Đổi case B từ SA deny sang SA allow → AUTO_ON nếu Pod không khai báo.
3. Bỏ `projected=True` ở G → AUTO_OFF, nhưng nhớ rằng bài fixture không còn volume explicit.
4. Đổi case H thành Pod explicit true → AUTO_ON; imagePullSecrets không quyết định điều này.
5. Gán case I Pod explicit false → kết quả AUTO_OFF dù không biết SA setting, nhưng **inventory SA vẫn thiếu**, phải có finding quản trị độc lập.

Nếu sửa fixture, cập nhật expected assertions tương ứng. Không chỉ xóa assert để nhận LAB PASS.

### 11.5. Nâng cấp tư duy từ metadata sang policy

Một policy production muốn bảo đảm “workload không cần API token” phải xem:

- Exact Pod-level field sau Helm/Kustomize/overrides.
- SA reference/namespace và SA-level field.
- Defaulting của ServiceAccount admission.
- Projected token volumes có explicit audience.
- Mounts của app, init/sidecar và webhook-injected containers.
- RBAC và identity federation permissions.
- Exception approved scope/owner/expiry.

Đối với một Pod sau admission, có thể thêm token volume/mount bằng cơ chế khác; mô hình bảng ưu tiên không tự bắt được.

## 12. Policy-as-code và CI/CD: enforce mà không phá workload hợp lệ

### 12.1. Định nghĩa policy mục tiêu

Chính sách không nên chỉ nói “mọi Pod đều false” nếu tổ chức có controllers cần Kubernetes API. Cần phân nhóm workload:

**Nhóm 1 — Không cần Kubernetes API:** Pod template `automountServiceAccountToken: false` là yêu cầu; SA cũng nên false; không có explicit SA token volume nếu không có ngoại lệ.

**Nhóm 2 — Cần Kubernetes API:** Dùng SA riêng, RBAC tối thiểu, token bound/short-lived/audience phù hợp và audit. Có thể dùng default auto-mount hoặc explicit projected token theo kiến trúc đã phê duyệt.

**Nhóm 3 — Cần federation tới cloud/Vault:** Mặc định false cho token API nếu integration hỗ trợ; cấp đúng projected token/metadata credential, audience và permission được review. Không xem cloud credential là “không cần kiểm soát” chỉ vì không có token Kubernetes mặc định.

**Nhóm 4 — Chưa xác định:** `NEEDS_REVIEW`; không tự đánh dấu false positive hoặc approve vĩnh viễn.

### 12.2. Các mức gate

```mermaid
flowchart TD
  SOURCE["Git: YAML / Helm / Kustomize"]
  RENDER["Render manifests / allowed values"]
  STATIC["Static check: SA + Pod fields + explicit projections"]
  RBAC["RBAC/Identity permission review"]
  ADMIT["Admission policy + controlled mutations"]
  STAGE["Staging Pod mounts + app smoke test"]
  AUDIT["Post-rollout API audit and drift detection"]
  SOURCE --> RENDER --> STATIC --> RBAC --> ADMIT --> STAGE --> AUDIT
```

1. **Source lint:** Bắt thiếu/sai field trong YAML/Kustomize/Helm trước merge.
2. **Rendered manifest check:** Xem Pod template thật sau Helm values/overlays.
3. **Identity check:** Mapping SA, RoleBindings, projected token và annotations của federation.
4. **Admission enforcement:** Dùng ValidatingAdmissionPolicy/Kyverno/Gatekeeper hoặc platform policy tùy version/cài đặt, kiểm tra đúng ranh giới.
5. **Runtime verification:** Kiểm tra actual Pod mount sau mutation/cold start ở staging.
6. **Audit:** Kiểm tra SA/API usage và permission drift sau triển khai.

Không in token hoặc dump toàn bộ Secret object để có “security evidence”.

### 12.3. Pseudopolicy không phụ thuộc vendor

```yaml
# PSEUDOPOLICY: không phải resource Kubernetes có thể apply trực tiếp.
policy_id: K8S-SA-AUTOMOUNT-001
target: "Pods for workloads classified as no-kubernetes-api"
required:
  pod_template_spec:
    automountServiceAccountToken: false
  service_account:
    purpose_and_owner: documented
    automountServiceAccountToken: false
  projected_token_volumes: "none unless approved exception"
  rbac: "no unused API permissions"
exceptions:
  require:
    - owner
    - api_use_case
    - namespace_and_service_account
    - minimal_rbac
    - audience_and_token_lifecycle
    - expiry_date
    - approver
verification:
  - "inspect admitted Pod volume and mounts"
  - "smoke-test workload"
  - "check API audit and identity drift"
```

Đặt `automount... false` trong source giúp review và tránh phụ thuộc policy của SA ở namespace khác, nhưng policy phải xem cả projected token volumes và sidecar injection nếu mục tiêu là “no tokens”.

### 12.4. Hai chính sách có thể khác nhau hợp lý

| Policy | Điều kiện PASS | Tradeoff |
|---|---|---|
| **Strict explicit false** | Mọi workload trong lớp “no API” ghi `false` ngay trong Pod template | Dễ đọc/scan; có thể yêu cầu sửa nhiều manifest |
| **Effective default false** | Pod bỏ trống nhưng SA false; không có token mount thực | Linh hoạt nhưng phụ thuộc SA và admission; phải resolve cross-resource |

Với workload rủi ro cao, ưu tiên strict explicit false cộng admission guard; với legacy workloads, có thể rollout theo từng namespace và giảm false positives bằng cách đọc SA inventory. Dù theo policy nào, **Pod explicit true overrides SA false** vẫn phải được phát hiện.

### 12.5. Helm chart và values

Trong chart có thể dùng convention:

```yaml
# values.yaml — ví dụ non-secret, phụ thuộc cách chart viết.
serviceAccount:
  create: true
  name: "web-frontend"
  automountServiceAccountToken: false
pod:
  automountServiceAccountToken: false
```

Các keys trong `values.yaml` **không phải Kubernetes schema**. Helm chart phải thực sự render chúng vào:

- ServiceAccount top-level `automountServiceAccountToken`.
- `Deployment.spec.template.spec.automountServiceAccountToken` (hoặc đúng workload kind).

Nếu chart bỏ qua value, setting không có hiệu lực. Luôn xem rendered manifest bằng Helm CLI hoặc CI render tool; không suy từ value name.

### 12.6. Kustomize overlays

Overlays có thể sửa serviceAccountName hoặc Pod template field. Reviewer cần so sánh:

- Base vs dev/staging/prod overlays.
- Object name/namespace sau transformers.
- Patch selector đúng resource không.
- Field ở đúng nesting của Pod template.
- Admission/sidecar injection có thêm projected token sau render không.

Một base Pod template false nhưng prod overlay đặt true là **drift/risk**, không được bỏ qua vì base an toàn.

### 12.7. ValidatingAdmissionPolicy, Kyverno, Gatekeeper

Các cơ chế admission có thể enforce yêu cầu ở mức cluster/namespace khi được triển khai đúng version. Cần:

- Kiểm tra Pod kinds thực mà admission quan sát, bao gồm Pods do controllers tạo.
- Đọc **Pod cuối cùng sau mutation** khi chính sách cần kiểm soát volumes/mounts.
- Scope theo namespaces/labels/SA và exception allowlist được quản trị.
- Có `audit/warn` trước `enforce` trong giai đoạn migration, khi sản phẩm hỗ trợ.
- Không tin annotation do tenant tự ghi là exception trừ khi có enforcement/approval của security platform.
- Đảm bảo policy engine và webhook có tính sẵn sàng phù hợp; fail-open/fail-closed phải được quyết định có ý thức.

Ví dụ một rule chỉ kiểm tra `Pod.spec.automountServiceAccountToken == false` có thể **không phát hiện** projected token volume explicit. Ngược lại, rule “không có volume tên kube-api-access” có thể bị vượt qua bằng token mount tên khác. Policy phải kiểm tra cấu trúc projected sources và đối tượng thực tế.

### 12.8. Kiểm tra RBAC theo lifecycle

Tắt auto-mount không nên được dùng làm cớ giữ RoleBindings dư thừa mãi mãi. CI/policy nên phát hiện:

- ServiceAccount đã decommission nhưng vẫn có ClusterRoleBinding.
- App chuyển sang không gọi API nhưng vẫn giữ `list/watch secrets`.
- SA `default` được bind quyền rộng trong namespace không cần.
- TokenRequest permissions hoặc identity federation trust condition rộng hơn nhu cầu.
- Privileged debug/ephemeral container được phép đọc các mounts khác ngoài phạm vi.

RBAC review cần hiểu authorizers/provider implementation. Các quyền gián tiếp như tạo Pod/Job chạy bằng SA khác có thể tạo escalation path nếu admission không kiểm soát identity usage.

### 12.9. Policy exception có hạn

Một exception hợp lệ phải ghi:

| Trường | Ví dụ |
|---|---|
| Workload/namespace | `operator-a / platform-ops` |
| ServiceAccount | `operator-a-controller` |
| Lý do | Watch specific CRDs và reconcile Deployments |
| Token mechanism | Bound projected token, audience cho API server |
| RBAC | Namespaced get/list/watch cho resources được chỉ định |
| Owner | Platform operators |
| Approver | Security/platform reviewer |
| Evidence | Integration tests, API audit, Pod volume review |
| Expiry/review | Ngày review lại sau version upgrade hoặc thay tính năng |

Không chấp nhận “operator cần hết quyền” hoặc “đã dùng từ lâu” làm lý do độc lập. Quyền và token exposure phải liên kết tới hành vi thực.

### 12.10. Negative tests CI

Trong CI fixture không chứa secrets:

1. Base Deployment template false → pass class no-API.
2. Production overlay đặt true → fail.
3. ServiceAccount false, Pod true → fail (Pod override).
4. Pod false nhưng explicit projected SA token không có exception → fail.
5. Chart có value false nhưng template bỏ quên field → fail strict mode.
6. CronJob đặt field ở `spec.template.spec` sai vị trí → schema validation fail.
7. Operator đúng allowlist có minimal RBAC và token audience → review/pass có điều kiện.
8. Pod không auto-mount nhưng webhook inject cloud token → review provider identity path, không đánh dấu “credential-free”.
9. SA unknown/missing ở inventory → NEEDS_REVIEW, không tự PASS.
10. ImagePullSecrets tồn tại mà automount false → không tự coi đó là vi phạm (hai cơ chế khác nhau).

## 13. Troubleshooting sau khi tắt auto-mount

### 13.1. Ma trận lỗi và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra an toàn |
|---|---|---|
| `in-cluster configuration not found` | SDK tìm default token path không tồn tại | App có thực cần API? Kiểm tra code path, Pod volumes và client config |
| `401 Unauthorized` từ Kubernetes API | Thiếu/expired/wrong audience token | Xem cấu hình client/identity và audit, **không in token** |
| `403 Forbidden` từ Kubernetes API | Authenticated nhưng RBAC thiếu quyền | Review Role/RoleBindings và namespace/verb/resource |
| `kubectl` trong Job không hoạt động | Job từng dùng token mặc định | Thêm SA API client riêng, token mechanism và RBAC tối thiểu |
| Web server chạy bình thường nhưng metrics sidecar lỗi | Sidecar tự gọi Kubernetes API | Review sidecar dependency, token path riêng và quyền |
| Vault Kubernetes auth thất bại | Vault cần token/projected audience phù hợp | Kiểm tra Vault auth config, TokenReview, projected token/mount |
| AWS IRSA/Azure workload identity không lấy credential | Token projection/webhook env/volume không đúng | Kiểm tra provider-specific injection, audience, trust subject |
| GKE application vẫn lấy cloud credential khi automount false | Dùng metadata server hoặc integration khác | Kiểm tra actual identity path; không kết luận không có cloud rights |
| App không pull image private | imagePullSecrets/registry auth lỗi | Kiểm tra SA imagePullSecrets, node identity, kubelet events; không bật API token vội |
| Controller tiếp tục có permission khi token mount tắt | RBAC bindings vẫn tồn tại | Audit bindings; tắt mount không revoke RBAC |
| Có `kube-api-access-...` dù SA false | Pod explicit true hoặc admission/webhook behavior | Xem Pod field, actual volume/projected sources và all containers |
| Không thấy `kube-api-access` nhưng vẫn có token | Manual projected token hoặc custom secret/sidecar mount | Kiểm tra tất cả volumes/volumeMounts, audience và source |
| SA false mà Pod mới vẫn auto-mount | Pod true override SA false | Sửa Pod template, policy enforce, rollout |
| Pod cũ vẫn có token sau sửa ServiceAccount | Token volume của Pod cũ không tự biến mất | Sửa template và tạo Pods mới theo rollout |
| CI PASS nhưng production Pod có token | Helm/Kustomize overlay, webhook hoặc config drift | Render đúng values/profiles và inspect admitted Pod |
| `kubectl auth can-i --as` bị Forbidden | Reviewer không có quyền impersonation | Xin authorized read-only review từ platform, không lấy token làm workaround |
| Pod không start sau security change | Image/user/seccomp/volume/resource issues | Debug riêng; không mặc nhiên do auto-mount |
| Audit có `system:serviceaccount:ns:name` sau tắt mount | SA vẫn có API activity qua token khác/Pod cũ | Correlate Pod revisions, projection, events, source IP |
| Đổi từ `default` SA sang custom SA làm lỗi registry pull | Custom SA thiếu imagePullSecrets | Tách image pull credential khỏi Kubernetes API token |
| Policy engine block controller hợp lệ | Exception classification chưa đầy đủ | Bổ sung allowlist hẹp có owner, RBAC và expiry |
| Token bị lộ từ CI logs | Logging/exec/debug đọc token value | Revoke/rotate theo mechanism, điều tra access và remediations |

### 13.2. Quy trình phân biệt loại lỗi

```mermaid
flowchart TD
  A["Workload lỗi sau change"]
  B{"Có thật sự gọi Kubernetes API?"}
  C["Kiểm tra app/local runtime/network như bình thường"]
  D{"Credential/token có sẵn đúng mechanism?"}
  E["Nếu không cần API: sửa app/library dependency"]
  F["Nếu cần: SA + projected token/audience/client config"]
  G{"API authentication thành công?"}
  H["Kiểm tra issuer, expiry, audience, trust"]
  I{"API authorization đủ quyền?"}
  J["Sửa RBAC tối thiểu, không dùng cluster-admin"]
  K["Kiểm tra sidecars, webhooks, federation, audit"]
  A --> B
  B -->|"Không"| C
  B -->|"Có"| D
  D -->|"Không"| F --> G
  D -->|"Có"| G
  G -->|"Không"| H --> K
  G -->|"Có"| I
  I -->|"Không"| J --> K
  I -->|"Có"| K
  C --> E
```

Không cho rằng HTTP 401 luôn chỉ là thiếu token: issuer/audience/expiry/TLS/proxy có thể gây lỗi. Không cho rằng 403 cần cluster-admin: RoleBinding sai namespace hoặc thiếu một verb cụ thể có thể là nguyên nhân.

### 13.3. Lệnh quan sát an toàn

```bash
# Đọc metadata cơ bản, không dump Secret/token.
kubectl get pod POD_NAME -n identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{" | "}{.spec.automountServiceAccountToken}{"\n"}'

kubectl get serviceaccount SA_NAME -n identity-lab \
  -o jsonpath='{.automountServiceAccountToken}{"\n"}'

# Xem Pod event/status cho vấn đề image pull hoặc scheduling.
kubectl describe pod POD_NAME -n identity-lab
```

`kubectl describe pod` có thể hiển thị environment variable **giá trị literal** và metadata nội bộ tùy workload/cluster, nên chỉ chạy trong môi trường được cấp quyền và **không chia sẻ toàn bộ output** vào ticket/public chat. Để review bảo mật token mount, ưu tiên JSONPath chỉ field được phép thay vì dumps dài.

### 13.4. Phân biệt các nguyên nhân ẩn

- App dùng `KUBERNETES_SERVICE_HOST` như dấu hiệu đang trong cluster, rồi cố đọc token dù tính năng Kubernetes API client đã tắt.
- Một thư viện dùng Kubernetes API chỉ ở error path/leader election, nên smoke test cơ bản chưa phát hiện.
- Init container chạy lệnh `kubectl get configmap` trước khi main container start.
- Sidecar injection thêm token sau khi source manifest đã được scan.
- Token được mount nhưng client đọc sai `KUBERNETES_SERVICE_ACCOUNT_TOKEN_FILE` (tên biến phụ thuộc SDK/integration, không có tên chuẩn chung).
- ServiceAccount đổi dẫn đến khác `imagePullSecrets` hoặc cloud trust mapping, ngoài phần token auto-mount.
- Token projection được mount vào container chính nhưng không vào sidecar cần dùng, hoặc ngược lại.
- Pod cũ được tạo trước khi thay template; lẫn lộn revisions trong rollout.

### 13.5. Sửa đúng nguyên nhân, không tạo credential mới vô hạn

Khi workload thực sự cần Kubernetes API:

1. Khai báo use case và API operations cụ thể.
2. Chọn ServiceAccount riêng, kiểm tra RBAC/RoleBindings.
3. Chọn auto-mount với justification hoặc explicit projected token đúng audience/path.
4. Kiểm tra token rotation/refresh theo SDK/provider; không nhúng token cố định vào code.
5. Scope mount tới container cần, không cấp cho worker khác trong cùng Pod nếu không cần.
6. Test read/write allow/deny trong staging và theo dõi API audit.

Nếu workload không cần Kubernetes API, điều tra và xóa dependency/client path đang cố đọc token; đừng bật tự mount chỉ để tránh startup error.

## 14. Quy trình rollout an toàn cho một ứng dụng production

### 14.1. Tại sao rollout cần kế hoạch?

Đối với web server không dùng Kubernetes API, tắt token thường không ảnh hưởng chức năng. Nhưng production ứng dụng có thể có:

- Sidecar được inject và phụ thuộc token.
- Metrics collector/Kubernetes client chỉ chạy vào đêm.
- Cloud identity federation hoặc Vault integration.
- Recovery jobs dùng `kubectl` vào lúc lỗi.
- Helm chart/overlay thay field ngoài ý muốn.

Do đó, một thay đổi bảo mật nhỏ vẫn cần review service dependencies và hiệu quả thực tế.

### 14.2. Trình tự 9 bước

1. **Inventory:** Liệt kê Deployment/StatefulSet/DaemonSet/Job/CronJob và Pod/SA trong namespace.
2. **Classify:** Xác định code paths, sidecars, identity federation và các API operations thực sự cần.
3. **Baseline:** Ghi Pod template, effective SA, auto-mount flags, projected sources, mounts và RBAC, không lấy token.
4. **Design:** Với no-API workloads, chọn Pod template false, SA false nếu phù hợp; giảm RBAC dư thừa.
5. **Render:** Helm/Kustomize render đúng production values, review overlays và policy exceptions.
6. **Validate:** YAML/schema, policy-as-code, preview changes và server dry-run trong môi trường được cấp.
7. **Staging:** Tạo Pods mới, inspect actual projected volumes/mounts, smoke test chức năng, cold-start, error-path và sidecars.
8. **Rollout:** Theo chiến lược ứng dụng, theo dõi availability/errors và có rollback được duyệt.
9. **Post-check:** Verify Pod revision mới, API audit, RBAC, identity federation và drift; ghi evidence.

### 14.3. Canary và false positives

Nếu policy yêu cầu no-API, **không** bật token lại sau một cảnh báo “could not load in-cluster config” mà không xác định ảnh hưởng thực. Có thể một optional library log warning vì Kubernetes client bị vô hiệu hóa một cách có chủ đích. Ngược lại, nếu workload dùng client-go để renew Lease cho leader election, tắt token có thể gây lỗi chỉ khi leader failover. Cần test cả **happy path và failure/recovery path**.

### 14.4. Rollback có thể làm token xuất hiện trở lại

Khi rollback về Pod template cũ, auto-mount có thể được bật lại và Pod mới được cấp projected API token. Nếu rollback là cần thiết để khôi phục dịch vụ:

- Có incident/change approver.
- Tạm giới hạn RBAC, NetworkPolicy, workload exposure theo khả năng.
- Kiểm tra token mounts và audit khi rollback.
- Ghi rõ remediation owner/expiry để không duy trì cấu hình không cần token mãi mãi.

Rollback không phải hành động “không đổi security posture”; phải theo dõi cả chức năng và quyền.

### 14.5. Existing Pods và rollout semantics

- Deployment template update có thể tạo ReplicaSet/Pods mới theo chiến lược.
- StatefulSet update có semantics riêng theo update strategy và Pod ordinal.
- DaemonSet rollout phụ thuộc node availability và taints/tolerations.
- CronJob template thay đổi thường ảnh hưởng Jobs **tạo mới**, không viết lại Pods đang chạy.
- Một Pod độc lập không có controller có thể cần được recreate theo quy trình riêng.

Không tự `kubectl delete pod --all` hoặc `kubectl rollout restart` production hàng loạt chỉ để bảo đảm một boolean; dùng change-approved commands, biết owner/namespace và rollback plan.

### 14.6. Post-deployment compliance record

```yaml
# DOCUMENTATION RECORD — không phải Kubernetes resource.
change_id: IDENTITY-LAB-CHG-001
namespace: identity-lab
workload: web-frontend
workload_class: no-kubernetes-api
service_account: web-frontend
pod_template_automount: false
service_account_automount: false
default_api_token_mount_detected: false
explicit_projected_tokens_detected: false
extra_sidecars_reviewed: true
rbac_review: "no-kubernetes-api-permissions-needed"
staging_smoke_test: pass
admission_policy_review: pass
audit_baseline_link: "redacted-reference"
review_owner: platform-security
review_date: "2026-12-14"
```

Các fields chỉ minh họa cấu trúc evidence, không phải kết quả thực trên cluster. Không dùng ID/token thật hoặc toàn bộ Pod spec có sensitive env values trong báo cáo.

## 15. Phát hiện và ứng phó khi ServiceAccount token bị lộ

### 15.1. Các đường lộ credential phổ biến

- Web application bị RCE đọc default mount `/var/run/secrets/kubernetes.io/serviceaccount/token`.
- CI script vô tình chạy `kubectl exec ... cat token` và ghi ra logs.
- Debug/ephemeral container có quyền truy cập shared volumes/namespace và lấy token theo setup.
- Operator/sidecar được cấp token rộng nhưng thiếu hardening.
- Token bị copy sang env, ConfigMap, Docker image, build artifact hoặc volume không được bảo vệ.
- Legacy ServiceAccount token Secret còn tồn tại thời gian dài và bị xuất ra backup.
- App phản hồi file path traversal đọc token rồi trả qua HTTP.
- Workload identity federation token bị exfiltrate và đổi lấy cloud credential.

### 15.2. Containment không chỉ là xóa file token

Nếu token bị lộ:

1. **Xác định identity:** Namespace, SA, Pod/bound object (nếu xác định được), audience, thời điểm và các resource permissions.
2. **Phạm vi ảnh hưởng:** SA được bind Roles/ClusterRoles nào, cloud federation trust nào, có token khác được phát hành không?
3. **Contain:** Cô lập Pod/runner bị compromise, giảm/revoke quyền SA và identity federation trust theo incident plan.
4. **Xác minh token lifecycle:** Token bound/projected có expiry; các bản legacy có cơ chế revoke/invalidate khác. Không giả định mọi token bị revoke ngay chỉ vì xóa một Pod.
5. **Điều tra API audit:** Kiểm tra verbs/resources, namespaces, source IP/user agent, TokenRequest và authentication failure patterns.
6. **Kiểm tra dữ liệu:** Secrets/configs được đọc, Pods/Jobs được tạo, workloads hoặc cloud resources bị thay đổi.
7. **Khắc phục:** Vá vulnerability/secret-leak path; tắt auto-mount nơi không cần, giảm RBAC, cấm token lâu dài dư thừa.
8. **Kiểm tra sau:** Pod mới không có default token mount (khi không cần), cloud IAM/cluster rights đúng scope, alerts hoạt động.
9. **Lưu evidence:** Không lưu token value; dùng redacted identity/audit references và incident timeline.

### 15.3. Không đồng nhất “disable ServiceAccount” với revoke token

Kubernetes ServiceAccount không phải user account với một nút “disable” chung cho mọi phiên bản/integration. Kỹ thuật containment có thể gồm giảm RoleBindings, xóa/đổi identity có kiểm soát, xóa bound Pods/objects, chờ token expiry, can thiệp issuer key/policy hoặc revocation backend theo khả năng hệ thống. Hiệu lực và tác động phụ **phụ thuộc token type/issuer/version**.

Không tự xóa ServiceAccount đang dùng bởi nhiều workloads hoặc rotate signing key cluster chỉ để thử incident response. Xác định mọi consumers và chọn phương án có phê duyệt/rollback.

### 15.4. Token ngắn hạn giúp giảm gì?

Bound projected token có expiration và binding giúp giảm thời gian một bản sao bị đánh cắp còn được chấp nhận, tùy cơ chế token validation và status của bound object. Nhưng attacker có thể lạm dụng token **ngay khi còn hợp lệ**, hoặc chiếm một workload vẫn có thể xin token mới. Vì vậy phải giảm quyền SA, chặn API access không cần và chữa nguyên nhân compromise.

### 15.5. Incident drill không dùng token thật

Trong tabletop:

```text
Alert:
  Unexpected API requests using system:serviceaccount:app-team:web-app
Known intent:
  Web app should not call Kubernetes API
Evidence:
  Pod revision R1 had auto-mounted token
  New revision R2 has automount false
Questions:
  Which Pods are still R1?
  Any explicit token projection via webhook?
  What RoleBindings/ClusterRoleBindings exist?
  Which API verbs/resources were accessed?
  Was cloud workload identity also available?
  Are secrets/data changes observed?
  What containment can be done without breaking production?
```

Yêu cầu output: incident timeline, identity access graph, containment decision, remediation and tests. Không cần tạo token, gọi API vượt quyền, sửa RoleBindings thật hoặc truy cập cluster production.

### 15.6. Lưu chứng cứ an toàn

| Có thể lưu | Không được lưu |
|---|---|
| Namespace/SA/Pod identifiers | Raw bearer token/JWT |
| Pod automount flags | Nội dung file `token` |
| Volume source types và mount paths | Full Secret objects/data |
| Role/RoleBinding metadata | Auth headers hoặc kubeconfig chứa credentials |
| API audit event IDs/time/status | Debug log có plaintext cloud credential |
| Policy decision/exception ID | Full projected token file contents |

Nếu token đã xuất hiện trong log, chỉ redaction không thay server-side incident handling. Giữ forensic data qua kênh an toàn, xử lý credentials theo type/lifecycle và thông báo theo policy.

## 16. Mười bốn tình huống thực tế và cách phân tích

### Tình huống A — RCE trong web server không dùng Kubernetes API

Một Pod frontend được deploy bằng ServiceAccount `default` với automatic token mount. Web framework có vulnerability cho phép attacker chạy code trong container.

**Nguy cơ:** Attacker có thể đọc default SA token và thử gọi Kubernetes API trong giới hạn RBAC/token lifetime, dù web server không có lý do nghiệp vụ để dùng API.

**Thiết kế tốt hơn:** Chọn SA `web-frontend` riêng, `automountServiceAccountToken: false` ở SA và Pod template, không cấp RoleBinding không cần, thêm runtime hardening và kiểm tra API audit. Nếu đã compromise, containment/incident response vẫn cần; đổi manifest không thu hồi token từng lộ.

### Tình huống B — ServiceAccount false nhưng Pod true

Platform đặt `automountServiceAccountToken: false` trên `default` ServiceAccount. Một Helm chart render Pod template:

```yaml
spec:
  serviceAccountName: default
  automountServiceAccountToken: true
```

**Kết quả:** Pod explicit true ghi đè SA false. Nếu không có validating policy, Pod vẫn có thể auto-mount.

**Sửa:** Chỉnh chart/template, policy gate chặn true cho no-API workloads, kiểm tra actual Pod mounts trong staging. Không nói “namespace an toàn vì default SA đã false”.

### Tình huống C — Sửa SA nhưng Pods cũ vẫn có token

Team cập nhật ServiceAccount `web` sang false, nhưng các Pods của Deployment đã chạy trước đó vẫn có projected volume `kube-api-access-...`.

**Giải thích:** Admission mutation xảy ra lúc Pod được tạo; thay SA không tự xóa mount của Pod đang tồn tại. Token có binding/lifecycle riêng.

**Sửa:** Cập nhật Pod template, rollout có kiểm soát, inspect Pods mới và cũ theo revision; không xóa Pods production hàng loạt.

### Tình huống D — Sidecar gọi Kubernetes API bị lỗi sau hardening

Ứng dụng chính là HTTP server không dùng API, nhưng sidecar đọc ConfigMaps để reload config. Sau khi tắt auto-mount, sidecar không còn default token.

**Vấn đề:** Phân loại theo main container nhưng bỏ sót sidecar.

**Sửa:** Cân nhắc thay sidecar bằng ConfigMap volume/watch được platform hỗ trợ hoặc cấp một projected token/SA riêng theo kiến trúc. Lưu ý **các containers trong cùng Pod chia sẻ ServiceAccount identity** nếu dùng SA token; nếu yêu cầu isolation khác nhau, cân nhắc tách workloads/Pods. Review RBAC tối thiểu cho sidecar.

### Tình huống E — Private image pull bị lỗi, team định bật token

Pod có `automountServiceAccountToken: false` và image từ private registry bị `ImagePullBackOff`. Team nghĩ kubelet cần default SA API token để pull.

**Phân tích:** Image pull authentication dùng `imagePullSecrets` hoặc credential provider/node identity, không đơn giản là application API token file.

**Sửa:** Kiểm tra image reference, registry hostname, permissions, Secret namespace/type, ServiceAccount imagePullSecrets và node integration. Giữ automount false nếu app không cần API.

### Tình huống F — CronJob thỉnh thoảng chạy kubectl

Job thường chỉ xử lý reports; mỗi cuối tháng lại chạy `kubectl annotate deployment` để trigger downstream. Sau khi tắt auto-mount, phần cuối tháng lỗi nhưng daily smoke test vẫn pass.

**Phân tích:** Có API dependency không thường xuyên; thiếu integration test.

**Sửa:** Thiết kế riêng automation cần API với SA/RBAC hẹp, hoặc chuyển trigger qua GitOps/event API. Test cả lịch ít gặp và recovery paths. Không cấp cluster-admin cho toàn bộ report Job.

### Tình huống G — SDK log warning “in-cluster config not found”

Một Java/Python app import Kubernetes client thư viện chung nhưng chức năng Kubernetes discovery đã tắt trong production. Sau đổi auto-mount false, log warning xuất hiện, app vẫn healthy.

**Phân tích:** Warning không nhất thiết nghĩa workload cần token. Đừng tạo credential chỉ để làm log xanh.

**Sửa:** Disable client initialization theo feature flag/code path, kiểm tra functional tests và audit. Nếu thật sự có use case API, mở exception có scope.

### Tình huống H — NetworkPolicy chặn API nhưng token vẫn nằm trong Pod

Namespace áp deny egress, song Pod có mounted bearer token vì SA auto-mount mặc định.

**Phân tích:** NetworkPolicy không xóa token; CNI/host/API endpoint có thể có đường bypass, và token có thể bị exfiltrate ra ngoài qua một kênh khác.

**Sửa:** Tắt automount nếu không cần, giảm RBAC, xác minh network reachability/policy enforcement và tránh token exposure.

### Tình huống I — Manual token projection vượt rule “false”

Pod template có `automountServiceAccountToken: false` nhưng webhook thêm projected volume có `serviceAccountToken.audience` cho external identity.

**Phân tích:** Không còn default auto mount nhưng có **token khác** trong container. Một scanner chỉ nhìn boolean sẽ bỏ sót credential exposure.

**Sửa:** Kiểm tra actual Pod `volumes.projected.sources`/`volumeMounts`, audience/trust conditions, từng container nhận mount và policy exception.

### Tình huống J — Azure/AWS/GKE identity behavior khác kỳ vọng

Team tắt auto-mount ở Pods và giả định mọi cloud credentials đều bị chặn; ứng dụng vẫn gọi được cloud API vì provider credential mechanism còn hoạt động.

**Phân tích:** Cloud workload identity có nhiều đường cung cấp credential, như injected projected token hoặc metadata server; không đồng nhất với default Kubernetes API mount.

**Sửa:** Review provider version, SA↔cloud mapping, IAM, token audience, annotations, node metadata và actual Pod mounts. Nếu muốn chặn cloud access, sửa cloud IAM/trust/metadata policy.

### Tình huống K — CI in token trong log để kiểm chứng

Một script chạy `kubectl exec ... cat /var/run/secrets/kubernetes.io/serviceaccount/token` và đăng raw token lên CI logs.

**Phân tích:** Việc kiểm chứng đã trở thành lộ bearer credential.

**Sửa:** Xử lý như incident, kiểm tra token lifetime, revoke/giảm rights khi cần, rà soát logs/audit, chuyển sang đọc Pod metadata và linter. Không copy token vào ticket.

### Tình huống L — Một SA có quyền rộng được chia cho cả namespace

Năm microservices cùng dùng ServiceAccount `backend` đã được bind `get/list secrets` vì một service quản trị cần quyền đó. Ba services tắt auto-mount, hai services còn bật.

**Phân tích:** Tắt mount giảm exposure ở ba services nhưng **không xóa** quyền rộng khỏi SA; hai services và projected token paths khác vẫn là điểm yếu.

**Sửa:** Tách SA theo workload, chỉ cấp quyền cho controller thật cần, audit RoleBindings/ClusterRoleBindings và enforce auto-mount riêng cho no-API services.

### Tình huống M — Kubernetes API audit vẫn ghi SA sau khi tắt mount

Sau rollout no-token, audit thấy requests từ `system:serviceaccount:app-team:web`.

**Giả thuyết:** Pods cũ còn hoạt động; explicit projected volume; webhook chèn token; Job khác dùng cùng SA; hoặc credential khác chưa bị revoke.

**Sửa:** Correlate timestamps, Pod revisions, source IP, actor, mount metadata, TokenRequest events và RBAC. Audit identity không tự tiết lộ **Pod chính xác** nếu thiếu correlation data.

### Tình huống N — Enforce policy toàn cluster gây outage controller

Một ValidatingAdmissionPolicy/Kyverno/Gatekeeper rule mới yêu cầu mọi Pods đặt `automountServiceAccountToken: false`. Nó chặn một số controllers/operators cần Kubernetes API và không có đường exception.

**Phân tích:** Phạm vi policy không phân loại workload; bảo mật bị áp như một boolean toàn cục.

**Sửa:** Tạo inventory/allowlist hẹp cho API consumers, RBAC review và token mechanism; rollout audit/warn → enforce khi phù hợp. Test cluster addons/platform components trong staging; exception có owner, evidence và expiry.

## 17. Mười lăm bài tập và câu hỏi tư duy

### Bài tập 1 — Đọc matrix ưu tiên

Một ServiceAccount có `automountServiceAccountToken: false`; Pod ghi `true`. Trình bày effective behavior, rủi ro và cách policy gate xử lý. Giải thích vì sao “bảo vệ bằng SA false” không đủ.

### Bài tập 2 — Xác định path cho ba workload kinds

Viết đường dẫn YAML đến automount field cho:

- Deployment.
- Job.
- CronJob.

Phân biệt path của ServiceAccount resource và Pod template. Nêu lỗi thường gặp khi đặt field dưới `metadata`.

### Bài tập 3 — Tách danh tính Kubernetes với Linux user

Một Pod có `runAsNonRoot: true` và `runAsUser: 65532` nhưng thiếu automount field. Hãy giải thích liệu có auto token không, và vì sao Linux UID không quyết định credential injection.

### Bài tập 4 — No-API HTTP service

Thiết kế ServiceAccount và Deployment cho web server không gọi Kubernetes API, có 2 replicas, default token automount false ở cả SA/Pod, user non-root, caps drop, RuntimeDefault seccomp và resource budgets. Ghi giới hạn của read-only rootfs và image compatibility.

### Bài tập 5 — Controller cần watch ConfigMaps

Tạo Role/RoleBinding chỉ có get/list/watch ConfigMaps trong namespace lab và ServiceAccount riêng. Chọn token mechanism, audience/TTL và kiểm tra Role có cấp `list/watch secrets` không. Nêu cách giới hạn thêm bằng namespace hoặc resourceNames khi API behavior cho phép.

### Bài tập 6 — Phân tích Pod có explicit projected token

Pod `automountServiceAccountToken: false` nhưng có `volumes[].projected.sources[].serviceAccountToken`. Giải thích sự khác biệt giữa default API token và explicit token, ai được nhìn thấy mount, và tại sao linter chỉ đọc boolean là chưa đủ.

### Bài tập 7 — CI Helm values không render field

Helm values ghi `serviceAccount.automountServiceAccountToken: false` nhưng Pod template render không có `automount`, SA cũng chưa có field vì chart bỏ qua giá trị. Đề xuất cách test rendered manifest, effective SA, admission behavior và negative test.

### Bài tập 8 — ImagePullBackOff sau thay SA

Ứng dụng được chuyển từ `default` SA sang SA riêng và mất `imagePullSecrets`. Phân tích tại sao image pull lỗi mà default API token không liên quan. Nêu quy trình kiểm tra Secret namespace/registry scope và node credential provider.

### Bài tập 9 — Kiểm tra không lộ token

Đề xuất các lệnh `kubectl get ... -o jsonpath` đọc SA name, automount boolean, volume names/types và mount paths mà không in token. Giải thích ý nghĩa **output trống** khi field Pod không được khai báo.

### Bài tập 10 — Cloud identity federation

Một Pod dùng AWS/Azure/GKE workload identity, `automountServiceAccountToken: false` nhưng SDK vẫn có cloud credentials. Hãy liệt kê những identity paths cần kiểm tra và phân biệt Kubernetes API audience với external identity token audience.

### Bài tập 11 — Sidecar và admission webhook

Web app không dùng Kubernetes API nhưng service-mesh/monitoring sidecar được inject. Viết checklist kiểm tra actual Pod volumeMounts cho mọi containers, webhook injection, RBAC, audience và test lỗi khi sidecar restart.

### Bài tập 12 — Cấu hình SA `default` ở namespace

Bạn muốn đặt `default` SA automount false toàn bộ namespace. Viết kế hoạch inventory, ngoại lệ cho controllers, rollout, audit và rollback. Vì sao Pod explicit true vẫn cần admission validation?

### Bài tập 13 — Lab Python

Chạy `automount_review_lab.py` trên fixture hoặc tính bằng tay:

1. Ghi 3 cases AUTO_ON, 4 cases AUTO_OFF.
2. Giải thích case G EXPLICIT_TOKEN_REVIEW.
3. Tại sao case I UNKNOWN_SA không được PASS?
4. Đổi một case và cập nhật assertions theo expected behavior.
5. Nêu các nguồn thông tin script **không kiểm tra** trong cluster thật.

### Bài tập 14 — Token compromise tabletop

Audit cho biết SA của web app không có Kubernetes API business use nhưng thực hiện `list secrets`. Lập runbook: xác định SA/RoleBindings/Pod revision, source IP, mounted tokens, containment, evidence, application patch và rollout tắt auto-mount. Không tạo token thật và không làm thao tác destructive.

### Bài tập 15 — Viết security approval report

Một namespace có 20 Pods, gồm 12 web/API, 3 Jobs, 2 controllers, 2 monitoring agents và 1 workload identity federation client. Hãy:

- Phân loại Pods theo API need và identity path.
- Đề xuất `automount false` ở Pod/SA nào.
- Chỉ rõ exceptions và minimal RBAC cho controllers.
- Đánh giá projected token volumes và cloud federation.
- Mô tả Helm/admission/CI gates.
- Liệt kê metadata readback và smoke tests cần nộp.
- Thiết kế alert khi SA có API usage trái dự kiến.
- Kết luận `PASS/NEEDS_REVIEW/BLOCK` cho từng nhóm và điều kiện rollback.

**Tiêu chí:** Không khẳng định “token-free” chỉ từ `automount false`; phải kiểm tra actual Pod mounts/identity integrations và RBAC.

## 18. Checklist vận hành và phê duyệt trước triển khai

Checklist áp dụng cho **mỗi workload**, các container trong Pod, ServiceAccount tương ứng và phiên bản manifest thực tế. Đánh dấu `N/A` chỉ khi có căn cứ; `UNKNOWN` phải giữ là `NEEDS_REVIEW`, không tự chuyển thành PASS.

### 18.1. Xác định nhu cầu Kubernetes API

- [ ] Workload owner và namespace được ghi nhận.
- [ ] Đã xác định application code có gọi Kubernetes API không.
- [ ] Entrypoint/startup/migration scripts không âm thầm chạy `kubectl`.
- [ ] Đã review Kubernetes SDK dependencies, error paths và leader election.
- [ ] Đã review mọi init container, sidecar, agent và injected container.
- [ ] Đã review Vault, cloud workload identity, SPIFFE/service mesh hoặc metadata-server dependencies.
- [ ] Có evidence về API operations thực sự cần: verb/resource/namespace/audience.
- [ ] Workload được phân loại `NO_API`, `API_CLIENT`, `EXTERNAL_FEDERATION` hoặc `UNKNOWN`.
- [ ] Với `UNKNOWN`, có owner điều tra; không tự cấp token để “đề phòng”.

### 18.2. ServiceAccount và Pod template

- [ ] Workload có ServiceAccount riêng khi cần tách identity theo ứng dụng/team.
- [ ] SA-level `automountServiceAccountToken: false` được dùng làm default khi thích hợp.
- [ ] Pod template của workload `NO_API` đặt `automountServiceAccountToken: false` rõ ràng.
- [ ] Không có Pod explicit true vô tình ghi đè SA false.
- [ ] Standalone Pod dùng `spec.automountServiceAccountToken` đúng cấp.
- [ ] Deployment/StatefulSet/DaemonSet dùng `spec.template.spec.automountServiceAccountToken`.
- [ ] Job dùng `spec.template.spec.automountServiceAccountToken`.
- [ ] CronJob dùng `spec.jobTemplate.spec.template.spec.automountServiceAccountToken`.
- [ ] Không khai báo string `"false"` thay boolean hoặc đặt field sai schema.
- [ ] Nếu dùng `default` SA, đã review quyền/auto-mount của namespace và policy override.

### 18.3. Actual token exposure

- [ ] Pod flags được đọc lại sau admission, không chỉ YAML source.
- [ ] ServiceAccount flags được đọc lại cùng namespace, không suy từ tên SA.
- [ ] Pod volumes đã kiểm tra theo projected sources, không chỉ tên `kube-api-access`.
- [ ] `volumeMounts` của tất cả containers/init containers/sidecars được xem xét.
- [ ] Không có explicit ServiceAccount token projection không được phê duyệt.
- [ ] Không có webhook tự inject token ngoài identity path đã review.
- [ ] Không có token copy trong environment, ConfigMap, image, logs hoặc artifacts.
- [ ] Evidence **không chứa raw token**, Secret data, kubeconfig hoặc Authorization headers.
- [ ] Pods cũ và Pods mới sau rollout được phân biệt theo owner/revision.

### 18.4. RBAC/authorization

- [ ] ServiceAccount không có RoleBinding/ClusterRoleBinding dư thừa.
- [ ] Không bind `cluster-admin`/quyền admin cho application SA mặc định.
- [ ] `get/list/watch secrets` được hạn chế nghiêm ngặt theo nhu cầu.
- [ ] `create pods`, `pods/exec`, `impersonate`, update rolebindings và quyền escalation được review.
- [ ] API clients có Role/RoleBinding namespaced theo verbs/resources cần thiết.
- [ ] Có test allow/deny hoặc `kubectl auth can-i` qua quyền impersonation phù hợp.
- [ ] Tắt auto-mount không được dùng để bỏ qua RBAC cleanup.
- [ ] Quyền tạo Pod sử dụng SA quyền cao được kiểm soát trong multi-tenant cluster.

### 18.5. External workload identity

- [ ] Identity provider/integration có owner, version và tài liệu cấu hình.
- [ ] Rõ default K8s API token có cần hay chỉ custom projected token/cloud metadata.
- [ ] Audience, issuer, subject, expiry, trust conditions được kiểm tra.
- [ ] Token projection chỉ mount vào container cần thiết và có cơ chế refresh.
- [ ] Cloud/Vault IAM permissions không rộng hơn use case thực.
- [ ] `automount false` không bị hiểu nhầm là tắt mọi cloud identity.
- [ ] ImagePullSecrets/node registry credentials được quản lý tách khỏi API token.
- [ ] KMS/Vault/cloud federation token reuse và leak scenario đã được threat-model review.

### 18.6. CI/CD và admission enforcement

- [ ] Linter kiểm tra schema và đúng vị trí field theo workload kind.
- [ ] Helm values thật được render và đối chiếu với manifests.
- [ ] Kustomize/production overlay không bật auto-mount trở lại ngoài approval.
- [ ] CI policy phân biệt no-API workloads và controllers cần API.
- [ ] Admission policy chặn explicit true ở lớp no-API ngoài exception.
- [ ] Policy kiểm tra manual projected ServiceAccount token volumes.
- [ ] Debug/maintenance sidecars và webhook injection được bao phủ.
- [ ] Exceptions có owner, reason, RBAC, audience, expiry và approver.
- [ ] Chính policy/suppression logic được bảo vệ bằng review độc lập.
- [ ] Negative tests case SA false + Pod true, auto false + explicit token, missing field đã PASS kỳ vọng.

### 18.7. Runtime, logging và incident

- [ ] App healthy sau thay đổi; smoke tests gồm cold start/restart và error paths.
- [ ] Sidecars, CronJobs và recovery Jobs được kiểm thử đủ lịch/tình huống.
- [ ] Host/runtime hardening: non-root, caps drop, seccomp/LSM và secret hygiene.
- [ ] NetworkPolicy/egress được review nhưng không thay auto-mount policy.
- [ ] API audit có khả năng phát hiện SA sử dụng API trái dự kiến.
- [ ] Token value không xuất hiện trong log, debug output hoặc user-facing response.
- [ ] Runbook compromise có identity scope, RBAC, cloud federation, audit và token lifecycle.
- [ ] Rollback plan lưu security-impact, không âm thầm bật auto-mount.
- [ ] Post-deploy drift detection kiểm tra actual Pods và identity grants.

### 18.8. Bảng quyết định release

| Kết luận | Điều kiện | Hành động |
|---|---|---|
| **BLOCK** | Workload no-API có token mount không cần/Pod explicit true trái policy hoặc token đã rò rỉ chưa xử lý | Không deploy; sửa manifest/incident trước |
| **NEEDS_REVIEW** | Chưa biết sidecar/API dependency, SA unknown, projected token/audience chưa được giải thích | Giao owner, bổ sung evidence, test staging |
| **CONDITIONAL_APPROVAL** | API client/federation exception có RBAC/audience hẹp, owner và expiry | Review định kỳ và monitor |
| **PASS_CONFIG** | Source/rendered manifests đúng và policy static đạt | Chuyển kiểm tra sau admission |
| **PASS_ADMISSION** | Actual Pod token volumes/mounts đúng theo mục đích | Chuyển smoke tests |
| **PASS_OPERATIONAL** | Application/sidecars/identity integrations chạy đúng; audit/RBAC/rollback đạt | Cho phép triển khai theo change control |

Đặc biệt, `PASS_CONFIG` **không đủ** để kết luận Pod không có token sau mutation; `PASS_ADMISSION` cũng không tự chứng minh workload không có credential ở image, env hoặc external metadata provider.

## 19. Câu hỏi thường gặp

**1. ServiceAccount và ServiceAccount token có phải một không?**

Không. ServiceAccount là danh tính Kubernetes, token là một credential có thể dùng chứng minh danh tính. Workload vẫn tham chiếu SA ngay cả khi không tự mount token.

**2. Vì sao tắt auto-mount có lợi cho ứng dụng không gọi Kubernetes API?**

Vì loại bỏ một bearer credential dư thừa khỏi container filesystem. Khi app bị compromise, attacker giảm một đường để lấy identity gọi Kubernetes API.

**3. Có bắt buộc đặt `automountServiceAccountToken: false` ở Pod và SA cùng lúc?**

Không phải yêu cầu bắt buộc cho syntax, nhưng cấu hình cả hai có thể làm intent rõ và phòng thủ tốt. Pod field vẫn có ưu tiên so với SA; admission policy bảo vệ override.

**4. Nếu ServiceAccount false mà Pod true thì sao?**

Pod explicit true thắng. Đó là lý do một namespace với default SA false vẫn có thể tạo Pod auto-mount nếu policy cho phép.

**5. Pod không khai báo field có nghĩa false không?**

Không. Pod có thể thừa kế SA setting, hoặc dùng default automatic mount khi SA cũng không khai báo. Không kết luận từ JSONPath trống.

**6. Một Pod đã chạy có tự mất token khi ServiceAccount chuyển từ true sang false không?**

Không. Admission/defaulting diễn ra khi Pod được tạo. Cần cập nhật Pod template và rollout/recreate Pods mới có kiểm soát; token cũ có lifecycle riêng.

**7. Tắt auto-mount có xóa RBAC quyền của ServiceAccount không?**

Không. Roles/RoleBindings vẫn còn; nếu SA token có được qua cơ chế khác, các quyền đó vẫn có ý nghĩa.

**8. Tắt mount token có ngăn Pod gọi Kubernetes API qua mạng không?**

Không. Nó không phải firewall hoặc NetworkPolicy. Pod vẫn có thể truy cập network endpoint nếu mạng cho phép, nhưng sẽ cần cơ chế authentication hợp lệ cho operations yêu cầu auth.

**9. Pod có thể dùng explicit projected token khi automount false không?**

Có. `automount false` chỉ ngăn Kubernetes default automatic mount, không tự cấm projected `serviceAccountToken` được khai báo hoặc injected riêng.

**10. Token được tự mount ở đâu?**

Thường tại `/var/run/secrets/kubernetes.io/serviceaccount` với các file như `token`, `ca.crt` và `namespace`. Đường dẫn/volume behavior có thể khác theo admission/integration.

**11. Có nên dùng `kubectl exec ... cat token` để test không?**

Không. Nó có thể làm lộ bearer token trong terminal/log/history. Kiểm tra volume metadata, mount paths và client behavior, không đọc raw token.

**12. Vì sao token hiện đại an toàn hơn legacy long-lived token nhưng vẫn cần tắt khi không dùng?**

Bound projected tokens có expiry và binding giúp giảm lifetime lạm dụng, nhưng vẫn có thể bị đánh cắp và sử dụng khi còn hiệu lực. Credential không cần thiết thì nên loại bỏ.

**13. Một container không có shell có thể bị lộ token không?**

Có. RCE hoặc file read/path traversal có thể đọc files dù image distroless không có shell. Không coi “không có bash” là bảo vệ đủ cho token.

**14. Khi dùng `readOnlyRootFilesystem: true`, token mount có an toàn không?**

Không đủ. Token mặc định được mount read-only, nhưng process vẫn có thể đọc nội dung. Read-only hạn chế writes, không che credential.

**15. `runAsNonRoot` có làm token tự mount biến mất không?**

Không. Process UID và Kubernetes credential injection là hai control khác nhau.

**16. Tắt API token có làm private image không pull được không?**

Bản thân auto-mount của application API token không phải cơ chế pull registry. ImagePullSecrets hoặc kubelet/node credential provider mới là đường xác thực phù hợp. Đổi ServiceAccount có thể thay imagePullSecrets, cần kiểm tra riêng.

**17. Nếu app thật sự cần Kubernetes API thì làm gì?**

Thiết kế SA riêng, RBAC tối thiểu, token bound/short-lived/audience phù hợp và audit. Dùng auto-mount hoặc explicit projected token có căn cứ, không cấp cluster-admin.

**18. Vì sao `403 Forbidden` khác `401 Unauthorized`?**

401 thường liên quan authentication/token, 403 thường liên quan authorization đã xác thực nhưng thiếu quyền. Cần kiểm tra logs/audit vì proxy có thể thay đổi code behavior.

**19. Có thể dùng Pod Security Admission để enforce automount false không?**

Pod Security standards kiểm soát nhiều runtime privileges, nhưng không mặc nhiên là policy bắt buộc tắt auto-mount. Cần policy chuyên biệt như ValidatingAdmissionPolicy/Kyverno/Gatekeeper hoặc quản trị template/SA.

**20. Tắt auto-mount có chặn AWS IRSA, Azure Workload Identity hoặc GKE Workload Identity không?**

Không thể trả lời chung. Chúng có cơ chế projected token/webhook/metadata server khác nhau. Có tích hợp vẫn hoạt động, có tích hợp cần mount/identity path khác; đọc tài liệu và kiểm chứng version/Pod sau admission.

**21. Sidecar có thể nhận token dù main app không cần không?**

Có, tùy Pod spec/admission. Phải kiểm tra token volumes và mount paths cho **từng container**, bao gồm init/sidecar, không chỉ app chính.

**22. Token không xuất hiện ở đường dẫn mặc định thì có chắc không còn token?**

Không. Token có thể được mount ở custom path, copy sang env/volume, chèn bởi webhook hoặc có cloud credential khác. Xem projected sources/mounts và identity integration.

**23. `default` ServiceAccount nên được cấu hình thế nào?**

Trong namespace không cần API, thường nên đặt automount false làm baseline và dùng SA riêng cho workloads. Trước khi thay production default SA, inventory dependencies và chuẩn bị policy/rollout.

**24. Nếu token bị lộ trước khi tắt mount, sửa YAML có đủ không?**

Không. Cần incident response: audit usage, thu hồi/giới hạn identity theo token type/issuer, rà soát dữ liệu và xử lý nguyên nhân lộ; Pod cũ và leaked copies cần được tính.

**25. Pod field false có nghĩa Kubernetes API authorization trả deny tuyệt đối?**

Không. SA vẫn có RBAC, token có thể được cấp bằng TokenRequest/manual projection hoặc credential khác, và network tới API có thể vẫn mở.

**26. Bật automount true cho controller có phải lỗ hổng không?**

Không nhất thiết; controller có nhu cầu dùng API và token hợp lệ. Điểm cần review là identity riêng, RBAC tối thiểu, short-lived/bound token, container exposure và audit.

**27. Vì sao phải kiểm tra cả Helm values và rendered manifests?**

Vì chart có thể không sử dụng key bạn đặt trong values, hoặc production overlay ghi đè. Kubernetes chỉ áp field trong manifest render đã được gửi lên API.

**28. Một lệnh `kubectl auth can-i` có chứng minh Pod đang có token không?**

Không. Nó đánh giá quyền của một subject qua API, không quan sát credential exposure trong container. Cần Pod mount metadata riêng.

**29. Cách nào tốt nhất để test sau thay đổi mà không tiết lộ credential?**

Dùng field-targeted JSONPath, kiểm tra projected volume sources/mounts, smoke tests và API audit. Không đọc raw token file hoặc dump Secrets.

**30. Vì sao chỉ set SA false chưa đủ cho toàn cluster?**

Pod true có thể override, workloads có thể dùng SA khác, manual projections và webhook injection vẫn xảy ra. Cần CI/admission và runtime verification.

**31. Có thể bật `automount false` cho mọi Job không?**

Không nên quyết định theo loại Job. Một số Jobs chạy `kubectl` hoặc điều khiển Kubernetes API. Phân loại theo actual use case và dependencies.

**32. Điều gì cần đưa vào báo cáo security review?**

Pod/SA fields, namespace, workload class, actual token mounts sau admission, projected tokens/exceptions, RBAC, federation dependencies, smoke-test results, audit evidence, approver và expiry. Không có token values.

## 20. Tài liệu tham khảo chính thức và hướng học tiếp

Những tài liệu sau là điểm bắt đầu để xác minh semantics theo Kubernetes version và bản phân phối cluster. Plugin, webhook và cloud identity integrations có thể thay đổi theo phiên bản; không copy các manifest có digest giả hoặc policy pseudocode vào production.

### 20.1. Kubernetes ServiceAccounts và token lifecycle

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identity dành cho workloads, token credentials và security implications.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `automountServiceAccountToken` ở ServiceAccount và Pod, quy tắc ưu tiên.
- [Kubernetes — Bound Service Account Token Volume](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): TokenRequest, projected tokens, lifecycle và legacy token management.
- [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): serviceAccountToken projection, audience/expiration/paths.
- [Kubernetes — ServiceAccount TokenRequest API](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-request-v1/): token issuance và các trường liên quan.
- [Kubernetes — API Access Control](https://kubernetes.io/docs/concepts/security/controlling-access/): authentication, authorization và admission.

### 20.2. RBAC, admission và Pod security

- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/RoleBinding/ClusterRole, service-account subjects và least privilege.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): service-account admission/defaulting và webhooks.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): mutating/validating webhooks và dry-run concerns.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL-based validation theo phiên bản.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): runtime privilege controls và giới hạn phạm vi.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, capabilities, read-only rootfs, seccomp.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policy/events, log privacy và correlation.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): phân tách network và phụ thuộc CNI.

### 20.3. Image pull và workload controllers

- [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): imagePullSecrets và registry auth.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image pull, policies và credential behavior.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): Pod template/rollout.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): update strategies và stateful Pods.
- [Kubernetes — DaemonSets](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/): node agents.
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/): batch workloads.
- [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): scheduled Pod templates.

### 20.4. Provider workload identity và secrets integrations

- [Amazon EKS — IAM roles for service accounts](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html): IAM trust, web identity token và Pod SDK integration.
- [Azure Workload Identity](https://azure.github.io/azure-workload-identity/docs/): federated identity, webhook và projected token mechanisms.
- [GKE — Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/concepts/workload-identity): KSA/Google IAM/metadata server models.
- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes): token audience/TokenReview/access.
- [SPIFFE/SPIRE documentation](https://spiffe.io/docs/latest/): workload identities và attestation.
- [Helm — Template Guide](https://helm.sh/docs/chart_template_guide/): cách values được render vào Kubernetes manifests.
- [Kustomize — Kubernetes Declarative Management](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): overlays và patches.
- [Kyverno](https://kyverno.io/docs/): policy-as-code/admission.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): constraint templates/admission validation.

### 20.5. Tiêu chuẩn và hướng dẫn bổ trợ

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): ranh giới bảo mật container, host và runtime.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): service-account/RBAC/Pod security review.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): token/credential lifecycle và incident.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): control-plane/worker/RBAC configuration review.

### 20.6. Từ vựng tóm tắt

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| `ServiceAccount` | Danh tính Kubernetes cho workload trong namespace |
| `serviceAccountName` | Pod tham chiếu một ServiceAccount |
| `automountServiceAccountToken` | Điều khiển **automatic** token mount của admission mặc định |
| Projected token | Credential được cung cấp qua projected volume/TokenRequest, có audience/TTL theo support |
| Bound token | Token liên kết với object/lifetime theo cơ chế Kubernetes hiện hành |
| `kube-api-access-...` | Prefix volume tự tạo thường thấy, **không** phải dấu hiệu duy nhất có token |
| RBAC | Authorization: identity được phép verbs/resources/namespaces nào |
| Audience | Dịch vụ/relying party mà token dành cho |
| Workload identity federation | Đổi Kubernetes/workload identity thành credential dịch vụ ngoài |
| `imagePullSecrets` | Credential cho kubelet/container runtime tải private image, khác API token mount |
| Admission | Các bước mutating/validating Pod trước khi lưu |
| Policy-as-code | Quy tắc security được phiên bản hóa và chạy tự động |
| Drift | Cấu hình/Pod đang chạy khác source/baseline đã duyệt |

## Tổng kết

**Tắt tự động mount ServiceAccount token khi workload không cần Kubernetes API là biện pháp giảm bề mặt tấn công có hiệu quả và dễ kiểm chứng.** Đặt `automountServiceAccountToken: false` tại Pod template; cấu hình ServiceAccount tương ứng false như baseline khi phù hợp; nhớ rằng **Pod có ưu tiên hơn ServiceAccount** và Pods đã được tạo trước khi thay SA không tự mất mount.

Tuy nhiên, **automount false không có nghĩa workload không còn danh tính hoặc credential**. RBAC vẫn tồn tại, manual projected token vẫn có thể được mount, webhooks/cloud federation có thể cấp credentials theo kênh khác, và kubelet imagePullSecrets không phải API token của ứng dụng. Vì vậy phải xác định nhu cầu API của từng app/sidecar, thiết kế ServiceAccount/RBAC tối thiểu, kiểm tra Pod volumes và mounts **sau admission**, rồi smoke test và theo dõi API audit.

Một quy trình DevSecOps đáng tin cậy kết hợp **phân loại workload → SA/Pod intent rõ ràng → kiểm tra rendered manifests → admission policy → staging verification → rollout có rollback → audit và incident response**. Không in token để chứng minh nó tồn tại; không cấp `cluster-admin` để chữa một lỗi 403; và không công bố “token-free” nếu chưa rà soát cả default mount, explicit token projections và các tích hợp identity bên ngoài.
