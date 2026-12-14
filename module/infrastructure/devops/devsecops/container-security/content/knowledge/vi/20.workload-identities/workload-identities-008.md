# Workload identity để truy cập dịch vụ cloud

> **Ngữ cảnh:** Đây là bài thuộc chương **Danh tính workload** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container từ thiết kế image, kiểm tra CVE/SBOM và bảo vệ registry đến giảm đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Trọng tâm bài này là **cấp quyền cho ứng dụng chạy trong container/Pod truy cập tài nguyên cloud mà không cần đóng gói khóa truy cập dài hạn vào image hoặc manifest**.

**Nguyên tắc chính:** Workload identity trả lời ba câu hỏi độc lập: **(1) ai đang yêu cầu? (2) hệ thống cloud có tin được bằng chứng nhận dạng đó không? (3) principal này chỉ được làm những hành động nào trên tài nguyên nào?** Federation có thể thay static credentials bằng tokens ngắn hạn, nhưng **không tự chứng minh code an toàn, không ngăn process đã bị chiếm sử dụng quyền được cấp và không thay IAM least privilege**.

> **Phạm vi kiểm thử:** Các hostnames `*.example.invalid`, project/account IDs, role names, cluster names, token paths và digests trong bài là **placeholder hoặc ví dụ giả định**. Không dán access token, JWT, private key, kubeconfig hoặc thông tin metadata cloud thật vào terminal logs, ticket hay báo cáo lab. Chỉ áp dụng manifests/IAM bindings trên sandbox được cấp quyền; không làm thay đổi production cloud roles, OIDC issuer, node metadata access hay ServiceAccount đang dùng khi học.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Phân biệt **human identity, machine/workload identity, cloud IAM principal, Kubernetes ServiceAccount (KSA)** và service-to-service identity.
2. Giải thích vì sao **static API key/access key**, Kubernetes Secret chứa cloud credentials và node instance role dùng chung tạo rủi ro khác **federated short-lived credentials**.
3. Mô tả **OIDC issuer, JWT `iss`/`sub`/`aud`/`exp`, token signature, trust policy và Security Token Service (STS)** trong chuỗi federation.
4. Hiểu một Pod được gắn KSA, kubelet dùng **TokenRequest/projected ServiceAccount token**, cloud verifier/exchange service kiểm tra token rồi cấp cloud credentials hoặc quyền impersonate.
5. Phân biệt **authentication (xác minh danh tính)** với **authorization (IAM permissions)** và chứng minh bằng negative tests đối với SA, namespace, audience, role, resource scope.
6. Thiết kế **AWS EKS IRSA** và hiểu sự khác nhau với **Amazon EKS Pod Identity**.
7. Thiết kế **Workload Identity Federation for GKE** với trực tiếp IAM principal hoặc impersonation Google IAM service account.
8. Thiết kế **Microsoft Entra Workload ID trên AKS** với OIDC federation credential, user-assigned managed identity và Azure SDK.
9. Kiểm tra **default credential chain, metadata server/IMDS, token injection, audience mismatch, SDK support, clock skew, rotation và audit**.
10. Hạn chế token theft/lateral movement bằng **service account per workload, host/container hardening, network egress, IAM scope, runtime monitoring và incident response**.
11. Phân biệt cloud workload identity với **SPIFFE/SPIRE, mTLS service identity, image signature/provenance**; chọn đúng cơ chế cho từng điểm bảo vệ.
12. Xây checklist, bằng chứng xác minh và runbook cho sự cố identity federation trên container/Kubernetes.

## 2. Tình huống mở đầu: từ cloud access key trong image tới Pod identity

Ứng dụng `orders-exporter` chạy trong Kubernetes, cần đọc file tổng hợp từ **một bucket object storage** và ghi kết quả sang **một destination được phép**.

### 2.1. Thiết kế nguy hiểm

~~~dockerfile
# CHỈ ĐỂ MINH HỌA ANTI-PATTERN, KHÔNG BUILD/PUSH IMAGE NÀY.
FROM python:3.12-slim
ENV CLOUD_ACCESS_KEY=LONG_LIVED_SECRET
ENV CLOUD_SECRET_KEY=LONG_LIVED_SECRET
COPY . /app
CMD ["python", "/app/exporter.py"]
~~~

Vấn đề không chỉ là môi trường chạy có thể đọc biến: secret có thể nằm trong image config, CI logs, cache hoặc registry artifacts. Rotating key đòi hỏi thay nhiều chỗ, key có thể bị sao chép sang developer machines và attacker có thể dùng nó **ngoài cluster** cho tới khi hết hạn hoặc bị revoke.

Một anti-pattern khác là tạo Kubernetes Secret chứa **cloud access key dài hạn**, rồi mount/env-inject vào mọi Pod. Secret API/etcd có lớp kiểm soát riêng nhưng vẫn có rủi ro đọc trộm/token reuse, và việc thay khóa không tự ngăn một Pod bị chiếm sử dụng quyền.

### 2.2. Thiết kế với workload identity

~~~text
               Kubernetes cluster                     Cloud control plane
       +---------------------------------+          +---------------------------+
       | Pod orders-exporter             |          | Trusted OIDC issuer or    |
       |  - runs as KSA orders-exporter   |          | provider identity broker  |
       |  - receives scoped token/agent  |          |           |               |
       |  - cloud SDK defaults           |--------->| Verify identity binding   |
       |                                 |          |           |               |
       +---------------------------------+          | Exchange for temporary   |
                   |                                | credentials/access token  |
                   |                                +-------------+-------------+
                   |                                              |
                   +---- authenticated cloud API request ---------+
                                        |
                              Bucket/object IAM policy
                              (only approved actions/resources)
~~~

Trong mô hình này, Pod không cần chứa cloud static key. Nó nhận được bằng chứng danh tính theo workload hoặc gọi node-local identity agent; cloud SDK sử dụng một cơ chế exchange/credential provider để nhận **credentials ngắn hạn**. Cloud IAM policy vẫn quyết định nó được phép đọc bucket nào, ghi tới đâu và có thể impersonate identity khác không.

### 2.3. Ba kết luận cần ghi nhớ

| Mục tiêu | Workload identity giúp gì? | Không tự đảm bảo điều gì? |
|---|---|---|
| Bớt static secrets | Không cần nhúng cloud access key lâu hạn vào image | Token/temporary credentials trong Pod không thể bị đánh cắp |
| Gắn quyền với workload | KSA/issuer/subject/association dùng trong trust policy | Image đang chạy là image được duyệt, không bị compromise |
| Hạn chế cloud access | IAM có thể scope actions/resources theo principal | SDK chắc chắn chọn đúng identity hoặc không fallback sang node identity |
| Rotation | Access tokens thường ngắn hạn và được SDK refresh | Thu hồi tức thì mọi session đã phát hoặc xóa ảnh hưởng của attacker |
| Audit | Cloud logs gắn hành động với role/principal/session | Tự truy ra container image digest/Pod UID nếu không tương quan telemetry |

## 3. Khái niệm: danh tính, bằng chứng và quyền

### 3.1. Bốn thực thể thường bị nhầm

| Thực thể | Ví dụ | Vai trò |
|---|---|---|
| Kubernetes ServiceAccount (KSA) | `system:serviceaccount:payments:orders-exporter` | Danh tính của Pod đối với Kubernetes và nền cho federation |
| OIDC issuer | URL OIDC được cluster/provider công bố | Nguồn phát hành JWT được verifier tin thông qua cấu hình trust |
| Cloud IAM principal/role/identity | AWS IAM role, Google IAM principal/service account, Azure managed identity | Identity mà cloud policy dùng để quyết định permissions |
| Cloud resource | S3 bucket/object, Cloud Storage bucket, Azure Blob container | Đối tượng mục tiêu của access control |

KSA **không phải tự động một AWS IAM role hoặc Google/Azure IAM identity**. Phải có cấu hình **binding/trust** ở phía platform và chính sách phân quyền.

### 3.2. Phân biệt authentication, federation và authorization

1. **Authentication:** Kiểm tra JWT signature/issuer/audience/expiry hoặc xác thực node agent, xác định workload đang trình bằng chứng gì.
2. **Federation/token exchange:** Ánh xạ bằng chứng workload được tin cậy thành một cloud principal hoặc temporary credentials.
3. **Authorization:** Áp IAM policy, resource-level policy, conditional access, permission boundary và deny controls cho request cụ thể.

Một request có thể pass bước 1–2 nhưng nhận **403 AccessDenied** vì không có quyền `s3:GetObject` hoặc Cloud Storage Blob Reader. Đây là dấu hiệu **authorization denied**, không nhất thiết federation hỏng.

### 3.3. Workload identity là một security relationship, không phải tên biến

Không đánh giá an toàn chỉ vì Pod có env `AWS_ROLE_ARN` hoặc `AZURE_CLIENT_ID`. Những biến này thường là **gợi ý cho SDK/credential provider**, không tự chứng minh người gọi thực sự là principal đó. Bằng chứng là cloud STS/identity provider đã xác minh trust và IAM server-side đã chấp nhận hành động theo policy.

## 4. Threat model: attacker muốn gì?

### 4.1. Những con đường tấn công

~~~mermaid
flowchart TD
    P["Vulnerable app Pod"] --> T["Read projected token or cached cloud credentials"]
    T --> STS["Call STS or cloud API until token/session expiry"]
    P --> ID["Use permitted IAM identity directly"]
    P --> META["Attempt node metadata/IMDS credentials"]
    S["Permission to create Pods in sensitive namespace"] --> K["Run arbitrary Pod with trusted KSA"]
    K --> STS
    H["Host/kubelet compromise"] --> M["Access workload tokens and node identity paths"]
    M --> STS
    W["Overbroad cloud IAM policy"] --> R["Data exfiltration or resource mutation"]
    ID --> R
    STS --> R
~~~

### 4.2. Các tài sản cần bảo vệ

- **KSA projected token:** JWT bearer credential; nếu bị copy có thể được dùng cho intended audience cho tới hạn/thu hồi trong phạm vi trust.
- **Temporary cloud credentials/access token:** Cloud API bearer hoặc access key pair có thời hạn, vẫn có giá trị cho attacker trong window.
- **Trust binding:** OIDC issuer/audience/subject, AWS IAM role trust policy, Google IAM binding, Azure federated identity credential.
- **Cloud permissions:** Bucket, object prefixes, KMS keys, secrets, databases, queues, storage account, subscriptions/projects/accounts.
- **Node identity:** Instance profile/managed node identity và metadata server endpoint.
- **Audit:** Cloud STS/identity events, Kubernetes Pod/ServiceAccount/RBAC updates, CI release provenance và runtime logs.

### 4.3. Khả năng của attacker cần giả định đúng

| Attacker có quyền gì? | Có thể làm gì? | Kiểm soát cần thiết |
|---|---|---|
| Chỉ đọc image trong registry | Tìm secrets nhúng trong layers/config nếu có | Không bake keys, image scanning/secret detection |
| Thực thi code trong một Pod | Đọc token của Pod, gọi cloud SDK với IAM grants | Least privilege, short TTL, egress monitoring, app hardening |
| Tạo Pod với KSA được phép dùng | Có thể mạo danh **cùng KSA** trong trust context | Giới hạn create Pods/controllers, admission, namespace isolation |
| Sửa IAM trust policy | Mở rộng issuer/subject/audience hoặc impersonation | IAM least privilege, change approval, drift detection |
| Điều khiển node/metadata route | Lấy node credentials hoặc Pod token theo khả năng | Node hardening, metadata restrictions, node IAM minimal |
| Ghi vào workload manifests/Helm | Đổi ServiceAccount, image hoặc SDK env | GitOps approval, admission, signed release |

**Quan trọng:** KSA identity thường gắn với **namespace + ServiceAccount name** (và cluster issuer/trust context), không tự gắn với **digest của ứng dụng** hoặc toàn bộ code. Nếu attacker có quyền triển khai một Pod khác dùng cùng KSA, họ có thể tận dụng cloud binding trừ khi admission/RBAC chặn.

## 5. Kubernetes projected ServiceAccount token

### 5.1. ServiceAccount gắn vào Pod

~~~yaml
# MẪU dùng trong namespace lab. Chưa cấp quyền cloud nào chỉ vì tạo KSA.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-exporter
  namespace: demo
---
apiVersion: v1
kind: Pod
metadata:
  name: orders-exporter-example
  namespace: demo
spec:
  serviceAccountName: orders-exporter
  containers:
    - name: app
      image: registry.example.invalid/team/orders-exporter@sha256:REPLACE_DIGEST
      command: ["sh", "-c", "sleep 3600"]
~~~

Image digest và hostname là placeholders. Tạo KSA hoặc tham chiếu `serviceAccountName` **không tự** cấp AWS/GCP/Azure permissions; binding/trust và platform-specific webhook/agent phải được cấu hình riêng.

### 5.2. TokenRequest và bound token

Trong Kubernetes hiện đại, kubelet có thể sử dụng **TokenRequest API** để nhận JWT ServiceAccount token có giới hạn thời gian và audience, được mount dưới dạng projected volume rồi tự refresh trước khi hết hạn theo cơ chế runtime/kubelet. Token thường có `iss`, `sub`, `aud`, `exp` và các Kubernetes-specific claims tùy version.

Sơ đồ logic:

~~~text
Pod scheduled and KSA selected
         |
    Kubelet -> TokenRequest API
         |
    Short-lived signed KSA JWT for audience X
         |
    Projected volume / provider injection
         |
    Cloud SDK or identity agent -> token exchange
~~~

Không dựa static Secret-type ServiceAccount tokens cũ như một mặc định. Một số clusters có thể còn legacy tokens hoặc cấu hình đặc thù; cần inventory và migrate theo khả năng nền tảng.

### 5.3. Thí dụ explicit projected token volume (mang tính học tập)

~~~yaml
# Fragment Pod spec, KHÔNG phải một complete Pod.
# Aud phải đúng với verifier của provider đang dùng;
# “https://identity.example.invalid” chỉ là giá trị giả định.
spec:
  serviceAccountName: orders-exporter
  automountServiceAccountToken: false
  containers:
    - name: app
      volumeMounts:
        - name: cloud-identity-token
          mountPath: /var/run/secrets/example-cloud
          readOnly: true
  volumes:
    - name: cloud-identity-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: https://identity.example.invalid
              expirationSeconds: 3600
~~~

Tắt **default API token auto-mount** có thể giảm credentials không cần, trong khi volume được **project explicit** cho một audience. Tuy nhiên chính cơ chế provider (AWS IRSA, Azure webhook, GKE metadata server, EKS Pod Identity agent) có thể inject token/volume riêng và có yêu cầu khác. **Không áp đoạn này vào các provider đó mà chưa kiểm tra provider-specific docs**; SDK có thể cần một path/label/environment khác và audience phải chính xác.

### 5.4. Token có audience khác nhau không thay thế được nhau

Một JWT KSA dùng cho Kubernetes API audience không tự hợp lệ với cloud STS audience. Ví dụ EKS IRSA thường dùng `sts.amazonaws.com`, trong khi Azure token exchange thường dùng `api://AzureADTokenExchange`. Cloud verifier phải kiểm tra expected `aud` chặt; một token có issuer/sub hợp lệ nhưng audience sai cần bị từ chối.

### 5.5. Token có thời hạn nhưng vẫn là bearer credential

Token ngắn hạn giảm thời gian lộ, **không giảm quyền trong thời hạn còn hiệu lực**. Runtime compromise có thể đọc token file hoặc credentials cache. Vì vậy:

1. Mount token chỉ vào đúng container cần.
2. Không ghi token vào logs, debug dump hoặc environment snapshot có audience rộng.
3. Giảm quyền file/UID, hạn chế `exec`/ephemeral container attach và secret exposure.
4. Hạn chế IAM permission/resource scope.
5. Theo dõi bất thường ở cloud STS/audit và Pod identity changes.

## 6. OIDC JWT và federation hoạt động thế nào?

### 6.1. Các claim cốt lõi

Một token minh họa sau là **payload giả, không phải JWT thực hoặc bằng chứng xác thực**:

~~~json
{
  "iss": "https://oidc.example.invalid/cluster/alpha",
  "sub": "system:serviceaccount:demo:orders-exporter",
  "aud": ["https://identity.example.invalid"],
  "iat": 1760000000,
  "exp": 1760003600
}
~~~

`iss` (issuer) xác định nguồn token; `sub` (subject) biểu thị workload principal; `aud` (audience) xác định verifier được dùng token; `iat`/`exp` giới hạn khoảng thời gian. Ngoài ra có thể có claims về Pod/Node/ServiceAccount UID theo Kubernetes version. **Payload được decode chưa phải token đã xác minh.**

### 6.2. Verifier phải kiểm tra gì?

- Signature/JWKS hợp lệ và trust issuer được cấu hình bởi cloud provider.
- `iss` là **exact trusted issuer**, không chấp nhận tùy tiện một HTTPS URL trông giống.
- `aud` chứa exact audience provider yêu cầu.
- Token chưa hết hạn, `nbf`/time-related claims hợp lệ và clock không sai quá mức.
- `sub` (và claims được provider hỗ trợ) nằm trong allowlist workload được duyệt.
- Cloud principal được map đúng từ identity đó, không wildcard cho cả namespaces/clusters không tin cậy.
- Access tới resource vẫn qua **IAM authorization** ở request cuối.

### 6.3. Exchange không phải “giải mã JWT rồi đăng nhập”

Đúng luồng cần là:

~~~text
Pod KSA token
   -> trusted OIDC/identity broker verification
   -> cloud token exchange / STS
   -> temporary cloud principal credential
   -> SDK signs/authenticates actual cloud API call
   -> IAM checks action/resource/condition
~~~

Chỉ đọc claims bằng lệnh decode hoặc nhìn thấy `sub=orders-exporter` **không** chứng minh signature hoặc IAM trust. Với lab, chỉ dùng synthetic JWT/payload; không paste JWT thật vào website/decoder bên ngoài.

### 6.4. Federation là quan hệ có thể thay đổi

Ngay cả khi Kubernetes issuer hợp lệ, cloud trust policy có thể quá rộng. Ví dụ `subject=system:serviceaccount:*:*` hoặc chấp nhận bất kỳ service account trong một project/namespace không được quản trị sẽ cho attacker nhiều đường impersonation. Thay đổi trust policy cũng là security event cần review/audit, không ít quan trọng hơn rotate credential.

## 7. Trust policy: issuer, subject, audience và ranh giới cluster

### 7.1. Quyết định trust có ít nhất ba thành phần

~~~text
TRUSTED ISSUER + EXPECTED AUDIENCE + APPROVED SUBJECT
                          |
                  mapped cloud identity
                          |
              IAM permissions and conditions
~~~

**Issuer** thường xác định trust domain/cluster; **subject** thường nêu namespace và KSA; **audience** giới hạn token có thể đem tới verifier nào. Thiếu bất kỳ điều kiện thiết yếu nào có thể mở nhầm quyền.

### 7.2. Ma trận kiểm thử

| Issuer | Audience | Subject | Kỳ vọng |
|---|---|---|---|
| Trusted cluster A | Cloud STS đúng | `demo/orders-exporter` | Có thể exchange, còn phải qua IAM |
| Trusted cluster A | Cloud STS đúng | `demo/unrelated-app` | **DENY** nếu không allow subject |
| Cluster B không được tin | Cloud STS đúng | `demo/orders-exporter` | **DENY** do issuer |
| Trusted cluster A | API audience khác | `demo/orders-exporter` | **DENY** do audience |
| Trusted cluster A | Cloud STS đúng | Đúng subject nhưng token expired | **DENY** do time validity |
| Trusted cluster A | Cloud STS đúng | Đúng subject, cloud IAM không cấp resource | Exchange có thể PASS, resource request **DENY** |

### 7.3. Không cho namespace/SA name tự trở thành quyền cloud

Tên namespace `payments` hoặc KSA `production-reader` chỉ là metadata danh tính. Một actor có quyền tạo Pod trong namespace sử dụng KSA đó có thể chạy code khác dưới cùng principal. Phải giới hạn:

- Ai được create/update Deployments/Jobs/Pods trong namespace.
- Ai được thay `serviceAccountName` của workload qua admission.
- Ai được sửa KSA annotations và identity bindings.
- Ai được thêm cloud IAM policy/role trust.
- Ai được đổi image, tag/digest và CI release workflow.

Để phân tách mạnh hơn, sử dụng namespace/cluster trust boundaries, ServiceAccount chuyên biệt mỗi workload, trusted image admission và các điều kiện identity bổ sung được provider thực sự hỗ trợ.

### 7.4. Quy tắc thay đổi source of truth

Một cloud trust binding có thể tồn tại trong IAM/Entra dù Kubernetes Pod đã bị xóa. Phải quản lý lifecycle trên **cả hai bên** và review orphan bindings. Với các identity bị xóa/tạo lại cùng tên, đánh giá liệu trust subject theo *tên* có cho identity mới nhận quyền cloud không; nếu cần trust mạnh hơn, dùng kỹ thuật được nhà cung cấp hỗ trợ, approvals và inventory tạo/xóa.

## 8. IAM least privilege: được xác thực chưa có nghĩa được làm mọi thứ

### 8.1. Định nghĩa quyền theo hành động, tài nguyên và điều kiện

Một Pod chỉ cần tải `reports/summary.json` từ bucket định danh không nên có `*:*` ở cấp project/account/subscription. Viết policy intent:

~~~yaml
# Pseudocode minh họa, KHÔNG phải cloud IAM policy API.
identity: k8s://cluster-a/demo/orders-exporter
allowed:
  - action: object.read
    resource: cloud://reports-prod/exports/approved/*
  - action: monitoring.emit
    resource: cloud://telemetry/team-orders
deniedByDefault: true
constraints:
  approvedEnvironment: production
  noSharedAdminRole: true
  approvedResourceOwner: data-platform
~~~

Chuyển thành **AWS IAM actions/resource ARNs, Google IAM roles/resource IAM policies, Azure RBAC DataActions/scope** theo provider. Một YAML policy intent không tự tạo enforcement.

### 8.2. Resource-level permissions không giống account-wide grant

| Mục đích | Quá rộng | Hướng giới hạn hơn |
|---|---|---|
| S3 đọc object | `s3:*` trên `*` | `s3:GetObject` trên objects/prefix được duyệt |
| Google Cloud Storage đọc object | `roles/editor` project-wide | `roles/storage.objectViewer` trên bucket cụ thể, có conditions nếu phù hợp |
| Azure Blob đọc | `Contributor` subscription-wide | `Storage Blob Data Reader` ở storage account/container scope phù hợp |
| Đọc secret cloud | `secretsmanager:*`/project admin | Chỉ get secret ARN/name cần thiết, audit mỗi retrieval |
| Gửi metric | Full monitoring admin | Chỉ API/namespace/metric write actions cần |

Các IAM roles có thể chứa quyền phụ trợ và behavior đặc thù; review **effective permissions**, policy inheritance, resource conditions và service-managed operations trước khi kết luận quyền nhỏ nhất.

### 8.3. Read-only cũng có thể nguy hiểm

Một identity chỉ có `GetObject` trên một bucket chứa dữ liệu khách hàng vẫn có thể **đọc/exfiltrate toàn bộ dữ liệu** trong phạm vi đó. “Read-only IAM” bảo vệ integrity, **không** tự bảo vệ confidentiality. Phân tách datasets/tenants, dùng bucket/object permissions và egress/audit.

### 8.4. Quản lý cross-account/project/subscription

Federation sang tài nguyên ở account/project khác có thể cần **hai phía tin cậy và cho phép**:

- Identity broker/trust của nơi xuất phát.
- IAM/resource policy của cloud nơi tài nguyên tồn tại.
- Cross-account conditions hoặc impersonation bindings nếu được phép.

Không dùng role admin dùng chung chỉ để xử lý cross-account request. Ghi account/project/tenant ID chính xác, data classification, owner và expiry cho quyền tạm.

## 9. AWS EKS: IAM Roles for Service Accounts (IRSA)

### 9.1. Luồng IRSA

AWS EKS hỗ trợ **IAM roles for service accounts (IRSA)**: cluster có OIDC issuer; IAM account đăng ký OIDC identity provider phù hợp; IAM role trust policy giới hạn `iss`/`aud`/`sub`; EKS Pod Identity webhook/platform injection có thể đưa projected token file và role ARN vào Pod environment để AWS SDK dùng **STS `AssumeRoleWithWebIdentity`**.

~~~text
Pod on EKS
   KSA: demo/orders-exporter
       |
       v
Projected OIDC token (aud = sts.amazonaws.com)
       |
AWS SDK credential provider
       |
AWS STS AssumeRoleWithWebIdentity
       |
IAM role trust validates OIDC provider + sub + aud
       |
Temporary IAM role credentials
       |
S3 GetObject under IAM/resource policy
~~~

### 9.2. ServiceAccount annotation minh họa

~~~yaml
# KSA mẫu; role ARN là hư cấu, KHÔNG sử dụng nguyên văn.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-exporter
  namespace: demo
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::000000000000:role/demo-orders-reader
~~~

Annotation là cách IRSA chọn role trong thiết kế tương ứng, không tự tạo IAM role hoặc OIDC provider. Ngoài ra Pod vẫn phải dùng `serviceAccountName: orders-exporter` và chạy tại cluster được cấu hình IRSA. Role phải có **trust policy** đúng và **permissions policy** chỉ cấp cloud actions/resources cần.

### 9.3. Trust policy mẫu với exact subject

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::000000000000:oidc-provider/oidc.eks.example-region.amazonaws.com/id/EXAMPLE"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "oidc.eks.example-region.amazonaws.com/id/EXAMPLE:aud": "sts.amazonaws.com",
          "oidc.eks.example-region.amazonaws.com/id/EXAMPLE:sub": "system:serviceaccount:demo:orders-exporter"
        }
      }
    }
  ]
}
~~~

**Ví dụ không dùng để deploy:** `000000000000` và OIDC provider/region/ID là giá trị giả. Chính sách trust phải dùng đúng OIDC issuer của EKS cluster, registered IAM OIDC provider, audience và subject được phê duyệt. Giới hạn bằng `StringEquals` exact value thay vì wildcard `StringLike "*:*"` không kiểm soát.

### 9.4. Permissions policy là lớp riêng

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::example-orders-reports/approved/*"]
    }
  ]
}
~~~

Policy trên **không cho `s3:ListBucket`**. Nếu ứng dụng cần liệt kê objects, phải xem nhu cầu và cấp thêm action/resource điều kiện bucket/prefix tương ứng. Với bucket dùng SSE-KMS, `kms:Decrypt` và KMS key policy có thể cần **chỉ theo trường hợp cần**, không cấp wildcard KMS để chữa một lỗi `AccessDenied`.

### 9.5. Điều kiện để IRSA thực sự dùng đúng role

1. Cluster OIDC issuer và IAM OIDC provider hợp lệ/trusted.
2. IAM role trust `aud/sub` exact.
3. KSA annotation đúng role ARN, Pod dùng KSA đó.
4. Mutating identity injection hoạt động theo version và SDK hỗ trợ web identity token credentials.
5. STS endpoint reachable qua network egress/DNS/proxy/VPC endpoint theo platform.
6. IAM policies/resource policies cho phép action cụ thể.
7. Node instance profile/IMDS credentials không tạo **fallback đặc quyền rộng** khi IRSA unavailable.

### 9.6. Các lỗi IRSA hay gặp

| Triệu chứng | Cần kiểm tra |
|---|---|
| `InvalidIdentityToken` hoặc issuer không tin | IAM OIDC provider, issuer URL/JWKS và certificate trust |
| `AccessDenied` trên `AssumeRoleWithWebIdentity` | Role trust `sub/aud` và role ARN |
| Token file không tồn tại | KSA annotation, webhook/injection, service account selection |
| STS credentials nhận được nhưng S3 denied | Role IAM permission, bucket policy, encryption/KMS |
| SDK vẫn dùng node role | Credential chain, SDK version, IMDS reachability và fallback |
| Một Pod khác dùng cùng KSA có quyền S3 | Kubernetes RBAC/admission giới hạn `create Pod` và SA use |

**Bảo mật:** IRSA không phải barrier tuyệt đối với node compromise. Pod không được dùng chung quyền IAM node rộng, và việc Pod có thể truy cập IMDS cần được đánh giá riêng.

## 10. AWS EKS Pod Identity: khác IRSA như thế nào?

### 10.1. Phân biệt hai cơ chế, không gọi chung là IRSA

**Amazon EKS Pod Identity** có luồng khác IRSA. Người quản trị tạo **Pod Identity association** giữa EKS cluster, namespace/KSA và IAM role. **EKS Pod Identity Agent** chạy trên các nodes hỗ trợ; AWS SDK trong Pod nhận credentials qua endpoint/credential provider dành cho agent theo platform injection. Agent tích hợp với EKS identity service, không cần Pod trực tiếp tự trao OIDC token tới STS theo cùng trust policy IRSA.

~~~text
Pod and KSA in EKS cluster
       |
EKS Pod Identity association (cluster / namespace / SA -> role)
       |
SDK container credential provider / node-local Pod Identity Agent
       |
EKS identity service + IAM role assumption
       |
Temporary credentials -> S3/DynamoDB/other AWS API
~~~

### 10.2. Trust policy cho EKS Pod Identity

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": { "Service": "pods.eks.amazonaws.com" },
      "Action": [
        "sts:AssumeRole",
        "sts:TagSession"
      ]
    }
  ]
}
~~~

Đây là **ví dụ role trust tối thiểu về hình thức**, chưa phải production policy. Cần giới hạn ai được tạo association, chọn cluster/SA, role trust conditions/session tags khi phù hợp, và IAM permissions. Nó **không phải** chính sách IRSA có `sts:AssumeRoleWithWebIdentity` và IAM OIDC principal. Không hoán đổi hai trust policy.

### 10.3. Association và quyền quản trị

Một association có thể được tạo bằng AWS Console/API/CLI hoặc IaC bởi **principal quản trị được phê duyệt**:

~~~text
cluster:      approved-eks-cluster
namespace:    demo
serviceAccount: orders-exporter
role:         arn:aws:iam::000000000000:role/demo-orders-reader
~~~

Người có quyền quản trị associations có thể cấp role mạnh cho một KSA nếu IAM/policies không ngăn. Vì vậy kiểm soát **`eks:CreatePodIdentityAssociation`/Update/Delete** và **`iam:PassRole`** (theo yêu cầu API) là phần quan trọng của security boundary, bên cạnh Kubernetes RBAC.

### 10.4. Quy trình kiểm chứng

- Cluster/compute type và node agent hỗ trợ EKS Pod Identity theo phiên bản/platform.
- Agent/Pod credential environment/projection đúng và SDK hỗ trợ container credentials.
- Pod chỉ dùng KSA đã được association.
- IAM role trust/service principal và policy đúng.
- Node identity/IMDS không bị dùng ngoài dự kiến.
- Cloud audit records thể hiện role session phù hợp.

Không kết luận “IRSA hỏng” khi Pod đang dùng EKS Pod Identity; kiểm tra **cơ chế thực tế** trước troubleshooting.

### 10.5. So sánh AWS

| Tiêu chí | IRSA | EKS Pod Identity |
|---|---|---|
| Trust chính | Cluster OIDC provider + IAM role `sts:AssumeRoleWithWebIdentity` | `pods.eks.amazonaws.com` service principal + EKS association |
| Liên kết KSA→role | KSA annotation và IAM trust | EKS Pod Identity association |
| Cấp credentials | Projected web identity token → STS qua SDK | Agent/SDK container credential provider → EKS identity service |
| Triển khai node agent | Không bắt buộc dùng EKS Pod Identity Agent cho IRSA | Cần agent/support trên node theo platform |
| Rủi ro chung | Token/role misuse, IAM broad, node fallback | Same + association/agent API/control plane scope |

Không chọn “mặc định an toàn nhất” chỉ từ tên công nghệ. Chọn theo EKS environment, SDK support, operational burden, audit, trust policy và least privilege.

## 11. GKE: Workload Identity Federation for GKE

### 11.1. Cơ chế chính

**Workload Identity Federation for GKE (WIF for GKE)** cho phép Kubernetes workloads truy cập Google Cloud APIs mà không cần JSON private key của Google service account trong container. Một **GKE metadata server** liên kết danh tính KSA/workload với Google IAM; ứng dụng dùng **Application Default Credentials (ADC)** và cloud client library để nhận credentials/tokens phù hợp.

Hai mô hình cấp quyền phổ biến:

1. **Direct resource access:** Grant IAM role trực tiếp cho federated Kubernetes principal ở resource phù hợp.
2. **IAM service account impersonation:** Cho KSA được impersonate một Google IAM service account (GSA) qua IAM binding, rồi resource IAM grant cho GSA.

### 11.2. Workload identity pool và principal identity

Ví dụ format **federated principal identifier** với các placeholder:

~~~text
principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/PROJECT_ID.svc.id.goog/subject/ns/demo/sa/orders-exporter
~~~

`PROJECT_NUMBER` và `PROJECT_ID` là hai giá trị khác nhau; pool và subject phải khớp GKE project/namespace/KSA thực. IAM binding phải được đặt **đúng scope** (ví dụ bucket), không phải mặc định ở project root.

Một cách viết grant intent:

~~~text
Resource: gs://example-orders-reports
Principal: (the exact GKE federated principal above)
Role: roles/storage.objectViewer
~~~

Đây là minh họa, chưa phải lệnh `gcloud` hợp lệ. Không cấp `roles/editor`/`roles/owner` project-wide để sửa lỗi SDK.

### 11.3. IAM service account impersonation

Trong mô hình impersonation, KSA có annotation như:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-exporter
  namespace: demo
  annotations:
    iam.gke.io/gcp-service-account: orders-reader@example-project.iam.gserviceaccount.com
~~~

Phải có IAM binding phù hợp cho phép principal KSA impersonate GSA, thường dùng `roles/iam.workloadIdentityUser` với member form được Google hỗ trợ, ví dụ:

~~~text
serviceAccount:PROJECT_ID.svc.id.goog[demo/orders-exporter]
~~~

Và GSA chỉ được cấp storage role trên bucket cần thiết. Annotation **không tự** tạo binding, không tự cấp quyền đọc bucket.

### 11.4. Node metadata server và cluster mode

Trên **GKE Standard**, cần bật WIF for GKE phù hợp tại cluster/node pool và đảm bảo các Pods chạy trên nodes có GKE metadata server hỗ trợ; trên **Autopilot**, WIF for GKE là cơ chế được cấu hình theo platform. Các trường cấu hình, phiên bản và tính năng thay đổi theo release; kiểm tra tài liệu GKE và cluster thực trước khi thay.

**Không dùng node service account rộng như fallback** cho mọi workloads; một Pod không được cấp đúng WIF vẫn có thể cần được chặn thay vì quay sang đường credential node.

### 11.5. Test từ SDK và cloud audit

Cloud client library dùng ADC qua metadata server và token exchange; test một **GetObject** được phép và một bucket không được phép trong sandbox, quan sát cloud audit và KSA. Nếu nhận 403, kiểm tra principal mapping, IAM binding scope, GSA impersonation permissions và API enablement trước khi gán `roles/owner`.

### 11.6. Điều cần nhớ

- **Không gắn Google JSON service account private key** vào Pod nếu WIF được hỗ trợ.
- KSA name/namespace và pool/source cluster trust cần quản trị.
- Direct federated principal và GSA impersonation là **hai cách authorize**, không hoán đổi đơn giản.
- Metadata server là **identity delivery path** cần bảo vệ cả khả năng sẵn sàng lẫn access controls.

## 12. AKS: Microsoft Entra Workload ID và federated identity credential

### 12.1. Luồng trong AKS

**Microsoft Entra Workload ID** trên AKS sử dụng Kubernetes ServiceAccount token với OIDC issuer của cluster, một **federated identity credential** trên ứng dụng/managed identity phía Entra, và Azure SDK để trao token lấy access token cho Azure resources.

~~~text
AKS Pod using ServiceAccount demo/orders-exporter
           |
AKS OIDC issuer + projected token
           |  aud = api://AzureADTokenExchange
           |
Azure workload identity webhook injects token path + environment
           |
Azure SDK WorkloadIdentityCredential / DefaultAzureCredential
           |
Microsoft Entra token exchange
           |
User-assigned managed identity or app registration
           |
Azure resource RBAC/DataActions on scoped Blob/Key Vault/other resource
~~~

Phải cấu hình cluster bật OIDC issuer/workload identity theo platform, trust credential phía Entra và workload labels/annotations tương ứng. Không tự giả định chỉ tạo KSA là đủ để gọi Azure API.

### 12.2. Federated credential phải match chính xác

Ví dụ identity association cần các trường:

~~~json
{
  "issuer": "https://oidc.example.invalid/aks/cluster-a/",
  "subject": "system:serviceaccount:demo:orders-exporter",
  "audiences": ["api://AzureADTokenExchange"]
}
~~~

`issuer` trong JSON là hư cấu. Trong cấu hình thực, dùng **exact AKS cluster OIDC issuer URL** do platform công bố, giữ đúng trailing slash nếu có, subject đúng namespace/KSA, audience đúng Entra token exchange. FIC nằm trên identity/ứng dụng được quản lý và ràng buộc với client/tenant thật.

### 12.3. ServiceAccount annotation và Pod label

~~~yaml
# Mẫu học tập; client ID là chuỗi giả, không có binding thực.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-exporter
  namespace: demo
  annotations:
    azure.workload.identity/client-id: "00000000-0000-0000-0000-000000000000"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-exporter
  namespace: demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-exporter
  template:
    metadata:
      labels:
        app: orders-exporter
        azure.workload.identity/use: "true"
    spec:
      serviceAccountName: orders-exporter
      containers:
        - name: app
          image: registry.example.invalid/team/orders-exporter@sha256:REPLACE_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            runAsUser: 10001
            capabilities:
              drop: ["ALL"]
~~~

Manifest không thể triển khai nguyên văn: client ID/image digest giả và application/container command chưa được xác định. Label `azure.workload.identity/use: "true"` trên **Pod template** được AKS workload identity webhook sử dụng trong mô hình phổ biến; ServiceAccount annotation chọn Azure client ID. **Khi triển khai, kiểm tra webhook, Entra federated credential, tenant, token file injection và SDK**.

### 12.4. Những biến môi trường SDK có thể nhận

Trên phiên bản AKS/SDK hỗ trợ, webhook thường cung cấp các biến như:

~~~text
AZURE_CLIENT_ID
AZURE_TENANT_ID
AZURE_FEDERATED_TOKEN_FILE
AZURE_AUTHORITY_HOST     # khi platform cần
~~~

Đây là **metadata chọn credential/token path**, không phải bản thân secret cloud dài hạn. Không ghi **nội dung token file**. Azure SDK hỗ trợ `WorkloadIdentityCredential` và `DefaultAzureCredential`; với credential chain tự động phải xác minh principal được chọn, vì environment credentials hoặc managed identity ở nơi khác có thể ưu tiên khác tùy library/version.

### 12.5. Phân quyền Blob theo scope

Identity được federate muốn đọc blob cần Azure RBAC phù hợp, ví dụ **Storage Blob Data Reader** ở storage account hoặc container scope có rủi ro chấp nhận được. Azure subscription `Contributor` không phải cấu hình thay thế cho blob DataActions chính xác.

**Phân biệt:** Tạo federated identity credential xác nhận **ai có thể exchange token**, còn role assignment trên storage resource xác định **được đọc/ghi tài nguyên nào**.

### 12.6. Lỗi AKS/Entra hay gặp

| Triệu chứng | Kiểm tra |
|---|---|
| Token file/env không xuất hiện | Pod label, SA annotation, webhook/admission, Pod recreate sau update |
| Entra token exchange báo mismatch | Exact issuer/subject/audience/tenant/client ID |
| Cloud API 403 | Data-plane Azure RBAC scope, role propagation, resource type |
| SDK chọn node identity | Credential chain, AZURE_* env, metadata path |
| Token expired | Kubelet projection/refresh, SDK cache/refresh, clock |
| Wrong namespace nhận identity | RBAC create Pod, KSA reference, FIC subject allowlist |

Không sửa lỗi bằng cách tạo Service Principal client secret dài hạn và bỏ federation nếu mục tiêu là loại bỏ static cloud credentials; xác định nguyên nhân trước.

## 13. So sánh AWS, Google Cloud và Azure

| Thuộc tính | AWS EKS IRSA | EKS Pod Identity | GKE WIF | AKS Entra Workload ID |
|---|---|---|---|---|
| Workload anchor | KSA | KSA + EKS association | KSA + GKE workload pool | KSA + AKS OIDC issuer |
| Cơ chế chuyển danh tính | OIDC web token→STS | Pod Identity Agent/association→temporary creds | GKE metadata server→Google IAM/STS | OIDC web token→Entra token exchange |
| Cloud trust/binding | IAM OIDC provider + role trust | `pods.eks.amazonaws.com` role trust + association | IAM principal hoặc impersonation binding | Entra FIC + managed identity/app |
| Thông tin trong Pod | Projected token + role env | Agent credential endpoint/env | ADC qua GKE metadata server | Token file và `AZURE_*` env |
| Quyền truy cập cuối | AWS IAM role/resource policy | AWS IAM role/resource policy | Google IAM resource policy | Azure RBAC/resource DataActions |
| Kiểm soát then chốt | Exact `iss/sub/aud` | Association admin+SDK+agent | Pool, KSA, IAM scope, metadata server | Exact `iss/sub/aud`, client ID, Pod label |
| Rủi ro khi compromised Pod | Role được dùng trong session TTL | Role credentials/session | Federated principal/GSA access token | Managed identity access token |

**Không đồng nhất hóa các giải pháp:** Mỗi provider có SDK contracts, injection mechanism, identity metadata, audit fields, policy syntax và điều kiện hỗ trợ khác nhau. Chỉ so sánh **security objectives** tương đương (short-lived/least privilege/issuer trust), không copy JWT audience/role trust từ cloud này sang cloud khác.

### 13.1. Đường đi cloud API không nhất thiết trùng nhau

Một số SDK gọi public STS endpoint, một số gọi metadata server/agent tại node, rồi cloud service. NetworkPolicy default-deny có thể chặn DNS, metadata/agent hoặc token exchange. Khi debug, xác định đường thật bằng tài liệu provider, approved flow logs và SDK logs **đã redacted**, không bật outbound Internet unrestricted.

### 13.2. Phạm vi identity theo Pod khác theo provider

IRSA/AKS có token file trong Pod; EKS Pod Identity/GKE có agent/metadata server làm trung gian. Một Pod bị compromise có thể **sử dụng khả năng cloud** trong cả hai mô hình dù không lấy được private key dài hạn. Đừng hứa một metadata agent tự ngăn mọi token misuse từ chính workload được cấp quyền.

## 14. Container workloads ngoài Kubernetes

Workload identity không bắt buộc phải có KSA/OIDC. Một container chạy trong managed compute có thể được platform cấp identity theo task/revision/job mà không cần Kubernetes ServiceAccount.

### 14.1. AWS ECS task role

Trên Amazon ECS, **task IAM role** cho application container truy cập AWS APIs bằng credentials tạm thời do ECS task credential endpoint cung cấp. Phân biệt:

- **Task role:** Quyền của ứng dụng khi gọi S3/SQS/DynamoDB.
- **Task execution role:** Quyền cho ECS agent/runtime thực hiện việc như pull image từ ECR hoặc gửi logs, không tự đồng nghĩa quyền ứng dụng.
- **EC2 instance profile/node role:** Quyền host/instance; không nên dùng chung cho mọi task để thay task role.

Trong ECS task definition, gắn task role với quyền nhỏ nhất; SDK lấy credentials theo ECS-supported container credential provider. Không tạo static `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` trong image. Kiểm tra role được SDK sử dụng, network và cloud audit.

### 14.2. Google Cloud Run service identity

Cloud Run services/jobs có thể sử dụng **service identity** (Google service account được gắn vào service/revision/job); client libraries dùng ADC qua metadata server được quản lý. Không cần nhúng Google service account JSON key. Ai có quyền deploy/đổi service account identity có thể tăng quyền runtime, nên kiểm soát service deployment/IAM `actAs` tương ứng và resource role scope.

### 14.3. Azure Container Apps managed identity

Azure Container Apps hỗ trợ managed identities (system-assigned/user-assigned theo loại môi trường/tính năng). Ứng dụng dùng Azure Identity SDK để lấy tokens qua identity endpoint theo platform. Không tự áp AKS Pod labels/OIDC KSA semantics lên Container Apps. Đánh giá đúng managed identity assignment, revisions, SDK support, RBAC scope và container environment protections.

### 14.4. Jobs/CI containers bên ngoài cloud runtime

CI/CD jobs, on-premises Kubernetes, HashiCorp Nomad, self-hosted runners hoặc VM containers có thể dùng OIDC federation do CI/identity broker hỗ trợ. Trust policy phải ràng buộc **repo/workflow/ref/environment/runner approval** tương ứng, không chấp nhận mọi workflow trong organization. Khi không có federation provider, nên dùng một credential broker có authorization/audit/short TTL thay vì sao chép lâu dài một service account key.

### 14.5. Node identity khác container identity

Một container trên VM không tự có workload identity riêng chỉ vì host VM có instance role. Nếu tất cả containers dùng chung instance metadata role, blast radius lớn và khó attribution. Chọn task/service/pod identity khi platform hỗ trợ, và hạn chế node identity permissions + metadata reachability.

## 15. Vòng đời credentials và refresh

### 15.1. Các khoảng thời gian khác nhau

~~~text
Time t0: kubelet requests projected KSA token
Time t1: SDK exchanges token for cloud credentials
Time t2: app invokes cloud resource
Time t3: SDK refreshes expiring credentials
Time t4: Pod is deleted or cloud trust is revoked
Time t5: previously issued cloud session may expire/revoke under provider rules
~~~

**Không giả định `exp` của KSA token giống expiry của cloud STS credentials.** Đây là hai credentials khác nhau với lifetimes/refresh paths riêng; cloud session có thể còn hiệu lực sau khi token nguồn hết hạn hoặc Pod bị xóa, theo provider/session revocation behavior.

### 15.2. Rotation tự động không thay trách nhiệm của app

- SDK cần hỗ trợ credential providers/refresh đúng cách.
- App không nên đọc token một lần rồi cache vô hạn.
- Nếu dùng file projected token, library cần reread khi refresh thay vì pin contents cũ.
- Đối với stream/connection lâu, kiểm tra cách client refresh/authenticate lại.
- Clock synchronization và provider token endpoints cần sẵn sàng.
- Token renewal failure phải được giám sát thay vì silently fallback sang credential khác.

### 15.3. KSA token không phải vật tư để commit

Không sao chép KSA token thật vào `Secret` cố định, Git repository, CI artifact, local laptop hoặc remote troubleshooting service để dùng ngoài Pod. Những hành động này phá mục tiêu short-lived ephemeral binding và tạo thêm bề mặt lộ.

### 15.4. Bằng chứng không tiết lộ token

Ghi issuer URL, **subject string từ nguồn trusted policy**, expected audience, token expiry range (nếu cần), cloud principal ID, SDK provider type và request correlation IDs; không xuất full JWT/Authorization header/temporary secret keys.

### 15.5. Thu hồi phải phân biệt ba lớp

1. **Prevent new exchanges:** Thu hồi cloud role trust, federation binding hoặc KSA association.
2. **Prevent new deployments:** Admission/RBAC chặn việc tạo Pod dùng KSA/identity bị compromise.
3. **Deal with issued sessions:** Theo provider khả năng deny/revoke session credentials, đợi TTL theo quy trình hoặc containment ở resource/network; không hứa vô hiệu lập tức nếu backend không hỗ trợ.

## 16. SDK credential chain và metadata/IMDS

### 16.1. “Không có secret trong manifest” chưa đủ

AWS/Google/Azure SDK có **credential discovery chain**, ví dụ environment credentials, shared config, workload identity provider, metadata/agent. Nếu app image có sẵn secret environment variables từ deployment cũ hoặc mount host credentials, SDK có thể **chọn credential khác** với ý định.

| Nguồn credentials | Kiểm soát |
|---|---|
| Environment static access keys | Bỏ key dài hạn, secrets scanning và admission |
| Mounted cloud config files | Không mount `~/.aws`/`~/.config/gcloud`/`~/.azure` từ host |
| KSA projected token | KSA/audience/scope/TTL đúng |
| EKS Pod Identity Agent/GKE metadata server | Node agent reachability và credential association đúng |
| Node IMDS/instance profile | Node role hẹp và hạn chế Pod access khi cần |
| Developer local ADC | Không copy vào production image/volume |

### 16.2. Instance Metadata Service (IMDS) là đường riêng

Trên EC2, instance metadata có thể cung cấp **instance profile credentials** nếu workload có thể tiếp cận service theo network/policy. EKS IRSA **không tự đảm bảo chặn mọi Pod truy cập IMDS**; một số điều kiện như `hostNetwork` khiến access khác với Pod thường. Thiết kế node IAM role nhỏ nhất, EC2 IMDSv2 và hop limit/network policies theo guidance cho compute model của mình; không thay đổi metadata setting production khi chưa đánh giá CNI/node agents và workloads.

Azure/Google cũng có metadata endpoints/managed service identity delivery; cơ chế bảo vệ và token audiences khác nhau. Không copy hướng dẫn chặn `169.254.169.254` từ AWS sang GKE/AKS một cách mù quáng: có provider **dùng metadata service đó để cấp workload identity hợp lệ**.

### 16.3. Kiểm tra đúng principal được chọn

Trong môi trường lab có quyền, dùng một **API nhận dạng không tiết lộ secret**, ví dụ AWS STS `GetCallerIdentity`, hoặc thông tin principal/role từ cloud audit/provider tooling. Không in token. Với Google/Azure, xác minh từ SDK trace đã redacted hoặc cloud audit ID; một endpoint “GetCallerIdentity” giống AWS không tồn tại đồng nhất ở mọi provider.

**PASS** chỉ khi observed principal/role/session trùng mapping đã duyệt và một resource test được phép trong khi resource ngoài phạm vi bị từ chối.

### 16.4. Fallback nguy hiểm

Nếu federation lỗi nhưng request vẫn thành công nhờ credentials node hoặc environment key cũ, đây là **security failure** dù ứng dụng không báo lỗi. Audit phải phát hiện unexpected principals và credential chain fallback. Không bật static node-wide role để giảm lỗi production nếu không có exception/bounded IAM scope.

## 17. Kubernetes RBAC, ServiceAccount reuse và quyền “dùng danh tính”

### 17.1. KSA là một resource, Pod chọn KSA

Một Deployment/Pod có thể khai báo `spec.serviceAccountName`. Bảo vệ `update serviceaccounts` chưa đủ nếu actor vẫn có thể **tạo Pod dùng một KSA đã tồn tại** trong namespace và platform/admission không có ràng buộc thêm. Trong Kubernetes chuẩn không có một RBAC verb `use serviceaccounts` chung mặc định tương đương mọi cloud; quyền tạo Pods/workload controllers trong namespace thường là điểm cần review kỹ.

### 17.2. Ma trận quyền vận hành

| Kubernetes capability | Hệ quả tiềm tàng |
|---|---|
| `create pods` trong namespace | Có thể chạy workload dùng KSA của namespace nếu không có admission constraints |
| `update deployments` | Có thể đổi image, command, `serviceAccountName`/volumes |
| `create jobs/cronjobs` | Có thể tạo Pod ngắn hạn dùng KSA gắn cloud role |
| `pods/exec` | Có thể thực thi code trong Pod có sẵn và dùng cloud credentials |
| `pods/ephemeralcontainers` | Debug container có thể tăng visibility vào Pod theo policies |
| `get secrets` | Có thể đọc Kubernetes Secret; không giống KSA token file nhưng là rủi ro độc lập |
| `update serviceaccounts` | Có thể sửa annotations/binding hints theo provider |
| Cluster-admin | Có thể thay admission/RBAC và tạo identity paths rộng |

**Phụ thuộc nền tảng:** Tác động của từng quyền còn tùy Pod Security/validating admission, node isolation, sidecar security context và workload controller policies.

### 17.3. Đề xuất scope mỗi ứng dụng

~~~text
Namespace: team-orders-prod
  KSA: orders-exporter-prod
  Cloud identity: orders-reports-readonly
  Allowed: approved reports objects
  Denied: secrets, DB admin, other teams, write/delete

Namespace: team-orders-staging
  KSA: orders-exporter-staging
  Cloud identity: sandbox-reports-readonly
  Allowed: non-sensitive test dataset
  Denied: production resources
~~~

Không dùng cùng KSA/cloud role cho dev/staging/prod để tiện cấu hình. Khác issuer/trust pool nếu có thể và kiểm tra **namespace + cluster + environment** ở cả kube admission lẫn cloud IAM policy.

### 17.4. Admission bảo vệ identity assignment

Với Kyverno/Gatekeeper/ValidatingAdmissionPolicy hoặc policy engine phù hợp, có thể định nghĩa policy:

~~~yaml
# Pseudocode về intent, KHÔNG phải syntax API của policy engine.
workloadIdentityPolicy:
  allowedServiceAccounts:
    - namespace: team-orders-prod
      workload: orders-exporter
      serviceAccount: orders-exporter-prod
      approvedImages:
        - registry.example.invalid/team/orders-exporter@sha256:APPROVED
  denyCrossNamespaceReferences: true
  preventUntrustedPodCreationUsingPrivilegedKSA: true
  protectIdentityAnnotations: true
  requireSignedImages: true
  prohibitUnapprovedHostMetadataAccess: true
~~~

**Lưu ý:** Kubernetes core không tự enforce một rule như trên. Chính sách cần chuyển đổi sang engine hỗ trợ, test bằng real denied/allowed cases và kiểm tra serviceaccount identity binding được cloud provider thực sự dùng.

### 17.5. Không tự tin image pinning đủ ngăn impersonation

Ngay cả khi admission yêu cầu image digest A, attacker có thể khai thác lỗ hổng trong chính image đó hoặc vào Pod qua `exec` nếu quyền rộng. Dùng runtime hardening, `allowPrivilegeEscalation: false`, drop capabilities, read-only rootfs, egress controls, secret minimization và IAM permissions nhỏ nhất.

## 18. Multi-tenancy, namespace và identity confusion

### 18.1. Một namespace không tự tạo trust boundary mạnh

Mọi workload được phép tạo trong một namespace có thể ảnh hưởng nhau qua network/volume/policy và KSA reuse tùy configuration. Nếu nhiều tenant không tin nhau, không cho họ chia sẻ cloud-connected KSA. Khi cần isolation mạnh, dùng tách namespace với RBAC/admission, node pools hoặc clusters/identity pools theo threat model.

### 18.2. Confused deputy trong credential broker

Một service trung gian có quyền trao credentials hoặc gọi cloud APIs thay các Pods phải phân biệt **caller identity** và **requested resource**, không chỉ dựa trên untrusted headers như `X-Service-Name: orders-exporter`. Một endpoint cấp cloud token dựa vào một string do Pod tự khai có thể thành confused deputy.

Đối với identity broker:

1. Xác minh caller token/connection identity từ trust root đã cấu hình.
2. Ràng buộc namespace, SA, cluster, tenant và audience theo policy.
3. Không cho caller tự chọn role admin tùy ý.
4. Chỉ cấp token có expiry/audience/permissions đã phê duyệt.
5. Ghi audit without sensitive token contents.

### 18.3. OIDC subject trùng tên ở hai cluster

Hai clusters A/B có thể đều có `system:serviceaccount:demo:orders-exporter`. Nếu cloud trust không kiểm tra **issuer/pool source**, attacker từ cluster B có thể tìm cách impersonate workload production A khi trust được cấu hình quá rộng. Không coi namespace+SA name là globally unique identity.

### 18.4. Namespace deletion/recreation

Nếu trust dựa vào `namespace/name`, Kubernetes namespace/SA có thể bị xóa và tạo lại cùng tên. Phải có quy trình deprovision cloud bindings **trước hoặc cùng lúc** với deprovision namespace, và reapproval khi cấp lại tên. Một vài provider/mode có thể cho policy dựa identity attributes khác, nhưng không giả định chúng hỗ trợ Pod UID/SA UID trong mọi trust policy.

### 18.5. Cross-tenant workload scheduling

Nếu multi-tenant Pods chạy cùng node, một node compromise/host networking/runtime vulnerability có thể làm lộ nhiều identities. Tách nodes cho high-trust workloads, cập nhật kernel/runtime, hạn chế hostPath/privileged daemonsets và đánh giá sandboxed runtimes khi phù hợp. Workload identity không phải thay thế host isolation.

## 19. Image provenance, runtime attestation và cloud identity

### 19.1. Ba chữ “identity” không đồng nghĩa

| Hệ thống | “Identity” được xác minh |
|---|---|
 OCI signature | Ai ký image manifest digest |
| Build provenance | Workflow/builder/source tạo artifact theo evidence |
| Kubernetes KSA | Pod được cấu hình dùng ServiceAccount nào |
| Cloud federation | Verifier tin issuer/subject/audience hoặc identity agent association nào |
| Service mesh SPIFFE/mTLS | Service/workload peer identity trong kết nối service-to-service |

Cloud SDK nhận credentials từ KSA **không** chứng minh bytes image đang chạy đã được duyệt. Image ký hợp lệ **không** chứng minh KSA cloud role đúng hoặc IAM nhỏ nhất.

### 19.2. Chuỗi phát hành cần kiểm soát

~~~text
Reviewed source + lockfiles
  -> trusted build, SBOM, vulnerability scan
  -> signed image index/manifest digest
  -> admission verifies image + workload security context
  -> Pod deployed with approved KSA
  -> cloud trust maps KSA/issuer to scoped principal
  -> SDK uses intended credential provider
  -> cloud IAM authorizes exact resource action
  -> audit verifies actual identity and runtime Pod/imageID
~~~

Đây là defense in depth: nếu một tầng bị bypass, các tầng còn lại giảm blast radius. Không hứa bất kỳ tầng đơn lẻ chống được compromise toàn node hoặc người có cloud IAM admin.

### 19.3. Mối nguy khi build pipeline có cloud credentials

CI không nên đóng gói credentials runtime vào image layers, Docker build `ARG/ENV` hoặc artifact attestation. Pipeline build/push image có thể dùng **identity riêng cho CI** (OIDC federation theo workflow/ref); production Pod identity phải **khác** với CI identity, không dùng một admin principal chung cho cả build và runtime.

### 19.4. Mutable tags và identity binding

Nếu Deployment cho phép `:latest` trong khi KSA có quyền production bucket, attacker/supply-chain incident có thể thay binary dưới cùng cloud identity. Pin image digest, verify signature/provenance và hạn chế ai được update Deployments/KSAs; audit resolved runtime imageIDs sau rollout.

## 20. SPIFFE/SPIRE, mTLS và cloud federation: giao nhau ở đâu?

### 20.1. SPIFFE ID là workload identity theo trust domain

SPIFFE định nghĩa identity URI như:

~~~text
spiffe://prod.example.invalid/ns/orders/sa/orders-exporter
~~~

SPIRE có thể attestate node/workload và cấp SVID (X.509 hoặc JWT theo workload API/profile). Chúng thường dùng để **xác thực service-to-service**, chẳng hạn mTLS giữa API/DB hoặc identity-based access trong service mesh.

### 20.2. Không mặc định cloud IAM tin SPIFFE ID

Một cloud provider chỉ cấp credentials cho những identity sources/trust providers đã được cấu hình và hỗ trợ. Có thể triển khai identity broker/credential federation được cấu hình tin SPIFFE JWT-SVID, nhưng **không phải** mọi AWS/GCP/Azure SDK tự exchange một SPIFFE ID thành cloud token. Phải kiểm tra adapter/trust support và audience/subject mappings.

### 20.3. Phân biệt hai mục tiêu

~~~text
orders-api --(SPIFFE mTLS)--> orders-db
     |
     +--(KSA/Cloud WIF)--> cloud object storage
~~~

mTLS identity xác minh **peer trong kết nối ứng dụng**, còn cloud identity giúp gọi cloud service. Một hệ thống có thể dùng cả hai nhưng trust roots, key lifetimes, identities và policies cần được quản trị riêng.

### 20.4. Node attestation không bảo đảm binary không bị chiếm

Một SVID/keyless token được cấp hợp lệ cho workload chạy trên node được chứng thực vẫn có thể bị **lạm dụng bởi process đã bị exploit**. Cần app security, runtime constraints, identity permissions và incident controls.

## 21. Networking: egress, STS và metadata endpoints

### 21.1. Default-deny network có thể chặn đường credential

Trong Kubernetes, nếu áp default-deny egress, ứng dụng có thể mất khả năng:

- Gọi DNS cần để resolve identity/cloud API endpoints.
- Gọi AWS STS endpoint/VPC endpoint khi dùng IRSA.
- Gọi GKE metadata server hoặc node-local identity agent.
- Gọi Azure Entra token endpoints khi dùng AKS WIF.
- Gọi chính cloud resource đích (S3/GCS/Blob).

**Không mở `0.0.0.0/0:443` bừa bãi** chỉ vì có authentication failure. Xác định **credential path đúng theo provider/mode**, allowlist destinations/ports theo khả năng CNI/proxy và test còn chặn ngoài scope.

### 21.2. Mạng nội bộ của identity agent

EKS Pod Identity Agent và GKE metadata server có thể sử dụng node-local endpoints/IP đặc thù. Một NetworkPolicy chuẩn dựa trên Pod selectors không luôn xử lý traffic tới host/agent theo cùng semantics CNI. Kiểm tra Kubernetes hostNetwork/host endpoint policy, eBPF/iptables NAT và cloud firewall; không copy deny rule của IMDS node rộng sang mọi WIF scheme.

### 21.3. DNS và proxy

Credential broker có thể cần egress qua corporate proxy. SDK phải hỗ trợ proxy, trusted CA certs, no-proxy cho node-local metadata endpoints (nếu provider yêu cầu), timeout/retry và secret redaction. Lỗi TLS certificate ở proxy không được giải bằng cách tắt TLS verification hoặc chấp nhận JWT với issuer bất kỳ.

### 21.4. Metadata theft và SSRF

Server-Side Request Forgery (SSRF) hoặc app code execution có thể cho attacker gọi metadata endpoints từ Pod nếu reachable. Với dynamic workload identity, endpoint vẫn có thể cấp token **cho chính Pod được cấp quyền**, tức compromised Pod vẫn có cloud reachability. Hạn chế cloud IAM, ứng dụng chống SSRF, network policy phù hợp, metadata controls và cloud audit là các lớp cần có.

### 21.5. Đo egress trước khi chặn

Trước policy thay đổi, thu approved flow metadata không chứa token: DNS names/cloud service IP ranges theo provider, TCP destination, certificate hostname, request error types và principal từ cloud audit. Sau policy, test:

1. Valid workload→identity exchange **PASS**.
2. Valid workload→approved resource action **PASS**.
3. Unrelated workload→same cloud role **DENY**.
4. Valid workload→outside resource action **DENY**.
5. Unauthorized metadata/node identity path **DENY** hoặc được kiểm soát theo architecture.

## 22. Troubleshooting có hệ thống

### 22.1. Chuỗi kiểm tra tám bước

1. **Which Pod?** Namespace/Pod UID, ServiceAccount name, node, image digest.
2. **Which identity mode?** AWS IRSA/EKS Pod Identity, GKE WIF direct/GSA impersonation, AKS Entra WIF, ECS task role, Cloud Run service identity...
3. **Is token/agent available?** Có đường projected token/metadata agent theo provider? Đừng in contents.
4. **Claims/trust?** Exact issuer, subject, audience, expiry và cloud association/FIC/trust role.
5. **SDK provider?** AWS web identity vs container provider; Google ADC; Azure WorkloadIdentityCredential/DefaultAzureCredential.
6. **Network reachability?** DNS/STS/metadata endpoints/proxy/TLS/clock.
7. **IAM permissions?** STS exchange có được chấp nhận? Resource action có bị deny độc lập không?
8. **Audit?** Cloud principal observed đúng KSA/role/binding, absence of fallback, test negative cases.

### 22.2. Các lỗi có thể giống nhau nhưng nguyên nhân khác

| Biểu hiện | Nguồn lỗi có thể | Kiểm chứng an toàn |
|---|---|---|
| “No credentials found” | Token injection thiếu, SDK chưa hỗ trợ, env sai | Pod annotations/labels, SDK version, path exists (không cat token) |
| “InvalidIdentityToken” | Issuer/aud/signature/trust sai | Compare cloud provider/trust fields từ config được duyệt |
| “Token expired/not yet valid” | Clock skew, kubelet refresh, SDK cache | Time sync, token projection/refresh telemetry |
| “AccessDenied assuming role” | Wrong AWS trust `sub/aud` hoặc EKS association | IAM trust/association audit, Pod KSA |
| “403 on bucket/blob” | Federation PASS nhưng IAM resource DENY | Principal observed, role/resource policy and scope |
| “Works on one node only” | Node agent/node pool/metadata policy divergence | Node-level agent health, placement, policy |
| “Works locally not in Pod” | Local developer creds vs pod ADC | Check selected credential provider, remove static fallbacks |
| “Same role used by unrelated Pod” | Shared KSA/overbroad trust/Pod create RBAC | Audit Pod SA usage and namespace access |
| “SDK requests node role” | IMDS fallback/shared files/environment chain | SDK credentials diagnostics redacted, node IAM reachability |
| “After rotation still fails” | Old sessions/cache, webhook injection at Pod creation | Confirm Pod recreated/reconciled, token refresh, role binding |
| “Unexpected 401 after deploy” | Wrong audience or token issuer version | Exact platform token target, SDK supported audience |
| “Cloud audit has no KSA name” | Provider audit fields/tracing correlation incomplete | Correlate role session/timestamps/Pod UID via separate telemetry |

### 22.3. Không sửa sai bằng static key

Nếu SDK mất credentials sau một update, thêm access key dài hạn vào Kubernetes Secret có thể “làm app chạy” nhưng phá ranh giới identity, dễ che giấu lỗi IAM policy và gây rủi ro lâu dài. Chỉ dùng break-glass credential khi có quy trình được duyệt, scope/TTL rất nhỏ, audit và kế hoạch thu hồi; ưu tiên sửa federation/SDK/agent thật.

### 22.4. Tình huống STS thành công nhưng resource access thất bại

Đây thường là **đúng điều bảo mật cần làm** khi request ngoài scope. Phải có negative test cố ý ngoài scope để chứng minh IAM deny. Không tăng role thành owner/contributor/admin chỉ vì một test âm tính trả 403.

## 23. Thiết kế Kubernetes và IaC theo principle of least authority

### 23.1. Tách ba lớp cấu hình

| Lớp | Tài nguyên quản lý | Ai nên review? |
|---|---|---|
| Kubernetes | Namespace, KSA, Deployment/Pod, admission/RBAC | Platform + application owner |
| Identity federation | OIDC issuer, AWS IAM trust/association, Google IAM binding, Entra FIC | Cloud security/IAM + platform |
| Resource authorization | S3 policy, Google Cloud IAM bucket, Azure Blob RBAC | Cloud resource/data owner |

Một code review chỉ thấy Kubernetes Deployment không thể kết luận permissions cuối đã tối thiểu; một cloud IAM review không thấy image digest, Pod create RBAC hoặc host privileges. **Thiết kế review phải liên kết cả ba** với owner và immutable release/change records.

### 23.2. IaC có thể chứa identity trust nhưng không chứa token

Sử dụng Terraform/Pulumi/CloudFormation/Bicep/Helm/GitOps theo công cụ tổ chức để quản lý role/trust/binding, namespace/ServiceAccount và resource policy. Không check-in service account JSON private keys, access keys hay KSA JWT. Bảo vệ IaC state (có thể chứa sensitive values), reviewer permissions và CI identity.

### 23.3. Policy intent minh họa

~~~yaml
# PSEUDOCODE để security review, không phải schema Terraform/Kubernetes.
application: orders-exporter
environment: production
image:
  digestPinned: true
  signer: approved-release-workflow
workload:
  cluster: cluster-prod-a
  namespace: orders-prod
  serviceAccount: orders-exporter
  forbidden:
    - privileged
    - hostNetwork
    - hostPathRuntimeSockets
    - broadApiRbac
cloudFederation:
  issuer: exact-approved-issuer
  audience: provider-specific-audience
  subject: exact-ksa-principal
  cloudPrincipal: orders-reports-readonly
cloudPermissions:
  actions: [object.read]
  resources: [approved-report-prefix]
  denyOtherResources: true
controls:
  automaticCredentialRefresh: true
  doNotLogTokens: true
  restrictMetadataFallback: true
  requireAllowedAndDeniedTests: true
~~~

**Lưu ý:** Có các mục như `denyOtherResources` biểu thị intent; cloud IAM policy thực tế có allow/deny inheritance/conditions đặc thù. Mẫu này không thể apply trực tiếp; phải chuyển thành provider-specific IaC và thử effective access.

### 23.4. Quản trị change bảo mật

Những thay đổi nên được đánh dấu **security-sensitive**:

- Thêm/sửa trust issuer, audience hoặc subject wildcard.
- Thay KSA annotation, Pod `serviceAccountName` hoặc workload identity labels.
- Tạo EKS Pod Identity association/GSA impersonation/Entra federated credential.
- Tăng cloud IAM từ bucket-level sang project/account/subscription-level.
- Cấp quyền admin/role impersonation/STS credential broker.
- Thay node role/metadata access, Pod security profile, hostNetwork.
- Sửa admission policy cho phép workload không tin cậy dùng một KSA có quyền cloud cao.
- Chuyển từ digest-pinned image sang mutable tag, tắt signed-image verification.

Yêu cầu reviewer phù hợp, ghi before/after trust graph, owner, có test allowed/denied, kế hoạch rollback và cảnh báo policy drift.

### 23.5. Không dùng một principal chung cho cả CI và runtime

~~~text
CI release identity:
  can build, attest, sign, push approved image (scoped)
  cannot read production customer dataset

Runtime orders-exporter identity:
  can read specific reports objects
  cannot push images, edit IAM roles, sign releases

Platform deployment identity:
  can update approved workload manifests
  cannot exfiltrate broad cloud secrets
~~~

Tách nhiệm vụ giảm khả năng một credential leak chuyển thành full supply-chain compromise.

## 24. Bảo vệ runtime: token file, filesystem, node và debugging

### 24.1. Bảo vệ bên trong container

Chạy non-root, hạn chế Linux capabilities, `allowPrivilegeEscalation: false`, read-only rootfs với tmpfs/emptyDir chỉ ở path cần, seccomp/LSM phù hợp và tránh debug service không xác thực. Không mount workload projected token vào sidecar/ephemeral container ngoài nhu cầu.

Tuy nhiên một application process phải dùng cloud SDK **thường cần đọc được credential của chính nó**. Không có mount flag nào biến token thành bí mật trước process bị compromise; IAM permissions/TTL/audit là lớp quan trọng kế tiếp.

### 24.2. Node-level attack surface

Privileged DaemonSets, hostPath RW, runtime sockets, `hostNetwork` và cloud metadata endpoints có thể tạo đường tới kubelet/token files hoặc node role. Hạn chế node admin/root, OS/kernel/CRI patches, node pools theo trust domain và network/metadata protections.

### 24.3. Log hygiene

Không ghi:

- Full `Authorization: Bearer ...` headers.
- KSA JWT/truncated token có thể tái tạo.
- AWS temporary `SecretAccessKey`/`SessionToken`.
- Google/Azure OAuth access tokens, federation token files.
- Cloud SDK credential debug dumps chưa redacted.

Được phép lưu **hash/correlation ID không đủ tạo lại credential**, provider type, cloud principal/role ARN, action/resource, policy version, error category và time.

### 24.4. Debug phải dùng least privilege

`kubectl exec` vào Pod production hoặc tạo ephemeral debug container có thể cho người debug tiếp cận identity của workload. Chỉ cho người được ủy quyền, dùng break-glass audit, chọn namespace/Pod cần thiết và tránh lệnh `cat /var/run/secrets/.../token`. Có thể kiểm tra **file exists/type/permissions** mà không in contents.

### 24.5. Không nhầm metadata controls với disable identity

Một số cloud WIF deployments cần node-local metadata/agent để vận hành; chặn toàn bộ metadata IP có thể làm credential refresh fail. Thiết kế **network boundary chính xác** cho node identity vs workload identity, test trước rollout và giám sát cả negative/positive scenarios.

## 25. Audit, metrics và chứng cứ identity thực sự dùng

### 25.1. Nguồn audit

| Hệ thống | Loại evidence cần ghép |
|---|---|
| Kubernetes API | Pod/Deployment/Job `serviceAccountName`, KSA edits, RBAC, admission decisions |
| CI/CD/GitOps | Commit/approver, image digest, IaC trust binding changes |
| AWS | CloudTrail STS/role assumption/service events, IAM role trust changes, EKS association logs |
| Google Cloud | Cloud Audit Logs IAM/token/service account impersonation và resource access theo cấu hình logging |
| Azure | Entra sign-in/token exchange telemetry và Azure Activity/Resource Logs theo loại resource |
| Host/CNI/runtime | Node/Pod placement, imageID, metadata egress, runtime secret access anomalies |
| Cloud resource | S3/Cloud Storage/Blob access logs và authorization decisions theo trạng thái bật logging |

**Không hứa rằng mọi provider luôn ghi đầy đủ data-plane read requests ở default logging level.** Bucket/object data events và logs có thể cần bật riêng, chi phí/retention/latency khác nhau; phải thiết lập theo threat model.

### 25.2. Correlation keys

~~~text
timestamp:           <UTC-RFC3339>
cluster+namespace:   <cluster-ID / namespace>
pod+node:            <Pod UID / Node UID>
serviceAccount:      <KSA name>
image identity:      <index / manifest digest, observed imageID>
identity provider:   AWS IRSA | EKS Pod Identity | GKE WIF | AKS Entra WIF
issuer+subject:      <trusted policy references, no token>
cloud principal:     <role/identity ID>
cloud action:        <API action>
cloud resource:      <resource ID, classified>
decision:            ALLOW | DENY | UNKNOWN
request correlation: <request ID/session ID>
policy version:      <trust/IAM/admission revisions>
~~~

Cloud role session attribution có thể không trực tiếp chứa Pod UID hoặc image digest. Ghép từ Kubernetes + deployment + node logs và cloud request timestamp/session tags **khi provider hỗ trợ**; ghi `UNKNOWN` nếu không đủ evidence, không suy từ tên role.

### 25.3. Các cảnh báo hữu ích

- Cloud role/session được sử dụng từ môi trường/vùng/IP bất thường so với workload expected paths.
- Same production role được gọi từ namespace/cluster không phê duyệt.
- KSA annotation/federation binding/cloud IAM trust bị sửa ngoài change window.
- Node metadata role được sử dụng bởi application workload vốn phải dùng IRSA/WIF.
- STS token exchanges tăng đột ngột, fail/deny spikes hoặc expired-token loops.
- Cloud IAM policy cấp rộng hơn baseline, role impersonation chains không được duyệt.
- Pod mới với image không approved nhưng dùng cloud-connected KSA.
- Cloud resource API denial/allow trên object/bucket ngoài intended dataset.
- Federation credentials được dùng sau Pod deletion theo thời gian bất thường, cần xét session TTL.

### 25.4. SLI/SLO theo threat model

| Chỉ số | Cách đo |
|---|---|
| Workload identity coverage | Phần trăm cloud-connected Pods dùng short-lived provider identity thay static key |
| Correct principal rate | Phần trăm audited accesses có cloud principal đúng binding |
| Static key exposure count | Số runtime images/manifests có cloud static credential trái policy |
| Trust binding drift | Số thay đổi issuer/sub/aud/association không qua approval |
| Privileged KSA reuse | Số namespace/controller identities có quyền chạy dưới cloud-connected KSA |
| Stale credential rate | SDK using expired/mismatched/unknown provider credentials |
| Time to revoke trust | Incident decision → không thể exchange token mới theo mọi provider |
| Residual issued session exposure | Thời gian/rủi ro cloud sessions đã cấp còn hiệu lực |
| Denied-outside-scope tests | Tỷ lệ negative IAM tests được chặn đúng |
| Identity delivery availability | Token exchange/metadata agent success, latency, refresh failures |

Không ấn định con số SLO cho mọi tổ chức; cân nhắc provider quotas/availability, uptime requirement, data sensitivity và incident severity.

## 26. Runbook: token bị lộ, trust policy quá rộng hoặc Pod bị chiếm

### 26.1. Phân loại sự cố

| Loại sự cố | Điểm cần xử lý đầu |
|---|---|
| JWT projected token bị copy | Token audience/expiry, cloud exchange logs, affected KSA/Pod |
| Temporary cloud credentials bị lộ | IAM session impact, action/resource access, possible revocation |
| IAM trust `sub/aud` quá rộng | Sửa trust, audit roles đã được assume, ngăn actor tạo workloads mới |
| KSA annotation/Pod identity association bị thay | Kubernetes/IAM audit, change rollback, admission policy |
| Node IMDS role bị lạm dụng | Node access/metadata network, node IAM grants, host compromise |
| ServiceAccount bị tái sử dụng bởi Pod lạ | RBAC/admission, Pod/inventory isolation, cloud role mapping |
| Cloud resource permission quá rộng | Least-privilege resource policy, data exposure review |
| SDK fallback sang static/node key | Credential provider chain, secret rotation và token distribution |

### 26.2. Trình tự xử lý

1. **Xác nhận principal:** KSA, cluster/issuer, cloud identity, action/resource và token/session correlation theo logs.
2. **Giữ bằng chứng:** GitOps/IaC diff, admission/RBAC events, cloud STS/audit, Pod imageIDs, node metadata access, request IDs.
3. **Giảm phơi lộ:** Tạm chặn IAM action/resource nhạy cảm, dừng compromised Pods/rollout hoặc cô lập egress theo incident commander.
4. **Ngăn identity issuance mới:** Thu hồi/siết role trust/FIC/association, revoke attacker permission tạo Pod dưới KSA, khóa cloud IAM admin bị lộ.
5. **Xử lý sessions hiện tồn tại:** Theo provider support xem session revocation, credential expiry, resource-level explicit deny và residual access; không giả định xóa Pod lập tức revoke STS credentials.
6. **Đánh giá cloud activity:** Bucket reads/writes, objects downloaded, key/secret access, cross-account role assumption, audit data-event coverage.
7. **Xác minh supply-chain:** Image digest, CI provenance, source, release signature và bản deploy đang chạy.
8. **Khôi phục sạch:** Rebuild image khi cần, sửa vulnerability, tạo KSA/role binding nhỏ nhất, cập nhật IAM/resource policies.
9. **Triển khai canary:** Kiểm thử allowed action + denied cross-resource/subject + SDK credential source, rồi rollout.
10. **Hoàn tất:** No unauthorized identity use; issued sessions còn lại được quản lý, credentials/bindings cũ bị thu hồi, logs/alerts hoạt động.
11. **Postmortem:** Root cause, IAM/admission gaps, MTTR, owner, action items, expiration/review.

### 26.3. Đừng làm mất chứng cứ

Không xóa Pod logs/cloud audit hay cloud resource snapshots trước khi bảo toàn chứng cứ. Không dán JWT/key vào ticket để người khác “test lại”. Dùng restricted forensic store và masking/redaction.

### 26.4. Mẫu incident decision record

~~~text
incident_id:         <ticket>
incident_owner:      <role/team>
time_utc:            <RFC3339>
cluster+namespace:   <context>
workload:            <Pod UID / image digest>
KSA:                 <name>
cloud_binding:       <issuer, subject, role/managed identity ID>
cloud_access:        <actions + resource scope>
compromise_window:   <bounds/uncertainty>
known_sessions:      <audit references only>
containment:         <approve/deny/rollback actions>
pending_revalidation:<which resources/sessions?>
evidence:            <restricted links>
verification:        <allowed/denied tests and timestamps>
expiry/review:       <date/owner>
~~~

### 26.5. Khi nào không cần rotate signing key của OIDC issuer?

Nếu chỉ **một Pod** bị compromise và token bị đọc trộm, không có bằng chứng cluster issuer private key bị lộ, việc rotate toàn bộ Kubernetes ServiceAccount signing key có thể gây gián đoạn rất rộng và chưa giải quyết cloud IAM role quá quyền. Ưu tiên thu hồi trust/access cho affected workload, kiểm tra sessions, fix root cause; rotate issuer key khi có bằng chứng/risk assessment yêu cầu, theo plan của platform.

## 27. Ba tình huống cần quyết định khác nhau

### 27.1. Tình huống A — Pod bị chiếm, federation vẫn đúng

KSA `orders-exporter` được map đúng IAM role chỉ cho `GetObject` bucket reports. Attacker exploit RCE ở app, đọc projected token hoặc gọi SDK.

**Kết luận:** Federation **có thể đang hoạt động như thiết kế**, nhưng attacker sử dụng quyền của Pod. Cần vá/redeploy ứng dụng, giảm bucket/object scope và data exposure, tạm chặn role/tokens theo incident plan, kiểm tra cloud object read events. Không thể khẳng định “WIF bảo mật nên token không bị sử dụng trái phép”.

### 27.2. Tình huống B — Trust policy mở wildcard toàn namespace

IAM role trust chấp nhận `system:serviceaccount:demo:*` cho mọi KSA ở namespace `demo`. Một developer có quyền tạo Jobs trong namespace đã chạy Pod khác để lấy report data.

**Kết luận:** Đây là lỗi **authorization of identity source**, không phải lỗi ký JWT. Sửa cloud trust exact subject, hạn chế create Pods/Jobs và update KSA annotations, cô lập production KSA; audit assumed-role sessions và dữ liệu đã được truy cập.

### 27.3. Tình huống C — Workload identity chưa sẵn, SDK dùng node role

Pod production bị thiếu webhook label hoặc node agent chưa hoạt động. AWS SDK tìm credentials từ node instance metadata có policy `s3:*`, nên chức năng vẫn thành công.

**Kết luận:** Ứng dụng “chạy tốt” **không có nghĩa security PASS**. Node identity fallback làm mở blast radius. Giới hạn node instance role/metadata access, sửa injection/SDK, audit observed principal và thêm canary test yêu cầu exact role. Không giấu lỗi bằng cách thêm key tĩnh.

## 28. Bài thực hành và kiểm chứng (Lab A–O)

> **Quy định chung:** Labs dùng **principal/resource hư cấu, token payload giả hoặc sandbox cloud/Kubernetes đã được cấp phép**. Không tạo IAM roles, federated credentials, EKS associations hoặc service account bindings ở production. Không xuất hoặc paste JWT thật, AWS session token, Google/Azure access token, kubeconfig và secret keys. Các ví dụ YAML/JSON có placeholders không thể áp dụng nguyên văn. **Negative tests** là truy cập một tài nguyên test nằm ngoài allowlist, không phải quét tài nguyên/tài khoản khác hoặc thử privilege escalation ngoài quyền.

### Lab A — Phân loại authentication, federation và authorization

Cho 5 yêu cầu giả định:

| Case | JWT signature/issuer | Audience/subject | Cloud resource permission |
|---|---|---|---|
| A | Hợp lệ | Đúng | Có `object.read` |
| B | Hợp lệ | Audience sai | Có `object.read` |
| C | Issuer không được tin | Đúng tên KSA nhưng cluster khác | Có `object.read` |
| D | Hợp lệ | Đúng | Chỉ có `object.read`, yêu cầu `object.delete` |
| E | Hợp lệ | Đúng | Resource bucket ngoài scope |

**Nhiệm vụ:** Với từng case, xác định token exchange PASS/DENY và cloud API action PASS/DENY. Phân biệt lỗi ở issuer/trust, subject/audience và resource IAM.

**Đáp án:** A có thể PASS cả hai bước; B/C phải DENY tại trust/exchange; D/E exchange có thể PASS nhưng cloud authorization DENY. Signature PASS chưa chứng minh quyền đối với mọi action/resource.

### Lab B — Đọc claims của JWT *giả* mà không coi đó là verify

Payload minh họa:

~~~json
{
  "iss": "https://issuer.example.invalid/cluster-prod-a",
  "sub": "system:serviceaccount:orders-prod:orders-exporter",
  "aud": ["sts.amazonaws.com"],
  "exp": 1893456000
}
~~~

Cloud trust chỉ cho đúng issuer, audience và subject trên. Một JWT thứ hai có `sub=system:serviceaccount:orders-dev:orders-exporter`; JWT thứ ba có `aud=["https://kubernetes.default.svc"]`.

**Câu hỏi:**

1. JWT nào có claims đúng để *có thể* được xem xét?
2. Tại sao chỉ có JSON payload chưa chứng minh signature?
3. Có nên paste JWT thật vào một public online JWT decoder không?
4. Nếu `exp` ở tương lai nhưng signer key bị revoke, verifier nên làm gì?

**Đáp án:** Chỉ payload đầu match claims, nhưng cả ba chỉ là JSON chưa verify. Không đưa token thật lên dịch vụ ngoài, và verifier cần signature/trust root lẫn current trust policy; expiry chưa đủ bảo đảm quyền.

### Lab C — KSA của Pod và quyền tạo Pod

Manifest học tập:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: reports-reader
  namespace: demo
---
apiVersion: v1
kind: Pod
metadata:
  name: reports-reader-lab
  namespace: demo
spec:
  serviceAccountName: reports-reader
  containers:
    - name: app
      image: registry.example.invalid/team/report-reader@sha256:REPLACE_DIGEST
~~~

**Nhiệm vụ:**

1. KSA nào được chọn? ServiceAccount resource là user/role/cloud credential hay chỉ workload identity anchor?
2. Vì sao IAM federation vẫn chưa hoạt động khi chỉ áp hai resource trên?
3. Nếu actor có `create pods` trong `demo`, họ có thể tạo Pod khác dùng KSA `reports-reader` không khi không có admission ràng buộc?
4. Viết ba kiểm soát giảm KSA reuse.

**Đáp án:** Pod chọn KSA `demo/reports-reader`; cần cloud binding + provider injection/agent + IAM policy. Quyền create Pod thường tạo nguy cơ impersonation KSA nếu thiếu policy; hạn chế RBAC, admission cho SA/image, namespace isolation.

### Lab D — Review AWS IRSA trust policy và IAM permissions

Cho trust:

~~~json
{
  "Condition": {
    "StringEquals": {
      "oidc.eks.example-region.amazonaws.com/id/EXAMPLE:aud": "sts.amazonaws.com"
    },
    "StringLike": {
      "oidc.eks.example-region.amazonaws.com/id/EXAMPLE:sub": "system:serviceaccount:demo:*"
    }
  }
}
~~~

Đây chỉ là **fragment giả định**, không phải IAM role trust policy hoàn chỉnh.

**Nhiệm vụ:**

1. Nêu chính xác wildcard này cấp quyền trust cho subjects nào.
2. Viết lại theo exact subject `demo/reports-reader` (không cần gọi AWS API).
3. Phân biệt `sts:AssumeRoleWithWebIdentity` trong IRSA với `s3:GetObject` của resource policy.
4. Nếu SDK `GetCallerIdentity` trả về node IAM role, khi nào phải đánh dấu test FAIL?
5. IAM role đọc S3 nào nên giới hạn trên object ARN thay vì `*`?

**Đáp án:** Wildcard cho các KSAs thuộc namespace `demo` (nếu issuer/aud và role assumptions đúng), có nguy cơ KSA impersonation. Dùng `StringEquals` exact subject, role permissions tối thiểu trên `arn:aws:s3:::example-reports/approved/*`. Node fallback là failure nếu thiết kế yêu cầu IRSA principal.

### Lab E — Phân biệt EKS Pod Identity và IRSA qua control-plane evidence

Hai cấu hình:

~~~text
Mode X:
  KSA annotation eks.amazonaws.com/role-arn
  IAM role trust Principal Federated = cluster OIDC provider
  STS AssumeRoleWithWebIdentity

Mode Y:
  EKS Pod Identity association: cluster/namespace/SA -> role
  IAM role trust Service = pods.eks.amazonaws.com
  Node Pod Identity Agent and SDK container credentials
~~~

**Câu hỏi:**

1. Mode X/Y là công nghệ nào?
2. Với Y, chỉ thêm annotation giống X có tạo association không?
3. Ai được phép tạo associations; vì sao `iam:PassRole`/EKS IAM permissions quan trọng?
4. Nếu Y agent chưa chạy ở một node, app có tự chuyển sang IRSA không?
5. Vì sao phải kiểm tra SDK credential source trước khi sửa IAM?

**Đáp án:** X=IRSA, Y=EKS Pod Identity. Hai mô hình không thay thế nhau tự động; Pod Identity association phải được tạo/quản lý, agent và SDK path phải hoạt động. Bất kỳ fallback nào đều cần kiểm tra policy trước khi cho phép.

### Lab F — GKE Workload Identity Federation: direct hay impersonation?

Ứng dụng trong namespace `demo`, KSA `reports-reader`, GKE project `project-sandbox-a`. Có hai đề xuất:

~~~text
A. Grant roles/storage.objectViewer on sandbox bucket to federated principal
   principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/
   workloadIdentityPools/PROJECT_ID.svc.id.goog/subject/ns/demo/sa/reports-reader

B. Annotate KSA with GSA email; grant KSA impersonation on GSA;
   grant GSA roles/storage.objectViewer on bucket.
~~~

**Nhiệm vụ:**

1. Nhận diện direct WIF vs GSA impersonation.
2. Với B, vì sao annotation chưa đủ?
3. Nếu `PROJECT_NUMBER` bị thay nhầm bằng `PROJECT_ID`, nguy cơ/lỗi gì?
4. Khi nào không cần tạo GSA riêng nếu direct principal đã được resource IAM hỗ trợ?
5. Test negative bucket nằm ngoài scope bằng cách nào mà không truy xuất dữ liệu nhạy cảm?

**Đáp án:** A=direct federated principal, B=GSA impersonation với `roles/iam.workloadIdentityUser` và resource grant. Cần đúng project pool/namespace/KSA, IAM scopes; thử read một synthetic object trong bucket test được phép và một unauthorized sandbox bucket, quan sát 403.

### Lab G — Azure AKS Workload Identity: issuer/subject/audience

Một AKS service dùng:

~~~text
Federated identity credential:
 issuer   = exact AKS OIDC issuer
 subject  = system:serviceaccount:demo:reports-reader
 audience = api://AzureADTokenExchange

KSA annotation:
 azure.workload.identity/client-id = <managed-identity-client-id>

Pod template label:
 azure.workload.identity/use = "true"
~~~

**Nhiệm vụ:**

1. Nếu Pod thiếu label, token injection có thể thiếu như thế nào?
2. Nếu FIC subject lại là `system:serviceaccount:staging:reports-reader`, kết quả exchange dự kiến?
3. Vì sao có FIC PASS vẫn chưa có quyền Blob?
4. So sánh `Storage Blob Data Reader` với `Contributor` subscription-wide.
5. DefaultAzureCredential gặp env client secret từ deployment cũ; điều gì cần kiểm tra?

**Đáp án:** Label/webhook injection cần phù hợp mode, subject mismatch DENY; FIC là identity trust, Azure RBAC data role là authorization. Xóa static client secret theo quy trình và kiểm tra SDK thực sự chọn WorkloadIdentityCredential, không chọn identity khác ngoài thiết kế.

### Lab H — SDK credential chain: vì sao app vẫn thành công khi federation sai?

Một Pod EKS dùng KSA `orders-exporter` nhưng cloud audit thấy request được ký bằng **node instance profile**. Pod có:

~~~text
Expected:
  IAM role: orders-reports-readonly
Observed:
  IAM role: eks-worker-node-role
Result:
  S3 GetObject succeeded
~~~

**Nhiệm vụ:**

1. Kết quả chức năng thành công có phải security PASS không?
2. Liệt kê credential sources có thể gây fallback: env/static file/IMDS/SDK provider.
3. Nêu cách xác minh principal qua API/cloud audit mà không in secret.
4. Đề xuất node IAM least privilege và metadata restrictions.
5. Viết test CI/observability phát hiện principal mismatch.

**Đáp án:** Security FAIL vì observed principal không như trust design. Hạn chế node role và fallbacks, sửa IRSA injection/SDK, test đúng KSA→IAM role, yêu cầu cloud resource access DENY nếu principal không được phê duyệt. Không cho node admin role rộng để tránh outage.

### Lab I — Tách identity staging và production

Cho:

~~~text
Cluster dev:  namespace orders, KSA reports-reader
Cluster prod: namespace orders, KSA reports-reader
Cloud trust:  "all serviceaccount orders/reports-reader"
Bucket prod:  customer-data
~~~

**Câu hỏi:**

1. Subject string có thể trùng nhau giữa hai clusters không?
2. Những trường nào phải phân biệt cluster trust?
3. Nếu dev cluster có quyền tạo Pod tự do, hậu quả của wildcard issuer?
4. Đề xuất binding và IAM resources riêng cho dev/prod.
5. Khi namespace prod bị xóa/tạo lại cùng tên, điều gì cần review?

**Đáp án:** Subject có thể trùng, cần kiểm tra issuer/pool/account/tenant cùng exact KSA và environment IAM. Dev chỉ được sandbox role/datasets; Prod role không tin dev issuer. Namespace/KSA name recreation đòi deprovision/reapproval cloud binding.

### Lab J — IAM resource-level negative tests

Một workload có permission intent:

~~~text
Allowed: Object read on approved bucket /reports/public-approved/*
Denied: Object delete on same bucket
Denied: Any read on another team's restricted bucket
Denied: Cloud IAM role modification
~~~

**Nhiệm vụ:**

1. Thiết kế synthetic objects ở hai test resources, không đụng production datasets.
2. Lập bảng allowed test và ba denied tests, với exact actions.
3. Nếu read denied do bucket policy, vì sao không tăng lên project/account owner?
4. Với cloud KMS encryption, khi nào app còn cần key permissions?
5. Ghi evidence chính xác nào (principal ID, resource, action, status, request ID).

**Đáp án định hướng:** Chỉ `GetObject` đúng prefix PASS; delete, cross-bucket read, IAM mutation DENY. Điều chỉnh policy resource/identity theo nhu cầu; KMS permissions khi encryption model đòi hỏi, không grant wildcard vì lỗi generic.

### Lab K — Metadata endpoints và NetworkPolicy

Một cluster có default-deny egress, người vận hành đề xuất:

~~~text
Block all traffic to node metadata endpoints everywhere.
Allow 0.0.0.0/0:443 when SDK cannot obtain token.
~~~

**Nhiệm vụ:**

1. Vì sao cả hai giải pháp tuyệt đối trên có thể sai trên GKE WIF hoặc EKS Pod Identity?
2. Xác định path identity mode: cloud STS public/VPC endpoint hay node-local agent.
3. Thiết kế allowlist DNS/identity exchange/resource API đủ dùng.
4. Đặt negative test ngăn arbitrary external egress và node instance profile fallback.
5. Nếu CNI NetworkPolicy không kiểm soát host endpoint traffic, thêm lớp gì?

**Đáp án:** Identity metadata/agent endpoints có thể hợp lệ và cần thiết. Cho phép đúng endpoint/protocol theo docs CNI/provider, giới hạn cloud IAM, host/node metadata path riêng, kiểm tra actual flow logs. Không mở Internet egress rộng hoặc block metadata chung khi chưa biết provider mode.

### Lab L — Token refresh và Pod deletion

Timeline giả:

~~~text
10:00 KSA JWT issued, expires at 11:00.
10:05 Cloud STS temporary session issued, expires at 11:05.
10:30 Pod is deleted due to incident.
10:35 Attacker attempts to use copied temporary cloud credentials.
11:10 Another request with same credentials is attempted.
~~~

**Nhiệm vụ:**

1. Tại sao xóa Pod lúc 10:30 không tự chứng minh session bị revoke?
2. 10:35 có thể còn rủi ro gì tùy provider?
3. 11:10 theo giả định expiry, kết quả mong đợi là gì?
4. Những revocation/resource IAM controls nào cần xem để giảm window?
5. Nếu Pod vẫn chạy và SDK refresh thất bại, phát hiện bằng metrics nào?

**Đáp án:** Cloud STS session lifecycle tách khỏi KSA token/Pod; token/credentials tồn tại có thể vẫn sử dụng trong validity window trừ khi provider có revocation/deny controls áp dụng. Sau expiry phải bị từ chối; audit/alert cần giám sát refresh errors và unauthorized requests. Không tự khẳng định tất cả providers xử lý revoked sessions giống nhau.

### Lab M — Điều tra cloud audit không có Pod UID

Cloud audit log có:

~~~text
Cloud principal: orders-reports-readonly
Event:           object.get
Resource:        reports/approved/summary.json
Timestamp:       2026-10-02T09:20:00Z
Kubernetes API:  three Pods used KSA orders-exporter in that period
Image digests:   A (two Pods), B (one Pod)
~~~

**Nhiệm vụ:**

1. Có thể kết luận Pod image digest B đã gọi API không?
2. Cần những correlation sources nào (role session tags, Pod/Node network flow, request IDs, SDK traces đã redacted)?
3. Nếu chỉ có IAM role ARN và thời điểm, mức chắc chắn nên ghi là gì?
4. Làm thế nào để cải thiện attribution về sau mà không log token?
5. Lập bảng `CONFIRMED / LIKELY / UNKNOWN` cho các giả thuyết.

**Đáp án:** Không tự suy được chính xác Pod từ role vì nhiều Pods cùng principal. Tăng attribution qua release inventory, session tags khi hỗ trợ và audit correlation. Ghi `UNKNOWN` khi thiếu evidence, không bịa identity.

### Lab N — Tabletop: federation binding bị mở rộng ngoài ý định

Timeline giả định:

~~~text
08:00 IAM role trust vẫn chỉ tin KSA prod/reports-reader.
08:20 CI IaC change đổi subject condition thành prod:*.
08:30 API audit ghi Pod mới chạy dưới KSA khác cùng namespace.
08:40 Cloud audit phát hiện object reads bất thường.
09:00 SRE muốn xoá tất cả ServiceAccounts và IAM roles.
~~~

**Vai trò:** Incident commander, AppSec, Kubernetes platform, cloud IAM owner, resource data owner và CI/GitOps owner.

**Nhiệm vụ:**

1. Xác nhận trust policy version và ai approve change.
2. Phân loại token abuse vs image compromise vs IAM binding error.
3. Xác định affected KSAs/Pods/roles/resources và window.
4. Contain đúng trust subject, resource IAM và Pod creation paths; bảo toàn cloud logs.
5. Đánh giá temporary sessions đã cấp và residual window.
6. Triển khai version trust mới exact principal, negative tests cho các KSAs khác.
7. Xác minh không còn role cloud access từ Pod ngoài scope; viết postmortem.

**Đầu ra:** Timeline, IAM before/after diff, Kubernetes inventory, cloud action evidence, containment/rollback plan và test matrix. Không thay IAM thật khi làm tabletop.

### Lab O — Thiết kế end-to-end cho một ứng dụng đa cloud

Ứng dụng `inventory-reader` cần:

~~~text
Environment 1: EKS  -> read one approved S3 reports prefix.
Environment 2: GKE  -> read one approved Cloud Storage bucket.
Environment 3: AKS  -> read one Azure Blob container.
All three: do NOT mutate IAM, list unrelated secrets or use node identity.
~~~

**Yêu cầu thiết kế:**

1. Mỗi cluster dùng KSA/namespace, issuer/pool và cloud principal riêng.
2. Viết flow đúng loại federation cho từng cloud, phân biệt AWS IRSA/EKS Pod Identity nếu chọn.
3. Nêu trust condition và IAM resource-level permission.
4. Bổ sung image digest signing/provenance và Kubernetes admission KSA-use policy.
5. Hạn chế token/agent path, node IMDS fallback và network egress.
6. Đề xuất canary test 1 allowed + 3 denied, không dùng dữ liệu thật.
7. Thiết kế cloud audit correlation với Pod UID/imageID.
8. Đặt SLI credential refresh và trust drift.
9. Xây runbook nếu một KSA token/cloud role bị compromise.
10. Nêu rõ vì sao không dùng cùng một cloud admin identity cho cả ba môi trường.

**Đáp án định hướng:** Mỗi cloud có một trust binding đúng provider, một least-privilege principal theo workload, credential provider được xác minh, resource IAM ngoài scope phải DENY. Cloud policy và Kubernetes RBAC/admission được review riêng; không chứa static keys trong image hoặc YAML. Có audit và revocation plan cho tokens/sessions đã phát.

## 29. Những ngộ nhận phổ biến về workload identity

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Không có access key dài hạn tức là cloud access không thể bị lạm dụng.” | Compromised process vẫn dùng projected token/temporary credentials trong TTL. |
| “KSA là AWS IAM role.” | KSA là Kubernetes identity anchor; cloud role cần federation trust/association. |
| “Tạo KSA tự cấp quyền truy cập S3.” | Cần IAM trust/permissions + provider injection/agent + SDK. |
| “KSA annotation là một IAM permissions policy.” | Annotation là mapping hint/identity selection, không thay cloud IAM authorization. |
| “Một JWT có `sub` đúng là hợp lệ.” | Phải kiểm tra signature, issuer, audience, time, trust binding. |
| “Giải mã JWT chứng minh nó do kubelet ký.” | Decode là đọc payload, không phải cryptographic verification. |
| “JWT có issuer HTTPS nào cũng đáng tin.” | Issuer phải được cấu hình exact, JWKS/signature trust và policy được kiểm tra. |
| “Một audience bất kỳ có thể dùng trao token sang cloud.” | Cloud STS/token exchange cần exact provider audience. |
| “`exp` còn hạn chứng minh token chưa bị compromise.” | Token có thể bị copy và lạm dụng trong thời gian hợp lệ. |
| “Xóa Pod sẽ làm mọi cloud STS session bị vô hiệu lập tức.” | Sessions đã cấp có lifecycle riêng, cần revocation/deny/TTL theo provider. |
| “KSA name là global unique identity của workload.” | Cùng namespace/name có thể tồn tại ở clusters khác, phải xét issuer/pool/trust domain. |
| “Chỉ owner có quyền sửa KSA mới có thể dùng cloud role của nó.” | Actor có quyền create Pods với KSA đó cũng có thể impersonate nếu không có admission constraints. |
| “Node metadata role và Pod workload role luôn giống nhau.” | Chúng phải được phân biệt; node credentials là rủi ro fallback. |
| “SDK hoạt động thì chắc dùng intended workload identity.” | SDK có thể dùng environment key, shared config hoặc IMDS fallback. |
| “STS `AssumeRoleWithWebIdentity` và `AssumeRole` là cùng một EKS flow.” | IRSA và EKS Pod Identity có trust/exchange paths khác nhau. |
| “KSA IRSA annotation tạo EKS Pod Identity association.” | Association do EKS control plane quản lý, không tự phát sinh từ annotation IRSA. |
| “EKS Pod Identity role trust phải dùng OIDC `Federated` principal như IRSA.” | Nó thường tin `pods.eks.amazonaws.com` service principal và có association. |
| “EKS Pod Identity không có node agent.” | Hỗ trợ mode thường cần node Pod Identity Agent/credential path. |
| “AWS node role rộng giúp mọi Pod ổn định nên an toàn.” | Node role rộng có thể bị dùng sai hoặc fallback khi Pod credentials lỗi. |
| “Chỉ `s3:GetObject` là luôn đủ cho mọi chức năng S3.” | ListBucket/KMS/resource policies có requirements riêng theo thao tác. |
| “Cloud IAM `ReadOnly` không gây rủi ro dữ liệu.” | Đọc toàn bộ bucket sensitive vẫn có thể gây exfiltration. |
| “WIF for GKE bắt buộc mọi KSA phải impersonate GSA.” | Có direct federated principal access cho những resources hỗ trợ. |
| “KSA annotation GSA tự cấp `roles/iam.workloadIdentityUser`.” | IAM impersonation grant phải được cấu hình riêng. |
| “GKE project ID và project number có thể hoán đổi trong principal URI.” | URI/pool format phải dùng đúng các trường theo tài liệu. |
| “Google JSON service account key cần nằm trong Pod để gọi GCS.” | GKE WIF/ADC có thể loại bỏ private key dài hạn. |
| “GKE metadata endpoint giống node EC2 IMDS về security semantics.” | GKE WIF delivery cần metadata server của provider, không copy AWS IMDS rules. |
| “AKS Workload Identity chỉ cần Pod label.” | Cần OIDC issuer, Entra FIC, KSA annotation/client ID và RBAC/data access. |
| “AKS FIC audience có thể là `sts.amazonaws.com`.” | Azure token exchange có audience riêng, thường `api://AzureADTokenExchange`. |
| “Azure federated credential tạo storage permissions.” | Federated credential xác lập trust; Azure RBAC/DataActions cấp resource access. |
| “Azure subscription Contributor là permission tối thiểu để đọc Blob.” | Dùng data role và resource scope phù hợp; Contributor rộng và không đồng nhất Blob Data Reader. |
| “DefaultAzureCredential luôn chọn AKS WorkloadIdentityCredential.” | Credential chain có precedence/version khác; cần xác minh source và unexpected env. |
| “Một environment variable `AZURE_CLIENT_ID` là proof of identity.” | Chỉ là hint/client identifier, Entra token exchange + trust và RBAC mới xác thực. |
| “ECS execution role giống task role của ứng dụng.” | Execution role dành agent/task infrastructure; task role dành application API access. |
| “Cloud Run service identity cũng dùng KSA Pod labels.” | Cloud Run service identity là mô hình managed service khác Kubernetes KSA. |
| “Tất cả container trên VM có task identity riêng.” | Có thể dùng chung instance profile nếu không có provider/task identity mapping. |
| “SPIFFE ID tự động trở thành AWS/GCP/Azure IAM principal.” | Cần provider-supported federation/credential broker hoặc integration rõ ràng. |
| “mTLS service identity thay cloud IAM permission.” | mTLS xác thực peer; cloud resource IAM quyết định actions/resources. |
| “Image được ký hợp lệ chắc không thể dùng role sai.” | Image trust và runtime KSA/cloud binding là hai lớp độc lập. |
| “Namespace riêng tự ngăn việc người khác sử dụng KSA.” | Cần Kubernetes RBAC, admission, control of workload creation và trust mapping. |
| “Gán IAM role chung cho dev/staging/prod dễ kiểm soát hơn.” | Mở cross-environment blast radius, attribution kém. |
| “Cloud IAM logging mặc định bao phủ tất cả object reads.” | Data-plane logs có thể phải bật riêng tùy provider/resource. |
| “Một role ARN trong cloud audit đủ suy ra Pod UID.” | Nhiều Pods có thể dùng chung role, cần correlation evidence khác. |
| “Mọi network default-deny có thể chặn metadata IP an toàn.” | Một số platform dùng metadata/agent để cấp workload credentials hợp lệ. |
| “Nếu token exchange fail, mở Internet `0.0.0.0/0:443` là cách sửa.” | Xác định chính xác DNS/STS/agent path và allowlist phù hợp. |
| “Để debug nên `cat` KSA token rồi paste lên website JWT.” | Token là bearer secret; dùng redacted metadata và nguồn tin cậy. |
| “Credential refresh tự động nghĩa không phải kiểm thử expiry.” | SDK/cache/clock/agent có thể lỗi; cần kiểm tra và monitoring. |
| “Một IAM wildcard trust cho `demo:*` chỉ làm app ổn định hơn.” | Nó tăng số KSAs có thể assume role, có nguy cơ cross-workload impersonation. |
| “Thu hồi FIC/role trust sửa luôn root cause application RCE.” | Cần vá/redeploy image, bảo vệ runtime và đánh giá data exposure. |
| “Một Pod không có ServiceAccount token auto-mount luôn không có cloud identity.” | Provider webhook/agent có thể inject projected token/credential path riêng. |
| “Bật `automountServiceAccountToken: false` luôn tương thích mọi provider.” | Phải kiểm tra provider-specific token projection/injection và actual SDK behavior. |
| “Một credential broker chỉ cần kiểm tra `X-Workload-Name` header.” | Header do client khai không đáng tin; phải xác thực token/peer identity. |
| “Chỉ cloud IAM review là đủ.” | Cần cả KSA/Pod create RBAC, admission, node/metadata và signed image release gate. |

## 30. Checklist triển khai và nghiệm thu workload identity

### 30.1. Danh tính Kubernetes và trust policy

- [ ] Mỗi workload/cloud environment có owner, namespace và KSA rõ, không dùng KSA mặc định có quyền cao.
- [ ] Cluster issuer/workload identity pool đã được inventory và có owner.
- [ ] Role trust/FIC/association gắn đúng cluster, namespace, KSA; không dùng wildcard ngoài nhu cầu.
- [ ] Đã kiểm tra exact issuer, audience, subject theo provider mode.
- [ ] Cloud trust roots/JWKS/signatures/time validation được provider hỗ trợ và quản lý.
- [ ] Quyền tạo Pod/Deployment/Job trong namespace có privileged KSA bị hạn chế.
- [ ] Người được sửa KSA annotations/identity mappings và cloud trust bindings được quản lý.
- [ ] Namespace/ServiceAccount deletion/recreation có quy trình revoke/reapproval cloud bindings.
- [ ] Production và nonproduction dùng cloud principals/resource scopes riêng.
- [ ] Không tin KSA name thuần túy là cluster-unique identity.
- [ ] KSA token lifetime/rotation/audience được kiểm tra theo provider/kubelet version.
- [ ] Không dùng long-lived Kubernetes ServiceAccount token Secret thay short-lived federation mà không có lý do được duyệt.

### 30.2. Cloud IAM và resource permissions

- [ ] Cloud principal/role/service identity chỉ có actions/resources cần theo business case.
- [ ] AWS IAM role trust và permission policy được review **riêng**, bucket/KMS resource policy cũng đã xem.
- [ ] Với IRSA, IAM OIDC provider, `sub/aud` exact, KSA role annotation và AWS SDK đúng.
- [ ] Với EKS Pod Identity, association/agent/trust `pods.eks.amazonaws.com`/SDK đúng.
- [ ] Với GKE WIF, principal URI chính xác, direct IAM hoặc GSA impersonation binding đúng.
- [ ] Với AKS, OIDC issuer, Entra FIC, KSA annotation, Pod label/webhook và RBAC data role đúng.
- [ ] Với ECS/Cloud Run/Container Apps, identity theo task/service/revision được dùng thay node/shared key nếu hỗ trợ.
- [ ] Object storage grant giới hạn bucket/container/prefix và data classification.
- [ ] Cross-account/project/tenant role assumption được kiểm soát ở cả hai phía.
- [ ] Không grant owner/editor/contributor/cluster-admin chỉ vì troubleshooting failed auth.
- [ ] Role/permissions được đánh giá hiệu lực, kể cả inherited allows/denies/conditions.
- [ ] Các cloud identities/bindings orphan được deprovision và review định kỳ.

### 30.3. Secrets, token và SDK

- [ ] Không bake cloud static keys/JSON private keys trong Dockerfile/ARG/ENV/image layers.
- [ ] Không mount host `~/.aws`/`~/.config/gcloud`/`~/.azure` vào production Pods.
- [ ] Cloud SDK/library hỗ trợ credential provider/federation mode thực tế và auto-refresh.
- [ ] Pod chỉ nhận projected token file/agent path cần dùng, không log nội dung.
- [ ] Đã xác minh principal thực tế không phải node/instance credentials bất ngờ.
- [ ] Không có fallback sang static env/shared files/node role với privileges rộng.
- [ ] Node IMDS/metadata access được phân tách theo platform và CNI design.
- [ ] Clock sync, token expiry/refresh và identity endpoint error handling được kiểm thử.
- [ ] App không cache JWT/access token vô hạn và không xuất credentials trong error dumps.
- [ ] Người có `pods/exec` hoặc ephemeral debug access đến cloud-connected workloads được hạn chế.
- [ ] HostPath/privileged/hostNetwork/daemon sockets được review để bảo vệ node identity boundary.

### 30.4. IaC, supply chain và mạng

- [ ] IaC quản lý IAM trust/bindings/resource policies, có code review/security approvals.
- [ ] IaC state và cloud IAM CI credentials được bảo vệ.
- [ ] Runtime identity khác CI build/push/signing identity.
- [ ] Image pin theo digest và verify signature/provenance/SBOM/vulnerability triage.
- [ ] Admission bảo vệ image/KSA assignment, RBAC và risky runtime flags.
- [ ] NetworkPolicy/egress cho đúng provider STS/agent/metadata/target API.
- [ ] Node-local metadata flow vẫn hoạt động cho workload được duyệt; node IAM fallback không được phép.
- [ ] TLS verification/proxy/CA trust không bị vô hiệu để sửa token exchange errors.
- [ ] Resource IAM ngoài scope vẫn DENY dù network path tới cloud hoạt động.
- [ ] Cloud audit và Kubernetes events có correlation keys đủ phục vụ incident response.

### 30.5. Bằng chứng allowed/denied

- [ ] **Positive test:** Pod với KSA đúng nhận cloud identity đã duyệt.
- [ ] **Positive test:** Tài nguyên test cụ thể và action đã duyệt trả ALLOW.
- [ ] **Negative test:** KSA khác cùng namespace bị từ chối role/federation nếu không allow.
- [ ] **Negative test:** Namespace/cluster issuer không được tin bị từ chối.
- [ ] **Negative test:** Audience sai hoặc expired token không được exchange.
- [ ] **Negative test:** Cloud resource/action ngoài scope trả DENY.
- [ ] **Negative test:** Pod không có image/approval đáng tin không được dùng KSA privileged.
- [ ] **Negative test:** SDK không fallback sang node/admin identity khi federation unavailable.
- [ ] **Audit test:** Observed cloud principal, role and request ID khớp inventory.
- [ ] **Refresh test:** Credentials ngắn hạn được refresh đúng và không in token vào logs.
- [ ] **Policy drift test:** Mọi thay IAM trust/association/FIC có approval, detection và owner.
- [ ] Tests chạy sandbox dùng synthetic resources, không truy cập dữ liệu khách hàng.

### 30.6. Ứng phó và duy trì

- [ ] Có runbook khi Pod RCE hoặc JWT/cloud session bị lộ.
- [ ] Biết cách chặn **new identity exchanges** mà không giả định revoke mọi issued session ngay lập tức.
- [ ] Có kế hoạch thu hồi KSA/association/cloud binding và xử lý already-issued credentials.
- [ ] Có khả năng xác định affected Pod UID, image digest, node và cloud actions trong time window.
- [ ] Logs audit data-plane được bật ở resources cần thiết với quyền/retention/chi phí phù hợp.
- [ ] Các cảnh báo principal mismatch, IAM trust wildcard, orphan association và node fallback hoạt động.
- [ ] Có owner để đánh giá dữ liệu đã bị đọc/ghi khi token bị lạm dụng.
- [ ] Sau remediation có positive/negative tests và verified rollout theo digest.
- [ ] Có SLA/SLI theo threat model cho credential refresh, trust policy rollout và revocation.
- [ ] Mọi break-glass exception có scope, owner, expiry và postmortem.

## 31. Tổng kết

**Workload identity cho phép container truy cập cloud API theo danh tính được cấp động thay cho static cloud keys, nhưng phải kiểm soát cả Kubernetes source, trust exchange, IAM permissions và runtime thực.**

1. **KSA là danh tính nguồn, không phải cloud permission:** Pod chọn KSA; cloud provider phải có trust binding/association và IAM policy.
2. **OIDC federation phải xác minh đúng:** Signature, issuer, audience, subject, validity và trust policy không được wildcard quá rộng.
3. **AWS EKS có hai cơ chế cần phân biệt:** IRSA dùng OIDC JWT/`AssumeRoleWithWebIdentity`; EKS Pod Identity dùng association/agent và role trust dành cho EKS Pod Identity.
4. **GKE WIF có direct IAM và impersonation options:** GKE metadata server/ADC trao identity; không cần JSON private key trong image.
5. **AKS dùng Microsoft Entra federation:** OIDC issuer/FIC, KSA annotation, Pod label/webhook, Azure SDK và RBAC data role là những mắt xích riêng.
6. **Credentials là ngắn hạn, không vô hại:** Compromised Pod vẫn gọi cloud theo quyền hiện có; xóa Pod không tự làm các cloud sessions đã cấp biến mất ngay.
7. **IAM least privilege và namespace protection là trọng tâm:** Ai được tạo Pod dưới cloud-connected KSA có thể đáng lo gần bằng ai được sửa cloud trust policy.
8. **Xác minh principal thực:** SDK có thể dùng node IMDS/env keys; kiểm tra cloud audit và negative access tests, không chỉ đo app success.
9. **Supply chain và service identity là các lớp khác:** Image signed/provenance, SPIFFE/mTLS và workload federation bổ trợ, không thay nhau.
10. **Vận hành cần chứng cứ:** Quản trị tokens, network/metadata paths, trust changes, audit correlation và runbook revocation/containment có hiệu lực.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi không dừng ở *“Pod có dùng Workload Identity chưa?”* mà phải là: **“Cloud thực sự nhận diện Pod theo issuer/subject nào, SDK lấy credentials ở đâu, identity được phép làm gì trên chính xác resource nào, và một Pod hoặc namespace khác có thể mạo danh quyền đó hay không?”**

## Tài liệu tham khảo chính thức

1. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity trong Kubernetes và API token concepts.
2. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `serviceAccountName` và projected ServiceAccount tokens.
3. [Kubernetes — Service Account Token Volume Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#serviceaccount-token-volume-projection): audience, token expiry và token file projection.
4. [Kubernetes — Service Account Administration](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): TokenRequest, token audiences và authentication.
5. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): verbs, namespace/workload grants.
6. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): host/privilege restrictions.
7. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress security model.
8. [AWS EKS — IAM Roles for Service Accounts (IRSA)](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html): OIDC trust, IAM roles và annotated KSAs.
9. [AWS EKS — Assign IAM roles to Kubernetes service accounts](https://docs.aws.amazon.com/eks/latest/userguide/associate-service-account-role.html): IRSA setup/validation.
10. [AWS EKS — EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html): Pod Identity associations, agents và temporary credentials.
11. [AWS EKS — Create a Pod Identity association](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-association.html): association management và permissions.
12. [AWS IAM — Roles for federated identities](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-idp.html): trust relationships và federation principles.
13. [AWS ECS — Task IAM roles](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-iam-roles.html): task roles vs instance/execution roles.
14. [Google Cloud — Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/concepts/workload-identity): pool, metadata server, direct principal và impersonation models.
15. [Google Cloud — Configure Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/how-to/workload-identity): KSA binding, IAM policies và verification.
16. [Google Cloud — Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation): cloud trust/external identity federation.
17. [Google Cloud — Application Default Credentials](https://cloud.google.com/docs/authentication/application-default-credentials): SDK discovery/credential sources.
18. [Google Cloud Run — Service Identity](https://cloud.google.com/run/docs/securing/service-identity): runtime service accounts và IAM grants.
19. [Microsoft Learn — AKS Workload Identity](https://learn.microsoft.com/en-us/azure/aks/workload-identity-overview): AKS OIDC issuer, federated identity và webhook behavior.
20. [Microsoft Learn — Deploy AKS with Workload Identity](https://learn.microsoft.com/en-us/azure/aks/workload-identity-deploy-cluster): cluster prerequisites.
21. [Microsoft Learn — Use Workload Identity](https://learn.microsoft.com/en-us/azure/aks/workload-identity-use): KSA annotation, Pod label, token exchange.
22. [Microsoft Learn — Workload Identity Federation](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation): Entra federated identity credentials and exact issuer/audience/subject.
23. [Microsoft Learn — Azure Identity credential chains](https://learn.microsoft.com/en-us/dotnet/azure/sdk/authentication/credential-chains): DefaultAzureCredential behavior và credential selection.
24. [Microsoft Learn — Azure Container Apps managed identity](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity): managed identity cho non-Kubernetes service workloads.
25. [SPIFFE — Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): workload identity, trust domains và SVID.
26. [SPIRE Documentation](https://spiffe.io/docs/latest/spire-about/): node/workload attestation và SVID delivery.
27. [Sigstore Documentation](https://docs.sigstore.dev/): signed images, keyless signing và artifact provenance.
28. [SLSA](https://slsa.dev/): build integrity và provenance của workload images.
29. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container runtime, secret management và cloud access risks.

> **Lưu ý áp dụng:** Tên IAM APIs, OIDC audiences, token injection paths, managed identity modes, SDK credential chains, metadata endpoints và provider support có thể thay đổi theo AWS EKS/GKE/AKS/SDK/CI version. Các account/project/tenant IDs, ARN/URIs, JWT claims, role/policy fragments và image digests trong bài chỉ là ví dụ; **không triển khai nguyên văn**. Khi thực hành, dùng resources thử nghiệm đã được cấp quyền, ghi bản đồ trust và role scopes, làm positive/negative tests không truy xuất dữ liệu thật, kiểm chứng cloud principal từ audit và bảo vệ mọi credential. **Không in JWT/access token, cấp role admin, tắt metadata protections hoặc thêm static cloud secrets chỉ để vượt qua lỗi federation.**
