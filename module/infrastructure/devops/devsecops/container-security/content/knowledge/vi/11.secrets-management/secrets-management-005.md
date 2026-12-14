# Phân quyền truy cập bí mật theo workload

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Quản lý bí mật  
> **Chủ đề:** Phân quyền truy cập bí mật theo workload  
>
> **Câu hỏi trọng tâm:** Hai container cùng chạy trong một Kubernetes cluster nhưng phục vụ các nghiệp vụ khác nhau. Làm thế nào bảo đảm **dịch vụ thanh toán chỉ đọc credential thanh toán**, dịch vụ báo cáo không thể đọc credential đó, và khi một Pod bị xâm nhập, kẻ tấn công không thể lấy thêm toàn bộ secrets của namespace, cluster hoặc cloud account?

## 1. Mục tiêu học tập và vị trí trong DevSecOps

Container workloads cần bí mật để xác thực tới database, message broker, API của bên thứ ba, signing service hoặc các hệ thống nội bộ. Một hệ thống có thể đã dùng secret manager và mã hóa dữ liệu, nhưng **nếu mọi workload dùng chung một credential có quyền rộng**, việc một container bị xâm nhập vẫn có thể ảnh hưởng nhiều hệ thống khác.

Vấn đề cốt lõi của bài không phải chỉ là “đưa password vào Kubernetes Secret” mà là **thiết kế danh tính và ủy quyền chính xác cho từng workload**, thực thi được ở mọi điểm truy cập, có bằng chứng kiểm thử và thu hồi được khi sự cố xảy ra.

Sau bài này, người học có thể:

1. Phân biệt **secret**, **workload identity**, **service account**, **principal**, **resource**, **action**, **scope**, **policy** và **effective permission**.
2. Thiết kế quyền theo **least privilege**, **need-to-know**, **separation of duties** và **default-deny**.
3. Tách quyền đọc secret qua **Kubernetes API**, quyền **Pod được tham chiếu/mount Secret**, và quyền **process trong container đọc file đã mount**.
4. Giải thích vai trò của **Kubernetes ServiceAccount, RBAC Role/RoleBinding**, projected service account tokens, **token audience/expiry** và admission policies.
5. Áp dụng phân tách theo workload, namespace, môi trường, tenant, secret path/version và hành động `read`, `list`, `write`, `rotate`, `delete`.
6. Đánh giá các mô hình cấp secret: Kubernetes Secret volumes, environment variables, CSI Secret Store, external secrets operator và runtime secret manager.
7. Liên kết cloud IAM/workload identity federation hoặc Vault Kubernetes auth với service identity mà không nhúng static cloud credentials.
8. Xây dựng phân quyền cho Docker/Compose/Swarm và CI/CD mà không nhầm **build-time secrets** với **runtime secrets**.
9. Kiểm tra đường tấn công **Pod creation**, token theft, metadata service abuse, secret path traversal, wildcard policies và confused deputy.
10. Thiết kế **rotation/revocation**, TTL, audit, anomaly detection, emergency access và incident response theo workload.
11. Thực hành kiểm chứng quyền **được phép và bị từ chối** trong namespace lab, không hiển thị giá trị secret thật.
12. Đánh giá chính sách bằng ma trận **principal × secret × action × environment × conditions**, không chỉ nhìn một dòng YAML.

Bài thuộc module **DEVSECOPS_CONTAINER_SECURITY**: kiểm soát này bổ sung cho image thiết kế tối thiểu, SBOM/scan, bảo vệ registry, Linux privileges, Pod Security, network policy, runtime monitoring và xử lý sự cố. Hạn quyền secret không thay thế các lớp khác nhưng **giảm blast radius** khi một lớp phòng thủ bị vượt qua.

## 2. Bí mật và danh tính workload: phân biệt trước khi cấp quyền

### 2.1. Những gì được coi là secret

Ví dụ thường gặp:

- Database password, application API key, OAuth client secret.
- Private key của TLS/mTLS, SSH deploy key, signing key.
- Cloud access key hoặc short-lived access token.
- Connection string có chứa password.
- Token của service-to-service authentication.
- Credentials của registry dùng pull/push image.
- Encryption key hoặc key-wrapping credentials.
- Secret dùng cho bootstrap/CI build, khác với credential runtime.

**Không phải mọi thông tin cấu hình đều là secret.** Database hostname, queue name hoặc HTTP port thường không cần secret manager. Tuy nhiên, một connection string bao gồm password phải được xử lý như bí mật dù nó được đặt trong key tên `DATABASE_URL`.

### 2.2. Principal và workload identity

**Principal** là thực thể được hệ thống ủy quyền nhận diện, ví dụ:

- Kubernetes ServiceAccount `system:serviceaccount:payments:api`.
- Cloud IAM principal được liên kết qua workload identity federation.
- Vault auth entity/alias gắn với một Pod/service identity.
- Docker Swarm service hoặc external secret manager client identity.
- CI job/workflow identity với issuer, subject, audience và thời hạn token.

**Workload identity** là cách một process hoặc workload chứng minh nó là ai với secret provider. Identity đáng tin phải được cấp và xác minh qua ranh giới có kiểm soát; **một nhãn Docker image, tên Pod hoặc biến môi trường `APP_NAME=payments` không đủ làm chứng chỉ danh tính**.

### 2.3. Resource, action và effective privilege

| Thành phần | Ví dụ | Câu hỏi kiểm soát |
|---|---|---|
| Principal | `payments/api-serviceaccount` | Workload này thực sự được xác thực là ai? |
| Resource | `kv/prod/payments/db-readonly` | Chỉ secret cụ thể hay cả namespace/path? |
| Action | `read`, `list`, `update`, `rotate` | Có được phép viết/xóa hay chỉ đọc? |
| Scope | `production/payments` | Có bị lan sang dev/tenant khác không? |
| Condition | Audience, TTL, namespace, labels, claims | Yêu cầu bổ sung nào được xác minh từ nguồn đáng tin? |
| Decision | Allow/Deny | Cơ chế nào thực thi tại điểm gọi API? |
| Evidence | Auth log, deny test, audit trail | Có chứng minh quyền hoạt động thực tế không? |

**Effective privilege** là tổng quyền thực có thể đạt được qua **mọi đường truy cập**, không chỉ quyền khai báo trong một Role. Ví dụ: một Pod không có RBAC `get secrets` nhưng có thể đọc file Secret mà kubelet đã mount cho nó.

## 3. Vì sao phân quyền theo workload quan trọng?

### 3.1. So sánh tài khoản dùng chung với danh tính tách biệt

Thiết kế yếu:

```text
web-api       ┐
billing-job   ├── dùng chung SECRET_MANAGER_ADMIN_TOKEN
report-worker ┘
                    ↓
            Đọc/sửa/xóa mọi secret
```

Thiết kế tốt hơn:

```text
web-api           → identity web-api       → chỉ đọc kv/prod/web/session-key
billing-job       → identity billing-job   → chỉ đọc kv/prod/billing/charge-api
report-worker     → identity report-worker → chỉ đọc kv/prod/reports/warehouse-ro
rotation-controller → identity rotator     → có quyền rotate trên tập secret được duyệt
```

Khi `report-worker` bị RCE, kẻ tấn công vẫn có thể dùng **quyền của report-worker**, nhưng không có lý do để được phép đọc `billing/charge-api`. Đây là **giới hạn hậu quả**, không phải bảo đảm RCE không gây hại.

### 3.2. Sơ đồ ranh giới tin cậy

```mermaid
flowchart LR
    subgraph NS["Namespace payments"]
      API["api workload - SA api"]
      JOB["settlement workload - SA settlement"]
    end
    subgraph ID["Identity/authorization"]
      AUTH["K8s API RBAC / Cloud IAM / Vault policy"]
    end
    subgraph STORE["Secrets"]
      S1["db-readonly"]
      S2["payment-provider-token"]
      S3["rotation-admin"]
    end
    API -->|"Read only S1"| AUTH
    JOB -->|"Read only S2"| AUTH
    AUTH -->|"Approved read"| S1
    AUTH -->|"Approved read"| S2
    AUTH -. "Default deny" .-> S3
```

Đây là **sơ đồ chính sách mong muốn**, không chứng minh các đường đi đã bị chặn. Kubernetes có cơ chế secret volume khác Kubernetes API RBAC và external secret managers có chính sách riêng; phải kiểm chứng từng đường.

### 3.3. Các đặc tính cần có của phân quyền tốt

- **Least privilege:** không cấp `list`, `delete`, wildcard `*` nếu chỉ cần đọc một key.
- **Need-to-know:** mỗi workload thấy đúng secret phục vụ nghiệp vụ.
- **Separation of duties:** app đọc, rotation service cập nhật; admin phê duyệt policy khác publisher.
- **Default-deny:** không có policy cho phép thì access bị từ chối.
- **Short-lived credentials:** hạn chế thời gian token bị lợi dụng.
- **Binding với workload:** không dựa vào tên biến/nhãn do app tự khai.
- **Auditability:** actor/secret/action/decision/time có thể truy vết.
- **Revocability:** có cách thu hồi principal/credential và cắt quyền nhanh.
- **Testability:** có deny tests để chứng minh workload A không đọc secret B.

## 4. Ma trận quyền: bắt đầu từ nhu cầu nghiệp vụ

### 4.1. Ví dụ ứng dụng thương mại điện tử

Giả sử môi trường `prod` có bốn workloads:

| Workload | Danh tính | Secret cần dùng | Hành động | Không được phép |
|---|---|---|---|---|
| `checkout-api` | `sa-checkout` | `checkout/db-readonly`, `checkout/payment-public-client` | Read | Secret của reporting, rotate/write |
| `payment-worker` | `sa-payment-worker` | `payment/processor-token` | Read | DB admin, reporting secret |
| `reporting-job` | `sa-reporting` | `reporting/warehouse-ro` | Read | Payment token, secret list rộng |
| `secret-rotator` | `sa-rotator` | `payment/processor-token` | Read/rotate theo workflow | Secret ngoài payment path |

Không xem tên tài nguyên là đủ xác nhận quyền. Hệ thống external secret store có thể dùng path policies và actions khác, Kubernetes API dùng verbs `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`. Quy tắc phải được **dịch đúng sang cơ chế cụ thể**.

### 4.2. Cần định nghĩa scope theo nhiều chiều

Ma trận production nên có:

1. **Môi trường:** dev, staging, prod tách trust domain.
2. **Tenant/khách hàng:** workload tenant A không đọc tenant B.
3. **Ứng dụng và chức năng:** payment, reporting, billing.
4. **Loại credential:** read-only DB khác admin credential.
5. **Đích đến:** chỉ DB/service endpoint thực cần.
6. **Thời gian:** TTL/expiry, lịch rotation.
7. **Nguồn danh tính:** SA/workload issuer + claims được kiểm chứng.
8. **Network/egress:** các đích có thể kết nối tới, không là thay thế của IAM.
9. **Trạng thái:** active, deprecated, revoked, break-glass.
10. **Owner:** ai phê duyệt và kiểm tra định kỳ.

### 4.3. Principle of least privilege cũng áp cho **secret nội dung**

Ngay cả khi workload được phép đọc đúng một secret, credential nằm trong đó nên có quyền tối thiểu **ở hệ thống đích**:

- DB account chỉ `SELECT` nếu workload không ghi.
- Cloud token chỉ truy cập bucket/prefix cần thiết.
- Payment API key chỉ thao tác charge/refund mà workload thật cần.
- Token chỉ dành cho môi trường production nếu có nhu cầu, không dùng cho sandbox.
- Cert/private key gắn service identity và purpose hẹp.

Nếu secret tên `db-readonly` nhưng chứa DB admin password, Kubernetes RBAC hẹp **không làm password trở thành read-only**. Cần kiểm tra cả policy phía hệ thống tiêu thụ credential.

## 5. Ba lớp quyền riêng biệt trong Kubernetes

### 5.1. Quyền 1 — Truy cập Kubernetes API tới Secret object

Kubernetes **RBAC** quyết định một principal có được gọi API để `get`, `list`, `watch`, `update`... resource `secrets` không. Ví dụ một ServiceAccount có Role `get` một Secret cụ thể có thể trực tiếp yêu cầu Secret qua API nếu nó có token/API access và policy cho phép.

Đặc biệt:

- `list` hoặc `watch` secrets thường cho phép đọc nội dung nhiều Secret của scope; **không cấp** chỉ để “nhìn tên”.
- `get` với `resourceNames` có thể thu hẹp vào **tên Secret cụ thể** trong namespace.
- `resourceNames` không giải quyết đầy đủ trường hợp muốn `create` theo resource name hoặc mọi lọc `list/watch`. Nếu không cần list/watch, đừng cấp.
- Role/RoleBinding trong namespace kiểm soát tài nguyên namespace; tránh ClusterRoleBinding không cần thiết.
- RBAC là cơ chế additive allow trong Kubernetes RBAC mặc định; “không có allow” là deny, không có generic deny rule để override các RoleBindings khác đã cấp.

### 5.2. Quyền 2 — Pod được tham chiếu Secret qua volume/env

Đây là điểm **cực kỳ quan trọng**: **Pod không cần Role `get secrets` gán cho ServiceAccount của nó để kubelet mount một Kubernetes Secret vào Pod.** Kubelet dùng quyền/phạm vi truy cập của node và cơ chế secret delivery của Kubernetes để lấy Secret cần cho Pod.

Hệ quả:

- Một user/controller có quyền **tạo Pod trong namespace** có thể tạo Pod tham chiếu Secret hiện có trong namespace và đọc nội dung qua process trong Pod, ngay cả khi user đó **không có quyền API `get secret`** trực tiếp.
- Chặn `get` trong Role của Pod ServiceAccount **không tự ngăn** app đọc file Secret đã mount.
- Nếu một người có thể sửa PodTemplate/Deployment và chỉ định secretRef tùy ý, họ có thể gián tiếp đưa Secret vào workload do họ kiểm soát.
- Phân quyền tạo/sửa workload, admission validation và namespace separation phải được đưa vào threat model.

**Phân biệt:** RBAC kiểm soát API requests đến Secret objects; Pod admission/pod spec và kubelet secret delivery kiểm soát việc Secret xuất hiện trong container. Không được đánh đồng hai đường này.

### 5.3. Quyền 3 — Process có thể đọc file đã mount hay không

Sau khi kubelet mount Secret volume, kernel filesystem permissions quyết định **process nào trong container** có thể đọc file:

- File mode, UID/GID và group access.
- `runAsUser`, `runAsGroup`, `fsGroup` khi được áp dụng và tương thích với volume.
- Các processes khác **trong cùng Pod** có thể có đường truy cập tùy volume mounts và process/container isolation.
- Khi app chạy root hoặc có capabilities không cần, việc bảo vệ bằng file mode có thể yếu hơn.
- `readOnlyRootFilesystem` không tự làm Secret volume biến mất hay ngăn process đọc Secret đó.
- Secret volume có thể được mounted read-only, nhưng read-only **không có nghĩa confidential** với process đã được cấp quyền đọc.

**Câu hỏi thực tế:** nếu sidecar debug trong Pod có cùng Secret volume mount, nó có thể đọc bí mật hay không? Cần xem mount scope, securityContext và process credentials; không mặc định an toàn vì nó ở container khác.

## 6. ServiceAccount: danh tính của Pod, không phải “quyền đọc mọi Secret”

### 6.1. Default ServiceAccount và danh tính riêng

Mỗi Kubernetes namespace có ServiceAccount `default`. Dùng chung `default` cho mọi Pod khiến khó kiểm soát IAM/RBAC và audit theo workload.

Mẫu tốt:

```text
namespace payments
  ServiceAccount checkout-api
  ServiceAccount payment-worker
  ServiceAccount reports-reader
  ServiceAccount secret-rotator
```

Mỗi ServiceAccount chỉ được bind đúng Role và external identity phù hợp. **Không coi riêng tên SA là credential**: API server và external provider phải xác thực token/claims đúng.

### 6.2. Projected ServiceAccount token

Kubernetes hiện đại có cơ chế **projected, bounded service account tokens** thông qua TokenRequest và projected volumes, giúp token có audience/expiry so với việc tạo long-lived static tokens theo cách cũ.

Các tính chất cần kiểm tra:

- Token được cấp cho **SA nào** và namespace nào.
- Audience là Kubernetes API, secret broker hoặc external provider nào.
- Token còn hiệu lực bao lâu, được rotation theo cơ chế nào.
- Token có bị mount vào Pod không cần sử dụng Kubernetes API không.
- Token có bị lộ qua logs, HTTP endpoints hoặc volume mounts không.
- External provider có verify issuer, signature, audience, expiration và binding claims đúng không.

Ví dụ:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-api
  namespace: payments
automountServiceAccountToken: false
```

`automountServiceAccountToken: false` giúp tránh tự động mount Kubernetes API token khi app **không cần API token**. Nó không ngăn Secret volumes do Pod khai báo được mount, và không tự gỡ cloud credentials nếu chúng được cấp qua đường khác.

### 6.3. Khi cần token cho secret provider

Nếu dùng workload identity federation hoặc external secret manager cần projected token, **không nên bật auto-mount toàn bộ token mặc định một cách mù quáng**. Xác định token audience/expiry và mount chính xác; tùy provider, CSI driver/sidecar hoặc admission system có thể quản lý việc nhận token.

Ví dụ projected token **mẫu**, chỉ cho hệ thống hỗ trợ:

```yaml
volumes:
  - name: external-auth-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: secret-broker.example.internal
            expirationSeconds: 3600
```

Đây chỉ là đoạn PodSpec. Nếu app không cần đọc token trực tiếp, để driver/broker quản lý thay vì mount token cho ứng dụng. External secret provider phải kiểm tra audience chính xác; không coi `audience` bất kỳ là bằng chứng ủy quyền.

### 6.4. Chủ đề cần lưu ý khi audit

Một Pod có thể dùng nhiều nguồn danh tính: Kubernetes SA token, cloud workload identity, sidecar auth, mTLS cert hoặc Node credentials thông qua các đường ngoài ý muốn. **Effective permissions là hợp của các đường được phép**, không chỉ các verbs trong một Role.

## 7. RBAC `get secrets`: ví dụ chỉ khi workload cần gọi Kubernetes API

### 7.1. Role hẹp nhất theo tài nguyên

Giả sử một chương trình có yêu cầu **đọc Kubernetes Secret thông qua Kubernetes API** (không phải chỉ mount), ví dụ một controller nội bộ được review. Role minh họa:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: secret-api-reader
  namespace: payments
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-secret
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["checkout-db-ro"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: secret-api-reader-bind
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: secret-api-reader
    namespace: payments
roleRef:
  kind: Role
  name: read-one-secret
  apiGroup: rbac.authorization.k8s.io
```

**Giới hạn của ví dụ:** Role cho phép `get` một Secret trong namespace nhưng app vẫn cần được cấp **token có hiệu lực và quyền mạng tới API server** theo thiết kế. SA khai báo `automountServiceAccountToken: false` để không tự mount token cho mọi Pod; controller chủ động yêu cầu projected token với audience phù hợp và được phê duyệt khi cần.

### 7.2. Những quyền **không được cấp** trong ví dụ

- `list`: không cần liệt kê mọi Secret.
- `watch`: không cần stream thay đổi.
- `create`, `update`, `patch`, `delete`: đọc không bao gồm quyền viết.
- `get` trên mọi Secret bằng cách bỏ `resourceNames`.
- ClusterRoleBinding toàn cluster.

Lưu ý: Kubernetes API RBAC có thể có **quyền bổ sung từ RoleBindings/ClusterRoleBindings khác**. Không kết luận Role này là quyền duy nhất trước khi kiểm tra effective bindings.

### 7.3. Cần phân biệt người tạo/sửa RoleBinding

Nếu một actor được phép tự tạo RoleBindings gắn Role/ClusterRole có sẵn theo phạm vi quyền của họ, hoặc có quyền bind/escalate được cấp, việc họ thay chính sách có thể mở rộng quyền. Kubernetes RBAC có cơ chế ngăn một số privilege escalation qua RBAC object operations, nhưng **không được dựa vào một file Role yaml để đánh giá toàn bộ RBAC graph**.

Kiểm tra:

- Ai có thể sửa ServiceAccount, Role, RoleBinding?
- Ai có quyền `bind`/`escalate` hoặc admin đặc biệt?
- Ai có thể tạo Pods/Deployments sử dụng SA đó?
- Ai có thể `exec` vào Pod, tạo ephemeral debug containers hoặc truy cập logs?
- Ai có thể đọc SA tokens qua mounts/máy host/backup?
- Ai có quyền admin của external secret manager/IAM?

## 8. Mô hình mount Secret theo Pod và giới hạn process

### 8.1. Dùng Secret theo volume thay vì environment khi phù hợp

Đối với ứng dụng có thể đọc credential từ file, secret volume thường có lợi:

- Giá trị không tự nằm trong environment của mọi process được fork.
- Một số Secret volumes có thể được kubelet cập nhật khi Secret thay đổi (không phải tức thì).
- Có thể quản lý file mode và mount scope.
- Giảm nhu cầu biến secret thành command line args hoặc logs.

Ví dụ đoạn PodSpec dùng Secret sẵn có:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-demo
  namespace: payments
spec:
  serviceAccountName: checkout-api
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
      image: registry.example.invalid/payments/checkout@sha256:<REAL_DIGEST>
      volumeMounts:
        - name: db-credential
          mountPath: /run/credentials
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: db-credential
      secret:
        secretName: checkout-db-ro
        defaultMode: 0440
        items:
          - key: password
            path: db-password
```

Đây là **template không thể deploy nguyên văn** vì digest giả và namespace/Secret chưa có sẵn. Cần kiểm tra file owner/group behavior trên cluster/runtime cụ thể; `fsGroup` có thể giúp cấp quyền đọc theo group cho secret volumes nếu chính sách và driver tương thích.

### 8.2. Secret volume không tự cô lập mọi process trong Pod

- Container nào mount đúng volume/path có thể đọc file theo quyền hệ thống.
- Một sidecar được cấp secret mount sẽ có quyền tương ứng; không coi sidecar là mặc định tin cậy.
- Container có lỗi RCE nhưng được phép đọc file secret thì attacker có thể sử dụng secret đó **theo quyền app**.
- Nếu Pod bị cho `hostPID`, `privileged`, mount Docker/containerd socket hoặc host filesystem, blast radius có thể vượt thiết kế.
- Secret file được mount read-only vẫn có thể **được đọc/copy ra ngoài** bởi process có quyền.

Chính sách đúng không phải “không ai có thể đọc secret” mà là “**chỉ process/workload thật sự cần được đọc**, và token đó có phạm vi giới hạn tại hệ thống đích”.

### 8.3. Chỉ mount những key cần thiết

Nếu Kubernetes Secret chứa nhiều keys:

```yaml
items:
  - key: username
    path: username
  - key: password
    path: password
```

Chỉ chọn keys cần thiết; tốt hơn nữa là tách secret theo nhu cầu nghiệp vụ và lifecycle/ownership nếu các keys có người tiêu thụ khác nhau. Việc dùng một Secret chứa cả DB readonly và admin password rồi chỉ lọc path trong Pod là một phương án cần review kỹ, vì actor có quyền tham chiếu/reconfigure Pod có thể thay `items`.

### 8.4. Environment variables: tiện nhưng có hệ quả

```yaml
env:
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: checkout-db-ro
        key: password
```

Khi Secret được inject vào environment:

- App/process có thể vô tình log environment hoặc tạo error dumps.
- Child processes có thể kế thừa environment.
- Một số công cụ quan sát/debug có thể hiển thị môi trường tùy quyền.
- Giá trị env đã truyền cho process **không được cập nhật trực tiếp** chỉ vì Kubernetes Secret object thay đổi; cần restart/recreate Pod/process để nhận giá trị mới.

File mount cũng không “tự đảm bảo app đọc lại”: khi kubelet cập nhật nội dung volume, app phải có cơ chế reload hoặc mở file mới.

## 9. Namespace, tenant và quyền tạo Pod: chống đường đi vòng

### 9.1. Namespace là scope quản trị, không phải sandbox hoàn chỉnh

Kubernetes Secrets là namespaced resources. Một Pod thường chỉ tham chiếu trực tiếp Kubernetes Secret trong **cùng namespace** qua secret volume/`secretKeyRef`. Namespace giúp tổ chức các boundary, nhưng:

- Actor có quyền tạo/sửa Pods trong namespace có thể tạo workload nhận Secret của namespace đó.
- Actor có quyền sửa Deployment/PodTemplate có thể thay secretRef/volumeMounts.
- Actor có quyền `exec` vào Pod đã mount secret có thể tìm cách đọc file theo quyền process hiện có.
- Node/kubelet/admin cluster có quyền nhạy cảm ngoài namespace scope.
- Cross-namespace access vẫn có thể xuất hiện qua external secret store/CSI/IAM nếu cấu hình sai.

### 9.2. Một đường tấn công không cần `get secrets`

Giả sử người dùng A không có API permission `get secret` nhưng có quyền tạo Pod tùy ý trong `payments`:

```mermaid
sequenceDiagram
    participant U as User có create Pod
    participant API as Kubernetes API
    participant K as Kubelet
    participant S as Secret checkout-db-ro
    participant P as Pod do User tạo
    U->>API: Create Pod tham chiếu checkout-db-ro
    API-->>K: Pod đã được chấp nhận
    K->>S: Lấy Secret bằng cơ chế của node
    K->>P: Mount Secret volume
    U->>P: Điều khiển workload có thể đọc file
    Note over U,P: Không cần User tự gọi API get secret
```

Đây là mô hình rủi ro **trừ khi admission/namespace/policy hoặc quyền thao tác workload chặn được đường này**. Đừng quảng bá RBAC `resourceNames` như biện pháp bảo vệ toàn diện nếu một actor vẫn có thể tạo Pod tùy ý.

### 9.3. Cách bịt đường vòng

1. Tách namespaces theo trust boundary, môi trường và tenant khi cần.
2. Hạn chế **ai được create/update/patch Pods, Deployments, Jobs**.
3. Dùng admission policy để hạn chế **ServiceAccount, secret references, mounts, privileged settings, hostPath và image registries** theo workload.
4. Không cho developer dùng chung SA có cloud privilege rộng.
5. Hạn chế `pods/exec`, `pods/ephemeralcontainers` và các remote debugging permissions.
6. Áp Pod Security Admission phù hợp và network policy, dù chúng **không tự giải quyết authorization tới Secret**.
7. Dùng external secret manager áp identity-based policy nếu cần resource-level authorization mà native Pod secretRef không đáp ứng.
8. Kiểm tra platform admins, CI deployer và node operators như các principal nhạy cảm riêng.

### 9.4. Pod Security Standards giúp gì và không giúp gì?

Pod Security Standards hạn chế nhiều cấu hình đặc quyền như privileged containers, host namespaces/capabilities và một số volume types ở profile thích hợp. Chúng giúp giảm rủi ro Pod vượt host boundary, nhưng **không tự thực thi chính sách “checkout Pod chỉ được mount checkout-db-ro”**. Secret reference allowlist cần admission/custom policy tương ứng.

## 10. Các đường đọc bí mật phải được kiểm soát đồng thời

### 10.1. Một secret có thể đi qua nhiều lớp

```mermaid
flowchart TD
    W["Workload process"] --> ENV["Environment variable"]
    W --> VOL["Secret volume / CSI mount"]
    W --> API["K8s API: get secrets"]
    W --> EXT["External secret API"]
    ENV --> CRED["Credential material"]
    VOL --> CRED
    API --> CRED
    EXT --> CRED
    CRED --> DEST["Database / Cloud API / SaaS"]
    TOK["SA token / workload identity"] --> API
    TOK --> EXT
    POLICY["RBAC + admission + IAM + filesystem + network"] -. "Mỗi cơ chế kiểm một đường khác nhau" .-> W
```

### 10.2. Checklist effective access

Một bài kiểm tra quyền đầy đủ hỏi:

- Pod có Secret env/volume mounts nào?
- Có process khác cùng Pod đọc được không?
- Kubernetes SA có RBAC `get/list/watch secrets` không?
- User/CI nào có quyền sửa PodSpec hoặc dùng SA đó?
- Có external Vault/cloud IAM identity nào cấp thêm permissions không?
- Workload có thể lấy token từ metadata service hoặc instance role không?
- Có mount Docker/containerd socket, hostPath hoặc shared home directory không?
- Secrets có xuất hiện trong logs/config dumps/command line không?
- Credential có quyền gì **ở backend service**, kể cả khi Secret object chỉ đọc được?
- Khi credential hết hạn/đổi, process có tự reload và bị thu hồi không?

Chỉ nhìn RoleBinding mà bỏ qua mounts và cloud IAM là một **đánh giá thiếu phạm vi**.

## 11. K8s Secret object không tự là một secret-management platform hoàn chỉnh

### 11.1. Base64 không phải mã hóa

Kubernetes Secret dạng `data` chứa giá trị được biểu diễn bằng base64 trong manifest/API, **không phải encryption**. Bất kỳ actor được phép đọc Secret data vẫn có thể giải mã.

Kiểm soát riêng cần có:

- Encryption at rest cho dữ liệu Secret trong etcd/API storage theo cấu hình cluster phù hợp.
- Encryption key management/KMS và rotation policy khi khả dụng.
- RBAC và audit của API access.
- Bảo vệ etcd backup, cluster admin và kubelet/node accesses.
- Giới hạn secret injection tới Pod cần thiết.
- Network TLS/secret provider identity.
- Retention và cleanup của secret objects, snapshots, logs.

### 11.2. Secret update không đồng nghĩa credential được rotate hoàn toàn

Nếu Kubernetes Secret data được cập nhật:

- Secret volume thường nhận cập nhật **cuối cùng** thông qua kubelet sync/watch/cache với độ trễ; không nên cam kết tức thời.
- **Mount qua `subPath`** không được cập nhật tự động theo cơ chế project secret volume thông thường.
- Environment variable từ Secret không tự đổi trong process đang chạy.
- App có thể giữ credential cũ trong memory, pool connections hoặc cached config.
- Backend database/API vẫn phải thực hiện **credential rotation/revocation** thật; chỉ đổi Kubernetes Secret không thay quyền trong backend.

Một Secret được đánh dấu immutable có thể cần được **thay bằng object mới** khi rotation theo chiến lược phù hợp; không cố patch nội dung object immutable.

### 11.3. Secret ownership và lifecycle

| Thuộc tính | Ví dụ |
|---|---|
| Secret owner | Team payments |
| Back-end account | DB user `checkout_ro` |
| Workload consumers | `checkout-api` |
| Scope | prod/payments |
| Action | DB SELECT trên schema cần thiết |
| Provisioning | External secret manager + controlled sync |
| Rotation | Có hỗ trợ dual credentials, TTL/expiry |
| Revocation | Disable DB account/token |
| Audit | Principal, secret version, access decision |
| Recovery | Owner approval và break-glass procedure |

Lưu metadata này **không kèm secret values**. Điều quan trọng là secret không trở thành “credential mồ côi” không ai chịu trách nhiệm.

## 12. External secret manager: giữ bí mật ở đâu và ai có quyền lấy?

### 12.1. Lợi ích và giới hạn

Một external secret manager (ví dụ HashiCorp Vault hoặc các dịch vụ quản lý secret của cloud) có thể cung cấp:

- Policy theo principal/path/action, không chỉ phân quyền namespace.
- Short-lived/dynamic credentials, audit access và versioning.
- Rotation/revocation workflows, lease/TTL cho một số loại secret.
- Tích hợp KMS/HSM theo mức rủi ro.
- Đăng nhập qua workload identity federation hoặc Kubernetes auth.
- Tách người giữ secret, ứng dụng sử dụng và người quản trị quyền.

Tuy nhiên, **dịch vụ được phép đọc secret vẫn có thể bị RCE và lộ giá trị đó**. External secret manager giúp thu hẹp phạm vi, giảm tuổi thọ credential và theo dõi truy cập; không biến secret thành dữ liệu “không thể bị lấy”.

### 12.2. Mô hình ủy quyền đúng

```mermaid
flowchart LR
    P["Pod checkout-api"] --> T["Bound token / workload identity"]
    T --> B["Identity broker / provider auth"]
    B -->|"Verified issuer, audience, claims"| IAM["Provider IAM / Vault policy"]
    IAM -->|"Allow read kv/prod/checkout/db-ro"| SECRET["Secret version"]
    IAM -. "Deny payment-admin/reporting paths" .-> OTHER["Secret khác"]
    SECRET --> P
    AUDIT["Audit: identity + action + resource + outcome"] -.-> IAM
```

Khi review, cần xác nhận provider **thực sự kiểm tra** issuer, audience, expiry, namespace, ServiceAccount, workload binding/claims và các điều kiện khác theo cơ chế được hỗ trợ. Không tin vào header do app tự gửi chứa `service=checkout`.

### 12.3. Secret access không phải IAM token access

Hai loại quyền cần được tách:

1. **Auth credential:** token/identity chứng minh workload là `checkout-api`.
2. **Authorization policy:** principal đó được `read` tài nguyên `kv/prod/checkout/db-ro`, không được `list all` hay `delete`.

Một SA token hợp lệ **không mặc nhiên** được đọc mọi secret. Provider phải kiểm tra policy. Nếu nhiều workloads cùng được ánh xạ vào một external principal có `secrets:*`, bạn đã mất tác dụng phân tách workload ở bên ngoài Kubernetes.

### 12.4. Key namespace và path naming không thay policy

Một cấu trúc thư mục dễ hiểu:

```text
kv/
  dev/
    payments/
      checkout/db-ro
      provider-token
  prod/
    payments/
      checkout/db-ro
      provider-token
    reporting/
      warehouse-ro
```

Tuy nhiên, tên path **không tự ngăn access**. Cần policy chặn wildcard `kv/prod/*` nếu workload chỉ dùng một path cụ thể. Đặc biệt với Vault KV v2, các API paths cho `data/` và `metadata/` khác nhau; `read data`, `list metadata` và các quyền viết/xóa cần được cấu hình theo **đúng mount/version**.

## 13. Vault Kubernetes auth: gắn danh tính service account với policy

### 13.1. Chuỗi xác thực khái niệm

Một mô hình phổ biến:

1. Pod hoặc agent nhận ServiceAccount token phù hợp.
2. Vault Kubernetes auth method xác minh token với Kubernetes hoặc cơ chế token review được cấu hình.
3. Vault role ánh xạ **ServiceAccount name và namespace** (cùng các điều kiện tương ứng) sang Vault policies.
4. Vault phát token có TTL/lease để đọc path được phép.
5. Workload/agent đọc secret từ Vault qua TLS.
6. Audit ghi access; token/lease được renew/revoke nếu loại credential hỗ trợ.

Cơ chế xác thực cụ thể, issuer/audience/JWT review và token TTL thay đổi theo Vault version/auth configuration. Không coi bất kỳ JWT nào có claims `sub` dạng SA là bằng chứng tin cậy nếu chưa xác minh chữ ký/issuer/audience.

### 13.2. Policy minh họa: đọc đúng một path

Ví dụ HCL dành cho **Vault KV v2 mount tên `kv`**:

```hcl
# Chỉ dùng minh họa; kiểm tra mount/version thực tế.
path "kv/data/prod/checkout/db-ro" {
  capabilities = ["read"]
}
```

Điều cố ý **không có**: `list` metadata, `create`, `update`, `delete` và quyền wildcard ở `kv/data/prod/*`.

Nếu workload phải đọc nhiều secrets, liệt kê đúng paths hoặc dùng cấp role/policy phù hợp; không mở wildcard toàn bộ production chỉ để giảm số dòng policy.

### 13.3. Chỉ map đúng ServiceAccount và namespace

Mô tả cấu hình auth role theo giả định:

```text
Vault role: checkout-prod
Bound Kubernetes ServiceAccount: checkout-api
Bound Kubernetes namespace: payments
Vault policies: checkout-db-ro
Token TTL: ngắn, do policy và app renewal khả thi
Token audience/issuer: phải khớp Kubernetes/Vault auth config
```

Không tạo một role dùng `bound_service_account_names=*` và `bound_service_account_namespaces=*` cho policy production nhạy cảm trừ trường hợp được review kỹ và có kiểm soát bổ sung.

### 13.4. Nguy cơ khi dùng một agent/sidecar chia sẻ

Nếu Vault Agent sidecar lấy secret và viết file cho app:

- Sidecar có quyền auth và quyền đọc secret được map.
- App có quyền đọc file nếu filesystem permissions cho phép.
- Nếu app bị chiếm và được phép đọc file, secret có thể bị lộ.
- Sidecar có thể có local listener/socket; không expose trái phép.
- Token/renewal/audit nằm ở agent, app và Vault; phải liên kết được principal với workload.
- Tùy cách template/reload, khi secret rotate app có thể chưa dùng bản mới.

Tách ranh giới sidecar/agent rõ ràng, không giả định “agent đọc thay nên app không có quyền với secret”.

## 14. Cloud Workload Identity Federation: tránh static cloud keys

### 14.1. Mục tiêu

Thay vì đưa một file cloud service account JSON hoặc access key dài hạn vào Kubernetes Secret, có thể dùng **workload identity federation** hoặc cơ chế provider-specific để exchange identity ngắn hạn lấy credentials có phạm vi hẹp.

Các nền tảng có cơ chế tích hợp khác nhau, ví dụ AWS EKS IRSA/Pod Identity, Google Kubernetes Engine Workload Identity Federation và Azure Workload Identity. **Không dùng một annotation/cấu hình từ provider A cho provider B**; kiểm tra tài liệu theo phiên bản cluster/provider.

### 14.2. Hai phía phải khớp

| Phía Kubernetes | Phía cloud IAM/provider |
|---|---|
| Namespace và ServiceAccount cụ thể | Principal trust condition tương ứng |
| Projected token issuer/audience/subject | Federated identity provider xác minh claims |
| Workload deployment identity | Role hoặc permission set chỉ gồm resource cần |
| Rotation token | Token/credential lifetime và revocation |
| Audit Kubernetes | Cloud API audit theo role/principal |
| Namespace isolation | Cloud IAM condition để không nhầm tenant/prod |

Khi workload `reporting-job` bị chiếm, nó không được impersonate `payment-worker` chỉ vì chúng chạy cùng cluster. Kiểm tra **ai được phép tạo Pod dùng SA đó** và cách cloud provider kiểm tra identity subject/trust conditions.

### 14.3. Cloud metadata service là một đường khác

Một node hoặc VM có **instance role** rộng và metadata service có thể trở thành đường lộ credentials nếu Pods có thể truy cập metadata service theo topology/runtime policy. Một design workload identity tốt cần đánh giá:

- Pod có thể lấy **node identity** ngoài chủ đích không?
- Instance role có quyền `secrets:*` hay được thu hẹp?
- Network egress/metadata server access controls có được thực thi không?
- CNI/runtime có bảo vệ hoặc cung cấp endpoint identity theo cơ chế nào?
- Có Cloud IAM audit phân biệt chính xác từng Pod/workload không?

Không coi Kubernetes RBAC cấm `get secrets` là đủ bảo vệ cloud secret manager.

### 14.4. Short-lived token có thể vẫn gây thiệt hại

TTL ngắn giảm cửa sổ lạm dụng nhưng **không ngăn kẻ tấn công dùng token ngay khi vừa lấy được**. Cần kết hợp:

- Scope action/resource hẹp.
- Audience đúng.
- Rate limits/quota và anomaly detection.
- Egress tới API endpoints cần thiết.
- Rotation/revocation.
- Device/tenant/environment separation.
- Process least privilege và runtime hardening.

## 15. Secrets Store CSI Driver: phân quyền tại provider và mount

### 15.1. Ý tưởng

**Secrets Store CSI Driver** cho phép Pod lấy secrets/keys/certificates từ external providers thông qua CSI volume ở một số môi trường hỗ trợ. Provider plugin và quyền cloud/Vault quyết định nó lấy được secret nào. Một ví dụ cấu hình `SecretProviderClass` có thể mô tả những objects được mount.

Đây là **một đường cấp secret riêng**, không đồng nghĩa với việc Pod có quyền `get secrets` trong Kubernetes API.

### 15.2. Luồng tổng quát

```mermaid
sequenceDiagram
    participant P as Workload Pod
    participant K as Kubelet
    participant C as CSI Driver/Provider
    participant I as Identity Provider
    participant S as External Secret Store
    P->>K: PodSpec có CSI volume/SecretProviderClass
    K->>C: NodePublishVolume yêu cầu mount
    C->>I: Xác minh workload identity phù hợp
    I-->>C: Credentials/claim được phép
    C->>S: Read đúng secret theo provider IAM
    S-->>C: Secret content (protected transport)
    C-->>K: Mount dữ liệu cho Pod
    Note over P,S: Quyền API K8s Secret và quyền external store là hai cơ chế khác
```

Sơ đồ mang tính khái niệm, thực tế có provider-specific authentication, node daemonsets và component privileges khác. Cần threat model cho **CSI node plugin**, không chỉ application Pod.

### 15.3. Ví dụ tham chiếu CSI volume

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-csi-demo
  namespace: payments
spec:
  serviceAccountName: checkout-api
  containers:
    - name: app
      image: registry.example.invalid/payments/checkout@sha256:<DIGEST>
      volumeMounts:
        - name: checkout-credential
          mountPath: /run/credentials
          readOnly: true
  volumes:
    - name: checkout-credential
      csi:
        driver: secrets-store.csi.k8s.io
        readOnly: true
        volumeAttributes:
          secretProviderClass: checkout-provider
```

Đây là **template**: `checkout-provider` SecretProviderClass, provider plugin, authentication, network và RBAC cần tồn tại. Không có SecretProviderClass đủ nghĩa không thể mount. Giá trị `<DIGEST>` cũng phải thay bằng digest thật.

### 15.4. Quyền quan trọng nhất nằm ở provider

Cần bảo đảm:

1. `checkout-api` chỉ được phép lấy provider objects cho checkout.
2. Không dùng node/global admin identity thay mọi workloads nếu không có broker authorization.
3. CSI provider có audit trail và TLS/identity verification.
4. SecretProviderClass không thể bị người không đáng tin sửa để yêu cầu secret khác.
5. Namespace/SA association được driver/provider xác minh, không chỉ dựa vào tên file.
6. Rotation behavior tương thích CSI/provider phiên bản đang dùng.
7. File modes, mount scope, sidecars và Pod policy đã được review.

**Cảnh báo:** một SecretProviderClass tham chiếu tên secret cụ thể **không tự là ACL** nếu provider identity có quyền đọc mọi secret. Provider IAM/policy phải là enforcement thực.

## 16. External Secrets Operator: controller có quyền gì?

### 16.1. Cách hoạt động

**External Secrets Operator (ESO)** thường đọc định nghĩa nguồn bí mật từ CRD như `ExternalSecret`, xác thực với external provider, rồi **tạo/cập nhật Kubernetes Secret** theo cấu hình và quyền của controller.

Điều này khác Secrets Store CSI Driver:

- ESO thường **đồng bộ dữ liệu thành Kubernetes Secret**.
- App có thể tiêu thụ Secret qua env/volume như bình thường.
- Khi Secret đã có trong Kubernetes, RBAC, kubelet, namespace, Pod creation và etcd storage protections vẫn liên quan.
- ESO controller/provider credentials là tài sản nhạy cảm.

### 16.2. Những điểm cần kiểm soát

| Thành phần | Rủi ro | Kiểm soát |
|---|---|---|
| `SecretStore`/`ClusterSecretStore` | Provider credential có quyền quá rộng | Trust boundary, namespaced store khi phù hợp |
| `ExternalSecret` CRD | Actor tự yêu cầu remote secret path khác | Admission/allowed-path policies, RBAC sửa CRD |
| ESO controller | Controller có quyền đọc external store và write K8s Secret | ServiceAccount/RBAC, node hardening, audit |
| Target Kubernetes Secret | Bị Pod khác trong namespace tham chiếu | Namespace/Pod creation/admission control |
| Sync/refresh | Thay đổi ngoài lịch, stale value hoặc deletion | Versioning, change control, alert và rotation tests |
| Store credentials | Static key lộ hoặc cloud identity quá rộng | Workload identity, short TTL, key rotation |

### 16.3. Điểm dễ bị bỏ sót: quyền tạo ExternalSecret

Giả sử một user không có `get secret`, nhưng có quyền tạo `ExternalSecret` tham chiếu tùy ý tới `prod/admin-root` và ESO controller có quyền external provider rộng. Khi controller sync thành Kubernetes Secret, user có thể tìm đường tạo Pod mount target secret.

Đây là một **confused-deputy risk**: controller có quyền mạnh bị lạm dụng bởi một actor có quyền yêu cầu controller làm việc thay.

Cần kiểm tra cả hai lớp:

1. User nào được tạo/sửa `ExternalSecret`, `SecretStore` và `ClusterSecretStore`?
2. Controller identity được phép lấy external secrets nào và bằng policy nào?
3. Có giới hạn remote path/key hoặc namespace/tenant binding không?
4. Ai được phép mount/use target Kubernetes Secret?
5. Có admission/policy ngăn cross-tenant và wildcard object references không?

### 16.4. CSI vs ESO: chọn theo threat model

| Thuộc tính | Secrets Store CSI Driver | External Secrets Operator |
|---|---|---|
| Đường cấp dữ liệu thông dụng | Mount file qua CSI volume | Đồng bộ thành K8s Secret |
| Ai truy xuất external provider? | CSI provider/node integration | ESO controller |
| K8s Secret object bắt buộc? | Không nhất thiết; có thể có tính năng sync tùy cấu hình | Thường có target K8s Secret |
| Rủi ro nổi bật | Node plugin quyền cao, mapping identity/provider | Confused deputy, target Secret scope và etcd |
| Rotation | Driver/provider và app reload semantics | Refresh/sync + Kubernetes volume/env semantics |
| Quyền dữ liệu cuối | Process/file permissions, provider IAM | Kubernetes Secret access/mount + external IAM |
| Cần đánh giá | SecretProviderClass, workload identity | ExternalSecret/SecretStore RBAC và controller scope |

Không có lựa chọn nào “an toàn hơn tuyệt đối”; chỉ an toàn khi **principal, resource, path và cách phân phối** phù hợp threat model.

## 17. Docker, Compose và Swarm: secret access cũng phải gắn với workload

### 17.1. Container trên Docker Engine

Trên Docker Engine thông thường, một container có thể nhận credential qua environment, volume bind mounts, files hoặc một client của external secret manager.

- `docker run -e PASSWORD=...` và khai báo env thường lộ giá trị cho cơ chế inspect/debug tùy quyền; không coi môi trường là một secrets vault.
- Bind mount file secret từ host cần kiểm soát host file permissions, owner/group, read-only mount và lifecycle.
- Container process đã được cấp file có thể đọc nó; không phải vì filesystem mount read-only mà không lộ.
- Quyền Docker daemon API/socket thường rất lớn với workload và data của daemon owner; không mount socket để “giải quyết chuyện lấy secrets”.

### 17.2. Docker Compose secrets

Compose hỗ trợ khai báo `secrets` và cấp cho từng service theo mô hình Compose. Ví dụ **dùng file giả để thử trên lab**, không đưa password thật vào repo:

```yaml
services:
  checkout:
    image: registry.example.invalid/demo/checkout@sha256:<REAL_DIGEST>
    secrets:
      - source: checkout_db_ro
        target: checkout-db-password

  reporting:
    image: registry.example.invalid/demo/reporting@sha256:<REAL_DIGEST>
    # Không khai báo checkout_db_ro.

secrets:
  checkout_db_ro:
    file: ./secrets/checkout-db-password.txt
```

**Ràng buộc:** Compose secrets được hỗ trợ khác nhau theo runtime/implementation và có thể dựa vào **file host**, không đồng nghĩa secret tự được mã hóa bởi một secret manager. Phải bảo vệ file local, ignore khỏi Git, host permissions, backup và người được điều khiển Docker daemon. `target` của service cho phép thay file name bên trong mount; cần kiểm tra path và app permissions.

### 17.3. Docker Swarm secrets

Trong Swarm mode, service có thể được cấp **chỉ những Swarm secrets được khai báo cho service** và thường được đưa vào container như files ở `/run/secrets`. Swarm có cơ chế lưu/phân phối secrets riêng với standalone Docker/Compose.

Cần phân biệt:

- Ai có quyền quản trị Swarm và secret objects?
- Service nào được gán secret nào?
- Secret có được cấp cho các tasks/nodes cần thiết không?
- Process/file mode có cho đúng app đọc không?
- Rotation/secret versioning có cần tạo object mới và cập nhật service không?
- Backups/quorum/storage và quyền managers được bảo vệ thế nào?

Không xem một file plaintext dùng bởi Compose tương đương Swarm encrypted secret distribution chỉ vì cả hai cùng có tên YAML key `secrets`.

### 17.4. Rootless Docker giúp gì?

Rootless Docker giảm đặc quyền của daemon/container đối với host trong nhiều tình huống. Nhưng:

- Rootless socket vẫn cho client quản trị containers/secrets của user đó.
- Bí mật được mount vào workload vẫn có thể bị đọc bởi process được phép.
- Một host user chạy nhiều workload với cùng runtime identity có thể làm tăng shared trust boundary.
- Không dùng rootless như thay thế cho service-level secret authorization.

**Mục tiêu cuối cùng:** Docker/Compose/Swarm service A không có mount/credential cho secret B, ngay cả khi hai services chạy trên cùng host.

## 18. CI/CD: build secrets khác runtime secrets

### 18.1. Tại sao phải tách?

Build job cần credential để download dependencies/private repositories. Runtime app lại cần credential để gọi database/service. Hai loại secrets này có **purpose, authority và lifecycle khác nhau**.

| Secret | Thời điểm | Principal | Quyền nên có |
|---|---|---|---|
| Build dependency token | CI build step | Trusted builder/workflow | Read dependency registry |
| Image push token | Publish step | Release publisher | Push đúng repository |
| Signing identity | Attestation/sign step | Approved signer | Sign đúng artifact/scope |
| Deployment token | GitOps/CD step | Deployment controller | Update đúng namespace/workload |
| Database runtime credential | App process | Workload identity | Query database theo role hẹp |
| Rotation key | Rotation controller | Privileged rotator | Rotate đúng tập credentials |

Nếu app `checkout` nhận image push token của CI, đó là vi phạm phân tách. Nếu CI PR từ contributor bất kỳ được cấp production DB password, đó là vi phạm trust boundary.

### 18.2. BuildKit secret mount đúng mục đích

Ví dụ Dockerfile sử dụng BuildKit secret mount để tải dependency:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
COPY . .
RUN npm run build
```

Một CI job có thể cung cấp `npmrc` từ secret store vào đúng build step. Mount này **không tự trở thành runtime Secret**. Không dùng `ARG NPM_TOKEN`/`ENV NPM_TOKEN` để truyền token bí mật qua image layers/history.

Tuy nhiên, script trong `RUN` vẫn có thể **đọc và log/copy secret** ra artifact. BuildKit secret mounts giảm đường lộ do Dockerfile, không thay bảo vệ builder/CI trust và audit.

### 18.3. CI OIDC và short-lived credentials

Nếu CI platform hỗ trợ OIDC federation, publishing job có thể exchange signed, audience-bound job token thành short-lived registry/cloud credentials. Trust condition phải ràng buộc vào project/repository, protected branch, environment, workflow identity và các claims mà provider kiểm chứng.

Lưu ý:

- Untrusted pull request code không được nhận prod signing/deployment credentials.
- Không cấp cùng token cho build, sign, deploy và runtime.
- Không log tokens hoặc gửi làm command arguments nếu tool ghi vào process list/history.
- Credential có TTL ngắn, quay vòng và audit.
- Builder/cache/workspace bị shared với jobs khác cần threat model riêng.

### 18.4. Secret injection trong CI và deployment

Khi pipeline dùng Helm/Kustomize hoặc templating:

- Không render **real secret value** thành YAML trong Git/logs/artifact output nếu không có encryption/protection phù hợp.
- Không in output lệnh `kubectl get secret -o yaml` hoặc `base64 -d` vào CI log.
- Không đưa secret vào Docker labels/annotations/`ENV`.
- Dùng references tới secret objects/provider paths và Identity policy.
- Phân quyền CI identity đúng namespace và operations cần thiết.
- Kiểm tra target environment/tenant trước khi apply, tránh deploy staging secret vào prod.

## 19. Credential leasing, rotation và thu hồi theo workload

### 19.1. Vòng đời một credential

```mermaid
flowchart LR
    CREATE["Issue secret với scope + TTL"] --> GRANT["Bind workload identity"]
    GRANT --> ACCESS["App read/consume"]
    ACCESS --> MON["Audit + monitor"]
    MON --> ROTATE["Rotate/renew trước expiry"]
    ROTATE --> RELOAD["App reconnect/reload"]
    RELOAD --> REVOKE["Revoke phiên bản cũ"]
    REVOKE --> VERIFY["Verify không còn access bằng credential cũ"]
    VERIFY --> CREATE
```

Chu trình là khái niệm; trong thực tế một số credentials không renew mà được cấp mới mỗi lần, và emergency revocation có thể xảy ra tại bất kỳ bước nào.

### 19.2. Rotation không chỉ là cập nhật Secret object

Một rotation hoàn chỉnh cần:

1. Tạo credential mới ở **backend** (DB, API provider, cloud IAM).
2. Ghi vào secret manager với version mới và audit.
3. Cho workload nhận phiên bản mới qua mount/agent/API.
4. Đảm bảo ứng dụng reload/reconnect thành công.
5. Chuyển traffic/health sang credential mới.
6. Revoke credential cũ ở backend, kiểm chứng deny.
7. Kiểm tra logs, performance và rollback/dual-key window.

Nếu chỉ sửa Kubernetes Secret env mà không restart app, process tiếp tục dùng giá trị cũ. Nếu chỉ thay file mount mà backend chưa cho credential mới, app lỗi authentication. Nếu chỉ đổi secret manager nhưng không revoke DB account cũ, token bị lộ vẫn có thể được dùng.

### 19.3. Static vs dynamic credentials

| Thuộc tính | Static credential | Dynamic/leased credential |
|---|---|---|
| Thời hạn | Có thể dài nếu không quản lý | Thường ngắn/TTL |
| Xác thực | Giá trị đã phát hành | Được cấp theo identity, role, lease |
| Rotation | Cần quy trình chủ động | Có thể tự động issue/renew |
| Revoke | Phụ thuộc backend, có thể chậm | Có thể gắn với lease/provider behavior |
| Audit principal | Có thể khó nếu shared account | Có thể granular hơn theo issued credential |
| Rủi ro chính | Token sống lâu, chia sẻ rộng | Renewal failures, lease exhaustion, stale app cache |

Không phải hệ thống nào hỗ trợ dynamic DB credentials. Nếu không có, vẫn có thể dùng static secrets nhưng **tách theo workload, scope, rotation cadence, audit và revocation drill**.

### 19.4. Overlap window và zero-downtime rotation

Một số backends hỗ trợ **dual keys** hoặc hai credential versions đồng thời để chuyển tiếp không gián đoạn:

```text
T0: credential A đang hoạt động
T1: tạo credential B, cấp cho workload mới
T2: app reload/reconnect, kiểm tra B hoạt động
T3: thu hồi A sau grace period đã phê duyệt
T4: xác minh A không dùng được nữa
```

Đừng để grace period tồn tại vô hạn. Trong sự cố lộ key, ưu tiên **emergency revocation** theo mức độ rủi ro, ngay cả khi cần gián đoạn một phần dịch vụ.

## 20. Audit trail: ai đọc secret nào, khi nào và quyết định ra sao?

### 20.1. Sự kiện audit tối thiểu

Một event secret access có thể chứa:

```text
timestamp UTC
principal/workload identity
namespace / tenant / environment
provider or Kubernetes API endpoint
secret resource/path + version (nếu cho phép ghi)
action: read/list/write/rotate/delete
authorization decision: allow/deny
source workload/pod/node correlation
request ID / trace ID
policy version
credential/token ID được redaction hoặc hash theo policy
```

**Không ghi secret value**, private key hoặc raw token vào audit logs. Ngay cả secret path cũng có thể là metadata nhạy cảm, nên retention/access controls của logs phải hợp policy.

### 20.2. Không đủ nếu chỉ log Kubernetes API audit

Các Secret được mount vào Pods không nhất thiết tạo **một Kubernetes API `get secret` event cho từng lần process đọc file**. Khi app đọc local Secret volume:

- Kubelet đã lấy/đưa Secret vào Pod.
- Process đọc file thông qua filesystem.
- Kubernetes API audit không tự ghi lại mọi lệnh `open()/read()` của process.
- Muốn phát hiện local file access, cần runtime/file audit/EDR hoặc ứng dụng tự ghi sự kiện phù hợp, cân nhắc hiệu năng và privacy.

Do đó, một báo cáo “không có API get secrets” **không chứng minh** không workload nào đọc mounted Secret.

### 20.3. Những cảnh báo đáng theo dõi

| Tín hiệu | Nguồn | Ý nghĩa cần điều tra |
|---|---|---|
| Một SA mới bắt đầu `list secrets` | API audit/RBAC event | Escalation hoặc controller config đổi |
| Secret được tham chiếu bởi Pod không nằm trong allowlist | Admission/PodSpec inventory | Pod creation bypass hoặc drift |
| External store denies tăng đột biến | Provider audit | Dò path, sai policy, compromised workload |
| CI principal dùng production secret | CI/cloud IAM audit | Trust boundary vi phạm |
| Secret được đọc ngoài giờ/lần triển khai thông thường | Secret manager audit | Legitimate maintenance hay lạm dụng |
| Token TTL quá dài / renew liên tục bất thường | Auth telemetry | Credential misuse/renewal loop |
| App bắt đầu gửi dữ liệu tới domain không được duyệt | Egress/runtime telemetry | Exfiltration risk |
| Thêm quyền `secrets:*`/`ClusterRoleBinding` | IaC review/Kubernetes audit | Privilege expansion |
| Secret rotation thất bại/stale app | App/provider metrics | Outage và token cũ còn hiệu lực |
| Pod mới dùng SA có cloud admin role | Admission/IAM correlation | Workload identity misuse |

Alert phải có owner, runbook, độ nhạy phù hợp và test giả để tránh hệ thống báo quá nhiều nhưng không ai xử lý.

## 21. Incident response khi workload có thể đã đọc secret ngoài phạm vi

### 21.1. Xác định **điều kiện có thể lộ** trước

Một finding như “Pod có Secret volume mount” chỉ cho thấy process **có thể đọc** theo quyền/paths. Để xác định sự cố, thu:

- Pod/ServiceAccount/namespace/UID và thời điểm tồn tại.
- Secret object/path/version, các keys đã cấp.
- Host/node và container runtime context.
- Kubernetes API/RBAC/admission events.
- External secret provider access logs và token issuance.
- App access/egress logs, process/network events.
- CI hoặc user nào tạo/sửa PodSpec, RoleBinding/ExternalSecret.
- Backend account activity (DB queries, cloud API calls).
- Secret rotation/revocation timestamps.

Nếu không có evidence về actual read, không khẳng định chắc đã bị lấy; nhưng nếu process attacker-controlled có thể đọc secret, nên đánh giá **potential exposure** và ưu tiên rotate theo mức rủi ro.

### 21.2. Phản ứng theo blast radius

```mermaid
flowchart TD
    ALERT["Suspicious secret access / Pod compromise"] --> ID["Xác định workload identity + mounts + tokens + resource scope"]
    ID --> EVID["Bảo toàn logs, audit, PodSpec, provider auth events"]
    EVID --> SCOPE{"Credential đã cấp quyền gì ở backend?"}
    SCOPE -->|"Hẹp"| LIM["Cô lập service/namespace scope phù hợp"]
    SCOPE -->|"Rộng/admin"| WIDE["IR mở rộng: cloud/DB/registry/CI và tenants liên quan"]
    LIM --> ROT["Revoke/rotate secrets + identity tokens"]
    WIDE --> ROT
    ROT --> FIX["Sửa policy/Pod admission, image và root cause"]
    FIX --> VALID["Negative tests, audit/monitoring, trusted rollout"]
    VALID --> LESSON["Review blast radius và separation-of-duties"]
```

Không tự xóa Pod/secret nếu điều đó phá hủy chứng cứ cần thiết trước khi lưu, trừ khi containment khẩn cấp theo runbook tổ chức ưu tiên chặn lộ dữ liệu. Nếu đã xác định node hoặc control plane bị chiếm, cần xử lý ở cấp host/cluster, không chỉ đổi một Secret.

### 21.3. Revoke identity và credential là hai việc khác nhau

- Disable/delete RoleBinding có thể ngăn **API access tương lai** theo principal đó.
- Thu hồi ServiceAccount token hoặc thay issuer/trust có thể cần thao tác provider-specific; một số JWT đã cấp có thể còn hợp lệ cho đến expiry nếu relying party không kiểm tra revocation/binding phù hợp.
- Rotate/revoke DB/API credential chặn việc dùng giá trị đã lộ **ở backend**.
- Dừng Pod ngăn tiếp tục đọc mounted secret, nhưng không thu hồi bản secret attacker đã copy.
- Xóa Kubernetes Secret object **không tự revoke** access key trong cloud hay mật khẩu ở database.

### 21.4. Khi nghi privilege escalation qua Pod creation

Kiểm tra actor nào có thể:

1. Tạo Pod dùng SA có quyền cao.
2. Gắn Secret volume bất kỳ trong namespace.
3. Tạo/sửa ExternalSecret để yêu cầu remote path khác.
4. Dùng Kubernetes API impersonation hoặc RBAC bind/escalate.
5. Truy cập kubelet/node/runtime socket.
6. Đọc backups/etcd hoặc cloud metadata credentials.

Một giải pháp “giảm RBAC get secrets cho SA” không đủ nếu những đường khác vẫn mở.

## 22. Bài thực hành 1 — Thiết kế ma trận least-privilege cho bốn workloads

### 22.1. Đề bài

Một công ty có namespace `shop-prod` với các workloads:

- `checkout-api` gọi DB readonly.
- `payment-worker` gọi payment provider.
- `reporting-cron` xuất số liệu tới data warehouse.
- `rotation-operator` luân phiên credentials payment.

External secret store có paths:

```text
kv/prod/shop/checkout/db-ro
kv/prod/shop/payment/provider-api
kv/prod/shop/reporting/warehouse-ro
kv/prod/shop/platform/root-admin
```

Công ty hiện cấp một token `kv/prod/shop/*` với quyền `read, list, update, delete` cho cả bốn workloads.

### 22.2. Nhiệm vụ

Tạo bảng:

| Principal | Resource | Read | List | Write/rotate | Delete | Expected |
|---|---|---|---|---|---|---|
| `sa-checkout` | `checkout/db-ro` | Allow | Deny | Deny | Deny | PASS |
| `sa-checkout` | `payment/provider-api` | Deny | Deny | Deny | Deny | PASS |
| `sa-payment` | `payment/provider-api` | Allow | Deny | Deny | Deny | PASS |
| `sa-reporting` | `reporting/warehouse-ro` | Allow | Deny | Deny | Deny | PASS |
| `sa-rotator` | `payment/provider-api` | Theo runbook | Deny nếu không cần | Allow scoped | Theo policy | REVIEW |
| Bất kỳ app SA | `platform/root-admin` | Deny | Deny | Deny | Deny | PASS |

Các giá trị phía trên là **policy mong muốn**, chưa chứng minh API provider đã enforce. Người học phải viết thêm:

1. Bound SA name/namespace và provider identity.
2. Môi trường prod vs staging và tenant constraints.
3. Quyền thực ở DB/provider tương ứng với credential bên trong secret.
4. TTL, rotation, audit events và owner của từng secret.
5. Cách xác minh các quyết định **deny** bằng công cụ của provider đã được phê duyệt.
6. Vì sao wildcard token hiện tại cần bị thu hồi sau chuyển đổi.

### 22.3. Tình huống mở rộng

Nếu `rotation-operator` phải cập nhật secret qua API, có nên cấp `delete` mọi secrets? Không mặc định. Chỉ cho phép actions/path cần thiết, áp approvals và tránh để rotator tự đọc mọi secret không liên quan.

Nếu một service có hai replicas, có nên tự động tạo hai cloud IAM admin principals? Không. Xác định nhu cầu identity per-service, per-instance hoặc dynamic per-Pod theo threat model; **không cấp admin chỉ vì mỗi replica có token**.

**Tiêu chí đạt:** có đủ ít nhất bốn deny tests và không dùng `*` rộng cho ứng dụng bình thường.

## 23. Bài thực hành 2 — Đánh giá Kubernetes RBAC `get` một Secret

### 23.1. Điều kiện

Bài này có thể làm **review trên giấy**. Nếu thực thi, chỉ dùng namespace lab được cấp quyền, Kubernetes context đã xác minh, ServiceAccount/Role/RoleBinding giả và không chứa secret thật.

Role mẫu:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-demo-only
  namespace: secret-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["demo-app-credential"]
    verbs: ["get"]
```

RoleBinding tương ứng:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: read-demo-only-bind
  namespace: secret-lab
subjects:
  - kind: ServiceAccount
    name: demo-reader
    namespace: secret-lab
roleRef:
  kind: Role
  name: read-demo-only
  apiGroup: rbac.authorization.k8s.io
```

Cần ServiceAccount `demo-reader` đã tồn tại trong namespace lab. RoleBinding không tạo ServiceAccount tự động.

### 23.2. Kiểm tra quyền theo danh tính giả lập có phê duyệt

Ở cluster lab, nếu operator **được quyền impersonate** ServiceAccount:

```bash
kubectl config current-context

kubectl auth can-i get secrets \
  --resource-name=demo-app-credential \
  -n secret-lab \
  --as=system:serviceaccount:secret-lab:demo-reader

kubectl auth can-i get secrets \
  --resource-name=other-demo-secret \
  -n secret-lab \
  --as=system:serviceaccount:secret-lab:demo-reader

kubectl auth can-i list secrets \
  -n secret-lab \
  --as=system:serviceaccount:secret-lab:demo-reader
```

**Quan trọng:**

- Các lệnh `kubectl auth can-i` gọi authorization review; có thể bị từ chối nếu người chạy **không có quyền impersonate**. Đó không chứng minh SA thực có quyền deny/allow ra sao; cần phương pháp đánh giá được cấp quyền.
- Kết quả `yes/no` phụ thuộc **toàn bộ effective RBAC bindings** trên cluster lab, không chỉ Role mới; nếu SA còn RoleBinding khác, kết quả có thể khác mong đợi.
- Các lệnh không đọc **giá trị Secret data**.
- Không tự cấp quyền impersonate hoặc cluster-admin chỉ để chạy bài lab.

### 23.3. Kỳ vọng policy khi không có binding khác

| Test | Expected | Lý do |
|---|---|---|
| `get demo-app-credential` | yes | Đúng `resourceNames` |
| `get other-demo-secret` | no | Tên không được liệt kê |
| `list secrets` | no | Không cấp `list` |
| `watch secrets` | no | Không cấp `watch` |
| `update demo-app-credential` | no | Chỉ read |
| `get secret` ở namespace khác | no | Role namespaced |

Nếu trả `yes` cho một quyền không mong đợi, phải điều tra RBAC graph/SA binding rộng. Không gọi “lỗi của kubectl” khi chưa kiểm tra.

### 23.4. Câu hỏi nâng cao

1. Role này có tự làm Pod mount được/không được một Secret volume không? **Không**, đây là đường khác.
2. Có nên cấp `list secrets` để kiểm tra Secret tồn tại không? **Không**, nếu workload chỉ cần get đúng name.
3. Người có quyền tạo Pod trong `secret-lab` có thể gây rủi ro gì dù không có RBAC `get secrets`? **Tham chiếu Secret vào Pod và đọc file**.
4. Nếu SA không auto-mount API token, có nghĩa Role hoàn toàn vô dụng? **Không**; khi ứng dụng cần API token có thể cấp projected token phù hợp, theo thiết kế được duyệt.

**Tiêu chí đạt:** phân biệt authorization review với đọc Secret value, và nêu đúng giới hạn impersonation permissions.

## 24. Bài thực hành 3 — Secret volume, file permissions và service identity

### 24.1. Điều kiện an toàn

Chỉ triển khai trong **namespace lab được cho phép**, tuyệt đối không dùng password production. Nếu không có cluster lab, hoàn thành bằng review YAML và lý giải expected behavior.

Ví dụ Secret **chứa chuỗi demo công khai**:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-app-credential
  namespace: secret-lab
type: Opaque
stringData:
  token: "DEMO_NOT_A_SECRET_FOR_LEARNING"
```

Giá trị này **không phải credential thật**. Đừng dùng `kubectl get secret -o yaml` để in dữ liệu Kubernetes Secret production, kể cả vì base64 vẫn dễ giải mã.

### 24.2. Pod chỉ mount một key demo

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-volume-reader
  namespace: secret-lab
spec:
  serviceAccountName: demo-reader
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - "test -r /run/credentials/token && echo demo-readable; sleep 30"
      volumeMounts:
        - name: demo-credential
          mountPath: /run/credentials
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: demo-credential
      secret:
        secretName: demo-app-credential
        defaultMode: 0440
        items:
          - key: token
            path: token
```

**Lưu ý:** đây là Pod lab; namespace/SA/Secret phải tồn tại, registry image phải được phép pull và policy cluster phải tương thích. `defaultMode` là cách biểu diễn quyền file trong YAML Kubernetes; kiểm tra file group/mode thực trên platform, đừng suy rằng mọi CSI/volume driver tương tác `fsGroup` giống nhau.

### 24.3. Điều quan trọng của bài lab

**Ngay cả khi `demo-reader` không có RBAC `get secrets`, Kubernetes vẫn có thể mount Secret vào Pod** vì node/kubelet xử lý đường cấp dữ liệu. Điều đó là hành vi hợp lệ theo cơ chế Kubernetes, không phải bug cần “cấp get” cho SA.

Đọc logs/test result mà không in secret:

```bash
kubectl get pod demo-volume-reader -n secret-lab

kubectl logs demo-volume-reader -n secret-lab -c reader
```

Kỳ vọng logs chứa `demo-readable` nếu file được mount và mode cho phép UID/GID đọc. Không dùng `cat /run/credentials/token` để chứng minh nội dung, vì mục tiêu là kiểm tra **quyền**, không tiết lộ giá trị.

### 24.4. Review negative condition

- Bỏ Secret volume khỏi PodSpec → file không xuất hiện (trừ đường khác).
- Dùng sai Secret name/key → Pod có thể không khởi tạo container theo cấu hình.
- Đổi securityContext/permission → có thể khiến process không đọc được.
- Gắn volume vào sidecar khác → sidecar được cấp quyền mới và cần review.
- Một actor được tạo Pod khác tham chiếu cùng Secret → cần admission/workload-create policy nếu muốn chặn.

**Tiêu chí đạt:** giải thích được vì sao `get secrets` trong SA RBAC và file permission trong Pod là hai lớp khác nhau.

## 25. Bài thực hành 4 — Phân tích đường đi vòng qua quyền tạo Pod

### 25.1. Kịch bản

Trong namespace `payments`:

- User A **không có** quyền API `get secrets`.
- User A **có** quyền `create pods` và chọn image, volumes tùy ý.
- Secret `payment-provider-token` tồn tại.
- Không có admission policy hạn chế Secret reference.
- Pod có thể chạy code do A kiểm soát.

### 25.2. Câu hỏi

1. Có thể tuyên bố User A hoàn toàn không đọc được `payment-provider-token` không? **Không**.
2. Đường truy cập gián tiếp nào tồn tại? **Tạo Pod mount Secret, chạy process có thể đọc file**.
3. Nếu Role của A có `resourceNames` chỉ cho read Secret khác, có chặn đường Pod volume không? **Không**.
4. Cơ chế nào nên hạn chế? **Create/update Pod/PodTemplate, namespace segmentation, admission allowlist, SA usage**.
5. Có nên cấp ClusterRoleBinding admin để test? **Không**; bài này có thể làm trên giấy hoặc với tài nguyên giả trong môi trường cô lập.

### 25.3. Ví dụ policy mong muốn (pseudocode)

```text
ALLOW create Pod in namespace payments IF:
  requester is approved deployment identity
  Pod.serviceAccountName in allowed_SAs_for_requester
  every volume.secret.secretName in allowlist[workload_identity]
  every env.secretKeyRef.name in allowlist[workload_identity]
  every projected secret source conforms to approved policy
  Pod has no disallowed hostPath, privileged, hostPID or runtime socket mount
  image registry/digest and securityContext satisfy baseline
ELSE DENY
```

Đây là **pseudocode**, không phải YAML policy có thể apply. Một policy engine thực tế cần xử lý cả envFrom.secretRef, init containers, ephemeral containers và những đường inject secret qua CSI/external operators; không được chỉ kiểm `spec.volumes[].secret` rồi tuyên bố coverage hoàn chỉnh.

### 25.4. Mô hình đánh giá

| Đường | Owner policy | Nếu không kiểm sẽ xảy ra |
|---|---|---|
| API get/list/watch Secret | Kubernetes RBAC | Read qua API |
| Create/patch Pod chứa secretRef | RBAC workload + admission | Gián tiếp đọc qua Pod |
| SecretStore/ExternalSecret CRD | CRD RBAC + admission | ESO bị dùng làm confused deputy |
| CSI SecretProviderClass | RBAC/admission + provider IAM | Mount external secret không đúng workload |
| Cloud IAM workload federation | Provider trust/policy | Service A đọc cloud secret của B |
| Node metadata/host sockets | Network/host/runtime policy | Bypass workload identity |

**Tiêu chí đạt:** trình bày ít nhất hai đường vòng **không đi qua API `get secrets` của user**.

## 26. Bài thực hành 5 — Review external secret manager policy

### 26.1. Tình huống Vault KV v2

Có hai ServiceAccounts:

- `payments/checkout-api` chỉ cần đọc `kv/data/prod/checkout/db-ro`.
- `payments/payment-worker` chỉ cần đọc `kv/data/prod/payment/provider-token`.

Policy yếu:

```hcl
# ANTI-PATTERN - không triển khai
path "kv/data/prod/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
```

Điểm yếu: wildcard lớn, quyền viết/xóa không cần, có thể dùng chung role, thiếu phân tách app/env. Với KV v2, `list` thường cần đánh giá trên metadata paths riêng; đừng suy rằng chỉ có `list` trên `data` đủ hoặc chính xác.

### 26.2. Policy hẹp hơn

```hcl
# Policy riêng cho checkout-api
path "kv/data/prod/checkout/db-ro" {
  capabilities = ["read"]
}
```

Với `payment-worker` tạo policy **riêng** chỉ read đúng `kv/data/prod/payment/provider-token`. Vault role auth binding chỉ gắn policy tương ứng với SA name và namespace phù hợp.

### 26.3. Negative test checklist

- Checkout identity đọc checkout path → Allow.
- Checkout identity đọc payment path → Deny.
- Checkout identity liệt kê toàn bộ prod secrets → Deny.
- Checkout identity update/delete checkout secret → Deny.
- Payment identity đọc checkout path → Deny.
- SA cùng tên ở **namespace khác** dùng Vault role prod → Deny.
- Token hết hạn hoặc audience sai → Deny.
- Một app gửi claims `namespace=payments` tự tạo không qua JWT verification → Deny.

**Không** khuyến nghị người học thực hiện các lệnh đọc secret thật để chứng minh; dùng provider policy simulation/audit hoặc secret demo với permission đã được phê duyệt.

### 26.4. Câu hỏi

Nếu Vault Agent có token với policy read cả payment và checkout nhưng Pod checkout chỉ mount file checkout thì đã đủ least privilege ở provider chưa? **Chưa.** Agent bị chiếm hoặc listener bị lạm dụng vẫn có thể dùng token rộng để đọc payment path. Phải hạn quyền **tại provider**, không chỉ lọc file output.

## 27. Bài thực hành 6 — CSI và External Secrets Operator: tìm confused deputy

### 27.1. Kiến trúc giả định

Namespace `team-a` và `team-b` dùng chung external secret store. Một ESO controller có quyền đọc `kv/prod/*`, trong khi developers có quyền tạo `ExternalSecret` trong namespace của họ. Không có admission giới hạn remote path.

### 27.2. Bài tập phân tích

User A thuộc team-a tạo một `ExternalSecret` đòi `kv/prod/team-b/api-key`, target Secret nằm trong team-a.

1. External provider có thể cho ESO controller đọc path đó không? Nếu controller policy quá rộng, **có thể**.
2. Ai thực sự ký/request external API? **Controller identity**, không tự là user A.
3. User A có thể làm sao tiêu thụ target Secret? Nếu có quyền tạo Pod trong team-a, có thể tham chiếu target Secret.
4. Vì sao chỉ khóa Kubernetes RBAC `get secrets` của user A chưa đủ? Bởi user có đường **CRD → controller → target Kubernetes Secret → Pod mount**.
5. Sửa ở đâu? ESO controller provider IAM, store boundaries, CRD/SecretStore creation RBAC, namespace binding, admission policies, workload Pod policies.
6. Nếu dùng CSI Driver, đường nguy cơ có khác không? Có; driver/provider và `SecretProviderClass`/mount permissions cần được xem, không đồng nghĩa toàn bộ ESO workflow.

### 27.3. Bảng policy cần có

| Workload/actor | Được tạo CRD? | Provider resource được cấp | Target namespace | Gate |
|---|---|---|---|---|
| Team-a trusted deployer | Scoped ExternalSecret | `kv/prod/team-a/*` hoặc cụ thể hơn | team-a | Allow nếu đúng policy |
| Team-a normal developer | Không được đặt remote path tùy ý | Không có global policy | team-a | Deny nếu ngoài allowlist |
| ESO controller team-a | Theo controller/service design | Chỉ path team-a | team-a | Allow theo job |
| Team-b caller | Quyền team-b riêng | Chỉ team-b | team-b | Không thấy team-a |

**Tiêu chí đạt:** xác định được controller là **deputy có quyền rộng**, và cần chặn yêu cầu không hợp lệ **trước khi controller dùng quyền**.

## 28. Bài thực hành 7 — Rotation và revocation tabletop

### 28.1. Tình huống

`payment-worker` dùng một API key của payment provider. Có khả năng attacker đã đọc key cũ A qua một Pod bị RCE. Secret manager đã có key mới B, nhưng một số Pods vẫn giữ A trong environment và backend chưa revoke A.

### 28.2. Nhiệm vụ lập thứ tự xử lý

| Bước | Câu hỏi | Bằng chứng đạt |
|---|---|---|
| 1. Triage | Key A có quyền gì, token có bị lộ thật hay chỉ nghi ngờ? | Scope/usage logs và incident severity |
| 2. Contain | Có thể chặn Pod/egress hoặc thu hồi A ngay không? | Runbook, owner và impact assessment |
| 3. Issue B | B có đúng scope hẹp và chưa lộ không? | Provider audit |
| 4. Deploy B | App nhận B qua path/file/env nào? | Version mapping, rollout logs |
| 5. Reload | Pods đã nhận B chưa? | Test giao dịch giả/health |
| 6. Revoke A | A đã bị backend từ chối chưa? | Provider deny/credential status |
| 7. Verify | Không còn workflow dùng A? | Error rates, token usage audit |
| 8. Prevent | Vì sao A lộ hoặc sống quá lâu? | IAM/Pod/image policy updates |

### 28.3. Điểm bắt buộc

- Chỉ cập nhật Kubernetes Secret **không thu hồi A** ở payment provider.
- Process đọc env secret **không tự đổi** khi Secret object cập nhật.
- Nếu key A bị lộ, phải cân nhắc **revoke sớm**, không chờ lịch quay vòng thường kỳ.
- Không để grace period kéo dài không có owner.
- Nếu app dùng dynamic credentials, xem token/lease revocation behavior của provider.
- Giữ audit evidence nhưng **không đưa raw key A/B vào ticket**.

### 28.4. Negative tests

- API request dùng A **bị từ chối** sau revoke.
- API request dùng B đúng endpoint/action **được phép**.
- B không thể truy cập resource ngoài scope.
- `reporting-job` không thể lấy hoặc sử dụng B qua secret manager.
- Pod mới không thể tự mount `payment-provider-token` nếu identity/namespace khác và admission đúng.

**Tiêu chí đạt:** phân biệt rotation, app reload và backend revocation; có kế hoạch xử lý outage khi revoke khẩn cấp.

## 29. Bài thực hành 8 — Docker Compose secrets và phân tách service

### 29.1. Điều kiện

Bài này có thể làm **review trên giấy** hoặc môi trường Docker/Compose lab có workspace riêng và image demo được phê duyệt. Không đặt secret thật lên command line, vào repository hoặc logs. Ví dụ file dưới đây dùng **dữ liệu giả công khai**.

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "test -r /run/secrets/demo_token && echo api-has-token"]
    secrets:
      - demo_token

  reporter:
    image: busybox:1.36
    command: ["sh", "-c", "test ! -e /run/secrets/demo_token && echo reporter-isolated"]

secrets:
  demo_token:
    file: ./lab-demo-token.txt
```

Đây là minh họa cơ chế per-service grants trong Compose trên runtime phù hợp. File `lab-demo-token.txt` chỉ nên chứa chữ `DEMO_NOT_A_SECRET` khi thực hành, và được bảo vệ bằng filesystem permissions + `.gitignore`. **Không suy rằng Compose local file tự được encrypt at rest**.

### 29.2. Các câu hỏi

1. Service nào được khai báo secret? **`api`**.
2. `reporter` không khai báo secret có nên thấy `/run/secrets/demo_token` không? **Không theo cấu hình dự định**.
3. Nếu reporter được mount Docker daemon socket, bảng grants còn đủ bảo vệ không? **Không**, socket là đường quản trị có thể tạo/điều khiển workloads.
4. Nếu cả hai services chạy dưới một daemon rootful, quyền ai quản trị daemon quan trọng không? **Rất quan trọng**.
5. File local secret lưu plaintext trên host có được bảo vệ tự động chỉ vì cấu hình `secrets` không? **Không**; phụ thuộc driver/implementation và host file protections.
6. Nếu image có `ENV API_TOKEN=...` từ build, Compose secrets có xóa giá trị đó không? **Không**; image config/layer vẫn tồn tại.

### 29.3. Đầu ra mong đợi

Nếu thực thi trên lab và hỗ trợ secrets grants:

- `api` in `api-has-token`.
- `reporter` in `reporter-isolated`.
- Không container nào in **nội dung** file secret.
- Sau test, xóa file demo và project resources do chính mình tạo, theo cleanup policy; không dùng `docker system prune` ảnh hưởng tài sản khác.

**Tiêu chí đạt:** chứng minh service-level secret consumption không phải universal daemon-level authorization.

## 30. Các mẫu kiến trúc phân quyền theo workload trong production

### 30.1. Web API → database: quyền hẹp tại cả hai đầu

**Mô hình mong muốn:**

```text
Namespace: prod-checkout
Pod: checkout-api
ServiceAccount: checkout-api
Identity federation: checkout-production-principal
Secret path: kv/prod/checkout/db-ro
DB credential: checkout_ro với SELECT trên schema cần thiết
Network: chỉ tới secret provider và DB endpoints cần thiết
Audit: identity, secret path, DB account, action, timestamp
```

Ngay cả khi Pod đọc được password của `checkout_ro`, credential không nên có `DROP DATABASE` hoặc quyền truy cập dữ liệu của tenant khác. Nếu DB cho phép dynamic credentials, cân nhắc TTL và lease-based user, nhưng phải test connection pools và renewal/revocation.

### 30.2. Background job → bên thứ ba: tránh credential dùng chung

Một `billing-job` định kỳ có thể cần token chỉ dành cho `create-invoice`. Nếu nhiều jobs dùng chung token có quyền refunds/admin, lộ token từ một cronjob có thể gây tổn thất lớn.

Thiết kế:

- Identity riêng cho billing worker.
- Provider token scope theo action/API, environment và account.
- No token in container image/`ENV` build-time.
- Runtime injection theo Pod hoặc external auth.
- Expiry và rate limiting phù hợp.
- Alert khi token dùng ngoài lịch/job identity.
- Không chia sẻ token giữa staging và production.
- Registry image digest và Pod policy được kiểm tra để giảm mã độc/privilege.

### 30.3. Multi-tenant platform

Với tenants A/B cùng cluster:

| Quyết định | Thiết kế cần có |
|---|---|
| Namespace/SA | Identity tách tenant hoặc workload nếu threat model yêu cầu |
| Secret paths | `kv/prod/tenant-a/*` khác `tenant-b/*`, tốt hơn là path cụ thể |
| External provider | Trust condition kiểm tenant principal từ claims được verify |
| ESO/CSI | Giới hạn SecretStore/SecretProviderClass theo tenant |
| Controller scope | Không có global provider access không kiểm tra requester |
| K8s admission | Chặn Secret refs/SA use khác tenant |
| Network | Chặn cross-tenant egress không cần |
| Audit | Có tenant ID/namespace/pod correlation |
| Blast radius | Không dùng chung DB admin account/tokens |

Namespace separation **không tự là multi-tenant security boundary cứng** nếu node admins, cluster roles, device plugins hoặc secret controllers có quyền rộng. Với tenants khác độ tin cậy, cân nhắc tách cluster/node pools và provider accounts khi cần.

### 30.4. Hệ thống legacy chỉ hỗ trợ static password

Nếu ứng dụng chỉ nhận `DB_PASSWORD` qua environment:

- Secret được cấp theo workload, không dùng account admin.
- Cần định nghĩa restart/rolling update khi rotation.
- Không log environments hoặc dump config.
- Không lưu password trong Dockerfile, Git, image hoặc chart values plaintext.
- Dùng kiểm soát deployment tạo Pod và namespace.
- Tạo kế hoạch cải tiến ứng dụng đọc file/provider API nếu lợi ích bảo mật xứng đáng.
- Có runbook revoke ở database/backend khi token bị nghi lộ.

Không nhất thiết phải di chuyển mọi app sang dynamic credentials ngay; quan trọng là **quyền tối thiểu và lifecycle kiểm chứng được**.

## 31. Policy-as-code: áp luật “workload chỉ dùng secret thuộc về nó”

### 31.1. Những lớp chính sách cần đồng thuận

Một platform có thể dùng admission policies qua ValidatingAdmissionPolicy, Kyverno, OPA Gatekeeper hoặc một hệ thống tương tự. Các công cụ/vị trí config khác nhau, nhưng **ý định chính sách** có thể được mô tả độc lập:

```text
Principal requesting Pod/Deployment update: deployer identity
Target workload identity: namespace + ServiceAccount + workload name
Allowed Secret references:
  - explicit per-workload allowlist
  - env[].valueFrom.secretKeyRef
  - envFrom[].secretRef
  - volumes[].secret.secretName
  - projected sources and CSI SecretProviderClass
  - initContainers/containers/ephemeralContainers
Forbidden:
  - privileged, hostPath runtime socket, host namespaces when not approved
  - unapproved SA switching
  - secret names outside workload allowlist
  - unapproved external secret store references
Audit:
  - requester, resources, old/new values, policy ID, decision, timestamp
```

**Cảnh báo:** đây là requirements/pseudocode, không phải một policy implementation hoàn chỉnh. Mỗi policy engine có giới hạn kiểm tra về các trường của object và quyền của actor; phải test cả CREATE, UPDATE, controllers và webhook failure modes.

### 31.2. Pseudocode kiểm tra references

```text
function allowWorkload(pod, requester, policy):
  require requester can deploy this namespace/workload
  require pod.serviceAccountName in policy.allowedServiceAccounts[requester]
  require pod.imageReferences match approved registries and digests

  refs = collectSecretRefs(
    pod.containers[*].env[*].valueFrom.secretKeyRef,
    pod.containers[*].envFrom[*].secretRef,
    pod.initContainers[*].env[*].valueFrom.secretKeyRef,
    pod.initContainers[*].envFrom[*].secretRef,
    pod.volumes[*].secret.secretName,
    pod.volumes[*].projected.sources[*].secret.name,
    pod.volumes[*].csi.volumeAttributes.secretProviderClass
  )

  require every ref in policy.allowedSecrets[
    pod.namespace,
    pod.serviceAccountName,
    pod.workloadIdentity
  ]

  require external secret resources and controller identities satisfy store policy
  require PodSecurity/runtime baseline and no forbidden host mounts
  return ALLOW
```

Đây không phải code deploy được: trong Kubernetes thật, API schema, nested arrays, controller templates, ephemeral containers, projected tokens, optional references và CSI provider semantics cần xử lý chuẩn. **Đừng áp logic trích names đơn giản như enforcement mà chưa qua policy tests.**

### 31.3. Test policy bằng positive/negative cases

| Test | Pod identity | Secret reference | Kết quả mong đợi |
|---|---|---|---|
| 1 | checkout | checkout-db-ro | Allow |
| 2 | checkout | payment-provider-token | Deny |
| 3 | reporting | checkout-db-ro | Deny |
| 4 | checkout | checkout-db-ro qua `envFrom` | Allow nếu policy cho phép đường này |
| 5 | checkout | payment token qua `envFrom` | Deny |
| 6 | checkout | unapproved SecretProviderClass | Deny |
| 7 | checkout | privileged + host runtime socket | Deny |
| 8 | developer actor | SA `secret-rotator` | Deny nếu actor không được dùng SA |
| 9 | team-a | ExternalSecret path team-b | Deny |
| 10 | approved rotator | Chỉ path đã duyệt | Allow theo controls riêng |

Test phải được chạy **trên cluster lab và phiên bản policy engine hiện hành**. Không chỉ kiểm lúc tạo Pod mới; còn cần kiểm thay PodTemplates của Deployment/Job/CronJob và policy failure behavior khi admission service không sẵn sàng.

### 31.4. Vì sao chỉ network policy không đủ?

Network policy có thể ngăn outbound tới secret provider ngoài allowlist, nhưng:

- Kubernetes Secret file đã mount có thể đọc **không cần kết nối network tới API server**.
- Network policy không giới hạn credential scope sau khi token đã được lấy.
- Một workload được phép gọi provider vẫn có thể yêu cầu path ngoài phạm vi nếu IAM rộng.
- Các implementations có thể khác về host networking, node traffic, DNS và CNI capabilities.

Do đó, network segmentation là **biện pháp bổ sung**, không phải thay thế provider-side IAM/admission.

## 32. Chẩn đoán sai lệch quyền truy cập bí mật

### 32.1. Đừng chữa “Permission denied” bằng cấp wildcard

Nếu workload `checkout` không đọc được secret:

| Triệu chứng | Giả thuyết hợp lệ | Bằng chứng nên lấy |
|---|---|---|
| `Forbidden` khi gọi Kubernetes API | RBAC `get` chưa được gán, SA/token/namespace sai | Auth review, API audit; không đọc secret value |
| Pod chờ mount Secret | Secret/key không tồn tại, namespace sai, node delivery/CSI lỗi | Pod events, kubelet/CSI logs đã redaction |
| File tồn tại nhưng app không đọc được | UID/GID/mode/LSM/volume mount path | `stat` metadata, securityContext |
| Vault `permission denied` | Role/policy path hoặc auth claims sai | Vault audit (không chứa secret) |
| Cloud provider `AccessDenied` | IAM role, resource ARN/path, audience/trust sai | Cloud audit và identity bindings |
| ESO sync vào sai Secret | ExternalSecret/SecretStore mapping, controller policy | CRD spec/status, controller logs |
| Rotation xong app dùng password cũ | Env không reload, file cache, connection pool, backend revoke | Token version/app health/DB auth logs |
| Service B đọc được secret A | Shared principal, broad wildcard, Pod creation bypass | RBAC/IAM graph, admission, provider audit |
| Secret volume “không cập nhật” | `subPath`, kubelet propagation, app caching | Mount method, version/time |
| App không dùng được key mới | Backend chưa activate, ACL sai | Provider/backend audit, functional test |

### 32.2. Quy trình xử lý lỗi access

```mermaid
flowchart TD
    A["Workload không truy cập secret"] --> B["Xác định đường access: API, volume, CSI, ESO, cloud"]
    B --> C["Xác nhận principal/namespace/SA/token audience"]
    C --> D["Xác nhận resource path, key, version và action"]
    D --> E{"Policy cho phép đúng điều cần không?"}
    E -->|"Không"| F["Review nhu cầu, tạo quyền hẹp có approval"]
    E -->|"Có"| G["Kiểm mount/file mode, network/TLS, provider status, app reload"]
    F --> H["Test allow đúng resource và deny resource khác"]
    G --> H
    H --> I["Ghi evidence, owner, TTL và giám sát"]
```

Không mở `secrets:*`, cho mọi Pods vào SA admin, hoặc disable admission/LSM chỉ để làm lỗi biến mất. Mọi ngoại lệ rộng hơn cần owner, security review, thời hạn và rollback.

### 32.3. Cần phân biệt authn, authz và delivery

- **Authentication (AuthN):** workload không chứng minh identity → token invalid, signature/audience/expiry sai.
- **Authorization (AuthZ):** identity hợp lệ nhưng policy deny secret/path/action.
- **Delivery/mount:** quyền được cấp nhưng driver/kubelet/volume/app file permissions lỗi.
- **Backend use:** đã nhận secret nhưng DB/SaaS từ chối hoặc credential hết hiệu lực.
- **Rotation/reload:** secret version mới nhưng app dùng bản cũ.
- **Availability:** external provider hoặc registry/cluster component mất kết nối.

Nếu không tách rõ, người vận hành dễ cấp thêm quyền cho một lỗi thực tế do file mode hoặc DNS, vô tình mở rộng blast radius.

## 33. Production readiness: bảng kiểm phân quyền secret theo workload

### 33.1. Kiểm soát danh tính và phạm vi

| Kiểm soát | Bằng chứng cần lưu |
|---|---|
| Workload/service account riêng | PodTemplate, SA inventory |
| Cloud/Vault identity binding | Trusted issuer/subject/audience và policy ID |
| No broad wildcard | IAM/Vault/K8s RBAC policy diff, test results |
| Chỉ read secret cần dùng | Principal-resource-action matrix |
| Quyền rotate/write tách khỏi app | Privileged rotator identity/approval |
| Tách environments/tenants | Namespace/provider path/role isolation |
| API `list/watch secrets` không cần thì không có | Effective RBAC review |
| Có deny tests cho cross-workload | Auth review/provider policy logs |

### 33.2. Kiểm soát cấp phát vào Pod

| Kiểm soát | Bằng chứng |
|---|---|
| Secret mounts/env chỉ ở workloads cần dùng | PodTemplate actual after admission |
| Ai create/patch Pods/Deployments được xét | RBAC/admission and audit |
| Secret reference allowlist | Admission policy test matrix |
| SA token auto-mount tắt nếu không cần | SA/Pod spec và runtime verification |
| CSI SecretProviderClass được giới hạn | Provider IAM và permission với CRD |
| ESO controller không là deputy quyền rộng | External store IAM, CRD policy |
| File modes/UID/GID phù hợp | Secret mount metadata, process identity |
| HostPath/runtime socket/privileged bị chặn | Pod Security/admission + runtime telemetry |

### 33.3. Kiểm soát vòng đời

| Kiểm soát | Bằng chứng |
|---|---|
| Secret owner và consumer inventory | Asset catalog |
| Mã hóa at rest và backups | Cluster/KMS policy, audit, backup access |
| Credentials không trong image/build logs | SBOM/image history/secret scans, CI review |
| TTL/rotation schedule | Provider policy và drill results |
| App reload/reconnect hỗ trợ rotation | Integration test |
| Backend revoke có kiểm chứng | Deny logs/credential status |
| Audit không chứa secret values | Log schema, sampling redaction |
| Alert và incident playbook | Simulated incident records |
| Break-glass có approval/expiry | Access logs, post-event review |

### 33.4. Security exception

Một workload cũ có thể bắt buộc dùng credential shared trong thời gian chuyển đổi. Khi đó phải có:

- Rủi ro cụ thể, workloads cùng chịu ảnh hưởng.
- Owner, approver và ngày hết hạn.
- Lộ trình tạo identities/credentials riêng.
- Network/egress monitoring và rate limits bù.
- Rotation/revocation plan khi một consumer bị nghi chiếm.
- Danh sách tài sản/tenant có thể bị ảnh hưởng.
- Kiểm tra định kỳ và alert khi exception mở rộng.

**Ngoại lệ không biến một quyền admin shared thành least privilege.** Nó ghi nhận rủi ro cần quản trị trong giai đoạn tạm thời.

## 34. Các hiểu nhầm phổ biến

| Nhận định sai hoặc thiếu | Cách hiểu chính xác |
|---|---|
| “Secret để trong Kubernetes nghĩa đã được mã hóa.” | Secret `data` dùng base64; cần encryption at rest và các controls khác. |
| “Pod SA không có RBAC `get secrets` thì Pod không thể mount Secret.” | Kubelet vẫn có thể mount Secret mà Pod tham chiếu theo cơ chế node. |
| “User không có `get secrets` không thể xem Secret.” | Quyền create Pod có thể cho truy cập gián tiếp qua mount nếu không có policy chặn. |
| “Role có `resourceNames` là đủ bảo vệ namespace.” | Vẫn phải kiểm tra Pod creation/PodTemplate, bindings khác và provider IAM. |
| “Mount read-only làm secret không thể bị sao chép.” | Read-only ngăn ghi vào mount; process vẫn có thể đọc/exfiltrate. |
| “`runAsNonRoot` ngăn mọi lộ Secret.” | App non-root vẫn có thể đọc secret được cấp. |
| “Secret có thể đọc bởi một sidecar mà app không thể lấy được.” | Nếu sidecar ghi vào shared volume, app có thể đọc theo file perms; kiểm tra thực tế. |
| “Namespace là biên tách tenant tuyệt đối.” | Admin/node/controller/CSI/external IAM có thể có quyền vượt namespace. |
| “Dùng cùng SA `default` cho mọi Pod không sao nếu chỉ có read.” | Identity chung gây khó giới hạn/audit, nhất là khi cloud IAM rộng. |
| “Token có expiry nghĩa an toàn ngay cả khi bị đánh cắp.” | Attacker vẫn có thể dùng trước expiry; cần scope/audience/revocation. |
| “Cloud secret path đặt theo tên app tự thành access control.” | IAM/policy tại provider mới thực thi path/action. |
| “CSI SecretProviderClass chỉ khai báo path nên là ACL.” | Provider credentials/identity phải được giới hạn tương ứng. |
| “ESO controller có admin đọc hết sẽ tiện và vô hại.” | Có thể bị biến thành confused deputy qua ExternalSecret/SecretStore. |
| “`list secrets` chỉ hiện tên.” | Kubernetes API response list thường có Secret data; rất nhạy cảm. |
| “Tắt ServiceAccount token auto-mount chặn mọi secret.” | Không chặn secret volumes hoặc external identity paths khác. |
| “Đổi Kubernetes Secret value làm app env đổi ngay.” | Environment đã inject không tự cập nhật trong process. |
| “Volume Secret luôn cập nhật tức thì.” | Có propagation delay; `subPath` có giới hạn cập nhật đặc biệt. |
| “Chỉ sửa Secret object đã rotate credential.” | Phải đổi/revoke ở backend và app reload. |
| “Xóa Pod/Secret thu hồi token attacker đã copy.” | Không; cần revoke credential/backend và identity theo runbook. |
| “Kubernetes API audit ghi mọi lần app đọc Secret volume.” | File read trong container không tạo API `get` cho từng lần đọc. |
| “Docker Compose `secrets` luôn dùng vault mã hóa.” | Có thể là local file bind mount; cần host file protections. |
| “Rootless Docker nghĩa socket có thể share cho mọi app.” | Rootless socket vẫn quản lý tài sản của daemon owner. |
| “BuildKit secret mount giải quyết runtime credentials.” | Nó phục vụ build step; runtime secret là đường/lifecycle khác. |
| “Mỗi secret chỉ cần một owner, không cần list consumers.” | Phải biết workload nào sử dụng để rotate/revoke an toàn. |
| “NetworkPolicy thay thế provider IAM.” | Nó không hạn chế đọc file mount hoặc API actions trên kết nối được phép. |
| “Secret scanner không thấy token nghĩa không có exposure.” | Có thể lộ qua runtime memory, volumes, logs hoặc unsupported formats. |
| “Không có báo cáo deny nghĩa quyền đã được chặn.” | Cần negative tests từ đúng principal/context. |
| “Workload identity có thể tin theo Pod label do user tự đặt.” | Provider phải verify signed/authorized identity claims. |

## 35. Ôn tập và câu hỏi có đáp án

### 35.1. Checklist tự đánh giá

- [ ] Tôi phân biệt secret, credential, workload identity, resource và action.
- [ ] Tôi lập được principal × resource × action matrix cho production.
- [ ] Tôi biết vì sao một shared admin token làm tăng blast radius.
- [ ] Tôi phân biệt Kubernetes API RBAC với Pod Secret volume delivery.
- [ ] Tôi giải thích được rủi ro khi user có create Pods nhưng không có get secrets.
- [ ] Tôi biết giảm quyền `list/watch secrets` và dùng `resourceNames` khi thích hợp.
- [ ] Tôi kiểm tra effective RBAC, không chỉ một RoleBinding.
- [ ] Tôi cấp ServiceAccount riêng cho workloads có trust boundary khác nhau.
- [ ] Tôi tắt auto-mount token khi app không cần gọi API.
- [ ] Tôi biết ý nghĩa issuer, audience, expiry và provider identity binding.
- [ ] Tôi kiểm tra file mode/mount scope, không coi read-only là confidentiality.
- [ ] Tôi không lưu real secrets trong Docker image, Git, CI logs hoặc chart values.
- [ ] Tôi hiểu external secret managers không tự bảo vệ app đang bị RCE.
- [ ] Tôi phân biệt CSI mount với ESO sync vào Kubernetes Secret.
- [ ] Tôi kiểm soát quyền tạo ExternalSecret/SecretStore và provider controller identity.
- [ ] Tôi không cho cloud metadata/node role làm đường bypass workload IAM.
- [ ] Tôi tách build secrets khỏi runtime secrets.
- [ ] Tôi có rotation/reload/revocation test end-to-end.
- [ ] Tôi biết Kubernetes API audit không ghi từng lần process đọc local Secret file.
- [ ] Tôi chạy hoặc phân tích được negative tests giữa hai workloads.
- [ ] Tôi có incident playbook và kiểm soát break-glass với expiry.
- [ ] Tôi phân biệt `UNKNOWN` với `PASS` khi thiếu provider/cluster evidence.
- [ ] Tôi liên hệ secret scope với host hardening, image security, Pod policy và monitoring.

### 35.2. Câu hỏi ôn tập

1. **Phân quyền secret theo workload nghĩa là gì?** Principal của mỗi workload chỉ được thao tác đúng secret/action phục vụ nhiệm vụ.
2. **Vì sao app nên có ServiceAccount riêng?** Dễ bind IAM/RBAC, audit và giới hạn blast radius.
3. **Secret được biểu diễn base64 có tự mã hóa không?** Không.
4. **Kubernetes Role `get secrets` có phải điều kiện để Pod mount Secret không?** Không.
5. **Ai lấy Secret để mount vào Pod?** Kubelet/node thông qua cơ chế kiểm soát của Kubernetes.
6. **Actor có `create pods` nhưng không `get secrets` có thể nguy hiểm không?** Có, nếu có thể tạo Pod tham chiếu Secret.
7. **`resourceNames` trong RBAC có giúp gì?** Thu hẹp quyền với tên resource cụ thể cho verbs thích hợp.
8. **Vì sao tránh `list secrets`?** Có thể đọc nhiều objects/data vượt nhu cầu.
9. **Read-only Secret volume có ngăn app đọc và copy không?** Không.
10. **`automountServiceAccountToken: false` có cấm mọi Secret volume không?** Không.
11. **Projected service account token cần kiểm những gì?** Issuer/signature, audience, expiry, subject/binding và trust policy.
12. **Cloud IAM role dùng chung giữa checkout và reporting có vấn đề gì?** Tăng quyền vượt nhu cầu và khó audit/revoke riêng.
13. **Secret manager path naming có phải ACL không?** Không, policy mới là enforcement.
14. **Một Vault policy chỉ read KV v2 data path cần quyền metadata list không?** Không nếu app chỉ đọc secret cụ thể.
15. **CSI provider identity có thể rộng hơn app cần không?** Có, phải review và thu hẹp.
16. **ESO khác CSI ở điểm nào?** ESO thường đồng bộ thành Kubernetes Secret; CSI thường cấp qua mount provider.
17. **Confused deputy trong ESO là gì?** Actor kém quyền yêu cầu controller quyền cao lấy secret thay.
18. **Pod không dùng Kubernetes API token có thể đọc external secret không?** Tùy provider/identity path; có thể qua CSI hoặc đường khác.
19. **BuildKit secret mount có đưa credential vào final image mặc định không?** Không theo thiết kế, nhưng script có thể làm lộ nếu sao chép/log.
20. **`docker-compose.yml` có `secrets` nghĩa secret được encrypt at rest không?** Không tự đảm bảo.
21. **Swarm secrets và Compose file-backed secrets có giống nhau không?** Không, implementation và threat boundary khác.
22. **Vì sao runtime DB credential phải có quyền hạn ở DB?** K8s/provider policy không tự giảm quyền của DB account.
23. **Thay Kubernetes Secret env có làm process đang chạy đọc giá trị mới không?** Không.
24. **Secret volume có luôn cập nhật ngay không?** Không; có độ trễ và `subPath` caveat.
25. **Rotate secret khác revoke secret ở đâu?** Rotate cấp/triển khai bản mới, revoke vô hiệu bản cũ tại backend.
26. **Có thể chỉ xóa Pod để chặn attacker dùng token đã copy không?** Không.
27. **Kubernetes audit có ghi từng file read từ Secret volume?** Không.
28. **Nếu auth bị từ chối, nên mở wildcard policy ngay không?** Không, xác định AuthN/AuthZ/delivery/root cause.
29. **Khi nhiều RoleBindings tồn tại, xem Role mới là quyền thực duy nhất được không?** Không.
30. **Một denied test tốt chứng minh gì?** Principal đúng không truy cập resource/action không thuộc allowlist theo cơ chế đã kiểm tra.
31. **Tại sao cần kiểm người tạo/sửa PodTemplate?** Họ có thể gián tiếp đưa Secrets vào workloads do mình kiểm soát.
32. **Khi external manager báo access deny nhưng volume mount lỗi, có nên kết luận RBAC K8s sai?** Không; phân tích đường provider, CSI/ESO và file modes.
33. **Secret Store CSI có buộc dùng Kubernetes Secret object không?** Không mặc định; tùy provider/features.
34. **Tại sao không dùng Kubernetes namespace làm ranh giới tenant duy nhất?** Controller/node/admin/IAM có thể vượt scope.
35. **Workload identity federation có loại bỏ hoàn toàn rủi ro token theft không?** Không; token ngắn hạn vẫn có thể bị sử dụng khi còn hiệu lực.
36. **Khi nghi một Pod đọc secret admin, cần làm gì đầu tiên?** Triage/contain theo runbook, bảo toàn evidence và xác định blast radius/credential scope.
37. **Một production credential shared giữa 10 apps có tác động IR gì?** Có thể phải rotate/redeploy toàn bộ consumers và kiểm tra mọi sử dụng.
38. **Nếu no findings trong scan image, secrets có an toàn chưa?** Chưa; cần runtime/provider/IAM/Pod policies.
39. **Làm sao kiểm app vẫn chạy được sau rotation?** App reload/reconnect, functional tests và backend deny old credentials.
40. **Cách kết hợp kiểm soát hiệu quả nhất?** Least privilege ở provider/backend + identity đúng + Pod admission/RBAC + runtime hardening + monitoring + rotation.

## 36. Tài liệu tham khảo và kết luận

Khi triển khai thật, phải dùng hướng dẫn tương ứng **phiên bản Kubernetes, secret provider, CSI/ESO, cloud IAM, Docker và admission engine** đang sử dụng. Các tài liệu chính thức dưới đây cung cấp nền tảng xác minh:

- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret objects, secret volumes, env injection, cập nhật và quản lý.
- [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC, hạn chế quyền truy cập và quản trị.
- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — ServiceAccount Role/RoleBinding, resourceNames, escalation và auth review.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identities và auto-mounted tokens.
- [Kubernetes — Service Account Token Volume Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — projected service account token.
- [Kubernetes — Configure a Pod Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `runAsUser`, `fsGroup` và file access.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — giảm Pod privileges, host namespace/volume risks.
- [Kubernetes — Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — policy checks ở resource create/update.
- [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — encryption/KMS trong storage.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — segmentation bổ sung cho IAM.
- [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) — CSI secret provider integration.
- [External Secrets Operator](https://external-secrets.io/latest/) — ExternalSecret, SecretStore và provider integrations.
- [HashiCorp Vault — Kubernetes Auth Method](https://developer.hashicorp.com/vault/docs/auth/kubernetes) — JWT/SA auth role và token review.
- [HashiCorp Vault — Policy Concepts](https://developer.hashicorp.com/vault/docs/concepts/policies) — paths/capabilities.
- [AWS EKS — IAM roles for service accounts](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html) — liên kết SA và cloud IAM.
- [Google Cloud — Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/concepts/workload-identity) — identity federation tại GKE.
- [Microsoft Azure — Workload Identity](https://azure.github.io/azure-workload-identity/docs/) — federated identity cho workloads.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret/SSH mounts, build vs runtime.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) — service-level secret grants.
- [Docker Docs — Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/) — Swarm secrets.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — bảo vệ container toàn vòng đời.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — governance, provisioning, rotation và access control.

**Kết luận:** phân quyền secret theo workload không có nghĩa chỉ đặt password trong một object tên `Secret` hoặc cấp Role `get`. Phải bắt đầu từ **workload identity được xác thực → secret/resource cụ thể → hành động tối thiểu → quyền ở backend đích → đường cấp phát (API, volume, CSI, ESO, cloud IAM) → kiểm tra quyền cho phép và quyền bị từ chối → vòng đời rotate/revoke → audit/incident response**. Đặc biệt trong Kubernetes, **RBAC đọc Secret qua API không đồng nghĩa quyền Pod được mount Secret**, và **quyền tạo/sửa Pod hoặc ExternalSecret có thể mở đường truy cập gián tiếp**. Kết hợp danh tính riêng, provider-side authorization, Pod admission, least-privilege credentials, file/process security và negative tests giúp giảm phạm vi ảnh hưởng khi một container bị xâm nhập, đồng thời giữ khả năng kiểm toán và phục hồi của DEVSECOPS_CONTAINER_SECURITY.






