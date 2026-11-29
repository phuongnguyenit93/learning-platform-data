# Token có thời hạn, projected token và phạm vi audience

> **Chương:** Danh tính và xác thực  
> **Bối cảnh:** Kubernetes cung cấp danh tính cho các workload qua **ServiceAccount**. Ứng dụng có thể nhận một **ServiceAccount token** để chứng minh danh tính khi gọi Kubernetes API hoặc một hệ thống tin cậy khác. Các token hiện đại có **thời hạn**, có thể được ràng buộc với Pod hay đối tượng cụ thể và được kubelet **project** vào container qua volume. Trường `audience` mô tả **bên nhận dự kiến của token**, ngăn việc lấy token dành cho một dịch vụ rồi mặc nhiên sử dụng nó ở dịch vụ khác. Hiểu đúng ba khái niệm này giúp triển khai workload an toàn, xoay vòng token không gián đoạn và điều tra lỗi xác thực mà không làm lộ bearer credential.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt danh tính **ServiceAccount**, **authentication**, **authorization/RBAC** và định tuyến đến API server.
2. Giải thích vì sao token có thời hạn an toàn hơn token dài hạn được lưu như Secret, nhưng vẫn là **bearer credential** rất nhạy cảm.
3. Hiểu quá trình **TokenRequest** phát hành ServiceAccount token, trường `expirationSeconds`, `audience` và tùy chọn **bound object**.
4. Nhận diện các JWT claims quan trọng: `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti` khi có, và metadata Kubernetes về ServiceAccount/Pod.
5. Phân biệt **JWT decode** với **xác minh chữ ký và toàn bộ điều kiện chấp nhận token**.
6. Giải thích chính xác: `audience` xác định *ai được kỳ vọng chấp nhận token*, **không** thay thế RBAC, NetworkPolicy hay một chính sách cấp quyền endpoint.
7. Dùng `projected.sources[].serviceAccountToken` để mount một token dành cho Kubernetes API hoặc một audience khác, với thời hạn và `path` rõ ràng.
8. Hiểu **kubelet refresh/rotation**, atomic file update, hành vi khi app giữ token trong memory, và cách đọc lại token khi cần.
9. Phân biệt **automount** token mặc định với mount token **explicit**, đặc biệt khi dùng `automountServiceAccountToken: false`.
10. Hiểu ràng buộc token với **Pod UID/ServiceAccount UID**, hiệu lực sau Pod/ServiceAccount deletion, và tại sao xóa Secret cũ không phải cách thu hồi token projected.
11. Biết khi nào dùng `kubectl create token` cho tác vụ ngắn hạn, kiểm soát output và không đưa token vào Git/log/chat.
12. Nắm nguyên lý **TokenReview** với audience khi một service bên ngoài cần xác minh token Kubernetes.
13. Hiểu điều kiện và giới hạn của **OIDC/JWKS offline verification**, key rotation và bound-object validity.
14. Thực hành với namespace/ServiceAccount/Pod riêng, hai projected tokens có audience khác nhau, kiểm tra tồn tại/đường dẫn mà không lộ raw token.
15. Chẩn đoán các lỗi `401`, `403`, sai audience, expired token, CA trust, clock skew, permission denied, mount failure và rotation fail.
16. Thiết kế lifecycle, least privilege, audit, monitoring và runbook thay thế credential an toàn trong môi trường Kubernetes.

---

## 1. Authentication, authorization và identity khác nhau

Một request tới Kubernetes API đi qua các bước khái niệm:

```mermaid
flowchart LR
    POD["Pod với ServiceAccount"] --> TOKEN["Bearer token gắn danh tính"]
    TOKEN --> TLS["TLS → kube-apiserver"]
    TLS --> AUTHN{"Authentication"}
    AUTHN -->|Không hợp lệ| R401["401 Unauthorized"]
    AUTHN -->|Hợp lệ| USER["UserInfo: ServiceAccount identity"]
    USER --> AUTHZ{"Authorization: RBAC/other authorizers"}
    AUTHZ -->|Không được phép| R403["403 Forbidden"]
    AUTHZ -->|Được phép| ADMISSION["Admission + API validation"]
    ADMISSION --> RESP["Thực thi API request"]
```

**Authentication (xác thực):** Token có thực sự do issuer được tin cậy cấp? Đúng chữ ký, thời hạn, audience, đối tượng bị ràng buộc và các điều kiện server khác không?

**Identity (danh tính):** Sau khi xác thực thành công, kube-apiserver nhận một chủ thể, ví dụ:

```text
system:serviceaccount:demo:reader
```

**Authorization (ủy quyền):** Chủ thể đó có quyền `get pods`, `list configmaps`, `create deployments` hoặc thao tác cụ thể không? Kubernetes thường dùng RBAC nhưng cũng hỗ trợ các authorizer khác tùy cấu hình.

**Admission:** Kiểm tra hoặc biến đổi object sau các bước xác thực/ủy quyền liên quan; nó không làm bearer token trở thành RBAC permission.

### 1.1. `401` khác `403`

| Mã phản hồi | Ý nghĩa gợi ý | Cần kiểm tra |
| --- | --- | --- |
| `401 Unauthorized` | Request chưa được xác thực bằng credential hợp lệ theo hệ thống đó | Token sai/expired, audience, issuer, trust, Authorization header |
| `403 Forbidden` | Chủ thể có thể đã xác thực nhưng không có quyền | RBAC/authorizer, resource/verb/namespace, policy |
| TLS certificate error trước HTTP | Client không xác minh được server TLS hoặc handshake lỗi | CA bundle, SNI/hostname, certificate chain, time |
| Network timeout | Có thể chưa tới API server | DNS, proxy, NetworkPolicy, routing, Service |

Một `401` sau khi token hết hạn thường không được giải quyết bằng cách cấp thêm `RoleBinding`; phải xử lý **token validation/rotation**. Một `403` vì thiếu `get pods` không được giải quyết bằng việc kéo dài token TTL.

### 1.2. ServiceAccount không phải một Pod, namespace hay user đăng nhập web

ServiceAccount là một Kubernetes API resource namespaced:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: workload-reader
  namespace: demo
```

Chủ thể tương ứng có dạng:

```text
system:serviceaccount:demo:workload-reader
```

Các groups điển hình gồm:

```text
system:serviceaccounts
system:serviceaccounts:demo
system:authenticated
```

Chi tiết UserInfo do authenticator trả về và chính sách authorization xác định; **không xây cơ chế bảo mật chỉ bằng cách nối chuỗi username không được xác minh**.

### 1.3. Mỗi Pod chọn một ServiceAccount

Ví dụ:

```yaml
spec:
  serviceAccountName: workload-reader
```

Nếu không khai báo, Kubernetes thường dùng ServiceAccount tên `default` trong namespace, trừ khi platform admission sửa hoặc resource không tồn tại.

**Không nên cấp quyền rộng cho `default` ServiceAccount** rồi để mọi Pod dùng. Tạo danh tính riêng theo workload/namespace và gắn quyền tối thiểu theo nhu cầu.

---

## 2. Bearer token là gì và vì sao phải bảo vệ?

Bearer token có nguyên tắc đơn giản:

```text
Ai sở hữu một bản sao token còn hiệu lực
  → có thể trình token làm bằng chứng danh tính
  → trước những relying parties chấp nhận token ấy.
```

Điều này vẫn đúng nếu token được lưu trong Pod volume, tệp tạm trên máy operator, CI log, shell history hay một crash dump.

Một ServiceAccount token **không phải mật khẩu cố định**, nhưng nó vẫn có thể bị đánh cắp trong thời gian còn hiệu lực.

### 2.1. Bốn yếu tố giảm mức độ ảnh hưởng

1. **Thời hạn ngắn:** Giới hạn khoảng thời gian token có thể bị sử dụng.
2. **Bound object:** Khi server xác thực có thể kiểm tra đối tượng bị ràng buộc còn hợp lệ hay không.
3. **Audience hạn chế:** Token dành cho dịch vụ A không nên được dịch vụ B chấp nhận.
4. **RBAC tối thiểu:** Ngay cả token hợp lệ cũng chỉ thực hiện được những hành động được ủy quyền.

Những yếu tố này **bổ sung** nhau, không cái nào thay thế hoàn toàn cái khác.

### 2.2. Token ngắn hạn vẫn có rủi ro

Giả sử Pod có token còn hiệu lực 45 phút, RBAC cho phép đọc mọi Secrets trong namespace. Nếu attacker trích xuất token từ một log lỗi, họ có thể dùng token cho tới khi hết hạn/bị vô hiệu và thực hiện các thao tác trong phạm vi quyền.

**Token có TTL ngắn không chữa được RBAC quá rộng.** Đồng thời, RBAC chặt không thay thế việc bảo vệ dữ liệu token trước logs, process dumps hoặc network interception.

### 2.3. Không gửi token qua HTTP plaintext

Khi dùng:

```text
Authorization: Bearer <TOKEN>
```

gửi tới một endpoint, sử dụng **HTTPS với server certificate verification** trừ môi trường test thực sự biệt lập có phương án bảo vệ tương đương.

Không thêm `curl -k` vào script production chỉ vì gặp lỗi CA; bỏ TLS verification có thể làm token bị lộ cho một endpoint giả mạo.

---

## 3. Cách Kubernetes token thay đổi: legacy Secret và token ngắn hạn

### 3.1. Cơ chế cũ: token Secret tồn tại lâu

Trong các Kubernetes versions cũ, ServiceAccounts thường được gắn token Secret kiểu:

```yaml
type: kubernetes.io/service-account-token
```

Token này có thể **không có thời hạn ngắn** theo kiểu projected bound token mới và tồn tại cho tới khi Secret/key/ServiceAccount bị thay hoặc server vô hiệu nó theo chính sách.

Một số cluster nâng cấp vẫn có các legacy tokens. Sự tồn tại của Secret không có nghĩa đó là lựa chọn nên tiếp tục dùng cho mọi ứng dụng.

### 3.2. TokenRequest API: phát token có thời hạn

Cơ chế hiện đại cho phép yêu cầu token với những thuộc tính như:

```text
Subject: system:serviceaccount:demo:workload-reader
Audience: API server hoặc một relying party cụ thể
Expiration: thời điểm hết hạn
Binding: Pod/Secret/Node hoặc loại đối tượng được API/version hỗ trợ
```

TokenRequest trả về token và thông tin expiration thực được server cấp; client không nên giả định server luôn chấp nhận TTL chính xác yêu cầu.

### 3.3. Projected ServiceAccount tokens: kubelet quản lý lifecycle

Khi Pod dùng projected token volume, kubelet có thể yêu cầu token phù hợp cho Pod và tự **refresh** trước khi token hết hạn, rồi cập nhật nội dung trong volume.

Trong Kubernetes hiện đại, projected ServiceAccount token thường được sử dụng cho automatic ServiceAccount token mounting; tuy nhiên **không nên suy rằng một cluster/version cụ thể sử dụng đúng behavior nếu chưa kiểm tài liệu và cấu hình**.

### 3.4. Từ Kubernetes v1.24 trở đi

Kubernetes ngừng **tự động tạo legacy Secret token** cho mỗi ServiceAccount mới theo cách phổ biến ở các bản cũ. Điều đó không đồng nghĩa mọi existing manual token Secrets đều bị xóa tức thì hoặc các ServiceAccount đều không còn token.

Bài học vận hành:

- Ưu tiên **TokenRequest/projected tokens** cho workload.
- Không dựa vào `.secrets[0].name` của ServiceAccount để tìm token trên mọi cluster.
- Đánh giá và thay thế legacy long-lived tokens qua quy trình bảo mật, tránh xóa nhầm credential mà ứng dụng cũ đang dùng.
- Khi legacy token đã tồn tại, xem cơ chế invalidation/cleanup theo Kubernetes version và policy cluster.

### 3.5. Bảng so sánh

| Thuộc tính | Legacy Secret-based SA token | TokenRequest/projected SA token |
| --- | --- | --- |
| Nguồn | Secret `kubernetes.io/service-account-token` | API TokenRequest + kubelet projection |
| TTL | Thường dài hạn, khác policy/version | Có thời hạn (`exp`) |
| Audience | Không có cùng cơ chế audience của token hiện đại | Có thể đặt audience cụ thể |
| Ràng buộc Pod | Không theo cơ chế bound Pod token hiện đại | Có thể bound với Pod khi projection |
| Rotation | Thường đòi hỏi quy trình riêng | Kubelet refresh projected file theo cơ chế hỗ trợ |
| Nơi lưu | Kubernetes Secret object | Token được gắn thành file qua projected volume |
| Khi Pod bị xóa | Secret vẫn có thể tồn tại | Token bound với Pod bị vô hiệu theo validation semantics |
| Nên dùng cho workload mới? | Tránh trừ khi yêu cầu đặc thù được duyệt | Thường ưu tiên |

**Không dùng độ dài chuỗi token hoặc tên file để đoán loại token**. Xem claims, API source, ServiceAccount/Pod binding và server validation khi cần.

---

## 4. JWT: token có cấu trúc, nhưng đọc claims không phải xác thực

ServiceAccount token hiện đại thường là **JWT (JSON Web Token)** với dạng:

```text
<base64url(header)>.<base64url(payload)>.<base64url(signature)>
```

Ba phần:

1. **Header:** Thông tin thuật toán/ký hiệu khóa, ví dụ `alg`, `kid`.
2. **Payload:** Claims về issuer, subject, audience, thời hạn và thông tin Kubernetes.
3. **Signature:** Chữ ký của issuer giúp verifier kiểm tra payload/header không bị sửa khi dùng public key đúng.

Một đối tượng payload **minh họa** (không phải token hợp lệ):

```json
{
  "iss": "https://issuer.example.invalid",
  "sub": "system:serviceaccount:demo:workload-reader",
  "aud": [
    "https://kubernetes.default.svc"
  ],
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795003600,
  "kubernetes.io": {
    "namespace": "demo",
    "serviceaccount": {
      "name": "workload-reader",
      "uid": "REDACTED-UID"
    },
    "pod": {
      "name": "example-pod",
      "uid": "REDACTED-POD-UID"
    }
  }
}
```

Giá trị issuer, audience, timestamps, fields, UIDs và claims **chỉ mang tính minh họa**; không phải một response chuẩn cố định cho mọi Kubernetes release.

### 4.1. Các registered claims quan trọng

| Claim | Ý nghĩa | Kiểm tra khi verify |
| --- | --- | --- |
| `iss` | Issuer phát token | Có đúng issuer được tin cậy, chính xác theo policy không? |
| `sub` | Subject/danh tính | Có phải ServiceAccount/ngữ cảnh mà service dự định tin không? |
| `aud` | Audience(s) dự kiến | Có giao với allowed audiences của relying party theo semantics verifier không? |
| `exp` | Expiration time | Token chưa hết hạn? |
| `nbf` | Not-before | Token đã đến thời điểm có hiệu lực? |
| `iat` | Issued-at | Hỗ trợ policy/diagnostics về thời điểm phát hành |
| `jti` nếu có | Token identifier | Chỉ dùng khi issuer/verifier phát hành và có policy hỗ trợ |
| `kubernetes.io` | Claims Kubernetes riêng về object binding | Kiểm tra theo API/version/server, không tự tin hoàn toàn vào JSON text |

`exp`, `nbf`, `iat` thường là **NumericDate** — Unix timestamps tính bằng giây. Đồng hồ của node/verifier phải đồng bộ; clock skew lớn có thể gây `token is expired` hoặc `not yet valid`.

### 4.2. Base64URL không phải mã hóa

Bất cứ ai có token thường có thể **decode payload** mà không cần khóa riêng. JWT có chữ ký giúp xác minh tính toàn vẹn, nhưng **không giấu thông tin** trong claims.

Không đặt mật khẩu, API keys hoặc PII không cần thiết vào token payload. Ngoài ra, **đừng log raw token** với lý do “payload chỉ là Base64”.

### 4.3. Decode chỉ hỗ trợ xem cấu trúc, không chứng minh token hợp lệ

Một attacker có thể tự tạo một chuỗi JWT với:

```json
{
  "sub": "system:serviceaccount:admin:superuser",
  "aud": ["payments-api"],
  "exp": 9999999999
}
```

Nếu signature không hợp lệ hoặc issuer không được tin, **không ai được phép chấp nhận** claims đó. Vì vậy:

```text
Base64URL decode thành JSON hợp lệ ≠ authenticated identity
```

Verifier phải kiểm chữ ký, issuer, audience, temporal claims, subject/bindings khi cần, policy và các điều kiện trust khác.

### 4.4. Không tin `alg` do client gửi một cách mù quáng

JWT verification phải giới hạn các thuật toán được chấp nhận theo server policy và issuer keys thực; không dựa vào header do attacker cung cấp để tự lựa chọn kiểu validation tùy ý.

Nếu dùng JWKS, phải pin issuer/trust source, kiểm `kid`/alg/key type phù hợp và xử lý key rotation. Một lỗi triển khai JWT verifier có thể dẫn tới chấp nhận token giả hoặc token dành cho dịch vụ khác.

---

## 5. Audience là gì? Những điều audience **không** làm

`aud` trả lời câu hỏi:

> **Token này được phát hành để trình cho bên xác minh nào?**

Giả sử:

```text
Token A:
  sub = system:serviceaccount:shop:checkout
  aud = kubernetes-api-expected-audience

Token B:
  sub = system:serviceaccount:shop:checkout
  aud = inventory-api.internal.example
```

Cả hai có **cùng ServiceAccount subject**, nhưng bên nhận dự kiến khác.

### 5.1. Một token dành cho API server không mặc nhiên dùng cho dịch vụ khác

Nếu một ứng dụng đang gọi Kubernetes API bằng token được apiserver chấp nhận, mang token đó sang một service nội bộ khác rồi service khác cũng nhận một cách không kiểm `aud` → đó có thể là **token replay/cross-service confused-deputy risk**.

Service B phải kiểm rằng token thật sự được issuer cấp **cho audience của B**, thay vì chỉ kiểm chữ ký/subject.

### 5.2. Một external audience không cấp thêm RBAC

Ví dụ:

```text
aud = inventory-api.internal.example
```

Không có nghĩa ServiceAccount nhận quyền `get pods`, `list secrets` hoặc có quyền gọi mọi endpoint của inventory API.

Audience là **điều kiện xác thực bên nhận**. Sau khi token được xác thực, relying party vẫn cần **authorization riêng**: subject nào có quyền truy cập resource/operation nào?

### 5.3. Audience không phải hostname filter hay NetworkPolicy

- `aud` **không** chặn TCP connections tới hosts khác.
- `aud` không thay TLS server identity, SNI hoặc HTTPS trust.
- `aud` không ngăn token bị gửi nhầm hoặc bị đánh cắp.
- `aud` không có nghĩa các Kubernetes namespaces được truy cập.
- `aud` không ánh xạ trực tiếp thành RBAC verbs.
- `aud` không thay NetworkPolicy hoặc egress gateway allowlist.

Bên nhận **phải chủ động thực thi audience validation**. Nếu B bỏ qua `aud`, token dành cho A vẫn có thể bị B chấp nhận sai cách.

### 5.4. Một token có thể có nhiều audiences

JWT `aud` có thể có nhiều giá trị phù hợp. Khi xác thực, relying party cần kiểm giao nhau/đúng audience theo contract của verifier, đồng thời kiểm issuer/subject và các điều kiện khác.

Nhưng việc cấp **một token cho quá nhiều audiences** làm tăng số services có thể chấp nhận token nếu các services được cấu hình phù hợp. Với workload gọi hai hệ thống khác nhau, thường an toàn hơn khi tạo **hai projected tokens tách biệt** cùng subject nhưng audience khác và mount tối thiểu.

### 5.5. Audience mặc định của Kubernetes API server

Kubernetes API server có configured ServiceAccount API audiences. Khi `serviceAccountToken.audience` bị bỏ qua trong projection, token thường được yêu cầu theo **API server audience mặc định** mà cluster thiết lập.

Không hardcode:

```text
aud = https://kubernetes.default.svc
```

là giá trị chắc chắn trên mọi cluster. `--service-account-issuer` và `--api-audiences` của kube-apiserver, cùng managed Kubernetes integration, quyết định các giá trị thực.

**Hãy xem claims thực tế của token test/TokenRequest và cấu hình do platform team cung cấp.**

### 5.6. So sánh ngắn

| Tình huống | Audience nào nên dùng? | Ai cần kiểm? |
| --- | --- | --- |
| Pod gọi Kubernetes API | API server audience được cluster chấp nhận | kube-apiserver authenticator |
| Pod gọi internal relying party | Audience riêng được phía service chấp nhận | Internal service hoặc TokenReview proxy |
| Pod gọi cloud workload identity broker | Audience được workload-identity integration công bố | Cloud/broker verifier |
| Pod gọi hai service khác nhau | Thường tách projected token theo audience | Mỗi relying party |
| Pod không cần bất kỳ bearer token | Không mount token | Pod/workload platform policy |

---

## 6. Token có thời hạn và object binding

### 6.1. Token expiration không phải thời hạn sống của Pod

Một Pod có thể chạy nhiều ngày, trong khi token có TTL chỉ vài chục phút hoặc một giờ tùy policy. Nếu kubelet refresh token, ứng dụng có thể tiếp tục xác thực không gián đoạn **nếu ứng dụng đọc lại file đúng cách**.

Không suy rằng Pod phải restart khi token hết hạn. Cũng không suy rằng Pod tồn tại thì token cũ luôn hợp lệ.

### 6.2. Request TTL và actual TTL có thể khác

Trong TokenRequest/projection:

```yaml
expirationSeconds: 3600
```

nghĩa là yêu cầu thời hạn xấp xỉ **3.600 giây** (1 giờ). API server có thể áp giới hạn và lựa chọn TTL thực theo cấu hình/version, vì vậy **đọc `exp`/expirationTimestamp trả về** khi cần vận hành chính xác.

Không thiết kế:

```text
ngày nào đúng 12:00 UTC mới refresh
```

nếu TTL hoặc kubelet rotation không theo lịch đó. Dùng cơ chế đọc lại credential và retry có kiểm soát.

### 6.3. Bound token liên kết với object Kubernetes

Một Pod-bound ServiceAccount token có thể chứa claims tham chiếu:

```text
ServiceAccount namespace/name/UID
Pod name/UID
Token expiration
Issuer/audiences
```

Kube-apiserver có thể xác minh rằng các đối tượng ràng buộc tương ứng vẫn còn tồn tại và hợp lệ. Nếu Pod bị xóa, token ràng buộc với Pod đó không nên tiếp tục được xem như một credential độc lập còn hiệu lực theo logic server validation.

### 6.4. Pod name khác Pod UID

Một Pod bị xóa rồi tạo lại cùng tên:

```text
Pod token-demo UID=AAAA (đã xóa)
Pod token-demo UID=BBBB (mới)
```

Token gắn với UID cũ **không trở thành token của Pod mới** chỉ vì tên giống. Đây là lợi ích quan trọng của bound object UID so với các cơ chế nhận dạng chỉ dựa vào tên.

### 6.5. Xóa ServiceAccount hoặc Pod khác revoke Secret

Xóa ServiceAccount hoặc bound object có thể làm token không còn hợp lệ khi kube-apiserver thực hiện object-bound validation, nhưng:

- Không nhất thiết có hiệu lực tức thì trên mọi verifier **offline** chỉ dựa trên JWT signature.
- Có thể có cache/validation delay tùy verifier và Kubernetes implementation.
- Đối với incidents, cần xem relying parties có kiểm bound-object liveness hay chỉ kiểm cryptographic validity.
- Xóa một Secret không liên quan không thu hồi token project hiện tại.

Vì thế **token revocation semantics phụ thuộc bên xác minh và cơ chế kiểm**.

### 6.6. Token nhiều audiences vẫn có một thời hạn

Audience không tạo TTL riêng cho từng bên nhận trên cùng một JWT. Nếu token có `aud: ["a", "b"]` và `exp` 1 giờ, cả A/B phải xét cùng `exp` cùng với policy của từng bên.

Tách token per audience cho phép độc lập quản lý TTL/refresh, giảm phạm vi sử dụng và tránh mở rộng trust ngoài ý định.

---

## 7. Kubelet rotation: file đổi, process không tự đổi credential

Khi dùng projected token volume:

```text
Pod được tạo
  ↓
kubelet yêu cầu token theo audience/TTL/binding
  ↓
token được mount thành file read-only trong container
  ↓
trước expiry kubelet chủ động lấy token mới
  ↓
kubelet cập nhật nội dung qua projected volume
  ↓
process cần đọc lại file để dùng token mới
```

```mermaid
sequenceDiagram
    participant K as Kubelet
    participant A as kube-apiserver TokenRequest
    participant V as Projected volume
    participant P as App process
    participant S as Relying service
    K->>A: Request token (SA, Pod binding, aud, TTL)
    A-->>K: Signed token + actual expiration
    K->>V: Project token file
    P->>V: Read token for request
    P->>S: HTTPS request + bearer token
    S-->>P: Accepted if validation+authorization pass
    Note over K,V: Kubelet refreshes before expiry (implementation policy)
    K->>A: New TokenRequest
    A-->>K: New token
    K->>V: Update projected content
    P->>V: Reopen/read file for next request
    P->>S: Use rotated token
```

### 7.1. Không đọc token một lần rồi cache mãi

Mẫu dễ lỗi:

```text
startup:
  token = read_file("/var/run/.../token")

for every API call:
  Authorization: Bearer token
```

Sau vài giờ, kubelet đã refresh file nhưng process vẫn dùng chuỗi token **cũ trong memory** → `401 Unauthorized` khi token cũ hết hạn.

Mẫu bền hơn:

```text
for every new client session / refresh interval / retryable 401:
  safely read current token file
  use it over HTTPS
  avoid logging token bytes
```

Không nhất thiết đọc disk trước **mỗi HTTP request** nếu client library hỗ trợ credential rotation/caching hợp lý; phải biết expiry và refresh policy.

### 7.2. Cẩn thận file descriptors và atomic updates

Kubelet thường update projected volume qua kỹ thuật atomic writer/symlink swap. Nếu ứng dụng **giữ file descriptor của token cũ** hoặc watch một inode cũ, nó có thể không nhận được nội dung mới như kỳ vọng.

Khuyến nghị:

- **Reopen token file path** khi refresh, thay vì chỉ `seek(0)` trên descriptor cũ.
- Dùng Kubernetes client library hỗ trợ rotation khi có thể.
- Nếu dùng file watchers, kiểm hành vi inode/symlink replacement của library/OS.
- Thử token rotation trong staging, không đợi incident production.
- Tránh đọc ở thời điểm file volume đang chưa ready; có retry/backoff và readiness phù hợp.

### 7.3. Không giả định thời điểm rotation chính xác

Kubelet chủ động làm mới token trước khi hết hạn theo policy/version và tình trạng API server, nhưng không có hợp đồng rằng:

```text
mọi token 3600s sẽ được đổi đúng giây 2880
```

Đừng lập lịch cron trong container để delete/overwrite projected token file. Nó là **managed read-only volume**. Nếu rotation không hoạt động, kiểm kubelet/TokenRequest API/Pod Events và cluster health, không tự chỉnh file token bằng tay.

### 7.4. Phụ thuộc control plane availability

Khi kube-apiserver/TokenRequest API không khả dụng, kubelet có thể không lấy được token mới trước expiry. Workload đang chạy có thể tiếp tục phục vụ nghiệp vụ không cần token, nhưng các calls cần credential mới sẽ thất bại sau thời hạn.

Thiết kế:

- Error handling khi TokenRequest refresh tạm lỗi.
- Rate-limited retries để không tạo thác requests.
- Monitoring `401` theo thời gian và kubelet/service health.
- Không chuyển sang legacy long-lived token làm fallback tự động mà không được security review.
- Không vô hiệu hóa `exp` validation ở relying service để “tăng tính sẵn sàng”.

---

## 8. `serviceAccountToken` trong projected volume: schema cơ bản

Một Pod spec minh họa:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: projected-api-client
  namespace: demo
spec:
  serviceAccountName: workload-reader
  automountServiceAccountToken: false
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 360000"]
      volumeMounts:
        - name: api-token
          mountPath: /var/run/workload/api-credentials
          readOnly: true
  volumes:
    - name: api-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600
```

**Đây là cấu trúc, không phải Pod hoàn chỉnh để apply trên production.** Namespace/ServiceAccount cần tồn tại và image phải được cho phép.

### 8.1. Đọc cấu trúc theo tầng

```text
Pod serviceAccountName: workload-reader
Pod automountServiceAccountToken: false

Pod volumes:
  api-token:
    projected.sources:
      serviceAccountToken:
        path: token
        expirationSeconds: 3600
        audience: (omitted → default API audience)

Container:
  volumeMounts:
    api-token at /var/run/workload/api-credentials
```

File token xuất hiện ở:

```text
/var/run/workload/api-credentials/token
```

`path: token` là **đường dẫn tương đối bên trong projected volume**, còn `mountPath` là đường dẫn trong filesystem view của container.

### 8.2. `automountServiceAccountToken: false` không phủ định explicit projection

Trường `automountServiceAccountToken: false` thường tắt **automatic default ServiceAccount token injection/mounting**.

Nhưng nếu bạn **tự khai báo** projected volume có `serviceAccountToken` và container mount nó, kubelet vẫn có thể yêu cầu và project token đó theo semantics của volume nguồn.

Đây là điểm cực kỳ dễ nhầm:

```text
automount false → không tự gắn token mặc định
explicit projected SA token → vẫn được mount vì bạn đã khai báo
```

Nếu muốn Pod **không có ServiceAccount token**, vừa tắt automount **vừa không khai báo bất kỳ explicit token projection nào**.

### 8.3. Cấp audience cụ thể

Để token dành cho relying party riêng:

```yaml
volumes:
  - name: inventory-token
    projected:
      sources:
        - serviceAccountToken:
            audience: inventory-api.internal.example
            expirationSeconds: 600
            path: token
```

`audience: inventory-api.internal.example` là **định danh audience minh họa**, không phải hostname chắc chắn tồn tại hay Kubernetes API server audience. Producer và verifier phải thống nhất chính xác audience string.

### 8.4. `expirationSeconds` không phải số lần được dùng

Một token 600 giây có thể được trình nhiều lần trong thời hạn đó, nếu relying party cho phép. Nó không phải one-time password hoặc token chỉ được dùng một API call.

Nếu cần chống replay, cần thêm binding/channel proof/nonce/session controls ở relying service hoặc kiến trúc phù hợp; projected bearer token **không tự chống replay trong TTL**.

### 8.5. Token file là read-only nhưng không tự bảo đảm không bị đọc

`readOnly: true` giảm nguy cơ app sửa volume, nhưng process có quyền đọc file vẫn có thể **đọc và truyền token đi**.

Đừng mount token vào sidecars không cần nó. Nếu hai containers có trust boundary khác biệt, cân nhắc tách Pods/ServiceAccounts hoặc dùng workload identity broker theo platform policy.

---

## 9. Default automount và mount token explicit

### 9.1. Default mounted path phổ biến

Nhiều Kubernetes clusters tự gắn ServiceAccount credential vào container ở đường dẫn như:

```text
/var/run/secrets/kubernetes.io/serviceaccount/token
/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
/var/run/secrets/kubernetes.io/serviceaccount/namespace
```

Nhưng đường dẫn/nội dung thực tế có thể bị Pod `automountServiceAccountToken` hoặc admission policy điều chỉnh. Không viết phần mềm bắt buộc mọi Pod đều có những file đó.

### 9.2. Vì sao có `ca.crt` và `namespace`?

- `token`: credential dùng cho API server audience mặc định.
- `ca.crt`: trust bundle thường được cung cấp để client xác minh Kubernetes API server TLS, tùy cluster configuration.
- `namespace`: file mô tả namespace hữu ích cho clients.

Một **explicit projected volume chỉ có `serviceAccountToken`** không tự đồng nghĩa có đủ `ca.crt`/namespace. Nếu ứng dụng cần gọi API server, phải cấu hình Kubernetes API endpoint và CA trust theo cơ chế phù hợp. Không disable TLS verification chỉ vì thiếu CA file.

### 9.3. Precedence của automount setting

Kubernetes cho phép `automountServiceAccountToken` trên ServiceAccount và Pod; khi Pod có giá trị tường minh, cấu hình đó có thể ghi đè mặc định của ServiceAccount cho chính Pod.

Ví dụ:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: no-default-token
  namespace: demo
automountServiceAccountToken: false
```

hoặc:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-token
  namespace: demo
spec:
  serviceAccountName: no-default-token
  automountServiceAccountToken: false
```

Nhưng vẫn cần kiểm tra **Pod sau mutating admission** và explicit projections do chart/operator thêm vào.

### 9.4. Nếu app không gọi API, nên tắt automatic mount

Ví dụ một frontend chỉ nhận HTTP requests, không cần Kubernetes API token:

```yaml
spec:
  automountServiceAccountToken: false
```

Giảm credential surface. Tuy nhiên, phải kiểm tra service mesh, monitoring injector, workload-identity plugin và các sidecars có thực sự cần token hay không. Tắt token mà một controller hợp pháp cần có thể làm Pod/component lỗi.

### 9.5. Không cấp quyền quá rộng cho ServiceAccount `default`

Khi dùng:

```yaml
serviceAccountName: default
```

và mọi Pods trong namespace được tự mount token, một RBAC binding rộng trên `default` tạo ra **shared blast radius**.

Nên cấp ServiceAccount riêng theo workload, dùng Roles/RoleBindings hẹp và chỉ mount projected token tại container cần credential.

---

## 10. `kubectl create token`: phát token tạm từ TokenRequest

`kubectl create token` là giao diện CLI hữu ích để yêu cầu một token có thời hạn cho ServiceAccount, nếu RBAC của người thao tác cho phép gọi `serviceaccounts/token`.

Ví dụ trong **namespace lab**:

```bash
kubectl -n token-projection-lab create token workload-reader \
  --duration=10m \
  --audience=inventory-api.internal.example
```

**Cảnh báo:** Lệnh này in **raw bearer token** ra stdout. Không dùng trong CI logs, terminal recording hoặc chat/ticket không được bảo vệ. Trong phần lab, ta ưu tiên kiểm tra token files bằng `test -s` mà **không** in token.

### 10.1. Quyền cần cho TokenRequest

Quyền tạo ServiceAccount token thường là:

```text
resource: serviceaccounts
subresource: token
verb: create
```

Nếu caller không có quyền, có thể gặp `Forbidden`. Không giải quyết bằng cách cấp `cluster-admin` cho người dùng hoặc Pod.

TokenRequest cho ServiceAccount **không trao thêm RBAC quyền** cho ServiceAccount đó. Nó chỉ phát hành credential đại diện cho danh tính đã có.

### 10.2. Ví dụ chỉ trong shell bảo vệ output

Trên Bash/Linux, một cách hạn chế việc in token ra màn hình:

```bash
set +x  # Tắt xtrace nếu shell đã bật

TOKEN="$(kubectl -n token-projection-lab create token workload-reader \
  --duration=10m \
  --audience=inventory-api.internal.example)"

# Dùng $TOKEN trong công cụ được phê duyệt, KHÔNG echo.
# Khi xong:
unset TOKEN
```

Token nằm trong shell memory; `unset` chỉ xóa shell variable, **không xóa hoàn toàn mọi dấu vết khỏi RAM/process memory/swap**. Không copy token vào command arguments mà process listing/CI traces có thể tiết lộ; dùng secret-safe input mechanism của công cụ được phê duyệt.

### 10.3. Chỉ yêu cầu duration, server quyết định actual expiration

```bash
kubectl -n token-projection-lab create token workload-reader \
  --duration=10m
```

`--duration=10m` là yêu cầu. API server có thể kiểm soát tối đa/thời hạn thực được cấp. Nếu có nhu cầu chính xác, kiểm `exp` hoặc TokenRequest response qua phương pháp an toàn.

### 10.4. Bind token với một object khi cần

Một số phiên bản `kubectl create token` hỗ trợ các flags như:

```text
--bound-object-kind=Pod
--bound-object-name=example-pod
--bound-object-uid=<UID-of-example-pod>
```

Khi dùng, phải trỏ tới **object thật**, cùng phạm vi namespace phù hợp, theo loại object được API/version hỗ trợ. Đừng dùng `--bound-object-uid` giả hoặc UID của Pod cũ.

Một token tạo thủ công bằng CLI **không tự động được kubelet rotate** như một token file trong projected Pod volume. Client sở hữu token tạm phải thiết kế **credential refresh** riêng.

### 10.5. `kubectl auth can-i` không thay token authentication test

Ví dụ:

```bash
kubectl auth can-i get pods \
  --as=system:serviceaccount:token-projection-lab:workload-reader \
  -n token-projection-lab
```

Đây là **impersonation-based authorization check**, nếu người dùng có quyền impersonate, và **không chứng minh một token cụ thể còn hiệu lực/audience đúng**.

Có thể nhận `Forbidden` vì **người chạy không có quyền impersonate**, không phải ServiceAccount không được phép `get pods`. Khi cần kiểm token thật, dùng môi trường client/an toàn và API request hợp lệ, không dựa vào `--as` thay vì JWT verification.

---

## 11. Chuẩn bị lab: namespace, ServiceAccount và nguyên tắc giữ bí mật token

> **Lab:** Dùng namespace riêng `token-projection-lab`, ServiceAccount `workload-reader`, Pod `token-audience-demo` có **hai containers và hai projected tokens**. Một token dành cho Kubernetes API server, một token dành cho audience giả định `inventory-api.internal.example`. Chúng ta chỉ đọc file existence/metadata/claims và tùy chọn thử GET một Pod trong namespace theo RBAC tối thiểu. **Không tạo Secret token dài hạn, không đưa token vào terminal output, không tạo ClusterRole và không cấp cluster-admin.**

### 11.1. Giả định

- Có cluster Kubernetes dùng projected ServiceAccount token volumes và TokenRequest API.
- Bạn có quyền tạo Namespace, ServiceAccount, Pod, Role và RoleBinding trong namespace lab.
- Có quyền đọc Events, exec vào Pod và xem metadata theo phạm vi hợp lệ.
- Node Linux và các image `busybox:1.36`, `curlimages/curl:8.11.1` được registry/admission chấp nhận, hoặc bạn có image tương đương được phê duyệt.
- Cluster đã cấu hình ServiceAccount token issuer/signing và kubelet có thể yêu cầu token.
- Không có mutating policy bắt buộc mount credential khác trái với thiết kế lab.
- Có thể đọc ConfigMap `kube-root-ca.crt` trong namespace nếu muốn làm bài API request; nếu không có, vẫn làm phần projection và cần platform team cung cấp CA phù hợp.
- Không sử dụng bất kỳ ServiceAccount/token của production hoặc namespace dùng chung.

### 11.2. Kiểm tra context

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

Nếu context trỏ cluster production hoặc cluster không rõ chủ sở hữu/chi phí, **không chạy lab**. Các bước chỉ dành cho môi trường được phép tạo Pod và gọi Kubernetes API.

### 11.3. Kiểm tra quyền

```bash
kubectl auth can-i create namespaces

kubectl auth can-i create serviceaccounts -n token-projection-lab

kubectl auth can-i create pods -n token-projection-lab

kubectl auth can-i create roles.rbac.authorization.k8s.io \
  -n token-projection-lab

kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n token-projection-lab

kubectl auth can-i create pods/exec -n token-projection-lab

kubectl auth can-i create serviceaccounts/token -n token-projection-lab
```

Lệnh cuối kiểm quyền **gọi TokenRequest** thông qua `kubectl create token`, không bắt buộc cho kubelet projection nếu platform đã cấp quyền kubelet/controller đúng cách. Quyền gọi TokenRequest của operator **không** nên được trao cho mọi application Pod.

### 11.4. Tạo namespace

```bash
kubectl create namespace token-projection-lab

kubectl get namespace token-projection-lab
```

Nếu namespace đã tồn tại và chưa chắc owner, không dùng lại rồi xóa; chọn namespace lab khác được phê duyệt và cập nhật nhất quán trong mọi YAML/lệnh.

### 11.5. Kiểm tra CA bundle (nếu muốn test Kubernetes API over TLS)

```bash
kubectl -n token-projection-lab get configmap kube-root-ca.crt
```

Nhiều cluster tự công bố root CA bundle thông qua ConfigMap này, nhưng **không hứa hẹn mọi cluster có cấu hình giống nhau**. Nếu không tồn tại hoặc không có key `ca.crt`, không thêm `--insecure` cho curl. Thay vào đó dùng trust source được platform team cung cấp hoặc bỏ qua phần API call, chỉ thực hiện token projection checks.

### 11.6. Không ghi file token trên workstation nếu không cần

Lab được thiết kế để:

- Token được kubelet mount vào Pod, không sao chép raw token ra máy operator.
- Khi inspect, dùng `test -s` hoặc chỉ đọc phần payload claims.
- Khi thử API, Pod tự trình token qua HTTPS và chỉ ghi **HTTP status code**.
- Không in `Authorization` header hoặc bật curl verbose/trace.
- Không chạy `set -x` trong shell chứa token.
- Không commit file YAML có chứa token vào Git.

---

## 12. Manifest lab: hai containers nhận hai audiences khác nhau

Lưu file `token-audience-demo.yaml` trên máy thực hành:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: workload-reader
  namespace: token-projection-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: token-audience-demo
  namespace: token-projection-lab
  labels:
    app: token-audience-demo
    lab: sa-token-audience
spec:
  serviceAccountName: workload-reader
  automountServiceAccountToken: false

  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault

  containers:
    - name: api-consumer
      image: curlimages/curl:8.11.1
      command: ["/bin/sh", "-c", "sleep 360000"]
      volumeMounts:
        - name: api-credential
          mountPath: /var/run/identities/kubernetes
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "24Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"

    - name: inventory-consumer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 360000"]
      volumeMounts:
        - name: inventory-credential
          mountPath: /var/run/identities/inventory
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "48Mi"

  volumes:
    - name: api-credential
      projected:
        defaultMode: 0440
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600

    - name: inventory-credential
      projected:
        defaultMode: 0440
        sources:
          - serviceAccountToken:
              audience: inventory-api.internal.example
              expirationSeconds: 600
              path: token
```

### 12.1. Vì sao khai báo `automountServiceAccountToken: false` ở hai nơi?

ServiceAccount và Pod đều tắt automatic token mounting để biểu thị chủ đích: không muốn kubelet **tự động gắn một token mặc định vào mọi container**.

Nhưng Pod lại **cố ý** yêu cầu hai token khác nhau qua explicit projected volumes. Hành vi này hợp lệ về mặt cơ chế và là điểm thực hành của bài.

Sau mutating admission, kiểm Pod live xem có thêm mounts/credentials nào do platform inject không; chính sách thực tế có thể khác lab mẫu.

### 12.2. `api-credential` dành cho Kubernetes API server

```yaml
- name: api-credential
  projected:
    sources:
      - serviceAccountToken:
          path: token
          expirationSeconds: 3600
```

Omit `audience` để yêu cầu audience mặc định của kube-apiserver theo cấu hình cluster. Token này được mount **chỉ vào container `api-consumer`**.

File:

```text
/var/run/identities/kubernetes/token
```

**Token vẫn bị subject RBAC giới hạn.** Nó không cho phép đọc Pod chỉ vì audience là API server.

### 12.3. `inventory-credential` dành cho external relying party

```yaml
- name: inventory-credential
  projected:
    sources:
      - serviceAccountToken:
          audience: inventory-api.internal.example
          expirationSeconds: 600
          path: token
```

Token này được mount **chỉ vào container `inventory-consumer`**.

File:

```text
/var/run/identities/inventory/token
```

Không có service inventory thật trong lab; ta chỉ xem audience claim và giải thích nó sẽ được một relying service cần audience này xác minh ra sao.

### 12.4. Cùng subject, khác token audience

Cả hai token đại diện ServiceAccount:

```text
system:serviceaccount:token-projection-lab:workload-reader
```

nhưng khác `aud` và có thể khác `exp`. Đây **không phải hai ServiceAccounts**.

Nếu bạn muốn container A và B có **danh tính ServiceAccount độc lập** trong Kubernetes, một Pod chỉ có `spec.serviceAccountName` cho toàn Pod; nên tách chúng thành **hai Pods** với hai ServiceAccounts, thay vì mong `volumeMount` tạo subject mới.

### 12.5. Vì sao có `fsGroup: 2000` và `defaultMode: 0440`?

Ví dụ dùng Linux non-root UID 10001, primary GID 2000. Projected volume file mode `0440` cho owner/group đọc khi filesystem ownership được xử lý phù hợp.

Kubelet/volume plugin có thể áp `fsGroup` và ownership theo đặc tính volume. Nếu container `Permission denied`, **không tự `chmod 777` và không chuyển sang root/privileged Pod**. Đọc file mode/uid/gid, container `id`, Events và điều chỉnh theo security policy/CNI/CSI/runtime đã được hỗ trợ.

Trong một số lab Kubernetes, owner/group mapping của projected token có thể khác giả định; nếu platform không hỗ trợ group-readable projection, hãy chọn file mode/UID và image phù hợp theo tài liệu của provider. Không giảm security chỉ để cho bài lab luôn pass ở mọi cluster.

### 12.6. `readOnlyRootFilesystem` không ngăn token projection

`readOnlyRootFilesystem: true` áp vào root filesystem của container. Projected token volume là **mount riêng** do kubelet quản lý; nó vẫn có thể được cập nhật bởi kubelet trong khi process bên trong Pod nhìn nó ở chế độ read-only.

Không cố dùng `echo token > /var/run/identities/.../token` trong app container; ứng dụng không nên ghi token.

### 12.7. Tách mounts giảm phơi lộ, không chứng minh sandbox tuyệt đối

`api-consumer` không mount `inventory-credential`, và `inventory-consumer` không mount `api-credential`. Điều này tuân thủ nguyên tắc **chỉ cấp credential cho process cần nó**.

Nhưng các containers vẫn cùng Pod, có thể có shared kernel/network/process attack surfaces tùy cấu hình. **Không dùng việc tách volumeMounts làm security boundary đủ mạnh cho hai tenants không tin cậy.**

---

## 13. Triển khai lab và kiểm token file mà không in raw credential

### 13.1. Server-side dry-run

```bash
kubectl apply --dry-run=client -f token-audience-demo.yaml

kubectl apply --dry-run=server -f token-audience-demo.yaml
```

Dry-run chỉ kiểm schema/admission phù hợp, **không chứng minh kubelet token projection/rotation đã hoạt động**.

### 13.2. Apply

```bash
kubectl apply -f token-audience-demo.yaml

kubectl -n token-projection-lab wait \
  --for=condition=Ready pod/token-audience-demo \
  --timeout=180s
```

Nếu Pod chưa Ready:

```bash
kubectl -n token-projection-lab describe pod token-audience-demo

kubectl -n token-projection-lab get events \
  --sort-by=.lastTimestamp
```

Lỗi mount có thể do ServiceAccount không tồn tại, TokenRequest/issuer không hoạt động, access file modes, admission hoặc image pull.

### 13.3. Kiểm ServiceAccount thật của Pod

```bash
kubectl -n token-projection-lab get pod token-audience-demo \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
```

Kỳ vọng:

```text
workload-reader
```

Kiểm explicit volume mounts bằng Pod YAML:

```bash
kubectl -n token-projection-lab get pod token-audience-demo \
  -o yaml
```

Không tìm raw token trong YAML — projected token **không cần tồn tại như Secret data trong Pod spec**.

### 13.4. Xác nhận token Kubernetes API hiện diện

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- sh -c \
  'test -s /var/run/identities/kubernetes/token && echo API_TOKEN_PRESENT'
```

Lệnh chỉ in `API_TOKEN_PRESENT` nếu file không rỗng, **không in token**.

### 13.5. Xác nhận token inventory audience hiện diện

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c inventory-consumer -- sh -c \
  'test -s /var/run/identities/inventory/token && echo INVENTORY_TOKEN_PRESENT'
```

Kỳ vọng `INVENTORY_TOKEN_PRESENT`.

### 13.6. Kiểm cross-mount absence

Trong container API:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- sh -c \
  'test ! -e /var/run/identities/inventory/token && echo OTHER_TOKEN_NOT_MOUNTED'
```

Trong container inventory:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c inventory-consumer -- sh -c \
  'test ! -e /var/run/identities/kubernetes/token && echo OTHER_TOKEN_NOT_MOUNTED'
```

Đây chỉ là bằng chứng **hai paths không được mount như trong YAML**, không có nghĩa attacker trong cùng Pod không bao giờ có thể tìm credential bằng một lỗ hổng khác.

### 13.7. Kiểm automatic default path không xuất hiện

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- sh -c \
  'test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token && echo NO_DEFAULT_AUTOMOUNT'
```

Kỳ vọng default token path không tồn tại vì chúng ta dùng automount false. Nếu vẫn tồn tại, kiểm actual Pod spec/admission-injected mounts và công cụ runtime/platform đang dùng.

### 13.8. Không lưu credential vào stdout logs

Tránh:

```bash
# KHÔNG chạy trong môi trường dùng chung
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- \
  cat /var/run/identities/kubernetes/token
```

Dòng lệnh trên hiển thị raw bearer token. Không dùng `kubectl cp` để kéo file token xuống workstation rồi upload vào ticket/chat hoặc commit vào Git.

### 13.9. Kiểm permissions một cách giới hạn

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- sh -c \
  'id; ls -ld /var/run/identities/kubernetes; ls -l /var/run/identities/kubernetes/token'
```

Không đọc nội dung token. Một số projected volumes dùng symlink để atomic update; `ls -l` có thể hiển thị symlink/file target và quyền khác nhau. Kiểm cách file thực được access, không kết luận từ một đường symlink duy nhất.

---

## 14. Inspect JWT payload an toàn: hiểu claims, không xác minh

Để học audience và expiration, ta có thể decode **phần payload của JWT** mà không xuất toàn bộ bearer token ra workstation. Đây là thao tác quan sát **chỉ cho lab**; claims có thể lộ internal namespace/UID/issuer và không nên đưa vào log công khai.

### 14.1. Chỉ lấy phần payload từ token API

Lệnh này dùng `cut` trong container để đưa **phần thứ hai** của JWT qua stdout, rồi Python 3 ở máy thao tác decode và **chỉ in các trường được chọn**:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- \
  sh -c 'cut -d. -f2 /var/run/identities/kubernetes/token' \
| python3 -c '
import base64, json, sys
part = sys.stdin.read().strip()
part += "=" * ((4 - len(part) % 4) % 4)
claims = json.loads(base64.urlsafe_b64decode(part))
for key in ("iss", "sub", "aud", "iat", "nbf", "exp"):
    print(f"{key}: {claims.get(key)}")
'
```

**Quan trọng:**

- Đây là **decode**, không kiểm chữ ký.
- Đầu ra vẫn tiết lộ issuer, ServiceAccount subject và timing, nên chỉ chạy trên terminal/lab được phê duyệt.
- Không dùng `kubectl exec -t` trong pipeline vì PTY có thể thêm ký tự điều khiển.
- Cần `python3` trên workstation; nếu không có, bỏ qua bước inspect claims, không cài tools lên production node để học.
- `cut` tách JWT compact serialization có đúng ba segments; nếu API token format khác, phải dừng chứ không cố parse tùy tiện.

### 14.2. Chỉ lấy phần payload từ token inventory

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c inventory-consumer -- \
  sh -c 'cut -d. -f2 /var/run/identities/inventory/token' \
| python3 -c '
import base64, json, sys
part = sys.stdin.read().strip()
part += "=" * ((4 - len(part) % 4) % 4)
claims = json.loads(base64.urlsafe_b64decode(part))
for key in ("iss", "sub", "aud", "exp"):
    print(f"{key}: {claims.get(key)}")
'
```

Quan sát:

- `sub` thường **giống nhau** vì cả hai tokens đại diện `workload-reader`.
- `aud` khác nhau theo hai cấu hình.
- `exp` khác tùy TTL thực và thời điểm token được phát/refresh.
- Kubernetes-specific claims có thể chứa Pod UID/ServiceAccount UID, nhưng bài lab không cần in chúng ra.

### 14.3. Diễn giải thời điểm hết hạn

`exp` thường là số giây Unix timestamp. Để chuyển một giá trị đã decode thành thời gian UTC trên máy có Python 3:

```bash
python3 -c '
from datetime import datetime, timezone
example_exp = 1795003600
print(datetime.fromtimestamp(example_exp, tz=timezone.utc).isoformat())
'
```

`1795003600` là **giá trị minh họa**, không phải expiration của token lab. Nếu hiện tại máy và server lệch giờ đáng kể, TokenReview/kube-apiserver có thể từ chối token chưa valid hoặc đã expired.

### 14.4. Không in JWT signature để chứng minh verification

Ngay cả khi đã decode `iss/sub/aud/exp` hợp lý, token có thể có:

- Chữ ký sai.
- Issuer bị giả mạo.
- Key đã bị xoay và verifier không còn chấp nhận.
- Pod UID/SA UID không còn tồn tại.
- Audience không được bên nhận chấp nhận.
- Token bị vô hiệu theo chính sách cluster.

Cần một **server-side verification** như API server authentication/TokenReview hoặc verifier JWKS đầy đủ để chứng minh token thật.

---

## 15. Optional lab: 403 khi thiếu RBAC, 200 sau RoleBinding

Mục tiêu của phần này không phải học một HTTP client cụ thể mà là phân biệt **authentication thành công** với **authorization được cấp**. Dùng đúng token audience API server để gửi một request **GET Pod lab** qua HTTPS.

> Chỉ chạy khi namespace có `kube-root-ca.crt` tin cậy cho Kubernetes API server, image `curlimages/curl` hoạt động, bạn có quyền tạo Role/RoleBinding và được phép thử. Không dùng `--insecure` hoặc in raw token.

### 15.1. Vì sao Pod hiện tại chưa có `ca.crt`?

Manifest phần 12 chỉ project token, không project CA trust bundle. `automountServiceAccountToken: false` cũng tắt default projected mount thường có CA.

Chúng ta cần một cơ chế trust riêng cho API HTTPS, ví dụ ConfigMap `kube-root-ca.crt` đã được quản lý bởi cluster. **Không giả định ConfigMap này luôn tồn tại hoặc chứa CA đúng.**

### 15.2. Thêm CA bundle vào Pod (tạo Pod lại trong lab)

Thêm **một projected source** vào volume `api-credential`:

```yaml
volumes:
  - name: api-credential
    projected:
      defaultMode: 0440
      sources:
        - serviceAccountToken:
            path: token
            expirationSeconds: 3600
        - configMap:
            name: kube-root-ca.crt
            items:
              - key: ca.crt
                path: ca.crt
```

**Đây là đoạn sửa volume**, không phải file YAML hoàn chỉnh. Với Pod đang tồn tại, các trường volume sources thường không thể cập nhật tùy ý. Trong namespace lab:

```bash
kubectl -n token-projection-lab delete pod token-audience-demo
```

Sửa **bản sao `token-audience-demo.yaml` trên máy thực hành** để thêm ConfigMap source như trên, rồi:

```bash
kubectl apply --dry-run=server -f token-audience-demo.yaml
kubectl apply -f token-audience-demo.yaml

kubectl -n token-projection-lab wait \
  --for=condition=Ready pod/token-audience-demo \
  --timeout=180s
```

Lệnh delete Pod làm token Pod-bound cũ trở nên không còn hợp lệ theo cơ chế của kube-apiserver; Pod mới có UID/token mới. Đừng sử dụng thao tác tương đương trên workload production có dữ liệu tạm cần giữ.

### 15.3. Trước RoleBinding: ứng dụng không có quyền GET Pod

Trong container `api-consumer`, chạy lệnh chỉ in HTTP code. Để tránh đặt bearer token trong command-line args của `curl`, chúng ta truyền config qua **stdin**:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- sh -c '
  set -eu
  TOKEN_FILE=/var/run/identities/kubernetes/token
  CA_FILE=/var/run/identities/kubernetes/ca.crt
  {
    printf "cacert = \"%s\"\n" "$CA_FILE"
    printf "header = \"Authorization: Bearer %s\"\n" "$(cat "$TOKEN_FILE")"
    printf "url = \"https://kubernetes.default.svc/api/v1/namespaces/token-projection-lab/pods/token-audience-demo\"\n"
  } | curl --silent --show-error --output /dev/null \
           --write-out "HTTP_STATUS=%{http_code}\n" --config -
  '
```

Kỳ vọng trong cluster áp RBAC bình thường, ServiceAccount chưa được cấp `get pods` → **HTTP 403**. Thực tế khác nếu có existing RoleBindings/cluster-level grants cho group/SA hoặc cluster admission/proxy đặc thù.

Lệnh này không in token vào output theo thiết kế, nhưng bearer token vẫn đi qua container memory/pipe; tránh shell xtrace, raw process recording, curl debug logging và chạy trên môi trường không tin cậy.

### 15.4. Tạo Role tối thiểu chỉ cho GET chính Pod lab

File `token-lab-rbac.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: token-lab-read-one-pod
  namespace: token-projection-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    resourceNames: ["token-audience-demo"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: token-lab-read-one-pod
  namespace: token-projection-lab
subjects:
  - kind: ServiceAccount
    name: workload-reader
    namespace: token-projection-lab
roleRef:
  kind: Role
  name: token-lab-read-one-pod
  apiGroup: rbac.authorization.k8s.io
```

Role cho phép **GET một Pod có tên cụ thể**, không cho list toàn namespace và không cho đọc Secrets. Đây là ví dụ của **least privilege**.

### 15.5. Áp Role/RoleBinding

```bash
kubectl apply --dry-run=server -f token-lab-rbac.yaml

kubectl apply -f token-lab-rbac.yaml

kubectl -n token-projection-lab get role,rolebinding
```

Chạy lại **đúng lệnh curl ở phần 15.3**.

Kỳ vọng HTTP 200 khi:

- Kubernetes API authentication chấp nhận token audience mặc định.
- ServiceAccount còn hợp lệ.
- RoleBinding đã reconcile.
- GET route đúng Pod hiện có.
- TLS trust và network path hoạt động.

Nếu HTTP 401, xem token/issuer/audience/time trước RBAC. Nếu HTTP 403, xem RoleBinding/subject/Role rules và những authorizers khác.

### 15.6. Kết quả cần hiểu

```text
Trước RoleBinding:
  valid token + no get pod permission → thường 403

Sau RoleBinding:
  valid token + narrow get pod permission → thường 200
```

Ta **không thay token** để cấp RBAC. Quyền thay đổi ở Role/RoleBinding; token vẫn xác thực cùng subject.

### 15.7. Vì sao không dùng ClusterRole `cluster-admin`?

Một lab chỉ cần GET một Pod không cần quyền `get secrets`, tạo Deployments hay impersonate. Cấp `cluster-admin` sẽ che bài học về phân tách authentication/authorization và mở blast radius khi token bị lộ.

Một `Role` namespaced với `resourceNames` là ví dụ có ý nghĩa bảo mật rõ ràng hơn.

---

## 16. Optional lab: sai audience có thể bị API server từ chối

Chúng ta có token `inventory-credential`:

```yaml
audience: inventory-api.internal.example
```

Nhưng API server mong đợi **API audience** của cluster. Token inventory được phát cho một relying service khác; **không dùng nó làm credential Kubernetes API production**.

### 16.1. Kỳ vọng về nguyên tắc

```text
Request:
  GET https://kubernetes.default.svc/api/v1/namespaces/token-projection-lab/pods/token-audience-demo
  Authorization: Bearer <inventory-audience-token>

API server validation:
  signature ✔
  issuer ✔
  exp ✔
  audience mismatch ✗
  → authentication fails, thường HTTP 401
```

Đây là biểu diễn khái niệm. Behavior cụ thể phụ thuộc API server configured audiences và các authentication mechanisms khác. Nếu administrator vô tình cấu hình `inventory-api.internal.example` là một API audience được chấp nhận, test không còn là negative control hợp lệ.

### 16.2. Vì sao không biến đây thành bước mặc định chạy thật?

Không cần thử replay một token cố ý sai audience tới API server để chứng minh bài học nếu không có quyền testing. Bạn có thể quan sát claims từ phần 14, đối chiếu documented API audience của platform và hiểu validation contract.

Nếu platform cho phép negative test trong lab, phải:

- Giữ token trong container, không in ra hoặc lưu file ngoài.
- Sử dụng HTTPS có CA trust đúng.
- Gửi **chỉ một GET request** an toàn tới Pod lab, không làm lộ authorization header.
- Kiểm HTTP status/TokenReview events theo quyền.
- Không lặp hàng nghìn request có thể gây rate limiting hoặc security alert.
- Không giải quyết 401 bằng cách tắt audience validation.

### 16.3. `403` với inventory token không có nghĩa audience đã được enforce

Nếu request bằng token inventory nhận 403 thay vì 401, có thể API server đã **xác thực token** (ví dụ API audiences config rộng hoặc authenticator khác), rồi RBAC từ chối. Phải xem cấu hình và logs, không tự kết luận “RBAC đã bảo vệ audience”.

Lý tưởng:

```text
Wrong audience → authentication reject
Correct audience but no permission → authorization reject
```

Hai cơ chế cần được kiểm độc lập.

---

## 17. TokenReview: một relying service xác minh token đúng audience

Một dịch vụ nội bộ muốn chấp nhận Kubernetes ServiceAccount token có hai chiến lược phổ biến:

1. **Gọi Kubernetes TokenReview API** để API server xác minh token theo audience yêu cầu.
2. **Xác minh JWT offline** từ issuer/JWKS với những giới hạn về bound-object liveness/revocation.

TokenReview thường thuận tiện hơn khi cần kube-apiserver thực hiện cả kiểm tra ràng buộc Pod/ServiceAccount.

### 17.1. Luồng request

```mermaid
sequenceDiagram
    participant W as Workload Pod
    participant R as Inventory API
    participant K as Kubernetes TokenReview API
    W->>R: HTTPS Authorization: Bearer inventory-audience-token
    R->>K: TokenReview(token, audiences=["inventory-api.internal.example"])
    K-->>R: authenticated, user, matched audiences/error
    R->>R: Kiểm expected audience + allowed subject/permissions
    R-->>W: 200/403 hoặc 401 tùy xác thực và ủy quyền
```

Relying service phải được cấu hình một **credential riêng có quyền gọi TokenReview** hoặc sử dụng một broker được platform quản lý. Không gửi raw token nhận từ client sang những endpoints không được phép.

### 17.2. TokenReview là một API resource, không phải RoleBinding

Request shape minh họa (token **được redacted, KHÔNG phải manifest để apply**):

```yaml
apiVersion: authentication.k8s.io/v1
kind: TokenReview
spec:
  token: "REDACTED_DO_NOT_COMMIT"
  audiences:
    - inventory-api.internal.example
```

Phía service phải xây TokenReview request **trong memory** trên một HTTPS connection an toàn, không tạo YAML thật có token rồi lưu Git, log hoặc ticket.

Không coi `kubectl apply -f tokenreview.yaml` là cách thực hành đúng: tokenreview là API review request, không phải configuration resource được lưu lâu dài.

### 17.3. Response shape và điều phải kiểm

Một response được giản lược:

```yaml
apiVersion: authentication.k8s.io/v1
kind: TokenReview
status:
  authenticated: true
  user:
    username: system:serviceaccount:token-projection-lab:workload-reader
    groups:
      - system:serviceaccounts
      - system:serviceaccounts:token-projection-lab
      - system:authenticated
  audiences:
    - inventory-api.internal.example
```

**Không coi đây là response thật của cluster.** Relying service cần xác minh:

- `status.authenticated == true`.
- Audience phù hợp expected audience và kết quả verification.
- Username/UID/extra identity fields phù hợp policy khi cần.
- ServiceAccount/namespace thuộc allowlist của hệ thống.
- Operation/resource đang yêu cầu được **authorization** riêng.
- Lỗi TokenReview được xử lý fail-closed theo policy, không `allow all` khi API server timeout.

### 17.4. Vì sao cần `spec.audiences`?

Nếu TokenReview request **bỏ qua `audiences`**, default audience dùng cho Kubernetes API server có thể được áp dụng. Một relying party bên ngoài thường cần kiểm token cho **audience của chính nó**, không phải API server audience mặc định.

Nếu làm sai, bạn có thể:

- Từ chối token hợp lệ được cấp riêng cho dịch vụ.
- Hoặc tệ hơn, chấp nhận token sai audience nếu implementation bỏ qua kiểm tra khác.

Relying service **nên yêu cầu audience cụ thể của nó** và kiểm kết quả matched audiences.

### 17.5. Ai có quyền gọi TokenReview?

Kubernetes authorization cho việc tạo TokenReview thường yêu cầu permission tương ứng với:

```text
apiGroup: authentication.k8s.io
resource: tokenreviews
verb: create
```

Đây là quyền nhạy cảm ở mức API review. Không mặc định cấp nó cho mọi application Pod hoặc cho ServiceAccount của bên gửi token.

Thường thiết kế **trusted verification service/gateway** với quyền tối thiểu, giám sát và network restrictions phù hợp. Việc cấp/thu hồi RBAC cho TokenReview thuộc platform/security ownership; lab này **không** tạo ClusterRole/ClusterRoleBinding đó.

### 17.6. TokenReview không thay application authorization

Một token được TokenReview xác thực:

```text
sub = system:serviceaccount:payments:worker
```

không có nghĩa service inventory phải cho đọc mọi bản ghi. Nó mới chứng minh caller có danh tính đã xác thực. Dịch vụ vẫn phải ánh xạ danh tính sang **app roles/scopes** đúng policy của mình.

Không dùng nguyên `authenticated: true` làm điều kiện đủ để cấp quyền admin.

### 17.7. Khi API server không thể trả TokenReview

Relying party cần quy định:

- Timeout và retry với exponential backoff.
- Cache có TTL **không dài hơn policy an toàn** và không vượt expiry token.
- Fail-closed/availability tradeoff được duyệt.
- Alert khi TokenReview latency/error tăng.
- Không log raw client token khi debugging.
- Rate limits và circuit breakers để tránh overload control plane.

Một cache kết quả TokenReview phải xét **audience** và **token identity**, không dùng chỉ `sub` rồi coi mọi token của ServiceAccount có cùng trạng thái xác thực.

---

## 18. Offline verification với issuer/JWKS: lợi ích và giới hạn

Kubernetes ServiceAccount issuer có thể cung cấp OIDC discovery metadata và JWKS/public signing keys theo cấu hình cluster, giúp một relying party xác minh JWT mà không gọi TokenReview cho mọi request.

### 18.1. Những điều một JWT verifier phải làm

Một verifier đúng cần:

1. Xác định **issuer tin cậy** trước; không lấy issuer URL bất kỳ từ token client và tin ngay.
2. Nạp discovery/JWKS từ nguồn được platform cho phép, qua HTTPS/trust chain và chống SSRF.
3. Chỉ chấp nhận thuật toán/chữ ký phù hợp các keys được tin.
4. Kiểm `iss` **khớp chính xác** issuer policy.
5. Kiểm `aud` khớp relying party audience.
6. Kiểm `exp`, `nbf`, clock skew có giới hạn và token lifetime policy.
7. Kiểm `sub`/namespace/ServiceAccount identity được phép.
8. Kiểm Kubernetes-specific claims chỉ khi schema/trust contract rõ.
9. Có cache key rotation/revocation strategy thích hợp.
10. Thực hiện authorization nghiệp vụ sau khi authenticate.

### 18.2. Offline JWT signature verification không nhất thiết kiểm Pod còn tồn tại

Một JWT có chữ ký hợp lệ, `exp` trong tương lai và `aud` đúng **chưa chứng minh Pod gắn với token đang còn sống** nếu verifier chỉ kiểm crypto/registered claims mà không hỏi Kubernetes API.

Ví dụ:

```text
t0: Pod A có token Pod-bound, exp=t0+1h
t1: Pod A bị xóa
t2: Token bị attacker giữ lại

Kubernetes TokenReview có thể xem Pod binding không còn hợp lệ.
Offline JWT verifier chỉ đọc signature/exp có thể vẫn nhận token tới exp.
```

Đây là **sự khác biệt bảo mật rất quan trọng**. Nếu cần revoke nhanh theo Pod deletion, dùng TokenReview hoặc một chiến lược kiểm bound object/liveness phù hợp được platform thiết kế.

### 18.3. JWKS key rotation và cache

Nếu verifier giữ signing key cũ vô thời hạn, nó có thể tiếp tục tin credential không nên được chấp nhận. Nếu verifier refresh keys quá chậm, tokens mới sau issuer key rotation có thể bị từ chối.

Cần chính sách:

- JWKS fetch qua trusted URL/CA.
- Cache và refresh hợp lý với key IDs/release docs.
- Không chấp nhận keys chưa được phê duyệt.
- Theo dõi signature verification errors sau rotation.
- Nhiều issuer/key versions có thể cùng tồn tại trong giai đoạn chuyển tiếp theo cấu hình.
- Có runbook khi issuer signing key bị nghi lộ.

### 18.4. Không giả định OIDC discovery luôn public trên Internet

Managed clusters có thể dùng issuer URL, discovery endpoint hoặc workload identity federation riêng, với cách phân phối trust documents khác nhau.

Không tự công khai serviceaccount signing keys hay expose kube-apiserver endpoint mới chỉ để service bên ngoài lấy JWKS. Hỏi platform/security owner về issuer discovery endpoint được công bố và các giới hạn truy cập.

### 18.5. TokenReview vs offline comparison

| Tiêu chí | TokenReview | Offline JWT/JWKS verification |
| --- | --- | --- |
| Kiểm chữ ký/issuer/audience/time | Kubernetes authenticator thực hiện | Service verifier phải tự thực hiện đúng |
| Pod/ServiceAccount bound-object liveness | Có thể được server xác minh | Không tự có nếu chỉ kiểm crypto |
| Phụ thuộc control plane mỗi request | Có nếu không cache | Không trong đường xác minh thông thường |
| Latency | Thêm API request hoặc cache | Thường thấp hơn sau key cache |
| RBAC quyền verify | Cần quyền TokenReview cho trusted caller | Không cần quyền TokenReview cho xác minh crypto |
| Rủi ro triển khai | API availability/cache/authz | JWT implementation, stale JWKS, revocation gap |
| Phù hợp | Cần current Kubernetes identity/binding status | Relying party đã có trust/federation design rõ |
| Vẫn phải authorization riêng? | Có | Có |

---

## 19. ServiceAccount token khác workload identity federation ra sao?

Khi Pod cần gọi cloud provider API hoặc một hệ thống nhận diện khác, có thể có các cơ chế **workload identity federation**:

```text
Kubernetes projected token
  ↓
Issuer/audience/subject validation tại trusted broker/STS
  ↓
Cloud/provider credentials hoặc short-lived access token khác
  ↓
Gọi API đích
```

Ví dụ các managed Kubernetes integrations có thể dùng AWS IAM Roles for Service Accounts/EKS Pod Identity, Azure Workload Identity hoặc GKE Workload Identity Federation, nhưng **không phải tất cả dùng cùng một projected token format/path/audience**.

### 19.1. Một token phục vụ broker không có nghĩa là cloud API token

Một projected Kubernetes JWT dành cho cloud STS/workload identity broker thường là credential **đầu vào cho exchange/federation**. Cloud API token được trả về có issuer, audience, permissions và expiration **khác**.

Không gửi Kubernetes ServiceAccount token trực tiếp vào một cloud API nếu provider yêu cầu token exchange hoặc một credential riêng.

### 19.2. Audience trong federation rất quan trọng

Broker/STS phải chỉ chấp nhận audience đã thỏa thuận, ví dụ một audience mà cloud provider công bố. Đừng thay bằng:

```text
audience: "*"
```

hoặc audience của Kubernetes API khi provider không yêu cầu. Wildcard audience không phải một lựa chọn chuẩn để “chấp nhận tất cả” trong projected token API.

### 19.3. Federation không đồng nghĩa được cấp quyền cloud

Ngay cả khi broker xác minh đúng issuer/audience/subject, cloud IAM role/policy vẫn quyết định:

- Pod được assume role nào.
- Resource cloud nào được truy cập.
- Thao tác read/write/admin nào được phép.
- Có hạn chế namespace/ServiceAccount/cluster identity không.
- Có trust policy chống nhầm issuer/subject audience không.

Đây là tương đương của **authentication khác authorization** ở hệ thống thứ hai.

### 19.4. Không xây federation bằng cách bỏ qua JWT signature

Một sai lầm nghiêm trọng là decode `sub` từ token, thấy `system:serviceaccount:prod:payments`, rồi cấp cloud credentials tương ứng mà không verify issuer/signature/audience/temporal claims. Kẻ tấn công có thể tự tạo payload.

Sử dụng STS/issuer integration được provider hỗ trợ và có security review, không tự viết một parser token vài dòng làm trust anchor production.

---

## 20. RBAC least privilege khi sử dụng token

Audience và TTL giúp xác thực an toàn hơn, nhưng **RBAC vẫn quyết định hành động Kubernetes API**.

### 20.1. Mẫu Role hẹp

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
```

Role này cho phép đọc **một ConfigMap theo tên cụ thể** trong namespace, không được list mọi ConfigMaps hoặc đọc Secrets.

RoleBinding:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-settings-reader
  namespace: demo
subjects:
  - kind: ServiceAccount
    name: workload-reader
    namespace: demo
roleRef:
  kind: Role
  name: configmap-reader
  apiGroup: rbac.authorization.k8s.io
```

Hai YAML này là **mẫu minh họa**, không phải lab resource ở namespace `token-projection-lab`. Nếu apply vào cluster, phải tạo ServiceAccount/ConfigMap tương ứng và được team owner phê duyệt.

### 20.2. ResourceNames và `list`/`watch` có khác biệt

RBAC `resourceNames` là một cách hạn chế `get` theo tên. Với các verb như `list`/`watch`, cần xem API client có truyền field selector `metadata.name` đúng và Kubernetes RBAC semantics cụ thể; đừng viết rule `list` rồi nghĩ sẽ tự lọc output theo resourceNames một cách bí mật cho mọi client.

### 20.3. Không cấp `secrets get/list` chỉ để xác minh token

TokenReview là một API authentication review, **không cần quyền đọc mọi Secret** trong cluster. Tương tự, đọc ServiceAccount token projected file trong một Pod không yêu cầu bạn cấp ServiceAccount quyền `get secrets`.

Cấp quyền đọc Secrets rộng cho ServiceAccount làm token bị lộ nguy hiểm hơn. Tránh “hướng dẫn debug” bằng cách cấp `cluster-admin` hoặc list toàn bộ Secrets.

### 20.4. Authentication identity có thể được dùng cho audit

Kubernetes audit logs có thể ghi user identity và verb/resource nhưng không nên ghi raw bearer tokens. Cần retention/PII policy phù hợp và audit identities đủ hẹp để phân biệt workloads.

Nếu hàng chục Deployments dùng chung một ServiceAccount, audit khó phân biệt từng ứng dụng. Dùng service account per workload để có traceability tốt hơn.

### 20.5. Namespace isolation không tự bảo vệ khỏi RBAC cluster-wide

Một ServiceAccount trong namespace `dev` có thể được gắn ClusterRoleBinding rộng nếu platform cấu hình sai. Namespace scope của SA token **không tự giới hạn toàn bộ RBAC resources** mà subject đó được ủy quyền.

Do đó, phải review **RoleBindings và ClusterRoleBindings** (theo quyền được cấp) khi điều tra vì sao một token có thể làm nhiều thao tác hơn mong đợi.

---

## 21. Kiểm tra token rotation có kiểm soát, không lộ nội dung

### 21.1. Điều gì nên thay đổi?

Trong Pod lab, projected token có thể được kubelet refresh và file nội dung token được thay bằng credential mới trước khi `exp` cũ hết hạn.

Ta có thể quan sát:

- Pod UID **không đổi** khi chỉ refresh token.
- ServiceAccount subject vẫn giống.
- Audience của mỗi projected source không đổi theo Pod spec.
- `exp` của token mới tiến về tương lai.
- Chữ ký/token bytes có thể khác.
- Kubelet không cần restart Pod để tạo projected file mới trong điều kiện bình thường.

**Không ép token rotation bằng cách xóa file trong container**, vì projected volume do kubelet quản lý và mount read-only.

### 21.2. Xác nhận Pod UID trước khi quan sát

```bash
kubectl -n token-projection-lab get pod token-audience-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'

kubectl -n token-projection-lab get pod token-audience-demo \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
```

Nếu Pod được recreation trong quá trình test, token mới có thể do **Pod mới** chứ không phải rotation của same Pod. Cần phân biệt bằng UID.

### 21.3. Hash là một chỉ dấu thay đổi, không phải credential

Trong container `inventory-consumer`, BusyBox thường có `sha256sum`:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c inventory-consumer -- \
  sha256sum /var/run/identities/inventory/token
```

Output là fingerprint của file token, **không phải raw JWT**. Tuy vậy fingerprint có thể là metadata nhạy cảm giúp tương quan credential. Chỉ ghi lại trong lab private, không copy vào log/ticket công khai; bỏ qua nếu chính sách cấm mọi fingerprint.

Lặp lại sau khoảng thời gian phù hợp với TTL thực đã yêu cầu (600 giây trong ví dụ). Đừng kỳ vọng hash đổi đúng vào phút thứ 5 hoặc một timestamp cụ thể.

### 21.4. Cách tốt hơn: quan sát `exp` claim

Chạy lại lệnh chỉ decode `exp` trong phần 14:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c inventory-consumer -- \
  sh -c 'cut -d. -f2 /var/run/identities/inventory/token' \
| python3 -c '
import base64, json, sys
payload = sys.stdin.read().strip()
payload += "=" * ((4 - len(payload) % 4) % 4)
claims = json.loads(base64.urlsafe_b64decode(payload))
print("aud=", claims.get("aud"))
print("exp=", claims.get("exp"))
'
```

Nếu kubelet refresh token và Pod vẫn cùng UID, bạn có thể thấy `exp` tăng. **Đọc claims là quan sát**, không thay việc relying service verify token.

### 21.5. Kubelet rotation bị gián đoạn

Nếu sau khi TTL cũ hết hạn, requests từ app nhận `401`:

1. Kiểm Pod vẫn có same UID và kubelet/Node Ready.
2. Xác minh projected file có thay đổi/`exp` mới không.
3. Xem kubelet/TokenRequest failures theo platform diagnostics, không tự SSH đọc private token.
4. Kiểm đồng hồ node/control plane và verifier.
5. Kiểm app client có reopen file hoặc cache raw token cũ không.
6. Xem audience/issuer/chữ ký key rotation nếu token mới cũng bị từ chối.
7. Kiểm network path/certificate trust giữa Pod, API server và relying party.
8. Thiết kế retry có giới hạn và không log bearer.

Đừng mặc định restart Pod sẽ sửa mọi lỗi: nếu TokenRequest/issuer cấu hình sai, Pod mới cũng có thể không mount được credential.

### 21.6. Chú ý đặc biệt: `subPath` có thể phá cập nhật projected token

Đây là lỗi quan trọng trong thiết kế:

```yaml
volumeMounts:
  - name: api-credential
    mountPath: /app/token
    subPath: token
    readOnly: true
```

Nếu bind-mount **một file từ projected volume qua `subPath`**, app có thể **không thấy token mới** khi kubelet atomic-update projected volume. Tương tự ConfigMap/Secret file subPath mounts, subPath có hạn chế propagation của updates.

**Không dùng file subPath mount cho token cần rotation** trừ khi đã có cơ chế Pod recreation/refresh được chứng minh. Nên mount **cả projected directory** tại path riêng:

```yaml
volumeMounts:
  - name: api-credential
    mountPath: /var/run/identities/kubernetes
    readOnly: true
```

và app đọc/reopen:

```text
/var/run/identities/kubernetes/token
```

### 21.7. Cache TTL của token phải ngắn hơn `exp` thực

Nếu client library cache token, nên có policy refresh sớm với buffer cho clock skew/network retry. Không giữ token trong memory tới đúng `exp` rồi mới xin token mới nếu app có lượng request cao và cần availability.

Đối với in-Pod projected token, ưu tiên dùng Kubernetes client library đã hỗ trợ file credential refresh, hoặc viết logic reopen file/retry có kiểm soát.

---

## 22. Threat modeling: đối tượng nào có thể lấy token?

### 22.1. Các bề mặt rò rỉ điển hình

| Vị trí | Cách token có thể lộ | Kiểm soát |
| --- | --- | --- |
| Application logs | In `Authorization` headers, dump request object | Redact secrets, log allowlist fields |
| Container crash dumps | Memory chứa bearer token | Giới hạn dumps/access/retention |
| `kubectl exec` | Operator vô tình `cat token` | RBAC exec tối thiểu, audit, runbook |
| Debug sidecar | Mount token không cần thiết hoặc privileged access | Tách mounts/ServiceAccount, restricted PSS |
| Env vars | Token tạo một lần rồi lưu ENV cố định | Prefer rotating projected files |
| CI artifacts | Script in JWT hoặc upload workspace | Secret-safe pipeline, không commit |
| HTTP traffic | Truyền token qua plaintext hoặc TLS verification disabled | HTTPS đúng CA/SNI |
| Shell history/xtrace | Token xuất hiện trong command arguments | Disable xtrace, stdin/secret store |
| Application metrics | Labels chứa token/UID nhạy cảm | Không đưa bearer vào metrics |
| Node compromise | Host có thể đọc volume/process memory | Node hardening, workload isolation, incident response |
| Admission/controller logs | Debug JSON toàn bộ TokenReview requests | Redact tokens, access-control logs |
| Browser/client | SA token được gắn vào frontend JS | Không đưa workload SA token cho browser |

### 22.2. Token không nên xuất hiện trong ConfigMap

ConfigMap dành cho dữ liệu cấu hình không nhạy cảm. Đừng viết:

```yaml
kind: ConfigMap
data:
  SA_TOKEN: "<REAL_JWT>"
```

hoặc đưa token vào Helm values plain text/GitOps commit. Dù token ngắn hạn, việc phát hành liên tục token mới trong source code/manifest là thiết kế sai và có thể gây rò credential không kiểm soát.

### 22.3. Không chia sẻ ServiceAccount token giữa Pods bằng copy/paste

Nếu Pod A và Pod B cần gọi cùng external API, hãy cho chúng **nhận credential đúng audience/TTL qua workload identity mechanism** của mỗi Pod, không copy file Pod A sang Pod B.

Token A có thể bound với UID của Pod A; dùng ở Pod B có thể thất bại ở verifier có bound-object check. Và việc copy rộng làm tăng blast radius.

### 22.4. Read-only mount không chống data exfiltration

`readOnly: true` ngăn process ghi qua mount nhưng không ngăn process **đọc và gửi credential ra ngoài**. Nếu container bị compromise, token đọc được vẫn có thể bị sử dụng trong TTL.

Phòng vệ cần nhiều lớp: RBAC tối thiểu, không mount nếu không cần, NetworkPolicy egress phù hợp, node/runtime hardening, admission, logging hygiene, trusted images và app security.

### 22.5. Audience khác nhau nhưng cùng ServiceAccount vẫn chung RBAC

Hai tokens trong lab cùng subject `workload-reader`. Token inventory không được Kubernetes API chấp nhận khi audience mismatch, nhưng nếu một relying party khác chấp nhận đúng token, authorization tại service đó vẫn cần thiết.

Đừng coi một audience riêng là “một ServiceAccount tách quyền”. Muốn tách Kubernetes RBAC identities, thường cần **ServiceAccounts riêng và Pods riêng**.

---

## 23. Troubleshooting: 401, 403, TokenRequest, mount và rotate

### 23.1. Ma trận lỗi

| Triệu chứng | Lớp cần kiểm tra | Gợi ý |
| --- | --- | --- |
| Pod `FailedMount` projected token | Kubelet/TokenRequest API | ServiceAccount tồn tại? API issuer healthy? Events? |
| Pod không có file token mong muốn | Volume declaration/mount | `volumes[].name`, `volumeMounts[].name`, `path`, automount? |
| `automountServiceAccountToken: false` nhưng token vẫn có | Explicit projection/admission | Kiểm Pod spec live và injected volume mounts |
| `Permission denied` khi đọc file | UID/GID/FSGroup/mode | `id`, `ls -l`, `defaultMode`, kubelet volume permissions |
| `Read-only file system` khi app ghi token | Projected volume | Expected: token do kubelet quản lý, không app-write |
| Token file có nhưng gọi API 401 | AuthN | Issuer, audience, expired, signature, binding |
| Token file có, API trả 403 | AuthZ | Role/RoleBinding/ClusterRoleBinding/authorizer |
| Token expired sau 1 giờ dù file đã đổi | App caching | Reopen projected file; không cache old token |
| Token không đổi sau TTL | Kubelet/controller | TokenRequest refresh, node/API health, subPath |
| Audience không đúng bên nhận | Token issuance/config | `audience` trong projection, TokenReview expected aud |
| Token dành API gọi inventory vẫn được chấp nhận | Verifier bug/policy | Inventory API có kiểm audience không? |
| `kubectl create token` bị Forbidden | RBAC người yêu cầu | Permission create serviceaccounts/token |
| `kubectl create token` duration khác yêu cầu | API server config | Actual `exp`/expirationTimestamp |
| ServiceAccount bị xóa nhưng offline verifier vẫn nhận JWT | Revocation gap | TokenReview hoặc bound-object check |
| Pod bị xóa, token cũ vẫn pass ở external service | Offline signature-only validation | Không tự kiểm liveness; review security architecture |
| JWT decode hợp lệ nhưng TokenReview false | Trust/validity | Signature/issuer/audience/time/bound object |
| TokenReview API 403 | Reviewer RBAC | Trusted verifier có quyền create tokenreviews không? |
| TokenReview timeout | Control plane/network | Retry/cache/fail-closed, không bỏ verify |
| Curl báo certificate verify failed | TLS trust | CA bundle/endpoint/hostname/time |
| `kubectl auth can-i --as` Forbidden | Impersonation RBAC | Người thử thiếu permission impersonate |
| HPA/Job/Pod chạy với `default` SA | Misconfiguration | `serviceAccountName`, admission, workload ownership |
| Service vẫn 401 sau Secret rotation | Wrong credential source | Legacy Secret vs projected token, app reload |
| `subPath` token không update | Volume semantics | Mount whole projected directory |
| Token mới có iss khác | Issuer rollout | Config/JWKS/key rotation/managed platform |
| `aud` là mảng, verifier mong string | JWT library/parser bug | Dùng JWT audience validation chuẩn |
| Time lệch vài phút | Clock synchronization | NTP/node/API/verifier clocks |

### 23.2. Chẩn đoán Pod trước khi chẩn đoán token

```bash
kubectl config current-context

kubectl -n token-projection-lab get serviceaccount workload-reader

kubectl -n token-projection-lab get pod token-audience-demo \
  -o wide

kubectl -n token-projection-lab describe pod token-audience-demo

kubectl -n token-projection-lab get events \
  --sort-by=.lastTimestamp
```

Nếu Pod chưa Running/Ready, có thể lỗi image pull, admission, scheduling hoặc projected volume setup. Đọc Pod `status`/Events rồi phân lớp; **không kết luận token invalid nếu container chưa được tạo**.

### 23.3. Kiểm live spec, không chỉ source YAML

```bash
kubectl -n token-projection-lab get pod token-audience-demo \
  -o yaml

kubectl -n token-projection-lab get serviceaccount workload-reader \
  -o yaml
```

Tìm:

- `serviceAccountName` đúng.
- `automountServiceAccountToken` ở Pod và ServiceAccount.
- `spec.volumes[].projected.sources[].serviceAccountToken`.
- Audience/path/expirationSeconds.
- Container-specific volumeMounts.
- Mutating webhook/injection có thay volume hoặc ServiceAccount không.
- Pod UID và Node name.

Không dùng `kubectl get secret -A -o yaml` để “tìm token” khi đang làm projected token; việc đó vừa không phù hợp cơ chế vừa có thể làm lộ nhiều Secrets.

### 23.4. Kiểm 401/403 từ client thật một cách kín đáo

Nếu một internal API hoặc kube-apiserver trả HTTP code:

```text
401:
  token invalid/expired/wrong aud/issuer/binding...
403:
  token có thể đã hợp lệ nhưng action không được ủy quyền...
```

Một `401` cũng có thể do client không hề gửi Authorization header, proxy loại header hoặc TLS/HTTP routing configuration sai; không chỉ tập trung vào JWT claims.

Một `403` cũng có thể do app-level authorization hoặc API gateway, không nhất thiết do Kubernetes RBAC. Ghi endpoint/service nào trả HTTP code rồi điều tra đúng lớp.

### 23.5. Debug khi không có quyền đọc TokenReview logs

Application team có thể thu bằng chứng **không nhạy cảm**:

```text
Timestamp (UTC), namespace, Pod name/UID
ServiceAccount name
Relying service URL/host (không có token)
HTTP status: 401/403
Expected audience (không phải token)
Token exp/nbf metadata nếu policy cho phép
Pod/node readiness và projected path
```

Platform team kiểm kube-apiserver/authenticator/TokenReview metrics/audit; security team đánh giá issuer/jwks và key rotation. **Không gửi bearer token** để một người khác “thử hộ”.

### 23.6. Cây quyết định

```mermaid
flowchart TD
    A["Workload không xác thực được"] --> B{"Token file có và đọc được?"}
    B -->|Không| C["Pod volumeMounts, ServiceAccount, kubelet, TokenRequest, file permissions"]
    B -->|Có| D{"TLS tới relying service hợp lệ?"}
    D -->|Không| E["DNS/route/CA/hostname/SNI/server cert"]
    D -->|Có| F{"HTTP status hoặc verifier error?"}
    F -->|"401"| G["iss, signature, aud, exp/nbf, Pod/SA binding, app token cache"]
    F -->|"403"| H["RBAC hoặc app authorization / subject mapping"]
    F -->|"Timeout"| I["NetworkPolicy, gateway, TokenReview availability, retries"]
    G --> J{"File token đã rotate nhưng app vẫn dùng token cũ?"}
    J -->|Có| K["Reopen file, tránh subPath/cached FD; client library refresh"]
    J -->|Không| L["Verifier policy, issuer/JWKS, audience, object liveness"]
```

### 23.7. Đừng chữa lỗi bằng cách tăng TTL lên nhiều ngày

Nếu app dùng token cũ vì cache, tăng `expirationSeconds` từ một giờ lên hàng tuần chỉ trì hoãn lỗi và tăng thời gian credential bị đánh cắp có giá trị.

**Sửa consumer refresh behavior** và kiểm kubelet token projection trước; chọn TTL phù hợp theo security policy và workload dependencies.

---

## 24. Các tình huống thực tế có đáp án

### 24.1. Tình huống A — ServiceAccount token hết hạn sau khoảng một giờ

**Hiện tượng:** Pod chạy ổn 24 giờ, nhưng từ giờ thứ hai requests tới Kubernetes API bắt đầu `401`; restart Pod thì tạm hết lỗi.

**Giả thuyết:** App đọc token file một lần lúc startup và cache chuỗi cũ, trong khi kubelet đã refresh projected file.

**Bằng chứng cần:** File token `exp` hiện tại, claim exp của credential ứng dụng thực dùng (không log raw token), Pod UID, client library behavior.

**Sửa:** Reopen/read file khi refresh, sử dụng client library hỗ trợ rotation và retry có giới hạn. Không chọn legacy token vô thời hạn chỉ để tránh sửa code.

### 24.2. Tình huống B — Cùng ServiceAccount, token inventory không gọi Kubernetes API được

**Hiện tượng:** Token `aud=inventory-api.internal.example` trình vào kube-apiserver trả `401`.

**Giải thích:** Audience không dành cho Kubernetes API server theo cấu hình thông thường. Đây thường là đúng behavior.

**Sửa:** Dùng token projected không khai báo external audience cho Kubernetes API (hoặc audience đúng API server config), **không thêm inventory audience vào API allowed audiences chỉ để request pass**.

### 24.3. Tình huống C — Token API hợp lệ nhưng GET Secrets bị 403

**Hiện tượng:** TokenReview/authentication pass, Kubernetes API từ chối `get secrets`.

**Giải thích:** RBAC không cấp permission; audience và TTL không cấp quyền.

**Sửa:** Xem nhu cầu nghiệp vụ. Nếu workload thực sự cần một Secret cụ thể, cấp Role/RoleBinding hẹp và cân nhắc mount Secret được Kubernetes quản lý thay vì trao quyền list Secrets. Không cấp cluster-admin.

### 24.4. Tình huống D — Xóa Pod nhưng external service vẫn chấp nhận token

**Hiện tượng:** Token Pod-bound còn hạn 20 phút và external service xác minh JWT offline, không kiểm bound object.

**Giải thích:** JWT signature/exp check không tự chứng minh Pod còn tồn tại.

**Sửa:** Nếu yêu cầu revoke theo Pod deletion, dùng TokenReview hoặc bổ sung bound-object liveness validation/caching policy, và rút ngắn TTL phù hợp. Không tuyên bố revocation tức thì nếu verifier không hỗ trợ.

### 24.5. Tình huống E — Tắt automount nhưng token vẫn hiện diện

**Hiện tượng:** Pod có `automountServiceAccountToken: false`, nhưng vẫn thấy token ở `/var/run/identities/kubernetes/token`.

**Giải thích:** Pod **explicitly** khai báo projected serviceAccountToken volume. `automount:false` chỉ chặn automatic default mount.

**Sửa:** Nếu không cần token, xóa **explicit projection và volumeMounts**; nếu cần token explicit, behavior là bình thường.

### 24.6. Tình huống F — Rotation không đổi file ứng dụng đọc

**Hiện tượng:** Kubelet projected directory đã được cập nhật, nhưng app mount một file token bằng `subPath` và vẫn thấy token cũ.

**Giải thích:** SubPath file mounts không tự nhận atomic projection updates.

**Sửa:** Mount toàn projected directory, mở lại file theo path mới, kiểm token exp sau rotation.

### 24.7. Tình huống G — TokenReview luôn từ chối external audience token

**Hiện tượng:** Inventory API gửi TokenReview không có `spec.audiences`; Kubernetes API mặc định kiểm API audience.

**Giải thích:** Relying service chưa yêu cầu xác minh đúng audience riêng.

**Sửa:** Gửi `spec.audiences` chứa audience của inventory API theo trust contract, và verify `status.authenticated`/`status.audiences`. Review reviewer RBAC và issuer compatibility.

### 24.8. Tình huống H — Offline verifier chấp nhận JWT do client tự tạo

**Hiện tượng:** Service chỉ Base64URL decode, so `sub` với namespace allowlist rồi cho truy cập.

**Giải thích:** Không xác minh signature/issuer/exp/audience; dễ giả mạo.

**Sửa:** Chuyển sang TokenReview hoặc JWT verifier chính thức với trusted JWKS, pinned issuer, strict algorithms, audience và authorization. Audit logs/credentials nếu đã có abuse.

### 24.9. Tình huống I — Pod mới mount token nhưng API call báo TLS error

**Hiện tượng:** Token file đã có, `curl` gặp `SSL certificate problem`.

**Giải thích:** Token authentication chưa được thực hiện; client không tin CA/server certificate hoặc hostname sai.

**Sửa:** Cấp đúng trusted CA bundle, dùng hostname/SNI phù hợp. Không dùng `curl -k`, không thay audience để sửa TLS error.

### 24.10. Tình huống J — Kubelet không lấy được token mới khi control plane lỗi

**Hiện tượng:** Pod chạy nhưng TokenRequest API gián đoạn nhiều phút; token cũ hết hạn.

**Giải thích:** Kubelet refresh phụ thuộc API server/issuer, còn app requests có thể gặp 401.

**Sửa:** Platform khôi phục control-plane availability; app dùng retry/backoff, nhận token file mới khi sẵn sàng. Không disable token expiration validation.

### 24.11. Tình huống K — Một token được dùng cho năm dịch vụ nội bộ

**Hiện tượng:** Team phát token với `aud` rất rộng/nhiều audiences cho tất cả APIs để “tiện dùng”.

**Rủi ro:** Token bị lộ ở một dịch vụ có thể được replay ở những dịch vụ khác chấp nhận cùng token.

**Sửa:** Dùng audience riêng theo relying party, thời hạn phù hợp, mounts theo container, authorization per-service và service identity boundaries.

### 24.12. Tình huống L — Một sidecar không cần token nhưng mặc định được mount

**Hiện tượng:** Pod có ServiceAccount token mặc định trong app và sidecar; sidecar xử lý data từ nguồn không tin cậy.

**Rủi ro:** Mở thêm process có quyền đọc credential.

**Sửa:** Tắt automount, explicit project token vào đúng container cần, hoặc tách Pod/ServiceAccount nếu trust boundaries khác nhau. Đảm bảo mesh/platform agents vẫn nhận các credentials thực sự cần.

---

## 25. Thiết kế ứng dụng tiêu thụ token an toàn

### 25.1. Luồng client đề xuất

```text
Application starts
  ↓
Read configured token path (not environment variable)
  ↓
Build HTTPS client with trusted CA/server identity
  ↓
Before expiry / when safe refresh needed:
    reopen token file path
    update Authorization provider in memory
  ↓
On 401:
    read token again once with limited retry/backoff
    if still 401 → stop/escalate, do not loop infinitely
  ↓
On 403:
    investigate authorization, do not generate more tokens
```

Không thực hiện vô hạn requests khi auth service đang lỗi, vì nó có thể tăng tải control plane và làm sự cố lan rộng.

### 25.2. Pseudocode có chủ đích không phụ thuộc SDK

```text
function callApiWithProjectedToken(request):
    token = readTokenFileFreshly(CONFIGURED_TOKEN_PATH)
    response = httpsRequest(
        expectedHost = CONFIGURED_HOST,
        trustedRoots = CONFIGURED_CA,
        headers = {"Authorization": "Bearer " + token},
        request = request,
        timeout = boundedTimeout
    )
    if response.status == 401:
        token = readTokenFileFreshly(CONFIGURED_TOKEN_PATH)
        response = retryOnceWithBackoff(request, token)
    return response
```

Trong production, dùng client library được bảo trì thay vì tự viết HTTP/JWT low-level. Pseudocode chỉ nhấn mạnh **refresh an toàn**, TLS và retry giới hạn.

### 25.3. Không log Authorization header

Khi debug HTTP 401:

```text
Nên log:
  request destination identifier
  status=401
  token source path identifier
  expected audience
  timestamp
  safe correlation ID

Không log:
  Authorization: Bearer eyJ...
  raw JWT signature / full token
  private signing key
```

Phân tích claim `exp` có thể hữu ích ở môi trường kiểm soát, nhưng vẫn phải xét policy bảo mật metadata.

### 25.4. API client SDK có thể quản lý rotation

Các Kubernetes client libraries/credential plugins có thể đã hỗ trợ token source từ file và automatic refresh. Kiểm đúng phiên bản SDK và cách nó cache tokens.

Một số SDK dùng in-cluster configuration với default token path. Nếu Pod tắt automatic mount và token ở path riêng, bạn cần cấu hình client **token path và CA bundle path** rõ ràng, không mong SDK tự tìm custom mount.

### 25.5. Kiểm tra audience ở bên nhận

Dịch vụ inventory phải dùng verifier đúng contract:

```text
Trusted issuers: [issuer được phê duyệt]
Accepted audience: inventory-api.internal.example
Allowed subjects: [ServiceAccount identities được phép]
Allowed actions: [business-level permissions]
```

Không lấy một header `X-Kubernetes-ServiceAccount` do client tự gửi làm chứng cứ xác thực; header đó có thể bị giả mạo nếu không được trusted proxy xác minh/gắn lại theo một contract rõ.

### 25.6. Credential expiry không nên làm toàn bộ Pod unready sai mục đích

Nếu workload không thể phục vụ traffic khi credential invalid, readiness có thể phản ánh sự phụ thuộc. Nhưng readiness probe không nên gọi TokenReview/STS trên mỗi kỳ quá dày khiến outage control plane làm hàng loạt Pods rời Service cùng lúc, tạo cascading failure.

Đánh giá SLO, fallback/retries và circuit breakers phù hợp. Với workloads chỉ thỉnh thoảng cần Kubernetes API, mất token tạm thời có thể là degraded feature chứ không nhất thiết tắt toàn bộ HTTP health.

---

## 26. Incident response: token bị nghi lộ hoặc signing key có vấn đề

### 26.1. Khi nghi raw bearer token bị lộ

1. Kích hoạt quy trình security incident và xác định token thuộc ServiceAccount, namespace, audience nào.
2. Không copy raw token vào ticket/chat để “phân tích”; dùng metadata redacted/secure channel.
3. Xác định TokenRequest/Pod-bound hay legacy Secret token.
4. Xem TTL thực, thời điểm phát và các relying parties chấp nhận token.
5. Thu hẹp quyền RBAC của ServiceAccount nếu cần theo incident playbook.
6. Với Pod-bound token, cân nhắc recreate/delete bound Pod hoặc ServiceAccount theo impact/availability policy, hiểu offline verifiers có thể tiếp tục chấp nhận đến `exp`.
7. Với legacy Secret token, làm theo quy trình invalidation/rotation riêng, kiểm applications đang phụ thuộc.
8. Audit các hoạt động API và bên nhận token nếu có logs, theo access controls.
9. Thay token/relying service credentials và khôi phục workload bằng release kiểm soát.
10. Sửa root cause: logging, token mounts, RBAC, process compromise, CI artifacts hoặc transport security.

**Không chỉ xóa một Secret bất kỳ** rồi tuyên bố đã thu hồi mọi ServiceAccount tokens. Revocation phụ thuộc loại token và validation path.

### 26.2. Nếu ServiceAccount signing key bị nghi lộ

Đây là sự cố ở **cấp control plane trust**, nghiêm trọng hơn lộ một Pod token:

- Security/platform team dẫn dắt signing key rotation.
- Kiểm issuer/JWKS exposure và các cached keys ở external verifiers.
- Có thể cần chấp nhận nhiều keys tạm thời trong giai đoạn chuyển đổi theo policy.
- Relying services phải cập nhật JWKS/trust đúng hạn.
- Xác minh token mới hoạt động và tokens có nguy cơ bị từ chối/thu hồi theo kế hoạch.
- Không tự restart kube-apiserver hoặc xóa issuer signing keys trên production mà không có runbook.

### 26.3. Vì sao chỉ giảm TTL không đủ

Nếu attacker có token hợp lệ trong 10 phút với RBAC `get secrets`, họ vẫn có thể đọc Secrets trong khoảng đó. TTL giảm blast window, nhưng cần **least privilege, prevent exfiltration, audit, detection và identity revocation mechanisms** cùng nhau.

### 26.4. Quản lý token trong backups và snapshots

Projected token không nên được lưu như một Secret object dài hạn, nhưng tokens có thể xuất hiện trong:

- Pod memory dumps.
- Logs, diagnostic bundles.
- Manual `kubectl cp` artifacts.
- Container checkpoint/snapshots nếu được bật.
- Tệp app tự ghi token vào disk.
- CI/test reports.

Tài liệu incident cần xác định và xử lý các bản sao đó theo data retention và secure disposal policy; không nghĩ `kubectl delete pod` sẽ xóa mọi bản sao token đã bị đưa ra ngoài.

---

## 27. Phân chia trách nhiệm khi vận hành token

| Hoạt động | Application team | Platform/Kubernetes | Security/Identity team |
| --- | --- | --- | --- |
| Xác định workload cần gọi API gì | **Chủ sở hữu nghiệp vụ** | Tư vấn Kubernetes API | Review risk |
| ServiceAccount naming/selection | **Chủ sở hữu workload** | Namespace/admission standards | Identity policy |
| RBAC least privilege | Đề xuất verbs/resources | Quản trị Role/RoleBinding | Audit/approval |
| TokenRequest/API audience config | Tương thích client | **Control plane owner** | Trust architecture |
| Projected volume/TTL/audience | Đặt trong Pod spec | Kiểm cluster support | Security review |
| Kubelet token rotation health | Kiểm app 401/reload | **Node/kubelet owner** | Incident escalation |
| External TokenReview verifier | Tích hợp app | Cấp policy/reviewer API access | **Trust validation review** |
| Issuer/JWKS publication | Consume via SDK | **Cấu hình issuer** | Key/certificate policy |
| Service account signing key rotation | Test app impact | **Vận hành control plane** | **Incident lead/policy** |
| Token leakage prevention | **Log/config hardening** | RBAC/PodSecurity/node hardening | Security controls |
| Monitoring token-related 401/403 | **Service telemetry** | API/authenticator metrics | Fraud/abuse detection |
| Incident credential compromise | Dừng nguồn rò | Revocation/workload operations | **Incident response** |

Bảng là mẫu để xây trách nhiệm cụ thể, không khẳng định cơ cấu một tổ chức. Một đội có thể kiêm nhiều vai trò, nhưng nhất thiết phải có **owner của JWT issuer/TokenRequest** và **owner của ứng dụng xử lý rotation/authorization**.

### 27.1. Handoff trước khi đưa service vào production

Ghi tài liệu tối thiểu:

- ServiceAccount name/namespace và owner.
- Audience(s) dự kiến và relying parties tương ứng.
- TTL/request expiration policy và refresh behavior.
- Pod-bound vs manually requested tokens.
- Token mount paths, default automount setting và containers được mount.
- CA/issuer/JWKS/TokenReview trust path.
- RBAC permissions (Kubernetes và app-level).
- Error handling cho 401, 403, TokenReview timeout.
- Metrics/alerts khi token rotation/validation lỗi.
- Runbook disable/rotate/incident.
- Dependency với managed workload identity providers nếu có.

### 27.2. Không chia sẻ ServiceAccount toàn namespace nếu không cần

Mỗi workload có nhu cầu API khác nhau nên có danh tính và RBAC khác nhau. Một ServiceAccount dùng cho tất cả Pods trong namespace gây khó audit và tăng phạm vi ảnh hưởng của token lộ.

### 27.3. CI/CD không nên phát token vô thời hạn cho automation

Với automation, cân nhắc OIDC/credential exchange hoặc TokenRequest ngắn hạn phù hợp, tránh lưu static ServiceAccount token lâu dài trong secret store nếu có lựa chọn an toàn hơn.

Tuy nhiên, một CI worker chạy ngoài cluster có trust/configuration khác Pod kubelet-managed projection. Nó cần **tự refresh** token theo protocol được phê duyệt, không thể trông chờ kubelet refresh file trên máy CI.

---

## 28. Câu hỏi tự đánh giá và đáp án

**1. ServiceAccount là gì?**  
Một API resource cung cấp danh tính cho workload trong Kubernetes, thường theo namespace.

**2. Token hợp lệ đồng nghĩa có quyền đọc Secrets không?**  
Không. Authentication và RBAC authorization là hai bước khác nhau.

**3. Danh tính ServiceAccount có dạng nào?**  
Thường `system:serviceaccount:<namespace>:<serviceaccount-name>`.

**4. JWT có được mã hóa chỉ vì dùng Base64URL không?**  
Không. JWT payload có thể decode, chữ ký không tự làm nội dung bí mật.

**5. Những claims nào dùng để kiểm thời hạn?**  
`exp`, `nbf`, `iat` (khi có) cùng clock skew và policy.

**6. `aud` để làm gì?**  
Xác định relying party/audience dự kiến chấp nhận token.

**7. `audience` có cấp quyền Kubernetes `get pods` không?**  
Không. Quyền phải được authorizer/RBAC cấp riêng.

**8. Token dành cho inventory API có tự hợp lệ với kube-apiserver không?**  
Không, trừ khi cấu hình audience của API server có chấp nhận giá trị tương ứng; không nên mặc định.

**9. Token có hai audiences có TTL riêng từng audience không?**  
Không. JWT có một tập claims thời gian chung.

**10. Vì sao dùng token per audience thường tốt hơn một token đa audience?**  
Giảm phạm vi relying parties chấp nhận từng credential, dễ phân phối và quản lý TTL riêng.

**11. Legacy Secret-based SA token khác projected token hiện đại thế nào?**  
Legacy thường dài hạn, token projected có thời hạn/binding và kubelet-managed refresh.

**12. `kubectl create token` có tạo Secret vĩnh viễn không?**  
Không theo cơ chế TokenRequest; nó yêu cầu một token có thời hạn, không phải tự tạo Secret dài hạn.

**13. `expirationSeconds: 3600` nghĩa là token chắc chắn có TTL đúng 3600 giây?**  
Không. API server có thể trả thời hạn thực khác theo cấu hình/version.

**14. `automountServiceAccountToken: false` nhưng Pod khai báo `serviceAccountToken` projected volume thì sao?**  
Explicit token projection vẫn được mount theo manifest, nếu platform hỗ trợ.

**15. Làm sao tắt hoàn toàn token không cần thiết?**  
Tắt automatic mount và không khai báo explicit projected token volumes.

**16. `readOnly: true` có ngăn container đọc token rồi gửi đi không?**  
Không. Nó ngăn ghi qua mount, không ngăn đọc/exfiltration.

**17. Nếu app cache token từ lúc startup, kubelet refresh file có tự sửa memory cache không?**  
Không. App cần reopen/refresh credential.

**18. Vì sao không dùng `subPath` file mount cho token cần rotation?**  
SubPath file mount có thể không nhận projected volume updates.

**19. Token Pod-bound có liên quan gì tới Pod UID?**  
Token có thể ràng buộc với UID của Pod, Pod mới cùng tên không thừa kế token cũ.

**20. Xóa Pod có làm mọi external offline verifier từ chối JWT tức thì không?**  
Không. Offline signature/exp check không tự xác minh bound object còn tồn tại.

**21. TokenReview khác decode JWT thế nào?**  
TokenReview dùng Kubernetes authenticator xác minh token; decode chỉ xem payload không kiểm chữ ký.

**22. Relying service nên gửi trường nào trong TokenReview để kiểm đúng audience?**  
`spec.audiences` chứa expected audience của chính service.

**23. `status.authenticated=true` đã đủ cấp quyền admin của ứng dụng chưa?**  
Không. Service phải authorization theo subject/action/resource.

**24. JWT offline verifier tối thiểu phải kiểm những gì?**  
Trusted issuer, signature/key/algorithm, audience, expiration/not-before, subject và policy liên quan.

**25. Offline JWT verification khác TokenReview về bound-object liveness?**  
Offline không tự kiểm Pod/SA còn tồn tại; TokenReview có thể thực hiện kiểm tra theo server.

**26. `401 Unauthorized` thường gợi ý vấn đề gì?**  
Token/issuer/audience/time/credential transport hoặc cơ chế authentication của endpoint.

**27. `403 Forbidden` thường gợi ý vấn đề gì?**  
Không được ủy quyền ở RBAC hoặc app authorization, sau khi xác định endpoint/lớp trả mã.

**28. `kubectl auth can-i --as=...` có kiểm một token thật còn hạn không?**  
Không. Nó kiểm authorization dưới impersonated identity và cần quyền impersonate của người chạy.

**29. Vì sao không dùng `curl -k` khi trình bearer token?**  
Nó bỏ TLS server verification, có thể gửi token tới endpoint giả mạo.

**30. Khi TokenRequest API outage, giải pháp có phải vô hiệu hóa `exp` validation không?**  
Không. Khôi phục control plane/refresh, retry an toàn và xử lý degraded mode.

**31. Có thể dùng một ServiceAccount riêng cho mỗi container trong cùng Pod không?**  
`spec.serviceAccountName` là ở cấp Pod; muốn Kubernetes identities tách biệt, thông thường cần tách Pods/ServiceAccounts.

**32. Vì sao không ghi raw token ra logs dù token chỉ có TTL 10 phút?**  
Vì trong 10 phút đó token vẫn có thể bị replay bởi người có access logs nếu relying party chấp nhận.

**33. Khi cloud STS trả credential mới, nó có đồng nghĩa Kubernetes RBAC cũng thay đổi không?**  
Không. Cloud permissions và Kubernetes RBAC thuộc hai hệ thống authorization khác nhau.

**34. Có cần cấp quyền `get secrets` để dùng projected SA token không?**  
Không. Kubelet/TokenRequest quản lý projection; Pod không cần quyền đọc mọi Secrets để nhận token của nó.

**35. Token file hiện diện nhưng app nhận TLS error; nên kiểm gì trước?**  
CA/server certificate/hostname/network; authentication chưa chắc đã được thực hiện.

**36. Một RoleBinding rộng có thể làm TTL ngắn đủ an toàn không?**  
Không. TTL giảm thời gian lộ, nhưng RBAC rộng làm thiệt hại lớn khi token còn hợp lệ.

---

## 29. Checklist production: phát hành, projection, rotation và xác thực

### 29.1. Trước khi cho Pod sử dụng token

| Hạng mục | Kiểm tra |
| --- | --- |
| **Need** | Pod có thực sự cần Kubernetes API/external identity token không? |
| **ServiceAccount** | Có ServiceAccount riêng, đúng namespace và owner? |
| **RBAC** | Đúng verbs/resources/namespaces/resourceNames; không cấp cluster-admin? |
| **Automount** | Đã tắt default mount nếu không cần hoặc explicit mounts có chủ đích? |
| **Container scope** | Chỉ mount token vào containers cần credential? |
| **Audience** | Có đúng relying party expected audience, không overbroad? |
| **TTL** | Requested duration phù hợp security/availability; inspect actual exp khi cần? |
| **Binding** | Pod/ServiceAccount UID và revocation expectations được hiểu? |
| **Projected path** | Full directory mount, không dùng token file qua `subPath` để hot-rotate? |
| **File access** | Non-root UID/GID/mode/FSGroup đủ đọc, không mở rộng tùy tiện? |
| **TLS** | HTTPS server verification/CA/SNI/hostname đúng? |
| **Consumer** | Reopen file/refresh credential, bounded retry khi 401? |
| **TokenReview** | Relying service gửi `audiences` và kiểm `authenticated`/subject? |
| **JWKS** | Pinned issuer, trusted keys, algorithm, rotation, bound-object gap? |
| **External authorization** | Service riêng có subject-to-permission policy? |
| **Observability** | 401/403/token refresh/TokenReview errors được giám sát? |
| **Privacy** | Không raw token trong logs, Git, CI artifacts hoặc crash dumps? |
| **Incident** | Có runbook leak/revoke/replace và ownership rõ? |

### 29.2. Sau khi apply Pod

```text
1. Pod Ready và ServiceAccountName đúng
2. Explicit projected volume/volumeMount đúng target container
3. Test file tồn tại và có quyền đọc, không in raw token
4. Inspect iss/sub/aud/exp trong lab, không coi decode là verification
5. Thử API HTTPS đúng CA/host, phân biệt 401 với 403
6. Thử RoleBinding hẹp nếu workload thật sự cần operation đó
7. Đảm bảo app refresh token và không dùng subPath file
8. Quan sát Pod UID cố định trong token rotation thử nghiệm
9. Theo dõi TokenReview/JWKS trust và error handling
10. Ghi rõ RBAC/audience/TTL/owner, dọn credentials lab
```

### 29.3. Các tín hiệu cần alert

- 401 tăng bất thường sau một khoảng thời gian gần TTL.
- 403 tăng khi RBAC/RoleBindings được thay.
- TokenReview latency/error hoặc rate limit tăng.
- Kubelet TokenRequest/volume projection errors.
- Pod mounts bị `FailedMount` do token source.
- Relying service issuer/JWKS signature validation failures.
- Clock skew/time sync errors dẫn đến token `not yet valid` hoặc expired.
- API server/service account signing key rotation có failure.
- Workload vẫn dùng legacy long-lived tokens không được quản lý.
- Bất thường đọc Secrets/API resources theo ServiceAccount audit identity.
- Token bất ngờ được dùng từ network path không phù hợp policy.
- External broker/federation rejects đúng sau namespace/SA name changes.

### 29.4. Những việc không làm khi incident

- Không bật `--insecure` hoặc bỏ JWT signature verification.
- Không bỏ kiểm `aud` để sửa nhanh 401.
- Không tăng token TTL lên nhiều ngày chỉ vì app cache sai.
- Không in bearer vào `kubectl logs`, CI, ticket hoặc chat.
- Không cấp `cluster-admin` để bỏ 403.
- Không xóa CNI/issuer/ServiceAccount hàng loạt mà không biết phạm vi.
- Không coi xóa Pod là thu hồi tức thì với mọi offline relying party.
- Không dùng legacy Secret token làm fallback không qua security review.

---

## 30. Cleanup lab, kết luận và tài liệu tham khảo

### 30.1. Xác minh đúng namespace và resource ownership

```bash
kubectl config current-context

kubectl -n token-projection-lab get pod token-audience-demo

kubectl -n token-projection-lab get serviceaccount workload-reader

kubectl -n token-projection-lab get roles,rolebindings

kubectl -n token-projection-lab get configmaps
```

Nếu đã xóa Pod ở lab phần 15 nhưng chưa apply lại, `NotFound` có thể là kết quả bình thường. Đừng xóa tài nguyên khác chỉ để khớp ví dụ.

### 30.2. Xóa các đối tượng của bài, theo thứ tự an toàn

Nếu đã tạo optional RoleBinding/Role:

```bash
kubectl -n token-projection-lab delete rolebinding \
  token-lab-read-one-pod --ignore-not-found

kubectl -n token-projection-lab delete role \
  token-lab-read-one-pod --ignore-not-found
```

Xóa Pod và ServiceAccount lab:

```bash
kubectl -n token-projection-lab delete pod token-audience-demo \
  --ignore-not-found

kubectl -n token-projection-lab delete serviceaccount workload-reader \
  --ignore-not-found
```

Chỉ khi namespace `token-projection-lab` **hoàn toàn do bạn tạo và không có dữ liệu/tài nguyên của người khác**:

```bash
kubectl delete namespace token-projection-lab
```

Không xóa Namespace dùng chung. `kubectl get all` không hiển thị tất cả loại resource; có thể còn Secrets, PVCs và policy objects.

### 30.3. Cleanup không có nghĩa mọi bản sao token đã biến mất

Khi xóa Pod/ServiceAccount lab, kube-apiserver validation có thể vô hiệu bound token theo semantics, nhưng:

- Raw token đã copy vào logs/files ở bên ngoài vẫn tồn tại ở nơi đó.
- Offline verifier không kiểm Pod liveness có thể tiếp tục chấp nhận JWT trong khoảng `exp`.
- CI artifacts hoặc process memory có thể vẫn chứa credential nếu bạn đã dùng TokenRequest thủ công.
- Security incident cần xử lý riêng các bản sao bị rò, không chỉ xóa Kubernetes resources.

### 30.4. Tóm tắt một trang

| Khái niệm | Ghi nhớ |
| --- | --- |
| ServiceAccount | Danh tính workload, thường theo namespace |
| Authentication | Xác minh credential, issuer/audience/exp/binding |
| Authorization/RBAC | Quyết định subject được làm gì sau xác thực |
| TokenRequest | API phát token có thời hạn/audience/binding tùy yêu cầu |
| JWT claims | `iss`, `sub`, `aud`, `exp`, `nbf` và metadata |
| JWT decode | Đọc nội dung, **không** kiểm tính hợp lệ |
| Audience | Bên nhận được dự kiến chấp nhận token; không phải quyền API |
| `expirationSeconds` | Thời hạn yêu cầu; actual expiry do API server cấp |
| Pod-bound token | Có liên kết Pod/SA UID, server có thể kiểm object liveness |
| Projected token | File do kubelet mount/rotate, không phải legacy Secret cố định |
| `automountServiceAccountToken` | Điều khiển mount tự động, không chặn explicit projection |
| `serviceAccountToken.path` | Relative path bên trong projected volume |
| `volumeMounts.mountPath` | Đường dẫn bên trong container |
| `subPath` cho token file | Có thể không nhận updates; nên tránh |
| Token rotation | Kubelet cập nhật file; client cần reopen/refresh |
| TokenReview | Kubernetes xác minh token và audience theo API review |
| Offline JWKS | Kiểm crypto/claims, **không tự** kiểm Pod binding liveness |
| `401` | Tập trung authn/token/CA/issuer/audience/time |
| `403` | Tập trung authorizer/RBAC/business permissions |
| Least privilege | Chỉ mount nơi cần; quyền tài nguyên tối thiểu |
| Incident | TTL/aud/Pod binding là nhiều lớp, không thay revoke/risk response |

### 30.5. Quy trình tư duy khi thiết kế ServiceAccount tokens

```text
1. Workload có thật sự cần credential?
   ├── Không → automount=false, không explicit token projection
   └── Có → tạo ServiceAccount riêng và RBAC phù hợp

2. Credential được gửi cho ai?
   ├── Kubernetes API → API server audience, trusted CA, RBAC
   └── External relying party → audience riêng, TokenReview/JWKS và app authz

3. Token được cấp thế nào?
   ├── Pod workload → projected serviceAccountToken, kubelet rotation
   └── Outside Pod/CLI → TokenRequest ngắn hạn, client tự refresh

4. Token sống bao lâu và có binding không?
   → expiration, Pod/SA UID, verifier liveness policy

5. Ứng dụng có dùng token mới khi file update không?
   → full projected directory mount, reopen file, không dùng subPath

6. Có bảo vệ kênh và secrets không?
   → HTTPS, CA, no token logs, container scope, RBAC, audit

7. Vận hành đo điều gì?
   → 401/403, TokenReview errors, issuer/JWKS, kubelet rotation,
     compromised credential response
```

### 30.6. Kết luận

**Token có thời hạn** giảm khoảng thời gian một bearer credential bị lộ còn hữu dụng. **Projected ServiceAccount token** cho phép kubelet cấp và làm mới token thành file theo vòng đời Pod mà không cần application tự lưu Secret token dài hạn. **Audience** khiến một credential được định hướng tới relying party cụ thể: token dành cho Kubernetes API không nên mặc nhiên được inventory service chấp nhận, và token dành cho inventory không tự trở thành Kubernetes API credential.

Ba thuộc tính đó chỉ là **authentication controls**. Workload vẫn cần **RBAC tối thiểu**, HTTPS đúng certificate, app-level authorization và logging an toàn. Khi token bị refresh, ứng dụng phải **đọc lại file**, tránh file `subPath` mount hoặc giữ credential cũ trong memory quá lâu. Nếu relying service kiểm JWT offline, phải hiểu rằng chữ ký/`exp` hợp lệ **không tự chứng minh Pod được ràng buộc còn tồn tại**; dùng TokenReview/bound-object validation khi security policy yêu cầu thu hồi theo đối tượng.

Tiêu chí cuối cùng không phải “Pod có tệp token”, mà là: **đúng ServiceAccount, đúng audience, đúng thời hạn/binding, đúng bên nhận xác minh, đúng quyền hành động và token được xoay vòng an toàn mà không làm lộ credential**.

### Tài liệu tham khảo

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Danh tính workload và cơ chế ServiceAccount.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — `serviceAccountName`, automount, TokenRequest và projected tokens.
- [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/) — `serviceAccountToken`, `audience`, `expirationSeconds`, `path`, rotation và volume sources.
- [Kubernetes — ServiceAccount Token Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#serviceaccount-token-secrets) — Legacy token Secrets và rủi ro.
- [Kubernetes — ServiceAccount Administration](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/) — Token lifecycle, controller, TokenRequest và security practices.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — ServiceAccount JWT, issuer/audiences và authentication pipeline.
- [Kubernetes API — TokenRequest](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-request-v1/) — Schema `TokenRequest.spec`, audiences/binding/expiration.
- [Kubernetes API — TokenReview](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-review-v1/) — TokenReview request, result và audience semantics.
- [Kubernetes — ServiceAccount Issuer Discovery](https://kubernetes.io/docs/reference/access-authn-authz/service-account-issuer-discovery/) — OIDC discovery và JWKS.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role, RoleBinding và least privilege.
- [kubectl create token](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_token/) — CLI TokenRequest, flags duration/audience/binding.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Pod/container filesystem permissions và FSGroup.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Bí mật ứng dụng và hướng dẫn tránh rò credentials.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit logging và access control.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519) — Các claims JWT (`iss`, `sub`, `aud`, `exp`, `nbf`).
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725) — Validation an toàn của JWT, algorithm/key/issuer/audience.
