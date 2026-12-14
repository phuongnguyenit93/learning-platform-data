# Bảo vệ dữ liệu cấu hình cùng bí mật của cụm

> **Chương:** Ranh giới Kubernetes  
> **Bài học:** Bảo vệ dữ liệu cấu hình cùng bí mật của cụm  
> **Bối cảnh:** `DEVSECOPS_CONTAINER_SECURITY` — bảo mật container xuyên suốt build, phân phối image, kiểm tra SBOM/lỗ hổng, quản lý registry, giới hạn đặc quyền Linux, cấu hình Pod/Kubernetes, secrets và runtime monitoring. Bài này tập trung vào **dữ liệu cấu hình và bí mật ở control plane lẫn node**, những ranh giới mà Kubernetes bảo vệ và những ranh giới phải tự thiết kế thêm.

## 1. Tình huống: quyền đọc Secret bị chặn nhưng ứng dụng vẫn có thể làm lộ bí mật

Giả sử cụm `shop-prod` có hai dịch vụ: `orders-api` cần credential truy cập database và `reporting-api` chỉ cần URL nội bộ. Người vận hành đặt URL cùng mật khẩu database vào một ConfigMap, bởi vì “chỉ Pod trong namespace mới đọc được”. Một tài khoản developer có quyền tạo Pod nhưng không được `get secrets`; người này có thể thử tạo workload để đọc các Secret mà kubelet được yêu cầu mount cho Pod mới. Trong một tình huống khác, ứng dụng bị RCE vẫn có thể đọc Secret đã mount ngay cả khi ServiceAccount của nó không có quyền đọc Secret qua Kubernetes API.

**Ba kết luận quan trọng:**

1. **ConfigMap không phải kho bí mật.** Nó dành cho cấu hình không nhạy cảm; base64 không phải mã hóa.
2. **RBAC trên API không tự giới hạn những file mà process đang chạy được đọc.** Việc cho phép tạo Pod/mount Secret, quyền `pods/exec`, hostPath và node access là những đường riêng phải xét.
3. **Kubernetes Secret không tự bảo đảm an toàn ở mọi nơi.** Cần kiểm soát nơi cấp, lưu trong etcd, truyền đến kubelet, mount trong Pod, logs, backup, token, xoay vòng và xử lý sự cố.

Trong bài này, “bí mật của cụm” gồm Kubernetes Secrets, token ServiceAccount, khóa/chứng chỉ TLS, registry pull credentials, khóa KMS, kubeconfig/credential quản trị, dữ liệu nhạy cảm của admission controller/operator và các bản sao lưu liên quan.

### Mục tiêu học tập

Sau bài, người học có thể:

- Phân loại cấu hình công khai/nhạy cảm và chọn ConfigMap, Secret, projected token, CSI hoặc secret store phù hợp.
- Vẽ luồng Secret từ **client/API server → etcd → kubelet → volume/process**, xác định bên có thể đọc ở từng chặng.
- Phân biệt base64 encoding, TLS in transit, encryption at rest, KMS envelope encryption và mã hóa tại nguồn trong Git.
- Thiết kế RBAC, ServiceAccount, quyền `pods/exec`/`create pods`, policy admission và hạn chế mount.
- Hiểu ảnh hưởng của Node authorizer/NodeRestriction, quyền root node, kubelet, CSI/External Secrets operators.
- Cấu hình Pod non-root với ConfigMap và Secret volume được giới hạn, xác minh đọc file, không in secret.
- Thực hiện negative tests với quyền đọc API và policy Pod Security; phân biệt từ chối và lỗi không đủ quyền impersonate.
- Lập kế hoạch xoay vòng, phục hồi, audit, phát hiện lộ secret và quản lý vòng đời khi xóa workload.

**Yêu cầu thực hành:** `kubectl`, một Kubernetes cluster **thử nghiệm** với Linux node, quyền tạo namespace/Pod/Role/Secret, image BusyBox tải được. Lab chỉ dùng chuỗi **giả hoàn toàn**; không chạm Secret sản xuất hoặc yêu cầu đọc etcd.

## 2. Phân loại dữ liệu trước khi chọn đối tượng Kubernetes

| Nhóm | Ví dụ | Lưu/phân phối thường phù hợp | Mức kiểm soát |
| --- | --- | --- | --- |
| Cấu hình không nhạy cảm | Feature flag, endpoint công khai, timeout | ConfigMap, image config đã review | RBAC, Git review, integrity và audit |
| Cấu hình nội bộ nhưng có thể nhạy cảm | Endpoint quản trị, tenant mapping, internal hostname | ConfigMap có giới hạn quyền hoặc hệ thống config riêng theo phân loại | Quyền đọc API, logs, backup, policy |
| Bí mật xác thực | Database password, API token, client private key | Kubernetes Secret được bảo vệ hoặc external secret store/CSI | RBAC, encryption at rest, issuance, TTL/rotation |
| Danh tính workload ngắn hạn | Projected ServiceAccount token, SPIFFE SVID | TokenRequest/projected volume hoặc workload identity provider | Audience, expiry, identity binding và rotation |
| Registry credentials | `kubernetes.io/dockerconfigjson`, pull token | Secret/identity integration cho imagePull | Scope read-only, TTL, namespace isolation |
| Khóa điều khiển hạ tầng | Etcd client keys, kubelet credentials, CA signing key, KMS authority | Kho khóa chuyên trách/node được harden | Không phân phối vào Pod ứng dụng; quản trị đặc quyền |
| Bằng chứng vận hành | Audit logs, snapshots, backups, crash dumps | Kho tập trung có mã hóa, phân quyền và retention | Redaction, access logging, xóa theo vòng đời |
| Dữ liệu không cần giữ | File tạm/cache không nhạy cảm | `emptyDir`/tmpfs có quota hoặc writable dir giới hạn | Quyền file, TTL, memory/ephemeral limits |

**Nguyên tắc:** phân loại dựa trên hậu quả nếu bị đọc, sửa hoặc tiết lộ, không dựa vào tên object. Một ConfigMap chứa mật khẩu vẫn là rủi ro bí mật dù nó được đặt tên `safe-settings`. Một Secret chứa một chuỗi không nhạy cảm vẫn tiêu thụ quyền/kho lưu Secret; tránh dùng sai abstraction.

## 3. Luồng và ranh giới tin cậy của một Kubernetes Secret

```mermaid
flowchart TB
    D["Developer / CI / GitOps / secret issuer"] -->|"Kubernetes API HTTPS, credentials"| A["kube-apiserver"]
    A -->|"AuthN → AuthZ → Admission"| E["etcd (storage at rest)"]
    E -->|"API server đọc dữ liệu hợp lệ"| A
    A -->|"TLS, Node identity, API read"| K["kubelet trên node đã được gán Pod"]
    K -->|"Secret volume projection / env injection"| P["Container process"]
    P -->|"API/DB authentication"| X["External service"]
    O["Ops / backup / admin / operators"] -->|"Đường truy cập khác"| A
    O -. "Backup, snapshot, node admin" .-> E
    N["Host OS / root / runtime / CSI plugin"] -. "Kiểm soát node / mount" .-> K
    N -. "Tiếp cận filesystem hoặc process" .-> P
```

Bảng người có thể truy cập:

| Tầng | Cơ chế kiểm soát chính | Kẻ có quyền ở đâu vẫn có thể gây lộ? |
| --- | --- | --- |
| Người tạo/cập nhật | Repo permissions, CI role, OIDC, API authentication | Người sửa Git, CI secret, pipeline logs |
| API server | RBAC/authorizers, admission, audit | Cluster-admin/API privileged identities, token bị lộ |
| Etcd | EncryptionConfiguration/KMS, storage ACL, TLS, backups | Etcd/storage admin hoặc người lấy được key/backup |
| Kubelet | Node identity, Node authorizer/NodeRestriction, local filesystem controls | Node root/host compromise hoặc kubelet API sai cấu hình |
| CSI/secret operator | SecretProviderClass/issuer auth, controller/daemon permissions | Operator/CSI identity bị cấp quyền quá rộng |
| Container runtime | PodSpec securityContext, mounts, namespaces | Workload đọc Secret đã được mount; host socket compromise |
| Ứng dụng | Quyền file, memory, access control, redaction | RCE, lỗi log, debug endpoint, crash dump |
| Hệ thống bên ngoài | Credential scope, auth policy, TTL/revoke | Credential bị lấy cắp dù Kubernetes vẫn hoạt động |

Không có một chốt bảo vệ duy nhất. **Secret được mã hóa trong etcd vẫn phải được giải mã cho API server và workload có quyền sử dụng**, và một process có quyền đọc credential đó có thể sao chép nó. Bảo mật dữ liệu cấu hình là kết quả của nhiều ranh giới liên tục.

## 4. ConfigMap: dữ liệu cấu hình chứ không phải Secret

ConfigMap chứa `data` (map string), hoặc `binaryData` (giá trị nhị phân được thể hiện qua encoding trong API). Cách sử dụng phổ biến:

- Tài liệu cấu hình không nhạy cảm, ví dụ log level, worker concurrency, feature flags.
- File cấu hình được mount trong Pod hoặc các biến môi trường.
- Phân phối cấu hình cho nhiều replica cùng namespace, kết hợp rollout/deployment management.

Ví dụ chỉ chứa dữ liệu công khai:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
  namespace: shop
data:
  LOG_LEVEL: "info"
  FEATURE_RECEIPTS: "enabled"
  INTERNAL_API_PORT: "8080"
```

**Không nên làm:**

```yaml
# CẤU HÌNH SAI: chỉ để phân tích rủi ro, KHÔNG áp dụng.
apiVersion: v1
kind: ConfigMap
metadata:
  name: insecure-settings
data:
  DB_PASSWORD: "real-password-would-be-here"
  JWT_SIGNING_KEY: "private-signing-material"
```

Ngay cả khi namespace có RBAC, ConfigMap không mang ý nghĩa “secret” và có thể bị cấp quyền đọc rộng hơn hoặc đưa vào logs, snapshots và Git. Việc mã hóa ConfigMap ở tầng etcd, nếu được bật, **không biến nó thành Secret**: người có quyền API đọc vẫn nhận bản rõ.

### 4.1. Cấu hình có thể bị sửa để gây sự cố

ConfigMap thường ít bí mật hơn, nhưng **tính toàn vẹn rất quan trọng**. Một attacker có quyền sửa config có thể:

- Đổi endpoint của ứng dụng sang server do attacker kiểm soát.
- Bật debug logging chứa token, tắt kiểm tra TLS hoặc thay feature flag liên quan authorization.
- Đổi đường dẫn config dẫn đến nạp plugin/script lạ.
- Khiến ứng dụng khởi động lỗi, tạo DoS qua thay đổi bộ nhớ, timeout hoặc giới hạn worker.

Vì thế cần RBAC `update/patch` có kiểm soát, review qua GitOps, audit và monitoring drift. ConfigMap immutable là một lựa chọn cho cấu hình ít thay đổi, nhưng cập nhật cấu hình khi đó cần **thay object/tên và rollout** theo kế hoạch.

## 5. Kubernetes Secret: định dạng, giới hạn và những hiểu nhầm

Secret là object API lưu dữ liệu cần được bảo vệ khi phân phối cho Pod hoặc các consumer được phép. Hai cách cung cấp dữ liệu thường gặp:

- `data`: giá trị là chuỗi **base64**, không phải ciphertext.
- `stringData`: giá trị text được API server chuyển sang `data` phù hợp khi tiếp nhận.

Ví dụ **chỉ dùng một giá trị giả**:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: lab-credentials
  namespace: boundary-secret-lab
type: Opaque
stringData:
  api-key: "LAB-ONLY-NOT-A-REAL-CREDENTIAL"
```

**Đừng đưa bí mật thật vào YAML lưu Git không mã hóa, tham số `--from-literal` trên command line, shell history hoặc log CI.** Với client-side `kubectl apply`, annotation lưu cấu hình áp dụng trước đó (như `kubectl.kubernetes.io/last-applied-configuration`) có thể mang nội dung `stringData` ban đầu; đó là một lý do nữa để không đưa secret thật vào file/lệnh demo. Secret thực nên được cấp qua secret management/Git encryption controller/CSI/issuer có trust và audit phù hợp.

### 5.1. Base64 không mang tính bảo mật

```bash
printf '%s' 'LAB-ONLY-NOT-A-REAL-CREDENTIAL' | base64
```

Mọi người có nội dung base64 đều có thể giải mã. Dùng base64 trong API giúp biểu diễn byte, **không** bảo vệ khi bị lộ manifest, audit response, backup, shell transcript hay etcd. TLS và encryption at rest là lớp khác hoàn toàn.

### 5.2. Các loại Secret và hậu quả bảo mật

| Loại | Mục đích | Điều cần đặc biệt chú ý |
| --- | --- | --- |
| `Opaque` | Key/value tùy ứng dụng | Phạm vi người đọc, TTL, rotation, không đưa vào image/log |
| `kubernetes.io/tls` | Chứng chỉ và private key TLS | Key rotation, certificate chain, quyền mount và reload |
| `kubernetes.io/dockerconfigjson` | Credentials xác thực registry | Chỉ cho pull khi cần, tránh token có quyền push/admin |
| `kubernetes.io/basic-auth` | Username/password | Vòng đời password, scopes, phishing/logs |
| `kubernetes.io/ssh-auth` | Private SSH key | Tránh đặt key không giới hạn thời hạn/quyền vào Pod |
| `kubernetes.io/service-account-token` | Dạng token dài hạn/legacy cần hạn chế | Ưu tiên projected bound token có TTL/audience phù hợp |

Việc API server kiểm tra cấu trúc của một số Secret type **không chứng minh credential còn hạn, đúng scope, không bị lộ hoặc đáp ứng chính sách bên ngoài**.

### 5.3. Namespace và giới hạn object

Secret là object namespaced; Pod dùng Secret volume thường tham chiếu Secret **cùng namespace**. Điều này không biến namespace thành boundary mạnh tương đương VM: những người có quyền tạo Pod, exec, chỉnh RoleBinding hay kiểm soát node/CSI vẫn cần được xem xét. Ngoài ra, Secret không thích hợp để lưu hàng trăm megabyte dữ liệu hoặc log; API có giới hạn kích thước đối tượng và cần lưu trữ cho đúng loại dữ liệu.

## 6. Ba trạng thái của dữ liệu: lưu trữ, truyền tải, sử dụng

| Giai đoạn | Cần bảo vệ gì? | Cơ chế phù hợp | Không nên suy luận |
| --- | --- | --- | --- |
| **At rest** ở etcd | Secret/API data trên thiết bị và snapshot | EncryptionConfiguration/KMS, etcd disk encryption, backup encryption, ACL | “Base64 là mã hóa” |
| **In transit** | Client ↔ API server; API server ↔ etcd; kubelet ↔ API server; CSI ↔ provider | TLS/mTLS, hostname verification, node identity, network ACL | “Có HTTPS một đoạn nên mọi đoạn đều mã hóa” |
| **In use** trong Pod/node | File Secret đã mount, env var, process memory, cache, logs | Least privilege, file mode, hardening, workload isolation, TTL/revoke, log redaction | “Dữ liệu đã mã hóa trong etcd nên RCE không đọc được” |

Với các bí mật có giá trị cao, hãy thiết kế thêm **đường cấp identity**: thay vì phân phối credential dài hạn, cấp token/signed request ngắn hạn theo Workload Identity, OIDC/STS, mTLS/SPIFFE hoặc dịch vụ bí mật động. Đó là giảm thiểu mức độ ảnh hưởng **nếu** credential bị sao chép.

## 7. API server: authentication, authorization và admission cho dữ liệu nhạy cảm

### 7.1. RBAC giới hạn hành động trên API

Một Role có thể cho phép ServiceAccount đọc một ConfigMap cụ thể, không cho phép đọc Secret:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: settings-reader
  namespace: boundary-secret-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-settings"]
    verbs: ["get"]
```

`resourceNames` giới hạn quyền `get` theo tên object. Đối với `list/watch`, cách dùng `resourceNames` có các yêu cầu về field selector; không viết `list/watch` một cách tùy tiện rồi giả định nó chỉ trả đúng object. Dùng `get` khi đủ nhu cầu.

Các quyền phải coi là **rất nhạy cảm**:

- `get/list/watch secrets`: trực tiếp đọc dữ liệu nếu có quyền.
- `create/update/patch secrets`: thay credentials mà workload tin dùng, có thể điều khiển hành vi ứng dụng.
- `create pods` và khả năng chọn ServiceAccount, Secret mounts, init containers, volumes: **có thể tạo đường truy cập gián tiếp** vào Secret cùng namespace.
- `pods/exec`, `pods/attach`, `pods/ephemeralcontainers`: có thể đưa người vận hành vào môi trường đã mount Secret hoặc có access token.
- `create/update rolebindings`, `bind`, `escalate`, `impersonate`: có thể thay đổi ranh giới quyền.
- Chỉnh admission policies, webhook config hoặc namespace Pod Security labels: có thể hạ mức thực thi chính sách.

**Nguyên tắc:** quyền API theo namespace/resource/verb chỉ là một lớp. Bảo vệ credential khi đã mount yêu cầu kiểm soát **ai được tạo/sửa Pod với Secret đó và ai được vào Pod để đọc nó**.

### 7.2. Tại sao “không có `get secrets`” chưa đủ?

Trong Kubernetes, kubelet có quyền truy cập những Secrets được tham chiếu bởi Pods mà nó quản lý theo cơ chế node authorization. Người có quyền **tạo Pod trong namespace** có thể tạo một Pod tham chiếu Secret cùng namespace (nếu không có admission/policy khác chặn), rồi lấy file thông qua workload mà họ kiểm soát. Do đó hạn chế trực tiếp `get secrets` là cần thiết nhưng không đủ khi quyền tạo Pod còn rộng.

**Cách giảm thiểu:**

1. Tách namespaces theo trust boundary thực tế; không đặt Secrets production chung namespace với developer workloads không tin cậy.
2. Giới hạn quyền tạo/patch Pod templates và ServiceAccounts, quyền exec/debug và quyền sửa admission.
3. Áp admission/authorization bổ sung để hạn chế **Secret references theo workload identity**, không chỉ dựa vào chính sách container privilege.
4. Với secret giá trị cao, ưu tiên cấp trực tiếp từ external store theo identity/role tại thời điểm chạy, kết hợp isolation/short TTL.
5. Audit những Pod nào đã mount Secret nào, ai tạo/sửa Pod, và những lần API get/list Secrets.

**Lưu ý:** Pod Security Standards Restricted hạn chế một số quyền host/container; **không phải cơ chế ACL theo tên Secret**. Cần policy bổ sung nếu muốn buộc Pod chỉ tham chiếu danh sách Secrets được cấp phép.

## 8. ServiceAccount token: khác credential ứng dụng

ServiceAccount (SA) là danh tính Kubernetes API được Pod dùng theo cấu hình. Token SA khi được mount tạo khả năng gọi Kubernetes API trong phạm vi RBAC và các authorizers khác.

### 8.1. Mặc định và lựa chọn hạn chế

Khi ứng dụng không dùng Kubernetes API:

```yaml
spec:
  serviceAccountName: orders-app
  automountServiceAccountToken: false
```

Điều này giảm việc cung cấp bearer token vào filesystem Pod; không có nghĩa SA không tồn tại, Pod không có network access tới API server, hoặc Pod không thể đọc **một Secret volume khác** được mount.

Khi ứng dụng thật sự cần API, nên dùng token được cấp qua **TokenRequest/projected ServiceAccount token** với audience và expiration phù hợp, theo Kubernetes version và cấu hình issuer. Kubelet có thể quản lý rotation token projected; process phải biết đọc lại token hoặc SDK có hỗ trợ.

### 8.2. Những lỗi thiết kế thường gặp

- Gắn ClusterRole rộng cho default ServiceAccount của cả namespace.
- Tái sử dụng một SA chung cho app, worker, debug tools và operator.
- Đặt token SA trong Dockerfile, image layers hoặc Secret tĩnh dài hạn.
- Cho app gọi API bằng admin kubeconfig của CI.
- Mount token khi app không cần API; log request Authorization header khi lỗi.
- Chỉ khóa quyền API nhưng không khóa `pods/exec` hoặc Secret mounts.

**Tách danh tính:** registry pull credentials khác API token; user JWT khác SA token; SPIFFE/mTLS identity khác quyền tạo Pod. Không coi một danh tính thay thế tất cả.

## 9. Kubelet và node: ranh giới “đã mount là có thể đọc”

Kubelet trên node nhận PodSpec từ API, truy cập các Secret/ConfigMap cần thiết cho Pod đã được gán và đưa dữ liệu vào môi trường container. Với Linux, Kubernetes Secret volumes được triển khai bằng cơ chế memory-backed (thường là tmpfs ở node) trong các triển khai chuẩn nhằm tránh lưu Secret volumes trên disk không bay hơi theo mặc định.

**Nhưng đừng suy luận quá mức:**

- Dữ liệu Secret vẫn có thể hiện diện trong memory process, log, crash dump, swap/snapshot hoặc bản sao khác tùy cấu hình host.
- Người có root trên node hoặc quyền quản lý runtime thường có phạm vi quan sát/điều khiển rất rộng với Pods trên node.
- Kubelet, CSI node plugin hoặc operator được đặc quyền có thể đọc hoặc vận chuyển dữ liệu theo trách nhiệm của chúng; phải quản lý quyền và audit.
- Nếu app bị RCE, attacker có thể đọc Secret trong phạm vi file mà process được phép đọc; mã hóa etcd không chặn đường này.
- `readOnly: true` trên Secret mount ngăn sửa file qua mount, **không chặn đọc hoặc exfiltration**.

### 9.1. Node authorizer và NodeRestriction

Trong cluster được cấu hình đúng:

- Node authorizer giới hạn quyền đọc các object của node dựa trên Pods được gán và nhu cầu tương ứng.
- NodeRestriction admission giới hạn một số hành động ghi của kubelet, giảm khả năng node tự sửa object/labels nhạy cảm.
- Kubelet client certificate, kubelet serving certificate và node credentials cần issuance/rotation, TLS và network ACL.

Hai cơ chế đó **không biến node đã bị chiếm root thành một bên không thể đọc Secret của Pod trên node**. Phân phối workloads nhạy cảm vào node pools phù hợp; với môi trường multi-tenant không tin cậy, cân nhắc cách ly mạnh hơn.

### 9.2. Secret data không được đưa vào nơi nào?

Không gửi secret qua ConfigMap, command line, debug logs, admission/audit RequestResponse, image build args, Pod annotations, metrics labels, URLs, error messages hoặc các công cụ copy log. Đừng đặt secret ở đường dẫn writable hostPath hoặc shared emptyDir nếu có thể tránh; memory-backed volume phụ trợ vẫn cần permissions/TTL.

## 10. Mã hóa dữ liệu Kubernetes trong etcd: ý nghĩa đúng

**Kubernetes mặc định không có nghĩa Secret được mã hóa bằng một khóa ứng dụng trước khi lưu.** Secret thường được lưu trong etcd dưới dạng mà người có quyền truy cập storage có thể đọc được nếu không cấu hình encryption at rest. Tùy distribution/managed provider, encryption có thể đã được bật; phải kiểm tra **cấu hình thực tế**.

### 10.1. EncryptionConfiguration và provider order

Kube-apiserver có thể dùng `EncryptionConfiguration` với providers áp dụng cho tài nguyên như `secrets`. Ví dụ **minh họa cấp quản trị control plane, không phải manifest để `kubectl apply`**:

```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
  - resources:
      - secrets
    providers:
      - kms:
          apiVersion: v2
          name: secrets-kms
          endpoint: unix:///var/run/kmsprovider/socket.sock
      - identity: {}
```

Diễn giải:

- Provider **đầu tiên** được sử dụng để mã hóa các bản ghi mới khi ghi, ở đây là KMS v2 (khi plugin tương thích đã cấu hình và khả dụng).
- `identity: {}` phía sau có thể dùng để đọc dữ liệu cũ chưa mã hóa trong quá trình chuyển đổi; **nó không phải encryption provider**. Không giữ khả năng đọc plaintext lịch sử mãi nếu chính sách không cho phép và quá trình di trú đã hoàn tất.
- Việc cấu hình file này ở kube-apiserver cần quyền control-plane, endpoint plugin, trạng thái KMS, cơ chế bảo vệ khóa và rollout phù hợp.
- Bật encryption configuration **không nhất thiết tự động ghi lại mọi object lịch sử ngay lập tức**; dữ liệu có sẵn cần kế hoạch chuyển đổi/reencryption được operator thực hiện theo tài liệu version và có backup/restore testing.

**Không triển khai ví dụ trực tiếp** nếu không có KMS plugin, khóa, bảo mật endpoint và khả năng restore. Tự chèn một khóa ngẫu nhiên vào cờ API server mà không có kế hoạch HA/backup có thể làm Secret không còn đọc được khi key bị mất.

### 10.2. KMS envelope encryption và quản trị khóa

KMS có thể giúp tách khóa chủ quản trị khỏi trực tiếp cấu hình kube-apiserver, hỗ trợ bảo vệ, rotation và audit theo thiết kế plugin/provider. Nhưng:

- KMS không quyết định Pod nào được đọc Secret qua API.
- Bản rõ vẫn xuất hiện khi API server giải mã và cấp dữ liệu cho consumer hợp lệ.
- KMS/plugin là thành phần có quyền cao; endpoint socket, identity, availability và version cần hardening.
- Key rotation cần bảo đảm bản ghi cũ vẫn giải mã được trong cửa sổ chuyển đổi; mất key hoặc backup keys có thể làm cluster không khôi phục được.
- Nếu etcd snapshot/backup chứa dữ liệu trước khi bật encryption, các bản đó vẫn phải xử lý theo chính sách.
- **Encrypting Kubernetes Secrets không thay việc mã hóa PV, node disk, CI artifacts hoặc object store backups.**

### 10.3. Vì sao kiểm tra chỉ bằng `kubectl get secret` là chưa đủ?

API server trả về object **đã được giải mã** cho identity được phép. Bởi vậy `kubectl get secret -o yaml` không cho biết dữ liệu trong etcd đang được mã hóa hay không. Điều đó cần được xác minh ở control-plane storage/config/audit layer bởi operator, không bằng việc đọc Secret từ namespace-only.

## 11. Encryption in transit, TLS và audit không làm lộ bí mật

Những đường cần kiểm chứng:

1. Client/CI/GitOps ↔ Kubernetes API server qua TLS với certificate validation đúng.
2. API server ↔ etcd bằng kết nối có auth/TLS phù hợp; etcd endpoints/peer traffic không mở công khai.
3. Kubelet ↔ API server với node identity và chính sách authorization.
4. CSI/external secret provider ↔ provider/KMS bằng TLS hoặc kênh bảo vệ và workload identity.
5. App ↔ database/API bằng TLS/mTLS và authz phù hợp; Secret chỉ là credential, không tự mã hóa kết nối.

### 11.1. Audit policy cần tránh ghi request/response bodies chứa Secret

Kubernetes audit levels gồm `None`, `Metadata`, `Request`, `RequestResponse`. Ở mức `RequestResponse`, payload API nhạy cảm có thể lọt vào audit logs. Với Secret, nhiều tổ chức chỉ ghi **metadata** để truy dấu ai truy cập/đổi Secret mà không lưu giá trị.

Ví dụ **định hướng policy audit, chỉ dành cho operator**:

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets", "configmaps"]
  - level: Metadata
```

Kube-apiserver phải được cấu hình dùng audit policy và backend phù hợp; đây **không phải** object để `kubectl apply`. Lưu ý audit metadata cũng có thể chứa object names/usernames và thông tin nhạy cảm về hệ thống; đặt retention/ACL phù hợp và tránh đặt password ở tên object, label hoặc annotation.

### 11.2. Kiểm soát các nơi hay bị quên

- CI output: đừng bật `set -x` khi chạy lệnh liên quan token; secret masking không phát hiện mọi biến thể mã hóa.
- Debugging: tránh `kubectl describe pod` hoặc log ứng dụng chứa Secret trong args/env/error; không sao chép output chứa credential sang ticket công khai.
- API audit và webhook logging: không log nguyên object chứa `stringData` hoặc `data`.
- Monitoring/tracing: không đưa Authorization headers, Secret refs hay DB passwords vào spans.
- Etcd backups và GitOps history: có thể còn bản secret cũ ngay cả khi Secret hiện tại đã rotate.

## 12. Phân phối secret vào Pod: volume, env, CSI và API

| Cơ chế | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- |
| **Secret volume** | File có thể mount chỉ cho container cần dùng; update eventual với projected data | Process đọc file; file mode; `subPath` không tự cập nhật |
| **`env.valueFrom.secretKeyRef`** | App cũ dễ nhận config | Giá trị môi trường **không tự đổi** khi Secret được cập nhật; dễ lọt vào debug/process metadata |
| **Projected SA token** | Audience/expiry; kubelet có thể rotate token | Cần app reload và RBAC phù hợp; token vẫn là bearer credential |
| **External secret CSI driver** | Có thể cấp từ provider, tự quản rotation theo driver | CSI/plugin/SA có quyền cao; phụ thuộc provider/node mount; sync-to-Secret là tùy chọn gây thêm bản sao |
| **External Secrets Operator** | Tái đồng bộ từ secret store vào Kubernetes Secret | Thường **tạo bản sao** ở etcd; operator credentials/namespace scopes cần quản trị |
| **App gọi secret provider trực tiếp** | Tránh bản sao dài hạn trong Kubernetes nếu thiết kế đúng | App phải tích hợp identity, TLS, token lifecycle, rate limit/retry |
| **Sidecar/agent đến tmpfs** | Có thể đổi credential và cung cấp file cho app cũ | Rủi ro chia sẻ volume/permission, agent quyền cao, app reload |

**Không có cơ chế nào mặc nhiên bảo mật nhất.** Chọn theo identity, ownership, cách rotation, threat model và khả năng triển khai fail closed khi không cấp được credential.

### 12.1. Secret volume và quyền file

Ví dụ trích đoạn Pod **không phải manifest hoàn chỉnh**:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: app
      volumeMounts:
        - name: db-credential
          mountPath: /var/run/credentials/db
          readOnly: true
  volumes:
    - name: db-credential
      secret:
        secretName: orders-db-auth
        defaultMode: 0440
```

Khi kubelet áp `fsGroup` cho Secret volume, group permission có thể cho process UID 10001 đọc file; phải kiểm tra quyền thực tế trên cluster/driver đang dùng. Không tự dùng `0777` để “chữa” lỗi permission. Container khác trong Pod chỉ có thể đọc trực tiếp mount nếu được mount/gắn đường tới dữ liệu; tuy nhiên chúng cùng chia sẻ một số ranh giới Pod nên không coi Pod là môi trường chống hostile sidecar.

### 12.2. Cập nhật Secret không đồng nghĩa app dùng giá trị mới

- Secret volume được cập nhật **eventually** theo cơ chế kubelet, không có cam kết cập nhật tức thời cho mọi workload.
- Secret volume dùng `subPath` **không nhận update tự động** như projected volume gốc.
- Env var từ Secret giữ giá trị tại thời điểm process được tạo; thường phải restart/rollout.
- App có thể cache file handle, TLS context, DB pool hoặc client token; cần reload/recreate và kiểm tra thực tế.
- Nếu Secret `immutable: true`, dữ liệu không sửa trực tiếp; cần tạo Secret version mới và chuyển references theo kế hoạch.

Đối với khóa/cert, certificate được thay nhưng connection cũ vẫn có thể sử dụng session đã thiết lập; nếu nghi compromised key, cần xử lý cả phiên cũ và quyền truy cập.

## 13. Baseline cấu hình bảo mật cho Pod đọc config và Secret

Một Pod Linux không cần quyền host/API:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-sample
  namespace: shop
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: public-config
          mountPath: /etc/orders/config
          readOnly: true
        - name: credentials
          mountPath: /var/run/credentials
          readOnly: true
  volumes:
    - name: public-config
      configMap:
        name: orders-settings
    - name: credentials
      secret:
        secretName: orders-db-auth
        defaultMode: 0440
```

**Đây là mẫu cấu trúc**, chưa triển khai trực tiếp: namespace/object/image digest đều phải tồn tại và app cần có quyền/chỗ ghi phù hợp. Cần bảo vệ pipeline, registry, image signature/provenance, secrets, RBAC, app authz và runtime/host cùng lúc.

**Không mount tất cả Secret của namespace**, không dùng wildcard để chọn credentials, không đặt private key cho sidecar nếu sidecar không cần, và không cho app có network egress tự do tới mọi endpoint chỉ vì nó đã sở hữu credential hợp lệ.

## 14. Lab A — RBAC API khác quyền đọc Secret đã mount trong Pod

**Mục tiêu:** trong namespace lab, cho một SA chỉ được `get` một ConfigMap, **không có quyền get Secrets**; tạo một Pod được cấp một Secret giả qua volume rồi chứng minh process có thể đọc file mà SA không có quyền trực tiếp đọc Secret bằng API. Qua đó hiểu vì sao `create pods`/mount/exec phải được review riêng.

**Giới hạn an toàn:** các tên `boundary-secret-lab` và giá trị `LAB-ONLY-NOT-A-REAL-CREDENTIAL` chỉ là dữ liệu đào tạo. Không áp dụng lên namespace production hoặc dùng credential thật. Người dùng cần quyền tạo namespace, Role/RoleBinding/Pod/Secret trên cluster lab; RBAC kiểm thử impersonation có thể đòi quyền riêng.

### Bước 1 — Tạo namespace riêng và bật Pod Security Restricted

```bash
kubectl create namespace boundary-secret-lab

kubectl label namespace boundary-secret-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace boundary-secret-lab --show-labels
```

Nếu namespace đã tồn tại từ trước hoặc thuộc người khác, **không sửa labels**; dùng một namespace lab được cấp riêng theo quy trình quản trị. Namespace Restricted giúp chặn nhiều Pod có quyền kernel/host nguy hiểm, nhưng **không** tự hạn chế Pod tham chiếu Secret theo tên.

### Bước 2 — Khai báo ConfigMap, Secret giả, SA và RBAC tối thiểu

Lưu vào `lab-config-and-rbac.yaml` **trên máy thực hành**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-settings
  namespace: boundary-secret-lab
data:
  mode: "safe"
  service-url: "https://orders.example.invalid"
---
apiVersion: v1
kind: Secret
metadata:
  name: lab-credentials
  namespace: boundary-secret-lab
type: Opaque
stringData:
  api-key: "LAB-ONLY-NOT-A-REAL-CREDENTIAL"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: boundary-secret-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: only-lab-settings
  namespace: boundary-secret-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-settings
  namespace: boundary-secret-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: boundary-secret-lab
roleRef:
  kind: Role
  name: only-lab-settings
  apiGroup: rbac.authorization.k8s.io
```

Áp dụng chỉ với dữ liệu giả:

```bash
kubectl apply -f lab-config-and-rbac.yaml

kubectl -n boundary-secret-lab get \
  configmaps,serviceaccounts,roles,rolebindings
```

**Kỳ vọng:** object được tạo, Secret dùng chuỗi giả. Không thực hiện `kubectl get secret -o yaml` hoặc in `api-key` lên terminal, dù giá trị lab không có ý nghĩa thực. Thực hành quy tắc **không in secret** ngay từ đầu.

### Bước 3 — Xác minh quyền API của SA

Chỉ chạy với tài khoản kiểm thử được phép **impersonate** ServiceAccount:

```bash
kubectl auth can-i get configmap lab-settings \
  --as=system:serviceaccount:boundary-secret-lab:config-reader \
  -n boundary-secret-lab

kubectl auth can-i get secret lab-credentials \
  --as=system:serviceaccount:boundary-secret-lab:config-reader \
  -n boundary-secret-lab

kubectl auth can-i create pods \
  --as=system:serviceaccount:boundary-secret-lab:config-reader \
  -n boundary-secret-lab
```

**Kỳ vọng trên cluster lab không có bindings khác:** `yes`, `no`, `no`. Nếu lệnh trả `Forbidden: cannot impersonate`, **đó là quyền thiếu của người đang kiểm thử**, không phải câu trả lời “no” về SA. Nếu có `yes` bất ngờ, cần kiểm tra các ClusterRoleBindings khác. Không xin cluster-admin chỉ để có đủ quyền chạy lab này; có thể ghi `NOT_RUN: impersonation permission unavailable` và vẫn tiếp tục kiểm chứng volumes ở bước sau.

**Điều cần phân biệt:** bạn (operator lab) có quyền tạo Pod và Secret; SA `config-reader` gắn vào Pod **không có quyền create Pod hoặc get Secret**. Kubelet được phép lấy Secret đã được tham chiếu bởi Pod và trình bày cho process theo cơ chế riêng.

### Bước 4 — Tạo Pod đọc ConfigMap và Secret qua file mount

Lưu vào `lab-consumer-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-consumer
  namespace: boundary-secret-lab
spec:
  serviceAccountName: config-reader
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: consumer
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: settings
          mountPath: /etc/lab-settings
          readOnly: true
        - name: private
          mountPath: /var/run/demo-secret
          readOnly: true
  volumes:
    - name: settings
      configMap:
        name: lab-settings
        defaultMode: 0444
    - name: private
      secret:
        secretName: lab-credentials
        defaultMode: 0440
```

Chú ý: `fsGroup: 10001` dùng với mode `0440` để process non-root có thể đọc projected Secret khi kubelet/volume permission phù hợp. Nếu quyền file ở cluster cụ thể khác, điều tra trước khi sửa.

```bash
kubectl apply --dry-run=server -f lab-consumer-pod.yaml
kubectl apply -f lab-consumer-pod.yaml

kubectl -n boundary-secret-lab wait \
  --for=condition=Ready pod/lab-consumer --timeout=120s

kubectl -n boundary-secret-lab get pod lab-consumer -o wide
```

**Kỳ vọng:** Pod chạy dù SA không có `get secret`. Điều này không phải bug RBAC: API permission của SA cho ứng dụng khác với quyền kubelet lấy các volumes cần thiết cho một Pod mà API đã cho phép tạo.

### Bước 5 — Kiểm tra nội dung ConfigMap, kiểm tra *sự hiện diện* Secret

```bash
kubectl -n boundary-secret-lab exec lab-consumer -c consumer -- sh -ec '
  id
  echo "ConfigMap:"
  cat /etc/lab-settings/mode
  test -r /var/run/demo-secret/api-key
  test -s /var/run/demo-secret/api-key
  echo "PASS: secret file exists and is readable (value not printed)"
  if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then
    echo "FAIL: API token was mounted"; exit 1
  fi
  echo "PASS: no automatic ServiceAccount token mount"
'
```

**Kỳ vọng:** `safe` được in; Secret file tồn tại và có thể đọc; API token không tự mount vào path thông thường. Chú ý đường dẫn có thể khác nếu cluster có admission mutation/explicit projection; cần xem PodSpec cuối. Không thực hiện `cat /var/run/demo-secret/api-key`; bài học là kiểm tra quyền mà không phơi bày giá trị.

**Kết luận:** Pod nhận dữ liệu Secret do PodSpec tham chiếu, **dù SA không được cấp quyền API `get secrets`**. Vì thế quyền của người/CI tạo Pod, khả năng mount/exec và sự hiện diện của Secret trong namespace là những ranh giới riêng, phải đặt policy.

### Bước 6 — Negative test: Pod privileged bị chặn bởi PSA

Lưu manifest `lab-denied-pod.yaml` (chỉ để kiểm chứng admission):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-denied
  namespace: boundary-secret-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Chỉ chạy **server-side dry-run**, không triển khai một Pod privileged:

```bash
kubectl apply --dry-run=server -f lab-denied-pod.yaml
```

**Kỳ vọng:** nếu Pod Security Admission thực thi `enforce=restricted`, server từ chối Pod. Nếu không, kiểm tra admission config, namespace labels, exemptions và Kubernetes version. PSA pass/fail ở đây **không kiểm tra** ai được mount Secret; đó cần admission policy chuyên biệt.

### Bước 7 — Đọc bảng kiểm chứng

| Kiểm tra | Kỳ vọng | Chứng minh |
| --- | --- | --- |
| SA get ConfigMap theo tên | `yes` | Role giới hạn chính xác object qua API |
| SA get Secret | `no` | Không có quyền API get trực tiếp |
| SA create Pod | `no` | SA không phải danh tính operator tạo Pod |
| Pod có Secret volume | File tồn tại, đọc được | Kubelet cấp dữ liệu cho Pod được phép |
| Pod tự mount SA token | Không | Không cung cấp token API không cần dùng |
| Privileged Pod dry-run | Bị từ chối | PSA Restricted được thực thi nếu cluster hỗ trợ |
| Secret có được mã hóa trong etcd? | **Chưa chứng minh** | Cần bằng chứng control-plane/KMS |
| Người đọc được file có bị chặn exfiltration? | **Chưa chứng minh** | Cần runtime/network/identity controls |

## 15. Lab B — Cập nhật ConfigMap và kiểm tra khác biệt với Secret

**Mục tiêu:** hiểu dữ liệu cấu hình mount qua volume có thể cập nhật theo kubelet và sự khác nhau với env var, `subPath`, Secret rotation. Lab dùng Pod ở mục 14, **chỉ thay ConfigMap công khai**, không rotate hoặc in credential.

### Bước 1 — Thay đổi config không nhạy cảm

```bash
kubectl -n boundary-secret-lab patch configmap lab-settings \
  --type=merge \
  -p '{"data":{"mode":"reviewed"}}'

kubectl -n boundary-secret-lab get configmap lab-settings \
  -o jsonpath='{.data.mode}{"\n"}'
```

**Kỳ vọng:** API server cho giá trị `reviewed`. Điều đó là trạng thái object ở API, không bảo đảm file được mount trong container đã đổi cùng thời điểm.

### Bước 2 — Quan sát projected ConfigMap trong Pod

```bash
kubectl -n boundary-secret-lab exec lab-consumer -c consumer -- \
  cat /etc/lab-settings/mode
```

Lần đầu có thể vẫn là `safe`, sau khi kubelet đồng bộ thì chuyển thành `reviewed`. Nếu không đổi, xem Pod mount kiểu nào, kubelet logs (operator-only) và thời gian propagation; không kết luận mọi cluster có SLA cập nhật giống nhau.

**Đánh giá:** với projected volume mount trực tiếp như ví dụ, dữ liệu có thể update eventual. Nếu ứng dụng đọc config một lần lúc startup, file đổi vẫn không có nghĩa cấu hình trong memory được reload.

### Bước 3 — So sánh mô hình env và subPath (không cần tạo thêm Pod)

| Cơ chế | Khi ConfigMap/Secret đổi | Hành động ứng dụng thường cần |
| --- | --- | --- |
| Volume projection bình thường | File được cập nhật eventually | Reload config hoặc mở/đọc lại file |
| Env var từ ConfigMap/Secret | Không đổi trong process đang chạy | Restart/recreate process/Pod |
| Mount file bằng `subPath` | Không nhận cập nhật tự động theo projected volume thông thường | Rollout/recreate mount |
| Dữ liệu trong connection pool | Có thể vẫn dùng key/token cũ | Reconnect/rotate và xử lý session |

**Kết quả bảo mật:** xoay vòng Secret phải kiểm chứng **consumer đã chuyển credential**, không chỉ xác nhận Kubernetes object mới. Trong hệ thống thật cần xử lý retry, dual credentials/overlap và revoke credential cũ.

### Bước 4 — Dọn đúng tài nguyên lab

```bash
kubectl -n boundary-secret-lab delete pod lab-consumer --ignore-not-found

kubectl -n boundary-secret-lab delete rolebinding config-reader-settings \
  --ignore-not-found
kubectl -n boundary-secret-lab delete role only-lab-settings \
  --ignore-not-found
kubectl -n boundary-secret-lab delete serviceaccount config-reader \
  --ignore-not-found

kubectl -n boundary-secret-lab delete \
  configmap lab-settings --ignore-not-found
kubectl -n boundary-secret-lab delete \
  secret lab-credentials --ignore-not-found

# Chỉ xóa namespace nếu bạn đã tạo và chắc chắn không
# có workload/tài nguyên của người khác:
# kubectl delete namespace boundary-secret-lab
```

Không dùng `kubectl delete secrets --all` hoặc xóa namespace dùng chung. Secret giả trong lab không cần revoke; với credential thật, xóa object Kubernetes **không thay thế** revoke credential ở database/provider.

## 16. Lab C — Kiểm tra cấu hình mã hóa và backup (operator-only, không đọc Secret thật)

**Mục tiêu:** trả lời những câu hỏi mà namespace-scoped `kubectl` không chứng minh được. Chỉ người vận hành cluster được phép thực hiện, dùng review cấu hình và metadata, **không in Secret giá trị thật, không đọc trực tiếp etcd records trong lab này**.

### 16.1. Checklist bằng chứng cần thu

1. Kube-apiserver có được cấu hình `--encryption-provider-config` hay cơ chế mã hóa tương đương của distribution/managed provider?
2. Có tài nguyên `secrets` trong encryption config không; **provider đầu tiên** đang dùng là gì?
3. Plugin KMS v2/AES configuration và key management có HA, lifecycle, authorization, audit và recovery không?
4. Những Secrets được ghi trước khi bật encryption đã được migration/rewritten thành định dạng mong muốn chưa?
5. Etcd data directories, snapshots/backup, object storage, restore env và KMS key backup có được mã hóa và giới hạn quyền?
6. Có bản sao Secret trong External Secrets operator, CSI sync, CI artifacts, cache hoặc observability logs không?
7. Đã chạy restore test trên môi trường cô lập chưa; có cách xác minh restore không mất khả năng decrypt không?
8. Audit policy cho Secret có tránh ghi body và metadata có retention phù hợp không?

**Không yêu cầu `kubectl get secrets -A -o yaml`, `etcdctl get /registry/secrets/...` hoặc giải mã private key** để hoàn thành lab. Các thao tác đó có thể làm lộ dữ liệu thật vào history/log và vượt scope cần thiết.

### 16.2. Đánh giá kết quả theo ba mức

| Trạng thái | Bằng chứng | Quyết định |
| --- | --- | --- |
| **PASS** | Mã hóa etcd cho Secrets, provider/trust/key rotation và backup được chứng minh, restore thử đạt | Cho phép theo policy còn lại |
| **UNKNOWN** | Managed cluster không cung cấp bằng chứng hoặc chưa có report restore | Yêu cầu operator/provider xác nhận, không tự tuyên bố an toàn |
| **FAIL** | Secret plaintext at rest trong môi trường bắt buộc encryption, KMS key không được quản trị, snapshots công khai | Khắc phục và điều tra phạm vi ảnh hưởng |

Khi nhà cung cấp quản trị etcd/keys, yêu cầu bằng chứng cấu hình/chứng nhận tương thích thay vì đòi truy cập root của control plane. Đừng dùng credential admin hoặc vô hiệu hóa TLS verification chỉ để “xem trạng thái” một môi trường được quản trị.

## 17. Admission policy: kiểm soát tham chiếu Secret theo workload

Pod Security Restricted giúp giảm host privileges, nhưng không cấm một Pod bình thường mount một Secret cùng namespace. Muốn giới hạn **Pod A chỉ được dùng Secret X**, cần một hoặc nhiều lớp:

- Tách namespace cho các nhóm có mức tin cậy khác nhau.
- Giới hạn ai được tạo/sửa Pod/Deployment và ai được dùng ServiceAccount nhạy cảm.
- Validating admission policy/webhook kiểm tra `volumes[].secret.secretName`, `env[].valueFrom.secretKeyRef`, `envFrom[].secretRef`, projected volume sources và các cách tham chiếu khác theo workload ownership.
- Kiểm tra Pod **sau mutation**: sidecar/operator có thể thêm mount hoặc env references.
- Giới hạn RBAC và quyền backend của secret operator/CSI/provider; không để quyền API namespace rộng tạo danh tính provider production.
- Với external stores, cấp secret theo workload identity (SA/namespace/trust domain/attestation), scope tới đúng path/key, TTL ngắn.

Ví dụ **chính sách khái niệm, không phải manifest Kubernetes chạy trực tiếp**:

```yaml
# PSEUDOCODE_POLICY: policy engine phải triển khai theo version cụ thể.
workload:
  namespace: shop
  serviceAccount: orders-app
  imageRepository: registry.example.invalid/team/orders-api
mayReferenceSecrets:
  - orders-db-auth
  - orders-client-tls
deny:
  - anyOtherSecretRef: true
  - privilegedOrHostPath: true
  - unapprovedServiceAccount: true
  - untrustedImageDigest: true
```

Đừng xem policy chỉ so một tên container là đủ. Khi app có initContainers, ephemeralContainers, envFrom, CSI volumes, projected volumes, operators và sidecar injection, cần hiểu tất cả đường mà credential có thể được phân phối.

### 17.1. Webhook fail-closed và rủi ro vận hành

Với policy bắt buộc bảo vệ Secret production, yêu cầu mới không được âm thầm thông qua khi verifier bất khả dụng. Tuy nhiên policy fail-closed cần HA, timeout, tính sẵn sàng, bypass review và quy trình khôi phục để không gây outage toàn cluster. Rà soát failurePolicy của webhooks và trường hợp ngoại lệ được audit.

## 18. Docker, Kubernetes Secret và BuildKit: tránh lẫn ngữ nghĩa

Người học DevSecOps thường thấy từ “secret” ở nhiều nơi:

| Ngữ cảnh | Cơ chế | Điều không nên giả định |
| --- | --- | --- |
| Docker `docker run --env ...` | Biến môi trường cho container | Không phải secret store; có thể bị lộ qua inspect, process/debug |
| Docker bind mount readonly | File host lộ ra container | Read-only chặn ghi, **không** chặn đọc/xuất file |
| Docker Swarm secrets | Cơ chế phân phối secrets cho Swarm services | Không phải mặc định áp dụng cho mọi container `docker run` |
| Docker BuildKit `RUN --mount=type=secret` | Cấp secret tạm ở bước build | Không phải runtime Secret của Kubernetes; build script vẫn có thể cố log/copy secret |
| Kubernetes Secret | API object + kubelet projection/env | Không tự mã hóa etcd, không tự rotate app credential |
| Kubernetes projected SA token | Token có audience/expiry cho workload | Không phải password database hay registry credential |
| CSI/external secret | Kết nối provider, có thể mount hoặc sync | Không mặc định tránh tạo bản sao ở etcd hoặc audit/log |

Ví dụ BuildKit **chỉ minh họa cú pháp, không chạy trực tiếp trong lab này**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=build_token \
    test -r /run/secrets/build_token
```

Không đưa giá trị token vào Dockerfile hay build argument. Dùng secret mount tránh đưa dữ liệu trực tiếp vào Dockerfile/image layers theo cơ chế của BuildKit, **nhưng** lệnh build độc hại có thể cố ý copy hoặc log secret. Builder trust và review vẫn cần. Runtime Kubernetes Secret là lớp khác, không thay bằng BuildKit mount.

## 19. GitOps, backup và việc xóa Secret

### 19.1. Bí mật trong Git

Nên để cấu hình không nhạy cảm trong Git có code review. Với secret thật, chọn một mô hình có kiểm soát:

- Secret chỉ ở external store, controller/CSI cấp cho workload theo identity.
- Secret mã hóa trong Git bằng SOPS/age/KMS với key policies chặt, giải mã chỉ tại môi trường deploy được phép.
- SealedSecret hoặc công cụ tương đương theo trust model được quản lý; đảm bảo riêng tư key giải mã và quy trình rotate.

**Mã hóa trước khi commit không tự bảo đảm Secret an toàn sau khi controller tạo Kubernetes Secret**. Nó vẫn cần RBAC, at-rest encryption, hạn chế mount và xử lý môi trường runtime. Encryption key của GitOps có thể bị lộ từ CI/controller nếu quyền quá rộng.

### 19.2. Backup chứa dữ liệu nhạy cảm

Một etcd backup có thể chứa rất nhiều Secrets, ConfigMaps, tokens và object lịch sử. Cần:

- Backup encryption và access control ở nơi lưu.
- KMS/key backup hoặc khôi phục key tương ứng; nếu chỉ có ciphertext không có key, restore có thể không dùng được.
- Giới hạn quyền chạy/đọc backup, không để CI app thường có thể tải snapshot toàn cluster.
- Thời hạn retention, quản lý version/snapshot cũ và xóa bản sao theo chính sách.
- Diễn tập restore vào môi trường cô lập, tránh tự kết nối ứng dụng khôi phục vào database/endpoint production ngoài ý muốn.
- Phân biệt **xóa Kubernetes Secret** và **thu hồi credential ở provider**. Xóa object không làm password/API token ngoài cluster vô hiệu.

### 19.3. Immutable không đồng nghĩa confidential

`immutable: true` với ConfigMap/Secret hạn chế sửa trực tiếp dữ liệu của object, có thể giảm một số thay đổi vô ý. Nhưng người có quyền xóa/tạo lại object, sửa Pod reference hoặc có quyền đọc vẫn có thể gây ảnh hưởng tùy quyền. Immutable không phải encryption, không phải rotation và không thay RBAC.

## 20. Multi-tenancy và blast radius

Kubernetes namespace cung cấp scope object/RBAC/admission policy, **không phải boundary kernel tuyệt đối**. Khi nhiều team dùng chung cluster:

1. Tách namespaces chứa Secrets theo chủ sở hữu và rủi ro dữ liệu; hạn chế shared default SA.
2. Không cho developers ở namespace nhạy cảm có quyền create Pod/unrestricted exec rồi nghĩ rằng cấm `get secrets` là đủ.
3. Enforce Pod Security và policies Secret references/hostPath/hostNetwork/privileged, kiểm tra cả init/sidecar và controller-created Pods.
4. Phân biệt node pools cho tenant không tin cậy; node root có thể truy cập secrets của Pods trên node.
5. Phân loại operator/CSI/backup controllers có quyền xuyên namespace; giảm scope và harden service accounts của chúng.
6. Dùng network policies/egress control và mTLS/workload identity để giảm khả năng credential bị dùng từ network/path không được phép.
7. Bảo vệ quota/ResourceQuota cho Secret/object/Pod creation để tránh DoS control plane.
8. Cảnh báo namespace labels bị hạ enforcement, webhook failure policy bị đổi hoặc RoleBinding/ClusterRoleBinding mở rộng quyền.

Một cluster thật sự multi-tenant cần thêm boundary ở node, CNI, control plane và secret backend; nếu nguy cơ cao, dùng cluster tách biệt.

## 21. Rủi ro và phương án phát hiện

| Sự cố | Dấu hiệu | Kiểm soát phòng ngừa/phát hiện |
| --- | --- | --- |
| Secret bị commit vào Git | Scanner/secret detection, Git history | Pre-commit/CI secret scan, revoke, rotate, history remediation |
| ConfigMap chứa password | Policy lint, configuration review | Phân loại dữ liệu, deny patterns chỉ là trợ giúp, review thủ công |
| SA có `list secrets` toàn namespace | RBAC scan, audit events | Role nhỏ nhất, hạn chế list/watch, review bindings |
| Pod lạ mount Secret production | Pod spec drift, admission/audit | Secret reference policy, tách namespace, giới hạn create Pods |
| Kubelet/node bị chiếm | Host EDR, auth failures, runtime process anomalies | Node hardening, isolation, credential rotation, rebuild |
| CSI/operator service account quyền quá lớn | ClusterRole review, unexpected provider paths | Workload identity, provider ACL, constrained RBAC, audit |
| Secret values in logs/audit | Data-loss scanners, log policy validation | Metadata-only secret audit, redaction, hạn chế debug |
| Credentials không đổi sau Secret rotation | Consumer auth failures, stale cert serial/connection | Reload/rollout test, overlap/revoke, expiry alerts |
| Etcd snapshot công khai | Storage access audit, compliance check | Encryption, network ACL, backup IAM, retention |
| Default SA token được mount không cần thiết | Pod audit/security scanner | `automountServiceAccountToken: false` |
| CRI/host socket được bind vào Pod | Admission denial, host mount inventory | Hạn chế hostPath/privileged; không coi RO socket là an toàn |

Không nên tự động đánh giá một secret an toàn chỉ vì không còn nằm trong API: bản sao có thể ở image, logs, node memory, CSI cache, backup hoặc external service.

## 22. Xử lý lỗi và kiểm tra đúng tầng

### 22.1. Pod không đọc được Secret file

Kiểm tra theo thứ tự:

1. Secret tên/namespace có đúng, object đã tồn tại trước khi Pod start và key đúng?
2. Pod volumes/volumeMounts có tham chiếu đúng, mountPath bị mount khác che khuất không?
3. Kubelet báo FailedMount/FailedCreate và có vấn đề network/API access không?
4. `defaultMode`, UID/GID, `fsGroup` có cho process đọc? CSI driver có semantics permission khác không?
5. Container có được admission mutate lại PodSpec không?
6. Secret/CSI provider có rotation/sync issue hoặc policy deny không?

**Không cấp ClusterRole get secrets toàn cụm hoặc cho Pod chạy privileged** chỉ để sửa một lỗi permission file.

### 22.2. App nhận secret cũ

Kiểm tra projected volume update timing, `subPath`, env var, process cache, reload, TLS contexts, connection pools và thứ tự rotate credential ở provider. Không ép xóa toàn bộ Secrets để buộc refresh.

### 22.3. KMS/plugin lỗi hoặc kube-apiserver không giải mã được

Đây là sự cố control-plane có thể ảnh hưởng cluster availability. Kiểm tra KMS endpoint health, key versions, logs có redaction, HA và lịch rotation. Phục hồi theo runbook/backup key đúng version; không vô hiệu hóa encryption hoặc ghi đè config tùy tiện trong production. Nếu không có quyền operator, báo lỗi và chuyển cho đội quản trị.

### 22.4. RBAC kiểm tra trả `Forbidden: cannot impersonate`

Đó có thể là quyền của **người kiểm thử**, không phải câu trả lời về quyền của SA đang muốn kiểm tra. Dùng tài khoản operator được phép hoặc SelfSubjectAccessReview với danh tính hợp lệ; không suy diễn “no” hoặc cấp quyền cluster-admin để lấy kết quả.

## 23. Case study: sáu tình huống cần phân tích

### Tình huống A — Password nằm trong ConfigMap nhưng cluster đã mã hóa etcd

Nhóm cho rằng mọi thứ an toàn vì etcd at rest đã bật. **Vấn đề:** ConfigMap vẫn là loại object được nhiều người đọc, authz quá rộng, audit/log/Git có thể lộ. Cần chuyển credential sang quản lý Secret phù hợp và rotate; không dựa vào encryption at rest để bù quá mức quyền đọc API.

### Tình huống B — SA không thể `get secrets` nhưng developer có `create pods`

Một developer có quyền tạo Pod trong namespace chứa credential. **Vấn đề:** có thể tham chiếu Secret cùng namespace rồi đọc file thông qua workload mà họ kiểm soát nếu không có policy chặn. Giới hạn create Pod, Secret references và exec; phân tách namespace theo trust.

### Tình huống C — Secret được mount read-only

Ứng dụng bị RCE và đọc file credential qua mount read-only. **Vấn đề:** read-only bảo vệ khỏi sửa file qua mount, **không** chống đọc/exfiltrate. Giảm blast radius qua identity scopes, TTL, network egress, app hardening và giám sát.

### Tình huống D — Secret được rotate nhưng container dùng env var cũ

Kubernetes Secret object đã đổi nhưng app tiếp tục đăng nhập bằng credential cũ. **Vấn đề:** env không tự cập nhật cho process đang chạy; cần restart/rollout, kiểm tra thành công với credential mới và revoke credential cũ đúng thời điểm.

### Tình huống E — Vault/CSI được dùng nên không có bản sao trong etcd

Operator đồng bộ từ Vault ra Kubernetes Secret để dùng `envFrom`. **Vấn đề:** nếu controller tạo Kubernetes Secret, dữ liệu vẫn tồn tại trong etcd; phải xác định provider mode, sync behavior, backups và quyền operator thay vì dựa vào nhãn “external”.

### Tình huống F — Credential đã bị lộ trong CI nhưng Pod đã bị xóa

Một Secret đã xuất trong CI log, sau đó Pod và Secret object được xóa. **Vấn đề:** token/password ngoài cluster vẫn có thể hợp lệ, logs/backup vẫn còn dữ liệu. Phải revoke/rotate tại issuer/provider, xử lý artifacts/log, đánh giá truy cập trái phép và xác định phạm vi dữ liệu.

## 24. Runbook ứng phó sự cố bí mật bị lộ

1. **Xác định loại credential:** DB/API token, TLS private key, ServiceAccount token, image pull token hay CA/KMS key.
2. **Khoanh vùng phạm vi:** issuer, principal, Secret namespace, Pods/nodes đã mount, repo/CI/log/backup bản sao và thời gian lộ.
3. **Ngăn tiếp tục sử dụng:** revoke/disable key hoặc giảm scopes ở provider, khóa quyền API/RoleBindings nếu cần, cô lập workload có dấu hiệu bị chiếm.
4. **Giữ chứng cứ có bảo vệ:** audit metadata, timeline, workload/image digest và hệ thống đã gọi bằng credential; tránh in thêm secret value trong incident ticket.
5. **Cấp credential mới:** bằng trusted issuer/secret store, giới hạn TTL và quyền; kiểm tra Pod/ứng dụng nhận key mới, reload hoặc rollout.
6. **Chuyển lưu lượng an toàn:** trong trường hợp cần overlap để tránh outage, giới hạn cửa sổ thật ngắn, có monitoring và deadline revoke.
7. **Rà soát node/control plane:** nếu nghi kubelet/root node/etcd/KMS bị chiếm, mở rộng scope tới Pods và dữ liệu mà thành phần đó có thể tiếp cận; cân nhắc reprovision node hoặc thay trust keys.
8. **Làm sạch bản sao:** Git history/CI artifacts/backups/logs theo chính sách; việc xóa một Secret object không khôi phục tính bí mật của key đã bị tiết lộ.
9. **Kiểm chứng hậu sự cố:** secret scan, RBAC/Pod/CSI policies, access logs của provider, auth failures với key cũ và restore/decrypt khả năng cần thiết.
10. **Rút kinh nghiệm:** thêm policy/lint, giảm rights, bảo vệ audit, thông báo stakeholder và thử lại negative tests.

**Không tự công bố sự cố đã khắc phục chỉ vì xóa object hoặc restart Pod.** Phải có bằng chứng credential cũ không còn được provider chấp nhận và không có quyền trái phép còn tồn tại.

## 25. Checklist triển khai và kiểm toán

### Phân loại, API và GitOps

- [ ] Cấu hình không nhạy cảm dùng ConfigMap; token/password/private key không được đặt vào ConfigMap.
- [ ] Secrets được cấp từ nguồn tin cậy, không nằm trong Dockerfile, image layers, Git plaintext, CI logs hoặc Pod annotations.
- [ ] RBAC chỉ cấp đúng verb/resource/namespace; hạn chế `list/watch secrets`, `pods/exec` và quyền tạo Pods.
- [ ] Các đường tham chiếu Secret (volume, `env`, `envFrom`, projected, CSI) được inventory và admission kiểm tra.
- [ ] ConfigMap/Secret thay đổi qua review/audit; integrity của config có owner, rollout và rollback.
- [ ] Admission/webhooks bắt buộc có fail behavior, exception và HA được quản lý.

### Control plane, etcd và KMS

- [ ] Kube-apiserver ↔ etcd TLS, etcd network ACL và kiểm soát credentials/backup đạt yêu cầu.
- [ ] Secrets được encryption at rest theo provider/KMS policy của cluster; kiểm chứng provider order đúng.
- [ ] Secrets cũ đã được đánh giá migration/reencryption; key rotation và KMS recovery được diễn tập.
- [ ] Etcd snapshots, GitOps secret backups và external store backups có mã hóa, ACL, retention.
- [ ] Audit policy không ghi request/response bodies chứa Secret; logs được giữ và bảo vệ phù hợp.
- [ ] KMS/plugin/operator có quyền tối thiểu, audit và monitoring tình trạng sẵn sàng.

### Kubelet, node và runtime

- [ ] Node authorizer/NodeRestriction, kubelet identity/rotation và Kubelet API security được review.
- [ ] Không có hostPath/runtime socket hay privileged Pods ngoài ngoại lệ được cấp phép.
- [ ] Secret mounts chỉ có ở container cần dùng, read-only, UID/GID/fsGroup và file mode đúng.
- [ ] Pod dùng non-root, `drop: ["ALL"]`, `allowPrivilegeEscalation: false`, seccomp phù hợp.
- [ ] Pods không cần Kubernetes API có `automountServiceAccountToken: false`.
- [ ] Workloads khác độ tin cậy không cùng node pool nếu threat model yêu cầu isolation mạnh.
- [ ] Runtime monitoring phát hiện mount/exec/egress và permission drift đáng nghi.

### Vòng đời và chứng cứ

- [ ] App xử lý rotation: env restart, volume projected update, cache reload, connections và revoke.
- [ ] Secret TTL và scope giảm mức ảnh hưởng khi key lộ.
- [ ] Negative tests RBAC/admission và test Pod mounts chỉ dùng giá trị giả.
- [ ] Có bằng chứng at-rest encryption từ control plane/managed provider, không chỉ `kubectl get secret`.
- [ ] Đã thử backup/restore và key recovery trên môi trường cô lập.
- [ ] Có kế hoạch thu hồi Secret và xử lý bản sao ở logs/Git/CI/etcd snapshots.
- [ ] Có runbook khi node/kubelet/KMS/secret operator bị nghi compromise.

## 26. Câu hỏi tự kiểm tra

1. ConfigMap khác Secret ở mục đích và chính sách quản trị như thế nào?
2. Vì sao `data: <base64>` trong Kubernetes Secret không đồng nghĩa đã mã hóa?
3. Tại sao một SA không có `get secrets` vẫn có thể được gán vào Pod đọc Secret volume?
4. Vai trò của kubelet đối với Secret của Pod đã được gán cho node là gì?
5. Việc đặt `automountServiceAccountToken: false` giải quyết điều gì và **không** giải quyết điều gì?
6. Khi bật encryption at rest cho `secrets`, người có RBAC `get secrets` còn đọc được bản rõ không?
7. Vì sao thứ tự providers trong EncryptionConfiguration quan trọng?
8. Mã hóa KMS có thay thế việc phân quyền đọc Secret qua API hay không?
9. Vì sao Secret env var không tự cập nhật khi object được sửa?
10. Vì sao mount `subPath` gây rủi ro sử dụng credential cũ?
11. Một Pod chỉ được chạy non-root và Restricted có tự bị cấm tham chiếu Secret bất kỳ cùng namespace không?
12. Lộ credential đã nằm trong CI logs thì xóa Pod/Secret có đủ không?
13. External Secrets Operator đồng bộ ra Kubernetes Secret có làm bí mật không còn nằm trong etcd không?
14. Với Secret nhạy cảm production, nên dùng audit `RequestResponse` rộng hay metadata-focused policy?
15. Tại sao không thể dùng `kubectl get secret -o yaml` để xác nhận etcd encryption at rest?

**Gợi ý:** (1) config không nhạy cảm so với credential với kiểm soát bí mật; (2) base64 có thể decode dễ; (3) kubelet lấy dữ liệu cho Pod được API cho phép, khác quyền API của SA; (4) projection/env và bảo vệ node; (5) bỏ token API auto mount, không chặn Secret volumes hay network; (6) có, API server giải mã cho identity được phép; (7) provider đầu mã hóa mới, providers còn lại có thể giải mã cũ; (8) không; (9) giá trị được chụp khi process tạo; (10) subPath không auto update; (11) không, cần secret-reference policy riêng; (12) không, revoke/rotate và xử lý bản sao; (13) không nếu có sync-to-Secret; (14) metadata để tránh ghi values; (15) API output được trả từ API server sau giải mã.

## 27. Tài liệu chuẩn và tham khảo

Đối chiếu tài liệu **đúng Kubernetes version và distribution** trước khi áp vào production:

- [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — dữ liệu cấu hình không nhạy cảm, projection và immutable.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — `data`/`stringData`, Secret types, volume/env, update behavior và security considerations.
- [Kubernetes: Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — EncryptionConfiguration, providers, KMS và re-encryption.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role/RoleBinding, `resourceNames`, `bind/escalate`.
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — token, workload API identity và projection.
- [Kubernetes: TokenRequest API and projected volumes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — token audience, expiration và automount.
- [Kubernetes: Kubelet Credential and Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/) — giới hạn quyền của kubelet.
- [Kubernetes: NodeRestriction](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction) — admission bảo vệ object/labels liên quan node.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — giới hạn quyền runtime, không phải secret-specific ACL.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit policy levels, hậu quả ghi request/response bodies.
- [Kubernetes: CSI Volumes](https://kubernetes.io/docs/concepts/storage/volumes/#csi) và tài liệu của provider/driver đang dùng — quản lý secret mount từ storage/provider.
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/) — tránh rò rỉ secrets qua Dockerfile/ARG trong quá trình build.

Các công cụ external secret, CSI, workload identity và managed Kubernetes có cơ chế khác nhau. Không dựa vào cú pháp ví dụ hoặc lời quảng cáo “encrypted” để kết luận không có bản sao secrets trong API/backup.

## 28. Ghi nhớ

**Bảo vệ cấu hình và bí mật của cụm là bảo vệ toàn bộ đường đi của dữ liệu.** ConfigMap phù hợp cho cấu hình không nhạy cảm; Secret chỉ là **abstraction** phân phối dữ liệu nhạy cảm, không tự làm base64 thành mã hóa và không tự ngăn ứng dụng đang có file mount đọc credential. Cần ràng buộc **RBAC + quyền tạo Pod/exec + admission Secret references**, bật/kiểm chứng **etcd encryption at rest** và bảo vệ TLS/KMS/backup, giới hạn node/kubelet/CSI access, dùng workload identity và secret rotation có kiểm chứng. Một hệ thống chỉ đạt yêu cầu khi có **positive/negative tests ở đúng ranh giới**, theo dõi credentials hết hạn/bị lộ và quy trình revoke/recovery đáng tin cậy.
