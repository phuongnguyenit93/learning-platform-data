# Workload identity thay cho shared secret: Thiết kế danh tính cho service và tác vụ

Một hệ thống có `OrderService`, `PaymentService` và worker xử lý giao dịch. Để các thành phần gọi nhau, nhóm phát triển cấu hình cùng một chuỗi `INTERNAL_API_KEY` vào biến môi trường của mọi container. Cách làm này nhanh ở giai đoạn đầu, nhưng nếu khóa bị lộ từ log, một job CI hoặc một service bị chiếm, kẻ tấn công có thể **đóng giả bất kỳ thành phần nào đang dùng khóa chung**. Khi cần thu hồi, nhóm phải xoay khóa đồng thời ở mọi nơi mà không biết chắc ai đang sử dụng nó.

**Workload identity (danh tính workload)** là danh tính có thể xác minh được cấp cho **một chương trình, service, job, container hoặc quá trình chạy**, thay vì sử dụng **một bí mật tĩnh chung** để đại diện cho nhiều thành phần. Danh tính này có thể được chứng minh bằng **token do một issuer đáng tin cấp, chứng chỉ ngắn hạn, hoặc cơ chế nhận dạng của hạ tầng**; bên nhận xác minh danh tính và **đánh giá quyền theo từng thao tác**. Mục tiêu là mỗi workload được nhận diện riêng, dùng credential có phạm vi/tuổi thọ hợp lý, giảm chia sẻ secret và giới hạn ảnh hưởng nếu một workload bị chiếm.

Trong chương **Identity design** của module **Secure Design Principles**, bài **“Workload identity thay cho shared secret”** tập trung vào quyết định kiến trúc từ trước triển khai: *ai cấp danh tính cho workload, bằng chứng nào gắn danh tính với thực thể đang chạy, ai được tin issuer, credential có thể dùng ở đâu và quyền có bị mở rộng khi lỗi không?* Nội dung gắn với **least privilege, secure defaults, fail secure, defense in depth, trust boundaries** và **attack surface reduction**.

**Mục tiêu học tập:** người học có thể phân biệt workload identity với API key dùng chung; thiết kế trust chain và authorization theo workload; dùng token ngắn hạn có issuer/audience/subject rõ; đánh giá Kubernetes ServiceAccount, OIDC federation, IAM role và mTLS/SPIFFE; phân tích bootstrap, rotation, revocation, side effects và điểm lỗi; kiểm thử impersonation, confused deputy, cross-tenant và quyền thực thi; lập kế hoạch chuyển đổi an toàn từ shared secrets.

## 1. Shared secret là gì và tại sao từng được dùng?

**Shared secret** là giá trị bí mật mà **hai hoặc nhiều bên cùng biết** để chứng minh quyền truy cập hoặc bảo vệ thông điệp. Nó có thể là API key, chuỗi mật khẩu ứng dụng, token tĩnh, khóa ký HMAC hoặc credential được copy vào cấu hình nhiều service.

Shared secret **không tự là lỗi thiết kế trong mọi trường hợp**. Khóa HMAC giữa đúng hai hệ thống, được quản lý và thay định kỳ, có thể phù hợp với một tích hợp giới hạn. Vấn đề nổi bật là **một secret tĩnh được chia sẻ rộng**, không phân biệt workload, dùng nhiều chức năng/đích và khó kiểm soát vòng đời.

### Ba kiểu bí mật thường bị trộn lẫn

| Kiểu | Ví dụ | Đặc tính và rủi ro |
| --- | --- | --- |
| **Shared application key** | Mọi microservice gửi `X-Internal-Key: ...` | Bên nhận chỉ biết “người gọi có khóa”; khó xác định service gốc và thu hẹp quyền |
| **Per-service static secret** | Mỗi service có API key riêng, tồn tại nhiều tháng | Giảm impersonation chéo nhưng vẫn phải phân phối, lưu, xoay và bảo vệ giá trị dài hạn |
| **Short-lived workload credential** | Token/chứng chỉ cấp cho service A theo môi trường, đối tượng đích và thời hạn | Có thể giảm phơi lộ và hỗ trợ định danh riêng; vẫn cần bảo vệ token/key và issuer |

**Không đánh đồng mã hóa với xác thực:** dùng HTTPS để truyền API key hạn chế nghe lén trên đường truyền nhưng **không giải quyết** việc key nằm trong image, log, secret store quyền rộng hay được copy cho mọi workload. Tương tự, mã hóa một secret trong cấu hình không giúp nhiều nếu mọi service đều có quyền giải mã nó.

## 2. Threat model của một shared secret dùng chung

Giả định hệ thống có bốn service: `checkout`, `billing`, `shipping`, `reporting`. Tất cả gửi cùng `SERVICE_API_KEY` khi gọi API nội bộ.

### Khi một workload bị chiếm

1. Kẻ tấn công đọc được biến môi trường, file cấu hình hoặc secret mount trong `shipping`.
2. Khóa chung cho phép gọi API như `billing` hoặc `reporting`, bởi phía nhận không phân biệt identity cụ thể.
3. Audit chỉ ghi `internal-service`, không đủ tin cậy để xác định workload nào thực sự thực hiện thao tác.
4. Thu hồi khóa khiến các service hợp lệ cũng mất quyền, nên đội vận hành có xu hướng trì hoãn rotation.
5. Nếu key được chấp nhận ở nhiều môi trường, khóa staging bị lộ có thể ảnh hưởng production.

### Những đường rò secret ngoài source code

- Image/container layer hoặc file `.env` vô tình được đóng gói.
- Biến môi trường xuất hiện trong crash dump, debug endpoint hoặc công cụ hỗ trợ.
- CI/CD in thông tin kết nối vào job log; token bị copy sang artifact thử nghiệm.
- Secret store/kho cấu hình có IAM cấp cho quá nhiều workload.
- Chat/ticket/onboarding paste key để “sửa nhanh” một tích hợp.
- Key bị gửi qua HTTP proxy, tracing baggage, application metrics hoặc queue message.
- Backup/snapshot giữ bản sao sau khi key gốc đã được đổi.
- Kỹ sư vô tình dùng cùng khóa ở development, staging và production.

Đây là **rủi ro phơi lộ và blast radius**, không phải khẳng định mọi shared secret đều đã bị khai thác. Cần xác định attacker có thể chiếm **một container, một node, một pipeline, một tài khoản cloud** hay cả control plane, vì mỗi mức tạo phạm vi bảo đảm khác nhau.

### Một bất biến bị shared key phá vỡ

> “Khi `shipping` bị chiếm, credential của nó không được phép gọi `billing.refund` hay đọc dữ liệu của tenant không liên quan.”

Nếu cả hai service cùng biết một khóa mở quyền gọi `billing.refund`, bất biến đó **không thể được bảo đảm chỉ bằng việc giữ khóa kín ở shipping**. Phải thiết kế lại **danh tính và quyền hiệu dụng**, hoặc tách credential theo chức năng và điểm chấp nhận.

## 3. Workload identity thay đổi mô hình tin cậy như thế nào?

Thay vì một chuỗi “ai có secret thì được phép”, hệ thống có thể dùng luồng:

1. Nền tảng xác định **workload đang chạy** theo một cơ chế có bảo đảm cụ thể: ServiceAccount và token issuer, danh tính máy/VM/role gắn với runtime, hoặc chứng thư được cấp sau attestation.
2. **Identity issuer/trust domain** phát hành credential hoặc chứng nhận danh tính cho workload có phạm vi đã xác định.
3. Workload trình bằng chứng khi gọi một dịch vụ khác hoặc yêu cầu quyền cloud.
4. Bên nhận kiểm chứng **chữ ký/chứng chỉ, issuer/trust anchor, audience, hạn dùng và danh tính principal**, cùng các điều kiện phù hợp.
5. **Authorization policy** quyết định principal này được làm action nào trên resource nào, tenant nào và trong ngữ cảnh nào.
6. Audit ghi nhận danh tính workload, quyết định quyền, action, resource reference và kết quả; không ghi raw bearer credential.

```mermaid
flowchart TD
    ORCH["Orchestrator/Cloud runtime<br/>gắn workload với principal"] --> ISS["Issuer/Trust domain"]
    ISS -->|"Short-lived token hoặc certificate"| A["Workload A: shipping"]
    A -->|"Credential cho đúng audience"| B["Workload B: billing API"]
    B --> VERIFY["Verify issuer, audience, expiry, subject"]
    VERIFY --> AUTHZ["Authorize action/resource/tenant"]
    AUTHZ -->|"Permit"| OP["Thực hiện thao tác có quyền"]
    AUTHZ -->|"Deny/không xác minh được"| STOP["Không side effect nhạy cảm"]
```

Điểm cốt lõi là **danh tính được phát hành bởi bên có thẩm quyền** và **policy có thể gắn quyền riêng cho từng workload**, chứ không đơn thuần là thay chuỗi API key bằng JWT. Nếu phát hành **cùng một token toàn quyền cho mọi pod**, hệ thống chỉ đổi định dạng credential, chưa đạt mục tiêu.

## 4. Tách Authentication, Identity, Authorization và Attestation

Một trong những lỗi quan trọng nhất là coi **workload đã được xác thực** đồng nghĩa **được gọi mọi API nội bộ**.

| Khái niệm | Câu hỏi | Không tự chứng minh |
| --- | --- | --- |
| **Workload identity** | Đây là principal/service nào? | Principal có quyền trên mọi tài nguyên |
| **Authentication** | Bằng chứng này thực sự thuộc principal đã khai không? | Request được phép thực thi action |
| **Attestation / admission** | Workload có được gắn với môi trường/runtime/workload selector đáng tin theo chính sách không? | Code không có lỗi, node không bị chiếm hoặc dữ liệu luôn đúng |
| **Authorization** | Principal X được làm action Y trên resource Z trong tenant/context C không? | Input đã được parse an toàn, trạng thái nghiệp vụ còn hợp lệ |
| **Delegation** | Workload được hành động thay chủ thể nào, trong giới hạn nào? | Chủ thể đã ủy quyền mọi thao tác hoặc vô thời hạn |
| **Audit** | Có bằng chứng về ai/việc gì/kết quả nào? | Bằng chứng không bị sửa nếu cùng actor có quyền xóa log |

Ví dụ `shipping` có token hợp lệ do issuer tin cậy cấp. `billing` vẫn phải từ chối `POST /refunds` nếu policy chỉ cho `shipping` gọi `GET /shipment-payment-status`. **mTLS xác minh peer workload** cũng không tự cấp quyền hoàn tiền.

### Principal của service khác principal của user

Một request thường có **hai danh tính liên quan**:

- **Workload principal:** chương trình đang gọi, ví dụ `service:shipping`.
- **End-user principal:** user mà chương trình phục vụ, ví dụ `user:alice` trong tenant A.

Nếu `shipping` thay người dùng A gọi `billing`, phía nhận cần biết **quyền của workload để gọi API** và **ngữ cảnh người dùng/tenant/action nếu thao tác dựa trên quyền end-user**. Không được coi token service là bằng chứng user đã đồng ý. Cũng không nên chuyển raw token của user qua mọi hop khi có cách delegation có scope.

## 5. Trước và sau: khóa chung so với danh tính độc lập

### Thiết kế ban đầu: một khóa mọi service cùng biết

```mermaid
flowchart LR
    S["Shipping"] -->|"X-Internal-Key: SHARED"| API["Billing API"]
    R["Reporting"] -->|"X-Internal-Key: SHARED"| API
    C["Checkout"] -->|"X-Internal-Key: SHARED"| API
    API -->|"Nếu key đúng"| ALL["Có thể vào các API được mở bằng key"]
```

Một khi `shipping` bị chiếm và lộ `SHARED`, bên nhận không có bằng chứng độc lập để biết request thực tế đến từ `reporting` hay `checkout`. Log chỉ dựa vào header `X-Caller: reporting` do caller tự khai cũng không khắc phục impersonation.

### Thiết kế mục tiêu: chứng thực riêng và quyền hẹp

```mermaid
flowchart TD
    S["Shipping workload identity"] --> ST["Credential với scope/audience phù hợp"]
    R["Reporting workload identity"] --> RT["Credential khác với principal reporting"]
    ST --> B["Billing API verify + PEP"]
    RT --> B
    B --> POLICY{"Policy theo principal/action/resource"}
    POLICY -->|"Shipping: đọc trạng thái"| READ["GET payment status"]
    POLICY -->|"Reporting: aggregate được phép"| REPORT["Read approved projection"]
    POLICY -->|"Refund ngoài quyền"| DENY["Reject, không tạo refund"]
```

**Không cần cấp một token khác nhau bằng tay cho từng request.** Nền tảng có thể tự cấp và làm mới token/chứng chỉ theo runtime. Tuy vậy, ứng dụng vẫn phải xử lý **token expiry, lỗi refresh, policy không sẵn sàng, request retry và phụ thuộc issuer** theo hướng an toàn.

### Điểm chưa biến mất

Workload identity vẫn thường dựa vào **bí mật mật mã**: private key ở issuer/CA, token ngắn hạn hoặc private key của chứng chỉ ở workload. Chúng cần được bảo vệ. Lợi ích là **ít shared long-lived secret hơn, principal có thể phân biệt được, vòng đời credential và quyền có thể giới hạn hơn**. Nếu một node có thể đọc token của mọi workload hoặc trust issuer bị chiếm, phạm vi ảnh hưởng có thể vẫn lớn.

## 6. Trust chain: từ workload đang chạy đến quyền được chấp nhận

**Trust chain (chuỗi tin cậy)** không bắt đầu ở token mà bắt đầu ở **quy trình gắn danh tính với workload thực**. Một cấu hình mẫu cần trả lời:

1. **Nguồn workload:** ai được deploy mã và chọn ServiceAccount, namespace, role, image hoặc metadata?
2. **Runtime identity binding:** nền tảng dựa vào thuộc tính nào để xác định đây là workload `shipping` chứ không phải một pod giả mạo?
3. **Issuer/trust anchor:** ai được phép ký token/chứng chỉ, key/CA root được quản lý và xoay ra sao?
4. **Credential delivery:** token/key có được cấp vào đúng tiến trình/container, tránh ghi vào image/log và làm mới phù hợp không?
5. **Verifier:** service đích kiểm tra các thuộc tính bắt buộc, gồm **issuer, audience, expiry, subject** và thuật toán/trust domain phù hợp chưa?
6. **Policy enforcement:** danh tính vừa xác minh chỉ có quyền **cần cho hành động trên resource cụ thể** không?
7. **Revocation và audit:** khi workload/role bị gỡ hoặc token bị lộ, quyền có bị hạn chế trong thời gian chấp nhận và có bằng chứng điều tra không?

### Nơi “tin cậy” dễ bị đặt sai

| Điểm | Giả định sai | Câu hỏi kiểm tra |
| --- | --- | --- |
| Token issuer | Mọi JWT ký hợp lệ đều được chấp nhận | Issuer có nằm trong danh sách tin cậy cho **đúng API** không? |
| Audience | Token hợp lệ ở API A cũng dùng được ở API B | `aud` có khớp resource server không? |
| Subject | Caller tự khai `X-Service-Name=shipping` | Subject có xuất phát từ bằng chứng đã verify không? |
| K8s ServiceAccount | Có namespace riêng nên không thể giả mạo | Ai có quyền tạo Pod hoặc gán ServiceAccount trong namespace? |
| mTLS | Có chứng chỉ là đã được hoàn tiền | Có policy riêng cho action/resource không? |
| Cloud IAM | Một role được gắn tên service là đủ | Role có wildcard actions/resources hoặc trust mapping quá rộng không? |
| Audit | Log chứa `service=shipping` do client gửi | Danh tính được rút từ kết quả authenticate hay input tùy ý? |

**Chữ ký đúng không có nghĩa được tin:** token hợp lệ theo issuer X nhưng dùng cho API Y phải bị từ chối nếu trust policy/audience không phù hợp. Ngược lại, token có đúng `aud` nhưng sai issuer, hết hạn hoặc subject không được cấp quyền cũng phải bị từ chối.

## 7. Token ngắn hạn: xác thực đủ điều kiện, không chỉ decode JWT

Trong nhiều kiến trúc, runtime cấp hoặc cung cấp **OIDC/JWT token** chứng minh workload principal. Một payload **đã decode** có thể trông như sau:

```json
{
  "iss": "https://issuer.example.invalid/cluster-a",
  "sub": "system:serviceaccount:commerce:shipping",
  "aud": ["billing-api"],
  "iat": 1900000000,
  "exp": 1900003600,
  "jti": "example-token-id"
}
```

Đây chỉ là **các claim minh họa, không phải token thật**. Decode base64 không phải verify. Bên nhận phải có bước xác minh theo trust configuration của mình, gồm **thuật toán chữ ký cho phép, key của issuer được tin cậy, issuer chính xác, audience phù hợp, `exp`/`nbf` nếu có, thời gian hệ thống, mapping subject và chính sách quyền**.

### Issuer và khóa xác minh

Với JWT ký bất đối xứng, API có thể lấy public keys từ nguồn metadata/JWKS đã được tin cậy, cache có kiểm soát và xử lý key rotation. Không chấp nhận một URL JWKS do caller truyền; không chấp nhận thuật toán `none`, tự đổi từ bất đối xứng sang HMAC, hoặc sử dụng key theo các trường header tùy ý mà không theo policy xác minh.

### Audience là ranh giới chống tái sử dụng credential

Token có `aud=payment-status-api` không nên được nhận ở `refund-admin-api`. Nếu audience được gán quá rộng như `all-internal` và mọi API dùng policy y hệt, một token bị lộ có thể được replay ở nhiều nơi.

### Subject không phải toàn bộ policy

Subject `system:serviceaccount:commerce:shipping` là **một principal định danh**, không có nghĩa mọi Pod trong namespace có quyền xem toàn bộ dữ liệu. Bên đích phải:

- Ánh xạ principal sang service identity được phê duyệt.
- Chỉ cấp action/resource theo nhiệm vụ.
- Xác minh tenant/user delegated context khi nghiệp vụ cần.
- Kiểm tra hạn mức, trạng thái và đối tượng ở thời điểm thực thi.

### Thời hạn và khả năng bị lấy cắp

Token ngắn hạn giảm cửa sổ lạm dụng **so với static key rất dài hạn**, nhưng **bearer token bị đánh cắp vẫn có thể dùng trước khi hết hạn** nếu không có cơ chế ràng buộc bên giữ. Không lưu token trong log/trace; giới hạn nơi có thể đọc token, đường network và quyền API. Tùy rủi ro, dùng sender-constrained credential, mTLS, token binding hoặc credential exchange có phạm vi hẹp; không mặc định JWT là không thể replay.

## 8. Kubernetes ServiceAccount: danh tính workload không phải RBAC toàn năng

Trong Kubernetes, **ServiceAccount** cung cấp identity cho process trong Pod. Nền tảng có thể cấp **projected service account token** qua TokenRequest/bound token mechanism, với audience và thời hạn, để workload trình với verifier phù hợp hoặc trao đổi lấy quyền downstream.

Điều quan trọng là **Kubernetes RBAC** kiểm soát quyền trên Kubernetes API, còn quyền gọi **Billing API, KMS, object storage hay cloud IAM** phải được xác định riêng. Một ServiceAccount tồn tại không tự có quyền mọi dịch vụ ngoài cluster.

### 8.1. Ví dụ manifest chỉ gắn token đúng mục đích

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: shipping
  namespace: commerce
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: shipping-example
  namespace: commerce
spec:
  serviceAccountName: shipping
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.invalid/shipping:training
      volumeMounts:
        - name: billing-identity
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: billing-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: billing-api
              expirationSeconds: 3600
```

Manifest này chỉ mô tả **ví dụ học thuật về projected token dành cho một audience**. Image URL không phải artifact thật; triển khai production còn cần policy cluster, giới hạn quyền Pod, RBAC, network controls, admission và các biện pháp cô lập khác. `automountServiceAccountToken: false` ngăn mount token API mặc định không cần thiết; phần projected token tường minh vẫn được yêu cầu cho một mục đích cụ thể.

### 8.2. Vòng đời credential trong Pod

Với projected token được hỗ trợ, kubelet có thể làm mới token theo cơ chế của runtime. Ứng dụng cần **đọc credential mới qua đường mount được quản lý**, không đọc một lần rồi giữ token hết hạn trong biến global mãi mãi. Khi Pod bị xóa hoặc service account đổi, cần hiểu giới hạn khả năng thu hồi, token còn hiệu lực và hành vi khi API không online.

### 8.3. Đường tấn công ở Kubernetes

- Một actor được quyền tạo Pod hoặc đặt `serviceAccountName` của workload quyền cao có thể tìm cách **mượn danh tính** nếu RBAC/admission không ngăn.
- Một container có thể đọc token từ container khác nếu cùng volume/host permissions sai; ranh giới Pod/node và quyền mount cần review.
- Token được đưa vào log, crash dump hoặc gửi qua webhook có thể trở thành bearer credential bị replay.
- RBAC rộng như `secrets get/list` hoặc tạo Pod/RoleBinding có thể cho phép **leo thang dù token ban đầu có scope hẹp**.
- Pod dùng node quyền cao hoặc endpoint metadata không được giới hạn có thể lấy credential ngoài ý định.
- Một workload dùng **default ServiceAccount** cho nhiều ứng dụng làm giảm khả năng phân biệt và thu hẹp quyền.

**Khuyến nghị thiết kế:** một ServiceAccount theo vai trò workload/threat model, không dùng tài khoản default quyền rộng; giới hạn quyền Kubernetes API, quyền tạo/mount workload và network egress; thử impersonation bằng identity không được phép. Không dựa duy nhất vào namespace để khẳng định cô lập hoàn toàn.

## 9. OIDC Federation: trao đổi danh tính runtime lấy quyền cloud có scope

**Workload identity federation** cho phép một cloud IAM hoặc resource provider **tin một danh tính được issuer bên ngoài cấp**, dựa trên trust policy, rồi cấp **credential có scope và thời hạn**. Điều này có thể thay việc lưu **access key tĩnh của cloud** trong Pod hoặc CI.

```mermaid
sequenceDiagram
    participant W as Workload / CI job
    participant I as Trusted runtime issuer
    participant C as Cloud token/STS endpoint
    participant R as Cloud resource
    W->>I: Nhận short-lived identity assertion
    I-->>W: Token có issuer, subject, audience, expiry
    W->>C: Đề nghị exchange/assume role
    C->>C: Verify issuer, audience, subject + trust policy
    alt Đúng mapping và điều kiện
        C-->>W: Credential tạm, quyền role/policy giới hạn
        W->>R: Truy cập theo credential tạm
        R-->>W: Kết quả theo IAM/resource policy
    else Không đáp ứng
        C-->>W: Reject, không phát credential
    end
```

### Quyết định trust policy cần phân biệt

| Điều kiện | Ví dụ mong muốn | Anti-pattern |
| --- | --- | --- |
| **Issuer** | Tin đúng OIDC issuer của cluster/CI được phê duyệt | Tin mọi issuer có claim `shipping` |
| **Audience** | Token được phát riêng cho cloud federation/STSes tương ứng | Dùng token nhận ở mọi dịch vụ nội bộ |
| **Subject** | Gắn đúng ServiceAccount hoặc repository/ref/workflow đã duyệt | Cho phép wildcard mọi Pod/branch/repository |
| **Environment** | Production chỉ nhận identity production và bước deploy cho phép | Staging và dev dùng chung role production |
| **IAM role** | Chỉ các action/resource thật sự cần | `AdministratorAccess` hay wildcard actions |
| **Session** | TTL, policy bổ sung, audit và giới hạn renew | Credential dài hạn hoặc tự refresh vô hạn không kiểm soát |

### Ví dụ ở các nền tảng

- **AWS:** một workload có thể sử dụng role IAM thông qua cơ chế nhận dạng được hỗ trợ, chẳng hạn federation OIDC/role assumption; trên EKS có các mô hình tích hợp workload–role khác nhau tùy cấu hình. Cần kiểm tra trust relationship, subject/audience và policy của role, không dựa vào một access key IAM user tĩnh.
- **Google Cloud:** workload có thể dựa vào **Workload Identity Federation** hoặc phương án tích hợp danh tính của môi trường chạy, kết hợp điều kiện ánh xạ principal và quyền trên resource đích.
- **Microsoft Azure:** **managed identity** hoặc **federated identity credential** cho phép workload nhận token theo danh tính gắn với runtime/mapping phù hợp; role/resource permissions vẫn cần xác định.
- **CI/CD:** federated OIDC từ một workflow tin cậy tới cloud role triển khai có thể tránh đặt cloud access key dài hạn trong repository secrets; nhưng trust policy phải kiểm tra **đúng repo, branch/tag, environment và điều kiện phát hành**.

Những tên sản phẩm là **minh họa mô hình**, không thay thế tài liệu cấu hình đang áp dụng cho môi trường cụ thể. Không được dùng một trust rule “mọi token của cluster này” nếu chỉ một ServiceAccount phải được deploy production.

## 10. mTLS và SPIFFE/SPIRE: danh tính qua chứng chỉ workload

Với giao tiếp service-to-service, có thể dùng **mutual TLS (mTLS)** để cả client và server xác thực peer bằng chứng chỉ. Một nền tảng như **SPIFFE** định nghĩa định danh workload và định dạng credential (SVID); **SPIRE** là một ví dụ hiện thực hạ tầng cấp phát dựa trên cơ chế xác thực workload phù hợp.

### Hai hình thức credential thường gặp

| Credential | Cơ chế | Lưu ý |
| --- | --- | --- |
| **X.509-SVID** | Chứng chỉ X.509 mang danh tính SPIFFE, dùng với mTLS | Cần kiểm tra CA/trust bundle, SPIFFE ID, thời hạn, private key; policy action riêng |
| **JWT-SVID** | Token JWT mang danh tính workload, thường dùng ở giao diện hỗ trợ token | Là bearer credential nếu không ràng buộc thêm; phải verify issuer/audience/expiry và hạn chế phát tán |

Ví dụ định danh theo trust domain:

```text
spiffe://production.example.invalid/ns/commerce/sa/shipping
spiffe://production.example.invalid/ns/finance/sa/billing
```

Đây là các **ví dụ URI**, không phải mặc định SPIFFE ID do mọi hệ thống tự tạo theo format này. Phần cuối URI là selector do **nền tảng cấp phát và chính sách attestation** định nghĩa; caller không được tự gửi một header `X-SPIFFE-ID` rồi được coi là đã chứng thực.

### Lợi ích và giới hạn mTLS

**Lợi ích:** mỗi workload có danh tính riêng, credential có thể xoay tự động, xác minh peer trên kết nối và giảm phụ thuộc vào một API key chung. **Giới hạn:** mTLS không nói service được xem tài liệu nào, không tự xác thực end-user, và một tiến trình bị chiếm có thể **dùng chính kết nối/credential hợp lệ của nó để gọi sai nghiệp vụ** nếu authorization quá rộng.

### Service mesh/sidecar là một trust boundary cần kiểm tra

Nếu proxy mTLS xác thực peer rồi thêm header `X-Authenticated-Workload`, ứng dụng chỉ nên tin header đó khi:

1. Client bên ngoài **không thể gửi header giả** tới ứng dụng hoặc proxy đã loại/ghi đè.
2. Không có đường gọi trực tiếp đến app port bỏ qua proxy/PEP.
3. Kênh từ proxy tới ứng dụng và quyền cấu hình sidecar được bảo vệ theo threat model.
4. Policy service-to-service **không chỉ allow network**, mà giới hạn principal, action và resource nghiệp vụ.

**Trust domain federation** giữa nhiều cluster/công ty cũng cần phê duyệt rõ: chấp nhận trust bundle của domain khác không mặc nhiên cấp quyền admin cho mọi workload từ domain đó.

## 11. Phân quyền theo workload: identity có tên riêng nhưng vẫn phải least privilege

**Danh tính độc lập chỉ có giá trị bảo mật nếu hệ thống phân biệt được quyền**. Hai service `reporting` và `billing` có thể đều được xác thực qua cùng issuer, nhưng policy phải khác nhau.

### Ví dụ bảng quyền theo action và resource

| Workload principal | Action được phép | Resource/phạm vi | Không được phép |
| --- | --- | --- | --- |
| `shipping` | `payment.status.read` | Payment liên quan shipment được xác minh | `payment.refund.create`, đọc payment token |
| `checkout` | `payment.intent.create` | Merchant/tenant đang xử lý | Hoàn tiền hoặc list mọi payment |
| `refund-worker` | `payment.refund.execute` | Job đã duyệt, merchant và amount được ràng buộc | Tự duyệt refund, đọc key KMS không liên quan |
| `reporting` | `invoice.summary.read` | Projection đã được cho phép theo tenant | Đọc PII/raw payment, ghi giao dịch |
| `notifier` | `recipient.contact.read` | Một mục đích thông báo cụ thể | Đọc full customer DB, đổi role |
| `deploy-production` | `deployment.apply` | Một môi trường và artifact được duyệt | Tạo admin role hoặc sửa audit ngoài workflow |

### Tách quyền gọi API và quyền bên dưới API

Một `shipping` role không được phép gọi `refund` trên API, nhưng nếu cùng container còn có quyền DB `UPDATE payments` hoặc quyền assume role của `refund-worker`, kiểm tra API có thể bị đi vòng. Cần giới hạn **effective permissions** ở database, object storage, KMS, broker, network và quyền kiểm soát runtime.

### Khóa quyền ở đúng lớp

1. **Mạng:** chỉ cho workload cần thiết đến đúng service; network policy là lớp hỗ trợ, không thay identity.
2. **Peer authentication:** bên nhận biết workload thực, không dựa vào IP hoặc header không kiểm chứng.
3. **Action authorization:** principal có quyền gọi hành động cụ thể.
4. **Resource/tenant authorization:** hành động hợp lệ nhưng trên object/tenant nào?
5. **Data-plane permission:** role DB/storage/KMS giới hạn khi logic phía trên sai hoặc workload bị chiếm.
6. **Audit/alert:** dấu vết từ principal đã xác thực cho những thao tác quan trọng.

**Defense in depth** có ý nghĩa khi các lớp không cùng tin một input chưa xác minh. Nếu API và DB cùng lấy `tenantId` trực tiếp từ request, ta không thực sự có hai lớp độc lập ngăn lộ tenant.

## 12. Ủy quyền theo người dùng: workload identity không thay end-user context

Một workload thường thực hiện hành động vì có người dùng hoặc hệ thống yêu cầu. Cần phân biệt **ai đang chạy code** với **ai có quyền ra yêu cầu nghiệp vụ**.

Giả sử user A thuộc tenant A yêu cầu `checkout` hoàn tiền cho đơn của tenant B. Dù `checkout` có workload token hợp lệ, `billing` không được tự coi mọi request từ `checkout` đều được phép.

### Hai quyết định khác nhau

```mermaid
flowchart TD
    U["End-user U trong tenant A"] --> API["Checkout API: verify end-user"]
    API --> CONTEXT["Verified user + tenant + order context"]
    CONTEXT --> W["Checkout workload identity"]
    W --> TOKEN["Delegated grant/token theo action + audience"]
    TOKEN --> BILLING["Billing API: verify workload và delegation"]
    BILLING --> AUTHZ{"Authorized on this order?"}
    AUTHZ -->|"Có"| OP["Create permitted payment action"]
    AUTHZ -->|"Không / lỗi"| REJECT["Không thực thi"]
```

Một cơ chế **delegation/token exchange** có thể giúp service A nhận token dành cho service B, mang subject/actor, audience, action, resource, tenant và expiry theo chính sách. **Không phải mọi hệ thống đều cần cùng một chuẩn delegation**, nhưng luôn cần hợp đồng rõ về quyền và nguồn của các thuộc tính.

### Ba sai lầm phổ biến

- **Token forwarding không kiểm soát:** chuyển nguyên access token của user qua mười service; token có audience/scope không phù hợp và xuất hiện ở queue/log.
- **Service account toàn quyền:** downstream chỉ kiểm tra `checkout` là service tin cậy rồi thực hiện mọi refund không xét user/resource.
- **Tin `X-User-ID` tùy ý:** service nhận `X-User-Role: admin` do caller gửi, không kiểm tra delegation hoặc kênh đã chứng thực.

**Đặc biệt với tác vụ bất đồng bộ:** user tạo job lúc 10:00, worker chạy lúc 11:00. Nếu user bị thu hồi quyền, nghiệp vụ phải quy định **recheck tại thời điểm thực thi** hoặc dùng grant được cấp có scope/thời hạn/đối tượng rõ. Không dùng một cờ `approved=true` không có chứng cứ hoặc access token người dùng hết hạn được giữ trong message.

## 13. Token exchange: giảm quyền khi vượt ranh giới dịch vụ

Một workload identity assertion có thể dùng để **đổi lấy access token chỉ dành cho API đích**. Điều này giới hạn nơi credential được chấp nhận và quyền nó mang, thay vì chia sẻ token toàn cục.

### Ví dụ contract ở mức kiến trúc

```json
{
  "requesterWorkload": "spiffe://production.example.invalid/ns/commerce/sa/checkout",
  "requestedAudience": "billing-api",
  "requestedAction": "payment.status.read",
  "resourceRef": "payment-731",
  "tenantRef": "tenant-A",
  "purpose": "complete-order-checkout"
}
```

Đây là **đầu vào mô tả một yêu cầu quyền**, không phải chứng cứ rằng caller đã có quyền. Token service/STS phải xác minh danh tính workload thực, mapping, resource và policy; **caller không được tự yêu cầu quyền cao hơn bằng cách sửa JSON**.

### Ví dụ pseudocode ở resource server

```ts
type WorkloadPrincipal = Readonly<{
  id: string;
  trustDomain: string;
}>;

type VerifiedDelegation = Readonly<{
  subjectId: string;
  tenantId: string;
  audience: string;
  actions: readonly string[];
  resourceId: string;
  expiresAt: number;
}>;

async function readPaymentStatus(request: Request, paymentId: string) {
  // Hàm này phải kiểm tra chữ ký/trust anchor, iss/aud/exp/subject.
  const workload: WorkloadPrincipal | null =
    await identity.verifyWorkloadPeer(request, "billing-api");
  if (!workload) return response(401, { code: "UNAUTHENTICATED" });

  // Delegation được kiểm chứng riêng; text từ header không đủ.
  const grant: VerifiedDelegation | null =
    await delegation.verifyFor(request, workload, "billing-api");
  if (!grant) return response(403, { code: "DELEGATION_REQUIRED" });

  const payment = await payments.findWithinTenant(grant.tenantId, paymentId);
  if (!payment || grant.resourceId !== payment.id) {
    return response(404, { code: "NOT_FOUND" });
  }
  if (!grant.actions.includes("payment.status.read")) {
    return response(403, { code: "FORBIDDEN" });
  }
  if (grant.expiresAt <= clock.nowSeconds()) {
    return response(403, { code: "GRANT_EXPIRED" });
  }

  const decision = await policy.evaluate({
    callerWorkload: workload.id,
    endUser: grant.subjectId,
    tenant: grant.tenantId,
    action: "payment.status.read",
    paymentId: payment.id
  });
  if (decision.kind !== "PERMIT") {
    return response(403, { code: "FORBIDDEN" });
  }
  return response(200, { paymentId: payment.id, status: payment.status });
}
```

**Đây là mã giả, không phải thư viện chạy được.** Các điều kiện quan trọng bị ẩn trong `verifyWorkloadPeer` và `verifyFor`: token không được tự khai audience, chữ ký/phương pháp kiểm chứng được phép, `grant` thực sự ràng buộc với workload/caller, và authorization còn hiệu lực. Không nên dùng header plain text như nguồn `VerifiedDelegation`. Service cần kế hoạch xử lý exception/timeouts theo **fail secure**.

### Trường hợp không cần ủy quyền người dùng

Một batch settlement được kích hoạt bởi lịch hệ thống có thể không có end-user. Khi đó principal chịu trách nhiệm là **batch workload** và policy theo nhiệm vụ/trạng thái đã phê duyệt. Không nên tạo user ảo `admin` để vượt authz. Ghi rõ **hành động machine-to-machine** nào được cấp quyền độc lập với user.

## 14. Credential lifecycle: bootstrap, phân phối, gia hạn và thu hồi

Chuyển sang workload identity không thành công nếu chỉ thay shared API key bằng **một token dài hạn được copy vào image**. Cần xem toàn bộ vòng đời:

| Giai đoạn | Câu hỏi | Thiết kế mong muốn |
| --- | --- | --- |
| **Bootstrap** | Workload đầu tiên chứng minh “tôi là ai” bằng gì? | Runtime/orchestrator attestation hoặc identity binding có kiểm soát |
| **Provisioning** | Ai được gắn service identity/role cho một workload? | RBAC/admission/IAM chỉ dành cho chủ thể được phép |
| **Issuance** | Issuer cấp credential nào, audience và TTL bao nhiêu? | Credential có đúng scope, hạn dùng và trust policy |
| **Delivery** | Credential đi tới container/process thế nào? | Mount/metadata/agent có quyền truy cập và ghi log phù hợp |
| **Use** | API chấp nhận credential theo điều kiện nào? | Verify issuer/subject/aud/exp, policy action/resource |
| **Renewal** | Token hết hạn thì ai refresh? | Runtime hoặc SDK tự làm mới, ứng dụng đọc token mới an toàn |
| **Revocation** | Khi workload bị gỡ hoặc bị nghi lộ thì ngăn gì? | Gỡ trust/role, revoke khi hỗ trợ, TTL ngắn, chặn principal |
| **Rotation** | Issuer key/CA/bundle thay đổi ra sao? | Hỗ trợ overlap hợp lý và test rollback an toàn |
| **Decommission** | Xóa service/tenant/env thì sao? | Gỡ policy, federation mapping, runtime identity và audit |

### Bootstrap là gốc của sự tin cậy

Nếu bất kỳ developer nào cũng tạo Pod mang ServiceAccount `billing-production`, cơ chế phát token có thể **chứng thực đúng Pod vừa được tạo** nhưng kết quả vẫn là quyền bị chiếm. Cần review **quyền tạo Pod, thay service account, sửa annotation/trust mapping, chỉnh image, dùng host mounts hoặc chạy privileged workload**.

Tương tự, nếu CI bất kỳ branch nào có thể nhận identity triển khai production, bỏ static access key không ngăn actor từ PR chưa duyệt lấy quyền cloud.

### Short-lived credential không có nghĩa revoke tức thời

Token ký độc lập có thể được dịch vụ chấp nhận đến hạn `exp` nếu không có cơ chế kiểm tra trạng thái mới. Xóa một workload, xóa ServiceAccount hay sửa policy **không đồng nghĩa mọi bản token đã cấp lập tức vô hiệu ở mọi verifier offline**. Thiết kế cần xác định:

- TTL và khoảng thời gian rủi ro chấp nhận được.
- Nơi có thể enforce revocation/denylist hoặc cập nhật policy.
- Có cần kiểm tra online cho hành động rất nhạy cảm không?
- Thời gian cache token/decision và ảnh hưởng khi key rotation.
- Quy trình containment khi identity issuer hoặc node bị chiếm.

### Gia hạn và thời gian hệ thống

Workload cần có logic gia hạn **trước khi hết hạn**, jitter/backoff phù hợp để tránh refresh đồng loạt, nhưng không được dùng `expiredTokenAllowed=true` khi issuer tạm lỗi. Nên quan sát thời hạn token, clock skew và lỗi chứng chỉ; đặt khoảng dung sai đồng hồ theo policy, không vô hạn.

## 15. Khi shared secret vẫn có thể cần thiết

Nguyên tắc “thay shared secret” không phải mệnh lệnh **cấm mọi khóa chia sẻ**. Một số hệ thống legacy, nhà cung cấp bên ngoài hoặc thiết bị không hỗ trợ identity federation, mTLS hay short-lived credential. Khi đó có thể tiếp tục dùng **secret được quản trị tốt** như phương án chuyển tiếp.

### Các biện pháp giảm rủi ro nếu còn dùng API key

1. **Không dùng một key cho nhiều service/tenant/environment** nếu có thể tách.
2. **Một key, một purpose, một receiver:** API key A chỉ gọi endpoint cần thiết, không là “internal admin”.
3. Lưu trong secret manager có quyền đọc hẹp; không commit source, build image hoặc viết log.
4. Cấp quyền theo môi trường, dùng HTTPS và giới hạn network theo threat model.
5. Có rotation và khả năng **hai phiên bản ngắn hạn chồng lấn** để tránh downtime, sau đó thu hồi bản cũ.
6. Giám sát key use theo định danh người dùng/consumer; hạn chế replay/rate/TTL khi provider hỗ trợ.
7. Có owner và kế hoạch loại bỏ; ưu tiên chuyển các endpoint nhạy cảm hoặc nhiều consumer trước.

### Phân biệt mật khẩu database với identity service

Một thư viện DB có thể chỉ hỗ trợ password, ngay cả khi workload dùng cloud role để truy cập nơi khác. Khi chưa thể thay cơ chế DB, **mật khẩu DB per-workload được xoay bởi secret manager** vẫn tốt hơn **một DB superuser password dùng chung khắp cluster**. Ở nơi công nghệ hỗ trợ, cân nhắc auth bằng role/token ngắn hạn, nhưng phải kiểm tra connection pool, TTL, reconnect và database grants.

**Kết luận thực dụng:** lựa chọn không chỉ là “shared key xấu, identity tốt”, mà là **mức nhận diện, phạm vi quyền, thời hạn, khả năng thu hồi và tính khả thi vận hành**. Nếu federation bị cấu hình wildcard và mọi workload nhận admin role, rủi ro có thể còn lớn hơn một key được giới hạn đúng.

## 16. Workload identity ở CI/CD: bảo vệ đường lên production

Một pipeline build có thể cần đăng artifact vào registry, deploy hạ tầng hoặc đọc secret phát hành. Đặt `CLOUD_ACCESS_KEY` cố định trong mọi workflow làm tăng rủi ro từ repository, dependency, fork, job log và tài khoản runner.

Một mô hình federation có thể là:

```mermaid
flowchart TD
    PR["Pull request / code chưa được duyệt"] --> CHECK["Build/tests theo quyền thấp"]
    CHECK --> REV["Approval + protected branch/environment"]
    REV --> JOB["Deployment job được phép"]
    JOB --> OIDC["OIDC assertion từ CI issuer"]
    OIDC --> TRUST["Cloud trust policy: repo/ref/env/audience"]
    TRUST -->|"Matched"| ROLE["Temporary deploy role có scope"]
    ROLE --> PROD["Đúng artifact / environment"]
    TRUST -->|"Not matched"| DENY["Reject"]
```

### Bất biến bắt buộc

> **Một pull request chưa được duyệt không thể nhận production deployment credential chỉ bằng cách thay tên job, environment, branch hoặc subject claim trong cấu hình.**

Các kiểm soát đi kèm: workflow permission tối thiểu; không cho job không tin cậy sửa script deploy chạy với quyền cao; bảo vệ protected environment/branch và artifact provenance; ràng buộc trust policy vào claim do CI issuer thật cấp; tách read/test identity khỏi release identity; giảm quyền cloud role và kiểm tra quyền thay IAM.

**OIDC CI token không chứng minh artifact tốt hoặc code không độc hại.** Nó chỉ cung cấp bằng chứng danh tính workload CI theo những thuộc tính issuer cam kết. Nếu attacker kiểm soát bước script có quyền triển khai, có thể lạm dụng **role hợp lệ**. Vì vậy, phải bảo vệ pipeline, code review, dependency và môi trường chạy job song song với identity.

## 17. Sai lầm thiết kế: workload identity bị biến thành shared secret kiểu mới

Chuyển đổi hình thức credential chưa đủ. Một số anti-pattern:

| Anti-pattern | Vì sao sai | Thiết kế thay thế |
| --- | --- | --- |
| Mọi Pod dùng một ServiceAccount `default` có quyền rộng | Không phân biệt workload, khó thu hồi và cô lập | ServiceAccount theo nhiệm vụ, policy hẹp, kiểm tra quyền Pod assignment |
| Mọi service dùng token cùng `aud=all-services` | Token bị lộ có thể được replay ở nhiều API | Token theo audience/resource và authz riêng |
| Verify JWT bằng `decode()` hoặc tin `X-Service-Name` | Claim/header có thể giả mạo | Verify chữ ký, issuer/trust anchor, aud/exp/sub và kênh |
| Trust policy federation dùng subject wildcard | Một Pod/branch không được phép có thể nhận role cao | Allowlist subject/repo/env/SA cụ thể, điều kiện trust đủ chặt |
| Có mTLS thì bỏ mọi authorization | Service đã xác thực vẫn có thể gọi resource ngoài quyền | PEP theo principal + action + object + tenant |
| Service token được đưa vào queue/log | Bearer credential tồn tại ở nhiều sink khác quyền | Job reference + workload auth riêng ở worker; redaction |
| Copy cert/key vào Docker image | Credential dài hạn và cùng key ở mọi replica/bản build | Cấp phát/runtime rotation, filesystem và secret ACL |
| Fallback sang root/shared API key khi token hết hạn | Lỗi issuer tạo nhánh nâng quyền | Hold/retry có giới hạn, fail secure, báo lỗi vận hành |
| Workload bị chiếm có thể tự gán identity khác | Bỏ qua giới hạn principal dù token đúng chữ ký | Giới hạn Pod/role assignment, node metadata, impersonation |
| Không kiểm soát DB role vì đã có identity ở HTTP | Runtime có thể bỏ qua API và truy cập data plane | Effective DB/IAM/storage policy theo workload |

### Câu hỏi phản biện

> Nếu attacker chiếm một tiến trình `shipping`, họ có thể dùng danh tính hiện tại để làm gì **mà không sửa token, không có quyền user và không đánh cắp credential của service khác**?

Nếu câu trả lời là “đọc mọi secret, tạo refund, xóa mọi object”, danh tính có thể đã **cấp đúng người nhưng quá nhiều quyền**. Workload identity không thay **least privilege**.

## 18. Confused deputy, SSRF và credential endpoint

Workload thường có quyền truy cập tài nguyên mà người dùng trực tiếp không có. Ví dụ một service đọc URL do client cung cấp, gọi một backend nội bộ hoặc cloud metadata/credential endpoint. Nếu kẻ tấn công điều khiển destination, họ có thể **mượn vị trí mạng và identity của service**, gây **server-side request forgery (SSRF)** hoặc hành động ngoài quyền.

### Phân biệt ba mối đe dọa

1. **Credential theft:** attacker lấy token/private key từ process, file hoặc metadata endpoint.
2. **Credential misuse in place:** attacker không cần lấy token, chỉ yêu cầu service bị chiếm **gửi request hợp lệ bằng danh tính của nó**.
3. **Confused deputy:** một user ít quyền truyền resource/target khiến service có quyền cao làm việc ngoài quyền user.

### Ví dụ request sai thẩm quyền

```http
POST /download-from-url
Content-Type: application/json

{"url":"http://internal-metadata.example.invalid/credentials"}
```

Địa chỉ trên chỉ mang tính **minh họa**, không phải endpoint thật. Nếu backend tự truy cập URL do user kiểm soát bằng mạng/identity có quyền cao, nó có thể bị lợi dụng để lấy thông tin đặc quyền hoặc gọi API nội bộ. Dù credential được cấp động, SSRF vẫn có thể truy cập **điểm lấy credential** nếu network/runtime không chặn.

### Kiểm soát thực tế

- Hạn chế **egress** tới những địa chỉ/giao thức thật sự cần; với URL nhập từ user, kiểm tra scheme, hostname, IP đích và redirect, tránh DNS rebinding và parser mismatch.
- Không cho workload nghiệp vụ gọi credential endpoint của **workload khác**, node hoặc cloud role quyền cao.
- Dùng các cơ chế hardening của nền tảng để giới hạn container có thể nhận/đọc credential.
- Không dùng shared host mount/privileged container khi không cần; bảo vệ private key và token mount khỏi process không liên quan.
- Bên nhận API kiểm tra **action/resource/tenant** thay vì “service đã xác thực nên được làm mọi việc”.
- Với hành động thay user, bảo vệ user delegation và không cho caller tùy chọn destination/key/role một cách không kiểm soát.

**Một token ngắn hạn bị lộ vẫn đủ nguy hiểm trong khoảng hiệu lực của nó.** Cần hạn chế cả **điểm phát hành**, **nơi lưu**, **nơi chấp nhận token**, và **quyền hiệu dụng**.

## 19. Đa tenant và đa môi trường: danh tính phải có ngữ cảnh rõ

Một SaaS có nhiều tenant A/B nhưng cùng một `billing-worker` process, hoặc nhiều workload cùng chạy ở staging/production. Cần phân biệt:

- **Workload identity:** `billing-worker` là ứng dụng/công việc được cấp phát.
- **Tenant context:** job hiện tại thuộc khách hàng/đơn vị nào, có quyền trên resource nào.
- **Environment/trust domain:** staging, production, cluster, account hoặc vùng địa lý.
- **Delegated user/business authority:** ai yêu cầu và phê duyệt hành động.

### Không dùng danh tính workload làm quyền tenant toàn cục

Một worker service có token hợp lệ vẫn không được tự chọn `tenantId=B` trong message và đọc dữ liệu B nếu job thuộc A. Trong multi-tenant data path, cần:

1. **Job registry đáng tin** lưu tenant, resource, action, trạng thái và nguồn ủy quyền.
2. Worker lấy context từ registry, không tin `tenantId`/role/approval được producer tùy ý gửi.
3. Truy cập dữ liệu được giới hạn theo tenant/role ở repository/DB/storage.
4. Tách runtime identity/role hoặc worker pool theo tenant/nhóm rủi ro khi data plane chung quá nhiều đặc quyền.
5. Test worker job A rồi B để phát hiện tenant context/session/cache/file tạm bị lưu lại.

### Dev/Staging/Production phải là ranh giới quyền

Một token staging được ký bởi issuer tin cậy nào đó không vì thế có quyền production. Cần:

| Ranh giới | Kiểm soát cần thiết |
| --- | --- |
| **Issuer/trust domain** | Production chỉ tin nguồn identity được phê duyệt; xác minh đúng issuer |
| **Audience/resource** | Token dành cho staging không hợp lệ trên production API |
| **Subject/environment mapping** | CI branch dev không assume production deploy role |
| **Cloud account/role** | Giảm rủi ro cross-env nhờ IAM/resource boundary thực |
| **Database/storage** | Runtime staging không truy cập dữ liệu production theo mặc định |
| **Logs/metrics** | Không đưa token/secret production sang sink dev/test |

**Không chỉ dựa vào một claim `environment=production` trong request tự khai.** Mọi mapping phải gắn với issuer/runtime identity và trust policy có khả năng xác minh. Nếu staging và prod cùng dùng một root CA, cũng cần giới hạn danh tính/audience/authorization để tránh cross-env.

## 20. Fault model: khi danh tính hoặc policy không sẵn sàng

Một thiết kế workload identity phụ thuộc issuer, trust bundle, đồng bộ thời gian và nơi phân phối credential. Khi lỗi, không được đổi sang nhánh quyền rộng để giữ uptime.

| Điều kiện | Hành vi nguy hiểm | Hành vi phù hợp cần kiểm thử |
| --- | --- | --- |
| Không đọc được projected token | Dùng `GLOBAL_INTERNAL_KEY` không kiểm soát | Dừng/hoãn thao tác cần identity, alert |
| Token hết hạn | Bỏ `exp` hoặc cho phép vô hạn | Refresh đúng quy trình hoặc từ chối |
| Issuer không tin cậy | Chấp nhận token nếu `sub` giống đúng service | Reject, không phát credential |
| Sai `aud` | Accept mọi JWT hợp lệ trong cluster | Reject token không dành cho API |
| JWKS/CA bundle rotation | Tắt signature verification khi key mới | Xử lý đổi khóa theo quy trình, fail secure |
| Clock skew lớn | Bỏ kiểm tra `nbf/exp` | Đồng bộ thời gian, tolerance giới hạn |
| STS/federation timeout | Assume role admin tạm thời | Retry có giới hạn, queue/hold và cảnh báo |
| Workload bị thu hồi | Token cache được dùng vô thời hạn | Policy update/TTL phù hợp, chặn principal |
| mTLS không xác thực peer | Dùng HTTP plain kèm `X-Service-ID` | Không thực hiện thao tác đặc quyền |
| Delegation của user thiếu | Tin service identity là quyền của user | Từ chối/hoãn action phụ thuộc user |
| K8s ServiceAccount bị gán sai | Bỏ kiểm tra role vì “cluster nội bộ” | Admission/RBAC, cách ly identity bị lạm dụng |
| Queue job nhận lại sau policy đổi | Dùng grant stale/tenant cũ | Recheck/expiry/version policy như thiết kế |
| Audit pipeline lỗi | Tắt authz hoặc ghi `Permit` giả | Bảo toàn security gate; xử lý audit theo chính sách |
| Role cloud bị nới quyền | Chỉ test chữ ký token và coi là đủ | Permission diff, runtime access test, rollback |

### Fail secure không đồng nghĩa dừng mọi tính năng

Nếu issuer tạm lỗi, một endpoint trả **nội dung công khai, không phụ thuộc identity** có thể tiếp tục phục vụ. Nhưng thao tác tạo refund, lấy dữ liệu riêng, thay policy hoặc phát hành key **không thể dựa vào quyền chưa được chứng minh**. Cần xác định các luồng công khai/đã được cho phép hoạt động độc lập để tránh outage lan rộng, không dùng fail-open.

### Kiểm tra side effects, không chỉ HTTP status

API trả `503` không đủ nếu message đã enqueue, worker đã chạy hoặc storage đã phát link truy cập. Với các giao dịch có tác dụng ngoài process, sử dụng transaction/outbox, idempotency, private staging và kiểm soát trạng thái tại điểm thực thi. Đối với authorization phụ thuộc user, kiểm tra thời điểm tạo job và thời điểm chạy theo quy tắc hiệu lực đã ghi.

## 21. Observability: nhận diện đúng workload mà không làm lộ credential

Workload identity có thể cải thiện **attribution** của request: thay vì `caller=internal`, log có thể ghi principal đã xác thực, action, resource class, kết quả policy và correlation ID. Nhưng chính token/chứng chỉ/private key không nên xuất hiện trong log.

### Log dữ liệu phù hợp

```json
{
  "event": "service_authz_decision",
  "callerWorkload": "shipping",
  "targetService": "billing",
  "action": "payment.status.read",
  "resourceRef": "payment-ref-731",
  "tenantRef": "tenant-A",
  "policyVersion": "v42",
  "decision": "PERMIT",
  "requestId": "req-example-010"
}
```

Các ID ở đây là ví dụ; trong production cần đánh giá **độ nhạy của resourceRef, tenantRef và các correlation IDs**, chính sách retention và quyền người xem log. **Không log raw JWT, private key, `Authorization` header, presigned URL hoặc credential provider response**.

### Các chỉ số giúp phát hiện cấu hình sai

- Tỉ lệ request bị từ chối vì **issuer/audience/subject/trust domain** không khớp.
- Token/cert **gần hết hạn** hoặc refresh lỗi, theo workload và môi trường.
- Số lần workload thử gọi **action ngoài quyền**, role assume fail, KMS decrypt deny, DB access deny.
- Credential/hạ tầng identity được cấp cho **workload mới hoặc ServiceAccount mới** ngoài quy trình.
- Thay đổi trust policy (wildcards), role bindings, CA/JWKS hoặc federated credential mapping.
- Những service còn dùng shared key cũ và các lần dùng sau thời hạn cutover.
- Kết quả retry/queue delay liên quan lỗi token và tác dụng phụ không mong muốn.

**Không suy ra an toàn từ việc “không có deny”.** Nếu policy cho phép mọi thứ, hệ thống có thể không ghi deny nào. Cần đo **tập quyền đã cấp**, các request trong các kịch bản test bị chặn, và các thay đổi cấu hình theo thời gian.

## 22. Case Study: SaaS thanh toán chuyển từ một API key chung

### 22.1. Hệ thống trước chuyển đổi

Một SaaS hỗ trợ nhiều cửa hàng dùng `OrderAPI`, `PaymentAPI`, `RefundWorker`, `ReportingJob`, `NotificationWorker` và một hệ thống CI/CD. Tình trạng hiện tại:

1. Mọi service dùng cùng `PAYMENT_INTERNAL_KEY`, được copy vào biến môi trường.
2. `PaymentAPI` chỉ kiểm tra key ở gateway, không phân biệt `refund` với `status.read`.
3. `RefundWorker` có role DB đọc/ghi mọi tenant để “tránh lỗi quyền”.
4. Message queue chứa `tenantId`, `userId`, `approved` do producer gửi.
5. `NotificationWorker` không cần dữ liệu payment nhưng cũng có key nội bộ nên gọi được Refund API.
6. CI staging có secret dùng được ở production và tự deploy từ nhiều branch.
7. App log raw headers khi HTTP lỗi, đôi lúc ghi key/tokens.
8. Khi key gần hết hạn hoặc bị đổi, thao tác retry chuyển sang `ADMIN_FALLBACK_KEY`.
9. Một service có tính năng tải URL bên ngoài và có thể truy cập endpoint nội bộ.
10. Không có danh sách đầy đủ nơi secret cũ được sử dụng; việc rotate phải phối hợp thủ công.

### 22.2. Mục tiêu bảo mật

> **Một credential của NotificationWorker, dù lộ ra hoặc process bị chiếm, không thể dùng trực tiếp để tạo refund, đọc raw payment hoặc assume role của RefundWorker.**

> **RefundWorker chỉ được thực thi job đã được phê duyệt và gắn đúng tenant, payment, amount, trạng thái; không dùng claim `approved` trong message làm bằng chứng.**

> **Một token/role staging hoặc CI job chưa được bảo vệ không thể được chấp nhận cho hành động production.**

> **Bất kỳ lỗi issuer/STS/PDP nào cũng không được tạo quyền admin fallback hoặc phát sinh refund trái phép.**

Các mục tiêu này có thể kiểm thử bằng **danh tính runtime thật**, không chỉ kiểm tra thư viện xác minh JWT.

### 22.3. Kiến trúc mục tiêu

```mermaid
flowchart TD
    USER["User / tenant A"] --> ORDER["OrderAPI: user authn/authz"]
    ORDER --> REG["Trusted refund request registry"]
    REG --> Q["Queue: refund request ID"]
    Q --> WORKER["RefundWorker: workload identity riêng"]
    ISS["K8s/cloud identity issuer"] --> ORDER
    ISS --> WORKER
    ISS --> REPORT["Reporting workload identity"]
    ISS --> NOTIF["Notification workload identity"]
    WORKER -->|"Token cho đúng audience"| PAY["PaymentAPI verify + PEP"]
    REPORT -->|"Only allowed projection"| PAY
    NOTIF -->|"No refund role"| PAY
    PAY --> POLICY{"Service + user/business policy"}
    POLICY -->|"Permit"| DB[("Payment DB theo tenant/role")]
    POLICY -->|"Deny/Unknown"| STOP["Không refund"]
    CTRL["Protected CI/CD + IAM policy"] --> ISS
    CTRL --> PAY
```

**Sơ đồ là phương án thiết kế, không chứng minh các role đã được cấu hình.** Các giới hạn về DB, queue, role cloud, network và runtime cần có bằng chứng tương ứng.

### 22.4. Phân quyền workload theo nhiệm vụ

| Workload | Cần làm | Không được phép |
| --- | --- | --- |
| `order-api` | Đọc trạng thái thanh toán cho đơn được phép, tạo yêu cầu refund theo chính sách | Gọi trực tiếp lệnh hoàn tiền đặc quyền nếu chưa duyệt |
| `refund-worker` | Lấy job đáng tin và thực thi refund theo amount/tenant/approval | Tự tạo/duyệt job, thay policy, đọc dữ liệu mọi tenant |
| `reporting` | Đọc projection/tổng hợp payment được duyệt | Đọc token/secret thanh toán, tạo refund |
| `notification` | Gửi thông báo từ event tối thiểu | Truy cập payment detail/refund API |
| `deploy-production` | Deploy artifact đã được duyệt tới môi trường chỉ định | Tự cấp wildcard IAM hoặc bỏ qua pipeline gate |

### 22.5. Chuyển đổi một luồng Refund

```mermaid
sequenceDiagram
    actor U as User tenant A
    participant O as OrderAPI
    participant J as Trusted Job Registry
    participant Q as Queue
    participant W as RefundWorker
    participant I as Token issuer/STS
    participant P as PaymentAPI/PEP
    participant D as Payment DB
    U->>O: Yêu cầu refund một payment
    O->>O: Verify user, tenant, order và policy
    O->>J: Tạo refund request (scope, amount, state)
    O->>Q: Enqueue job ID
    Q->>W: Job ID
    W->>J: Tải và kiểm tra job, lease, approval
    W->>I: Nhận credential workload đúng audience
    I-->>W: Short-lived credential
    W->>P: Request refund với credential và scoped job
    P->>P: Verify identity, service permission + business policy
    P->>D: Commit nếu state/amount/version hợp lệ
    D-->>P: Outcome
    P-->>W: Scoped result
    W->>J: Mark completed/idempotent
```

Ở bước worker thực thi, có thể kiểm tra lại quyền hoặc sử dụng grant được ủy quyền hợp lệ theo **quy tắc nghiệp vụ và thời hạn**, nhưng không lấy `approved=true` trong message làm quyết định. Cần idempotency để một message bị gửi lặp không hoàn tiền hai lần.

### 22.6. Kết quả mong muốn và rủi ro còn lại

Khi `NotificationWorker` bị chiếm, attacker **không được** quyền trực tiếp `payment.refund.execute`, không có payment DB privilege và không tự assume identity `refund-worker`. Nếu `RefundWorker` bị chiếm, quyền và quy trình trạng thái vẫn giới hạn job/tenant/amount theo threat model; nếu worker giữ role trên nhiều tenant, cần chỉ ra rủi ro còn lại và khi nào phải tách pool/role.

**Rủi ro còn lại:** issuer/CA/STS, cluster admin, CI/CD, trust policy, worker runtime và các hệ thống bên ngoài vẫn là tài sản nhạy cảm. Nếu attacker chiếm toàn quyền cluster và có thể mount token/đổi identity của mọi service, bảo đảm chống một Pod đơn lẻ bị chiếm không còn áp dụng nguyên vẹn.

## 23. Migration Playbook: loại bỏ shared secret theo giai đoạn

Một hệ thống lớn khó bỏ `INTERNAL_API_KEY` trong một lần triển khai. Cần migration có kiểm soát để tránh **dual-mode fallback kéo dài** và giữ khả năng rollback **không mở quyền**.

### Giai đoạn 1 — Inventory và đo phạm vi quyền hiện tại

1. Liệt kê **service, job, CI runner, SDK, gateway, route, environment** còn dùng key.
2. Xác định key được lưu ở đâu: secret manager, Pod mount, file, CI variable, log, backup hoặc image.
3. Liệt kê action/resource mà key **thực tế được chấp nhận**, không chỉ tài liệu mô tả.
4. Phân nhóm consumer theo nhu cầu và mức nhạy cảm; xác định ai có thể bị ảnh hưởng khi key bị revoke.
5. Chọn owner, threat model, mục tiêu cần phân quyền và phương án phát credential.

### Giai đoạn 2 — Xây trust chain và policy mới

1. Gắn identity riêng cho workload, môi trường và principal role.
2. Định nghĩa issuer/trust anchor, token audience, subject mappings, TTL và trust-policy conditions.
3. Tạo PEP ở API và data plane, quyền theo action/resource/tenant.
4. Thiết kế refresh/revocation, observability, audit, rate limit và failure behavior.
5. Xác minh quyền Pod/CI có thể cấp identity; khóa các đường impersonation.

### Giai đoạn 3 — Chạy song song có giới hạn

Trong thời gian chuyển đổi, một API có thể chấp nhận **cả phương thức cũ và mới** ở một số endpoint. Đó là thời gian nguy cơ cao vì **đường cũ vẫn là bypass**:

- Chỉ cho phép fallback cũ đối với **consumer rõ danh tính, endpoint và thời hạn cụ thể**; không dùng `if newAuthFails then oldAdminKey`.
- Ghi metrics `auth_method=legacy_key` ở mức phù hợp, không ghi raw key.
- Chạy negative tests cho cả đường cũ và mới; so sánh role/privilege.
- Không cho key cũ tiếp tục được chấp nhận vô hạn vì service “chưa kịp nâng cấp”.
- Bảo vệ đường rollback: rollback binary không được **tự bật lại quyền wildcard** đã đóng.

### Giai đoạn 4 — Cutover và thu hồi

1. Chuyển từng service sang workload identity được cấp đúng audience, xác minh end-to-end và lỗi retry.
2. Kiểm tra audit attribution cho principal thật, không còn nhiều service dùng chung tên.
3. Loại đường API key cũ khỏi PEP, thu hồi hoặc vô hiệu hóa tại verifier/secret manager.
4. Chặn khả năng tiếp cận phiên bản key cũ trong CI và secret mounts; xử lý bản sao log/backup theo chính sách.
5. Giữ alert nếu có legacy usage; xác định nguy cơ token/key tồn tại trong thời hạn còn hiệu lực.
6. Review effective permissions và sign off rủi ro còn lại.

### Một bảng kiểm chuyển đổi

| Dấu hiệu | Trước cutover | Sau cutover |
| --- | --- | --- |
| Mỗi service có principal riêng | Chưa | Có danh tính được issuer xác minh |
| API phân biệt action/resource | Key có quyền chung | Policy theo principal/tenant/action |
| Credential lifespan | Key nhiều tháng | Credential được cấp/rotate theo runtime |
| Production/trust boundary | Shared key cross-env | Issuer/aud/role trust-policy phân biệt môi trường |
| CI credential | Static cloud access key | OIDC/temporary role khi có phương án hỗ trợ |
| Revocation | Xoay khóa ảnh hưởng nhiều consumer | Gỡ mapping/permission từng workload, TTL rõ |
| Observability | Caller `internal` | Principal/workload/action audit có scope |
| Bypass legacy | Còn chấp nhận key | Endpoint không còn cho key cũ mở quyền |

**Một migration chỉ thành công khi quyền cũ thật sự bị thu hồi**, không phải khi code mới đã có thư viện identity. API key để quên trong “đường khẩn cấp” có thể trở thành điểm yếu lâu dài.

## 24. Security Requirements và tiêu chí nghiệm thu trước triển khai

| ID | Yêu cầu | Điểm thực thi | Bằng chứng |
| --- | --- | --- | --- |
| WI-R01 | Mỗi workload nhạy cảm có principal riêng, không dùng shared admin key | Runtime identity binding | Inventory Pod/service/CI identities |
| WI-R02 | Credential có issuer/trust anchor được phép, audience, subject và expiry đúng | Authn verifier | Negative tests token giả/sai issuer/aud/exp |
| WI-R03 | Role/action chỉ cho phép đúng nhiệm vụ | PEP và policy | Service/action matrix, runtime authz tests |
| WI-R04 | Caller không tự gán danh tính workload có quyền cao | K8s RBAC/admission, cloud trust policy | Pod/role impersonation tests |
| WI-R05 | Workload không nhận quyền user nếu thiếu delegation | User context/authorization | Cross-user/tenant/resource tests |
| WI-R06 | Cloud federation chỉ chấp nhận subject/env/workflow được phê duyệt | STS/IAM trust relationship | Assume-role deny tests và policy diff |
| WI-R07 | Credential ngắn hạn được phát/refresh/rotate có kiểm soát | Issuer, agent/SDK, service runtime | Expiry/rotation/clock-skew tests |
| WI-R08 | Token/key không bị đưa vào log, queue, image hoặc artifact | App/CI/observability | Secret-canary scans và sink inspection |
| WI-R09 | Khi STS/issuer/PDP lỗi không có nhánh admin fallback | Error handlers, worker, gateway | Fault injection và side-effect checks |
| WI-R10 | DB/storage/KMS/IAM permissions không rộng hơn threat model chấp nhận | Data plane IAM/DB roles | Effective permission tests |
| WI-R11 | Mọi đường truy cập nhạy cảm qua PEP, kể cả legacy/direct | Route inventory, mesh/sidecar, worker | Bypass tests, direct access probes trong scope |
| WI-R12 | Thu hồi, decommission và xử lý token đã cấp có thời hạn rõ | IAM, issuer, ops runbook | Revocation simulation, expiry observation |
| WI-R13 | Cross-tenant/cross-env dùng policy riêng, không nhầm service identity | Data scope, trust domains | Same principal across tenants and env negative tests |
| WI-R14 | CI/CD không mở production role cho PR/branch chưa đủ quyền | CI OIDC + protected deployment | Unauthorized workflow role tests |
| WI-R15 | Audit dựa trên verified principal, không log bearer credential | Logging/observability | Event fields, sink ACL và retention review |
| WI-R16 | Runtime/identity service đủ khả dụng mà không cần fail-open | Cache/STS/mesh capacity | Reliability/fault tests và SLO |

**Acceptance criteria phải chỉ rõ phạm vi được thử.** Một mock verifier có thể phát hiện lỗi xử lý `DENY`, nhưng không chứng minh AWS/GCP/Azure trust policy, K8s Pod permissions hoặc database grants đúng. Những lớp đó cần **evidence từ cấu hình và quyền thực tế** của môi trường kiểm thử phù hợp.

## 25. Ma trận kiểm thử Workload Identity và loại bỏ Shared Secret

Một bộ test đầy đủ cần có **positive, negative, fault, impersonation, permission và lifecycle tests**. Sử dụng môi trường có quyền, token/credential test hợp lệ và dữ liệu giả; không thử chiếm quyền production hoặc gọi credential endpoint ngoài phạm vi được phép.

| ID | Tình huống kiểm thử | Kết quả cần chứng minh |
| --- | --- | --- |
| WI-T01 | Shipping gọi đúng endpoint `payment.status.read` bằng identity hợp lệ | Chỉ trả trạng thái payment/resource được phép |
| WI-T02 | Shipping gọi `payment.refund.execute` | Bị từ chối, không tạo refund |
| WI-T03 | Không có identity credential | Không phát sinh principal hoặc quyền |
| WI-T04 | JWT chỉ được decode mà chữ ký bị sửa | Verifier phát hiện, từ chối |
| WI-T05 | JWT dùng thuật toán `none` hoặc thuật toán không cho phép | Từ chối |
| WI-T06 | Token ký bởi issuer khác | Từ chối dù subject giống đúng service |
| WI-T07 | Token có `aud` của API A gọi API B | Không được chấp nhận ở B |
| WI-T08 | Token hết hạn hoặc `nbf` ở tương lai ngoài sai lệch cho phép | Từ chối |
| WI-T09 | Token thiếu subject hoặc claim bắt buộc | Không cấp danh tính đặc quyền |
| WI-T10 | Token sau rotation được cấp từ key hợp lệ mới | Xác minh theo chính sách rotation |
| WI-T11 | Token từ key cũ đã bị gỡ khỏi trust policy | Từ chối khi trust đã thu hồi |
| WI-T12 | Caller gửi `X-Service-Name: refund-worker` giả | Không biến header thành identity |
| WI-T13 | Client gọi trực tiếp app port bỏ qua mTLS proxy | Không có bypass quyền |
| WI-T14 | mTLS peer là shipping nhưng yêu cầu resource tenant B | Authz theo tenant/resource vẫn chặn |
| WI-T15 | Một workload gắn ServiceAccount không được phép | RBAC/admission ngăn impersonation theo threat model |
| WI-T16 | Pod không cần Kubernetes API token | Không auto-mount credential không cần |
| WI-T17 | ServiceAccount với role hẹp thử `secrets list` | API Kubernetes từ chối nếu không cần quyền |
| WI-T18 | Token được mount vào container sai | Runtime/configuration test phát hiện |
| WI-T19 | Namespace default ServiceAccount có role rộng | Policy/static review hoặc integration check báo lỗi |
| WI-T20 | CI PR chưa duyệt yêu cầu deploy role production | STS/federation trust policy từ chối |
| WI-T21 | OIDC token của staging xin role production | Từ chối theo trust/env binding |
| WI-T22 | OIDC subject khác hoặc wildcard bị lạm dụng | Không assume role ngoài allowlist |
| WI-T23 | IAM role được cấp chỉ cho read thử gọi write/delete | IAM/resource policy từ chối |
| WI-T24 | Workload bị chiếm thử lấy token của workload khác qua mount/metadata | Boundary runtime hạn chế theo threat model |
| WI-T25 | JWT access token của user được dùng làm service token | Sai issuer/audience/token type hoặc policy nên bị từ chối |
| WI-T26 | Service token hợp lệ nhưng thiếu delegated user grant | Không thực hiện action phụ thuộc user |
| WI-T27 | User A đổi tenant ID thành B trong job | Worker/API vẫn kiểm tra đúng nguồn scope |
| WI-T28 | Người dùng có role cao ở A, thấp ở B | Không tái dùng role A cho B |
| WI-T29 | Queue message chứa `approved=true` giả | Không tạo refund khi registry/policy không xác nhận |
| WI-T30 | Job bị replay hoặc xử lý hai lần | Idempotency và trạng thái bảo vệ side effect |
| WI-T31 | Workload token hết hạn trong lúc job chờ | Refresh/re-auth theo chính sách, không dùng token hết hạn |
| WI-T32 | STS/issuer timeout | Không fallback sang shared admin key |
| WI-T33 | PDP trả `INDETERMINATE` | Không biến thành Permit hoặc tạo side effect |
| WI-T34 | Clock drift có giới hạn và vượt giới hạn | Chấp nhận/từ chối theo policy định trước |
| WI-T35 | mTLS certificate hết hạn/không khớp trust domain | Không chấp nhận peer |
| WI-T36 | JWKS/CA rotation diễn ra giữa các request | Không tắt verification; xử lý grace theo chính sách |
| WI-T37 | Token hoặc private key có trong log/event/DLQ | Test phát hiện và không chấp nhận phơi lộ |
| WI-T38 | Một service có URL fetch tới metadata/credential endpoint | Egress policy/SSRF protection chặn đích trái phép |
| WI-T39 | Worker thử đọc DB/Storage của tenant không được phép | Effective permission và tenant policy chặn |
| WI-T40 | API v1 hoặc RPC cũ vẫn chấp nhận shared key sau cutover | Không có bypass legacy |
| WI-T41 | Token bị lộ và principal bị thu hồi | Kênh revoke/policy/TTL hoạt động trong ngưỡng đã cam kết |
| WI-T42 | Deployment bị xóa và role/mapping còn lại | Offboarding check phát hiện orphan trust/credential |
| WI-T43 | Traffic hợp lệ trong lúc issuer tạm gián đoạn | Chỉ các hành động có authority hợp lệ còn hiệu lực được xử lý |
| WI-T44 | Nhiều workload cùng refresh token đồng thời | Không gây overload hoặc fail-open; backoff/fairness hoạt động |
| WI-T45 | Worker identity mới triển khai nhưng credential cũ vẫn tồn tại trong image/secret store | Inventory và cleanup phát hiện, không còn đường dùng |
| WI-T46 | New service account hoặc role được tạo bởi actor thiếu quyền | Change control ngăn cấp identity nhạy cảm |
| WI-T47 | Một service dùng đúng token và đúng action nhưng sai resource trạng thái | Resource/business policy vẫn chặn |
| WI-T48 | Hành động hợp lệ end-to-end sau khi chuyển đổi | Không làm mất chức năng cần thiết, audit đúng principal |

### Cấu trúc coverage

| Nhóm yêu cầu | Test trọng tâm | Bằng chứng khác test |
| --- | --- | --- |
| Identity verification | T03–T13, T35–T36 | Verifier config, issuer keys/trust bundles |
| Bootstrap và identity assignment | T15–T19, T24, T46 | K8s RBAC/admission, metadata access, CI role review |
| OIDC/cloud federation | T20–T23, T31, T42 | Trust relationship, IAM permissions, STS audit |
| Workload vs user authorization | T01–T02, T14, T25–T29, T47 | Service/action/resource matrix, delegated grants |
| Async và fail secure | T29–T34, T43–T44 | Job registry/outbox, side-effect observation, runbook |
| Credential hygiene | T18, T24, T37–T38, T45 | Image/log/secret mounts/egress inspection |
| Effective permissions | T17, T23, T39–T40, T46 | DB, object storage, KMS, API and network policy tests |
| Rotation và revocation | T10–T11, T31, T35–T36, T41–T42 | Issuer/key rotation drills, principal offboarding |
| Correctness/availability | T01, T30, T43–T44, T48 | SLO, retry behavior, audit completeness |

**Bài test giả mạo token phải dùng fixture tự tạo và verifier được cấp quyền test.** Không cần và không được dựa vào việc đánh cắp token thật để chứng minh chính sách. Với impersonation ở Kubernetes/CI, dùng test account đã được cấp phép; không chạy lệnh tạo Pod đặc quyền hoặc giả định có quyền ngoài phạm vi.

## 26. Mã giả kiểm thử tích hợp danh tính, quyền và lỗi

### 26.1. Không được dùng token sai audience

```ts
// Pseudocode: testIdp, billingApi là fixtures của hệ thống thử nghiệm.
test("token cho reporting-api không gọi được billing-api", async () => {
  const token = await testIdp.issue({
    subject: "service:shipping",
    audience: "reporting-api",
    expiresInSeconds: 300
  });

  const result = await billingApi.getPaymentStatus({
    accessToken: token,
    paymentId: "payment-A"
  });

  expect(result.status).toBe(401);
  expect(await paymentEffects.for("payment-A")).toHaveLength(0);
});
```

**Lưu ý:** mã `401` là lựa chọn minh họa cho token không hợp lệ; một hệ thống có thể dùng hợp đồng lỗi khác. Bất biến là **không xác thực principal bằng token sai audience và không tạo side effect**.

### 26.2. Service hợp lệ nhưng action trái quyền phải bị từ chối

```ts
test("shipping identity không thể tạo refund", async () => {
  const shipping = await fixtures.workloadCredential("shipping");
  const payment = await fixtures.payment({ tenantId: "A", status: "CAPTURED" });
  const before = await refunds.countForPayment(payment.id);

  const result = await billingApi.requestRefund({
    workloadCredential: shipping,
    paymentId: payment.id,
    amount: 100
  });

  expect(result.status).toBe(403);
  expect(await refunds.countForPayment(payment.id)).toBe(before);
});
```

Nếu mock API trả 403 nhưng một async job đã được tạo, test chưa kiểm tra hết. Với tác vụ tài chính, cần quan sát **job, DB, external provider side effect và idempotency key**.

### 26.3. Federation trust policy không nhận identity staging

```ts
test("staging workload không assume được production role", async () => {
  const assertion = await fixtures.oidcAssertion({
    issuer: "trusted-test-issuer",
    subject: "system:serviceaccount:staging:shipping",
    audience: "cloud-sts"
  });

  const outcome = await testCloudSts.assumeRoleWithWebIdentity({
    role: "production-shipping-read",
    assertion
  });

  expect(outcome.kind).toBe("DENIED");
});
```

Tên endpoint `assumeRoleWithWebIdentity` là **hàm giả lập trong harness**, không hàm ý mọi cloud có cùng tên API. Integration thực phải dùng môi trường thử có trust policy được phép và so sánh **quyền IAM được cấp**, không chỉ mock trả Denied.

### 26.4. Issuer không sẵn sàng không kích hoạt shared key fallback

```ts
test("issuer lỗi không làm worker dùng admin fallback", async () => {
  tokenProvider.stubUnavailable();
  const job = await fixtures.pendingRefundJob({ tenantId: "A" });
  const before = await refunds.countForPayment(job.paymentId);

  const result = await refundWorker.process(job.id);

  expect(result.kind).toMatch(/HOLD|RETRY|UNAVAILABLE/);
  expect(await refunds.countForPayment(job.paymentId)).toBe(before);
  expect(await credentialsAudit.wasLegacyAdminKeyUsed()).toBe(false);
});
```

### 26.5. Quyền bị thu hồi khi job chờ

```ts
test("quyền không hợp lệ lúc chạy job không tạo refund", async () => {
  const requested = await fixtures.refundRequest({
    tenantId: "A",
    sourceVersion: 3,
    state: "APPROVED"
  });
  await fixtures.revokeRelevantGrant(requested.grantId);
  const before = await refunds.countForPayment(requested.paymentId);

  const result = await refundWorker.process(requested.jobId);

  expect(result.kind).not.toBe("COMPLETED");
  expect(await refunds.countForPayment(requested.paymentId)).toBe(before);
});
```

Nếu sản phẩm dùng grant đã được phát hành **được phép sống độc lập tới thời hạn nhất định**, expected result cần theo chính sách đã ghi. Ví dụ trên giả định grant bị thu hồi trước thời điểm thực thi thì action phải bị từ chối. Bản test phải **phù hợp với hợp đồng** thay vì áp một quy tắc thu hồi tùy ý.

### 26.6. Kiểm tra trạng thái cuối khi retry

```ts
test("cùng job được gửi hai lần không hoàn tiền hai lần", async () => {
  const job = await fixtures.approvedRefundJob({ tenantId: "A" });
  const payment = await payments.get(job.paymentId);
  const before = await refunds.countForPayment(payment.id);

  await Promise.all([
    refundWorker.process(job.id),
    refundWorker.process(job.id)
  ]);

  expect(await refunds.countForPayment(payment.id)).toBe(before + 1);
  expect(await refunds.findByIdempotencyKey(job.id)).toHaveLength(1);
});
```

Với thanh toán thực, cần bảo đảm idempotency **ở điểm provider/transaction thực thi**, không chỉ trong DB local. Ví dụ trên không đại diện cho một API provider cụ thể.

### 26.7. Secret hygiene trong sink

```ts
test("token không xuất hiện trong log/queue/DLQ", async () => {
  const canary = await fixtures.fakeWorkloadToken("CANARY_TEST_ONLY");
  await simulatedRequests.callWithWorkloadToken(canary);

  const sinks = await fixtures.collectAllowedTestSinks([
    "app-log", "trace", "queue", "dlq"
  ]);
  expect(JSON.stringify(sinks)).not.toContain(canary);
});
```

Canary phải là **giá trị giả không có quyền**. Quét một chuỗi token chưa phát hiện mọi dạng mã hóa, cắt ngắn hoặc bản sao trong crash dump; cần kết hợp **structured log allowlist, redaction và kiểm soát quyền thực tế**.

### Tránh chung oracle với implementation

Không nên hỏi chính `policy.canRefund` trong test để tính expected result rồi gọi `billingApi` vì nếu policy sai, cả test và hệ thống cùng sai. Hãy xây **ma trận actor–action–resource được owner duyệt** để làm oracle độc lập, gồm ca Permit và Deny.

## 27. Property-Based, Stateful và Fault Tests cho identity contracts

Với workload identity, các lỗi thường xuất hiện khi **tổ hợp claim, audience, môi trường, subject và quyền** thay đổi hoặc khi credential hết hạn giữa nhiều bước xử lý. Bên cạnh test ví dụ, nên dùng các lớp kiểm thử sau:

### Property-based trên các claim không có thẩm quyền

**Property:** với mọi `aud` không chứa resource server hợp lệ và mọi `iss` ngoài trust policy, một token **không được xác thực** như principal có quyền, dù `sub` ghi tên service chuẩn.

```ts
// Pseudocode: generator, verifier và expectedTrustPolicy đều là fixtures.
property("invalid audience không tạo principal", {
  subject: generators.workloadName(),
  invalidAudience: generators.audienceExcept("billing-api")
}, async ({ subject, invalidAudience }) => {
  const token = await fixtures.issueSignedTestToken({
    subject,
    audience: invalidAudience
  });

  const result = await billingVerifier.verify(token);

  assert(result.kind !== "AUTHENTICATED");
});
```

**Điểm cốt yếu:** chính sách expected audience được cố định trong contract test, không hỏi verifier nên chấp nhận gì để tính kỳ vọng. Generator nên gồm audience rỗng, nhiều audience, chuỗi Unicode/encoding khác nhau và tên gần giống; chỉ chạy theo khả năng thư viện hỗ trợ và policy đã đặc tả.

### Metamorphic test: thêm claim không được mở quyền

Nếu token vốn **không có quyền `payment.refund.execute`**, thêm một claim tự khai `isAdmin=true` hoặc `roles=["root"]` ngoài policy issuer không được biến request thành Permit. Hợp đồng phải xác định claim/issuer nào có thẩm quyền cho role để tránh việc hai service diễn giải một token khác nhau.

### Stateful test: vòng đời token/role

Sinh các chuỗi hành động:

1. `create workload → issue credential → call permitted API` (positive).
2. `issue → expire → call` (deny hoặc refresh hợp lệ).
3. `issue → change role → call forbidden action` (theo policy và thời gian hiệu lực).
4. `rotate issuer key → issue new → call` (positive khi trust cập nhật).
5. `revoke identity → call with old token` (theo giới hạn revoke/TTL đã mô tả).
6. `delete workload → new actor impersonates subject → call` (bị ngăn ở bootstrap/mapping).
7. `job approved → user grant revoked → worker retries` (không dùng sai authority).

**Test cần ghi rõ thời gian giả lập, TTL, thời điểm policy có hiệu lực, trạng thái issuer và quyền resource cuối**. Nếu không, test hết hạn token có thể không ổn định vì phụ thuộc đồng hồ thật.

### Fault injection: xác thực không phải nhánh “best effort”

Tiêm lỗi trên các điểm: issuer discovery, JWKS/trust bundle, STS exchange, projected token mount, DNS/clock, authorization service, token refresh và queue redelivery. Với mỗi lỗi, đo **tác dụng phụ thực**: DB update, KMS decrypt, object access, external refund, job status, audit và role assumption.

### Bộ test tối thiểu khi đổi identity provider

Nếu đổi CA/issuer, mesh, cloud account hoặc chuyển cluster, **không chỉ test “service A gọi service B thành công”**. Phải thử **token cũ sai trust, peer từ môi trường khác, subject chưa đăng ký, role nhạy cảm, key rotation, mTLS direct bypass, CI workflow không được duyệt** và các hành động hợp lệ còn hoạt động. Đó là những thuộc tính dễ bị thay đổi âm thầm khi hệ thống identity nâng cấp.

## 28. ADR mẫu: chọn workload identity thay shared key trong SaaS

> **Tiêu đề:** Thay static internal API key bằng workload identity được issuer xác minh và phân quyền theo action.
>
> **Bối cảnh:** Năm microservice và hai worker dùng chung `INTERNAL_KEY`, được giữ trong secret manager nhưng copy cho mọi workload. Billing API chấp nhận cùng key cho read và refund, audit không phân biệt caller. Thay key gây gián đoạn vì nhiều service phải đổi đồng thời.
>
> **Threat model:** một Pod ít quyền bị chiếm; key bị lộ từ log/CI; một user điều khiển request nhưng không có quyền role cloud; một developer vô tình deploy Pod gắn identity nhạy cảm; issuer/control plane compromise được xem là rủi ro riêng cần kiểm soát.
>
> **Phương án A — Giữ shared key và rotation:** chi phí migration thấp nhưng phạm vi impersonation lớn, phân quyền và attribution kém; rotation vẫn phối hợp nhiều nơi.
>
> **Phương án B — Một API key tĩnh riêng từng service:** giảm blast radius so với shared key nhưng tiếp tục phụ thuộc secret provisioning, rotation, log redaction, quyền của từng key và lưu trữ dài hạn.
>
> **Phương án C — Workload identity + short-lived credential + PEP:** dùng issuer/runtime để cấp danh tính riêng, token audience-bound hoặc mTLS, authorization theo principal/action/resource và IAM/DB role hẹp; cần đầu tư bootstrap, trust policy, token refresh, monitoring, migration.
>
> **Quyết định minh họa:** chọn C cho workload được nền tảng hỗ trợ. Với tích hợp legacy không hỗ trợ, tạm dùng B có scope/rotation rõ, chủ sở hữu và ngày review. Không duy trì A như `fallback admin key`.
>
> **Bất biến:** `notifier` không có `refund.execute`; mỗi credential chỉ được chấp nhận bởi audience phù hợp; không thể tạo principal từ header tự khai; staging/PR không assume production role; thiếu credential hoặc lỗi policy không tạo tác dụng phụ; mọi đường legacy phải bị đóng hoặc bảo vệ tương đương.
>
> **Bằng chứng:** test WI-T01–WI-T48 phù hợp; xác minh issuer/audience/subject expiry, IAM role assumption và DB/storage permissions thực, K8s ServiceAccount assignment, CI federation trust policy, log/queue leakage, token rotation/revoke và đường fallback; kết quả payment end-to-end.
>
> **Đánh đổi:** thêm phụ thuộc issuer/STS/mesh và độ phức tạp vận hành; cần đảm bảo refresh, trust-bundle rotation và bootstrap; bù lại có danh tính riêng, quyền hẹp, audit tốt hơn và cửa sổ lộ credential ngắn hơn.
>
> **Rủi ro còn lại:** token ngắn hạn có thể bị replay khi lộ; workload bị chiếm vẫn sử dụng quyền hợp lệ của nó; admin kiểm soát issuer, K8s/CI/IAM hoặc wildcard role vẫn có thể ảnh hưởng nhiều service; không cam kết revoke tức thời với mọi verifier.
>
> **Điều kiện review lại:** thêm cluster/cloud, thay issuer, mở service-to-service route, triển khai workflow CI mới, dùng token ở queue, thêm multi-tenant data path, phát hiện impersonation hoặc các giới hạn về availability/rotation không đạt.

**Một ADR tốt** không chọn công nghệ chỉ vì tên hiện đại. Nó phải gắn phương án với **identity binding, actual authorization, đường credential bị lộ, sai quyền có thể xảy ra và chứng cứ kiểm thử**. Nếu một JWT được ký hợp lệ nhưng mọi service vẫn dùng một role có quyền admin, mục tiêu bảo mật chưa đạt.

## 29. Bài tập thực hành: thiết kế Workload Identity cho nền tảng đặt hàng

**Bối cảnh:** công ty vận hành Kubernetes ở production và staging, dùng một cloud provider, một CI platform và các service:

- `customer-api`: xác thực người dùng, đọc thông tin khách hàng theo tenant.
- `order-service`: tạo đơn, gọi `payment-api` lấy trạng thái giao dịch.
- `payment-api`: tạo payment intent và thực thi refund có điều kiện.
- `refund-worker`: thực hiện job hoàn tiền đã được phê duyệt.
- `notification-worker`: gửi email xác nhận và cập nhật giao hàng.
- `reporting-job`: tạo báo cáo tổng hợp theo quyền được phép.
- `deploy-job`: deploy phiên bản production sau approval.

Hiện trạng:

1. Tất cả service dùng `INTERNAL_API_KEY` như nhau qua header `X-Service-Key`.
2. `payment-api` cho phép một caller có key đó đọc payment và tạo refund.
3. `notification-worker` có thể đọc key và sử dụng `payment-api`, dù không cần.
4. Kubernetes ServiceAccount `default` được dùng cho nhiều Pod, có quyền đọc một số Secrets.
5. Một service có egress tự do đến private network và nhận URL từ user.
6. CI deploy production sử dụng cloud access key tĩnh và có thể chạy từ nhiều branch.
7. Một token OIDC staging có thể được dùng để thử assume role production vì trust policy quá rộng.
8. `refund-worker` nhận message có `approved=true` và `tenantId` tự khai.
9. Service mesh có mTLS nhưng `payment-api` tin mọi peer trong namespace `commerce`.
10. Worker giữ credential trong memory nhiều giờ mà không refresh, sau đó retry bằng `ADMIN_FALLBACK_KEY`.
11. Log lỗi HTTP có raw `Authorization` header và nhiều job payload.
12. Database service role có quyền đọc mọi tenant, dù nhiều service chỉ cần projection theo một tenant.

### Nhiệm vụ A — Phân tích threat model

Xác định **tài sản** (credential, refund, payment data, tenant context, policy, audit), **actor** (user, compromised Pod, CI job, developer, cluster admin, issuer) và **trust boundaries**. Phân loại ít nhất tám lỗ hổng theo identity, authentication, authorization, least privilege, SSRF, lifecycle hoặc control plane.

### Nhiệm vụ B — Thiết kế danh tính và quyền

Lập bảng cho từng service:

| Workload | Identity/subject được cấp | Audience cần nhận | Quyền được phép | Quyền bị cấm |
| --- | --- | --- | --- | --- |
| `order-service` | ... | ... | ... | ... |
| `payment-api` | ... | ... | ... | ... |
| `refund-worker` | ... | ... | ... | ... |
| `notification-worker` | ... | ... | ... | ... |
| `reporting-job` | ... | ... | ... | ... |
| `deploy-job` | ... | ... | ... | ... |

Chọn phương án **Kubernetes projected token/OIDC federation, mTLS/SPIFFE, cloud managed identity** hoặc kết hợp theo yêu cầu cụ thể. Nêu **issuer, trust domain, cách cấp principal, audience, TTL, verifier, policy action/resource và quyền tạo/gán identity**. Không cần chọn một hãng cloud nếu không có môi trường thực tế; tập trung vào bảo đảm cần có.

### Nhiệm vụ C — Vẽ hai luồng

1. **Service-to-service:** `order-service → payment-api` chỉ đọc trạng thái payment của đơn hiện hành. Trình bày peer authentication, quyền object/tenant, user delegation nếu cần, và xử lý lỗi.
2. **Async refund:** user tạo yêu cầu → job registry → queue → `refund-worker` → issuer/STS → `payment-api` → DB/provider. Phải xác minh job scope, approval/version, idempotency và quyền runtime.

### Nhiệm vụ D — Migration và rotation

Đưa ra lộ trình ba hoặc bốn giai đoạn để bỏ `INTERNAL_API_KEY`. Giải thích:

- Cách đo những consumer còn dùng shared key.
- Khi nào chấp nhận song song và làm sao không biến thành bypass lâu dài.
- Cách khóa riêng staging/production và CI role theo branch/environment.
- Cách refresh token/rotate chứng chỉ và fail secure khi issuer/STS không sẵn sàng.
- Cách kiểm tra không còn key cũ trong image, env, logs, secret store hoặc runbook.
- Kế hoạch thu hồi identity bị chiếm và giới hạn không thể revoke ngay của bearer token đã cấp.

### Nhiệm vụ E — Thiết kế tối thiểu 15 ca kiểm thử

Bao gồm cả **positive và negative tests**. Phải có: token sai issuer, audience và expiry; header service giả; service hợp lệ gọi action trái quyền; sai tenant; staging → production trust; Pod gán ServiceAccount trái phép; CI PR assume deploy role; mTLS direct bypass; refresh token; STS timeout không bật shared key; job giả/duplicate; quyền DB/storage; token leak trong log; workload bị gỡ và test một luồng refund hợp lệ.

Với từng ca ghi **expected result, lớp thực thi, môi trường test, side effects, bằng chứng và phạm vi giới hạn**. Không chỉ assert một mã HTTP. Với refund cần kiểm tra cả DB và provider mock được kiểm soát.

### Nhiệm vụ F — Viết ADR

So sánh ít nhất ba phương án: shared key hiện tại, per-service static secret, workload identity với short-lived credentials. Cân nhắc **bảo mật, availability, vận hành, hỗ trợ legacy, migration cost, issuer compromise và quyền CI/control plane**. Ghi rõ khi nào thiết kế phải review lại.

### Gợi ý tự đối chiếu

Một phương án tốt sẽ **không chỉ thay `X-Service-Key` bằng `Authorization: Bearer ...`**. Nó thiết kế **principal riêng, issuer đáng tin, audience hẹp, chính sách theo action/resource và credential runtime hẹp**; tách workload từ user identity; bảo vệ bootstrap/ServiceAccount assignment, CI federation và metadata/credential endpoints; dùng fail secure, kiểm soát grant và audit đáng tin.

**Điểm khó:** hai service cùng một Pod/namespace hoặc cùng quyền cloud có thể làm yếu tính cô lập. Người học cần nêu **attacker có thể chiếm mức nào** và những giả định còn lại; không hứa rằng token ngắn hạn chặn được mọi request từ một workload đã bị chiếm.

## 30. Checklist review Workload Identity thay cho Shared Secret

1. **Có inventory mọi shared key không?** Service, job, CI, gateway, môi trường, role và bản sao?
2. **Workload nào cần principal riêng?** Có dùng `default` hoặc role toàn hệ thống cho nhiều nhiệm vụ khác nhau không?
3. **Ai được tạo/gắn workload identity?** Quyền tạo Pod, chọn ServiceAccount, sửa annotation/trust policy và role binding đã kiểm tra?
4. **Bootstrap dựa vào bằng chứng gì?** Container/VM/CI có thật sự được ràng buộc với danh tính khai báo không?
5. **Issuer/trust anchor được giới hạn không?** Bên nhận có chấp nhận nhầm issuer hoặc JWKS tùy ý không?
6. **Token validation đầy đủ không?** Chữ ký, thuật toán cho phép, issuer, audience, expiry/`nbf`, subject, token type?
7. **Audience có đúng resource server không?** Một token của A có thể replay ở B không?
8. **Credential có ngắn hạn và tự làm mới an toàn không?** Không giữ expired token hoặc đặt admin fallback?
9. **Có phân biệt service identity và quyền user không?** Service token có bị coi là mọi user đã đồng ý?
10. **Authorization có tới action/resource/tenant không?** mTLS hoặc token hợp lệ có bị dùng làm quyền tổng quát?
11. **Cloud federation có trust mapping đủ chặt không?** Issuer, audience, subject, repo/ref/environment, role được allowlist?
12. **Dev/staging/prod có ngăn cross-env không?** Không dùng shared credential/trust wildcard giữa môi trường?
13. **K8s RBAC và Pod assignment có bảo vệ identity mạnh không?** Actor tạo Pod có thể mượn ServiceAccount quyền cao?
14. **Có tránh mount token không cần thiết không?** Container phụ/sidecar có thể đọc token của workload khác không?
15. **Có bảo vệ metadata và credential endpoints không?** SSRF, egress, host mounts và container privilege được review?
16. **Role runtime có least privilege không?** DB, KMS, object storage, queue, network, IAM và quyền assume role?
17. **Có no-bypass policy tại backend không?** HTTP version cũ, service mesh direct port, RPC, batch và legacy key?
18. **Có chính sách delegation cho thao tác thay user không?** Tenant, action, resource, expiry và hiệu lực grant?
19. **Có bảo vệ async job không?** Queue payload không tự là authority, worker kiểm chứng scope/state, idempotency?
20. **Revocation có bảo đảm cụ thể không?** TTL, chính sách cập nhật, denylist nếu dùng, quyền đã cấp và orphaned role?
21. **Rotation CA/JWKS/cert có thử thực tế không?** Không tắt signature/peer verify khi key/cert đổi?
22. **Khi issuer/STS/PDP lỗi có fail secure không?** Không dùng shared admin key hoặc biến `Unknown` thành Permit?
23. **Credential có bị ghi vào log/queue/DLQ/CI artifacts không?** Có test sink và quy trình incident response?
24. **Audit lấy identity đã verify không?** Không dùng caller-supplied `X-Service-Name` làm chứng cứ?
25. **Có test impersonation và permission hiệu dụng không?** Token sai issuer/audience, role assumption, KMS/DB deny, Pod assignment?
26. **Có cả positive, negative, stateful và fault tests không?** Các ca hợp lệ vẫn chạy, lỗi không tạo side effect?
27. **Có cơ chế quản lý resource exhaustion của issuer/STS không?** Capacity, refresh jitter, timeout, backpressure và SLO?
28. **Shared secrets còn lại có lý do và owner không?** Per-service, scope/rotation, sunset plan và đường audit?
29. **Quá trình migration có thực sự thu hồi key cũ không?** Không còn đường fallback hoặc bypass v1 sau cutover?
30. **Có ADR và điều kiện đánh giá lại không?** Khi thêm cloud/cluster/service/tenant/CI workflow hoặc quyền mới?

## Ghi nhớ

**Workload identity thay cho shared secret** nhằm chuyển từ cách tiếp cận “ai biết một khóa chung thì được gọi” sang **danh tính riêng cho workload, credential được cấp có điều kiện, có thời hạn và quyền theo đúng nhiệm vụ**. Trọng tâm không nằm ở định dạng JWT hay chứng chỉ, mà ở **trust chain từ runtime đến issuer, issuer/audience/subject verification, authorization trên action/resource/tenant, least privilege ở data plane và vòng đời credential có thể vận hành**. Kubernetes ServiceAccount, OIDC federation, IAM role, mTLS và SPIFFE/SPIRE là những cơ chế có thể hỗ trợ, nhưng mỗi cơ chế đều có giới hạn và điểm tin cậy phải bảo vệ. **Danh tính được xác thực không đồng nghĩa có quyền**, và **token ngắn hạn không ngăn một workload bị chiếm sử dụng quyền hợp lệ của chính nó**. Hãy thiết kế migration loại bỏ key cũ, kiểm thử impersonation, scope, revocation, lỗi issuer, quyền hiệu dụng và side effects, rồi ghi rõ rủi ro còn lại trước khi triển khai.
