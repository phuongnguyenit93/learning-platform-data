# Workload identity và liên kết danh tính với dịch vụ cloud

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát, khắc phục sự cố workload theo **trạng thái mong muốn** và **vận hành an toàn**.

Ở chương **Danh tính và xác thực**, bài này trả lời câu hỏi: **Làm sao một ứng dụng chạy trong Kubernetes gọi dịch vụ cloud mà không phải nhúng access key dài hạn vào image, ConfigMap hoặc Secret?** Cách tiếp cận hiện đại là liên kết **danh tính workload của Pod** với **danh tính được nhà cung cấp cloud tin cậy**, lấy credentials ngắn hạn theo nguyên tắc **least privilege** và dùng SDK của cloud để tự động quản lý vòng đời credentials.

Sau bài học, bạn có thể:

1. Phân biệt **định danh Pod/workload**, **Kubernetes ServiceAccount**, **RBAC trong cluster** và **cloud IAM principal/role**.
2. Giải thích cơ chế **federated identity** dựa trên OIDC/token exchange: `issuer`, `subject`, `audience`, chữ ký, thời hạn và trust policy.
3. Hiểu vì sao token ServiceAccount cấp cho Kubernetes API **không tự trở thành** quyền truy cập cloud và tại sao không dùng access key lâu dài trong Pod.
4. So sánh ở mức kiến trúc các hướng tích hợp phổ biến: **GKE Workload Identity Federation for GKE**, **Amazon EKS IAM Roles for Service Accounts (IRSA)**, **Amazon EKS Pod Identity** và **Azure AKS Microsoft Entra Workload ID**.
5. Thiết kế ranh giới **một workload → một ServiceAccount → một tập quyền cloud tối thiểu**, có giới hạn namespace, issuer, subject và audience.
6. Xử lý lỗi không lấy được token, federation trust không khớp, IAM deny, identity fallback, clock skew, SDK không hỗ trợ hoặc NetworkPolicy/DNS chặn endpoint cloud.
7. Thực hành trong cluster lab: tạo ServiceAccount riêng, Pod yêu cầu token projection có audience thử nghiệm, **xác minh token đã được mount mà không in/chép token**, và kiểm tra RBAC/metadata trong phạm vi được phép.
8. Lập checklist triển khai bằng GitOps và quy trình rotate/revoke/migrate danh tính an toàn cho ứng dụng production.

> **Cảnh báo:** Workload identity không có một bộ annotation/flag giống nhau cho mọi cluster. Tên OIDC issuer, trust conditions, IAM role, principal, namespace, token audience và cơ chế inject credentials **phụ thuộc nền tảng và phiên bản**. Các ví dụ cloud ở đây dùng placeholders để phân tích, **không phải manifest apply ngay**. Không tự tạo trust rộng, cấp quyền cloud admin, in JWT/token lên terminal, đưa credentials vào Git hoặc tự bật metadata access trên production.

## 1. Vấn đề cũ: Pod chứa một cloud access key lâu hạn

Giả sử một worker ở Kubernetes tải ảnh lên object storage và ghi log lên monitoring service của cloud. Một cách thiết kế thiếu an toàn:

```yaml
# VÍ DỤ PHẢN DIỆN: KHÔNG SỬ DỤNG.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: upload-worker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: upload-worker
  template:
    metadata:
      labels:
        app: upload-worker
    spec:
      containers:
        - name: worker
          image: example.invalid/worker:demo
          env:
            - name: CLOUD_ACCESS_KEY
              value: "PLACEHOLDER-NEVER-EMBED-REAL-KEY"
```

Đây chỉ là minh họa **anti-pattern**, không chứa access key thật, không đủ để chạy ứng dụng. Nếu người phát triển nhúng khóa dài hạn vào image/YAML:

- Lộ source code, image layer, manifest, CI log hoặc debug dump có thể lộ khóa.
- Khi Pod bị chiếm quyền, khóa có thể tiếp tục dùng **sau khi Pod bị xóa**.
- Một khóa được tái sử dụng giữa nhiều workloads khiến khó truy vết principal thật và thu hồi riêng.
- Quy trình xoay khóa có thể đòi deploy lại nhiều ứng dụng.
- RBAC Kubernetes không tự giới hạn những hành động mà khóa cloud được phép làm.
- Nếu khóa có quyền rộng, blast radius mở rộng từ một Pod sang nhiều dữ liệu hoặc dịch vụ cloud.

Một `Secret` trong Kubernetes **tốt hơn hardcode plaintext**, nhưng không tự giải quyết bản chất **credential dài hạn**: base64 không phải encryption, Secret có thể được xem bởi người có quyền phù hợp và ứng dụng bị xâm nhập vẫn đọc được credentials trong runtime.

### 1.1. Workload identity thay đổi điều gì?

Ý tưởng tổng quát:

```text
Pod thuộc workload đã xác định
    ↓ mang Kubernetes ServiceAccount riêng
    ↓ nhận token ngắn hạn có claims ràng buộc
Hệ thống định danh / cloud token exchange
    ↓ kiểm chứng issuer, chữ ký, audience, subject, trust
    ↓ cấp credentials cloud ngắn hạn với quyền giới hạn
Cloud SDK
    ↓ gọi đúng API/resource được IAM cho phép
```

Ứng dụng không cần giữ **cloud access key tĩnh** trong image/manifest. Token và cloud credentials vẫn là **bí mật runtime có thể bị đánh cắp**; lợi ích là vòng đời ngắn, ràng buộc danh tính và chính sách cloud có thể kiểm soát/thu hồi.

### 1.2. Đừng lẫn “danh tính” với “quyền”

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai đang gửi yêu cầu? | Token được issuer tin cậy ký cho ServiceAccount cụ thể |
| **Identity/principal** | Chủ thể được xác định là gì? | `system:serviceaccount:orders:exporter` |
| **Authorization** | Chủ thể này được làm gì? | Chỉ `PutObject` vào prefix backup được phép |
| **Trust policy/federation** | Cloud chấp nhận token từ issuer/subject/audience nào? | Chỉ token của KSA `orders/exporter`, đúng issuer |
| **Cloud IAM policy** | Credentials được cấp có quyền tới cloud resource nào? | Đọc một Secret version, ghi một bucket/prefix |
| **Kubernetes RBAC** | ServiceAccount được gọi Kubernetes API nào? | `get` một ConfigMap trong namespace |

Một Pod được xác thực **không có nghĩa được phép** xóa toàn bộ bucket. Một ServiceAccount có RBAC đọc ConfigMap **không tự có** quyền đọc Cloud Storage/S3. Ngược lại, một workload có quyền cloud mạnh **không nhất thiết** có quyền `list pods` trên Kubernetes API.

## 2. Bốn tầng cần tách bạch

### 2.1. Kubernetes ServiceAccount (KSA)

`ServiceAccount` là danh tính **namespaced** mà Pod dùng khi làm việc với Kubernetes control plane và cũng có thể dùng làm nguồn identity cho federation.

Ví dụ:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: export-worker
  namespace: orders
```

Một Pod tham chiếu:

```yaml
spec:
  serviceAccountName: export-worker
```

KSA có danh tính ổn định theo namespace/name trong phạm vi cluster:

```text
system:serviceaccount:orders:export-worker
```

Đây là **subject thông dụng** trong ServiceAccount token của Kubernetes. Namespace/name cần được giữ đúng khi viết federated trust. Không mặc định ServiceAccount cùng tên ở hai namespace có cùng danh tính:

```text
system:serviceaccount:orders:export-worker
system:serviceaccount:payments:export-worker
```

Hai subject trên **khác nhau**.

### 2.2. Kubernetes RBAC

`Role`, `ClusterRole`, `RoleBinding` và `ClusterRoleBinding` xác định quyền trên **Kubernetes API**, ví dụ:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-status-config
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["export-status"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: export-worker-status
  namespace: orders
subjects:
  - kind: ServiceAccount
    name: export-worker
    namespace: orders
roleRef:
  kind: Role
  name: read-status-config
  apiGroup: rbac.authorization.k8s.io
```

**Chỉ minh họa**: ServiceAccount/namespace/ConfigMap liên quan chưa chắc tồn tại. Role này cho phép một action rất cụ thể qua Kubernetes API; nó không cấp quyền cloud. Một ứng dụng chỉ gọi dịch vụ cloud có thể **không cần** bất kỳ RoleBinding truy cập Kubernetes API nào.

### 2.3. Cloud identity/IAM

Cloud principal có thể là IAM role, cloud service account, managed identity hoặc một principal liên kết khác. Cloud IAM chính sách quyết định những API/resource thực tế được phép truy cập.

Ví dụ yêu cầu nghiệp vụ:

```text
Workload: orders/export-worker
Cloud task: chỉ ghi report vào một vùng object storage được duyệt
Allowed: write object với prefix orders-export/
Denied: read/write bucket khác, delete bucket, IAM admin, tạo key
```

Tên permission chính xác phụ thuộc provider. Không cấp `*` hoặc quyền owner/admin chỉ để “test cho chạy”. Nếu application gặp 403, phân tích chính sách hiện có trước khi tăng privilege.

### 2.4. Federation trust

Cloud phải có cơ chế **tin cậy một loại bằng chứng** rằng Pod thuộc workload nào. Với OIDC federation, bên nhận token kiểm tra:

- Token được **issuer** nào phát hành.
- Chữ ký có xác minh theo keyset hợp lệ của issuer không.
- Token còn hạn sử dụng không.
- `aud` có đúng audience/token-exchange endpoint kỳ vọng không.
- `sub` có đúng ServiceAccount namespace/name được phép không.
- Có các điều kiện bổ sung như cluster, account, tenant, project, service account annotations/labels hoặc association không.

**Federation trust và cloud IAM policy là hai lớp khác nhau**: trust quyết định **ai có thể nhận danh tính cloud**; IAM quyết định **nhận được rồi được làm gì**. Cả hai cần giới hạn.

## 3. OIDC và ServiceAccount token: issuer, subject, audience, expiration

Ở dạng OIDC/JWT token, các claims quan trọng thường gồm:

| Claim | Ý nghĩa | Điều cần kiểm chứng |
| --- | --- | --- |
| `iss` | Issuer — nơi phát hành token | Khớp issuer đã đăng ký/trust trên cloud |
| `sub` | Subject — chủ thể token đại diện | Chỉ đúng `system:serviceaccount:<namespace>:<name>` |
| `aud` | Audience — bên dự kiến nhận token | Khớp audience của token exchange, không dùng token sai mục đích |
| `exp` | Expiration — thời điểm hết hạn | Token hợp lệ, SDK làm mới trước/đúng thời điểm |
| `iat` | Issued at | Đồng hồ không bị lệch bất thường |
| `nbf` | Not before, khi có | Token chưa được dùng trước thời gian hiệu lực |
| Kubernetes-specific claims | Ràng buộc đến namespace, Pod/Node/ServiceAccount theo loại token | Hợp đồng token và verifier cần được kiểm chứng |

Đoạn JSON minh họa **chỉ mô tả claims**, không phải token có chữ ký:

```json
{
  "iss": "https://issuer.example.invalid/cluster-id",
  "sub": "system:serviceaccount:orders:export-worker",
  "aud": ["cloud-sts-audience.example"],
  "exp": 1893456000,
  "iat": 1893452400
}
```

**Không dùng JSON này làm credential.** Một JWT thật có chữ ký, header/kid, các claims có thể khác và thường có token value nhạy cảm. Không đưa JWT thật vào Markdown, ticket, shell history, log hoặc công cụ decode online.

### 3.1. Issuer xác định phạm vi tin cậy

Kubernetes API server có thể ký ServiceAccount tokens; OIDC discovery/JWKS có thể giúp bên ngoài xác thực token trong cấu hình phù hợp.

```text
Cluster A issuer: https://issuer.example.invalid/cluster-A
Cluster B issuer: https://issuer.example.invalid/cluster-B

Cùng namespace/name trên hai cluster:
  sub = system:serviceaccount:orders:export-worker

Nhưng iss khác → không được đồng nhất hai workload.
```

Cloud federation cần ràng buộc **issuer cụ thể**, không chỉ subject. Nếu nhiều cluster share cùng identity/trust rộng, một KSA bị chiếm ở cluster không mong muốn có thể lợi dụng quyền cloud.

Lưu ý: không phải mọi Kubernetes cluster tự host một OIDC discovery endpoint public hoặc được cloud provider chấp nhận. Một self-managed cluster cần cấu hình ServiceAccount issuer, signing keys, discovery/key availability và trust theo platform; **không tự bật internet-public OIDC issuer chỉ để chạy một demo**.

### 3.2. Subject phải đủ hẹp

Trust policy an toàn thường ràng:

```text
iss = issuer của đúng cluster
aud = token-exchange audience yêu cầu
sub = system:serviceaccount:orders:export-worker
```

Rủi ro:

```text
sub = system:serviceaccount:*:*    # quá rộng theo ý nghĩa minh họa
sub = system:serviceaccount:orders:* # cho mọi ServiceAccount của namespace
```

Không phải mọi provider dùng cùng ngôn ngữ wildcard hoặc cách biểu diễn trust; các dòng trên **chỉ mô tả phạm vi**, không phải cấu hình IAM hợp lệ. Hãy dùng exact match trừ khi mô hình bảo mật và yêu cầu cross-workload đã được phê duyệt.

### 3.3. Audience ngăn token bị dùng nhầm bên nhận

Một Pod có thể cần:

1. Token để gọi **Kubernetes API server**.
2. Token để đổi credentials qua **cloud STS/token endpoint**.
3. Token để gọi một **identity-aware service** nội bộ.

Các token có thể có audience **khác nhau**. Token cho một audience không mặc nhiên được verifier của audience khác chấp nhận.

```yaml
# TRÍCH ĐOẠN projected volume cho audience riêng của lab.
volumes:
  - name: workload-identity
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: "lab.example.internal"
            expirationSeconds: 3600
```

`lab.example.internal` **không phải** audience của AWS/Azure/GCP; nó chỉ dùng để quan sát token projection trong lab, không đổi được credentials cloud. Với cloud provider thật, audience phải đúng theo hợp đồng của provider/SDK.

### 3.4. TokenRequest và projected ServiceAccount token

Kubernetes hỗ trợ **TokenRequest API**, cho phép cấp token có thời hạn/audience và có thể ràng buộc với một Pod theo cơ chế token projection. Khi kubelet mount một `projected.serviceAccountToken` cho Pod, token được cấp/refresh theo lifecycle của Pod.

Điểm khác với mô hình cũ:

- Không cần tạo một Secret chứa ServiceAccount token **không hết hạn** để ứng dụng sử dụng.
- Token dự kiến có **thời hạn ngắn** và được rotate khi chạy theo lifecycle.
- Khi Pod/ServiceAccount bị xóa hoặc bound object không còn phù hợp, token có thể bị invalidated theo cơ chế xác minh tương ứng.
- Application/SDK nên **đọc lại token file** hoặc dùng credential provider hỗ trợ refresh, không cache token lần đầu mãi mãi.
- Cloud credentials được đổi từ token cũng có thời hạn riêng, không đồng nhất thời hạn với token KSA.

**Không khẳng định token bị thu hồi tức thì ở mọi bên nhận** khi Pod xóa: cơ chế kiểm tra trực tiếp TokenReview khác với verifier dựa trên chữ ký/OIDC offline, cache và cloud STS credentials đã phát hành. Rủi ro revoke phải được đánh giá theo từng trust/token-exchange implementation và TTL.

### 3.5. Projected token không phải “token miễn đọc”

Một process trong Pod có quyền đọc token file có thể sử dụng token. Nếu Pod bị chiếm quyền, attacker có thể lấy token và đổi credentials khi token còn hợp lệ, hoặc dùng cloud credentials đã được cấp.

Vì vậy workload identity **giảm lifetime và blast radius** khi cấu hình đúng; nó **không loại bỏ** nhu cầu bảo vệ Pod, image, runtime, filesystem permissions, network egress, admission policy và audit.

## 4. Luồng federation phổ biến: Pod → OIDC token → cloud credentials

```mermaid
sequenceDiagram
    participant App as Ứng dụng / Cloud SDK
    participant Pod as Pod KSA orders/export-worker
    participant Kube as Kubernetes API server / kubelet
    participant STS as Cloud token exchange / STS
    participant IAM as Cloud IAM / trust policy
    participant API as Cloud storage / API
    Kube->>Pod: Projected token với iss/sub/aud/exp
    App->>Pod: Đọc token theo provider credential chain
    App->>STS: Đề nghị exchange/assume workload identity
    STS->>IAM: Xác thực issuer, chữ ký, audience, subject, trust
    IAM-->>STS: Trust hợp lệ + phạm vi role/principal
    STS-->>App: Cloud credentials ngắn hạn
    App->>API: Request có cloud credential
    API->>IAM: Kiểm tra quyền với resource/action
    IAM-->>API: Allow hoặc Deny
    API-->>App: Response
```

**Sơ đồ là mẫu khái niệm cho OIDC federation, không đại diện chính xác mọi bước nội bộ của mọi cloud provider.** Đặc biệt, **EKS Pod Identity** dùng association và Pod Identity Agent/EKS Auth thay vì đúng chuỗi IRSA trực tiếp ở trên. GKE dùng metadata server/WIF mechanisms, Azure dùng Entra federation/SDK, mỗi hệ có đường credential riêng.

### 4.1. Cách hiểu các bước

1. **Kubernetes workload identity:** Pod chạy dưới ServiceAccount có chủ đích.
2. **Bằng chứng identity:** Projected token hoặc cơ chế credential provider của platform cung cấp bằng chứng danh tính workload.
3. **Liên kết trust:** Cloud đã cấu hình tin issuer/subject/audience hoặc association tương ứng.
4. **Phát hành quyền ngắn hạn:** Workload đổi sang danh tính cloud hoặc được cấp credentials scoped.
5. **Gọi API cloud:** SDK ký/authenticate request.
6. **Authorization:** Dịch vụ cloud kiểm tra IAM trên đúng resource/action và các condition liên quan.
7. **Refresh:** Khi token/credentials gần hết hạn, ứng dụng dùng SDK/agent để tự làm mới; lỗi ở khâu này có thể xuất hiện sau vài giờ chứ không phải lúc deploy.

### 4.2. Hai nhánh lỗi cần phân biệt

**Lỗi federation/authentication:**

```text
No projected token
Invalid token audience
Issuer not trusted
Subject mismatch
Expired token / invalid signature
STS endpoint unreachable
```

Ứng dụng không nhận được cloud credentials hợp lệ hoặc không thể xác thực.

**Lỗi authorization ở cloud API:**

```text
Workload đổi được credentials
SDK gọi object storage
Object storage trả AccessDenied / Forbidden
```

Trust/token exchange có thể đã đúng nhưng **IAM policy** không cho phép action/resource cụ thể. **Không mở trust thêm ServiceAccounts** để sửa lỗi IAM deny; cần kiểm tra policy/condition/cloud resource.

### 4.3. Tại sao không dùng token KSA làm cloud API token trực tiếp?

Không phải mọi cloud API có khả năng hoặc được thiết kế để kiểm chứng token Kubernetes. Nhiều dịch vụ yêu cầu credentials do **cloud provider** phát hành hoặc ký request theo hệ IAM riêng.

Ví dụ:

```text
KSA token (OIDC assertion) --được STS kiểm chứng-->
Cloud temporary credentials --được cloud API chấp nhận-->
S3 / Cloud Storage / Key Vault / cloud service API
```

Tùy provider, có thể có bước impersonation service account hoặc managed identity, nhưng không nhầm credential Kubernetes API với credential cloud resource.

## 5. Bốn cách tích hợp được dùng phổ biến

Các tên sau là **cơ chế riêng của hệ sinh thái provider**, không phải một chuẩn Kubernetes ServiceAccount annotation chung. Việc bật tính năng, quyền cấu hình, version SDK/controller và semantics cụ thể phải dựa trên tài liệu nhà cung cấp **đúng môi trường triển khai**.

| Nền tảng/cơ chế | Danh tính workload nguồn | Danh tính/credentials cloud | Điểm tích hợp đặc trưng |
| --- | --- | --- | --- |
| **GKE Workload Identity Federation for GKE** | KSA/namespace và workload principal thuộc GKE cluster/pool | Quyền IAM cấp trực tiếp cho principal hoặc impersonation Google service account | GKE metadata server/WIF, IAM binding và annotation khi dùng impersonation |
| **Amazon EKS IRSA** | KSA token có OIDC issuer của EKS cluster | IAM role credentials qua `AssumeRoleWithWebIdentity` | OIDC provider/IAM trust, KSA annotation role ARN, cloud SDK |
| **Amazon EKS Pod Identity** | KSA namespace/name qua association với IAM role | Temporary IAM credentials qua agent/EKS Auth | Pod Identity association, Pod Identity Agent và credential provider chain |
| **AKS Microsoft Entra Workload ID** | KSA projected token, OIDC issuer và subject | Token qua Microsoft Entra federated identity credential cho app/managed identity | KSA annotation client ID, Pod label/injection webhook, SDK |

### 5.1. GKE Workload Identity Federation for GKE

Về nguyên tắc, workload KSA trên GKE được gắn với một principal thuộc **workload identity pool** được nền tảng quản lý. Ứng dụng dùng **Application Default Credentials (ADC)**/Google client libraries với credential flow tương ứng; không đưa service-account JSON key vào Pod.

Hai mô hình cấp quyền phổ biến:

1. **Cấp quyền IAM trực tiếp** cho principal đại diện KSA/workload theo cú pháp của Google IAM/WIF for GKE và khả năng API đích.
2. **Liên kết KSA với Google IAM service account** và cấp quyền impersonation phù hợp, khi API/policy yêu cầu hoặc phù hợp kiến trúc.

Ví dụ KSA annotation thường gặp cho mô hình impersonation:

```yaml
# MINH HỌA có điều kiện, không tự apply khi chưa cấu hình IAM/workload pool.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-writer
  namespace: reporting
  annotations:
    iam.gke.io/gcp-service-account: "REPORTING_GSA@PROJECT_ID.iam.gserviceaccount.com"
```

Đây **không đủ** để ứng dụng đọc/ghi Cloud Storage. Cần GKE workload identity mechanism được bật theo loại cluster/node pool, IAM bindings/principal chính xác, metadata server phù hợp, quyền service account và SDK có cơ chế ADC. Annotation không tự cấp `roles/storage.admin`, không tự tạo Google service account và không thay IAM policy.

**Lưu ý:** GKE WIF for GKE có mô hình **direct principal access** không nhất thiết dùng annotation impersonation ở trên. Không mô tả toàn bộ GKE như chỉ có một cách “KSA phải map sang GSA”.

### 5.2. EKS IAM Roles for Service Accounts (IRSA)

IRSA dùng một KSA được liên kết với IAM role qua annotation. Trong mô hình này, Pod nhận token phù hợp và AWS SDK/STS thực hiện **AssumeRoleWithWebIdentity** khi IAM trust đáp ứng điều kiện.

```yaml
# MINH HỌA có điều kiện; ARN cần role thật được platform phê duyệt.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: export-worker
  namespace: orders
  annotations:
    eks.amazonaws.com/role-arn: "arn:aws:iam::ACCOUNT_ID:role/ORDERS_EXPORT_ROLE"
```

IAM role **trust policy** phải giới hạn OIDC provider/issuer của đúng EKS cluster và điều kiện `sub`/`aud` theo cơ chế IRSA. Một audience phổ biến là `sts.amazonaws.com`; xác minh cấu hình thực tế của cluster và IAM role. Với IRSA, OIDC provider trên AWS IAM và SDK phải được cấu hình tương ứng; chỉ có annotation mà không có trust/policy/SDK sẽ không làm request thành công.

**Không gộp IRSA với EKS Pod Identity:** hai hướng cùng cấp AWS temporary credentials cho Pod nhưng **khác nhau ở liên kết identity và đường nhận credentials**. Cũng không nên buộc hai cơ chế cùng hoạt động trên một workload khi chưa có thiết kế được platform xác nhận.

### 5.3. Amazon EKS Pod Identity

EKS Pod Identity liên kết một **ServiceAccount trong một EKS cluster** với một IAM role qua **Pod Identity association** do platform quản lý. Pod Identity Agent trên node và EKS Auth service phối hợp cấp credentials, thường được AWS SDK lấy qua credential provider chain tương ứng.

Sơ đồ khái niệm:

```text
KSA namespace/name trong EKS cluster
      |
      +-- Pod Identity association --> IAM role được cho phép
      |
      +-- Pod Identity Agent/EKS Auth --> temporary AWS credentials
                                           |
                                           +--> AWS SDK --> AWS API
```

Đặc điểm cần nhớ:

- Không giả định một annotation `eks.amazonaws.com/role-arn` kiểu IRSA là cách cấu hình Pod Identity association.
- Cần agent/node compatibility, association đúng namespace/name/cluster và IAM trust cho service principal/cơ chế Pod Identity phù hợp.
- SDK phải hỗ trợ credential provider được platform cung cấp; cách khai báo env/container credential endpoint phụ thuộc việc inject của nền tảng.
- Không hardcode endpoint/URL agent trong tài liệu công khai rồi dùng cho mọi cluster.
- Phải kiểm tra identity mà SDK **thực sự chọn** để tránh nhầm với node instance profile hoặc static env credentials.

EKS Pod Identity có thể là lựa chọn phù hợp trong một số môi trường EKS; quyết định giữa IRSA và Pod Identity nên dựa trên **tính năng hỗ trợ, mô hình quản trị IAM, SDK, node/network và chính sách của platform**.

### 5.4. AKS Microsoft Entra Workload ID

Trong AKS, mô hình phổ biến là sử dụng OIDC issuer liên kết với **federated identity credential** của một Microsoft Entra application hoặc user-assigned managed identity.

KSA thường có annotation client ID; Pod có thể cần label cho cơ chế workload identity webhook:

```yaml
# MINH HỌA, chỉ dùng khi AKS Workload Identity đã được cấu hình.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: reporting
  annotations:
    azure.workload.identity/client-id: "00000000-0000-0000-0000-000000000000"
---
apiVersion: v1
kind: Pod
metadata:
  name: report-reader-demo
  namespace: reporting
  labels:
    azure.workload.identity/use: "true"
spec:
  serviceAccountName: report-reader
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
```

Giá trị GUID **toàn số không** chỉ là placeholder, không phải client ID dùng được. Ở môi trường thật cần:

- AKS OIDC issuer/workload identity integration phù hợp.
- Federated identity credential có **issuer, subject, audience** đúng.
- Client/application/managed identity phù hợp.
- Azure RBAC/access policy trên resource đích (ví dụ Key Vault/Storage) được cấp tối thiểu.
- Webhook/pod label/SDK environment injection hoạt động theo hướng dẫn phiên bản đang chạy.

Một annotation KSA **không tự mở quyền Key Vault**. Nếu SDK lấy được Entra token nhưng Key Vault trả 403, hãy kiểm tra authorization ở resource, không sửa audience/issuer bừa.

### 5.5. Cluster on-prem/self-managed và cloud khác

Workload identity không chỉ dành cho managed Kubernetes, nhưng với cluster tự quản cần thiết kế:

- OIDC issuer và JWKS/public keys có thể được cloud verifier kiểm chứng theo yêu cầu.
- Signing key rotation và availability.
- Trust relationship giữa cluster identity, namespace/service account và cloud account/project.
- Audience, token TTL, Pod-bound tokens và SDK refresh.
- Private networking/DNS/TLS tới STS/token endpoint.
- Tenant isolation và quyền quản lý trust.

Không tự suy rằng một cluster `kubeadm` có ngay khả năng “federate sang mọi cloud”. Cơ chế issuer/identity provider, OIDC discovery và trust policy phải được **triển khai và kiểm tra độc lập**.

## 6. So sánh token, credentials và đối tượng cấu hình

| Thành phần | Do ai cấp/quản lý? | Dùng để làm gì? | Có nên lưu lâu trong Git/Secret không? |
| --- | --- | --- | --- |
| Kubernetes ServiceAccount object | Kubernetes/user theo RBAC | Định danh workload trong namespace | YAML metadata có thể quản lý qua GitOps; **không bao gồm token thực** |
| Projected ServiceAccount token | Kubernetes TokenRequest/kubelet | Bằng chứng danh tính theo `iss/sub/aud/exp` | **Không**; chỉ trong runtime, TTL ngắn |
| Cloud federated trust/association | Cloud IAM + platform | Ràng issuer/subject/audience hoặc KSA association | Configuration-as-code có review; **không lưu secrets** |
| Cloud role/principal IAM policy | Cloud IAM | Giới hạn actions/resources/conditions | Quản lý như chính sách có kiểm soát |
| Temporary cloud credentials | Cloud STS/identity service | SDK gọi API cloud | **Không**; phải refresh và tránh log |
| Long-lived cloud access key | Cloud IAM (nếu dùng) | Credential tĩnh không dựa token exchange | **Tránh sử dụng trong Pod** khi có workload identity |
| Application-specific Secret | Secret manager/Kubernetes | Dữ liệu ứng dụng không thể thay bằng federation | Chỉ mount khi cần, quản lý rotation/encryption/RBAC |

### 6.1. Token KSA có thể dành cho nhiều audience khác nhau

Không dùng chung một token dành cho Kubernetes API để trao đổi cloud credential nếu trust yêu cầu một audience khác. Trình SDK/cloud webhook đúng có thể inject một projected token riêng:

```text
Pod
├── projected KSA token audience Kubernetes API, nếu thật sự cần
└── projected OIDC assertion audience cloud STS, nếu integration yêu cầu
```

Đường mount, tên biến môi trường và audience cụ thể **không phải chuẩn chung** giữa AWS, GCP và Azure. Một số provider sử dụng metadata server/agent thay vì SDK trực tiếp đọc projected token file theo mô hình giống nhau.

### 6.2. TTL không đồng nghĩa phạm vi quyền

Token 10 phút có IAM quyền administrator vẫn rất nguy hiểm. Token 1 giờ có quyền chỉ đọc một object storage prefix giới hạn có blast radius thấp hơn nhiều trong một số tình huống.

Thiết kế an toàn cần cả:

- **Identity narrowing**: đúng namespace/KSA/cluster/workload.
- **Credential lifetime**: ngắn và rotate được.
- **Permission narrowing**: chỉ đúng resource/action/condition.
- **Trust isolation**: issuer/audience/trust không lỏng.
- **Runtime hardening**: Pod, node, metadata, logs, network.
- **Observability**: cloud audit, Kubernetes audit, access alerts.

Không lấy riêng TTL làm thước đo độ an toàn.

## 7. Thiết kế liên kết danh tính theo nguyên tắc least privilege

### 7.1. Một workload cần một ServiceAccount riêng

Mô hình nên hướng tới:

```text
Namespace reporting:
  report-reader Pod  --> KSA report-reader  --> Cloud read-only role
  report-writer Pod  --> KSA report-writer  --> Cloud limited-write role

Namespace payments:
  payment-worker Pod --> KSA payment-worker --> Cloud payments-specific role
```

**Không tái sử dụng KSA `default` cho mọi Deployment** rồi liên kết nó với một cloud role quyền rộng. Trong namespace dùng chung, một KSA mang cloud IAM quyền sẽ tạo đường leo thang nếu bất kỳ team nào có thể tạo Pod chạy dưới KSA đó.

### 7.2. Quyền tạo Pod là điểm nhạy cảm

Trong Kubernetes RBAC, ServiceAccount không có một cơ chế “người được tạo Pod chỉ được dùng KSA X” mặc định cho mọi cluster. Một actor có quyền tạo Pod trong namespace có thể đặt:

```yaml
spec:
  serviceAccountName: privileged-workload-account
```

Nếu admission policy không ngăn, Pod mới có thể sử dụng identity của ServiceAccount đó. Vì vậy:

1. Giới hạn **quyền tạo/update Pod và controller PodTemplate** ở namespace chứa KSA có cloud privileges.
2. Dùng admission policies/quy trình platform để kiểm soát ServiceAccount nào có thể được dùng bởi workload nào khi threat model yêu cầu.
3. Cân nhắc **tách namespace** theo trust boundary, không chỉ tách tên ServiceAccount.
4. Không coi namespace tự nó là bảo mật hoàn chỉnh; xét RBAC, Secrets, Pod Security, NetworkPolicy, nodes và IAM.

Một RoleBinding cloud IAM rất hẹp vẫn có thể bị lạm dụng nếu người không được phép có thể **triển khai mã tùy ý chạy dưới chính KSA đã được federate**.

### 7.3. Không dùng wildcard subject bừa bãi

Trust condition kiểu “mọi KSA trong namespace reporting” tạo ra blast radius: một Deployment test mới cũng có thể nhận quyền báo cáo. Tốt hơn ràng theo **exact subject** và quản trị việc sửa ServiceAccount annotation/PodTemplate.

Với môi trường đa cluster, ràng thêm **issuer/cluster**; hai cluster có KSA cùng tên không nên được cloud coi như một workload nếu không được thiết kế chia sẻ.

### 7.4. Cloud role policy phải giới hạn resource/action

Ví dụ ý định IAM:

```text
Danh tính: orders/export-worker
Cho phép: write vào bucket reports-prod với prefix orders/yyyy-mm-dd/
Từ chối: đọc bucket dữ liệu khách hàng, xóa bucket, IAM admin,
         truy cập secrets không liên quan
Điều kiện: account/project đúng, encryption bắt buộc nếu policy yêu cầu
```

Không đưa một JSON IAM policy “chạy được trên mọi cloud” vì cú pháp và hành động khác nhau. Thay vào đó, review ở hai lớp:

- **Federation trust:** đúng KSA nào có thể nhận role?
- **Resource policy/IAM:** role đó được phép hành động gì, trên resource nào?

### 7.5. Tài khoản cloud riêng theo môi trường

Khuyến nghị tách:

```text
orders-dev/exporter  --> cloud role dev
orders-staging/exporter --> cloud role staging
orders-prod/exporter --> cloud role prod
```

Không cùng một IAM role có quyền production cho cả cluster test và production chỉ vì namespace/service account có tên giống nhau.

### 7.6. Phân quyền đối với người tạo liên kết identity

Người có quyền sửa cloud IAM trust hoặc tạo Pod Identity association có thể thay đổi **workload nào được phép nhận credentials cloud**. Đây là thao tác cấp quyền bảo mật, không chỉ thay metadata.

Quy trình cần:

- Code review và người phê duyệt từ platform/security/cloud IAM owner.
- Kiểm tra mục đích và thời hạn của quyền.
- Audit changes to trust, IAM bindings và Kubernetes ServiceAccount.
- Drift detection cho cả cloud và Kubernetes, không chỉ file YAML.
- Quy trình thu hồi khi workload bị xóa, namespace đổi owner hoặc cluster ngừng hoạt động.

## 8. Các rủi ro identity khác nhau ở cùng một Pod

### 8.1. Default ServiceAccount và auto-mounted Kubernetes API token

Pod thường có thể được gắn ServiceAccount token phục vụ Kubernetes API theo cấu hình cluster/Pod. Nhưng ứng dụng chỉ cần cloud SDK không nhất thiết cần Kubernetes API token.

```yaml
spec:
  serviceAccountName: cloud-only-worker
  automountServiceAccountToken: false
```

`automountServiceAccountToken: false` **tắt auto-mount token mặc định**, giảm việc ứng dụng vô tình có Kubernetes API credential. Nó không cấm hoàn toàn một **projected serviceAccountToken volume được khai báo tường minh**; lab sau sẽ dùng chính trường hợp này để quan sát audience riêng.

Với một số integration cloud, webhook/agent có yêu cầu cụ thể về token projection/injection. Đừng đặt `automountServiceAccountToken: false` một cách mù quáng lên production nếu nó làm provider flow hỏng; phải thử theo tài liệu platform, và vẫn giảm Kubernetes API access khi có thể.

### 8.2. Identity fallback có thể bị bỏ qua khi kiểm thử sơ sài

Cloud SDK thường có **credential provider chain**, có thể kiểm tra credentials từ environment, profile, projected token, metadata endpoint, workload identity agent và các nguồn khác theo thứ tự riêng.

Nguy cơ:

```text
Pod được cấu hình Workload Identity
    ↓ nhưng SDK nhìn thấy CLOUD_ACCESS_KEY env trước
SDK sử dụng khóa cũ, bỏ qua identity mới
    ↓ API call vẫn thành công
Đội vận hành tưởng federation đã hoạt động
```

Để chứng minh migration:

- Loại bỏ static cloud credentials đã được phê duyệt theo từng giai đoạn.
- Xác nhận **identity/principal thực tế** mà cloud nhận thấy bằng audit/read-only identity endpoint, không in token.
- Giám sát thời điểm assume/exchange credentials và cloud API calls.
- Test cả đường từ chối với một resource không được phép.
- Kiểm tra node instance profile/metadata server fallback và chính sách metadata isolation.

### 8.3. Node identity không thay workload identity

Một VM/node thường có instance profile/managed identity để vận hành hạ tầng (CNI, kubelet, CSI, image pull). Nếu mọi Pod trên node có thể dùng quyền của node, một container bị xâm nhập có thể có blast radius lớn hơn danh tính workload dự kiến.

Phân tách:

```text
Node identity: quản lý tài nguyên hạ tầng của node.
Workload identity: truy cập cloud API phục vụ một ứng dụng cụ thể.
```

Kiểm soát metadata access, hostNetwork, egress policy, cloud identity agent và SDK provider chain theo platform. **Workload identity không tự chặn Pod truy cập node metadata nếu network/runtime cho phép**.

### 8.4. Token file và projected volume là dữ liệu nhạy cảm

Những thao tác không nên làm:

```bash
# CÁC LỆNH SAU LÀ ANTI-PATTERN, KHÔNG CHẠY:
cat /var/run/secrets/.../token
echo "$CLOUD_SESSION_TOKEN"
kubectl exec POD -- cat /var/run/secrets/.../token
```

Vì sao:

- Token có thể đi vào terminal scrollback, CI logs, support ticket, monitoring, shell history và recording.
- Ai thấy token còn hạn có thể thử đổi credentials.
- Kể cả JWT payload có thể đọc được bằng base64, **đó không phải lý do để công bố token**.
- Cloud credentials ngắn hạn vẫn đủ quyền thực hiện hành động bị IAM cho phép trong thời gian sống.

Với lab, chỉ xác nhận file token **tồn tại và không rỗng**, không hiển thị nội dung.

## 9. Lab an toàn: ServiceAccount riêng và projected token có audience thử nghiệm

Lab này được thiết kế để hiểu cơ chế **Pod identity ở Kubernetes** mà **không cần** AWS/GCP/Azure account, không tạo IAM roles hoặc trust, không tải token ra máy cá nhân và không thử gọi cloud services.

### 9.1. Điều sẽ được chứng minh

Sau lab bạn xác nhận:

1. Pod có một ServiceAccount **được chỉ định tường minh**.
2. Kubernetes có thể cấp token thông qua `projected.serviceAccountToken` với audience và thời hạn khai báo.
3. `automountServiceAccountToken: false` ngăn auto-mount token API mặc định nhưng **không cấm** projection tường minh mà Pod cần.
4. Có thể kiểm tra token projection **mà không in bí mật**.
5. Một projected token có audience thử nghiệm **chưa** cho quyền cloud khi không có federated trust.

Lab **không** chứng minh token dùng được với STS của nhà cung cấp, claim cloud đã liên kết hoặc quyền IAM đã đúng. Những bước ấy cần môi trường cloud, quyền platform và phê duyệt riêng.

### 9.2. Điều kiện trước khi tạo tài nguyên

- Có quyền tạo namespace hoặc được cấp namespace riêng, ServiceAccount và Pod.
- Cluster Kubernetes hỗ trợ ServiceAccount TokenRequest/projected token volumes theo cấu hình đang chạy.
- Node Linux có thể chạy image `busybox:1.36` hoặc image thay thế đã được đội platform chấp nhận.
- Không cần tạo Cloud IAM role, ClusterRole, Secret hoặc public LoadBalancer.
- Không dùng dữ liệu nhạy cảm, không cần hostPath, privileged, hostNetwork hay Kubernetes API access trong container.

Kiểm tra cluster context:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get namespace workload-identity-lab
```

**Chỉ tạo namespace nếu nó chưa có chủ sở hữu khác và bạn được phép**:

```bash
kubectl create namespace workload-identity-lab
```

Nếu namespace đã được nhóm khác dùng, chọn một tên riêng thay thế và sửa nhất quán **mọi** trường `metadata.namespace` và lệnh sau. Đừng tái sử dụng namespace đang có quyền cloud thật để thử.

### 9.3. Tạo ServiceAccount chỉ dành cho lab

Tạo file `wi-lab-serviceaccount.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: wi-demo
  namespace: workload-identity-lab
  labels:
    app.kubernetes.io/name: wi-demo
automountServiceAccountToken: false
```

**Không gắn cloud provider annotations** trên KSA lab: ví dụ này chưa có quyền cloud và không cần.

Áp manifest:

```bash
kubectl apply --dry-run=server -f wi-lab-serviceaccount.yaml
kubectl apply -f wi-lab-serviceaccount.yaml

kubectl get serviceaccount wi-demo \
  -n workload-identity-lab -o yaml
```

Quan sát ServiceAccount có `metadata.namespace` và `automountServiceAccountToken: false`. Giá trị `false` trong ServiceAccount áp khi Pod không override. Ở bước tiếp theo, Pod cũng đặt `false` rõ để giảm phụ thuộc vào defaulting.

KSA ở đây **không tự có RoleBinding**. Vì chúng ta chỉ xác nhận projection, không cần cấp Kubernetes API permissions. **Không tạo ClusterRoleBinding quyền cao để “token hoạt động”.**

### 9.4. Tạo Pod yêu cầu audience chuyên biệt

Tạo file `wi-lab-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: wi-demo-pod
  namespace: workload-identity-lab
  labels:
    app.kubernetes.io/name: wi-demo
spec:
  serviceAccountName: wi-demo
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
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          test -s /var/run/identity/token
          echo "Projected token present (value intentionally hidden)"
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      volumeMounts:
        - name: identity-assertion
          mountPath: /var/run/identity
          readOnly: true
  volumes:
    - name: identity-assertion
      projected:
        defaultMode: 0440
        sources:
          - serviceAccountToken:
              path: token
              audience: "wi-lab.example.invalid"
              expirationSeconds: 3600
```

Giải thích các quyết định:

- `serviceAccountName: wi-demo` xác định KSA của Pod, không dùng `default`.
- `automountServiceAccountToken: false` tắt auto-mount token Kubernetes API mặc định.
- `projected.serviceAccountToken` yêu cầu token **tường minh** cho audience `wi-lab.example.invalid` và tuổi thọ yêu cầu 3600 giây.
- `wi-lab.example.invalid` là audience ví dụ, **không phải** endpoint AWS/Azure/GCP hoặc một cloud role.
- `defaultMode: 0440` và `fsGroup: 10001` hỗ trợ process không root đọc token file theo group trong cấu hình lab; cách quản trị quyền mount thực phụ thuộc kubelet/runtime và Pod Security policy.
- Container không in nội dung file token; nó chỉ kiểm tra file **không rỗng**.
- Pod không cần network egress, Kubernetes RBAC, privileged mode hay root process cho phép thử này.

**Lưu ý về Pod Security:** Một số cluster có admission/security policy riêng đòi image digest, read-only filesystem hoặc không cho chạy image công khai. Hãy dùng image được duyệt hoặc dừng lab theo quy định; **không tắt admission policy chỉ để thử token**.

Áp:

```bash
kubectl apply --dry-run=server -f wi-lab-pod.yaml
kubectl apply -f wi-lab-pod.yaml

kubectl get pod wi-demo-pod -n workload-identity-lab -o wide
kubectl describe pod wi-demo-pod -n workload-identity-lab
kubectl wait --for=condition=Ready pod/wi-demo-pod \
  -n workload-identity-lab --timeout=180s
```

Nếu Pod không chạy, đọc Events. Ví dụ lỗi có thể do image pull, Pod Security admission, namespace quota, projected token support, ServiceAccount thiếu, fsGroup permissions hoặc kubelet TokenRequest; **không tự kết luận cloud federation hỏng** vì lab chưa chạm cloud.

### 9.5. Xác minh projection mà không rò rỉ JWT

```bash
kubectl logs wi-demo-pod -n workload-identity-lab
```

Kết quả kỳ vọng:

```text
Projected token present (value intentionally hidden)
```

Kiểm tra từ Pod:

```bash
kubectl exec -n workload-identity-lab wi-demo-pod -- \
  sh -c 'test -s /var/run/identity/token && echo "token file is nonempty"'

kubectl exec -n workload-identity-lab wi-demo-pod -- \
  sh -c 'test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token && echo "default API token auto-mount absent"'
```

**Không chạy `cat /var/run/identity/token` hoặc truyền token qua `kubectl cp`**. Những lệnh trên chỉ in thông điệp trạng thái. Nếu output khác do webhook/admission của platform inject token thêm, kiểm tra policy/injection thực tế; không mặc định mọi platform mount giống nhau.

Đọc metadata công khai của Pod:

```bash
kubectl get pod wi-demo-pod -n workload-identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'

kubectl get pod wi-demo-pod -n workload-identity-lab \
  -o yaml
```

Manifest Pod mô tả **đường mount/audience** nhưng không cần hiển thị JWT value. Trường `audience` ở file YAML là thuộc tính quan trọng khi federation, không phải một permission cloud tự cấp.

### 9.6. Bài tập thay audience bằng cách tạo Pod mới

**Phân tích, không bắt buộc áp:** Nếu `audience` đổi từ:

```yaml
audience: "wi-lab.example.invalid"
```

sang:

```yaml
audience: "another-service.example.invalid"
```

thì một verifier chỉ chấp nhận audience thứ nhất phải **từ chối token của audience thứ hai**. Trường `iss`/`sub` có thể vẫn đại diện cùng cluster/KSA, nhưng `aud` đã đổi.

Đây là ví dụ về **recipient binding**, không chứng minh có provider thật đang thực hiện xác minh. Nếu cần test cloud audience, phải dùng công cụ IAM/federation được phê duyệt và kiểm tra **kết quả token exchange**, không gửi token thử vào dịch vụ ngoài Internet.

### 9.7. Bài tập trust policy trên giấy

Giả sử platform định liên kết KSA lab với một cloud identity có quyền đọc đúng **một** object:

| Điều kiện | Giá trị mẫu | Ý nghĩa |
| --- | --- | --- |
| Cluster issuer | `https://issuer.example.invalid/lab-cluster` | Token phải do issuer cụ thể phát hành |
| Subject | `system:serviceaccount:workload-identity-lab:wi-demo` | Chỉ ServiceAccount riêng |
| Audience | `wi-lab.example.invalid` | Token chỉ dùng cho verifier mẫu |
| Cloud principal | `read-only-lab-principal` | Identity ở cloud, chưa được tạo |
| IAM action | `read one test object` | Giới hạn quyền thay vì owner/admin |
| Cloud resource | `test-object` | Không truy cập dữ liệu production |

Không có một nhà cung cấp cloud thực sự nào được cấu hình trong lab. Mục tiêu là hiểu **những điều kiện cần có** trước khi platform tạo trust và chọn audience đúng provider.

### 9.8. Dọn lab an toàn

```bash
kubectl delete -f wi-lab-pod.yaml
kubectl delete -f wi-lab-serviceaccount.yaml

# Chỉ xóa namespace nếu chính bạn đã tạo riêng và không chứa dữ liệu khác.
kubectl delete namespace workload-identity-lab
```

Vì lab không tạo cloud IAM role/trust/Secret, không có bước xóa cloud credentials. **Không xóa bất kỳ ServiceAccount production nào trùng tên ở namespace khác** và không xóa namespace dùng chung.

### 9.9. Điều lab chưa chứng minh

| Quan sát | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| KSA `wi-demo` tồn tại | Kubernetes có workload identity namespaced | Có cloud role |
| Pod chạy với `wi-demo` | Pod tham chiếu đúng KSA | Pod có quyền cloud |
| Token file được mount | TokenRequest/projection hoạt động trong lab | STS cloud chấp nhận token |
| Audience được khai báo | Pod yêu cầu token cho recipient cụ thể | Audience là giá trị cloud đúng |
| Auto-mount API token vắng mặt | Pod không có đường token API mặc định | Không có runtime credential khác bị inject |
| Không có RoleBinding | Không cấp thêm RBAC qua lab | Không có quyền Kubernetes nào khác do platform cấp |
| Pod bị xóa | Token projection không còn trong Pod cũ | Mọi credentials đã cấp ở cloud được revoke tức thì |

## 10. Từ lab đến cloud thực: quy trình chuẩn bị không lộ credential

Đây là **runbook cấp cao** cần phối hợp với platform/cloud IAM owner. Không dùng mọi lệnh/annotation của một provider cho provider khác.

### Bước 1 — Xác định use case và phạm vi dữ liệu

Ví dụ:

```text
Ứng dụng: orders/export-worker
Namespace: orders-prod
Cloud API: object storage
Action: chỉ ghi một prefix trong bucket được duyệt
Dữ liệu: file báo cáo đã được phân loại
SLO: xử lý mỗi 5 phút, retry an toàn, không mất giao dịch
```

Nếu ứng dụng chỉ gọi Service trong cluster, có thể **không cần cloud identity**. Đừng tạo IAM role “để phòng khi cần”.

### Bước 2 — Chọn ServiceAccount và namespace sở hữu

KSA nên độc lập:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: export-worker
  namespace: orders-prod
```

Với cluster thực, đặt tên theo ownership và quy ước công ty. Xác nhận những actor nào có quyền tạo Pod dùng ServiceAccount đó; nếu namespace multi-tenant, cần admission restrictions/phân tách quyền phù hợp.

### Bước 3 — Kiểm chứng cơ chế identity provider đang được hỗ trợ

Đội platform cần xác nhận:

- Cluster là EKS IRSA, EKS Pod Identity, GKE WIF, AKS Entra Workload ID hay một cơ chế khác?
- OIDC issuer/trust hoặc identity association có được tạo đúng cách không?
- Có webhook/agent/metadata server và phiên bản SDK phù hợp không?
- Audience/subject/namespace binding theo tài liệu nhà cung cấp là gì?
- Token refresh và credential expiry được hỗ trợ ra sao?
- Cloud network endpoint có truy cập được từ node/Pod không?
- Có quota/throttling cho token exchange không?

Không dựa trên tên cloud provider **để suy ra mọi cluster đều đã bật workload identity**.

### Bước 4 — Cấu hình trust hẹp

**OIDC federation** thường cần ràng issuer/subject/audience cụ thể. Với **association/agent** model như EKS Pod Identity, ràng đúng namespace/ServiceAccount/cluster/IAM role theo cơ chế ấy.

Không mở trust cho `system:serviceaccount:*:*` hay cho nhiều cluster ngoài ý định chỉ để hết lỗi AssumeRole. Không cấp cloud role admin cho việc thử SDK.

### Bước 5 — Gán IAM permissions tối thiểu

Ví dụ yêu cầu IAM trên bucket:

```text
Allow: ghi object vào prefix orders-export/ của bucket reports-prod
Deny/không cấp: xóa bucket, IAM edits, đọc các bucket khác,
               list secrets, truy cập tài nguyên tenant khác
```

Nếu cần `ListBucket` hoặc permission phụ trợ cụ thể, thêm theo **hành vi ứng dụng/SDK thật** và policy review. Không thay thế authorization của cloud API bằng Kubernetes RoleBinding.

### Bước 6 — Dùng SDK credential chain được hỗ trợ

Ứng dụng nên dùng **default credentials/provider chain đúng nền tảng**, không tự lưu token vào biến môi trường trong log hoặc tự gọi OIDC verifier không đúng API.

Khi ứng dụng có cả static credential và workload identity, cần loại bỏ nguồn cũ theo kế hoạch; kiểm tra **identity được cloud audit ghi nhận**. Test cả refresh khi credentials hết hạn, không chỉ một request ngay sau deploy.

### Bước 7 — Test quyền cho phép và quyền bị từ chối

Ở staging/sandbox:

1. Request được phép tới **đúng resource** phải thành công.
2. Request cùng API tới resource **không được phép** phải bị từ chối.
3. Token/audience hoặc KSA khác không nên nhận được cloud role không thuộc mình.
4. Khi SDK cần refresh, ứng dụng vẫn hoạt động.
5. Cloud logs cho thấy đúng principal/role.

**Negative test** nên chỉ dùng các request không gây hại (ví dụ read metadata của resource test không được cấp quyền), không thử thao tác destructive chỉ để xác minh deny.

### Bước 8 — Rollout và vận hành

Theo dõi từ lúc triển khai:

- Tỷ lệ lỗi credential exchange/STS.
- Lỗi 401/403 từ cloud APIs.
- Số request tới identity endpoint và retry/throttling.
- Thời gian hết hạn/refresh token và cloud credentials.
- DNS/TLS/NetworkPolicy connectivity tới identity service.
- Audit identity/principal và phạm vi resource truy cập.
- HPA/rollout/Pod recreation có gây “thundering herd” khi cùng refresh hay không.

Giữ rollback path: một phương án khôi phục được phê duyệt **không nhất thiết quay về static key dài hạn**; ưu tiên sửa trust/SDK/agent đúng hoặc tạm giảm rollout.

## 11. Phân biệt lỗi authentication, authorization và network

### 11.1. Cây chẩn đoán

```mermaid
flowchart TD
    A["Ứng dụng không gọi được cloud API"]
    B{"Pod có ServiceAccount\nvà cơ chế identity đúng?"}
    C["Kiểm tra Pod spec, KSA,\nannotation/label/association"]
    D{"Token/credential provider\nhoạt động và refresh được?"}
    E["Kiểm tra projected token,\nwebhook/agent/SDK, TTL"]
    F{"Kết nối STS/identity endpoint\nqua DNS/TLS thành công?"}
    G["Kiểm tra DNS, NetworkPolicy,\nproxy, clock, endpoint"]
    H{"Cloud chấp nhận trust/token exchange?"}
    I["Đối chiếu issuer/sub/aud,\nIAM trust/association"]
    J{"Cloud API cho phép action/resource?"}
    K["Kiểm tra IAM policy,\nresource policy, conditions"]
    L["Kiểm tra app protocol,\nregion, dữ liệu và logs"]
    A --> B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Không"| E
    D -->|"Có"| F
    F -->|"Không"| G
    F -->|"Có"| H
    H -->|"Không"| I
    H -->|"Có"| J
    J -->|"Không"| K
    J -->|"Có"| L
```

Từng tầng có chủ sở hữu khác nhau. **Không gỡ NetworkPolicy, cấp IAM admin, in token hoặc bật metadata endpoint** như cách chữa mặc định.

### 11.2. Bảng lỗi thường gặp

| Triệu chứng | Khả năng cần kiểm tra | Hành động ưu tiên |
| --- | --- | --- |
| KSA tồn tại nhưng Pod dùng `default` | Thiếu/sai `serviceAccountName` | Đọc Pod spec và Deployment PodTemplate |
| Pod không có projected token theo đường dự kiến | Webhook không inject, audience không được yêu cầu, TokenRequest/mount lỗi | Pod Events, projected volumes, platform integration |
| Có token nhưng cloud STS từ chối | `iss/sub/aud` sai, token hết hạn, issuer không trust | Đối chiếu trust metadata **không công khai token** |
| SDK không tìm thấy credentials | Chưa hỗ trợ provider chain, env/webhook/agent chưa cấu hình | SDK version/docs, Pod env names **không in values** |
| Lúc deploy chạy, sau một giờ 401 | App cache token/credentials quá lâu, refresh lỗi, clock skew | SDK refresh, token lifetime, Pod time |
| STS timeout | DNS/NetworkPolicy, proxy, TLS, service endpoint không tới được | Kết nối egress có kiểm soát, logs mạng |
| STS thành công nhưng cloud API 403 | IAM action/resource/condition thiếu | Cloud policy và resource policy |
| Cloud API dùng node role thay KSA role | Credential fallback/metadata accessible | Credential chain và identity audit |
| GKE metadata server không trả token | Workload identity chưa bật ở node pool/cluster, IAM binding sai | Platform config, metadata server readiness, IAM |
| EKS IRSA `AccessDenied` trên AssumeRole | OIDC provider/trust `aud/sub` không khớp | IAM role trust, OIDC issuer và KSA annotation |
| EKS Pod Identity không nhận credentials | Association/agent/EKS Auth/SDK hỗ trợ bị thiếu | Association, agent health, node network, SDK |
| AKS không nhận Entra token | Federated credential issuer/subject/audience sai, webhook không inject | KSA annotation/Pod label, Entra config |
| Một replica được, replica khác lỗi | Pod template/SA khác, node agent, rollout, cache | So Pod/node/identity annotations, SDK version |
| Quyền cloud tăng bất thường sau deploy | Trust quá rộng hoặc nhầm role, credential fallback | Dừng rollout và rà IAM/audit/Pod ownership |
| Token bị lộ trong CI logs | Command debug in JWT/credentials | Kích hoạt quy trình incident, revoke/rotate và xóa log theo policy |

### 11.3. Kubernetes đọc gì trước?

Các lệnh **chỉ đọc metadata**:

```bash
kubectl config current-context

kubectl get pods -n WORKLOAD_NAMESPACE -o wide
kubectl describe pod POD_NAME -n WORKLOAD_NAMESPACE

kubectl get pod POD_NAME -n WORKLOAD_NAMESPACE \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'

kubectl get serviceaccount KSA_NAME -n WORKLOAD_NAMESPACE -o yaml
kubectl get events -n WORKLOAD_NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

**Thay placeholders** bằng tên thật và dùng quyền tối thiểu. Khi xuất toàn bộ YAML ServiceAccount, lưu ý annotation cloud role/client ID có thể là metadata nội bộ cần bảo vệ; đừng copy vào ticket public nếu chính sách cấm.

Nếu có thể, đọc Deployment PodTemplate:

```bash
kubectl get deployment DEPLOYMENT_NAME \
  -n WORKLOAD_NAMESPACE -o yaml
```

So **Pod thực** và **template**: webhook có thể inject projected volumes, env vars hoặc mutate metadata lúc admission, nên Pod hiện tại có thể khác file GitOps. Không suy rằng một annotation trên ServiceAccount đã được Pod cũ áp dụng đầy đủ khi nó được tạo **trước thay đổi**.

### 11.4. Không log token để xác minh audience/subject

Cách sai:

```bash
# KHÔNG CHẠY: lộ token.
kubectl exec POD_NAME -- cat /var/run/identity/token
```

Thay vào đó:

1. Kiểm tra `Pod.spec.volumes[].projected.sources[].serviceAccountToken.audience` trong metadata.
2. Kiểm tra `Pod.spec.serviceAccountName` và namespace thật.
3. Xem **trust policy** issuer/subject/audience từ hệ cloud IAM theo quyền và quy trình review.
4. Dùng identity provider/SDK diagnostics hỗ trợ **redact token**.
5. Xem cloud audit record principal/role và lý do deny, không bao gồm credentials.
6. Nếu cần xác minh token claims trong incident, dùng công cụ được đội security chấp thuận, xử lý token như secret; **không paste vào decoder web**.

### 11.5. NetworkPolicy và DNS có thể khiến IAM bị hiểu nhầm

Workload identity thường cần egress tới:

- Cloud token service/STS.
- Identity metadata server/agent trên node hoặc dịch vụ nội bộ.
- Cloud API thật sau khi lấy credentials.
- DNS resolver phù hợp (với endpoint gọi theo hostname).

Một default-deny egress có thể chặn bất kỳ hop nào. Khi HTTP request cloud API thất bại:

```text
Pod → DNS UDP/TCP53            có mở chưa?
Pod → STS / identity endpoint  có mở đúng mạng/cổng chưa?
Pod → cloud resource API      có mở đúng mạng/cổng chưa?
```

**DNS resolution thành công không chứng minh STS/TLS kết nối được.** Hãy kiểm tra endpoint theo provider/platform và chính sách NetworkPolicy/CNI tương ứng, không mở `0.0.0.0/0` hoặc cho Pod gọi mọi metadata endpoint để khắc phục.

### 11.6. Clock skew và expiration

Token/credentials thường nhạy với:

- `exp`: đã hết hạn.
- `nbf`: chưa tới thời gian hợp lệ.
- Timestamp được SDK/STS ký request.
- Token file đã rotate nhưng ứng dụng vẫn cache bản cũ.

Pod thường dùng đồng hồ node; lệch giờ node hoặc host có thể tạo lỗi “expired/not yet valid” ngay khi token mới được cấp. Dùng hệ thống NTP/time sync của platform và kiểm tra timezone/timestamp phù hợp; **không kéo dài token TTL vô hạn** để che lỗi thời gian.

### 11.7. Lỗi cloud 403 không nhất thiết là thiếu permission đơn giản

Một API từ chối có thể do:

- Role đã được assume nhưng thiếu action/resource.
- Resource policy yêu cầu nguồn mạng, encryption, VPC endpoint hoặc condition khác.
- IAM organization policy, SCP/deny policy, tenant/project restriction.
- Bản Secret version/object không tồn tại hoặc không thuộc region/project kỳ vọng.
- Cloud SDK đang dùng **sai principal** do credential fallback.
- Token đúng nhưng service-level authorization chưa cấp.

Do đó **identity verification** và **effective authorization** cần được điều tra riêng.

## 12. Security threat model: workload identity giảm khóa tĩnh, không vô hiệu hóa tấn công

### 12.1. Một Pod bị compromise có thể dùng cloud role của chính nó

Kẻ tấn công có shell/code execution trong Pod có thể:

1. Đọc token file/credentials hợp lệ theo quyền process.
2. Dùng SDK gọi cloud API đã được role cho phép.
3. Tải dữ liệu ra ngoài nếu NetworkPolicy/egress policy cho phép.
4. Lợi dụng role có quyền hơn mức cần thiết để mở rộng phạm vi.

Điều phòng thủ hiệu quả hơn chỉ giảm TTL:

- IAM permissions giới hạn đến từng resource/action.
- Cloud IAM trust exact subject/issuer.
- Pod non-root, seccomp/Pod Security, image supply-chain controls.
- Runtime/network restrictions, deny metadata fallback không được duyệt.
- Audit logs và cảnh báo hành vi bất thường.
- Quyền deploy/exec vào Pod và đọc Pod logs theo nguyên tắc tối thiểu.

### 12.2. Namespace takeover và ServiceAccount name reuse

Một trust policy chỉ đối chiếu OIDC `sub = system:serviceaccount:orders:export-worker` thường **không nhìn UID của Pod/ServiceAccount** ở điều kiện issuer/subject/audience cơ bản. Nếu một người khác chiếm được namespace đó hoặc được phép tạo KSA cùng tên sau khi object bị xóa, họ có thể nhận lại subject hợp lệ.

Vì vậy:

- Quản lý **namespace ownership** và quyền create/update Pod/ServiceAccount.
- Không giao namespace nhạy cảm cho người khác chỉ vì đã xóa workload cũ.
- Thu hồi/update cloud trust/association khi namespace hoặc owner thay đổi.
- Xem KSA/namespace name như một phần của **hợp đồng security identity**, không chỉ label tiện đọc.
- Nếu có điều kiện trust bổ sung được platform hỗ trợ, đánh giá sử dụng hợp lý thay vì chỉ wildcard subject.

### 12.3. Đừng lẫn imagePullSecret và cloud workload IAM

Image pull có thể do kubelet/node identity hoặc `imagePullSecrets` xử lý. Workload identity dùng cho **ứng dụng khi đã chạy** không tự cấp quyền kéo image, và node identity dùng kéo image không nên có quyền đọc dữ liệu application cloud.

```text
Kubelet/image registry auth     → tải container image
Pod cloud SDK/Workload Identity → gọi dịch vụ cloud khi ứng dụng chạy
```

Hai luồng có principal, credential source và audit record khác nhau.

### 12.4. Workload identity không thay Kubernetes authorization

Một Pod có cloud IAM role không có nghĩa được gọi Kubernetes API `list secrets`, `delete pods` hoặc `create clusterroles`. Để gọi Kubernetes API, nó còn cần authentication credential với audience được API server chấp nhận và RBAC phù hợp.

Tương tự, KSA được gán `cluster-admin` là **rủi ro Kubernetes** dù cloud IAM không có quyền nào. Phải review **cả hai mặt** và tránh gán Kubernetes RBAC quá rộng cho KSA chỉ vì cloud federation.

### 12.5. Dịch vụ cloud cũng có boundary theo mạng

Khi token exchange/SDK hoạt động, ứng dụng có thể gọi endpoint cloud qua internet/private endpoint. IAM cho phép hành động nhưng **network egress không mặc nhiên an toàn**.

Kết hợp:

- NetworkPolicy egress tới DNS/identity/cloud endpoints thực theo CNI/platform.
- PrivateLink/private endpoints/VPC service controls khi có.
- TLS verification, proxy trust và HTTPS certificate validation.
- Rate limit và quota trên cloud APIs.
- Cloud logs về principal, account, resource, source network và action.

**Không tắt TLS certificate verification** để khắc phục lỗi federation; làm vậy có thể đặt token/credentials vào rủi ro bị đánh cắp hoặc MITM.

## 13. Vận hành vòng đời identity và migration từ static credentials

### 13.1. Bắt đầu từ inventory

Lập danh sách:

| Hạng mục | Ví dụ dữ liệu cần nắm |
| --- | --- |
| Workload owner | Team orders/export-worker |
| Cluster/namespace/KSA | Cluster ID, `orders-prod/export-worker` |
| Cloud mechanism | EKS IRSA, EKS Pod Identity, GKE WIF, AKS Entra hoặc khác |
| Cloud role/principal | Role ID/client ID theo định danh nội bộ |
| Trust | Issuer/subject/audience hoặc association KSA |
| IAM effective rights | Actions/resources/conditions đã duyệt |
| SDK/version | Credential provider hỗ trợ refresh |
| External dependencies | STS, cloud API, DNS, private endpoints |
| Existing keys | Access keys cũ đang dùng ở đâu và ai sở hữu |
| Observability | Audit log, deny errors, credential refresh signals |
| Removal plan | Khi workload bị xóa/đổi owner thì thu hồi gì |

Không ghi **secret values** vào bảng inventory. ARN, role ID hoặc client ID có thể là metadata nội bộ, vẫn cần xử lý theo quy định tổ chức.

### 13.2. Migrate theo giai đoạn

```mermaid
flowchart TD
    A["Inventory keys / SDK / cloud actions"]
    B["Tạo KSA riêng và trust hẹp"]
    C["Tạo IAM policy least privilege"]
    D["Staging test token exchange\nvà positive/negative IAM"]
    E["Canary workload dùng default SDK chain"]
    F["Verify cloud principal thực\nvà token refresh"]
    G["Loại bỏ static credentials\ntrong ứng dụng/secret theo quy trình"]
    H["Rollout production + audit alerts"]
    I["Revoke và dọn keys cũ\nsau khi xác nhận không còn phụ thuộc"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Một lỗi migration thường gặp là **cả token federated và static credentials vẫn được inject**; ứng dụng thành công nhờ khóa cũ và không ai biết workload identity chưa hoạt động. Phải kiểm tra principal thật và **negative tests** trước khi thu hồi khóa cũ.

### 13.3. Revoke không đồng nghĩa kill Pod là đủ

Nếu workload bị xâm nhập:

1. Khoanh vùng Pod/node/network, đánh giá token/temporary credentials đã lộ.
2. Theo platform, thu hồi trust/association hoặc quyền IAM, vô hiệu hóa identity bị lạm dụng.
3. Xem thời gian sống của credentials **đã được cấp**, audit và session-revocation semantics của cloud.
4. Rotate secrets/key liên quan nếu có.
5. Điều tra các cloud API calls bất thường và phạm vi dữ liệu bị truy cập.
6. Khôi phục workload bằng image/config sạch, namespace ownership/RBAC an toàn.
7. Cập nhật detection để không xảy ra lần nữa.

Xóa Pod có thể chặn token projection mới, nhưng **không bảo đảm mọi phiên cloud đã nhận được lập tức biến mất**. Không tuyên bố sự cố đã đóng chỉ dựa vào `kubectl delete pod`.

### 13.4. Định kỳ review trust khi tái cấu trúc cluster

Các thay đổi dễ làm federation hỏng hoặc mở quá rộng:

- Tạo lại cluster khiến OIDC issuer đổi.
- Chuyển namespace hoặc tên ServiceAccount.
- Đổi cloud account/project/tenant.
- Thay SDK version/default credential chain.
- Đổi policy quota, node pool metadata server hoặc Pod Identity Agent.
- Thay annotations/labels cho webhook.
- Bật default-deny NetworkPolicy mà quên egress STS.
- Rotate signing keys/JWKS/CA mà verifier không cập nhật.
- Chuyển từ IRSA sang EKS Pod Identity hoặc ngược lại.

Mỗi thay đổi cần test **identity binding + IAM permissions + refresh + network path**, không chỉ Pod Ready.

## 14. Kiểm chứng bằng những test không cần xem token value

### 14.1. Positive test: đúng workload, đúng resource

Trên staging, với SDK và cloud identity được platform chuẩn bị:

```text
Pod orders/export-worker
  → SDK lấy credentials bằng Workload Identity
  → gọi một API read-only hoặc ghi object thử vào đúng test prefix
  → nhận thành công
  → cloud audit xác nhận role/principal dự kiến
```

**Đừng chỉ dựa vào HTTP 200**: request có thể đã được thực hiện bằng credential fallback không mong muốn. Cần audit identity thật.

### 14.2. Negative test: khác KSA, khác resource

```text
Pod orders/another-worker
  → không được assume cloud role export-worker

Pod orders/export-worker
  → không được đọc secrets/payments hoặc xóa bucket khác
```

Những thử nghiệm này phải được thiết kế **không gây hại**: yêu cầu truy cập một tài nguyên thử nghiệm được tạo để kiểm tra quyền, không chạy API xóa/sửa production để thử deny.

### 14.3. Rotation/expiry test

Một request thành công lúc Pod mới tạo **chưa** chứng minh SDK có thể refresh sau nhiều giờ. Trong sandbox:

- Cho workload sống qua ít nhất một khoảng token/credential refresh thực.
- Không giữ nguyên token ở application memory từ lần startup.
- Kiểm tra không có 401/expired token sau một vòng refresh.
- Theo dõi STS throttling nếu nhiều Pods đồng loạt scale-up.
- Xác minh rollback khi identity endpoint tạm thời lỗi.

Không kéo TTL thành nhiều ngày để “giảm số request STS” khi chưa đánh giá rủi ro và policy provider.

### 14.4. Failure injection an toàn

Trong namespace sandbox, có thể thử **điều kiện trust giả lập** bằng thiết kế không phát hành token cho role nhạy cảm:

- Workload dùng một KSA khác không nằm trong trust.
- Resource test không nằm trong IAM allowlist.
- Application config dùng vùng/endpoint test sai có kiểm soát.

Không chỉnh IAM trust của production hoặc tắt identity service toàn cluster để thử kịch bản lỗi.

## 15. Những hiểu nhầm thường gặp

| Ngộ nhận | Thực tế |
| --- | --- |
| “ServiceAccount là cloud IAM role.” | KSA là identity Kubernetes; cloud principal/role tồn tại và được quản lý riêng. |
| “RoleBinding RBAC cấp quyền S3/Cloud Storage.” | RBAC điều khiển Kubernetes API, không thay cloud IAM. |
| “Gắn annotation KSA là cloud đã tự trust.” | Trust/association và IAM bindings phải tồn tại đúng ở cloud. |
| “Một token KSA có thể dùng cho mọi audience.” | Audience phải khớp verifier/token exchange. |
| “Hai ServiceAccount cùng tên ở hai namespace giống nhau.” | Subject chứa namespace và tên. |
| “KSA cùng namespace/name ở hai cluster là cùng identity.” | Issuer/cluster trust cũng quan trọng. |
| “JWT chứa tên workload nên ai cũng kiểm tra được mà không cần chữ ký.” | Verifier phải xác thực chữ ký/issuer/audience/expiry. |
| “Token ngắn hạn thì có thể công khai trong log.” | Token còn sống vẫn có thể bị lạm dụng. |
| “Pod bị xóa thì mọi cloud credentials hết hiệu lực tức thì.” | Session credentials đã cấp có TTL/revoke semantics riêng. |
| “`automountServiceAccountToken: false` cấm mọi token projection.” | Nó tắt auto-mount; Pod vẫn có thể yêu cầu projection tường minh. |
| “GKE WIF bắt buộc luôn có Google service account annotation.” | Có mô hình IAM principal direct access và impersonation. |
| “EKS IRSA và EKS Pod Identity là cùng một cơ chế.” | Trust/credential delivery và cấu hình khác nhau. |
| “AKS chỉ cần Pod label là có quyền Key Vault.” | Cần KSA, federation trust, managed/app identity và authorization. |
| “Pod có cloud role thì tự có quyền `list secrets` trong cluster.” | Cloud IAM và Kubernetes RBAC độc lập. |
| “SDK request thành công tức đã dùng workload identity.” | Có thể dùng static env/node metadata credential fallback. |
| “Role có quyền cloud lớn nhưng token chỉ sống 10 phút nên an toàn.” | Quyền và blast radius vẫn có thể quá rộng. |
| “Namespace là ranh giới an toàn tuyệt đối.” | Phải quản lý quyền tạo Pod, dùng KSA, runtime/node và IAM. |
| “NetworkPolicy egress chặn cloud SDK thì nên mở all traffic.” | Mở đúng DNS, STS/identity và cloud API endpoints theo platform. |
| “Cloud API trả 403 luôn nghĩa issuer sai.” | Có thể trust đã đúng nhưng IAM/resource policy deny. |
| “VPA/HPA hoặc Pod Ready chứng minh cloud identity vẫn khỏe.” | Cần test identity, token refresh và cloud API thật. |
| “Dùng Cloud SDK là không cần audit nữa.” | Cần quan sát principal, quyền, requests và sự cố credential. |

## 16. Checklist triển khai workload identity an toàn

### 16.1. Danh tính và quyền

- [ ] Workload có KSA **riêng**, không dùng `default` chung cho nhiều app nhạy cảm.
- [ ] Namespace và quyền create/update Pod/ServiceAccount được giới hạn theo owner.
- [ ] Cloud trust ràng issuer/cluster và exact subject/namespace/name khi cơ chế hỗ trợ.
- [ ] Audience của token đúng endpoint token exchange/SDK theo provider.
- [ ] Cloud role/principal chỉ có actions/resources/conditions tối thiểu.
- [ ] Kubernetes RBAC của KSA không rộng hơn nhu cầu Kubernetes API.
- [ ] Cloud IAM và Kubernetes RBAC được review **độc lập**.
- [ ] Không có wildcard trust, role admin hoặc access key dùng chung không được phê duyệt.
- [ ] Có quy trình thu hồi trust/association khi KSA, namespace, cluster hoặc owner thay đổi.
- [ ] Đã xét nguy cơ ServiceAccount name reuse/namespace takeover.

### 16.2. Token/SDK/credential delivery

- [ ] Platform đã xác minh provider mechanism (IRSA/Pod Identity/GKE WIF/AKS Entra hoặc khác).
- [ ] Các thành phần cần thiết (issuer, webhook, agent, metadata server, cloud STS trust) đã sẵn sàng.
- [ ] SDK phiên bản được duyệt hỗ trợ credential chain và refresh tự động.
- [ ] Không có cloud access key tĩnh bị ưu tiên do env/profile/metadata fallback.
- [ ] Không in JWT, session token, access key hoặc secret value ra log/terminal/chat.
- [ ] Token audience và TTL có chủ đích; không kéo dài vô hạn.
- [ ] Pod không auto-mount Kubernetes API token nếu không cần, theo compatibility của cloud integration.
- [ ] Runtime token file/mount/Pod security phù hợp, giảm quyền root và khả năng đọc ngoài process.
- [ ] Đã kiểm tra cloud credential refresh sau thời điểm token ban đầu hết hạn.
- [ ] Có mô hình incident response khi projected token hoặc temporary credentials bị lộ.

### 16.3. Mạng và vận hành

- [ ] DNS từ Pod tới resolver hoạt động.
- [ ] Egress tới STS/identity endpoint và cloud API được phép **theo mạng cần thiết**.
- [ ] TLS verification hoạt động; không tắt kiểm tra certificate để chữa lỗi.
- [ ] HPA/rollout/Pod recreation không làm SDK nhận credentials sai hoặc quá tải STS.
- [ ] Cloud audit ghi đúng workload principal/role thực tế, không phải node role.
- [ ] Có positive và negative tests với tài nguyên sandbox không nhạy cảm.
- [ ] Có cảnh báo token exchange failures, 401/403, anomalous API access và credential fallback.
- [ ] Có runbook cho issuer rotation/cluster recreation/namespace rename.
- [ ] Cloud trust/IAM và KSA/PodTemplate được quản lý nhất quán trong IaC/GitOps.
- [ ] Khi dọn workload, đã thu hồi IAM association/trust và credentials cũ theo runbook.

## 17. Câu hỏi tự kiểm tra

1. Workload identity giải quyết vấn đề chính nào của cloud access key dài hạn trong Pod?
2. Kubernetes ServiceAccount và cloud IAM role khác nhau ở điểm nào?
3. `RoleBinding` của Kubernetes có thể trực tiếp cấp quyền đọc S3/Cloud Storage không?
4. Trong subject `system:serviceaccount:orders:export-worker`, hai thành phần nào xác định identity namespaced?
5. Vì sao chỉ kiểm tra `sub` là chưa đủ khi nhiều cluster có KSA trùng tên?
6. Claims `iss`, `sub`, `aud` và `exp` có vai trò gì?
7. Verifier có cần kiểm chứng chữ ký token ngoài việc đọc JWT payload không?
8. Token dành cho Kubernetes API có đương nhiên được STS cloud chấp nhận không?
9. Vì sao không in `serviceAccountToken` ra log dù nó chỉ sống ngắn?
10. TokenRequest/projected token khác Secret token dài hạn kiểu cũ ở đâu?
11. `automountServiceAccountToken: false` có ngăn projection tường minh trong Pod không?
12. Federation trust và cloud IAM permissions phân chia trách nhiệm thế nào?
13. Cloud token exchange thành công nhưng API trả 403, nên kiểm tra lớp nào?
14. Nếu SDK báo no credentials, cần xem những nguồn identity nào?
15. Vì sao không dùng KSA `default` có quyền cloud cho tất cả Pod namespace?
16. Một user có quyền tạo Pod trong namespace có thể lợi dụng ServiceAccount đặc quyền thế nào?
17. Tại sao namespace ownership phải đi cùng IAM trust review?
18. GKE Workload Identity Federation có những mô hình cấp quyền IAM phổ biến nào?
19. EKS IRSA sử dụng AWS STS API nào để đổi token sang credentials?
20. EKS Pod Identity khác IRSA ở liên kết danh tính và thành phần nhận credentials ra sao?
21. Trong AKS Microsoft Entra Workload ID, federated identity credential và Pod label/annotation có vai trò gì?
22. Tại sao một annotation KSA chưa đủ để đọc Key Vault?
23. Vì sao cloud SDK có thể vẫn dùng node role hoặc static key dù workload identity đã được cấu hình?
24. Khi chuyển từ static key, làm sao chứng minh ứng dụng thực sự dùng role mới?
25. Vì sao xoá Pod không chắc thu hồi ngay cloud credentials đã cấp?
26. Trong lab, file projected token chỉ được kiểm tra là không rỗng: điều gì đã được chứng minh?
27. Vì sao lab dùng audience `wi-lab.example.invalid` không thể làm bằng chứng cloud federation hoạt động?
28. Khi NetworkPolicy default-deny egress được áp, có những hop mạng nào cần xem để credential exchange chạy được?
29. Clock skew có thể gây lỗi token nào?
30. Cloud IAM role chỉ đọc một bucket prefix nhưng application gặp 403 khi xóa bucket khác: đó có thể là kết quả đúng không?
31. Vì sao metadata server/node identity cần được tách khỏi cloud workload identity?
32. Nếu KSA bị xóa và tạo lại cùng namespace/name, exact subject trust có thể còn match không?
33. Vì sao imagePullSecret và Workload Identity không giải quyết cùng một tác vụ?
34. Một token JWT bị lộ trong CI log cần xử lý thế nào?
35. Làm sao giám sát lỗi refresh credentials xuất hiện sau vài giờ chứ không phải ngay khi Pod startup?
36. Vì sao một container non-root vẫn cần các kiểm soát IAM/runtime khác?
37. Khi nào nên dùng workload identity trực tiếp thay vì cấp Kubernetes RBAC cho ứng dụng?
38. Quy trình thay đổi cluster OIDC issuer cần kiểm tra những thứ gì?
39. Tại sao positive test HTTP 200 chưa đủ chứng minh least privilege?
40. Một migration từ IRSA sang EKS Pod Identity có thể chỉ đổi annotation ServiceAccount rồi xong không?

**Gợi ý trả lời:** (1) tránh credentials tĩnh lâu hạn và chia sẻ, dùng credentials ngắn hạn gắn workload; (2) identity Kubernetes namespaced và principal IAM cloud khác hệ quyền; (3) không; (4) namespace và ServiceAccount name; (5) issuer/cluster trust khác; (6) nơi phát hành, chủ thể, bên nhận, thời hạn; (7) có; (8) không; (9) token còn hạn vẫn bị lạm dụng; (10) scoped audience/TTL, rotate và không cần Secret token tồn tại lâu; (11) không, chỉ tắt auto-mount; (12) trust chọn ai được nhận role, IAM chọn role làm gì; (13) cloud IAM/resource policy; (14) KSA/Pod projection, webhook/agent, metadata, SDK chain, static env; (15) mở rộng blast radius; (16) tạo Pod dùng KSA ấy nếu không có guardrail; (17) chủ namespace có thể tạo workload được trust; (18) direct IAM principal và service account impersonation; (19) `AssumeRoleWithWebIdentity`; (20) association + agent/EKS Auth thay vì role annotation IRSA cùng đường OIDC STS; (21) cấu hình trust và injection/SDK flow; (22) cần authorization cloud; (23) credential chain/fallback; (24) xem cloud audit principal, loại static env, negative test; (25) cloud sessions có TTL/revocation semantics riêng; (26) KSA/token projection hoạt động; (27) không có cloud trust và audience ấy chỉ là ví dụ; (28) DNS, identity/STS endpoint, cloud API; (29) expired/not-yet-valid hoặc chữ ký timestamp; (30) có, quyền từ chối là expected; (31) node quyền hạ tầng khác workload quyền ứng dụng; (32) có thể nếu trust chỉ nhìn iss/sub/aud và namespace ownership không đổi; (33) kubelet kéo image so với app gọi cloud; (34) incident, redact/thu hồi/rotate theo quyền và audit; (35) quan sát workload qua nhiều chu kỳ TTL và cloud STS/error metrics; (36) process vẫn có thể đọc token cấp cho nó; (37) khi chỉ cần cloud API, không cần quyền Kubernetes API; (38) issuer/JWKS/trust/audience, Pod refresh, IAM audit, regression tests; (39) có thể dùng sai principal hoặc quyền rộng hơn cần; (40) không, cần association, agent, IAM trust/SDK và migration test.

## Tổng kết

**Workload identity là cách liên kết danh tính của ứng dụng trong Kubernetes với danh tính ở cloud mà không phải nhúng access key dài hạn vào Pod.** Cơ chế thường dựa trên ServiceAccount, bằng chứng identity ngắn hạn, kiểm chứng `issuer/subject/audience/expiration` hoặc association/agent tương ứng, rồi cấp cloud credentials với IAM permissions được giới hạn. **Kubernetes RBAC và cloud IAM là hai hệ authorization độc lập**, cần được thiết kế và kiểm toán riêng.

Trong vận hành, điều quan trọng nhất là **ràng buộc đúng workload và đúng tài nguyên**: ServiceAccount riêng theo namespace, trust đúng issuer/subject/audience, cloud role tối thiểu, SDK refresh đúng, không có static credential fallback và egress cần thiết tới identity endpoint/cloud API. GKE WIF for GKE, EKS IRSA, EKS Pod Identity và AKS Microsoft Entra Workload ID đều phục vụ mục tiêu này nhưng **khác về cấu hình và đường cấp credentials**.

Một Pod Ready, một annotation ServiceAccount hoặc một API request thành công **chưa chứng minh cloud identity hoạt động an toàn**. Hãy kiểm tra **Pod/KSA → token projection/agent → federation trust → cloud principal thực tế → IAM authorization → audit/refresh**, thử cả request được phép và bị từ chối, không bao giờ hiển thị token thật trong quá trình chẩn đoán. Chỉ khi toàn bộ chuỗi đó được chứng minh, workload identity mới giảm đáng kể rủi ro credentials đồng thời giữ được khả năng triển khai, autoscaling và khắc phục sự cố trên cluster một cách an toàn.

