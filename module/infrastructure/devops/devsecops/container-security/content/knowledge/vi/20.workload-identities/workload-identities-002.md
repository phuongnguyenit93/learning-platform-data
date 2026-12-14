# ServiceAccount và token được cấp cho Pod

Một Pod chạy ứng dụng thanh toán có thể được xây dựng từ image đã ký, quét CVE đầy đủ, chạy non-root, drop Linux capabilities và chỉ giao tiếp qua NetworkPolicy. Tuy nhiên, nếu container nhận một **ServiceAccount token** có quyền liệt kê Secrets, tạo Pods hoặc sửa Deployments, một lỗi remote code execution (RCE) trong chính ứng dụng có thể trở thành đường truy cập Kubernetes API vượt xa phạm vi một Pod. Ngược lại, một ứng dụng hoàn toàn không cần gọi Kubernetes API nhưng vẫn tự động nhận token là đã có thêm một **bearer credential** không cần thiết để bảo vệ.

Bài học này thuộc chương **Danh tính workload** của module **DEVSECOPS_CONTAINER_SECURITY**. Module xây dựng tư duy bảo mật container trong cả vòng đời build, phân phối, chạy workload, xử lý lỗ hổng, SBOM, registry, giới hạn đặc quyền Linux, Secrets, Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Ở chủ đề **ServiceAccount và token được cấp cho Pod**, mục tiêu là trả lời chính xác: **Pod đại diện cho ai khi gọi Kubernetes API? Credential xuất hiện trong container bằng cách nào? Nó có hiệu lực trong bao lâu, ở đối tượng nhận nào và được RBAC cho làm gì? Làm sao ngăn lộ, hạn chế hoặc thu hồi token khi có sự cố?**

> **Quy tắc vàng:** ServiceAccount xác định **danh tính**, token chứng minh danh tính để **xác thực**, còn RBAC và các admission/authorization controls quyết định **quyền**. Không đồng nhất ba thứ này. Mặc định ưu tiên **ServiceAccount riêng cho từng workload cần quyền khác nhau, RBAC tối thiểu, token ngắn hạn gắn Pod, audience đúng đối tượng và không tự mount token cho Pod không cần truy cập API**.

Các tên namespace, ServiceAccount, ConfigMap và image dưới đây chỉ phục vụ học tập. Không sử dụng credential thật; không in token ra màn hình, commit vào Git, nhúng vào Dockerfile, gửi lên dịch vụ giải mã JWT công khai hoặc chụp ảnh nội dung token. Chỉ áp manifest và thực hiện RBAC tests trong **cluster/namespace sandbox được cấp phép**. Phần công cụ và tính năng phụ thuộc phiên bản Kubernetes, admission controller, CNI, kubelet, OIDC issuer và cloud integration; cần đối chiếu hệ thống thực trước khi áp production.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt người dùng tương tác, Kubernetes ServiceAccount, container UID, cloud IAM principal và machine/workload identity bên ngoài cluster.
2. Giải thích quá trình Pod được gắn `serviceAccountName`, cơ chế `default` ServiceAccount và precedence của `automountServiceAccountToken`.
3. Mô tả token **TokenRequest/projected volume** ngắn hạn, bound to Pod, claim `iss`/`sub`/`aud`/`exp`, kubelet rotation và CA/namespace projection.
4. Chỉ ra sự khác nhau giữa token projected hiện đại với **legacy Secret-based ServiceAccount token** dài hạn; hiểu tại sao `kubectl get sa` có thể hiển thị không có token Secret.
5. Viết ServiceAccount, Pod/Deployment, Role và RoleBinding tối thiểu; không vô tình dùng ClusterRoleBinding/`cluster-admin` cho ứng dụng thông thường.
6. Đánh giá quyền thực tế của Pod trước/sau admission bằng RBAC impersonation có kiểm soát, không cần đọc/tiết lộ token.
7. Thiết kế Pod **không cần Kubernetes API** với `automountServiceAccountToken: false` và Pod **cần API** với projected token đúng audience.
8. Hiểu authentication vs authorization, TokenReview, audience enforcement và giới hạn của offline JWT/OIDC verification khi Pod bị xóa.
9. Nhận diện rủi ro đánh cắp token qua logs, exec/debug, shared volumes, hostPath, kubelet/node compromise, quyền tạo Pod và ServiceAccount selection.
10. Phân tích cloud workload identity federation, imagePullSecrets và service-to-service identity mà không nhầm chúng với Kubernetes RBAC.
11. Thực hiện các bài lab an toàn, runbook incident, policy-as-code review và checklist production.

## 1. Danh tính workload trong mô hình Kubernetes

### 1.1. Một Pod có nhiều lớp danh tính khác nhau

| Khái niệm | Ví dụ | Được dùng để làm gì? | Không đồng nghĩa với |
| --- | --- | --- | --- |
| **Kubernetes ServiceAccount** | `system:serviceaccount:payments:orders-reader` | Pod xác thực như một principal với Kubernetes API và các hệ thống tin cậy token đó | Linux UID, nhân viên, cloud IAM role |
| **ServiceAccount bearer token** | JWT có issuer/audience/expiry | Bằng chứng mật mã cho principal khi hệ thống nhận xác minh token | Bản thân policy RBAC |
| **RBAC Role/Binding** | `get` một ConfigMap cụ thể | Quyết định hành động nào principal được làm trên Kubernetes resources | NetworkPolicy hoặc application authorization |
| **Linux user/UID** | `runAsUser: 10001` | DAC/permissions và process identity trong container | Kubernetes API identity |
| **Node/kubelet identity** | `system:node:worker-03`, Node authorizer | Kubelet giao tiếp với control plane cho nhiệm vụ node | Pod ServiceAccount |
| **Cloud workload principal** | Federated IAM principal/role | Truy cập object storage, KMS, cloud APIs khi federation đúng | Kubernetes RBAC tự động |
| **Image registry credentials** | `imagePullSecrets`, credential provider | Kubelet/runtime pull image | Pod tự động có API token hoặc cloud role |
| **Service mesh workload identity** | SPIFFE ID/mTLS certificate | Xác thực peer trong service-to-service networking | Mặc nhiên được phép `list secrets` |

**Identity không tự cấp quyền.** Có token hợp lệ của ServiceAccount chưa đủ để đọc Kubernetes Secret nếu RBAC/admission/authorization không cho; nhưng nếu RoleBinding vô tình cấp quyền rộng, token đó trở thành credential nhạy cảm.

### 1.2. ServiceAccount là API object có namespace

Một Kubernetes ServiceAccount tồn tại trong **namespace** và có tên. Kubernetes username tương ứng thường có dạng:

~~~text
system:serviceaccount:<namespace>:<service-account-name>
~~~

Ví dụ:

~~~text
system:serviceaccount:identity-lab:metadata-reader
~~~

Những nhóm danh tính thường được xét khi authorization:

~~~text
system:serviceaccounts
system:serviceaccounts:identity-lab
system:authenticated
~~~

RBAC có thể bind trực tiếp `kind: ServiceAccount` hoặc Group tương ứng; bind nhóm rộng dễ làm **mọi ServiceAccounts** trong một namespace/cluster được cấp quyền không dự kiến. Một Pod không được phép tự chọn bất kỳ ServiceAccount có quyền cao chỉ vì nó sống trong cùng namespace; quyền **tạo/sửa Pod** cũng cần xem như khả năng sử dụng danh tính tương ứng.

### 1.3. ServiceAccount khác người vận hành dùng kubectl

Người vận hành dùng `kubectl` có thể xác thực bằng OIDC, client certificate, exec credential plugin hoặc một cơ chế khác. Những quyền đó **không phải** quyền Pod nhận được. Ngược lại, việc operator có quyền `kubectl get pods` không có nghĩa mọi container có quyền đó. Kubernetes API kiểm danh tính và authorization của **credential dùng cho từng request**, không lấy quyền người tạo Deployment rồi tự truyền nguyên vẹn cho app.

### 1.4. Trong Pod, ServiceAccount gắn với toàn Pod

Pod spec chỉ định `serviceAccountName`, không cấp ServiceAccount hoàn toàn độc lập cho từng container trong cùng Pod theo mô hình thông thường. Khi auto-mount token, các containers có thể được gắn cùng projected credential; sidecar và ứng dụng chia sẻ ranh giới danh tính. Nếu sidecar ít tin cậy hơn nhưng cùng Pod/SA, một lỗ hổng ở sidecar có thể mở đường lạm dụng Kubernetes API rights của workload. Với những thành phần cần API permissions khác biệt, cân nhắc **tách Pod/Deployment và ServiceAccount**.

### 1.5. Danh tính Kubernetes không phải tenancy tuyệt đối

Namespace giúp scope names và nhiều policies nhưng không tự cô lập attacker có quyền tạo Pods, đọc Secrets, sử dụng RoleBindings hay truy cập node. Quyền API cần được đánh giá cùng Pod Security Admission, node isolation, NetworkPolicy, Secrets, registry/image provenance và cloud identity. Một ServiceAccount “chỉ read” vẫn nguy hiểm nếu được đọc Secret chứa credential quyền cao.

## 2. Dòng chảy cấp danh tính và xác thực

### 2.1. Sơ đồ từ Pod spec tới API authorization

~~~mermaid
flowchart TD
  SPEC["Pod spec: serviceAccountName"]
  ADMIT["Admission: ServiceAccount validation + projected volume nếu automount"]
  KUBE["Kubelet TokenRequest API: pod-bound short-lived token"]
  VOL["Token + CA + namespace projected volume"]
  APP["Container ứng dụng dùng Kubernetes API client"]
  AUTHN["API server authentication: signature, aud, exp, bound object"]
  AUTHZ["Authorization: RBAC + additional controls"]
  RESULT["Được phép / bị từ chối"]
  SPEC --> ADMIT --> KUBE --> VOL --> APP --> AUTHN --> AUTHZ --> RESULT
~~~

Trong phiên bản Kubernetes hiện đại, **ServiceAccount admission controller** và kubelet phối hợp để Pod nhận credential, khi automatic token mounting được cho phép. Token được lấy qua **TokenRequest API**, thường là JWT ngắn hạn được bound tới Pod. Kubelet duy trì projected volume và chủ động làm mới token trước khi hết hạn. Ứng dụng đọc file token khi cần; API client phù hợp có thể cập nhật token đã xoay vòng mà không cần restart Pod.

### 2.2. Ba ranh giới phải đánh giá riêng

1. **Danh tính:** Pod được chỉ định ServiceAccount nào, object có đúng namespace không?
2. **Credential exposure:** token có được mount hay không, vào containers/paths nào, ai có thể đọc/copy?
3. **Authorization:** token hợp lệ được phép `get`, `list`, `watch`, `create`, `patch`, `delete` những resources và subresources nào?

Nếu chỉ kiểm tên ServiceAccount mà không kiểm `RoleBinding` hoặc `ClusterRoleBinding`, bạn chưa biết blast radius. Nếu chỉ kiểm RBAC mà không xem Pod automount, bạn chưa biết app có credential sẵn để gọi API không. Nếu chỉ tắt token mount nhưng cấp quyền cao cho ServiceAccount, người khác có quyền tạo Pod dùng SA đó vẫn có thể biến quyền thành credential theo cách khác.

### 2.3. Authentication không đồng nghĩa authorization

Ví dụ một Pod gửi JWT hợp lệ của `metadata-reader` tới Kubernetes API:

~~~text
GET /api/v1/namespaces/identity-lab/configmaps/public-settings
=> AuthN: ServiceAccount identity hợp lệ
=> AuthZ: Role cho phép get configmap public-settings
=> 200 nếu object tồn tại và không bị policy khác chặn

GET /api/v1/namespaces/identity-lab/secrets/production-db
=> AuthN: ServiceAccount identity vẫn hợp lệ
=> AuthZ: Không có quyền get secrets
=> 403 Forbidden
~~~

Kết quả giả định; object có thể không tồn tại và API còn các admission/authorization layers khác. **HTTP 403** là tín hiệu authentication có thể đã thành công nhưng authorization không cho thao tác; **HTTP 401** thường liên quan thiếu/không hợp lệ credential, song chẩn đoán cần xem proxy/actual response path. Đừng “chữa” 403 bằng `cluster-admin` hoặc tắt RBAC.

## 3. Pod sử dụng ServiceAccount nào theo mặc định?

### 3.1. `serviceAccountName` và ServiceAccount `default`

Pod không khai `spec.serviceAccountName` thường được admission gắn tới `default` ServiceAccount trong namespace. Controller thường tạo ServiceAccount `default` tự động khi namespace được tạo (có thể cần một khoảng xử lý). Ví dụ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-worker
  namespace: identity-lab
spec:
  containers:
    - name: worker
      image: registry.example.test/lab/worker@sha256:<APPROVED_DIGEST>
~~~

Pod minh họa không khai SA; sau admission nó thường gắn `default`. **Không mặc định `default` an toàn vì tên gọi**: mặc định Kubernetes thường không trao quyền đọc/sửa resources ngoài API discovery cho ServiceAccounts trong namespace thông thường, nhưng administrator/Helm chart/RoleBinding trước đó có thể gán `default` quyền rộng.

### 3.2. Cấu hình explicit ServiceAccount là cách dễ audit

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: metadata-reader
  namespace: identity-lab
automountServiceAccountToken: true
~~~

Trong Pod:

~~~yaml
spec:
  serviceAccountName: metadata-reader
  containers:
    - name: api
      image: registry.example.test/lab/api@sha256:<APPROVED_DIGEST>
~~~

Trên Pod object đã tạo, `serviceAccountName` không phải một field thay tùy tiện để đổi danh tính của Pod đang chạy; Deployment template cập nhật thường tạo Pods mới. Khi đổi ServiceAccount, xem rollout, admission, image pull, projected token và RBAC cùng thời điểm.

### 3.3. Không nên dùng một ServiceAccount cho mọi workloads

Một `shared-service-account` được gắn cho 30 ứng dụng khiến quá trình xử lý sự cố khó phân biệt: token lộ từ ứng dụng nào và có thể ảnh hưởng bao nhiêu services? Hãy phân chia theo **mức quyền và vòng đời tin cậy**, ví dụ:

| Workload | Nhu cầu Kubernetes API | ServiceAccount |
| --- | --- | --- |
| Web frontend thuần HTTP | Không | `web-no-api`, auto-mount false |
| Controller đọc một ConfigMap | Có, `get` đúng tên | `metadata-reader` |
| Operator quản lý CRD riêng | Có, CRUD resource cần thiết | `custom-operator`, review rất chặt |
| Metrics collector | Có thể đọc/list/watch Pod metadata | `metrics-observer` scope tối thiểu |
| Database | Thông thường không cần K8s API | `db-no-api`, auto-mount false |
| PR build untrusted | Không cần credential production | `ci-pr-sandbox`, no API mount và network isolation |

Một vài controllers thực sự cần cluster-scoped rights; hãy phân tích từng resource và controller behavior, không áp nguyên một RoleBinding với wildcard cho mọi phần mềm.

## 4. `automountServiceAccountToken`: khi nào Pod nhận token?

### 4.1. Hai nơi có thể đặt thuộc tính

Có thể cấu hình tại ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: web-no-api
  namespace: identity-lab
automountServiceAccountToken: false
~~~

Và tại Pod:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-no-api-example
  namespace: identity-lab
spec:
  serviceAccountName: web-no-api
  automountServiceAccountToken: false
  containers:
    - name: web
      image: registry.example.test/lab/web@sha256:<APPROVED_DIGEST>
~~~

**Ưu tiên của Pod field cao hơn ServiceAccount field** khi cả hai được khai. Nếu không khai ở cả hai, hệ thống thông thường sẽ **auto-mount token** qua ServiceAccount admission. Có thể có cluster-specific admission/policy thay đổi hành vi; cần kiểm effective Pod spec/volumes.

### 4.2. Bảng precedence

| SA field | Pod field | Kết quả tự động mount token theo quy tắc thông thường |
| --- | --- | --- |
| Không khai | Không khai | Có |
| `false` | Không khai | Không |
| `true` | Không khai | Có |
| `false` | `true` | Có, **Pod override** |
| `true` | `false` | Không, **Pod override** |
| Không khai | `false` | Không |
| Không khai | `true` | Có |

Để tránh trường hợp workload vô tình override policy của ServiceAccount, các tổ chức có thể dùng admission policy/as-code kiểm **cả Pod spec lẫn SA config** và allowlist những workloads thực sự cần token.

### 4.3. `automount: false` không có nghĩa Pod không có danh tính

Pod vẫn gắn ServiceAccount ở `serviceAccountName`, và kubelet/control plane vẫn biết Pod thuộc SA nào. Tắt automatic token mount chủ yếu **giảm việc đưa API bearer token vào filesystem của containers**. Nó không:

- Xóa Role/RoleBinding hoặc revoke mọi token từng được phát.
- Chặn network kết nối từ Pod tới API server.
- Chặn mount một **explicit projected serviceAccountToken volume** nếu chính sách cho phép.
- Tắt cloud workload identity theo mọi provider (cần kiểm webhook/federation setup).
- Ngăn Pod tạo token bằng cách khác nếu nó có credential và đủ quyền.

Đây là lớp bảo vệ tốt nhưng cần least-privilege RBAC, không tạo Pods tùy ý, secrets/host/node hardening và network isolation.

### 4.4. Một Pod không gọi Kubernetes API nên làm gì?

Gợi ý baseline:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront
  namespace: identity-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: storefront
  template:
    metadata:
      labels:
        app: storefront
    spec:
      serviceAccountName: web-no-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: registry.example.test/lab/storefront@sha256:<APPROVED_DIGEST>
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

Đây là bản học tập: image không có thật, app có thể cần writable mounts/probes/config và NetworkPolicy. Không nên thêm quyền API chỉ vì telemetry/logging khi có cách thu thập từ platform bên ngoài Pod.

### 4.5. `automount: false` và volume mặc định

Trong Pod có auto-mount, volume thường có tên dạng `kube-api-access-xxxxx`, gồm token, CA certificate và namespace. Khi tắt auto-mount, volume này thường không được chèn tự động. **Không nhận xét “token đã biến mất” chỉ từ ServiceAccount YAML**; hãy kiểm effective Pod volumes/mounts và explicit projected volumes. Nếu còn Secret/token được mount thủ công vào path khác, rủi ro credential vẫn tồn tại.

## 5. TokenRequest và projected token thay thế legacy Secret

### 5.1. Token ngắn hạn gắn Pod hoạt động thế nào?

Với Kubernetes hiện đại, kubelet có thể yêu cầu API server tạo **time-bound ServiceAccount token** qua TokenRequest API, gắn với Pod. Token thường là JWT, có issuer, subject, audience, expiry và tham chiếu tới đối tượng ràng buộc (Pod/ServiceAccount UID và claims tương ứng theo phiên bản).

~~~text
ServiceAccount object:  identity-lab/metadata-reader
Pod object:             identity-lab/api-abc123
Requested audience:     Kubernetes API server
Projected volume:       kube-api-access-xxxxx
Kubelet:                làm mới token trước expiry
Application:            dùng HTTPS + CA + bearer token khi gọi API
API server:             xác thực JWT + kiểm bound object + RBAC
~~~

TokenRequest stable trong Kubernetes từ v1.22; việc tự động gắn projected bound token đã thay cơ chế legacy Secret auto-mount trong môi trường mới. **Không nói token không bao giờ bị đánh cắp**: nó là bearer credential, ai lấy được giá trị hợp lệ trong đúng audience có thể mạo danh SA khi có network path và quyền tương ứng.

### 5.2. Default projected volume chứa gì?

Một Pod tự động mount ServiceAccount credentials thường có đường như:

~~~text
/var/run/secrets/kubernetes.io/serviceaccount/
  token      # bearer credential, nhạy cảm
  ca.crt     # CA trust bundle cho Kubernetes API, không phải secret
  namespace  # namespace name, không phải credential
~~~

Đây là mount phổ biến, không phải API contract bắt mọi runtime/custom client sử dụng đường này. Các volume sources của projection có thể gồm:

~~~yaml
volumes:
  - name: kube-api-access-example
    projected:
      sources:
        - serviceAccountToken:
            path: token
            expirationSeconds: 3600
        - configMap:
            name: kube-root-ca.crt
            items:
              - key: ca.crt
                path: ca.crt
        - downwardAPI:
            items:
              - path: namespace
                fieldRef:
                  fieldPath: metadata.namespace
~~~

Đây là bản giản lược để hiểu cấu trúc; kubelet/admission sinh tên volume và permissions/mounts thực tế. **Không cố thêm tay một bản auto-volume trùng** hoặc assume object `kube-root-ca.crt` luôn có trong mọi customized cluster. Token value không nằm trong Git hay Pod spec vì kubelet yêu cầu và inject runtime.

### 5.3. Token projection tự làm mới khác Secret volume tĩnh

| Thuộc tính | Projected TokenRequest token | Legacy ServiceAccount token trong Secret |
| --- | --- | --- |
| Nguồn | TokenRequest API | Kubernetes Secret type `kubernetes.io/service-account-token` |
| Thời hạn | Time-limited, thường mặc định khoảng 1 giờ; actual policy có thể khác | Thường dài hạn, không có expiry như projected token |
| Binding | Có thể bound tới Pod/object UID, kiểm khi API server nhận | Legacy không nhất thiết bound tới Pod lifetime |
| Rotation | Kubelet chủ động refresh projected file | Không có auto-rotation như TokenRequest |
| Audience | Có `aud` theo request/policy | Legacy semantics có thể ít giới hạn hơn |
| Rủi ro khi lộ | Trong thời hạn/audience, revoke qua object lifecycle | Có thể tồn tại rất lâu, khó kiểm soát vòng đời |
| Khuyến nghị | **Ưu tiên** khi app cần token | Tránh tạo mới khi không có lý do migration đặc biệt |

Từ Kubernetes v1.24, auto-generation của legacy token Secrets cho ServiceAccounts mới không còn là cơ chế mặc định. Vì vậy `kubectl get serviceaccount` có thể hiển thị **SECRETS 0** mà Pod vẫn có projected API token. Không “sửa lỗi” bằng cách tạo long-lived Secret ngay.

### 5.4. Token có thời hạn không có nghĩa tự động thu hồi mọi bản sao

Kubelet làm mới file token của Pod, nhưng attacker đã copy một token vẫn có thể sử dụng nó **đến lúc hết hạn hoặc khi bound object/SA bị vô hiệu**, tùy verifier. Không thể gọi API để “xóa giá trị JWT khỏi thế giới”; containment bao gồm giảm quyền RoleBindings và vòng đời Pod/SA, kiểm network reachability, rotation cloud credentials và điều tra nơi token đã bị sao chép.

### 5.5. Kubelet rotation và lỗi do application cache token

Kubelet cập nhật file projected token. Nếu app chỉ đọc token lúc startup và giữ nguyên giá trị trong bộ nhớ mãi, sau khi hết hạn có thể nhận `401 Unauthorized` dù file đã được refresh. Hãy dùng Kubernetes API client tương thích rotation, hoặc đọc lại token từ projected file trước các requests theo chính sách, tránh cache vĩnh viễn. **Đừng khắc phục bằng long-lived token** chỉ vì client đang đọc file sai cách.

## 6. JWT: issuer, subject, audience và thời hạn

JWT được ký; base64url encoding **không phải encryption**. Một ServiceAccount token có những claims thường gặp: `iss` xác định issuer, `sub` định danh ServiceAccount, `aud` xác định hệ thống nhận token, `exp` là thời hạn, `nbf` là thời điểm bắt đầu hiệu lực và các claims riêng chứa Pod/ServiceAccount references. Không dùng JWT thực làm ví dụ vì đó là bearer credential có thể bị lạm dụng.

### 6.1. JWT claims minh họa, tuyệt đối không phải token có hiệu lực

~~~json
{
  "iss": "https://issuer.example.test/cluster-a",
  "sub": "system:serviceaccount:identity-lab:metadata-reader",
  "aud": ["example-api-audience"],
  "iat": 1790000000,
  "nbf": 1790000000,
  "exp": 1790003600,
  "kubernetes.io": {
    "namespace": "identity-lab",
    "serviceaccount": {"name": "metadata-reader", "uid": "example-sa-uid"},
    "pod": {"name": "api-demo", "uid": "example-pod-uid"}
  }
}
~~~

Đây chỉ là phần **payload giả** để học các trường, không phải JWT có signature. Token thực phải được verifier kiểm chữ ký đúng issuer/key, thời gian, audience, bound object và policy. Chỉ đọc JSON payload mà không kiểm chữ ký là sai bảo mật.

### 6.2. `iss` và `sub` xác định trust domain

`iss` là issuer của token, thường do Kubernetes API server cấu hình; `sub` của ServiceAccount thường có dạng `system:serviceaccount:<namespace>:<name>`. Một cluster khác có namespace và SA trùng tên nhưng issuer/signing key khác không nên được chấp nhận tự động. Reprelying party cần pin issuer/trust roots và allowlist namespace/SA identities.

### 6.3. `aud` giới hạn hệ thống được phép chấp nhận token

Một JWT cấp cho Kubernetes API server **không nên** được Vault/secret broker chấp nhận nếu Vault yêu cầu audience riêng. Audience mismatch cần fail closed, không tắt validation để chữa lỗi 401. Ví dụ:

~~~text
Token dành cho Kubernetes API => kube-apiserver kiểm audience đó
Token dành cho secret-broker.example.test => broker kiểm audience riêng
Nếu audience không khớp => từ chối xác thực
~~~

Audience không chặn exfiltration ở network; nó làm credential ít hữu ích hơn khi được gửi tới đối tượng nhận sai, **nếu verifier thực sự kiểm aud**.

### 6.4. `exp`, `nbf` và thời gian sống

Projected ServiceAccount token có thời gian sống; mặc định thường khoảng **1 giờ** theo Kubernetes docs, nhưng actual expiry phụ thuộc TokenRequest, API server policy và khả năng điều chỉnh. Kubelet refresh token trước khi hết hạn. `expirationSeconds` ở một explicit serviceAccountToken projection thường phải ít nhất **600 giây**; giá trị requested không thay được `exp` thật. Ứng dụng phải xử lý token rotation, transient API errors và clock skew hợp lý; không cache token vĩnh viễn.

### 6.5. Token bound tới Pod có điều kiện còn hiệu lực

Kube-apiserver có thể kiểm Pod/ServiceAccount UID và lifecycle, vì thế token có thể bị từ chối trước `exp` khi object bị xóa/bị vô hiệu. Trong một số tình huống deleting/finalizer có grace behavior; đừng khẳng định “token sẽ hết hiệu lực tức thì ở mọi bên nhận khi xóa Pod”. Bên thứ ba chỉ verify chữ ký/JWT **offline** có thể không biết Pod đã bị xóa, nên TokenReview hoặc cơ chế revoke/live checks phù hợp hơn khi yêu cầu object-lifecycle awareness.

### 6.6. Vì sao không đồng nhất issuer với login OIDC của nhân viên?

ServiceAccount issuer của cluster và identity provider dùng để người vận hành đăng nhập có thể khác nhau. Token dùng cho `kubectl` theo OIDC/executable credential plugin không nhất thiết là SA token. Backend không được gộp “bất kỳ JWT có chữ ký” thành Kubernetes workload identity nếu không kiểm issuer, audience, token class và trust domain.

## 7. Explicit projected token có audience riêng

### 7.1. Trường hợp client chỉ cần secret broker, không cần Kubernetes API

Ví dụ ứng dụng muốn xác thực với `secret-broker.example.test` đã được cấu hình tin cluster issuer. Tắt **automatic** Kubernetes API token mount, chỉ gắn một token audience dành cho broker:

~~~yaml
# CHỈ TEMPLATE — broker và image không có thật.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: broker-client
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: broker-client-demo
  namespace: identity-lab
spec:
  serviceAccountName: broker-client
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: registry.example.test/lab/broker-client@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: broker-token
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: broker-token
      projected:
        sources:
          - serviceAccountToken:
              audience: secret-broker.example.test
              expirationSeconds: 3600
              path: token
~~~

**Quan trọng:** `automountServiceAccountToken: false` tắt **mount tự động**, không tự cấm explicit `serviceAccountToken` projection nếu admission cho phép. Với token chuyên dụng, không nhất thiết cần Kubernetes API audience mặc định. Bên nhận phải verify `aud`/`iss`/`sub`/`exp`, chữ ký, quyền truy cập secret path và có thể kiểm object binding qua TokenReview.

### 7.2. Hạn chế container nào đọc được token

Trong Pod nhiều containers, chỉ mount volume vào container cần gọi broker. Dù như vậy, tất cả containers cùng Pod không phải trust domains tách biệt hoàn toàn: shared Pod network/process namespaces theo cấu hình, sidecar privileges, volume mounts khác và khả năng khai thác runtime cần được xem. Nếu sidecar là thành phần không tin cậy nhưng yêu cầu quyền khác hẳn, nên tách Pod và ServiceAccount thay vì kỳ vọng volumeMount là boundary tuyệt đối.

### 7.3. Không dùng `subPath` cho projected token file

Kubelet có thể làm mới token bằng cập nhật projected volume. Khi mount token file bằng `subPath`, cập nhật từ projected source **không được truyền** như mount cả volume; app có thể giữ token cũ đến expiry. Mount cả projected volume, đọc đường dẫn bên trong và dùng client có refresh. Không giải quyết lỗi 401 sau thời gian chạy dài bằng long-lived Secret.

### 7.4. File permissions và non-root

Token là bearer credential; chỉ cần container thực sự cần có quyền đọc. Quyền file mode/ownership của projected token phụ thuộc kubelet/runtime, Pod securityContext và cách projection được mount. Một cấu hình `defaultMode: 0400` có thể làm process non-root đọc thất bại nếu ownership không tương thích. **Không chuyển `0777` để chữa nhanh**; dùng mô hình volume ownership/UID có hỗ trợ của cluster, thử trên sandbox và kiểm token không bị accessible ngoài containers cần thiết.

### 7.5. Không tạo Secret chứa token chỉ vì cần file

TokenRequest projected volume tạo token bằng kubelet; không cần tạo Kubernetes Secret chứa long-lived token. Nếu một hệ thống ngoài cluster cần token, dùng cơ chế broker/federation/TokenRequest ngắn hạn được quản lý, không copy file token của Pod ra ổ laptop hoặc CI log.

## 8. RBAC: cấp đúng quyền cho ServiceAccount

### 8.1. Các thành phần trong Role/Binding

Kubernetes RBAC diễn tả `apiGroups`, `resources`, `verbs` và đôi khi `resourceNames`. Quy tắc cho core resources dùng `apiGroups: [""]`; `apps` là API group của Deployments; `pods/log` hay `pods/exec` là subresources cần xem riêng. Verbs như `get`, `list`, `watch`, `create`, `update`, `patch`, `delete` không thể dùng thay thế tùy tiện.

Role/RoleBinding thường giới hạn phạm vi một namespace; ClusterRole có thể định nghĩa rights cluster-scoped hoặc tái sử dụng; ClusterRoleBinding có thể cấp quyền rộng ra toàn cluster. Một RoleBinding có thể tham chiếu ClusterRole nhưng thường chỉ trao namespaced-resource permissions trong namespace của binding.

### 8.2. Mẫu least-privilege: chỉ GET một ConfigMap

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: metadata-reader
  namespace: identity-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: identity-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-metadata-reader
  namespace: identity-lab
subjects:
  - kind: ServiceAccount
    name: metadata-reader
    namespace: identity-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-one-configmap
~~~

Ví dụ cho phép ServiceAccount `metadata-reader` gọi `get` tới ConfigMap tên `public-settings` trong namespace `identity-lab`. Nó **không** cấp `list configmaps`, `get secrets`, `create pods` hoặc `patch deployments`. Nhưng Kubernetes RBAC là **allow-additive**: nếu có một RoleBinding/ClusterRoleBinding khác cấp thêm quyền cho cùng SA/group, effective privileges có thể rộng hơn. Cần kiểm tất cả bindings và authorization thực, không chỉ file vừa viết.

### 8.3. `resourceNames` có giới hạn ngữ nghĩa

`resourceNames` hiệu quả cho `get` một object có tên. Với `list`/`watch`, client thường cần field selector `metadata.name=<name>` để được authorize với rule có resourceNames, theo RBAC semantics. Không dùng `resourceNames` như phép “giới hạn mọi verbs” tuyệt đối, đặc biệt một số operation như create chưa có resource name khi authorization; hãy chọn verbs phù hợp và test.

### 8.4. Vì sao quyền “read-only” vẫn có thể nguy hiểm?

Đọc Secrets đồng nghĩa truy cập passwords, API keys, private keys hoặc service credentials có trong Secret. `get pods/log` có thể tiết lộ token nếu app log sai. `list configmaps` có thể tiết lộ sensitive config do phân loại dữ liệu kém. `pods/exec`/`pods/portforward` cho phép truy cập process/network của workloads, làm ranh giới phức tạp hơn. **Đừng cấp `view`, `edit` hoặc wildcard roles chỉ vì “ứng dụng chỉ đọc”.** Đánh giá thực tế từng resource.

### 8.5. Quyền tạo Pod là quyền sử dụng ServiceAccount/Secret trong namespace

Một actor có quyền tạo Pods có thể lựa chọn `serviceAccountName` có quyền cao hoặc mount một số Secrets trong namespace, tùy admission guardrails. Đây có thể tạo **privilege escalation** ngay cả khi actor không được `get secret` trực tiếp. Cần giới hạn Pod create/edit và kiểm ServiceAccount use bằng admission policy/namespace isolation, không chỉ RBAC của app.

### 8.6. Anti-pattern `cluster-admin`

~~~yaml
# CẤU HÌNH CỰC KỲ NGUY HIỂM — CHỈ ĐỂ NHẬN DIỆN, KHÔNG ÁP.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: unsafe-app-admin
subjects:
  - kind: ServiceAccount
    name: metadata-reader
    namespace: identity-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: cluster-admin
~~~

Một token bị lộ khi app có cluster-admin có thể cho attacker điều khiển resources và Secrets cluster-wide. Không cấp cluster-admin khi gặp 403. Phân tích API calls thực tế, tạo Role/Binding hẹp và test positive/negative.

### 8.7. `default` ServiceAccount và nhóm rộng

Bind quyền cho `default` SA khiến mọi Pods không chọn SA cụ thể trong namespace có thể hưởng quyền đó. Binding `system:serviceaccounts` hoặc `system:serviceaccounts:<namespace>` còn rộng hơn. Với multi-tenant, review quyền namespace labels, Pod creation, RoleBinding write, control-plane admission và ServiceAccount ownership.

### 8.8. Vai trò của Pod Security Admission/NetworkPolicy

RBAC quyết định API authorization; Pod Security Admission giới hạn một số cấu hình Pod nguy hiểm; NetworkPolicy điều tiết traffic trong phạm vi CNI. Chúng **bổ trợ** chứ không thay nhau. Pod non-root có thể dùng bearer token quyền cao; Pod không có API token vẫn có thể khai thác hostPath nếu privileged; egress deny giúp giảm network paths nhưng token đã bị sao chép vẫn có thể bị dùng từ nơi khác.

## 9. Mẫu Deployment: token chỉ cho app cần đọc Kubernetes API

### 9.1. Workload settings-watcher

Giả sử app `settings-watcher` cần đọc `public-settings` từ Kubernetes API. Deployment dưới đây dùng SA ở phần 8, bật token auto-mount có chủ đích:

~~~yaml
# TEMPLATE CHO CLUSTER SANDBOX; image/ConfigMap chưa tồn tại.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: settings-watcher
  namespace: identity-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: settings-watcher
  template:
    metadata:
      labels:
        app: settings-watcher
    spec:
      serviceAccountName: metadata-reader
      automountServiceAccountToken: true
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: watcher
          image: registry.example.test/lab/settings-watcher@sha256:<APPROVED_DIGEST>
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 256Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

Image phải hỗ trợ UID non-root, CA path/token reload và không cần rootfs writes ngoài mounts được phép. Manifest học tập không có probes, Secret/config, network policies hay HPA; phải bổ sung theo app thật trước production.

### 9.2. Không nhất thiết phải đưa token vào app nếu chỉ đọc ConfigMap

Nếu workload chỉ cần một cấu hình tĩnh, có thể mount ConfigMap thành volume thay vì cho app quyền GET Kubernetes API. Kubelet xử lý projection; giảm bearer credential trong app. Tuy nhiên ConfigMap mounts có semantics cập nhật riêng: environment variables thường không tự refresh, projected volume có thể cập nhật chậm, `subPath` có thể không nhận updates. So sánh yêu cầu realtime/config refresh với security trade-off.

### 9.3. Không nới RBAC khi API request lỗi

Đầu tiên phân biệt: token mount có hay không, API audience đúng không, CA/TLS/issuer valid không, ServiceAccount namespace đúng không, token expired do app cache không, và 403 thật sự là denied verb/resource nào. Chỉ sửa Role khi có evidence app cần quyền đó; không bind wildcard/cluster-admin để tránh lỗi khi dev.

## 10. Kiểm tra ServiceAccount và RBAC mà không xem token

### 10.1. Inventory chỉ đọc

~~~sh
# Chỉ thực hiện trong namespace được cấp quyền đọc.
kubectl -n identity-lab get serviceaccount
kubectl -n identity-lab get serviceaccount metadata-reader -o yaml
kubectl -n identity-lab get role,rolebinding
kubectl -n identity-lab describe role read-one-configmap
kubectl -n identity-lab describe rolebinding bind-metadata-reader
~~~

Đừng kết luận SA không có credential vì `kubectl get sa` hiện `SECRETS 0`: trong Kubernetes hiện đại, projected token của Pod thường không được lưu thành long-lived Secret. SA metadata/annotations/imagePullSecrets có thể chứa thông tin nội bộ, không đưa raw output vào public report.

### 10.2. Đọc Pod SA và automount hiệu lực

~~~sh
# Chỉ đọc đúng các field, tránh dump container .env.
kubectl -n identity-lab get pods -l app=settings-watcher \
  -o custom-columns='POD:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken'

kubectl -n identity-lab get pod <LAB_POD_NAME> \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{range .spec.volumes[*]}{.name}{"\t"}{.projected.sources}{"\n"}{end}'
~~~

Nếu `AUTOMOUNT` hiển thị trống, có thể kế thừa giá trị SA hoặc default behavior; **không coi trống = false**. Đọc cả ServiceAccount/POD và các volumes sau admission, xem explicit projection ở nơi khác nếu cần.

### 10.3. `kubectl auth can-i` với impersonation

Một platform administrator **có quyền impersonate** được phép kiểm authorization của SA:

~~~sh
# Không thực hiện GET dữ liệu thật; chỉ hỏi API authorizer.
kubectl auth can-i get configmaps \
  --resource-name=public-settings \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader

kubectl auth can-i get secrets \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader

kubectl auth can-i create pods \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader
~~~

Với **chỉ** Role trong mục 8 và không có extra bindings: dự kiến `yes`, `no`, `no`. Quyền thực tế vẫn có thể khác do bindings khác hoặc authorizers bổ sung. `--as` yêu cầu permission `impersonate`; nếu lệnh bị cấm, đó là **quyền của người kiểm tra không đủ**, không chứng minh SA không có quyền. Đừng xin rộng impersonation rights chỉ để chạy lab; có thể đánh giá manifests và nhờ platform thực hiện read-only review.

### 10.4. `auth can-i --list` mặc định xem ai?

~~~sh
# Đây là danh sách quyền của user/context kubectl hiện tại.
kubectl auth can-i --list -n identity-lab
~~~

Nếu không dùng `--as`, nó **không** mô tả SA của Pod. Nhiều sự cố audit sai đến từ việc operator kiểm quyền của mình rồi suy ra quyền của workload.

### 10.5. Kiểm file mount mà không đọc credential

Khi có sandbox Pod chứa shell và người học được quyền exec:

~~~sh
# Chỉ kiểm có file và process có thể đọc, KHÔNG cat token.
kubectl -n identity-lab exec <LAB_POD_NAME> -c watcher -- \
  test -r /var/run/secrets/kubernetes.io/serviceaccount/token
~~~

Exit code 0 chỉ cho thấy file tồn tại và readable theo process/exec đó. Nó không chứng minh JWT valid, aud đúng hay quyền RBAC. Với distroless image hoặc policy không cho exec, dùng Pod volume/mount metadata, application status/telemetry hoặc approved debug workflow; không bật privileged shell trong production.

### 10.6. Những cách làm lộ token cần tránh

~~~text
ANTI-PATTERN — KHÔNG THỰC THI/CHỤP ẢNH/GỬI LÊN CHAT:
  cat /var/run/secrets/kubernetes.io/serviceaccount/token
  kubectl get secret <sa-token-secret> -o yaml
  echo "$KUBERNETES_TOKEN"
  curl -H "Authorization: Bearer <real-token>" ...
  kubectl create token metadata-reader    # stdout chứa credential thật
~~~

`kubectl create token` sử dụng TokenRequest là API hợp lệ trong workflow có phê duyệt, nhưng output chứa **bearer credential thật**. Kiểm quyền bằng `auth can-i` là đủ cho bài thực hành này, không cần phát token ra terminal, CI logs hoặc process arguments.

## 11. Ứng dụng gọi kube-apiserver an toàn bằng in-cluster client

### 11.1. Vì sao dùng Kubernetes client library?

Một client chính thống như Kubernetes Python/Go/Java client có thể đọc projected token/CA, kiểm TLS, tạo API requests với proper auth và hỗ trợ rotation phù hợp. Không nên tự viết bộ JWT parser, bỏ TLS verification (`verify=False`) hoặc mang token vào HTTP URL, env logs và command-line arguments.

### 11.2. Python pseudo-lab: đọc đúng một ConfigMap

~~~python
# MẪU ỨNG DỤNG: chỉ dùng image lab đã cài kubernetes Python client.
# Không in token, không vô hiệu TLS, không tự xử lý Authorization header.
from kubernetes import client, config
from kubernetes.client.exceptions import ApiException

config.load_incluster_config()
api = client.CoreV1Api()

try:
    cm = api.read_namespaced_config_map(
        name="public-settings",
        namespace="identity-lab",
    )
    # Chỉ in tên resource, không in nội dung data/config nhạy cảm.
    print("Loaded ConfigMap:", cm.metadata.name)
except ApiException as exc:
    if exc.status == 401:
        print("Authentication failed; check token rotation, CA, audience.")
    elif exc.status == 403:
        print("Authorization denied; review exact RBAC verb/resource.")
    elif exc.status == 404:
        print("ConfigMap is absent or not found as requested.")
    else:
        print("Kubernetes API error status:", exc.status)
~~~

Ứng dụng thật cần timeout/retries/connection pooling, telemetry không chứa token và kiểm library version có **reload projected tokens** hợp lý. Ví dụ chỉ cho thấy đúng resource/action, không phải production-grade controller. Nếu app dùng thư viện không refresh token, bạn phải sửa phần credentials handling thay vì tạo token tĩnh.

### 11.3. Nếu app chỉ cần ConfigMap như file thì sao?

Có thể mount ConfigMap trực tiếp thành volume do kubelet quản lý, bỏ quyền Kubernetes API khỏi app và tắt auto-mount SA token. Đánh đổi:

- Kubelet quản lý projection/refresh; app có thể thấy cập nhật sau một khoảng trễ.
- `subPath` có thể làm mất update behavior.
- Pod vẫn phụ thuộc control-plane/kubelet để mount.
- Không thay việc phân loại ConfigMap/Secret đúng dữ liệu.

Đừng cấp `list configmaps` chỉ để đọc một tệp config tĩnh nếu API polling không cần thiết.

### 11.4. Distroless và no-shell không tự bảo vệ token

Một image không có shell làm giảm convenience của attacker, nhưng một RCE trong process vẫn có thể đọc file token bằng runtime APIs nếu permissions cho phép. Layering quan trọng gồm no auto-mount khi không cần, least RBAC, memory-safe code, seccomp/non-root, read-only rootfs, network restrictions và audit. Không đánh đồng absence of `bash` với absence of credential theft.

## 12. TokenReview và xác thực Kubernetes token ở dịch vụ bên ngoài

### 12.1. Vì sao có TokenReview?

Một service bên ngoài Kubernetes có thể được yêu cầu xác thực rằng caller là một Pod thuộc SA cụ thể. Kubernetes cung cấp **TokenReview API** để một caller được cấp quyền gửi bearer token cần kiểm cho kube-apiserver xác minh. Kết quả cho biết authenticated hay không, user identity và audiences theo response semantics. Dịch vụ verifier không nhất thiết phải tự quản signing keys, clock logic và bound-object lookup.

### 12.2. Schema minh họa — **không chứa token thật**

~~~yaml
# MẪU GIẢI THÍCH REQUEST, không submit với token placeholder.
apiVersion: authentication.k8s.io/v1
kind: TokenReview
spec:
  token: "<REDACTED_BEARER_TOKEN>"
  audiences:
    - secret-broker.example.test
~~~

Phần response thực tế có `status.authenticated`, `status.user.username` và `status.audiences` khi tương ứng; chỉ tin identity khi authenticated đúng, expected audience được đáp ứng và policy cho phép. **Không bao giờ in `spec.token`/request body TokenReview vào audit ứng dụng hoặc debug logs.**

### 12.3. TokenReview khác offline JWT/OIDC validation

| Cơ chế | Lợi ích | Giới hạn cần xét |
| --- | --- | --- |
| TokenReview | Kube-apiserver kiểm chữ ký, audience và trạng thái bound object; có thể invalidation khi object bị xóa | Phụ thuộc Kubernetes API availability/latency, caller cần quyền create TokenReview, không tự cấp broker permissions |
| OIDC discovery/JWKS offline JWT | Không cần gọi API server cho mỗi request; có thể scale tốt | Có thể tiếp tục chấp nhận token đến `exp` dù Pod đã bị xóa; cần key refresh/revocation model |
| Proxy/broker federation | Centralize policies và short-lived downstream credentials | Thêm trust boundary, caching, monitoring và rotation |

Không coi `JWT signature valid` đồng nghĩa token còn được kube-apiserver chấp nhận: bound Pod/SA lifecycle có thể đã thay đổi.

### 12.4. Quyền sử dụng TokenReview là quyền riêng

Một verifier cần authorization để tạo `tokenreviews.authentication.k8s.io` theo API semantics, thường là cluster-scoped. Đừng cấp quyền đó cho mọi application Pod; tách **trusted identity verifier/broker**, audit requests và bảo vệ raw tokens trong memory. App thường gửi token qua HTTPS tới broker; broker validate và trả token/secret phù hợp với identity/authorization, không chuyển quyền cluster-admin cho client.

### 12.5. Cảnh giác “confused deputy”

Nếu secret broker chấp nhận **mọi** ServiceAccount token từ issuer mà không xét `aud`, namespace/SA allowlist và secret path policy, một Pod có token hợp lệ nhưng thấp quyền có thể xin bí mật của Pod khác. Broker phải ánh xạ Kubernetes issuer+subject+audience tới quyền **cụ thể**; các JWT claims không phải quyết định authorization cuối cùng.

### 12.6. Không log hoặc trả lại token của caller

Raw bearer token trong HTTP header/body là dữ liệu nhạy cảm. Dịch vụ verifier có thể log outcome và identity đã được xác thực (sau khi kiểm chữ ký/TokenReview), request ID, policy version và decision, **không log raw JWT**. API gateway/tracing/proxies cũng phải redact header Authorization và body chứa token; storage retention theo chính sách.

## 13. Legacy Secret-based ServiceAccount tokens và migration

### 13.1. Tại sao legacy tokens nguy hiểm?

Kubernetes trước đây thường tự tạo Secret loại `kubernetes.io/service-account-token` gắn với ServiceAccount. Các legacy token này có thể **dài hạn** và không gắn vòng đời Pod theo cách TokenRequest projected token hiện đại. Nếu đã bị ghi vào CI secrets, laptop, Docker image hoặc ticket, chúng có thể tiếp tục có hiệu lực nhiều tháng/năm, trừ khi bị vô hiệu/thu hồi theo cơ chế phù hợp.

### 13.2. Không phải mọi cluster tự tạo Secret token

Từ Kubernetes v1.24 trở đi, cơ chế mặc định tự sinh long-lived token Secret cho mỗi ServiceAccount mới không còn hoạt động như các phiên bản cũ. Nhìn thấy `SECRETS 0` khi `kubectl get sa` là bình thường; kubelet vẫn có thể inject projected short-lived token vào Pod. **Đừng tạo legacy Secret chỉ để cho con số SECRETS thành 1.**

### 13.3. Có thể vẫn còn Secret tự tạo thủ công

Các administrators vẫn có thể tạo Secret type `kubernetes.io/service-account-token` với annotation liên kết ServiceAccount để lấy long-lived credential trong một số Kubernetes releases. Đây là trường hợp **nên tránh** trừ khi có yêu cầu migration/compatibility thật và biện pháp bù rõ ràng. Không hướng dẫn người học tạo hay in token này trên môi trường thật.

### 13.4. Legacy token cleanup theo version

Kubernetes có các controller/policies dành cho **auto-generated legacy tokens không sử dụng**; theo các phiên bản mới, tracking/cleanup có điều kiện riêng. Tuy nhiên **không mặc định** mọi manually-created token đều được tự dọn giống auto-generated tokens. Khi audit, phân biệt token được auto-generated, manually created, đang được tham chiếu và phương thức ứng dụng dùng. Không xóa mù mọi Secret type token vì có thể làm gián đoạn controller cũ; lập kế hoạch migration.

### 13.5. Quy trình migration an toàn

1. Inventory Services/Pods/CI consumers đang dùng legacy tokens qua approved metadata/audit; không dump Secret data.
2. Phân loại dependency: Pod trong cluster, job ngoài cluster, integration/broker.
3. Với Pods, chuyển sang TokenRequest projected volume và client có rotation.
4. Với clients ngoài cluster, ưu tiên short-lived TokenRequest, OIDC federation hoặc broker tùy threat model.
5. Kiểm audience/issuer, TLS/CA, token refresh và RBAC.
6. Rollout canary; theo dõi 401/403 và workload SLO.
7. Thu hồi/disable legacy credentials có scope, theo thứ tự có rollback.
8. Ghi audit, owner và hạn hoàn thành migration; xoá Secret sau khi xác nhận không còn consumer hợp lệ.

Không xem việc gỡ Secret khỏi Pod spec là đủ nếu credential đã được copy vào CI variables hoặc logs; phải xem **mọi bản sao có thể bị lộ** và thu hồi theo security playbook.

## 14. ServiceAccount, imagePullSecrets và cloud workload identity khác nhau

### 14.1. ImagePullSecret không phải API token của Pod

Một ServiceAccount có thể tham chiếu `imagePullSecrets` để hỗ trợ kubelet pull container image:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: registry-puller
  namespace: identity-lab
automountServiceAccountToken: false
imagePullSecrets:
  - name: lab-registry-pull
~~~

`lab-registry-pull` là **tên** Secret registry do platform tạo, ví dụ `kubernetes.io/dockerconfigjson`. Nó thường được dùng để xác thực image pulls bởi kubelet/runtime, **không phải Kubernetes API JWT tự động được app mount**. Tuy nhiên Pod controllers/admission có thể dùng imagePullSecrets từ SA khi Pod không khai rõ; một Pod có quyền tạo/edit trong namespace có thể có tác động tới registry credentials nếu được mount trực tiếp hoặc có quyền đọc Secret; do đó vẫn cần RBAC và namespace policies.

### 14.2. Registry permission và cloud permission là ba trục

| Trục | Ví dụ quyền | Credential/identity |
| --- | --- | --- |
| Kubernetes API | `get configmaps` | SA JWT + RBAC |
| Container registry | Pull image `orders@sha256:...` | ImagePullSecret/kubelet credential provider/node credential |
| Cloud APIs | Read object bucket, KMS decrypt | Cloud IAM via federation/role/workload identity |

Không suy rằng “ServiceAccount đọc được ConfigMap” nghĩa app được dùng S3/GCS/Blob, hoặc “node pull image thành công” nghĩa app đọc được registry secret. Các cloud integrations có thể dùng ServiceAccount làm **đầu vào federation** nhưng cloud policies vẫn riêng.

### 14.3. Federation giúp bỏ static cloud keys trong Pods

Một số nền tảng có cơ chế như:

- **GKE Workload Identity Federation for GKE:** ánh xạ Kubernetes ServiceAccount/namespace/cluster workload identity sang principal/permissions Google Cloud theo cấu hình.
- **Amazon EKS IAM Roles for Service Accounts (IRSA)** hoặc **EKS Pod Identity:** những cơ chế khác nhau để cung cấp AWS credentials cho Pods thông qua IAM roles, projected token hoặc agent/association theo implementation.
- **Azure Workload Identity:** dùng federated identity credentials và Kubernetes projected ServiceAccount token qua webhook/SDK theo cấu hình.
- **SPIFFE/SPIRE hoặc service mesh:** phát hành workload identity/SVID cho mTLS và các chính sách khác, không nhất thiết dùng Kubernetes SA JWT trực tiếp làm API credential.

Đây chỉ là **khái niệm liên hệ**, không là hướng dẫn chi tiết cho provider/phiên bản cụ thể. Phải xác minh hướng dẫn chính thức của cloud provider: token audience, trust issuer, annotation/label, federated subject, allowed IAM actions, SDK credential chain và revocation behavior đều khác nhau.

### 14.4. Cloud IAM least privilege vẫn quan trọng

Kể cả khi không lưu static cloud access key, một Pod được federation thành role có quyền `s3:*` hoặc `Owner` vẫn có blast radius rất lớn khi RCE. Cần chỉ cấp đúng bucket/path/actions, KMS permissions, network endpoints, audit, short-lived credentials và namespace/SA bindings chính xác.

### 14.5. Phòng nguy cơ confused deputy qua label/annotation

Một số cloud identity mechanisms chọn Pod theo ServiceAccount annotations hoặc Pod labels. Nếu tenant có thể thay các annotation/labels gắn cloud role quyền cao, có thể tự nâng privilege. Vì vậy quyền **patch ServiceAccount, create Pod, mutate workload identity annotations, change namespace labels** là một phần của trust boundary. Hãy dùng admission/GitOps policies bảo vệ ánh xạ identity, không chỉ IAM role trust policy.

## 15. Threat model: những cách token bị lộ trong runtime

### 15.1. Bearer token là credential — ai giữ có thể sử dụng

Token không phải password do người dùng nhớ, nhưng mang cùng tính chất quan trọng: nếu bị copy trong thời gian hợp lệ và có network reachability tới hệ thống chấp nhận audience, attacker có thể gửi request như ServiceAccount đó. Nguy cơ cao hơn khi quyền RBAC cho `get secrets`, `create pods`, `pods/exec`, sửa RoleBindings hoặc cloud federation mạnh.

### 15.2. Các điểm rò rỉ thường gặp

| Bề mặt | Tình huống | Bảo vệ |
| --- | --- | --- |
| Application RCE | Attacker chạy code trong process và đọc projected token | Patch, input validation, least RBAC, no-mount khi không cần |
| SSRF | App gọi URL do attacker kiểm soát có thể tiếp cận metadata/API/broker | Egress policy, SSRF validation, cloud metadata restrictions |
| Application logs | Debug dump request headers/env/files | Log redaction, no-secret logging, secure retention |
| CI images | COPY token/Secret vào Docker layers | Never bake credentials, build secrets, scan layers, provenance |
| Pod exec/debug | Người có quyền exec đọc mounted credential | RBAC minimum, audit, break-glass approvals |
| Shared Pod | Sidecar được mount token hoặc có khả năng đọc process/volume | Tách Pod/SA, volume permissions, no unnecessary mounts |
| Node/kubelet | Host root/privileged container đọc Pod volumes/credentials | Node isolation, no hostPath/runtime socket, kubelet auth |
| Legacy Secret | Credential dài hạn được copy ở nhiều nơi | TokenRequest migration, Secret audit, revoke |
| Observability pipeline | Trace capture Authorization header/JWT | Sampling & redaction, TLS, data access controls |
| Backup/snapshot | Token bị lưu ở temp disk/filesystem snapshots | Không viết token ra file persistent, TTL/backup scope |

Việc tắt automount là bảo vệ có giá trị nếu app **không cần token**. Nếu app cần API, giới hạn quyền/rotate/audience và bảo vệ process runtime.

### 15.3. RCE và local Kubernetes API service discovery

Trong nhiều clusters, Pod có thể kết nối tới Kubernetes API qua `kubernetes.default.svc` khi network/routing cho phép. Do đó nếu app bị RCE và token có quyền cao, attacker có thể dùng Kubernetes API để điều khiển resources. NetworkPolicy egress hạn chế thêm một đường, nhưng token đã copy có thể được dùng ngoài Pod. **Không coi network deny là thay thế RBAC least privilege.**

### 15.4. Pod creation và namespace trust

Nếu một developer có thể deploy bất kỳ Pod vào namespace chứa SA đặc quyền và admission không kiểm việc lựa chọn SA, họ có thể tạo Pod mới với `serviceAccountName` của SA đó, nhận token và dùng quyền tương ứng. Đây là **privilege escalation do workload creation**, không nhất thiết do token mount lộ từ Pod cũ. Biện pháp:

- Namespace isolation cho workloads có mức tin cậy khác nhau.
- Chặn create/edit Pods/Deployments trong namespaces nhạy cảm.
- Admission chỉ cho workload selectors/controllers được dùng SAs đặc quyền.
- Least-privilege RoleBindings/ClusterRoleBindings.
- Giám sát Pod SA changes và SA annotation/label modifications.

### 15.5. Quyền `get secrets` không cần để lấy credential qua Pod

Một actor có quyền tạo/sửa workload trong namespace có thể tạo Pod mount Secret hoặc gắn SA quyền cao, nếu policy không ngăn. Vì vậy kiểm quyền `get secrets=no` **chưa đủ** để tuyên bố một namespace không có đường đọc Secrets; phải phân tích effective ability to create Pods, change workload templates, exec/debug, mount host paths và admission restrictions.

### 15.6. Token exposure sau khi Pod bị xóa

Kube-apiserver có thể từ chối bound token sau khi Pod/SA bị xóa/bị vô hiệu theo semantics. Nhưng một relying party dùng offline JWT verification có thể chưa biết Pod bị xóa cho đến `exp`. Mặt khác, cloud federation có thể đã đổi token lấy **credential khác** với expiry riêng. Khi xảy ra sự cố, không được chỉ xóa Pod rồi coi mọi downstream access đã bị thu hồi: xem RoleBindings, IAM session duration, broker-issued secrets, refresh credentials và logs.

## 16. Chẩn đoán các lỗi ServiceAccount và token

### 16.1. Nhìn lỗi theo đúng lớp

| Dấu hiệu | Khả năng xảy ra | Bằng chứng nên kiểm |
| --- | --- | --- |
| Pod không được tạo do ServiceAccount không tồn tại | `serviceAccountName` sai hoặc SA chưa tồn tại | Pod events, namespace, service account names |
| App báo file token không tồn tại | Automount disabled, volume path khác, projection không có | Effective Pod spec/volumes, SA/Pod precedence |
| File token unreadable | UID/GID/file mode/volume mount | Permissions, runAsUser/fsGroup, mounted projection |
| HTTP 401 từ kube-apiserver | Token missing/expired/invalid audience/issuer/binding | Client credential refresh, effective token mount, API logs |
| HTTP 403 | Authentication có thể hợp lệ nhưng không có RBAC/authorization rights | `auth can-i` đúng SA/verb/resource/namespace, audit |
| TLS verification failed | CA bundle, endpoint hostname/cert/trust chain | `ca.crt` projection, API server DNS, TLS policy |
| Xảy ra 401 sau 1 giờ chạy | Client cache token hoặc subPath project không được refresh | Library/token file rotation, mounts |
| External broker từ chối token | `aud`/`iss`/subject policy sai, verifier thiếu object checks | Broker config, TokenReview results (không log token) |
| Cloud API 403 dù K8s RBAC PASS | Cloud IAM trust/role policy khác K8s RBAC | Cloud identity association, IAM policy, SDK credential chain |
| ImagePullBackOff | Registry credentials/pull identity/permissions khác token API | Pod events, imagePullSecrets, registry audit |
| Pod chạy với SA `default` ngoài dự kiến | Template không set serviceAccountName hoặc admission mutation | Effective Pod spec, GitOps template, rollout history |
| SA có `SECRETS 0` nhưng token mount tồn tại | TokenRequest projected volume là bình thường | Pod projected volume and kubelet behavior |

**Điểm quan trọng:** Không giải quyết lỗi 401 bằng cách cấp `cluster-admin`: RBAC chỉ quyết định hành động **sau authentication**. Cũng đừng sửa 403 bằng cách tạo legacy token; token mới với cùng identity và quyền sẽ vẫn bị deny nếu RBAC không đổi.

### 16.2. Triaging `401`

Thứ tự gợi ý:

1. API endpoint là Kubernetes API thật hay proxy/secret broker?
2. Client có TLS CA đúng không; SNI/DNS/proxy env có đổi đường không?
3. Token có mount vào **đúng container** và path app dùng không?
4. Client có đọc lại projected token sau rotate không?
5. Intended audience có phù hợp API server hoặc broker không?
6. Pod/SA còn tồn tại và không bị revoke/deleting theo API server policy không?
7. Đồng hồ hệ thống và time validity có hợp lệ không?
8. API server/external broker auth logs cho biết loại failure nào, **không in raw token**?

Khi xác định được lỗi, sửa client/volume/issuer/trust policy đúng lớp, không tắt TLS verify, không kéo dài token vô hạn.

### 16.3. Triaging `403`

1. Xác định action cụ thể, ví dụ `get configmaps` hay `list secrets`.
2. Xác định resource namespace và subresource (`pods/log`, `pods/exec`).
3. Xác định username/group của SA đã xác thực.
4. Kiểm RoleBindings/ClusterRoleBindings, aggregated roles và grants trực tiếp cho SA/groups.
5. Dùng `auth can-i --as=...` khi có quyền impersonate để kiểm đúng tuple.
6. Xem authorizers/admission/webhooks khác nếu cluster sử dụng.
7. Nếu app thật cần hành động, chỉ thêm rule hẹp và test lại; nếu không cần thì coi 403 là **mong muốn**.

### 16.4. Credential đã rotate nhưng client vẫn dùng token cũ

Một ứng dụng có thể:

- Đọc token một lần khi process start rồi cache trong singleton.
- Mount file token bằng `subPath` khiến nội dung không refresh.
- Copy token từ mount sang writable filesystem lúc boot.
- Lưu token trong environment variable do init step.
- Dùng client library cũ không refresh.

Mẫu đúng là dùng **projected path nguyên gốc** và client hỗ trợ reload token/transport credentials. Không copy token sang ConfigMap, Secret hoặc file build artifact để “ổn định”.

### 16.5. Vì sao cả Pod và kube-apiserver log đều quan trọng?

Pod logs có thể nói "Forbidden" nhưng thiếu subject. Kubernetes API audit logs (nếu được bật) có thể cung cấp authenticated username, verb, resource, namespace, userAgent, requestURI và decision; cần access controls vì log cũng có thể chứa metadata nhạy cảm. Dùng timestamps/Pod UID/image digest để correlate; tránh ghi request headers chứa raw tokens.

## 17. Mười kịch bản phân tích rủi ro danh tính workload

Các tình huống dưới đây nhằm huấn luyện **phân tích phòng thủ**. Không thử đánh cắp token, không khai thác API hoặc mở quyền thật trên cluster người khác.

### 17.1. Kịch bản A — Web API không cần kube-apiserver vẫn auto-mount token

**Bối cảnh:** Web app phục vụ HTTP, đọc config qua environment và không gọi Kubernetes API. Deployment không khai `automountServiceAccountToken`, nên thường có projected token.

**Nguy cơ:** RCE/SSRF/local file read có thể làm lộ bearer token, ngay cả khi mặc định SA chỉ có API discovery permissions hoặc được cấp RoleBinding sau này.

**Biện pháp:** gán SA riêng `web-no-api` và đặt `automountServiceAccountToken: false` tại SA và Pod, dùng admission enforce, kiểm effective volumeMounts, giới hạn egress và RBAC.

**Điều không đủ:** tắt mount nhưng vẫn trao quyền `create pods` cho user không tin cậy trong namespace chứa privileged SAs.

### 17.2. Kịch bản B — App được bind `cluster-admin` để “chữa 403”

**Bối cảnh:** Một controller gọi `list pods` bị 403; operator thêm ClusterRoleBinding `cluster-admin` cho SA controller.

**Nguy cơ:** Vulnerability của controller có thể cho attacker quyền cluster-wide, đọc Secrets và thay admission/network controls.

**Biện pháp:** xem audit denied action và tạo Role/ClusterRole hẹp; grant đúng namespace/resource/verb, phân tách controller và app, có review/approval/automated regression tests.

### 17.3. Kịch bản C — Token bị log bởi HTTP debugging middleware

**Bối cảnh:** Middleware in tất cả request headers/traces, bao gồm `Authorization: Bearer ...`; log collector ship ra nơi nhiều người có quyền đọc.

**Nguy cơ:** Token có thể được copy để mạo danh SA trong thời hạn/audience còn hiệu lực; nếu downstream đổi token thành cloud access token, hậu quả có thể kéo dài hơn.

**Biện pháp:** redact Authorization/headers và request bodies nhạy cảm; revoke bound Pod/SA/roles khi cần, kiểm log retention/forwarding, rotate downstream credentials và điều tra tất cả copies.

### 17.4. Kịch bản D — Sidecar ít tin cậy chia sẻ projected token

**Bối cảnh:** App có quyền `get secrets` (đáng lẽ không nên); sidecar metrics từ bên thứ ba chạy cùng Pod và nhận automatic mounted token.

**Nguy cơ:** Sidecar compromise có thể dùng token giống app để gọi API.

**Biện pháp:** tách Pod/SA/permissions nếu mức tin cậy khác, chỉ mount explicit token tới container cần, giảm RBAC, kiểm software provenance và runtime isolation. Volume mount không là boundary hoàn hảo giữa các containers cùng Pod.

### 17.5. Kịch bản E — Client cache token dẫn đến 401 theo chu kỳ

**Bối cảnh:** App đọc file token tại startup; chạy hơn một giờ thì không gọi API được, dù kubelet đã rotate token trên filesystem.

**Nguyên nhân:** stale token in-memory hoặc `subPath` projection. 

**Biện pháp:** dùng library có file reload/rotation; không tăng token lifespan vô hạn hoặc tạo legacy Secret cho tiện.

### 17.6. Kịch bản F — External broker chỉ kiểm chữ ký, bỏ audience

**Bối cảnh:** Broker chấp nhận mọi JWT do một cluster issuer ký, không kiểm `aud` và không hạn chế SA subjects. Một service không liên quan có SA token hợp lệ.

**Nguy cơ:** Broker có thể cấp nhầm secrets cho workload không được phép (**confused deputy**).

**Biện pháp:** verify issuer, expected audience, subject namespace/SA, bound lifecycle khi cần, enforce secret path policies, audit outcome; kiểm authn và authz riêng.

### 17.7. Kịch bản G — Pod creator chọn được privileged ServiceAccount

**Bối cảnh:** Namespace có `release-operator` SA quyền mạnh. Developer chỉ có create Deployment/Pod nhưng admission không hạn chế `serviceAccountName`.

**Nguy cơ:** Developer có thể tạo workload dùng SA đặc quyền, làm tăng quyền gián tiếp dù không có direct RBAC trên Secrets/cluster-scoped resources.

**Biện pháp:** tách namespace/trust domains, bảo vệ quyền create Pods và workload templates, admission kiểm allowed SAs per namespace/controller, giảm quyền SA mạnh.

### 17.8. Kịch bản H — Legacy Secret token được dùng trong CI nhiều năm

**Bối cảnh:** Pipeline ngoài cluster dùng token Secret dài hạn, copy trong biến môi trường, nhiều jobs cùng biết.

**Nguy cơ:** Khó rotate và không gắn Pod lifecycle; CI logs/artifacts/integrations có thể lưu credentials.

**Biện pháp:** migration sang OIDC federation/short-lived token broker, audit consumers, revoke old token có kế hoạch, giảm quyền và không bake vào images.

### 17.9. Kịch bản I — Kubernetes SA token bị nhầm là AWS/GCP/Azure credential

**Bối cảnh:** App đọc token mặc định Kubernetes rồi gọi cloud API; nhận 401/403 và đội vận hành định cấp kube `cluster-admin`.

**Nguyên nhân:** Cloud SDK federation/role association và Kubernetes RBAC là hai hệ thống khác. Token audience/trust mapping không phù hợp.

**Biện pháp:** cấu hình chính xác provider workload identity, cloud IAM least privilege, SDK credential chain và expected projected audience; không cấp Kubernetes cluster-admin.

### 17.10. Kịch bản J — Xóa Pod nhưng broker offline vẫn tin JWT

**Bối cảnh:** Pod bị xóa sau incident, API server từ chối bound token; nhưng secret broker verify JWT offline và cache keys, chấp nhận token cho tới `exp`.

**Nguy cơ:** Người vận hành tưởng credential đã revoke hoàn toàn; attacker vẫn đổi token thành downstream secret trong khoảng remaining TTL nếu broker policy không kiểm lifecycle.

**Biện pháp:** TokenReview hoặc validation/lifecycle policy cho broker, thu hẹp IAM/secret access, revoke downstream sessions, rotate keys/secrets khi cần và theo dõi các uses sau deletion.

### 17.11. Ma trận ưu tiên

| Mẫu lỗi | Phạm vi ảnh hưởng | Ưu tiên phòng vệ |
| --- | --- | --- |
| App non-API có auto-mounted token | Thường Pod/SA và any grants | No auto-mount + low RBAC |
| Cluster-admin SA | Toàn cluster | Remove broad grant, incident audit |
| Token lộ trong logs | Tất cả nơi log được truy cập | Redaction + scope revoke/rotation |
| Untrusted sidecar cùng Pod | SA của cả Pod | Tách trust boundary/SA |
| 401 sau rotation | Availability | Client reload, projected volume không subPath |
| Broker không kiểm aud | Secrets bên ngoài cluster | Strong verifier and broker authz |
| Pod creator được chọn SA mạnh | Namespace/cluster escalation | Admission + Pod creation limits |
| Legacy long-lived token trong CI | Dài hạn, khó thu hồi | Migration, revoke, audit |
| K8s SA vs cloud IAM nhầm lẫn | Cloud API access errors/risk | Federation config & IAM minimum |
| Offline broker stale object state | Revocation delay | TokenReview/lifecycle checking |

**Không suy “bị tấn công” chỉ từ 401/403 hoặc auto-mount tồn tại.** Chúng là dấu hiệu cấu hình/rủi ro, còn kết luận compromise cần evidence về access, token disclosure, unauthorized actions và timeline.

## 18. Chính sách tổ chức: GitOps, admission và phát hiện drift

### 18.1. Baseline theo loại workload

| Workload category | SA strategy | Automatic token | RBAC |
| --- | --- | --- | --- |
| Public web API không gọi kube API | SA riêng hoặc namespace default có guardrails | **False** | Không cấp application API rights |
| Worker/batch chỉ xử lý queue | SA riêng với automount false | **False** | Không cấp nếu không cần |
| Controller đọc resource metadata | SA riêng từng controller | True khi cần | Verbs/resources/namespaces cụ thể |
| Admission operator | SA riêng và pin trust | True khi cần | Only required CRDs/subresources, review cluster-scoped |
| Secret broker identity client | SA cho workload, token audience broker riêng | False default + explicit projection | Broker policy và IAM riêng |
| CI PR untrusted | SA no-api, isolated namespace/runner | False | Không có quyền kubelet/registry/cloud production |
| Cluster/system component | SA do platform quản lý | Theo khả năng | Least privilege, audited exceptions |

Không ép mọi Pod tự động có `automountServiceAccountToken: true` chỉ vì framework “có thể cần”; và không ép toàn bộ thành false nếu controllers thật sự cần API. Cần **policy as code theo công năng**, có exception rõ.

### 18.2. Những policy kiểm được bằng manifest

CI/admission có thể flag:

- Pod/Deployment không khai `serviceAccountName`, rơi vào `default` không kiểm soát.
- Pod không có use case Kubernetes API nhưng auto-mount token.
- Pod `automountServiceAccountToken: true` đi cùng SA `automountServiceAccountToken: false` trong namespace high trust.
- Role/ClusterRole dùng wildcard verbs/resources, `get/list/watch secrets`, `create pods`, `pods/exec` hay `bind/escalate/impersonate` không có exception.
- ClusterRoleBinding chọn group `system:serviceaccounts` hoặc RoleBinding cho `default` SA với quyền rộng.
- Người dùng không tin cậy có quyền tạo workload chọn privileged SA.
- App image từ untrusted registry hoặc chạy privileged/hostPath cùng high-privilege SA.
- Legacy SA token Secret mới được tạo ngoài migration exception.
- Pod mount projected token với audience không được approved; `subPath` token projection.
- Cloud Workload Identity annotation/label gắn nhầm SA hoặc principal rộng.

Linter của manifest chỉ biết **desired state**: RoleBindings ngoài repo, admission mutations, webhook injection, namespace grants hoặc cloud provider config có thể khác. Phải xem **effective Pod/RBAC/IAM** sau deploy.

### 18.3. Pseudocode policy kiểm identity

~~~text
for each workload Pod template:
  require namespace owner + security classification
  resolve serviceAccountName (including defaulting behavior)
  resolve SA automount + Pod automount precedence
  enumerate explicit serviceAccountToken projections and audiences
  if workload does not need Kubernetes API:
      require no automatic API token mount
  if external identity only:
      require approved external audience + verifier policy

  gather all RoleBindings/ClusterRoleBindings for SA and groups
  compute effective permissions for needed verbs/resources
  flag wildcard and credential-sensitive rights
  check Pod creator/controller can select privileged SA
  check Secret mounts, imagePullSecrets and cloud federation associations
  require owner-approved exceptions with expiry

after admission/deployment:
  compare effective SA, mounts and runtime token behavior
  check auth can-i positive/negative test where authorized
  emit PASS / FAIL / UNKNOWN with evidence and owner
~~~

Một hệ thống chưa thu thập đủ RBAC bindings không thể báo PASS chỉ vì YAML local có Role hẹp. Nếu dùng Gatekeeper/Kyverno/ValidatingAdmissionPolicy, phải biết version, object scope, dry-run/audit/enforce modes và quy tắc bỏ qua của cluster admins.

### 18.4. Review quyền đổi danh tính là review privilege escalation

Không chỉ review Role/Binding, mà còn:

- `create/update/patch pods` và Pod templates thông qua Deployments/Jobs.
- `patch serviceaccounts`, nhất là identity annotations và imagePullSecrets.
- `create rolebindings`, `escalate` hoặc `bind` RBAC permissions.
- `impersonate` users/groups/ServiceAccounts.
- `get secrets`, `pods/exec` và access tới nodes/kubelet.
- Namespace creation/labels cho service/workload identity associations.
- Admission webhook modifications và quyền tắt/bypass chính sách.

Người có quyền sửa một controller với SA mạnh có thể tạo code chạy dưới danh tính đó nếu không có release signing/provenance và admission policies.

### 18.5. Drift detection

Theo dõi thay đổi:

~~~text
deployment.spec.template.spec.serviceAccountName
deployment.spec.template.spec.automountServiceAccountToken
serviceaccount.automountServiceAccountToken
serviceaccount.annotations (đặc biệt cloud identity)
roles / clusterroles / rolebindings / clusterrolebindings
token-projection audiences and expiration
secret type kubernetes.io/service-account-token
pods/exec and pods/portforward grants
tokenreviews authorization
~~~

Ghi desired vs actual revision, identity của người đổi, affected Pods và approver. RoleBinding tăng quyền cho SA đang chạy **có tác động ngay** tới khả năng authorization của token hợp lệ, không nhất thiết cần redeploy. Vì vậy rollback change và alert phải nhanh, không chờ lịch release.

### 18.6. Audit không log credential

Security monitoring nên quan sát:

- API audit user `system:serviceaccount:namespace:name`, verb/resource/namespace, source IP và decision.
- Tần suất denied 403 và các API calls bất thường so với app baseline.
- SA token review/creation events theo permission và policy.
- ServiceAccount/RoleBinding/Pod template modifications.
- Cloud IAM token exchange/role assumption theo workload mappings.

Không cần log JWT payload hay Authorization header để đo activity. Correlate với Pod UID, workload digest, deployment version và runtime events; retention tuân quy định dữ liệu.

## 19. Lab A — Quan sát ServiceAccount và automount an toàn

### 19.1. Mục tiêu

Học viên nhận ra Pod sử dụng SA nào và token có được mount theo policy hay không **mà không đọc token**. Không cần create token, không cần tạo lỗ hổng, không cần quyền cluster-admin.

**Điều kiện:** namespace sandbox `identity-lab` do giảng viên/platform tạo sẵn, tài khoản có quyền đọc SA/Pods/Deployments. Nếu được phép tạo workload, chỉ dùng image lab đã ký/pin digest, Pod có no API privileges và Pod Security baseline. Nếu không có cluster, học viên review manifest và dự kiến evidence.

### 19.2. Chuẩn bị hai ServiceAccounts để so sánh

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: no-api
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-identity
  namespace: identity-lab
automountServiceAccountToken: true
~~~

Những SA này **chưa có RBAC rights** từ bài; nếu cluster có default RoleBindings khác phải kiểm. Giảng viên có thể triển khai hai Pods lab, Pod A dùng `no-api`/`automountServiceAccountToken: false`, Pod B dùng `api-identity` và auto-mount nếu mục đích là quan sát.

### 19.3. Kiểm SA và Pod field

~~~sh
# Read-only trong cluster lab.
kubectl -n identity-lab get sa no-api api-identity -o yaml
kubectl -n identity-lab get pods \
  -o custom-columns='POD:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken'
~~~

Quan sát không khai ở Pod field có thể kế thừa SA setting; xác nhận bằng volume names/mounts theo metadata.

### 19.4. Đọc volumes và mount path, không chạm bytes token

~~~sh
kubectl -n identity-lab get pod <LAB_POD_A> \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.projected.sources}{"\n"}{end}'

kubectl -n identity-lab get pod <LAB_POD_B> \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.projected.sources}{"\n"}{end}'
~~~

**Kỳ vọng có điều kiện:** Pod A không có kube-api-access projected token volume nếu không có explicit mount; Pod B thường có projected volume chứa SA token, CA/namespace metadata. Output chỉ là volume spec, không có JWT data. Nếu admission custom mutate, phải ghi actual state thay vì ép kết quả.

### 19.5. Bảng kiểm

| Kiểm | Pod A (no-api) | Pod B (api-identity) |
| --- | --- | --- |
| `serviceAccountName` | no-api | api-identity |
| SA automount | false | true |
| Pod override | false | không khai hoặc true |
| Default token volume | Không mong đợi | Thường có |
| SA RBAC rights | Chưa kết luận từ automount | Chưa kết luận từ automount |
| Có cần đọc raw token? | Không | Không |
| Khả năng gọi API | Phụ thuộc credential+RBAC+network | Phụ thuộc authn+RBAC+network |

### 19.6. Câu hỏi

1. SA `no-api` vẫn có Kubernetes identity dù không mount token không?
2. Nếu Pod field true nhưng SA field false thì precedence ra sao?
3. Nếu Pod A có explicit serviceAccountToken projection, có vi phạm kết luận "false = không credential" không?
4. Tại sao SECRETS 0 của SA B không chứng minh token không tồn tại?
5. Việc Pod B mount token có tự đồng nghĩa nó được list Secrets không?

**Đáp án:** (1) Có. (2) Pod true override. (3) Có, explicit projection vẫn có thể inject. (4) Bound TokenRequest không cần Secret. (5) Không; authorization phụ thuộc RBAC và các controls khác.

### 19.7. PASS và cleanup

PASS khi học viên ghi đúng SA và token mounts dựa metadata, phân biệt quyền API với token presence, không đọc/in credential. Nếu có workloads lab do mình tạo, cleanup chỉ bằng change process của sandbox owner; không delete namespace/SA dùng chung.

## 20. Lab B — Kiểm chứng RBAC least privilege bằng `auth can-i`

### 20.1. Mục tiêu

Cho ServiceAccount `metadata-reader`, người học xác minh **được GET đúng một ConfigMap** nhưng **không được đọc Secret hay tạo Pod**, không phát hành/copy bất cứ bearer token nào. Mục tiêu học kỹ năng đối chiếu **identity → verb → resource → namespace → resourceName**, không phải tìm cách vượt RBAC.

### 20.2. Dữ liệu lab và nguyên tắc an toàn

- Namespace `identity-lab` và SA/Role/RoleBinding ở mục 8 đã có hoặc được platform tạo sẵn.
- ConfigMap `public-settings` chỉ chứa dữ liệu giả không nhạy cảm.
- Không yêu cầu tạo production Secret, cấp cluster-admin hoặc impersonate người dùng ngoài scope.
- Người kiểm tra có quyền impersonate SA trong namespace sandbox **hoặc** được giảng viên cung cấp kết quả `SubjectAccessReview` đã được redacted.

### 20.3. Ma trận quyền dự kiến

| Identity | Verb | Resource | Namespace | Tên | Kết quả |
| --- | --- | --- | --- | --- | --- |
| metadata-reader | get | configmaps | identity-lab | public-settings | yes |
| metadata-reader | get | configmaps | identity-lab | other-settings | no |
| metadata-reader | list | configmaps | identity-lab | mọi tên | no |
| metadata-reader | get | secrets | identity-lab | bất kỳ | no |
| metadata-reader | create | pods | identity-lab | mới | no |
| metadata-reader | patch | deployments.apps | identity-lab | bất kỳ | no |
| metadata-reader | get | configmaps | prod | public-settings | no |

**Giả định:** chỉ tồn tại đúng binding ở mục 8 và không có extra grants. Nếu results khác dự kiến, không vội “sửa” bằng grant/revoke production; cần kiểm RoleBindings khác, cluster-wide group grants, additional authorizers và impersonation permissions.

### 20.4. Lệnh kiểm không tạo hoặc đọc resource

~~~sh
# CHỈ người có quyền impersonate tương ứng; không lấy contents.
kubectl auth can-i get configmaps \
  --resource-name=public-settings \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader

kubectl auth can-i get configmaps \
  --resource-name=other-settings \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader

kubectl auth can-i list configmaps \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader

kubectl auth can-i get secrets \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader
~~~

Trong một số clusters, impersonation phải có user/groups permissions phù hợp; nếu không được, test sẽ fail vì caller chưa được impersonate. Không cấp thêm quyền cho cá nhân chỉ để bài học PASS; review manifest và nhờ platform chạy được phép.

### 20.5. Review việc đổi RoleBinding

Giả sử có một RoleBinding mới gán SA vào ClusterRole `edit` trong namespace. Hỏi:

1. Quyền effective có tăng dù Role `read-one-configmap` không đổi?
2. Vì sao quyền create Pods có thể cho truy cập Secrets/SA quyền cao hơn trong namespace?
3. Có cần xóa Role `read-one-configmap` mới bảo vệ được SA không?
4. Hệ thống nên alert khi subject SA được bind một Role/ClusterRole mới không?

**Hướng giải:** RBAC additive; quyền tăng theo binding mới. Gỡ grant vượt nhu cầu và review Pod creation/access, không chỉ sửa Role hẹp cũ. Alert theo SA subject, group và ClusterRoleBinding scope.

### 20.6. Quy trình ghi evidence

~~~text
Test ID: RBAC-LAB-B
SA subject: system:serviceaccount:identity-lab:metadata-reader
Checked by: authorized reviewer / dry-run policy analysis
Role/Binding revision:
Action: get configmaps/public-settings in identity-lab
Expected: allowed
Observed: yes/no/unknown
Negative test: get secrets
Expected: denied
Observed: yes/no/unknown
Other grants/authorizers checked: yes/no/unknown
No tokens exported: yes
~~~

### 20.7. Điều kiện PASS

Học viên chứng minh hoặc giải thích đúng ma trận **positive/negative permissions**, hiểu quyền rộng do bindings khác, và không tiết lộ credential. Nếu không có quyền impersonation, PASS cho phần **manifest/policy review**, đánh dấu runtime authorization test `UNKNOWN` thay vì bịa output.

## 21. Lab C — Thiết kế projected token và xác minh audiences **không dùng token thật**

### 21.1. Mục tiêu

So sánh ServiceAccount token mặc định cho Kubernetes API với một explicit token chỉ dành cho secret broker. Phân biệt `audience`, `expirationSeconds`, client token rotation và verifier behavior khi Pod bị xóa, không cần phát hoặc in JWT.

### 21.2. Bài tập review manifest

Học viên xem hai configs:

~~~yaml
# MẪU 1: API client cần Kubernetes API.
spec:
  serviceAccountName: metadata-reader
  automountServiceAccountToken: true
~~~

~~~yaml
# MẪU 2: Broker-only workload.
spec:
  serviceAccountName: broker-client
  automountServiceAccountToken: false
  volumes:
    - name: broker-token
      projected:
        sources:
          - serviceAccountToken:
              audience: secret-broker.example.test
              expirationSeconds: 3600
              path: token
~~~

Đây là **fragments** không thể apply nguyên trạng; muốn chạy cần Pod/container, volumeMounts, SA, image và broker thật. Kết luận:

- Mẫu 1: kubelet thường tạo token projection cho API server, Pod app có credential nếu automount.
- Mẫu 2: không tự gắn default API token nhưng vẫn project một **explicit** token cho broker.
- Token ở mẫu 2 không nên được API server chấp nhận nếu không có audience API server phù hợp.
- Broker phải xác minh `aud`, issuer, signature, subject và policy, không chỉ nhìn trường `sub`.
- Cả hai token nên ngắn hạn, cần client reload khi kubelet cập nhật.

### 21.3. Bốn tình huống verifier mô phỏng

| Kịch bản | Kết quả đúng |
| --- | --- |
| JWT đúng issuer/signature/exp nhưng `aud` là kube-apiserver, gửi cho broker chỉ nhận `secret-broker.example.test` | **DENY** vì audience mismatch |
| Token audience broker đúng nhưng subject SA không trong allowlist | **DENY** bởi broker authorization |
| Token broker đúng mọi claims, Pod tồn tại | Có thể authenticate; secret access còn phụ thuộc policy riêng |
| Token signature/exp vẫn hợp lệ nhưng bound Pod đã bị xóa, broker chỉ verify offline JWT | Có thể còn được accept; cần TokenReview/live lifecycle check nếu policy yêu cầu revoke ngay |

**Không coi “đã authenticate” là “được đọc mọi secrets”.** Authentication quyết định caller identity; authorization của broker còn quyết định secret path/actions.

### 21.4. Giả lập rotation bằng timeline

~~~text
T0      Kubelet project token A, exp T0+60 phút (giả định)
T0+45   Kubelet đã/đang chuẩn bị rotate A -> B theo policy
T0+59   App vẫn cache A, một số requests có thể còn thành công
T0+61   App dùng A cũ -> 401, dù projected file đã có B
Fix     App/library reload từ projected mount, không dùng subPath file
~~~

Times chỉ minh họa; kubelet thường cố refresh khi token già hơn một tỷ lệ thời hạn hoặc 24 giờ theo implementation, không hứa chính xác mốc 45 phút trong mọi cluster.

### 21.5. Rubric bài C

| Tiêu chí | Điểm |
| --- | ---: |
| Phân biệt default và explicit token projection | 2 |
| Issuer/subject/audience/expiry validation đúng | 3 |
| Phân biệt offline JWT với TokenReview lifecycle | 2 |
| Client rotation/subPath failure được nhận diện | 2 |
| Không yêu cầu lộ token trong lab | 1 |
| **Tổng** | **10** |

## 22. Lab D — Tabletop: token lộ qua logs và RBAC bị cấp quá rộng

### 22.1. Bối cảnh giả định

Một tổ chức có namespace `billing-prod` với Deployment `invoice-api`, SA `invoice-writer`. Dữ liệu incident mô phỏng:

~~~text
09:10 UTC — Release mới bật verbose HTTP debug logs.
09:13 UTC — App process logged Authorization header containing a bearer JWT.
09:14 UTC — Logs shipped to central observability backend.
09:19 UTC — Kubernetes audit: invoice-writer identity called list secrets.
09:20 UTC — Security review: ClusterRoleBinding gave invoice-writer broad permissions.
09:21 UTC — App has image digest D, serviceAccountName invoice-writer.
09:24 UTC — Pod still running, JWT exp 10:13 UTC, cloud federation unknown.
~~~

Các dữ kiện là **giả định và không có token thật**. Không tái hiện bằng cách log Authorization header.

### 22.2. Nhiệm vụ theo vai trò

**App owner:** xác định debug middleware, phiên bản phát hành và đường redact. **Platform/SRE:** xác định effective SA/RBAC/mounts và cách cô lập workload không phá SLO. **Security:** xác định những người/hệ thống có quyền đọc logs, audit unauthorized API calls và credential copies. **Cloud team:** kiểm downstream IAM token exchange và revoke sessions nếu có.

### 22.3. Câu hỏi điều tra

1. Token bị lộ trong log có nguy hiểm ngay cả khi JWT được project ngắn hạn không?
2. Tại sao phải xác định `aud` và `exp` nhưng không in raw token?
3. Tại sao `list secrets` trong audit đáng chú ý nếu app chỉ cần đọc ConfigMap?
4. RoleBinding/ClusterRoleBinding nào cấp quyền rộng, có thể bị thêm lúc nào?
5. Có cần tắt ngay toàn bộ app/namespace không? Điều kiện quyết định là gì?
6. Xóa Pod có đủ revoke mọi downstream credentials/cloud sessions không?
7. Những snapshots/backups/log replicas nào có thể chứa token đã bị lộ?
8. Nếu JWT bị broker offline verify, thời gian còn nguy cơ là gì?
9. Có bằng chứng API operation thực sự thành công/đọc Secret hay mới chỉ request không?
10. Các kiểm soát lâu dài nên triển khai ở app, admission, RBAC và observability layer?

### 22.4. Đáp án/định hướng

Giữ evidence IDs và thời điểm, không công bố token; khóa debug header logging; thu hẹp RoleBindings/bindings phạm vi rộng; đánh giá xóa/recreate Pod và SA/credential lifecycle theo incident commander; audit các API calls bất thường; kiểm broker/cloud sessions, rotate Secrets thực sự bị truy cập; xem log retention/access controls. Sau containment cần test token redaction, RBAC positive/negative, runtime automount, monitoring và deployment approvals.

### 22.5. Rubric bài D

| Tiêu chí | Điểm |
| --- | ---: |
| Bảo toàn evidence mà không tiết lộ token | 2 |
| Phân biệt authentication/authorization và audit | 2 |
| Đúng scope revoke/role reduction/Pod lifecycle | 2 |
| Kiểm cloud/broker downstream sessions | 2 |
| Fix app logging + policy regression tests | 2 |
| **Tổng** | **10** |

### 22.6. Điều kiện PASS chung cho bốn bài lab

Không lab nào yêu cầu tạo long-lived token, in JWT, mount Docker socket, tăng cluster RBAC hoặc khai thác application. Nếu environment không hỗ trợ một bước, học viên ghi `UNKNOWN`/`NOT EXECUTED` cùng nguyên nhân và thực hiện manifest review. **Không tạo evidence giả** để đáp ứng rubric.

## 23. Runbook ứng phó khi nghi ServiceAccount token đã bị lộ

### 23.1. Tình huống kích hoạt

- DLP/log scanner phát hiện bearer JWT trong log, trace, CI artifact hoặc repository.
- Kubernetes audit cho thấy SA gọi APIs ngoài hành vi baseline: `get/list secrets`, `create pods`, `patch rolebindings`.
- Runtime alert phát hiện process/app bất thường đọc mounted token hoặc gửi requests tới control plane.
- Một Pod bị RCE, image digest không khớp approval, hostPath/runtime socket bị lạm dụng.
- Secret broker/cloud IAM nhận identity token exchange từ nguồn không mong đợi.
- Namespace/SA/RoleBinding bị thay để cấp quyền cao.
- Legacy ServiceAccount token Secret xuất hiện ngoài migration exception.

Các dấu hiệu cần triage; **không coi một request 403 hay file token tồn tại là bằng chứng token đã bị đánh cắp**.

### 23.2. Giai đoạn 1 — Xác minh và xác định phạm vi

1. Xác định cluster, namespace, SA, Pod UID, Deployment, image digest, runtime/node và time window.
2. Xác định loại token: projected Pod-bound, explicit audience hoặc legacy Secret token.
3. Ghi **claims/meta theo nguồn đáng tin đã được redact**, không sao chép raw JWT vào ticket.
4. Xác định intended `iss`/`aud`/`exp` và resource/action quyền RBAC effective.
5. Phân tích audit API calls theo SA username, verb, namespace, resource, object và source network.
6. Tìm nơi token có thể đã được sao chép: app logs, CI artifacts, telemetry, snapshots, pod filesystem.
7. Kiểm RoleBindings/ClusterRoleBindings và quyền create/edit Pods/SA của các actors khác.
8. Nếu có broker/cloud federation, xác định downstream credentials, session lifetime và access logs.
9. Phân biệt **token exposure**, **token use**, **successful unauthorized action** và **data compromise** — bốn mức bằng chứng khác nhau.

### 23.3. Giai đoạn 2 — Containment không làm mất bằng chứng

Biện pháp tùy rủi ro và thay đổi được phê duyệt:

| Biện pháp | Tác dụng | Lưu ý |
| --- | --- | --- |
| Gỡ RoleBinding/ClusterRoleBinding rộng | Giảm quyền token còn hợp lệ khi gọi Kubernetes API | Có thể làm app lỗi nếu cấp ban đầu bị dùng thực; chọn scope nhỏ và canary |
| Tắt logging raw token | Ngăn thêm copies | Không xóa bằng chứng chưa bảo quản |
| Delete/recreate Pod bound token | Làm bound token cũ không còn hợp lệ với kube-apiserver theo lifecycle | Có thể có grace behavior; check consumers, workload availability và offline verifiers |
| Revoke/replace manually-created legacy token Secret | Thu hồi token dài hạn khi có hỗ trợ | Kiểm toàn bộ consumers trước, quản lý outage |
| Tắt suspicious API/ingress/egress path | Hạn chế lạm dụng | Không thay RBAC/credential revocation, lưu flow evidence |
| Disable/rotate broker sessions or cloud IAM credentials | Thu hẹp downstream impact | Token exchange có thể đã tạo credentials độc lập |
| Đổi/giảm quyền SA, namespace/Pod creation | Ngăn privilege reuse | Không xóa tùy tiện SA dùng chung |
| Quarantine suspicious image/workload | Giảm tiếp tục lộ credential | Phối hợp IR để preserve volatile evidence và SLO |

**Không mặc định “xóa Pod = token bị vô hiệu ngay ở mọi external OIDC verifier”.** Khi verifier chỉ kiểm offline JWT, token vẫn có thể được chấp nhận đến expiry. Cần TokenReview/live checking hoặc revoke downstream credentials theo thiết kế.

### 23.4. Giai đoạn 3 — Điều tra tác động

- API audit: requests thành công hay bị deny, object names, response codes, impersonation và source addresses.
- Secrets: những Secrets thực tế có thể bị truy cập, credential nào cần rotate và systems nào bị ảnh hưởng.
- Kubernetes changes: Deployments, RBAC, admission policies, Pod specs, NetworkPolicies, image pulls.
- Runtime: process exec, outgoing network connections, image provenance và node/host privilege paths.
- External brokers: identity token exchanges, secret issue/consumption, revocation status.
- Cloud IAM: assumed roles, tokens issued, API actions, bucket/KMS/data access.
- Logs/CI: token copies, người có quyền đọc, retention và backup/snapshot sources.

Đánh giá rủi ro dựa **effective rights tại thời điểm incident**, không chỉ policy hiện tại sau sửa. Một attacker có thể đã đọc dữ liệu trước khi RoleBinding bị tháo; giảm quyền về sau không khôi phục confidentiality của Secrets đã mất.

### 23.5. Giai đoạn 4 — Khôi phục và phòng ngừa

1. Sửa lỗ hổng app/sidecar/CI dẫn tới lộ token.
2. Áp SA riêng cho workload, giảm tối đa RBAC và automount false nếu không cần API.
3. Chuyển legacy credentials sang projected TokenRequest/federation phù hợp.
4. Bật log header redaction; kiểm CI image layers, traces, metrics và secret handling.
5. Kiểm client rotation và expiration behavior; không thêm token long-lived để tránh downtime.
6. Kiểm privileged Pods, hostPath, runtime socket, pod creation permissions và namespace boundaries.
7. Thiết lập workload identity/RoleBinding drift alerts và periodic access reviews.
8. Chạy lại positive/negative authorization checks trên môi trường được phép.
9. Rollout app dưới image digest đã approved, monitor SLO, audit và downstream IAM.

### 23.6. Điều kiện đóng incident

Không đóng chỉ vì một token đã hết hạn. Hỏi:

- Tất cả SA/Pod/bound token và legacy credentials liên quan đã được xử lý đúng scope?
- RBAC grants vượt nhu cầu đã được tháo và test?
- Không còn raw credential trong logs/CI/artifacts theo retention/incident policy?
- Downstream cloud IAM/broker credentials đã revoke/rotate nếu cần?
- Bằng chứng về successful access/data compromise đã được phân loại?
- Workload vẫn đạt SLO với least privilege và token refresh?
- Owner, incident RCA, corrective actions, deadline và monitoring đã đầy đủ?

### 23.7. Mẫu phiếu incident

~~~text
INCIDENT: WORKLOAD SERVICEACCOUNT TOKEN
UTC start / detection time:
Cluster / namespace / Pod UID / workload / image digest:
ServiceAccount username:
Token type: bound projected / explicit audience / legacy Secret / unknown
Audience, issuer, expiry (redacted metadata only):
Token value stored in ticket? NEVER
Suspected exposure source:
Observed Kubernetes API operations:
Actual permissions during incident (RBAC snapshots):
Data/Secrets potentially accessed:
Cloud/broker token exchanges:
Evidence references and retention owner:

Containment and approvals:
  RBAC narrowed:
  Pod/ServiceAccount/legacy token lifecycle action:
  Broker/cloud sessions revoked:
  App log redaction:
  Network/isolation change:
  Availability and rollback risks:

Validation:
  Authorized API action still works:
  Forbidden API action denied:
  New token projection/rotation verified:
  Audit shows no abnormal access:
  Cloud/broker access reviewed:

Root cause / owner / due date / follow-up:
~~~

## 24. Những ngộ nhận về ServiceAccount và token

| Ngộ nhận | Thực tế |
| --- | --- |
| “ServiceAccount là user đăng nhập Kubernetes.” | SA là workload principal; user interactive có thể dùng IdP/cert/exec plugin khác. |
| “ServiceAccount name là Linux UID.” | Kubernetes API principal khác process UID, capabilities và filesystem permissions. |
| “Pod có token là chắc chắn có quyền admin.” | Token xác thực danh tính; RBAC quyết định permissions. |
| “Pod không khai SA nghĩa không có SA.” | Thường được gắn ServiceAccount `default` trong namespace. |
| “SA `default` luôn không có quyền.” | Admin/Helm chart/RoleBinding có thể cấp quyền cho default. |
| “Kubernetes ServiceAccount chỉ có một cho toàn cluster.” | SA là namespaced object, principal gắn namespace/name. |
| “Mỗi container trong Pod có serviceAccountName độc lập.” | ServiceAccount được khai ở Pod level; trust boundary chung cần xét. |
| “Tắt automount xóa RBAC và identity.” | Không; nó giảm token mount, không xóa SA/RoleBindings. |
| “Pod automount false chắc chắn không có token ở path nào.” | Explicit projection hoặc Secret mount khác có thể tồn tại. |
| “SA false luôn override Pod true.” | Pod field có precedence nếu cả hai khai. |
| “Thấy SECRETS 0 nghĩa Pod không thể có SA token.” | Projected TokenRequest token không cần long-lived Secret. |
| “Kubelet projected token được lưu vào Kubernetes Secret.” | Thường không; được yêu cầu qua TokenRequest và mount runtime. |
| “JWT payload được base64 nên attacker không đọc được.” | JWT payload không được mã hóa bí mật; raw token là bearer credential. |
| “Chỉ cần decode JWT là đã xác minh.” | Phải verify signature, issuer, audience, expiry, bound object/policy. |
| “Audience là danh tính của user.” | Audience là intended recipient, khác `sub`. |
| “Token của kube-apiserver dùng được ở mọi broker nếu JWT hợp lệ.” | Broker phải enforce intended audience và subject policy. |
| “JWT có exp tương lai nghĩa Pod vẫn tồn tại.” | Offline JWT không kiểm bound object lifecycle; TokenReview có thể. |
| “Pod bị xóa là tất cả external verifiers lập tức revoke token.” | Offline verifiers có thể tin token đến expiry; downstream sessions độc lập. |
| “Token projection không bao giờ cần rotation.” | Kubelet refresh; client phải reload file, không cache vĩnh viễn. |
| “Mount token bằng subPath vẫn luôn refresh.” | subPath projection có thể không nhận updates. |
| “Token TTL càng ngắn càng an toàn không có trade-off.” | Quá ngắn gây availability/rotation failures; dùng policy phù hợp. |
| “Long-lived Secret token là mặc định Kubernetes mới.” | Kubernetes hiện đại ưu tiên projected short-lived tokens. |
| “Secret token thủ công luôn được dọn như legacy auto-generated.” | Cleanup behavior khác, phải kiểm loại và version. |
| “RoleBinding và ClusterRoleBinding có cùng scope.” | RoleBinding cấp ở namespace; ClusterRoleBinding có phạm vi cluster. |
| “RBAC rules sau ghi đè rules trước.” | RBAC allow grants cộng dồn; phải xem tất cả bindings. |
| “Role get ConfigMap cho phép list Secrets.” | Không; verbs/resources/namespaces là các trục độc lập. |
| “resourceNames giới hạn mọi verbs tuyệt đối.” | Cần xét list/watch field selector và create semantics. |
| “Quyền view luôn cho đọc Secrets.” | Built-in view thường không cho xem Secrets. |
| “Quyền edit vô hại vì không sửa RoleBindings.” | Có thể đọc Secrets/tạo Pods dùng SAs mạnh, tạo escalation paths. |
| “User không get secrets thì không lấy được Secret.” | Có thể có quyền create Pods mount Secret hoặc exec workload khác. |
| “Pod non-root khiến token quyền cao không còn nguy hiểm.” | Bearer token vẫn dùng được bởi non-root process có quyền đọc. |
| “NetworkPolicy deny egress loại bỏ cần least RBAC.” | Token copy có thể dùng ở nơi khác; policies có exception. |
| “imagePullSecrets và API token là một.” | Registry pull credential khác Kubernetes SA JWT. |
| “K8s ServiceAccount token luôn là cloud IAM role credential.” | Cloud federation/trust mapping cần cấu hình riêng. |
| “Thêm cluster-admin sửa được 401.” | 401 là authentication; cluster-admin là authorization grant và rất nguy hiểm. |
| “Mọi 403 chứng tỏ app hỏng.” | 403 cho unapproved operation có thể là đúng policy. |
| “kubectl auth can-i --list là quyền của Pod.” | Mặc định nó kiểm current kubectl user; dùng impersonation có phê duyệt. |
| “kubectl create token chỉ in metadata.” | Nó tạo/in bearer credential thật ra stdout. |
| “Để debug phải cat projected token.” | Có thể inspect mount và `can-i` mà không xem raw token. |
| “TokenReview authenticated=true tự cho app đọc mọi secret.” | Broker vẫn phải authorize action/path theo policy riêng. |
| “RoleBinding cho một SA an toàn nếu namespace label có thể bị bất kỳ ai sửa.” | Cloud/policy trust bindings có thể bị spoof, cần protected labels/annotations. |
| “Tắt logging xóa được tất cả copies token đã lộ.” | CI artifacts, old logs, backups và screenshots vẫn có thể giữ copies. |
| “Đổi Pod SA live không cần rollout.” | Pod identity thường không đổi trực tiếp; cập nhật template tạo Pods mới. |
| “Một chữ ký image tốt bảo đảm SA/RBAC tốt.” | Supply-chain artifact trust khác runtime identity/authorization. |

## 25. Bốn mươi lăm câu hỏi ôn tập có giải thích

**1. Kubernetes ServiceAccount là gì?**  
Là API object namespaced đại diện cho danh tính workload/processes chạy trong Pod khi xác thực với Kubernetes API và các hệ thống có trust phù hợp.

**2. ServiceAccount khác Linux UID thế nào?**  
SA là Kubernetes API principal; UID là process/filesystem identity. Pod non-root không tự khiến token RBAC quyền cao trở nên vô hại.

**3. ServiceAccount mặc định của Pod là gì?**  
Thường là `default` trong namespace nếu `serviceAccountName` không khai. Admission/controller cụ thể có thể có policy bổ sung.

**4. Username của một SA có dạng nào?**  
`system:serviceaccount:<namespace>:<name>`, ví dụ `system:serviceaccount:identity-lab:metadata-reader`.

**5. Một Pod có nhiều ServiceAccounts cho từng container không?**  
Trong mô hình thông dụng, `serviceAccountName` đặt ở Pod level. Explicit token mounts có thể giới hạn containers nhận credential nhưng không tạo Pod SA độc lập cho từng container.

**6. ServiceAccount token có tự cho phép đọc Secrets không?**  
Không. Token dùng xác thực; RBAC và các authorization controls quyết định quyền đọc Secrets.

**7. `automountServiceAccountToken` khai ở đâu?**  
Ở ServiceAccount hoặc Pod spec; Pod setting có precedence khi cả hai được khai.

**8. `automount: false` có xóa RoleBindings của SA không?**  
Không. Nó chủ yếu tránh tự mount API token vào containers; grants vẫn tồn tại.

**9. Nếu Pod field true và SA field false, điều gì xảy ra?**  
Pod thường override và cho phép automatic token mount. Muốn enforce no-mount phải có admission/baseline policies.

**10. Vì sao một SA `SECRETS 0` vẫn có thể cấp token cho Pod?**  
Projected TokenRequest token được kubelet cấp runtime, không yêu cầu auto-generated long-lived token Secret.

**11. TokenRequest khác legacy Secret token ra sao?**  
TokenRequest thường time-limited, bound to Pod/object và có audience; legacy Secret token thường dài hạn/khó rotate.

**12. Token dùng bearer authentication nghĩa gì?**  
Ai sở hữu giá trị token hợp lệ có thể thử mạo danh principal đó với đối tượng chấp nhận token; vì vậy raw token phải được bảo vệ như Secret.

**13. Base64url trong JWT có phải encryption?**  
Không. Payload có thể decode; bảo mật token dựa vào chữ ký/issuer/expiry/audience và quản lý giữ kín credential.

**14. `iss` và `sub` thể hiện điều gì?**  
`iss` là issuer/trust domain, `sub` là principal (thường SA namespace/name). Hai clusters có SA trùng tên không mặc định cùng trust.

**15. Vì sao cần xác minh `aud`?**  
Để token chỉ được chấp nhận bởi hệ thống được chỉ định; tránh token của kube-apiserver bị broker/ứng dụng khác chấp nhận sai.

**16. `exp` là gì?**  
Thời điểm hết hạn của token theo timestamp; client/verifier phải kiểm cùng `nbf` và issuer/signature.

**17. Projected token mặc định sống bao lâu?**  
Thường requested duration khoảng một giờ trong nhiều Kubernetes versions; actual lifetime phụ thuộc token/API server policy. Đọc `exp` bằng phương tiện bảo mật được phê duyệt nếu thật sự cần, không paste token vào site công khai.

**18. Kubelet có rotate token không?**  
Có với projected ServiceAccount token; app phải đọc file được refresh hoặc dùng client library hỗ trợ rotation.

**19. Tại sao dùng `subPath` cho token projection là rủi ro?**  
File mounted bằng subPath có thể không nhận cập nhật từ projected volume, làm app giữ token cũ và nhận 401.

**20. Một Pod bị xóa thì token bound Pod còn hiệu lực không?**  
Kube-apiserver có thể invalid token dựa object lifecycle, có thể có grace semantics. Offline JWT relying party không tự biết Pod đã bị xóa trước `exp`.

**21. TokenReview có tác dụng gì?**  
Để API server xác minh một bearer token theo issuer/signature/audience/lifecycle và trả authentication result cho verifier được cấp quyền.

**22. TokenReview trả authenticated=true có tự cấp quyền secret broker không?**  
Không. Broker vẫn phải kiểm secret path/action authorization cho authenticated workload identity.

**23. Khi nào dùng offline JWKS validation thay TokenReview?**  
Khi phù hợp scaling/trust/latency nhưng chấp nhận rủi ro không thấy bound object revocation trước exp, có policy bù và xác minh issuer/audience chặt.

**24. `Role` và `ClusterRole` khác gì?**  
Role là namespaced rules; ClusterRole có thể chứa cluster-scoped rules hoặc dùng lại qua RoleBinding/ClusterRoleBinding.

**25. `RoleBinding` và `ClusterRoleBinding` khác gì?**  
RoleBinding cấp permissions trong namespace của nó; ClusterRoleBinding có thể cấp theo phạm vi toàn cluster.

**26. RBAC có deny rules để override allow không?**  
RBAC thường allow-additive. Một grant khác có thể mở rộng quyền dù Role bạn vừa kiểm rất hẹp.

**27. Vì sao `resourceNames` hữu ích khi đọc ConfigMap?**  
Nó giới hạn `get` tới tên cụ thể; nhưng cần hiểu các giới hạn cho `list`/`watch`/`create` theo API semantics.

**28. Tại sao `get secrets` nguy hiểm dù chỉ read?**  
Secret có thể chứa credentials; đọc nó là khả năng lấy thông tin xác thực để đi tới hệ thống khác.

**29. Vì sao người có `create pods` có thể nâng quyền gián tiếp?**  
Họ có thể chạy Pod dùng SA/Secret nhạy cảm trong namespace nếu admission/RBAC không ngăn lựa chọn đó.

**30. Quyền `pods/exec` có liên quan token không?**  
Có. Người có exec vào Pod có thể đọc mounts/credential từ process nếu permissions cho phép; cần audit và least privilege.

**31. `kubectl auth can-i --list` mặc định kiểm ai?**  
Current `kubectl` user/context, không phải Pod SA. Với SA phải impersonate có quyền hoặc dùng authorization review phù hợp.

**32. Vì sao không nên chạy `kubectl create token` để debug tùy tiện?**  
Vì lệnh xuất bearer credential thật ra stdout, dễ lộ qua terminal logs/screenshots/CI; dùng auth can-i và metadata review khi có thể.

**33. Vì sao HTTP 401 khác 403?**  
401 thường liên quan authentication token/issuer/aud/expiry, còn 403 thường authorization denied sau khi identity được nhận. Kiểm proxy/API response context.

**34. Khi app nhận 401 sau thời gian chạy dài, nên kiểm gì?**  
Token projection rotation, file cache, subPath, API client refresh và clock skew; không tạo long-lived token để chữa nhanh.

**35. ImagePullSecret có phải ServiceAccount token không?**  
Không. Registry pull credential phục vụ kubelet lấy image; Kubernetes API bearer token có audience/identity và RBAC riêng.

**36. Kubernetes RBAC có tự cấp AWS S3/GCS/Blob permissions không?**  
Không. Cloud IAM/workload identity federation là trust/policy khác; SA có thể là một input nhưng cần association/IAM riêng.

**37. Nếu dùng GKE/EKS/AKS workload identity, còn cần least privilege không?**  
Có. Short-lived federation loại bỏ static keys nhưng cloud role quá rộng vẫn nguy hiểm khi Pod bị compromise.

**38. NetworkPolicy egress deny có thay RBAC không?**  
Không. Pod token đã bị copy có thể được dùng từ nơi khác; node/host traffic có exception; phải hạn chế rights gốc.

**39. Khi nào nên dùng `automountServiceAccountToken: false`?**  
Khi container không cần Kubernetes API credential; vẫn kiểm explicit projections, cloud identity và Pod creation permissions.

**40. Service mesh mTLS/SPIFFE identity có luôn là Kubernetes API token không?**  
Không. SVID/cert và SA JWT có thể liên quan trust bootstrap nhưng là credential types/permissions khác.

**41. Vì sao sidecar cùng Pod có thể ảnh hưởng SA token?**  
Pod chia sẻ ServiceAccount; auto-token mounts thường tới containers có liên quan và sidecar compromise có thể khai thác credential nếu đọc được.

**42. Tại sao một RoleBinding cho `default` có blast radius rộng?**  
Mọi Pod không chỉ định SA trong namespace thường dùng `default` và có thể nhận quyền đó.

**43. Khi token bị log, xóa Pod có đủ không?**  
Không chắc. Xem log copies, broker offline checks, IAM sessions, legacy credentials, Secrets đã bị đọc và downstream revocation.

**44. Bằng chứng tốt để xác định SA có quyền quá mức là gì?**  
Tổng hợp Role/ClusterRole/Bindings/groups, policy revisions, `auth can-i` đúng subject với reviewer được quyền, và Kubernetes audit behavior có thời điểm.

**45. Mục tiêu cuối cùng của bảo vệ ServiceAccount là gì?**  
Mỗi workload có đúng identity/credential và **chỉ** những permissions cần thiết, credential ít lộ, có hạn/audience phù hợp, dễ monitor/revoke, không tạo đường escalation từ một Pod sang cluster hoặc cloud.

## 26. Checklist production readiness: ServiceAccount và token

### 26.1. Inventory và lựa chọn danh tính

- [ ] Mọi Deployments/Jobs/CronJobs/Pods có owner, namespace, image digest và ServiceAccount thực được xác minh.
- [ ] Có danh sách workloads **cần** Kubernetes API; những workload không cần không nhận token mặc định theo policy.
- [ ] Workload có quyền khác nhau dùng ServiceAccount riêng thay vì một SA shared rộng.
- [ ] ServiceAccount `default` không được cấp quyền rộng; người tạo Pod không dùng implicit default ngoài chính sách.
- [ ] Pod/SA `automountServiceAccountToken` có precedence đúng, được admission enforce khi cần.
- [ ] Explicit serviceAccountToken projections đã inventory theo audience, mount path, expiration và containers.
- [ ] Không có non-API Pod dùng `automount: true` vì một Helm chart mặc định mà chưa review.
- [ ] Không có ServiceAccount không chủ quản hoặc không có workload nhưng vẫn giữ high privileges ngoài lifecycle policy.
- [ ] Phân biệt API identity, registry pull identity, cloud IAM và service mesh identity trong sơ đồ hệ thống.
- [ ] Các cloud workload identity annotations/labels được bảo vệ bằng RBAC/admission và owner approval.

### 26.2. Token lifecycle và secret hygiene

- [ ] Pod dùng TokenRequest/projected bound tokens ngắn hạn nếu cần Kubernetes API.
- [ ] Legacy ServiceAccount token Secrets được inventoried/migration planned và chỉ giữ nếu có ngoại lệ chính đáng.
- [ ] Token issuer, audiences, requested expiration và kubelet rotation được hiểu đúng theo cluster version.
- [ ] App dùng Kubernetes API client có TLS CA verification và reload projected token.
- [ ] Không mount projected token file qua `subPath` làm mất update.
- [ ] Không copy token vào ENV, Dockerfile, Git, ConfigMap, CI logs, app logs, traces hoặc artifacts.
- [ ] Token mount chỉ dành cho containers cần dùng, file permissions/non-root compatibility được kiểm.
- [ ] Không dùng `insecure-skip-tls-verify`, `verify=False` hoặc HTTP plaintext để gửi bearer token.
- [ ] Authorization headers/JWT/TokenReview bodies được redacted ở application/gateway/telemetry.
- [ ] JWT verifier kiểm `iss`, `aud`, `exp`, `nbf`, signature và subject allowlist đúng.
- [ ] Với yêu cầu revoke theo Pod lifecycle, đã xem TokenReview/live validation hoặc các cơ chế bù cho offline JWT.
- [ ] Bearer token copies/log retention và downstream cloud/broker credentials có documented revocation strategy.
- [ ] Không có manually-created long-lived SA token chưa có owner, expiry exception hoặc rotation plan.

### 26.3. Kubernetes RBAC least privilege

- [ ] Quyền mỗi SA được mô tả bằng apiGroup/resource/subresource/verb/namespace/resourceNames cụ thể.
- [ ] Chỉ cấp `get` cho resource name cụ thể khi app không cần `list`/`watch`.
- [ ] Không cấp `get/list/watch secrets` nếu không có use case được phê duyệt.
- [ ] Không cấp `create pods`, `pods/exec`, `pods/portforward`, `tokenreviews` cho app thông thường nếu không cần.
- [ ] Không có RoleBinding `cluster-admin` hoặc ClusterRoleBinding rộng cho workload SA.
- [ ] Review tất cả RoleBindings/ClusterRoleBindings/group grants, không chỉ Role cùng tên.
- [ ] Xem quyền `impersonate`, `bind`, `escalate` và RBAC mutation paths.
- [ ] Người có create/edit Pod/Deployment không tự được chọn privileged SA/Secrets trong namespace nhạy cảm.
- [ ] Admission/namespace segmentation bảo vệ SAs có privileges cao.
- [ ] Namespace label/ServiceAccount annotations dùng làm trust identity được bảo vệ khỏi tenant self-service changes.
- [ ] Có authorization positive test cho action hợp lệ và negative test cho action cấm.
- [ ] Reviewer chạy `auth can-i --as=...` với impersonation rights có scope/approval, không phát raw tokens.
- [ ] RBAC changes có audit/approval và monitoring cảnh báo tăng quyền bất thường.

### 26.4. Phòng thủ runtime và mạng

- [ ] Pod non-root, drop capabilities, seccomp/LSM, rootfs readonly khi phù hợp.
- [ ] Container không được mount host Docker/CRI socket, kubelet credentials hoặc hostPath nhạy cảm.
- [ ] Quyền Pod exec/debug/ephemeral containers được hạn chế và audit.
- [ ] Sidecars cùng Pod có mức tin cậy tương xứng hoặc được tách Pod/SA.
- [ ] Secrets/ConfigMaps không tự đưa credential ngoài ý muốn qua volumes/env/logs.
- [ ] NetworkPolicy egress tới Kubernetes API/broker/cloud endpoints được quản lý nhưng không thay RBAC.
- [ ] Không public debug/admin listeners có thể giúp đọc token hoặc SA identity.
- [ ] Runtime monitoring/cgroups/logging giảm khả năng attacker sử dụng RCE để lấy/đẩy credentials.
- [ ] Image provenance, registry permissions và vulnerability remediation được duy trì cùng identity policy.
- [ ] CI PR untrusted không được dùng production ServiceAccount/cloud identity hoặc namespace quyền mạnh.

### 26.5. External brokers và cloud identity

- [ ] Secret broker chỉ chấp nhận đúng issuer, audience, SA/namespace subjects được allowlist.
- [ ] TokenReview được dùng nếu cần kiểm current Pod/SA existence; external verifier có auth, least privilege và rate controls.
- [ ] Nếu dùng OIDC JWT offline, documented revocation gap và key-rotation/caching policy.
- [ ] Cloud IAM role/trust subject/audience/cluster issuer không rộng hơn workload cần.
- [ ] Không cấp cloud Owner/Admin/S3* chỉ vì Kubernetes SA có quyền read ConfigMap.
- [ ] Có cảnh báo khi workload identity annotations, IAM trust associations hoặc broker policies đổi.
- [ ] Downstream sessions/short-lived credentials có TTL/revocation/runbook phù hợp.
- [ ] ImagePullSecret và ServiceAccount API token được quản lý riêng, không trao registry push credentials cho app chỉ cần pull.

### 26.6. Monitoring, incident response và tính sẵn sàng

- [ ] Kubernetes audit theo SA usernames, verbs, resources, decision và thời gian, không ghi raw JWT.
- [ ] Alerts cho SA gọi Secrets, Pod creation, RBAC changes ngoài behavior baseline.
- [ ] Client metrics phân biệt 401 do token rotation, 403 do RBAC, TLS/CA errors và API outages.
- [ ] Token refresh và 401 handling đã test khi Pod sống lâu hơn TTL.
- [ ] Legacy credential migration không tạo outage ngẫu nhiên; có canary và rollback.
- [ ] Khi nghi lộ token, có owner cho RBAC narrowing, Pod replacement, broker/cloud session revoke.
- [ ] Evidence retention/forensic controls ngăn credentials lọt vào public logs/tickets.
- [ ] Có định nghĩa PASS/FAIL/UNKNOWN cho các đường nhận/đổi token chưa được kiểm chứng.
- [ ] SLO vẫn đạt sau khi giảm quyền, tắt automount và thay credential provider.
- [ ] Re-review khi đổi image, namespace, Helm chart, ServiceAccount, RBAC, cloud federation hoặc Kubernetes version.

### 26.7. Mẫu hồ sơ ServiceAccount review

~~~text
WORKLOAD IDENTITY REVIEW
Review ID / UTC timestamp:
Cluster / namespace / workload / owner:
Image digest / application revision:
Pod UID / ServiceAccount name:
ServiceAccount username:

TOKEN ACCESS:
  Kubernetes API needed? yes/no
  SA automount:
  Pod automount:
  Effective projected volume & mount path:
  Explicit serviceAccountToken audience/path/expiry:
  Legacy Secret-based token present?:
  Applications/sidecars that can access token:
  Token rotation behavior and client library:
  CA/TLS verification:

AUTHORIZATION:
  Required Kubernetes API verbs/resources/namespaces:
  Effective RoleBindings and ClusterRoleBindings:
  Secret read permissions:
  Pod create/exec/portforward permissions:
  Impersonate/bind/escalate permissions:
  Positive/negative auth can-i results:
  Pod creators able to select SA?:

EXTERNAL TRUST:
  Broker issuer/subject/audience and verification method:
  Offline JWT lifecycle caveats:
  Cloud role/federation association:
  ImagePullSecret scope:
  Downstream token/secret TTL and revoke process:

SECURITY / RUNTIME:
  Non-root/capabilities/seccomp/network policy:
  Header/token log redaction:
  Node/hostPath/runtime socket protections:
  Audit alerts and expected API behavior:

VALIDATION:
  Desired config revision:
  Effective Pod metadata and SA YAML:
  Verified Kubernetes version/admission behavior:
  Token presence checked WITHOUT reading its bytes:
  Test scope and results:
  Missing evidence / UNKNOWNs:
  PASS / FAIL / UNKNOWN:

REMEDIATION:
  Policy owner / approver / deadline:
  Exception scope and expiry:
  Rotation/revoke/runbook references:
  Next review trigger:
~~~

Không đưa tokens hoặc values từ Secrets vào mẫu. Ghi links tới hồ sơ được bảo vệ theo access controls. Nếu không có quyền xem RoleBindings cluster-wide hoặc provider IAM associations, ghi `UNKNOWN` thay vì khẳng định ServiceAccount chắc chắn chỉ có quyền được thể hiện trong YAML ứng dụng.

### 26.8. Điều kiện chấp nhận kết quả review

**PASS:** danh tính SA và automount thực, token type/audience/lifecycle, effective RBAC và cloud/broker mapping (nếu có) đã được kiểm; unauthorized actions bị deny, permitted path còn hoạt động, không log token.

**FAIL:** có wildcard/cluster-admin grants không hợp lệ, legacy credentials không quản lý, token mounted không cần thiết trái policy, verifier không kiểm audience hoặc actor không tin cậy có thể dùng SA đặc quyền.

**UNKNOWN:** thiếu quyền kiểm RoleBindings/Cloud IAM, CNI/issuer behavior hoặc validation chưa thực hiện. Unknown có owner, deadline và biện pháp giảm rủi ro tạm thời, không chuyển thành PASS bằng phỏng đoán.

## 27. Tài liệu tham khảo chính thức và cách đối chiếu phiên bản

Bài sử dụng các khái niệm được diễn giải từ Kubernetes upstream documentation. Các đường dẫn chính thức bên dưới là điểm xuất phát để kiểm tra cluster/kubelet/API behavior theo version. **Không sao chép hướng dẫn lệnh từ version khác vào production mà không thử trong sandbox**.

| Nguồn | Nội dung cần kiểm chứng | Liên kết |
| --- | --- | --- |
| Kubernetes — Service Accounts | ServiceAccount identity, token JWT và audience, authentication options | [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) |
| Kubernetes — Managing Service Accounts | TokenRequest, projected bound tokens, object lifecycle, legacy Secret token management | [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/) |
| Kubernetes — Configure Service Accounts for Pods | `serviceAccountName`, `automountServiceAccountToken` và TokenRequest workflows | [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) |
| Kubernetes — Projected Volumes | `serviceAccountToken` projection, `audience`, `expirationSeconds`, subPath/update constraints | [Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/) |
| Kubernetes — RBAC | Role/ClusterRole/Bindings, resourceNames, service account permissions, subresources | [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) |
| Kubernetes — RBAC Good Practices | Least privilege, Pod creation escalation, identity protection, namespace scope | [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) |
| Kubernetes — Authorization | Một request được authorize ra sao, privilege escalation qua workloads | [Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) |
| Kubernetes — Authentication | Authentication methods và token validation flows | [Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) |
| Kubernetes — Pod Security Standards | Pod security baseline/restricted controls bổ trợ RBAC | [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) |

### 27.1. Các điểm không nên tự khẳng định bất biến giữa versions

- **Token lifetime:** Requested `expirationSeconds`, API server maximum/policy và actual `exp` có thể khác. Kiểm version/issuer config.
- **Legacy tokens:** Kubernetes v1.24 trở đi không auto-generate long-lived token Secrets như cũ; cleaner/tracking behavior khác giữa releases và token categories.
- **Bound object types:** Pod/Secret/Node và các token-bound object support có thể phát triển theo Kubernetes release.
- **Pod deletion/invalidation:** Kube-apiserver và TokenReview có thể xử lý deletion state/grace behavior khác giả định “JWT vô hiệu tức thì”.
- **Projected volume permissions:** UID/mode/ownership behavior và features thay theo kubelet/kernel version; test với non-root image.
- **Admission changes:** ServiceAccount admission/defaulting và custom webhooks có thể thêm/bỏ mounts; đọc effective Pod.
- **RBAC extensions:** Built-in roles, aggregated roles, additional authorizers và audit config phụ thuộc cluster.
- **Cloud federation:** GKE/EKS/AKS issuer/audience/webhook/agent/SDK khác nhau, phải dùng docs/provider version thích hợp.

### 27.2. Checklist sử dụng tài liệu tham khảo

1. Ghi Kubernetes control plane/node/kubelet versions và runtime distro/vendor.
2. Chọn tài liệu phù hợp release thay vì mặc định trang `latest` mô tả mọi cluster.
3. Ghi issuer URL, API audiences và TokenRequest policy trong trust design.
4. Đối chiếu `automount`/SA/Pod token mounts sau admission thực.
5. Dùng `auth can-i` hoặc authorization review **đúng subject** để kiểm RBAC.
6. Với broker/provider, verify trust policy thực, not just JWT payload.
7. Lưu evidence references và owner để có thể lặp lại sau upgrade.

### 27.3. Vì sao cần tham chiếu đúng lớp?

Khi một Pod bị 403, **RBAC docs** giúp tìm đúng verb/namespace; khi 401 sau một giờ, **projected volumes/TokenRequest docs** hữu ích hơn; khi một external broker chưa revoke token Pod đã xóa, **TokenReview vs OIDC docs** mới giải thích khác biệt. Nếu cloud API 403, cần đọc **cloud IAM federation** docs chứ không cấp thêm Kubernetes `cluster-admin`. Chọn nguồn đúng lớp giúp tránh tạo lỗ hổng mới khi sửa lỗi vận hành.

## 28. Kết luận: workload identity phải có giới hạn, bằng chứng và vòng đời

**ServiceAccount là danh tính Kubernetes của Pod; token là credential để chứng minh danh tính; RBAC là cơ chế cấp quyền API.** Ba thành phần này phải được thiết kế cùng nhau. Với những Pod không gọi Kubernetes API, ưu tiên **tắt automatic token mounting** và giữ ServiceAccount có ít hoặc không có quyền API cần thiết. Với những workload thực sự cần quyền, gán **ServiceAccount chuyên dụng**, TokenRequest **ngắn hạn bound tới Pod**, hạn chế audience và chỉ cấp Role/RoleBinding cho chính resource/action cần dùng.

Đừng lấy `SECRETS 0`, `serviceAccountName: default`, `automountServiceAccountToken: false` hay một Role có tên “read-only” làm bằng chứng toàn diện. Cần xem **effective Pod volumes**, precedence giữa Pod/ServiceAccount, tất cả RBAC bindings, quyền tạo Pods/sử dụng SA, token refresh trong client, network/API authorization và cloud/broker trust. Một token bị lộ có thể tạo blast radius lớn nếu RoleBinding hoặc cloud federation quá rộng; ngược lại một token không được mount vào non-API Pod giúp giảm bề mặt tấn công mà không làm app phụ thuộc Kubernetes API vô ích.

Khi có sự cố, phải phân biệt **token có mặt, token bị lộ, token bị sử dụng và quyền truy cập trái phép đã thực hiện thành công**. Thu hẹp quyền, khắc phục nguồn lộ, quản lý vòng đời Pod/SA, legacy tokens và downstream sessions, bảo vệ audit evidence và kiểm thử recovery. Việc xóa Pod có thể vô hiệu bound token tại kube-apiserver, nhưng external offline JWT verifier hoặc cloud broker có thể có thời gian và cơ chế thu hồi khác.

Trong **DEVSECOPS_CONTAINER_SECURITY**, workload identity là một phần của phòng thủ chiều sâu cùng với **image provenance, vulnerability scanning, registry security, Linux least privilege, Kubernetes Pod policies, NetworkPolicy, secrets management, runtime monitoring và incident response**. Mục tiêu cuối cùng là **mỗi Pod chỉ nhận danh tính và credential cần thiết, với quyền tối thiểu có thể đo, kiểm toán, xoay vòng và thu hồi — để một container gặp sự cố không dễ trở thành quyền điều khiển cả cluster hoặc cloud**.
