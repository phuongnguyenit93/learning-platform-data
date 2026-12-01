# Cấp danh tính, kết nối và quyền sử dụng tài nguyên cho ứng dụng

> **Chương:** Dịch vụ phụ trợ  
> **Bối cảnh:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform (IDP) như một sản phẩm nội bộ để lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua golden path; tích hợp service catalog, template, self-service API, guardrail, vận hành và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Cấp đúng danh tính workload, thiết lập kết nối và quyền tối thiểu cho ứng dụng sử dụng database, cache, hàng đợi, object storage và các dịch vụ phụ trợ khác; quản lý quyền đó an toàn suốt vòng đời tài nguyên.

## Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

1. Phân biệt **xác thực (authentication)**, **phân quyền (authorization)**, **quyền mạng (network connectivity)** và **service binding**, không coi các khái niệm này có thể thay thế nhau.
2. Tách danh tính **developer**, **IDP control plane**, **workflow provisioning**, **workload runtime** và **resource provider**; xác định đúng trust boundary.
3. Thiết kế danh tính cho workload theo nguyên tắc least privilege, identity federation, token ngắn hạn và ràng buộc rõ với application/service owner.
4. Định nghĩa hợp đồng self-service để một ứng dụng yêu cầu quyền sử dụng database/cache/queue/bucket mà không phải xin credential quản trị hoặc tự cấu hình mạng bằng tay.
5. Thực thi chính sách theo subject, action, resource, environment, team, phân loại dữ liệu và scope; phân biệt default, hạn mức, policy denial và yêu cầu ngoài phạm vi hỗ trợ.
6. Thiết kế các bước cấp binding qua IAM, network, DNS/TLS, secret/identity reference và kiểm tra kết nối thực đến trạng thái READY.
7. Áp dụng các mẫu hình phù hợp trên Kubernetes và cloud mà không gắn cứng ứng dụng vào một provider hoặc giả định mọi hệ thống hỗ trợ cùng cơ chế IAM.
8. Quản lý rotation, refresh token, thu hồi quyền, đổi owner, nâng cấp, migration, break-glass và xóa tài nguyên theo audit và vòng đời.
9. Xử lý lỗi một phần, timeout, IAM propagation, idempotency, reconciliation và tránh cấp trùng quyền.
10. Đo thời gian đến kết nối thành công, tỷ lệ self-service, lỗi IAM/network và các guardrail về rò rỉ credential, quyền thừa và tài nguyên không có owner.

## 1. Bài toán: tài nguyên đã tạo nhưng ứng dụng chưa thể dùng

Giả sử một lập trình viên tạo service **order-api** qua software template của IDP. Golden path cấp PostgreSQL để lưu đơn hàng, cache để giảm độ trễ, queue để gửi email và bucket private để lưu hóa đơn.

Provisioning trả rằng cả bốn resource đã tồn tại. Tuy vậy, order-api vẫn thất bại:

- Database có endpoint nhưng workload không có tài khoản/role hoặc không vào được mạng private.
- Cache yêu cầu TLS/authentication, trong khi ứng dụng đang dùng endpoint hoặc credential sai.
- Queue tồn tại nhưng producer chưa được cấp quyền publish; consumer bị thiếu quyền receive/ack.
- Bucket private nhưng role gắn vào ứng dụng chưa được phép ghi đúng prefix.
- Credential được gửi qua chat để “sửa nhanh”, gây rủi ro lâu dài.
- IAM policy đã cập nhật nhưng token cũ hoặc connection pool chưa nhận quyền mới.
- Catalog ghi service đã READY trong khi không có kiểm tra truy cập từ đúng identity ứng dụng.

Đây không chỉ là lỗi cấu hình đơn lẻ. Nó cho thấy năng lực **cấp tài nguyên** và năng lực **cấp quyền sử dụng tài nguyên** là hai phần khác nhau của sản phẩm nền tảng.

**Kết quả đúng của golden path:** Ứng dụng có thể truy cập **chính xác tài nguyên được phép**, với **quyền cần thiết**, qua **đường kết nối được kiểm soát**, có **bằng chứng trạng thái** và một **vòng đời thu hồi** rõ ràng.

### 1.1. Điều kiện cần để ứng dụng dùng được resource

Một access path chỉ thực sự sử dụng được khi đồng thời đáp ứng:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Identity** | Hệ thống có nhận biết đúng workload không? | order-api có danh tính workload riêng |
| **Trust** | Bên cấp quyền có tin nguồn danh tính và các claim không? | Issuer, subject, audience được kiểm tra |
| **Authorization** | Workload được làm hành động gì trên resource nào? | Chỉ đọc/ghi schema của order-api |
| **Connectivity** | Workload có đường mạng tới endpoint không? | Private DNS, route, egress/network policy |
| **Transport** | Kết nối có được bảo vệ và xác minh server không? | TLS, certificate chain, hostname verification |
| **Binding/configuration** | Ứng dụng biết resource reference/endpoint và cách lấy credential hợp lệ không? | Workload identity + endpoint reference |
| **Readiness** | Đã kiểm tra bằng đúng ngữ cảnh hay chỉ thấy provider available? | Probe tối thiểu qua app identity |
| **Lifecycle** | Khi đổi quyền/xóa app, access có được cập nhật và thu hồi không? | Reconcile IAM, revoke, remove binding |

Có network access **không có nghĩa** có quyền truy cập dữ liệu. Có IAM permission **không có nghĩa** DNS/route/TLS hoạt động. Và có cả hai vẫn chưa chứng minh SDK/driver ứng dụng dùng được cơ chế xác thực tương ứng.

### 1.2. Ba lớp không được đánh đồng

- **Authentication (Authn):** Xác nhận ai đang gọi; ví dụ token chứng minh danh tính của service account.
- **Authorization (Authz):** Quyết định danh tính đã xác thực có được thực hiện hành động trên resource trong ngữ cảnh nhất định không.
- **Connectivity:** Có thể đi tới endpoint qua mạng và thiết lập transport phù hợp.

Service binding liên kết các lớp trên với một **consumer/application** cụ thể, không chỉ lưu một chuỗi kết nối.

## 2. Danh tính con người và danh tính máy phải tách biệt

Một lập trình viên có quyền tạo database **không đồng nghĩa** mọi ứng dụng của họ được quyền quản trị database đó.

Các chủ thể cần phân biệt:

| Principal/Actor | Việc được phép | Việc không nên mặc định |
| --- | --- | --- |
| **Developer / human user** | Gửi self-service request trong quyền team | Nhận database admin password để dùng khi runtime |
| **IDP API/control plane** | Xác thực request, kiểm tra policy, điều phối quy trình | Được truy cập mọi dữ liệu nghiệp vụ |
| **Provisioning automation identity** | Tạo/đổi resource trong phạm vi đã phê duyệt | Dùng trực tiếp làm identity của ứng dụng |
| **Application workload identity** | Connect/read/write/publish theo binding | Create IAM roles, xóa mọi resource, cấp quyền cho app khác |
| **Operations/on-call identity** | Diagnose/restore theo quyền, audit và tình huống | Truy cập dữ liệu tùy ý ngoài phạm vi công việc |
| **Resource provider identity/service** | Thực thi API/quản lý tài nguyên theo dịch vụ | Bỏ qua tenant isolation hoặc audit |

### 2.1. Tách control plane và data plane

**Control plane** quyết định ai được cấp tài nguyên và tạo binding; **data plane** là nơi ứng dụng dùng resource trong runtime.

~~~mermaid
flowchart TB
    Dev["Developer SSO identity"] --> Portal["Portal / CLI / API"]
    Portal --> Policy["Authn/Authz, offering scope, policy"]
    Policy --> Workflow["IDP provisioning workflow"]
    Workflow --> Admin["Scoped provisioning identity"]
    Admin --> Provider["Provider APIs + resource IAM"]

    App["order-api workload identity"] --> Token["Federated identity / token broker"]
    Token --> Access["Short-lived scoped credential or direct identity"]
    Access --> Network["Private DNS / route / TLS"]
    Network --> Resource["DB / Cache / Queue / Bucket"]
    Provider --> Resource
    Workflow --> Binding["Service binding + catalog reference"]
    Binding -. "References and scope" .-> App
~~~

Không nên đặt runtime của order-api phụ thuộc trực tiếp vào việc IDP portal đang online. IDP cần quản lý **cấp quyền và vòng đời**, còn khi ứng dụng chạy, đường nhận token/kết nối phải dựa trên những hệ thống danh tính và provider đáp ứng độ tin cậy đã cam kết.

### 2.2. Confused deputy: nguy cơ dùng quyền nền tảng thay người khác

Một service IDP có quyền tạo IAM policy cho nhiều team. Nếu API chỉ tin tham số ownerTeam do client gửi, developer của team A có thể thử yêu cầu cấp quyền cho workload của team B.

Để ngăn kiểu lạm dụng **confused deputy**:

1. Xác thực actor từ nguồn đáng tin (SSO/token), không tin tên team tự nhập.
2. Xác minh actor được phép quản lý application/owner theo registry.
3. Kiểm tra requester, target workload, target resource và action cùng một lần.
4. Giới hạn quyền automation của IDP, không cấp quyền quản trị toàn tổ chức nếu không cần.
5. Ràng buộc request ID, policy version, owner và approval.
6. Kiểm tra lại tại điểm thực thi IAM/provider; không dựa duy nhất vào frontend.

## 3. Nguyên tắc thiết kế danh tính workload

Một identity nên đại diện cho **một ứng dụng hoặc một workload có trách nhiệm xác định**, không đại diện mơ hồ cho toàn bộ nhóm hay toàn namespace.

### 3.1. Tiêu chí của identity tốt

- **Duy nhất trong phạm vi đáng tin:** phân biệt order-api dev với order-api production.
- **Có owner:** liên kết service catalog/application team và điểm liên hệ.
- **Có audience/scope:** credential chỉ có ý nghĩa với hệ thống đích được phép.
- **Ngắn hạn khi có thể:** giảm thời gian khai thác khi token bị lộ.
- **Có thể thu hồi/rotate:** khi app bị xâm phạm hoặc dịch vụ retired.
- **Có bằng chứng:** ai tạo binding, policy nào và quyền nào được cấp.
- **Có giới hạn môi trường:** tránh dùng identity dev để truy cập resource production.
- **Không chứa thông tin nhạy cảm không cần thiết** trong tên/claims được phát tán.

### 3.2. Ba cách phổ biến để chứng minh workload identity

| Cách | Ý tưởng | Ưu điểm | Lưu ý |
| --- | --- | --- | --- |
| **Static credential được quản lý** | Secret/password/API key lưu trong secret manager, được workload lấy qua cơ chế được phép | Phù hợp hệ thống cũ chưa hỗ trợ federation | Rotation, scope, lifetime và rủi ro lộ secret |
| **Workload identity federation** | Workload trình token từ issuer đáng tin; bên nhận/STS đổi lấy quyền hoặc credential ngắn hạn | Tránh lưu access key lâu dài, ràng buộc claims | Trust policy, issuer, audience, subject và refresh |
| **Platform-native identity** | Runtime/provider cấp danh tính theo service/workload | Tích hợp tốt và có thể tránh quản lý password | Vendor/runtime-specific, không áp dụng cho mọi resource |

Không phải database hoặc cache nào cũng xác thực trực tiếp bằng token OIDC/IAM. Một mô hình federation có thể dùng để **truy cập secret manager**, sau đó lấy credential database xoay vòng. Cần công bố cơ chế thực tế thay vì gọi chung mọi trường hợp là “passwordless”.

### 3.3. Đặt identity theo workload thay vì dùng chung

Ví dụ cách đặt tên logic:

| Workload | Environment | Logical identity |
| --- | --- | --- |
| order-api | dev | workload/team-orders/order-api/dev |
| order-worker | dev | workload/team-orders/order-worker/dev |
| order-api | production | workload/team-orders/order-api/production |
| billing-job | production | workload/team-billing/billing-job/production |

order-api có thể cần quyền đọc/ghi đơn hàng, trong khi order-worker chỉ cần nhận queue và gửi email. Nếu cả hai dùng chung một role quyền cao, sự cố ở worker có thể lan sang dữ liệu đơn hàng.

**Không nên dùng account mặc định toàn namespace cho mọi workload** chỉ vì dễ cấu hình. Một namespace có thể chứa workload với quyền và mức rủi ro khác nhau.

## 4. Federation và token ngắn hạn

Với một hệ thống federation, bên cung cấp danh tính ban đầu (issuer) xác nhận workload; bên được tin cậy kiểm tra token/claims trước khi cấp quyền đến resource.

### 4.1. Các khái niệm cốt lõi

- **Issuer (iss):** hệ thống phát hành token đáng tin.
- **Subject (sub):** danh tính workload được khẳng định.
- **Audience (aud):** token dành cho bên nhận nào, tránh sử dụng token sai mục đích.
- **Issued at / expiry:** thời điểm phát và hết hạn.
- **Signature and key rotation:** xác minh token không bị sửa và khóa còn hợp lệ.
- **Trust policy:** bên nhận chỉ chấp nhận issuer/subject/audience/claim combinations đã cho phép.
- **Role/policy binding:** mapping workload identity đến quyền sử dụng tài nguyên.
- **STS hoặc token exchange:** cơ chế cấp credential khác dựa trên chứng cứ danh tính, khi provider hỗ trợ.

**Token hợp lệ về chữ ký chưa đủ.** Nếu token của workload A có thể dùng để nhận quyền của workload B vì trust policy khớp quá rộng, hệ thống vẫn không an toàn.

### 4.2. Sơ đồ trao đổi danh tính

~~~mermaid
sequenceDiagram
    participant App as Workload order-api
    participant Iss as Trusted workload issuer
    participant Broker as Federation / STS
    participant IAM as IAM policy
    participant DB as Data resource
    App->>Iss: Yêu cầu chứng thực workload
    Iss-->>App: Token ngắn hạn với iss/sub/aud/exp
    App->>Broker: Trình token đúng audience
    Broker->>IAM: Xác minh issuer, subject, audience, role trust
    alt Trust và quyền hợp lệ
      IAM-->>Broker: Allow scoped role
      Broker-->>App: Credential có thời hạn
      App->>DB: TLS + authenticate + authorized action
      DB-->>App: Response theo quyền resource
    else Không hợp lệ
      IAM-->>Broker: Deny
      Broker-->>App: Refuse + audit
    end
~~~

Sơ đồ mang tính khái niệm: một số provider hợp nhất các bước thành API riêng; một số resource vẫn cần database user hoặc secret do chính sách engine quản lý. Không áp một sequence duy nhất lên mọi công nghệ.

### 4.3. Sai cấu hình trust thường gặp

| Sai sót | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Chấp nhận mọi subject của issuer | Workload khác có thể mạo nhận role quá rộng | Match subject cụ thể, namespace/service account và môi trường |
| Không kiểm tra audience | Token cho dịch vụ khác có thể bị dùng sai | Audience ràng buộc với bên nhận |
| Token có lifetime dài | Tăng thời gian lạm dụng khi lộ | Short-lived token, rotate, renew |
| Trust dùng chung dev/prod | Dev có khả năng chạm production | Boundary theo account/project, identity và policy |
| Cấp role admin thay vì action cụ thể | Blast radius lớn khi app bị xâm phạm | Least privilege theo resource/action |
| Không kiểm tra nguồn token qua TLS/chữ ký | Giả mạo identity | Trust anchor, JWKS/certificate và cấu hình xác minh |
| Không ghi audit đổi policy | Khó truy trách nhiệm | Versioned policy, actor và change event |

### 4.4. Refresh và token expiration là một phần của reliability

Khi token hết hạn, application SDK/sidecar phải có đường refresh phù hợp với runtime. Nếu không, mọi app có thể mất quyền sau một giờ dù resource vẫn healthy.

Cần thiết kế:

1. Credential lifetime và thời gian làm mới trước expiry.
2. Cách SDK lấy credential mới không phải restart toàn bộ ứng dụng khi không cần.
3. Retry/backoff hợp lý khi issuer hoặc STS tạm gián đoạn.
4. Clock skew và kiểm tra thời gian token.
5. Revocation/trust change và các token còn hiệu lực.
6. Connection pool đã mở có cần reconnect khi credential hoặc role đổi không.
7. Telemetry phân biệt lỗi token expired, permission denied và network timeout.

Không tăng token lifetime vô hạn chỉ để che vấn đề refresh.

## 5. Kubernetes ServiceAccount và runtime identity

Trên Kubernetes, **ServiceAccount** là danh tính ở cấp Kubernetes API cho workload/pod. Cloud workload identity hoặc service-to-resource authentication có thể dựa trên ServiceAccount cùng token/binding bổ sung, tùy runtime và provider.

### 5.1. Không nhầm ServiceAccount với quyền cloud

Khai báo ServiceAccount **không tự cấp quyền tới PostgreSQL, queue hoặc bucket**. Quyền cloud/provider phụ thuộc federation/trust mapping hoặc cơ chế identity tương ứng; quyền database còn phụ thuộc chính hệ thống dữ liệu.

~~~yaml
# Kubernetes manifest minh họa, chưa chứa cấu hình provider federation.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: team-orders-dev
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: team-orders-dev
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      serviceAccountName: order-api
      containers:
        - name: app
          image: registry.example.org/orders/order-api:sample
          env:
            - name: DB_ENDPOINT_REF
              value: "internal/db-orders-dev"
~~~

Ví dụ cố ý tắt auto-mount token Kubernetes vì ứng dụng ở cấu hình này chưa cần gọi Kubernetes API. **Nếu dùng cloud identity federation dựa trên token ServiceAccount, phải có cơ chế cấp projected token đúng audience được kiểm soát**; không thể vừa tắt mọi token vừa giả định SDK cloud vẫn dùng được. Chính xác cần cấu hình gì phụ thuộc cluster/provider.

### 5.2. Projected token theo audience

Một thiết kế workload identity có thể sử dụng token dự kiến cho một service account và **audience riêng**. Token nên:

- Được cấp cho đúng workload/pod theo cơ chế runtime.
- Có lifetime ngắn và cách refresh.
- Không đi vào image hoặc Git repository.
- Chỉ được bên nhận tin khi trust claims đúng.
- Được mount/truy cập theo phạm vi cần thiết.
- Không dùng một bearer token có audience rộng cho nhiều service không liên quan.

Ví dụ minh họa nguyên tắc projected token trong Pod (không phải cấu hình hoàn chỉnh của một cloud integration):

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: order-api-identity-demo
  namespace: team-orders-dev
spec:
  serviceAccountName: order-api
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.org/orders/order-api:sample
      volumeMounts:
        - name: workload-token
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: workload-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: "resource-federation.example.org"
              expirationSeconds: 3600
~~~

Đây là cú pháp minh họa một token do Kubernetes cấp; cần cấu hình trust phía nhận, quyền resource và SDK/token exchange tương ứng. Không nên sao chép vào production mà không kiểm tra threat model và yêu cầu của provider.

### 5.3. Phân biệt Kubernetes RBAC và dữ liệu ứng dụng

- **Kubernetes RBAC:** quyết định pod/controller có thể gọi các hành động lên Kubernetes API như xem/configure resource nào.
- **Cloud IAM:** quyết định danh tính có thể dùng cloud API/resource nào.
- **Database grants:** quyết định connect, query, update/schema operation ở database.
- **NetworkPolicy/CNI:** quyết định những luồng mạng nào được phép (khi nền tảng mạng có thực thi tương ứng).
- **Application authorization:** quyết định người dùng nghiệp vụ nào được truy xuất một đơn hàng/hóa đơn.

Một RoleBinding Kubernetes cho quyền đọc Pod **không tự tạo** quyền SQL SELECT hay ghi object. Ngược lại, workload có SQL privileges vẫn không nhất thiết cần quyền gọi Kubernetes API.

## 6. Resource identity và quyền theo hành động

Một binding tốt phải xác định được bộ:

\[
\text{Allow} = f(\text{subject}, \text{action}, \text{resource}, \text{context}, \text{policy})
\]

Trong đó:

- **Subject:** identity của workload hoặc caller.
- **Action:** connect, select, insert, publish, consume, read object, delete object...
- **Resource:** database/schema/table, queue, topic, bucket/prefix, cache namespace...
- **Context:** environment, region, service/team ownership, data classification, TTL, network profile.
- **Policy:** quy tắc đang có hiệu lực, bao gồm hard guardrail và ngoại lệ được phép.

### 6.1. RBAC và ABAC trong IDP

**RBAC (Role-Based Access Control)** gom quyền theo role, ví dụ db-reader/db-writer hoặc queue-producer/consumer.

**ABAC (Attribute-Based Access Control)** xét thuộc tính identity, resource và context, ví dụ ownerTeam khớp với resource, environment=dev, dataClass được phép.

Thực tế nhiều hệ thống kết hợp cả hai:

1. Developer có role được tạo resource ở environment nhất định.
2. IDP kiểm tra ownerTeam và entitlement.
3. Workload nhận một role quyền cụ thể trên đúng resource.
4. Provider/database dùng IAM, ACL hoặc grants để thực thi.
5. Hệ thống lưu approval và thời hạn khi quyền nhạy cảm.

### 6.2. Ma trận hành động minh họa

| Resource | Consumer identity | Quyền cần thiết | Quyền không mặc định |
| --- | --- | --- | --- |
| PostgreSQL orders | order-api | Connect, đọc/ghi schema ứng dụng | SUPERUSER, CREATE ROLE, DROP DATABASE |
| PostgreSQL orders | reporting-job | Connect, SELECT vào bảng/role được cấp | INSERT/UPDATE vào nghiệp vụ |
| Cache product | product-api | Đọc/ghi key-space đã phân | Quản trị cluster, flush all |
| Queue email | order-api | Publish vào email-job queue | Consume/ack và quản trị mọi queue |
| Queue email | email-worker | Receive/ack của email-job queue | Publish topic khác hoặc xóa broker |
| Object invoices | invoice-service | Write/read prefix thuộc service | List/modify mọi bucket trong account |
| Object invoices | audit-reader | Read object thuộc scope audit | Write/delete, đổi encryption policy |

Đừng buộc ứng dụng có quyền quản trị để tự tạo schema hoặc queue khi runtime không cần. Nếu migration thực sự đòi quyền cao hơn, có thể tạo **identity migration riêng** trong CI/CD và thu hồi sau công việc hoặc giới hạn nó theo schema và approval.

## 7. Cấp quyền không chỉ là kiểm tra người tạo resource

Giả sử developer của team-orders tạo PostgreSQL instance. Việc tạo thành công không tự đồng nghĩa order-api được phép đọc dữ liệu. Cần ba hành động có trách nhiệm riêng:

1. **Create instance:** Actor có quyền tạo resource trong offering.
2. **Create binding:** Actor/automation có quyền gắn workload thuộc owner/team hợp lệ với instance.
3. **Use instance:** Runtime workload có identity được provider/database xác thực và được cấp hành động đúng.

Tách các bước giúp chặn tình huống một developer có quyền tạo instance nhưng cố gắng ràng buộc workload khác hoặc gắn quyền production vượt scope.

### 7.1. Precondition cho việc tạo binding

Trước khi cấp một binding:

- Resource tồn tại và thuộc offering/environment cho phép.
- Consumer service đã đăng ký và owner đáng tin.
- Người yêu cầu được quyền thao tác trên cả consumer và resource, hoặc có approval hợp lệ.
- Workload identity được xác minh là thuộc service/environment.
- Requested permissions nằm trong danh sách action được offering hỗ trợ.
- Network profile và data classification cho phép đường kết nối.
- Không có conflict với quyền đã cấp, quota, chính sách separation of duties.
- Có cơ chế revoke/rotate/audit cho vòng đời sau khi bind.

### 7.2. Ví dụ: quyền developer khác quyền runtime

| Quyết định | Chủ thể | Câu hỏi |
| --- | --- | --- |
| Tạo database dev | Developer → IDP API | Developer thuộc team-orders và có quyền tạo trong quota? |
| Gắn database với order-api | IDP workflow | Application và resource cùng owner, environment và policy? |
| Cấp database role | IAM/DB provisioning | Quyền gì cần thiết cho order-api ở schema nào? |
| Runtime kết nối | order-api identity | Token/secret/TLS và DB privileges hợp lệ? |
| Audit thay đổi | Operations / Security | Có ai nâng quyền hoặc xoá binding trái chính sách không? |

Không dùng một user database do developer sở hữu làm runtime credential nếu điều đó gây khó kiểm soát quyền khi developer chuyển team.

## 8. Kết nối mạng: DNS, route, firewall và TLS

Danh tính chỉ giải quyết **ai** được phép; để sử dụng resource, ứng dụng còn cần **đường kết nối** thích hợp.

### 8.1. Thành phần của đường kết nối

| Thành phần | Câu hỏi quan trọng |
| --- | --- |
| Endpoint/service discovery | Workload lấy hostname/IP/port nào? |
| DNS resolution | DNS trong môi trường nguồn có giải được tên private? |
| Route/peering/private endpoint | Có đường đi thật tới vùng/account của resource? |
| Network policy/security groups/firewall | Egress/ingress có cho phép đúng nguồn và đích? |
| Proxy/service mesh nếu có | Có can thiệp mTLS, identity hoặc port không? |
| TLS/client verification | Có xác minh certificate/server name hoặc mTLS đúng không? |
| Provider ACL/IAM | Đã qua mạng rồi có quyền action theo identity không? |
| Timeout/retry | Lỗi kết nối được giới hạn và nhận diện như thế nào? |

Một database không thể coi là private chỉ vì địa chỉ được đặt tên “internal”. Cần xác minh mạng và policy provider thực sự không tạo đường public ngoài ý định.

### 8.2. Nguyên tắc least-privilege cho mạng

- Chỉ mở egress tới resource/port và environment cần thiết.
- Giới hạn ingress theo nguồn đáng tin và phạm vi tenant.
- Không sử dụng wildcard tới mọi database hoặc mọi subnet vì để “tránh lỗi”.
- Giữ phân tách dev/test và production theo kiến trúc tổ chức.
- Không cho một workload dùng mạng private của workload khác làm đường vòng vượt quyền.
- Hạn chế mở port quản trị cho application runtime.
- Có đường kiểm tra mạng từ đúng runtime, không chỉ từ laptop engineer.

### 8.3. Kubernetes NetworkPolicy cần CNI thực thi

Một NetworkPolicy chỉ có tác dụng nếu triển khai mạng/CNI của cluster hỗ trợ và thực thi các policy liên quan; các môi trường cũng có thể dùng service mesh, cloud firewall hoặc network controls khác.

Ví dụ minh họa ý tưởng **egress allow-list** cho ứng dụng (không phải policy hoàn chỉnh cho production):

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-api-egress-db
  namespace: team-orders-dev
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 10.30.0.0/24
      ports:
        - protocol: TCP
          port: 5432
~~~

**Giới hạn của ví dụ:** Đây là một allow-rule với IP CIDR giả định. Nếu là policy egress duy nhất áp cho Pod, DNS, OIDC/STS, secret manager, telemetry hoặc các kết nối khác có thể bị chặn. CIDR không chứng minh danh tính của database và có thể thay đổi theo kiến trúc; nên dùng endpoint/policy được nền tảng quản lý khi có thể. Cũng cần network-level isolation ở phía database.

### 8.4. TLS và xác minh server

Không chỉ bật một biến “ssl=true”. Kết nối phải phù hợp chính sách:

- Dùng transport encryption tới provider/backend.
- Xác minh certificate chain và hostname/server identity.
- Quản lý CA trust hoặc secret/mTLS client certificate nếu cần.
- Theo dõi certificate expiry và rotation.
- Không tắt xác minh TLS để sửa lỗi cấp phát.
- Tránh ghi connection string có password vào log, tracing hoặc error report.

Nếu dùng mTLS qua service mesh, vẫn cần xem resource backend có yêu cầu TLS hoặc IAM/database auth riêng không. “Mesh đã mã hóa” không tự thay quyền ứng dụng.

## 9. Service binding là hợp đồng nối consumer với resource

**Service binding** mô tả cách một application identity được kết nối tới một resource theo quyền và scope đã xác định. Nó khác **service offering** (gói có thể tạo) và **service instance** (resource đã tồn tại).

Một binding cần ít nhất:

| Trường | Ý nghĩa |
| --- | --- |
| Binding ID/version | Định danh và khả năng reconcile |
| Consumer service / workload ID | Ứng dụng nào được quyền dùng |
| Consumer identity | Identity ở runtime, environment |
| Resource ID/offering | Resource cụ thể, không chỉ loại dịch vụ |
| Permission set | Action/resource scope, ví dụ DB read-write app schema |
| Network profile | Nguồn/đích, route/private endpoint |
| Credential/identity reference | Cách lấy credential, không nhất thiết là password |
| Connection references | Endpoint/port/protocol hoặc secret ref phù hợp |
| Status/condition | PENDING/BOUND/FAILED/REVOKED và lý do |
| Owner/approval/policy version | Quyền và trách nhiệm đã được kiểm tra |
| Lifecycle | Rebind, rotate, revoke, delete |
| Audit | Ai yêu cầu, khi nào, kết quả và thay đổi |

### 9.1. Schema YAML khái niệm

~~~yaml
# Đây là mô hình minh họa, không phải Kubernetes CRD có sẵn.
apiVersion: platform.example.org/v1
kind: PlatformServiceBinding
metadata:
  name: order-api-postgres-dev
  ownerTeam: team-orders
spec:
  consumer:
    serviceId: order-api
    environment: dev
    identityRef: workload/team-orders/order-api/dev
  target:
    offeringId: postgresql-dev-standard
    instanceRef: db-orders-dev-01
  requestedPermissions:
    - connect
    - read-write-application-schema
  network:
    profile: private-dev
    destinationRef: internal/db-orders-dev-01
  access:
    type: federated-or-managed-credential
    credentialReference: secrets/team-orders/db-orders-app
    tls: required
  lifecycle:
    revokeWithConsumer: true
    revokeWithResource: true
  status:
    phase: PENDING
~~~

YAML trên minh họa thông tin contract, **không khẳng định** một provider cụ thể hỗ trợ quyền “read-write-application-schema” như một action IAM duy nhất. Adapter phải ánh xạ sang DB roles/grants, cloud IAM và network controls thực tế.

### 9.2. Binding không nên chứa giá trị secret

Sai:

~~~text
IDP tạo DB -> in mật khẩu admin ra CI log
-> developer chép vào chat
-> commit CONNECTION_STRING vào repo
-> mọi pod dùng chung credential lâu dài
~~~

Đúng hơn:

~~~text
IDP tạo resource và scoped role
-> lưu secret ngắn hạn/rotate được nếu engine cần password
-> cấp secret reference hoặc workload federation
-> ứng dụng nhận theo identity được phép
-> kiểm tra kết nối
-> audit và hỗ trợ revoke khi không còn dùng
~~~

**Secret reference cũng cần được phân quyền**; tránh suy rằng mọi người nhìn thấy đường dẫn secret thì an toàn tuyệt đối. Metadata có thể tiết lộ tên tài nguyên hoặc cấu trúc nội bộ, nên API/catalog cần áp quyền đọc.

### 9.3. Binding có thể dùng resource đã tồn tại

Không phải mọi ứng dụng cần tạo resource mới. Ví dụ nhóm analytics cần **read-only binding** vào reporting database đã có owner.

Quy trình phải xác nhận:

- Ai sở hữu database và có quyền chấp thuận consumer mới?
- Dữ liệu thuộc class nào, có phù hợp tenant/region không?
- Có quyền SELECT ở schema/bảng nào?
- Cần network path nào, có thể dùng endpoint read replica không?
- Quyền có thời hạn hay phải review định kỳ?
- Ai chịu trách nhiệm khi database schema đổi hoặc consumer gây tải lớn?

**Tạo binding** là một sản phẩm self-service quan trọng ngang với **tạo instance**.

## 10. Mô hình quyền riêng cho database

Database có thể xác thực bằng database username/password, IAM database authentication, client certificate hoặc cơ chế khác tùy engine và provider. Không mặc định engine nào cũng chấp nhận JWT của pod trực tiếp.

### 10.1. Phân quyền theo vai trò công việc

| Vai trò logic | Công việc | Quyền nên có |
| --- | --- | --- |
| **Application runtime** | Đọc/ghi bản ghi nghiệp vụ | Connect và DML trên schema/tables thuộc scope |
| **Migration job** | Thay đổi schema | DDL theo scope được phê duyệt, không dùng role admin nếu tránh được |
| **Read-only reporting** | Truy vấn báo cáo | SELECT trên views/tables được phép |
| **DB operator** | Backup/restore/tuning/incident | Quyền quản trị được kiểm soát và audit |
| **Provisioner** | Create/modify database resource | Provider IAM riêng, không dùng trong runtime |

### 10.2. Ví dụ GRANT trong PostgreSQL

Ví dụ minh họa cấu trúc quyền SQL; cần điều chỉnh theo quyền, schema owner, phiên bản engine và quy tắc tổ chức:

~~~sql
-- Chỉ minh họa; role cần được tạo và quản lý riêng.
GRANT CONNECT ON DATABASE orders TO order_app_runtime;
GRANT USAGE ON SCHEMA app TO order_app_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
  ON ALL TABLES IN SCHEMA app TO order_app_runtime;

GRANT USAGE, SELECT
  ON ALL SEQUENCES IN SCHEMA app TO order_app_runtime;

-- Quyền cho đối tượng được tạo sau này phải do role tạo đối tượng
-- hoặc role thích hợp thực thi; không tự áp cho mọi owner.
ALTER DEFAULT PRIVILEGES FOR ROLE order_schema_owner IN SCHEMA app
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO order_app_runtime;
~~~

**Lưu ý an toàn:** GRANT trên các bảng hiện có khác với quyền mặc định cho bảng mới. PostgreSQL default privileges phụ thuộc **role tạo đối tượng**, không chỉ tên schema; sequence permissions cũng cần xem xét. Tổ chức cần bảo đảm role app không có quyền tạo extension, quản trị role, xóa database hoặc truy cập schema khác nếu không được phép.

### 10.3. Không dùng admin role để tránh lỗi permission

Nếu một migration cần DDL mà runtime chỉ có DML:

- Chạy migration bằng một identity/pipeline chuyên trách với quyền DDL giới hạn.
- Tách DDL job khỏi application runtime.
- Có review, backup/migration plan và đường rollback theo dữ liệu.
- Không cấp SUPERUSER lâu dài cho runtime để một deployment “chạy cho nhanh”.

### 10.4. Kết nối database đúng ngữ cảnh

Một READY check nên dùng identity hoặc credential **tương đương quyền ứng dụng**, thực hiện thao tác probe an toàn trong schema/DB được phép, kết nối bằng TLS và kiểm tra hostname.

Test bằng DB admin từ bastion có thể pass trong khi ứng dụng bị chặn vì network policy hoặc thiếu role. Như vậy không phải bằng chứng READY đối với consumer.

## 11. Cache: quyền thao tác và giới hạn dữ liệu

Cache thường vận hành qua protocol/client riêng, có thể hỗ trợ username/password, ACL hoặc IAM integration tùy engine/provider.

### 11.1. Mô hình quyền cache

- Ứng dụng được phép GET/SET trên key space liên quan.
- Không mặc định cho lệnh thay đổi config, FLUSHALL hoặc quản trị node/cluster.
- Giới hạn endpoint private, transport protection và auth.
- Có size quota, policy TTL/eviction và runtime fallback.
- Nếu nhiều team dùng shared cache, cần tenant isolation đủ mạnh; **key prefix một mình chưa chắc là cơ chế cách ly bảo mật**.
- Khi app đổi owner hoặc retired, revoke credential và dọn key theo chính sách.

### 11.2. Lưu ý về tên miền key và ACL

Một số cache engine hỗ trợ ACL theo key pattern và command, số khác chỉ có quyền ở cấp instance. Vì vậy gói có thể cần **dedicated instance** cho workload nhạy cảm hoặc nhiều tenant không thể cách ly an toàn bằng các primitive hiện có.

Không ghi vào catalog rằng “mọi team chỉ truy cập key prefix của mình” nếu backend thực tế không enforce được điều đó.

### 11.3. Readiness của cache

READY không chỉ là ping endpoint. Với offering có ACL/namespace, nên kiểm tra:

1. App identity truy cập được endpoint qua mạng được phép.
2. TLS/authentication đúng theo tier.
3. Có thể đọc/ghi key kiểm thử trong phạm vi đã cấp.
4. Thao tác bị cấm quan trọng (ví dụ admin/other namespace) bị từ chối trong test không phá hoại.
5. Resource có owner, metric và alert phù hợp.

Phần **đúng đắn của cache invalidation** vẫn thuộc logic ứng dụng, không được hiểu là lợi ích sẵn có của service binding.

## 12. Queue và event stream: quyền producer/consumer khác nhau

Một queue thường cần các hành động publish/send, receive/consume, ack/delete-message và các tác vụ quản trị. Event stream có thêm topic/partition, consumer group và schema access tùy provider.

### 12.1. Hai identity cho hai loại ứng dụng

| Workload | Quyền trên email-jobs | Không mặc định |
| --- | --- | --- |
| order-api | Publish vào queue | Receive/ack, purge, delete queue |
| email-worker | Receive và ack/delete message đã xử lý | Publish vào mọi topic, quản trị broker |
| incident-operator | Xem DLQ/lag và replay có kiểm soát | Sử dụng lâu dài account admin không audit |
| platform-provisioner | Tạo queue/config theo offering | Xử lý email nghiệp vụ |

Producer không cần khả năng xóa message đang chờ của consumer. Worker cũng không cần xóa cả queue.

### 12.2. Ngữ nghĩa xử lý không đến từ IAM

Dù có quyền đúng, message vẫn có thể:

- Được giao lặp khi timeout/visibility window kết thúc.
- Đến khác thứ tự mong đợi.
- Chứa schema version cũ hoặc không tương thích.
- Vào DLQ khi retry nhiều lần.
- Bị tồn lâu khi consumer lag.

Quyền **consume/ack** không chứng minh ứng dụng xử lý “exactly once”. Business handler nên idempotent và có cách quản lý retry/replay.

### 12.3. Kiểm tra quyền ở mức tác vụ

READY của producer binding: có thể publish test message được nhận biết và không bị route tới business consumer ngoài ý định.

READY của consumer binding: có thể receive/ack một message kiểm thử trong môi trường an toàn, không cần quyền delete toàn queue.

Để thử negative authorization, dùng action an toàn hoặc test fixture, không gọi purge/delete resource thật chỉ để chứng minh denial.

## 13. Object storage: quyền theo bucket, prefix và hành động

Object storage thường phân tách quyền list, get, put, delete object và thay đổi policy của bucket/account.

### 13.1. Ma trận quyền minh họa

| Consumer | Resource scope | Quyền |
| --- | --- | --- |
| invoice-writer | Bucket invoice, prefix uploads/team-orders | Put object theo policy |
| invoice-reader | Prefix thuộc owner và data class | Get object theo quyền |
| lifecycle-controller | Đối tượng hết hạn trong scope | Delete theo retention/hold |
| audit-reader | Audit logs hoặc object audit theo policy | Read metadata/log theo quyền |
| bucket-provisioner | Tạo bucket, mã hóa, policy | Control plane riêng, không dùng làm app runtime |

**Prefix không thay thế application authorization.** Nếu nhiều khách hàng của một ứng dụng có file trong cùng bucket, ứng dụng vẫn phải kiểm tra người dùng nghiệp vụ được phép xem file nào.

### 13.2. Presigned URL là một hình thức ủy quyền có thời hạn

Một ứng dụng có thể cấp URL có chữ ký để client tải lên hoặc tải xuống object trực tiếp. Điều kiện:

1. Người dùng đã được ứng dụng xác thực và phân quyền.
2. URL gắn với đúng key/prefix, action, thời hạn và giới hạn khi provider hỗ trợ.
3. Không dùng access key quản trị để ký tùy ý mọi bucket.
4. Không ghi URL còn hiệu lực vào log công khai hoặc chia sẻ ngoài phạm vi.
5. Cân nhắc revoke/khóa nếu URL bị lộ; nhiều URL chỉ hết hiệu lực theo TTL hoặc credential.
6. Kiểm tra file thực tế sau upload và bảo vệ ứng dụng khỏi dữ liệu không tin cậy.

Giá trị chữ ký trao quyền truy cập cho người cầm URL trong điều kiện token còn hợp lệ; **không coi URL này như một liên kết công khai bình thường**.

### 13.3. Binding READY cho bucket

Có thể kiểm tra bucket private, encryption, region, scoped app identity, network/policy access và một cặp put/get/delete trên object test an toàn nếu offering cho phép. Nếu app chỉ cần read-only, không dùng quyền write để test nếu không thuộc contract.

Không xóa object nghiệp vụ để kiểm tra quyền delete; thử với đối tượng có vòng đời kiểm thử riêng.

## 14. Mô hình API: yêu cầu cấp binding cho resource

API self-service nên cho developer diễn đạt **intent** thay vì nhập tên IAM policy, security group, subnet và password.

Ví dụ: “Gắn order-api dev vào db-orders-dev-01 với quyền app-read-write”.

### 14.1. Request giả định

~~~http
POST /v1/service-bindings
Idempotency-Key: bind-order-api-db-dev-01
Content-Type: application/json
Authorization: Bearer <user-credential-from-trusted-client>

{
  "consumerServiceId": "order-api",
  "consumerEnvironment": "dev",
  "resourceId": "db-orders-dev-01",
  "accessProfile": "app-read-write",
  "requestedByTeam": "team-orders"
}
~~~

Đây là API minh họa; không phải định dạng chuẩn của một sản phẩm cụ thể. Token trên chỉ là placeholder. Trong triển khai thật, owner/team của requester phải được kiểm tra từ nguồn đáng tin, không chỉ tin trường requestedByTeam.

### 14.2. Response bất đồng bộ

~~~http
HTTP/1.1 202 Accepted
Location: /v1/binding-requests/br-008
Content-Type: application/json

{
  "bindingRequestId": "br-008",
  "state": "PENDING",
  "consumerServiceId": "order-api",
  "resourceId": "db-orders-dev-01",
  "statusUrl": "/v1/binding-requests/br-008"
}
~~~

**202 Accepted không có nghĩa quyền đã được cấp, network đã mở hoặc app kết nối được.** Đừng dùng trạng thái này làm numerator của metric binding success.

### 14.3. Response READY

~~~json
{
  "bindingRequestId": "br-008",
  "state": "READY",
  "bindingId": "bind-orders-db-dev",
  "consumerIdentity": "workload/team-orders/order-api/dev",
  "resourceId": "db-orders-dev-01",
  "accessProfile": "app-read-write",
  "connection": {
    "endpointReference": "internal/db-orders-dev-01",
    "credentialReference": "secrets/team-orders/orders-db-app",
    "transport": "tls-required"
  },
  "checks": {
    "identityVerified": true,
    "authorizationVerified": true,
    "networkVerified": true,
    "connectionVerified": true
  },
  "policyBundleVersion": "demo-1",
  "operations": {
    "documentationUrl": "https://docs.example.org/bindings/postgresql",
    "supportRoute": "platform-data-help"
  }
}
~~~

Cần bảo vệ bản ghi này theo owner/role; credentialReference không chứa secret nhưng vẫn cần kiểm soát truy cập.

### 14.4. Error response hữu ích

~~~json
{
  "bindingRequestId": "br-008",
  "state": "REJECTED",
  "error": {
    "code": "BINDING_OWNER_MISMATCH",
    "message": "Consumer va resource khong cung owner/approval hop le",
    "retryable": false,
    "policyId": "cross-team-data-access",
    "remediation": "Yeu cau owner resource phe duyet theo quy trinh chia se du lieu"
  }
}
~~~

Báo lỗi không được lộ policy nội bộ nhạy cảm hoặc danh tính/metadata không được phép xem, nhưng nên đủ để người dùng biết **họ cần làm gì tiếp theo**.

## 15. Workflow cấp quyền có thể kiểm chứng và khôi phục

Một binding có thể cần nhiều hệ thống: IAM, provider ACL, DNS/network, secret manager, catalog và workload config. Các bước không có transaction phân tán chung.

### 15.1. Các bước hợp lý

~~~mermaid
flowchart TD
    A["Nhận binding request + idempotency"] --> B["Xác thực caller + quyền quản lý consumer"]
    B --> C["Xác minh instance và resource owner"]
    C --> D["Policy: action, data class, environment, quota"]
    D -->|DENY| X["REJECTED + reason + audit"]
    D -->|ALLOW| E["Tạo/nhận diện workload identity"]
    E --> F["Cấp scoped IAM / DB ACL"]
    F --> G["Thiết lập private network, DNS, TLS profile"]
    G --> H["Secret/credential reference nếu cần"]
    H --> I["Probe bằng consumer context"]
    I -->|PASS| J["READY + binding/catalog + audit"]
    I -->|FAIL| K["FAILED/PENDING + step + remediation"]
    K --> L["Reconcile, safe retry hoặc revoke phần thừa"]
    L --> I
~~~

Sơ đồ khái niệm không có nghĩa retry vô hạn: cần giới hạn, timeout, backoff và đường support. Một resource có thể chưa thực sự nhận quyền do IAM propagation delay; trạng thái PENDING có ý nghĩa cho đến khi kiểm chứng đạt hoặc hết thời hạn.

### 15.2. Idempotency và reconciliation

Giả sử API trả timeout sau khi đã cấp DB role. Client gửi lại cùng request:

1. Kiểm tra idempotency key và payload.
2. Tra binding ID/desired state đã ghi nhận.
3. Đối chiếu IAM/DB grants/network policy thực tế.
4. Nếu quyền đã cấp đúng, tiếp tục bước thiếu và trả trạng thái tương ứng.
5. Nếu policy đã đổi, đánh giá lại theo hợp đồng và ghi decision.
6. Nếu tồn tại quyền rộng hơn mong muốn, không coi đó là success; thu hồi phần thừa theo quy trình.

Không tạo credential, IAM role hoặc ACL trùng mỗi lần người dùng bấm Retry.

### 15.3. Lỗi một phần

| Tình huống | Hành vi đúng |
| --- | --- |
| DB role đã cấp nhưng network mở thất bại | Giữ trạng thái chưa READY; reconcile hoặc thu hồi role thừa khi an toàn |
| Network đã mở nhưng IAM bị từ chối | Không báo READY; đóng đường tạm không cần thiết |
| Secret tạo thành công nhưng không gắn workload | Giữ reference có owner và TTL; xử lý resume/revoke an toàn |
| IAM đã cập nhật nhưng token/connection chưa refresh | Kiểm tra propagation/expiry, hướng reconnect/refresh |
| Catalog ghi READY nhưng provider policy drift | Detect drift, đánh dấu DEGRADED và xử lý |
| Resource bị xóa trong lúc binding | Ngừng/rollback phần cấp quyền, không tạo access orphan |
| Caller mất quyền giữa quá trình | Recheck khi cần, dừng action mới và audit |

Không tự xóa **database chứa dữ liệu** chỉ vì cấp một binding thất bại. Đó là resource lifecycle khác với binding lifecycle.

## 16. Tách provisioning, binding và sử dụng runtime

Một nguyên tắc thiết kế quan trọng là **quyền provisioning không đi vào container ứng dụng**.

### 16.1. Ba contract tách biệt

| Contract | Mục đích | Ví dụ |
| --- | --- | --- |
| **Resource provisioning** | Tạo PostgreSQL instance, queue hoặc bucket | POST data-service instances |
| **Service binding** | Cấp quyền và cấu hình cho một workload | POST service-bindings |
| **Runtime access** | Kết nối, lấy token/secret và thực hiện hành động | SDK DB/queue/object-store client |

Tách chúng giúp một resource phục vụ nhiều app được cấp quyền khác nhau, một app có thể đổi resource hoặc ngừng quyền mà không phải xóa resource.

### 16.2. Quyền share resource giữa hai team

Giả sử analytics-service cần đọc database do team-orders quản lý. IDP cần một offering/binding chia sẻ có điều kiện:

- Nhóm orders vẫn là **resource owner**.
- Team analytics là **consumer owner**.
- Có mục đích sử dụng và data classification hợp lệ.
- Owner hoặc data steward có thể cần phê duyệt.
- Quyền SELECT giới hạn theo schema/view, thời hạn và môi trường.
- Audit/usage theo consumer identity riêng.
- Revocation khi hợp đồng chia sẻ kết thúc.

Không sao chép password database của order-api sang analytics-service vì muốn triển khai nhanh. Cách đó làm mất khả năng phân biệt và thu hồi quyền.

## 17. Kiểm tra negative authorization và readiness

Một số hệ thống chỉ kiểm tra “đăng nhập thành công” rồi coi là hoàn tất. Nhưng security contract phải chứng minh **những điều không được phép vẫn bị ngăn**.

### 17.1. Bốn nhóm kiểm tra

1. **Positive access:** workload có thể thực hiện action được cho phép trên đúng resource.
2. **Negative access:** workload không thể thực hiện action cấm, dùng test fixture không phá hoại.
3. **Network isolation:** workload ngoài scope không thể tới endpoint qua đường không được phép.
4. **Lifecycle:** khi binding bị thu hồi, token mới/connection mới không tiếp tục được cấp quyền theo hợp đồng.

### 17.2. Bảng kiểm thử

| Test case | Expected result |
| --- | --- |
| order-api dev kết nối db-orders-dev qua TLS và role DML | ALLOW |
| order-api dev gọi CREATE ROLE nếu không được cấp | DENY |
| order-api dev thử truy cập db-billing-prod | DENY |
| email-worker nhận message email-jobs theo quyền | ALLOW |
| email-worker thử purge queue ngoài quyền | DENY, dùng phương pháp test an toàn |
| invoice-service ghi object vào prefix được phép | ALLOW |
| invoice-service truy cập prefix của team khác | DENY |
| Developer của team khác cố bind resource không có approval | REJECTED |
| Ứng dụng đã retire yêu cầu credential mới | DENY sau khi revoke có hiệu lực |
| IAM grant đúng nhưng DNS không resolve | NOT_READY, network failure |
| Provider resource available nhưng secret binding thiếu | NOT_READY |
| Token hết hạn nhưng SDK làm mới hợp lệ | Kết nối tiếp tục theo policy |
| Token hết hạn và không thể refresh | Lỗi được phân loại, không mở rộng đặc quyền |

### 17.3. Đừng thử negative access bằng thao tác nguy hiểm trên production

Không chạy DROP DATABASE, DELETE toàn bucket hoặc purge thật như phép thử quyền. Dùng test environment, sandbox resources hoặc policy simulation/probe được công bố. Negative test phải tạo bằng chứng không gây hại.

### 17.4. READY khác với HEALTHY dài hạn

- **READY:** Consumer được cấp đúng quyền, có đường kết nối và kiểm tra sử dụng đầu tiên đạt.
- **HEALTHY:** Resource và đường truy cập còn hoạt động theo monitoring/SLO trong thời gian.
- **DEGRADED:** Một phần kết nối/quyền hoặc service quality bị suy giảm, có hỗ trợ theo hợp đồng.
- **REVOKED:** Binding không còn hợp lệ; các token/connection còn tồn cần được xử lý theo semantics thực tế.

READY một lần không đảm bảo token refresh và IAM propagation sẽ luôn thành công. Cần có giám sát day-2.

## 18. Day-2: rotation, renewal, revoke và thay đổi quyền

Quyền được cấp ngày đầu có thể trở nên quá rộng, hết hạn hoặc không còn cần thiết khi ứng dụng phát triển. Vì vậy service binding là một **đối tượng có vòng đời**, không phải cấu hình “set and forget”.

### 18.1. Bốn hoạt động khác nhau

| Hoạt động | Mục đích | Hệ quả cần quản lý |
| --- | --- | --- |
| **Renew/refresh** | Cấp token/credential mới cho cùng quyền đang hợp lệ | SDK, cache credential, STS rate, token expiry |
| **Rotate** | Thay credential/key hoặc certificate | Giai đoạn overlap, reload, pool, kiểm tra sau đổi |
| **Modify access** | Tăng/giảm action/resource scope có phê duyệt | Re-evaluate policy, cập nhật grants, drift |
| **Revoke** | Chấm dứt quyền hoặc binding | Token còn hạn, session/connection đang mở, DNS/network và cleanup |

Khi credential của DB được rotate, một số connection pool giữ connection cũ cho đến khi được tạo lại; thay password không tự ngắt mọi session đang tồn tại ở mọi engine. Phải xác định **semantics thực tế của hệ thống đích**, không hứa “thu hồi tức thì” nếu provider vẫn chấp nhận token/session đã cấp trước đó.

### 18.2. Luồng rotate có kiểm soát

Ví dụ database dùng password qua secret manager:

1. Xác minh người yêu cầu/automation đủ thẩm quyền và resource owner.
2. Sinh credential mới có scope tối thiểu, lưu an toàn.
3. Cập nhật secret reference/version mà application runtime được phép lấy.
4. Đảm bảo ứng dụng refresh secret hoặc reconnect trong khoảng overlap được phép.
5. Kiểm tra app kết nối bằng credential mới.
6. Thu hồi credential cũ theo mốc và sự đồng thuận nếu cần.
7. Ghi audit, thông báo và theo dõi connection/auth errors.

Một số engine chỉ cho phép đổi password của cùng một user mà không có overlap tự nhiên. Khi đó cần thiết kế dual user, connection drain hoặc maintenance phù hợp; **không coi mọi provider có hai credential hoạt động đồng thời**.

### 18.3. Token ngắn hạn không đồng nghĩa revocation tức thời

Nếu một bearer token đã được cấp có hạn 30 phút, việc xóa trust binding hoặc ngừng phát token mới chưa chắc vô hiệu hóa token đã cấp đối với mọi service ngay lập tức. Cần hiểu:

- Resource xác minh token offline hay gọi introspection.
- Token/STS credential còn hiệu lực bao lâu.
- Connection/session có tiếp tục được sử dụng sau khi quyền thay đổi không.
- Provider có cơ chế revoke active sessions hoặc credentials không.
- Giới hạn trễ chấp nhận được khi thu hồi theo loại dữ liệu.
- Khi có compromise, phải thực hiện bước cô lập mạng/tài nguyên bổ sung nào.

Đối với quyền nhạy cảm, thiết kế phải có phương án **incident revoke** phù hợp với provider và mục tiêu giảm thời gian phơi nhiễm.

### 18.4. Thay owner/team và chuyển môi trường

Khi một application chuyển team:

1. Cập nhật owner trong nguồn sở hữu đáng tin.
2. Xác minh resource và consumer nào đang phụ thuộc.
3. Đánh giá lại quyền của người quản lý và workload.
4. Chuyển chargeback/alert/support route theo kế hoạch.
5. Thu hồi entitlement cũ và cấp entitlement mới theo policy.
6. Tránh làm gián đoạn runtime nếu đang có giao dịch; có lịch chuyển cụ thể.
7. Ghi audit và xác nhận không còn binding mồ côi.

Khi chuyển từ dev lên production, **không sao chép credential hoặc nâng quyền của identity dev**. Nên tạo hoặc ràng buộc production identity và production resource theo offering, data class, backup/SLO và chính sách tương ứng.

## 19. Thu hồi binding an toàn khi xóa ứng dụng hoặc resource

Self-service cần hoạt động hai chiều: tạo quyền được và thu hồi quyền được.

### 19.1. Triggers để revoke

- Ứng dụng/worker đã retired.
- Service binding bị owner hoặc security thu hồi.
- Resource bị deprovision hoặc chuyển owner.
- Credential bị nghi lộ.
- Quyền tạm thời/exception đã hết hạn.
- Namespace/project/account đã xóa.
- Application đổi identity, runtime hoặc environment.
- Cơ chế kiểm tra phát hiện quyền drift hoặc không còn phù hợp.

### 19.2. Thứ tự thu hồi có trách nhiệm

Một quy trình mẫu:

1. Đánh dấu binding **REVOKING** và ngăn tạo session/credential mới trong khả năng provider.
2. Xác minh action có quyền và dữ liệu không bị xóa nhầm.
3. Thu hồi IAM grant, DB role/ACL, queue permissions, bucket policy hoặc secret entitlement.
4. Xem các session/token còn hiệu lực và áp bước bổ sung theo tier.
5. Đóng network path chỉ thuộc binding đó khi không ảnh hưởng consumer khác.
6. Cập nhật service catalog/instance dependency graph.
7. Thu hồi hoặc rotate secret khi các consumer đã chuyển xong.
8. Xác nhận negative access và trạng thái **REVOKED**, ghi audit.
9. Xử lý phần quyền không thể thu hồi tự động qua incident/support owner.

**Không xóa một database chứa dữ liệu chỉ để thu hồi một ứng dụng dùng database đó.** Binding lifecycle và resource lifecycle là hai quy trình khác nhau.

### 19.3. Dependency graph giúp tránh “xóa nhầm”

Ví dụ database **orders-reporting** có hai bindings: order-api có read-write, analytics-job chỉ read-only. Khi analytics-job retired, chỉ thu hồi binding analytics; không thay đổi quyền order-api hoặc xóa database.

Service catalog/metadata cần liên kết consumer–resource đủ đáng tin để bảo vệ thay đổi có tác động rộng. Nếu dependency registry chưa đầy đủ, hệ thống nên báo rủi ro và yêu cầu kiểm tra, thay vì tuyên bố “không có consumer” chỉ dựa vào danh sách thiếu dữ liệu.

### 19.4. Một state machine binding

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Policy denied
    Validating --> Granting: Allowed
    Granting --> Verifying
    Granting --> Failed: Step failed
    Verifying --> Ready: Checks passed
    Verifying --> Failed: Checks failed
    Failed --> Granting: Reconcile/retry allowed
    Ready --> Updating: Change permission/identity
    Updating --> Verifying
    Ready --> Revoking: Delete/expiry/incident
    Updating --> Revoking: Authorized revoke
    Revoking --> Revoked: Negative access verified
    Revoking --> FailedRevocation: Partial failure
    FailedRevocation --> Revoking: Reconcile
    Revoked --> [*]
~~~

Nếu revoke một quyền khẩn cấp bị thất bại, đó là **security/operational concern** cần escalation, không phải một lỗi giao diện có thể ẩn đi.

## 20. Break-glass và quyền khẩn cấp

Một số sự cố production cần quyền điều tra hoặc phục hồi vượt quyền thông thường. Giải pháp không phải để mọi engineer giữ credential admin vĩnh viễn.

### 20.1. Mục tiêu break-glass

- Quyền chỉ dùng khi đáp ứng điều kiện khẩn cấp.
- Có danh tính con người được xác thực mạnh theo chính sách.
- Có lý do/incident ID, phê duyệt khi khả thi.
- Scope, thời hạn, hành động và resource rõ.
- Có log/audit đủ để review sau sự kiện.
- Có cơ chế tự hết hạn hoặc thu hồi, không mở cửa vĩnh viễn.
- Không phụ thuộc hoàn toàn vào một thành phần đang có thể bị sự cố, nếu thiết kế vận hành yêu cầu đường khẩn cấp độc lập.

### 20.2. Khi nào được phép?

Ví dụ quyền tạm thời restore database production có thể được cấp theo runbook và người phê duyệt được chỉ định. Không nên dùng break-glass để thực hiện công việc phát triển hằng ngày hoặc tránh một policy đáng lẽ phải sửa sản phẩm.

Quyền khẩn cấp cũng cần có **kiểm soát bù** như review sau sự cố, cảnh báo thời gian thực hoặc hạn chế đường mạng.

### 20.3. Một bảng quyết định

| Tình huống | Cách xử lý |
| --- | --- |
| Developer muốn xem log của service mình | Quyền bình thường qua catalog/observability |
| Workload cần thêm DB SELECT trong schema đã được phép | Modify binding theo scope và approval phù hợp |
| Production bị mất dữ liệu, cần restore theo runbook | Incident/change path với quyền tạm và audit |
| Nhóm muốn admin role để tránh lỗi DDL | Tách migration role và sửa permission contract |
| Người dùng muốn tắt audit để tăng tốc | Từ chối nếu mandatory policy; không cấp break-glass tùy tiện |

## 21. Multi-tenancy và phân tách môi trường

Một IDP có thể phục vụ nhiều nhóm, namespace, account và cluster. Vì vậy logical identity phải đi cùng **ranh giới tenant và environment**.

### 21.1. Những chiều cô lập cần xem

- Team/owner và service/application ID.
- Dev/test/staging/production.
- Cloud account/project/subscription.
- Namespace/cluster hoặc private network segment.
- Data classification và vùng dữ liệu.
- Loại resource: dedicated/shared database, broker, cache hoặc bucket.
- Workload/pod/service account cụ thể.
- Bên cung cấp quyền: IAM trust, database ACL, messaging ACL, storage policy.

Không được xem tên namespace giống nhau trên hai cluster là danh tính giống nhau. Identity federation cần đưa cluster issuer/subject hoặc các claims đáng tin khác vào trust decision.

### 21.2. Shared resource cần quyền theo tenant thực sự

Ví dụ shared cache có thể cho nhiều team dùng cùng cluster. Cần bảo đảm:

- Provider hỗ trợ phân quyền theo database/key pattern, user, command hoặc tenant theo hợp đồng.
- Một consumer không thể đọc/xóa dữ liệu của tenant khác.
- Resource exhaustion của một tenant được giới hạn theo capacity/quota.
- Monitoring và audit phân biệt được consumer/tenant.
- Rotation/revocation của tenant A không ngắt quyền tenant B.

Nếu backend không có primitive đủ cách ly theo dữ liệu, có thể cần shared cluster nhưng dedicated logical database/role, hoặc dedicated instance, hoặc tuyên bố **không hỗ trợ multi-tenant shared access**.

### 21.3. Cross-account và cross-region

Kết nối resource qua account/project/region khác có thêm:

- Trust boundaries giữa hai identity domain.
- Quyền resource policy và caller policy có thể phải cùng thỏa.
- Network peering/private endpoint và DNS resolution.
- Encryption/key management, data residency và egress cost.
- Ownership và incident/escalation giữa nhóm.
- Khả năng revoke và audit xuyên account.

Một gói có thể hỗ trợ một vùng dev/test trước, sau đó mở thêm khi đã kiểm tra đủ rủi ro. **Out of scope** khác với **policy violation**; không mở đường vòng thủ công mà không có trách nhiệm.

## 22. Service catalog và software template là nơi dẫn dắt lựa chọn

Developer không nên phải biết IAM policy JSON, subnet ID hoặc secret engine trước khi tạo service.

### 22.1. Thông tin cần thấy tại trang offering

| Trường | Nội dung người dùng cần |
| --- | --- |
| Resource category | Database, cache, queue, object storage |
| Intended use | Công việc, kết quả và điều kiện sử dụng |
| Eligibility | Team, environment, data class, workload hợp lệ |
| Binding profiles | Read-only, app read-write, publisher, consumer, object write... |
| Network model | Private, TLS, region và điều kiện khác |
| Credential method | Federated identity, managed secret hoặc provider-specific |
| Limitations | Không hỗ trợ public DB, cross-region, special engine... |
| Lifecycle | Create, bind, rotate, revoke, delete |
| Support | Owner, hours, incident route và tài liệu |
| Cost | Chi phí resource/egress/connection khi có |
| Version | Offering, profile và policy version |

### 22.2. Template tạo dịch vụ có thể tự khai dependency

Một developer khởi tạo order-api từ template và chọn:

~~~yaml
# Ví dụ dữ liệu khai báo intent, không phải chuẩn Kubernetes.
service:
  id: order-api
  ownerTeam: team-orders
  environment: dev
  workloadIdentity: workload/team-orders/order-api/dev

dependencies:
  - offering: postgresql-dev-standard
    instanceAlias: orders-db
    accessProfile: app-read-write
    bindingRequired: true
  - offering: work-queue-dev
    instanceAlias: email-jobs
    accessProfile: publisher
    bindingRequired: true
  - offering: private-object-storage-dev
    instanceAlias: invoices
    accessProfile: object-writer
    bindingRequired: false
~~~

Template nên **đưa ra mặc định tốt** và giới hạn trường được thay hợp lệ; IAM, policy, network và secret được cấu hình qua workflow. Không sao chép toàn bộ provider-specific access key vào Git.

### 22.3. Tài liệu kết nối theo runtime

Một trang hướng dẫn tốt cho Node.js, Java hoặc Python nên nói:

1. Ứng dụng lấy endpoint/config ref từ đâu.
2. SDK/driver xác thực bằng identity nào.
3. Cách lấy/refresh credential nếu cần.
4. TLS và timeout/retry phải cấu hình ra sao.
5. Cách debug lỗi permission/network/token.
6. Cách chạy local dev an toàn mà không dùng production secret.
7. Cách rotate và revoke khi retire.
8. Ai hỗ trợ nếu provider-specific behavior xảy ra.

Đừng để người dùng phải đoán một lỗi “connection refused” là do NetworkPolicy, DNS, IAM hay driver.

## 23. Xử lý phát triển cục bộ và môi trường CI/CD

Một thách thức của golden path là ứng dụng chạy trong cluster dùng workload identity, nhưng developer chạy local hoặc CI pipeline không có cùng runtime.

### 23.1. Local development

Một số lựa chọn:

- Dùng local database/cache/queue emulator hoặc container cho dữ liệu giả.
- Cấp sandbox resource dev riêng có TTL và quota.
- Dùng SSO/developer credential ngắn hạn theo quyền riêng, chỉ cho dev scope.
- Dùng port forwarding/bastion có kiểm soát nếu chính sách cho phép.
- Test bằng credential reference được quản lý, không chép static password vào repository.

Không cho developer dùng production workload identity trên laptop chỉ vì thuận tiện. Danh tính con người và workload có vai trò và threat model khác nhau.

### 23.2. CI/CD identity khác runtime identity

Pipeline có thể cần:

- Quyền build image và publish artifact.
- Quyền triển khai workload đã được phê duyệt.
- Quyền chạy database migration trong scope.
- Quyền đọc secret/config cho test theo chính sách.

Những quyền này không mặc định được truyền vào Pod runtime. CI/CD automation nên có identity riêng, short-lived credentials khi có thể, audit và policy theo môi trường.

### 23.3. Branch preview environment

Nếu mỗi pull request tạo một môi trường:

- Identity và resource names được phân theo preview scope.
- Quyền không tràn sang main/prod.
- Secret/test data không sao chép trực tiếp từ production ngoài chính sách.
- Có TTL, cost quota và auto cleanup.
- Khi pull request đóng, binding và resource được thu hồi có kiểm soát.
- Các token vẫn còn hiệu lực được xử lý theo hạn/semantics provider.

Đây là một bài toán vòng đời: tạo nhanh nhưng cũng phải **hủy sạch và có thể kiểm chứng**.

## 24. Observability, audit và điều tra lỗi truy cập

Một nền tảng có thể có nhiều loại log; cần liên kết chúng bằng **correlation ID** thay vì yêu cầu developer đưa secret vào ticket.

### 24.1. Phân biệt telemetry cho control plane và data plane

| Lớp | Tín hiệu hữu ích |
| --- | --- |
| IDP API | Request ID, caller team, offering, action, policy decision, status |
| IAM/federation | Trust denials, STS/token failures, token refresh errors |
| Secret manager | Secret reference access, rotation/revoke events |
| Network | DNS failures, dropped connections, TLS failures, denied egress |
| Provider resource | DB auth failed, queue permission denied, bucket 403, cache ACL |
| App runtime | Connection failures, retries, credential refresh, request latency |
| Catalog/lifecycle | Binding owner, version, age, stale or revoked references |
| Audit | Actor, resource, old/new policy, approval, timestamp |

Không lưu token, password, private key, presigned URL còn hiệu lực hoặc dữ liệu cá nhân nhạy cảm trong log sự kiện sản phẩm.

### 24.2. Error taxonomy để giảm hỗ trợ thủ công

| Error code minh họa | Có nghĩa | Hướng giải quyết |
| --- | --- | --- |
| IDENTITY_NOT_REGISTERED | Consumer chưa có identity hợp lệ | Đăng ký service/identity theo offering |
| TRUST_SUBJECT_MISMATCH | Claims không khớp trust policy | Kiểm tra issuer/sub/audience mapping |
| TOKEN_EXPIRED | Credential đã hết hạn | Refresh/restart client nếu cần, không dùng static token |
| BINDING_OWNER_MISMATCH | Consumer/resource khác owner mà chưa có approval | Xin quyền từ resource owner |
| RESOURCE_SCOPE_DENIED | Sai environment/data class/action | Chọn scope hợp lệ hoặc đường hỗ trợ |
| NETWORK_UNREACHABLE | Route/firewall/DNS không cho kết nối | Kiểm tra network profile và endpoint |
| TLS_VERIFICATION_FAILED | Certificate/hostname không hợp lệ | Sửa trust/certificate, không tắt verify |
| RESOURCE_PERMISSION_DENIED | Provider/DB ACL không cho action | Kiểm tra resource grants và role mapping |
| IAM_PROPAGATION_PENDING | Quyền đang lan truyền | Theo dõi, retry an toàn với timeout |
| SECRET_REFERENCE_UNAVAILABLE | Workload không lấy được secret | Xác minh secret entitlement và trạng thái |
| BINDING_DRIFT_DETECTED | Thực tế lệch desired policy | Reconcile hoặc escalation |
| REVOKE_INCOMPLETE | Một phần quyền vẫn còn tồn tại | Incident/ops owner xử lý, không báo đã revoke |

Không phải mọi lỗi 403 là mạng. Không phải mọi timeout là IAM. Tách mã lỗi giúp người dùng tự khắc phục và giúp nhóm platform xác định đúng hệ thống gây lỗi.

### 24.3. Trace một hành trình cấp binding

~~~text
journey-id: journey-814
binding-request: br-008
consumer: order-api/dev
resource: db-orders-dev-01
policy-version: policy-bundle-12
steps:
  - identity verified: PASS
  - requester authorized: PASS
  - resource ownership verified: PASS
  - DB role grant: PASS
  - private network route: PASS
  - credential reference: PASS
  - connection probe: FAIL (TLS hostname mismatch)
final-state: FAILED
remediation: check endpoint DNS/certificate, do not disable TLS verification
~~~

Thông tin nên được quyền hóa theo người dùng, tránh phơi topology/resource không thuộc quyền.

## 25. Đo trải nghiệm và chất lượng bảo vệ

Một feature cấp quyền được xem là hữu ích khi developer đạt kết quả **được phép và dùng được**, đồng thời bảo vệ dữ liệu và tài nguyên.

### 25.1. Định nghĩa các mẫu số

- **Demand:** yêu cầu sử dụng resource độc lập, đã loại duplicate retry.
- **Eligible:** yêu cầu consumer–resource–permission trong phạm vi offering và policy.
- **Adopted:** yêu cầu đủ điều kiện được thực hiện qua self-service IDP.
- **Bound/Ready:** binding đã được xác minh bằng consumer context và đủ điều kiện READY.
- **Self-served:** không cần kỹ sư platform cấp quyền thủ công.
- **Denied:** bị từ chối theo policy.
- **Out of scope:** IDP chưa có khả năng/hợp đồng cho nhu cầu hợp lệ.
- **Revoke completed:** grant/token/session theo cơ chế đã được xác nhận thu hồi trong phạm vi cam kết.

### 25.2. Ví dụ tính toán

Trong một kỳ có 120 nhu cầu kết nối ứng dụng với dịch vụ phụ trợ sau khi khử trùng retry:

- 90 nhu cầu nằm trong scope self-service.
- 72 trong 90 chọn IDP để tạo binding.
- 60 trong 72 đạt READY không cần platform thao tác thay.
- 12 trong 72 thất bại hoặc phải can thiệp.
- 30 nhu cầu nằm ngoài phạm vi.

| Chỉ số | Công thức | Kết quả |
| --- | --- | ---: |
| **Coverage** | 90 / 120 | **75%** |
| **Adoption trong scope** | 72 / 90 | **80%** |
| **Binding success trong các IDP starts** | 60 / 72 | **83,3%** |
| **Self-service completion trong scope** | 60 / 90 | **66,7%** |
| **Tổng nhu cầu được self-service** | 60 / 120 | **50%** |

Chỉ số 83,3% không có nghĩa hầu hết mọi nhu cầu đều được phục vụ. Coverage và adoption giúp phân biệt **giới hạn sản phẩm** với **khả năng sử dụng gói đang có**.

### 25.3. Scorecard có cả outcome và guardrail

| Góc nhìn | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Developer | p75 từ request đến binding READY | Bao lâu app mới kết nối được? |
| Developer | Tỷ lệ lỗi tự khắc phục sau thông báo | UX lỗi có đủ rõ không? |
| Developer | Số handoff/ticket trên 100 binding jobs | Cần can thiệp bao nhiêu? |
| Product | Coverage theo resource và cohort | Loại dữ liệu/workload nào ngoài scope? |
| Reliability | IAM propagation, token refresh, failed/stuck binding | Quy trình day-2 có đáng tin? |
| Security | Excessive privilege, policy bypass, credential leak | Quyền tối thiểu được giữ? |
| Governance | Bindings không có owner, quyền hết hạn chưa revoke | Có tồn tại access mồ côi không? |
| FinOps | Số resource không consumer, TCO hỗ trợ | Binding có dẫn đến cost waste? |
| Operations | Incident auth/connectivity và thời gian phục hồi | Đội platform có hỗ trợ đúng mức? |

### 25.4. Không tự động coi nhiều deny là thất bại

Policy denial có thể tăng vì hệ thống đang phát hiện vi phạm tốt hơn. Cần phân tích:

- Bao nhiêu trường hợp bị chặn đúng?
- Bao nhiêu false positive do metadata/trust mapping sai?
- Bao nhiêu yêu cầu ngoài scope không hề vi phạm policy?
- Người dùng có được hướng dẫn sang access profile đúng không?
- Có loophole nào khiến request không đi qua IDP mà vẫn nhận quyền không?

Không tối ưu tỷ lệ allow bằng cách mở role rộng hơn; cũng không đặt mục tiêu có càng nhiều deny càng tốt.

## 26. Threat modeling cho một hành trình cấp quyền

Trước khi công bố golden path, đội platform nên mô tả tài sản, chủ thể, trust boundaries và các điểm attacker có thể lợi dụng.

### 26.1. Một threat model tối thiểu

| Tài sản/đường | Mối đe dọa | Biện pháp |
| --- | --- | --- |
| IDP API | Người dùng sửa teamId/resourceId để bind trái quyền | Server-side authorization và trusted ownership |
| Provisioner identity | Role quá rộng bị lạm dụng | Scoped permissions, split duties, audit |
| OIDC federation | Token của workload khác được tin | Issuer/subject/audience exact matching |
| Service account token | Token bị đánh cắp từ Pod | Short lifetime, hạn chế mount/access, runtime hardening |
| Secret manager | Workload đọc secret của team khác | Secret access policy theo identity/resource |
| Database | App role có quyền admin | DB grants tối thiểu, migration identity riêng |
| Queue | Producer có thể purge hoặc consumer đọc dữ liệu tenant khác | ACL theo action/resource, tenancy isolation |
| Object storage | Bucket public hoặc presigned URL quá rộng | Private policy, scoped signer và TTL |
| Network | Route tắt segmentation | Egress/ingress controls, private endpoints |
| Lifecycle | Quên revoke identity khi app retired | Reconcile, expiry, periodic access review |
| Observability | Log chứa token hoặc URL có chữ ký | Redaction, retention và least-privilege log access |

### 26.2. Defense in depth

Không có một lớp duy nhất đủ bảo vệ:

- Portal giúp người dùng hiểu scope.
- IDP API xác thực và kiểm tra policy.
- Provisioner thực thi theo IAM được giới hạn.
- Provider resource ACL ngăn action trái quyền.
- Network controls giới hạn đường tới.
- TLS xác minh server và bảo vệ transport.
- Workload runtime giữ token/secret có kiểm soát.
- Audit và drift detection phát hiện sai khác.
- Revocation và incident response giảm tác động khi có compromise.

Các lớp phải bổ trợ nhau, không thay thế nhau. Ví dụ **NetworkPolicy không sửa được DB role admin quá rộng** và **DB role đúng không bảo vệ được token bị log công khai**.

## 27. Tình huống xuyên suốt: ứng dụng đặt hàng dùng bốn dịch vụ phụ trợ

**Bối cảnh giả định:** Công ty Nam Hà có IDP cấp HTTP service, PostgreSQL dev/test, cache dev, work queue và private bucket. Nhóm team-orders phát triển **order-api** và **email-worker**. IDP phục vụ nhiều team, có SSO, service catalog, secret manager, IaC, private network và cloud provider.

### 27.1. Thiết kế identity

| Ứng dụng | Identity | Environment | Mục đích |
| --- | --- | --- | --- |
| order-api | workload/team-orders/order-api/dev | dev | API nghiệp vụ |
| email-worker | workload/team-orders/email-worker/dev | dev | Xử lý email từ queue |
| invoice-service | workload/team-orders/invoice-service/dev | dev | Ghi/đọc hóa đơn thử |
| schema-migrator | workload/team-orders/schema-migrator/dev | dev | Chạy DB migrations theo CI/CD |

Không dùng chung production principal, không dùng credential admin của developer làm runtime identity.

### 27.2. Thiết kế bindings

| Consumer | Resource | Access profile | Network/credential |
| --- | --- | --- | --- |
| order-api | orders-db-dev | SQL connect + DML app schema | Private/TLS, DB role theo workload |
| schema-migrator | orders-db-dev | DDL migration trong scope | Identity CI/CD riêng, có review |
| order-api | product-cache-dev | Key/value operations được phép | Private endpoint + cache ACL |
| order-api | email-jobs-dev | Publish only | Scoped queue permission |
| email-worker | email-jobs-dev | Receive/ack only | Scoped consumer permission |
| invoice-service | invoices-dev | Put/Get trong prefix được cấp | Bucket private, identity scoped |

### 27.3. Golden path từ request tới kết nối

~~~mermaid
flowchart TB
    A["Developer chọn order-api template"] --> B["Xác minh owner + eligibility"]
    B --> C["Provision DB, cache, queue, bucket"]
    C --> D["Đăng ký workload identities"]
    D --> E["Grant DB/Cache/Queue/Storage permissions"]
    E --> F["Network + DNS + TLS + secret refs"]
    F --> G["Deploy apps theo service accounts"]
    G --> H["Probe access bằng đúng app identities"]
    H --> I{"Tất cả binding bắt buộc READY?"}
    I -->|Có| J["READY + catalog + runbooks"]
    I -->|Không| K["FAILED/PARTIAL + step + recovery"]
    K --> L["Reconcile hoặc rollback quyền thừa"]
~~~

### 27.4. Các lỗi xuất hiện trong pilot

Giả định có bốn lỗi:

1. **PostgreSQL:** IAM grants hoàn tất nhưng ứng dụng bị TLS hostname mismatch.
2. **Cache:** Workload đọc/ghi được nhưng role cũng có quyền flush toàn instance.
3. **Queue:** order-api được cấp consume dù chỉ cần publish.
4. **Bucket:** invoice-service có thể list toàn bộ bucket thay vì prefix được phép.

Nếu chỉ dùng positive connectivity tests, ba quyền thừa sau có thể bị bỏ qua. Cần negative authorization tests và review entitlement diff theo access profile.

### 27.5. Quyết định cải tiến

Đội platform thực hiện:

- Sửa DNS/certificate mapping và bổ sung lỗi TLS rõ ràng; **không tắt TLS verify**.
- Thu hẹp ACL cache và quyền queue theo từng consumer.
- Giới hạn bucket prefix và kiểm tra negative access phù hợp.
- Thêm kiểm tra quyền thừa trước khi đánh dấu READY.
- Phân tách identity schema-migrator khỏi order-api.
- Theo dõi IAM propagation/token refresh và owner changes.
- Trả kết quả cho nhóm ứng dụng, không quảng cáo production readiness từ pilot dev.

### 27.6. Kết quả giả định

Trong 30 hành trình cấp binding thuộc phạm vi pilot:

- 24 đạt READY không cần can thiệp.
- 3 lỗi vì network/TLS.
- 2 lỗi vì identity/trust.
- 1 lỗi do provider IAM propagation vượt timeout.
- Có hai binding thừa quyền phát hiện khi kiểm tra.

Tỷ lệ hoàn tất là:

\[
24/30=80\%
\]

Không nên chỉ báo “80% success, chuẩn bị mở rộng” mà bỏ qua hai binding quyền thừa. Việc phát hiện và sửa excessive privilege có thể là điều kiện bắt buộc để tiếp tục pilot, bất kể completion tốt.

### 27.7. Chuyển lên production cần thêm gì?

Trước khi mở production:

- Tier data services, data class và region được phê duyệt.
- Tách identity và trust domain production với dev.
- Network segmentation, TLS, secret lifecycle đã kiểm thử.
- IAM/DB/queue/storage authorization và negative tests.
- Audit, incident/on-call, monitoring và access review.
- Backup/restore, RPO/RTO khi gói resource hứa hỗ trợ.
- Token refresh/revoke behavior phù hợp với SLO.
- Rollback/migration khi đổi identity hoặc quyền.
- Ownership và support route rõ.
- Chi phí/TCO và giới hạn số resource/permission phù hợp.

**Không chỉ copy YAML dev sang namespace production** rồi coi như đã đáp ứng các yêu cầu này.

## 28. Lộ trình triển khai năng lực binding theo bước

Một tổ chức có thể khởi đầu với ít nguồn lực. Thay vì cố tạo hệ thống IAM universal cho mọi công nghệ, hãy triển khai từng lát giá trị.

### 28.1. Giai đoạn đề xuất

| Giai đoạn | Phạm vi | Điều kiện nghiệm thu |
| --- | --- | --- |
| **Discovery** | JTBD, resource phổ biến, ticket access, security requirements | Có problem statement, owner và scope |
| **MVP database binding** | Một engine, dev/test, một identity profile | Tạo role, private network, secret ref, READY và revoke |
| **Golden path pilot** | Một template HTTP với DB và queue theo nhu cầu | End-to-end deploy, quyền đúng, audit, lỗi có remediation |
| **Multi-resource profiles** | Cache, producer/consumer queue, bucket prefix | Action scope và negative tests theo loại |
| **Day-2 access lifecycle** | Rotate/refresh, modify, owner transfer, revoke | Reconcile, tokens/sessions xử lý theo policy |
| **Reliability & operations** | Drift detection, metrics, runbook, stuck jobs | SLO/alert và support contract trong scope |
| **Production evaluation** | Data policy, on-call, credential revoke, segmentation | Threat model, recovery tests, approval |
| **Versioning/deprecation** | Profile/identity migration và retire | Không bỏ lại bindings và service consumers |

### 28.2. Khi nào cần abstraction mới?

Không xây một identity broker mới chỉ vì muốn một facade thống nhất. Có thể tái sử dụng:

- SSO/identity provider hiện có.
- Kubernetes ServiceAccount và projected tokens nếu phù hợp.
- Cloud workload identity/federation theo provider.
- Secret manager, database role automation và IAM.
- Network policy tooling, service mesh khi có.
- IaC/operator/workflow engine đã được tổ chức sử dụng.

Chỉ thêm lớp control plane khi có bằng chứng về nhu cầu thống nhất contract, policy, audit, lifecycle và khả năng hỗ trợ.

## 29. Những anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cấp admin password chung cho mọi ứng dụng | Không phân biệt quyền và khó revoke | Workload identity riêng, least privilege |
| Developer có quyền tạo DB nên app có quyền root | Trộn control plane và runtime | Tách actor/provisioner/workload |
| Tin team/resource ID do client gửi | Confused deputy, truy cập chéo team | Trusted ownership + server-side authorization |
| Một service account cho mọi pod namespace | Quyền tràn giữa workload | Identity riêng theo service/role |
| Chỉ cấu hình Kubernetes ServiceAccount rồi coi như cloud IAM sẵn sàng | Không đủ trust/role binding | Federation/trust/provider mapping rõ |
| Trust OIDC chỉ kiểm tra issuer, bỏ sub/aud | Role assumption quá rộng | Match issuer, subject, audience, context |
| Dùng long-lived cloud access key trong repo | Lộ secret khó thu hồi | Short-lived federation hoặc secret manager |
| Auto-mount token vào mọi Pod | Tăng bề mặt đánh cắp token | Mount khi cần, audience và lifetime phù hợp |
| Chỉ cho network access rồi nghĩ đã cấp quyền dữ liệu | DB ACL/provider IAM có thể vẫn sai | Network + authorization + app probe |
| Chỉ cấp IAM rồi không cấu hình DNS/TLS | App không kết nối được | Full connectivity contract |
| Tắt TLS verification để sửa lỗi | Dễ MITM hoặc kết nối nhầm backend | Sửa CA, hostname, endpoint |
| Test READY bằng credential admin từ laptop | Báo sai trạng thái consumer | Probe bằng identity và network tương đương app |
| Cấp quyền queue publish và consume cho mọi client | Blast radius lớn | Producer/consumer profiles riêng |
| Bucket ACL mở cả account hoặc mọi prefix | Rò dữ liệu khác tenant | Scoped permissions và app-level authorization |
| Ghi presigned URL còn hạn vào log | Lộ khả năng truy cập | Treat URL như bearer credential |
| Refresh token bằng cách cấp token không hết hạn | Tăng rủi ro compromise | Credential lifecycle chuẩn |
| Hứa revoke tức thời khi token vẫn còn hạn | Kỳ vọng không thực tế | Công bố semantics, xử lý session/incident |
| Retry tạo role/secret mỗi lần timeout | Grant trùng, drift và chi phí | Idempotency + reconcile |
| Xóa resource vì binding lỗi | Mất dữ liệu stateful | Tách binding và instance lifecycle |
| Không theo dõi IAM drift | Quyền thừa tồn lâu | Desired vs actual, alerts, access review |
| Coi denial rate thấp là bảo mật tốt | Có thể bỏ sót đường bypass | Negative tests, audit, risk review |
| Không kiểm tra quyền sau owner transfer | User/role cũ giữ access | Re-evaluate và revoke có kế hoạch |
| Đo API accepted như access success | App vẫn không kết nối được | Verified READY và self-service completion |

## 30. Bài tập thực hành: cấp quyền cho một hệ thống đặt hàng

**Bối cảnh:** IDP của một công ty có 12 nhóm ứng dụng, managed PostgreSQL, cache, queue, private object storage, Kubernetes, IAM, secret manager, service catalog và một workflow API tự phục vụ. Nhóm **team-sales** xây hai workload: **sales-api** và **email-worker** trên dev/test.

Tổng hợp một tháng có 160 nhu cầu tạo binding độc lập sau khi loại trùng retry:

- 120 nhu cầu nằm trong offering và policy đã hỗ trợ.
- 96 trong 120 nhu cầu đủ điều kiện chọn IDP.
- 78 trong 96 binding đạt READY bằng consumer identity, không cần platform thao tác thay.
- 18 binding còn lại chưa hoàn tất: 7 lỗi mạng/TLS, 5 lỗi permission/trust, 4 IAM propagation timeout và 2 workflow state không nhất quán.
- Có 6 binding thuộc ứng dụng đã retired nhưng chưa được thu hồi.
- Một ứng dụng dùng role database có quyền tạo role khác vì provisioning module đã cấp dư.

### Yêu cầu

1. Vẽ sơ đồ phân biệt developer identity, IDP API, provisioner identity, workload identity và provider/backend.
2. Chọn logical identity riêng cho sales-api dev, email-worker dev và một migration job; giải thích vì sao không dùng chung.
3. Thiết kế ma trận quyền PostgreSQL, queue và object storage theo từng consumer; phân biệt read/write, publish/consume và admin.
4. Phân biệt **Authn**, **Authz**, **network connectivity**, **TLS** và **binding READY** với các ví dụ lỗi.
5. Viết một request/response API tạo binding bất đồng bộ, dùng idempotency key và không chứa secret plaintext.
6. Đề xuất kiểm tra positive và negative authorization không gây phá hoại resource.
7. Mô tả xử lý khi provider đã tạo DB role nhưng network policy chưa đồng bộ.
8. Thiết kế luồng revoke sau khi email-worker retired; giải thích token còn hạn và session cần xử lý thế nào.
9. Nêu các guardrail cần có khi một team khác xin read-only access vào reporting database của team-sales.
10. Tính coverage, adoption trong scope, IDP binding success, completion trong scope và overall self-served demand.
11. Đặt bốn outcome/operational metrics và bốn security guardrails cho pilot.
12. Đề xuất quyết định sau pilot khi completion tương đối tốt nhưng tồn tại role quyền thừa và bindings mồ côi.

### 30.1. Gợi ý tính toán

\[
\text{Coverage}=120/160=75\%
\]

\[
\text{Adoption trong scope}=96/120=80\%
\]

\[
\text{IDP binding success}=78/96=81{,}25\%
\]

\[
\text{Self-service completion trong scope}=78/120=65\%
\]

\[
\text{Overall self-served demand}=78/160=48{,}75\%
\]

Tỷ lệ success 81,25% chỉ dành cho những hành trình đã chọn IDP. Không thể gọi đó là mức phục vụ 81,25% toàn nhu cầu.

### 30.2. Gợi ý lời giải

- sales-api có thể có quyền DB DML ở schema nghiệp vụ và publish queue, nhưng **không** có SUPERUSER hoặc queue purge.
- email-worker có quyền nhận/ack queue, không mặc định được đọc database hoặc bucket nếu không cần.
- migration job có quyền DDL giới hạn và identity CI/CD riêng.
- Network private, TLS server verification và IAM/DB ACL đều phải đúng; thiếu một lớp thì binding chưa READY.
- Quyền thừa và 6 binding mồ côi là **guardrail failures** cần giải quyết trước khi mở rộng. Không chấp nhận bằng cách tăng IAM role rộng hơn.
- Khi quyền được revoke, phải xử lý token/session còn hiệu lực theo engine/provider và kiểm tra negative access thích hợp; không tự tuyên bố tức thì.
- Tổ chức nên sửa RBAC mapping, tích hợp reconcile/revoke theo lifecycle và kiểm chứng negative authorization, sau đó lặp lại pilot trên cohort rộng hơn.

## 31. Checklist phát hành năng lực cấp danh tính và kết nối

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Phân biệt human, provisioner và workload identities? | Trust boundary được mô tả rõ |
| Identity gắn đúng service owner/environment? | Service catalog/registry được kiểm tra |
| Có least-privilege role/action profiles? | Permission matrix và DB/queue/storage ACL |
| Federation trust có kiểm tra iss/sub/aud? | Negative trust tests và policy review |
| Có cơ chế secret/reference an toàn? | Không plaintext credential trong API/log/repo |
| Token lifetime, refresh và revoke rõ? | Hợp đồng credential lifecycle, thử expiry |
| Không mở Kubernetes API permission vô cớ? | ServiceAccount và RBAC review |
| Network private, DNS, route và egress đúng? | Connectivity test từ runtime |
| TLS và server identity được xác minh? | Không tắt certificate verification |
| Binding khác provisioning resource? | Separate lifecycle và ID |
| Caller có quyền với cả consumer và resource? | Authz/trusted ownership checks |
| Có approval cho cross-team/data-class sensitive? | Audit, resource owner/data steward |
| Có idempotency và reconciliation? | Retry không tạo grant/role trùng |
| Có xử lý lỗi một phần? | FAILED/PENDING + step + remediation |
| READY được probe bằng consumer context? | Không chỉ provider available |
| Positive và negative access được thử? | Test artifacts không phá hoại |
| Policy được thực thi ở server/provider? | Bypass portal vẫn bị chặn |
| Quyền data-plane không vượt provisioning cần thiết? | Separation of duties |
| Có identity cho CI/CD/migration riêng? | Không reuse app runtime admin |
| Có revoke khi app/resource retired? | Lifecycle hooks, owner và expiry |
| Token/session còn hiệu lực được tính đến? | Revocation semantics và incident path |
| Có drift/permission creep detection? | Desired state và actual grants được so sánh |
| Có monitoring cho auth/connectivity? | Correlation IDs, mã lỗi và dashboard |
| Support route có owner rõ? | Escalation IAM/network/DB provider |
| Có metrics và guardrails? | Coverage, READY, privilege violations, stale bindings |
| Có runbook break-glass? | Thẩm quyền, thời hạn và audit |
| Có phiên bản policy/binding/identity? | Migration và backward compatibility |
| Pilot đã được kiểm chứng? | Người dùng thật hoàn tất job và an toàn |

## 32. Ghi nhớ

- **Cấp tài nguyên** và **cấp quyền để ứng dụng dùng tài nguyên** là hai năng lực khác nhau. Resource tồn tại chưa chứng minh app sử dụng được.
- Một access path hợp lệ cần đồng thời có **identity, trust, authorization, network, transport protection, configuration/binding và readiness verification**.
- Phân biệt **developer identity**, **IDP/provisioner identity** và **workload runtime identity**; không chuyển quyền quản trị cloud/database vào container ứng dụng.
- Áp **least privilege** theo subject, action, resource và context; database runtime, migration, queue producer/consumer, cache và bucket writer cần các profile khác nhau.
- Workload identity federation và token ngắn hạn có thể giảm phụ thuộc static secret nhưng vẫn phải kiểm tra **issuer, subject, audience**, refresh và semantics thu hồi.
- Kubernetes ServiceAccount, cloud IAM, database grants, NetworkPolicy và application authorization có phạm vi độc lập. Không coi một lớp tự bao hàm các lớp còn lại.
- **Service binding** là hợp đồng consumer–resource có quyền, network, credential reference, trạng thái, owner và vòng đời. Binding nên được tạo, sửa và thu hồi độc lập với instance.
- API trả **202 Accepted không phải READY**. READY cần xác minh đúng danh tính và đường kết nối của ứng dụng; positive và negative authorization đều quan trọng.
- IAM/network/secret thay đổi có thể bất đồng bộ. Cần **idempotency, reconciliation, retry có giới hạn, audit và xử lý partial failure**.
- Rotation, token renewal, owner transfer, revoke, break-glass và lifecycle cleanup là một phần của sản phẩm, không phải việc sửa tay về sau.
- Đo tỷ lệ tự phục vụ hoàn tất tới READY cùng **quyền thừa, binding mồ côi, token/secret rò rỉ, false denials, chi phí và sự cố**. Không đánh đổi bảo mật lấy con số completion.
- Golden path thành công khi ứng dụng **truy cập đúng tài nguyên, với đúng quyền, qua đúng mạng, có khả năng vận hành và thu hồi đáng tin** trong phạm vi hỗ trợ được công bố.

**Câu hỏi tự kiểm tra:** Một workload có thể kết nối PostgreSQL qua TLS, nhưng đang dùng role SUPERUSER, token không hết hạn và binding vẫn còn sau khi service bị retired. Bạn có thể gọi trạng thái đó là READY theo hợp đồng IDP an toàn không? Hãy chỉ ra từng ranh giới sai, phương án sửa và cách kiểm chứng hiệu lực của thay đổi.
