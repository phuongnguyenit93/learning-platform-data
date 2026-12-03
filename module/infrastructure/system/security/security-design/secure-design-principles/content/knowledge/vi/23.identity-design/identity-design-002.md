# Phân biệt principal và credential

> **Chương:** Identity design  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Định hướng:** Thiết kế danh tính và quá trình xác thực sao cho **principal (chủ thể bảo mật được nhận diện)** không bị nhầm với **credential (bằng chứng dùng để chứng minh hoặc sử dụng một danh tính/quyền trong phạm vi nhất định)**. Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## 1. Tình huống: xoay khóa API nhưng lại thay đổi chủ thể và quyền

Một nền tảng SaaS cho phép khách hàng dùng API để xuất báo cáo. Mỗi đối tác được cấp một API key; hệ thống lưu:

```text
api_key:  "sk-demo-..."
tenant:   tenant-A
role:     export-admin
```

Trong phiên bản đầu, nhiều nơi coi chính **chuỗi API key** là định danh của bên gọi: audit ghi `actor=sk-demo-...`, database dùng khóa làm tên owner, còn các ACL gắn trực tiếp với chuỗi khóa. Khi cần thay key do nghi bị lộ, nhóm phải sửa owner, ACL, job và dữ liệu audit; một số quyền vô tình bị sao chép sang key mới, một số tài nguyên trở nên không còn chủ sở hữu.

Nhầm lẫn cốt lõi là **không tách principal khỏi credential**:

- **Principal:** một chủ thể trong miền bảo mật, chẳng hạn `tenant-A/report-integration`, có danh tính bền vững và được chính sách cấp quyền theo công việc.
- **Credential:** API key hiện được cấp cho integration đó, có thể được xác minh, xoay, hết hạn hoặc thu hồi mà không cần đổi chủ thể và quyền sở hữu tài nguyên.
- **Authorization:** quyết định integration này có được thực hiện `report.export` trên báo cáo cụ thể trong ngữ cảnh hiện hành hay không.

API key không vô giá trị về quyền: một **bearer key** có thể là bằng chứng dùng để truy cập một phạm vi đã cấp, và ai chiếm được key có thể sử dụng nó theo chính sách. Nhưng chuỗi secret **không nên tự trở thành danh tính duy nhất và quyền toàn cục**, cũng không được ghi nguyên văn trong audit.

**Câu hỏi nền tảng:** Nếu phải thay toàn bộ credential của một người dùng hoặc workload hôm nay, hệ thống có giữ được đúng principal, quyền, ownership và audit mà không cần cấp lại ngẫu nhiên các đặc quyền không?

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích rõ **principal, credential, account, authenticator, authentication, authorization, role và session**.
2. Thiết kế ánh xạ `credential → principal` có nguồn xác minh, namespace, phạm vi, thời hạn và vòng đời riêng.
3. Phân biệt user principal, workload principal, service account, delegated actor và principal của đối tác trong hệ thống đa tenant.
4. Kiểm tra access token/certificate/API key theo đúng issuer, audience, proof-of-possession hoặc ngữ nghĩa giao thức tương ứng; không tin giá trị tự khai.
5. Xây dựng rotation/revocation cho credential mà không làm hỏng ownership, audit hay tự nâng quyền cho principal.
6. Ngăn principal được xác thực biến thành quyền tự động trên mọi action/resource; áp dụng least privilege, complete mediation và non-bypassability.
7. Lập mô hình đe dọa và bộ kiểm thử phủ định cho giả mạo, trộm credential, token sai audience, ánh xạ nhầm subject và hành động qua nhiều service.

## 2. Từ điển: ai là chủ thể, điều gì là bằng chứng?

| Thuật ngữ | Nghĩa trong thiết kế | Ví dụ | Không tự suy ra |
|---|---|---|---|
| **Principal** | Chủ thể được hệ thống phân biệt để gán quyền, trách nhiệm và ghi audit trong một miền bảo mật | `user-827`, `report-worker`, `partner-integration-3` | Có quyền quản trị mọi tài nguyên |
| **Credential** | Vật/bằng chứng giúp chứng minh một danh tính hoặc được phép sử dụng một capability theo giao thức | Mật khẩu, API key, private key, client certificate, access token, session secret | Principal phải mang tên bằng chuỗi credential |
| **Authenticator** | Cơ chế/vật dùng trong quá trình xác thực; cách phân loại phụ thuộc giao thức | Passkey, thiết bị giữ khóa, ứng dụng OTP | Được quyền đọc object cụ thể |
| **Authentication (AuthN)** | Quá trình kiểm tra bằng chứng rồi chấp nhận một principal/context theo mức bảo đảm | Xác minh password + yếu tố thứ hai; kiểm tra token | Authorization thành công |
| **Account** | Bản ghi/vòng đời quản lý một người dùng, workload hoặc tích hợp; không nhất thiết tương đương một principal duy nhất ở mọi hệ thống | User account trong một IdP; service account | Credential cụ thể là bất biến vĩnh viễn |
| **Subject** | Chủ thể được đánh giá trong một quyết định hoặc được nêu trong assertion; thường là principal nhưng phụ thuộc mô hình | User đang yêu cầu `document.read` | Chủ thể trong token đúng nghĩa ở mọi API |
| **Session** | Ngữ cảnh tương tác/xác thực có vòng đời và trạng thái liên quan | Web login session có expiry | Quyền còn hiệu lực mãi |
| **Role** | Nhóm trách nhiệm hoặc tập quyền được định nghĩa trong phạm vi | `tenant-editor`, `deploy-bot` | Cứ có role `admin` là toàn quyền |
| **Permission** | Quyền thực hiện một action trong phạm vi được xác định | `report.export` đối với tập báo cáo A | Được làm mọi action khác |
| **Authorization (AuthZ)** | Quyết định có cho phép hành động của subject trên resource trong context hiện tại không | `ALLOW` cho `report.read` trên R | Kênh truyền đã được mã hóa |
| **Issuer / trust domain** | Nguồn phát hành assertion và miền nơi ID có ý nghĩa | IdP của tổ chức, PKI nội bộ | Mọi issuer dùng cùng `sub` thì cùng người |
| **Delegation** | Việc một actor được phép thực hiện một phạm vi hành động thay chủ thể khác | Support theo ticket, export job có scope | Service được gọi hành động tùy ý bằng danh tính user |

### 2.1. Ví dụ một chủ thể nhiều bằng chứng

```text
Principal: service/report-exporter
  Credential A: short-lived workload token #1
  Credential B: short-lived workload token #2
  Credential C: mTLS key/certificate version mới

Policy:
  service/report-exporter được submit export job cho cell C
  không có quyền đổi IAM hoặc đọc mọi bucket
```

Thay B hoặc C **không bắt buộc đổi principal** hay mở rộng quyền. Một principal có thể sử dụng nhiều phương thức xác thực theo policy, và mỗi credential có thể có scope riêng hoặc được phát hành cho một ngữ cảnh cụ thể.

### 2.2. Một credential không đồng nghĩa danh tính bền vững

Một access token có thể sống vài phút; session secret có thể được rotate; một certificate đến hạn; API key bị thu hồi. **Principal thường có vòng đời độc lập và dài hơn**, nhưng cũng có thể bị disable, xóa hoặc thay định danh theo quy trình quản trị. “Bền vững” không nghĩa “không thể xóa” hoặc “luôn có quyền”.

Ngay cả khi token chứa trường `sub`, phải hiểu `sub` **trong namespace của issuer/tenant/trust domain và theo hợp đồng giao thức**. Không tự xem chuỗi `sub=42` của hai issuer khác nhau là một người.

## 3. Hai ánh xạ cần tách: xác thực rồi phân quyền

```mermaid
flowchart TD
    REQ["Request + credential"] --> VERIFY["AuthN: kiểm tra bằng chứng"]
    VERIFY -->|"Hợp lệ cho đúng service"| RESOLVE["Resolve principal trong trust domain"]
    VERIFY -->|"Invalid/unknown"| STOP["Không thiết lập principal có thẩm quyền"]
    RESOLVE --> CTX["VerifiedPrincipal + credential/session context"]
    CTX --> PEP["PEP: subject, action, resource, context"]
    PIP["Trusted resource/permission attributes"] --> PDP["PDP: policy hiện hành"]
    PEP --> PDP
    PDP -->|"VALID ALLOW có phạm vi"| PEP
    PDP -->|"DENY/UNKNOWN/ERROR"| STOP2["Không thực hiện protected action"]
    PEP --> EXEC["DB / storage / API side effect"]
```

Đây là sơ đồ **các vai trò logic**. Không nhất thiết triển khai các bước thành nhiều microservice. Một server đơn lẻ có thể dùng thư viện xác thực và policy local; một hệ thống phân tán có thể dùng IdP, workload identity và PDP phân phối.

Điểm thiết kế quan trọng:

1. **Input credential không được dùng như principal trước khi xác minh.**
2. **Xác minh credential không tự cho phép hành động nghiệp vụ.**
3. Principal cần được ánh xạ với nguồn và phạm vi tin cậy, không ghép user ID do caller tự gửi.
4. AuthZ đánh giá action/resource/context; quyền của principal có thể thay đổi độc lập với credential.
5. Kết quả `UNKNOWN`, `ERROR` và `DENY` không tự thành `ALLOW`.
6. Các biện pháp hạ tầng (mTLS, role DB, storage IAM) bổ sung nhưng không thay hết policy theo object.

### 3.1. Một hợp đồng xác thực rõ hơn boolean

Hàm `isTokenValid(token): boolean` không nói **token được phát bởi ai, cho ai, thể hiện principal nào và scope nào**. Một interface có ngữ nghĩa:

```text
authenticate(credential, expected_audience, trust_policy) ->
  AuthenticatedContext:
    principal_id
    principal_type
    issuer_or_trust_domain
    authentication_method
    credential_id_or_reference (không phải raw secret)
    issued_at / expires_at / relevant session state
    claims_checked_under_policy

or
  AuthenticationFailure(reason_code)
```

Kết quả này chỉ chứng minh những gì cơ chế xác thực **thật sự kiểm tra**. Nếu cần phân quyền, truyền principal và context vào policy evaluator cùng action/resource; không bỏ kiểm tra vì `isAuthenticated=true`.

## 4. Principal cần một namespace rõ ràng

Một chuỗi `admin`, `alice` hoặc `42` thường không đủ làm định danh toàn cục. Nó có thể trùng giữa tenant, realm, issuer hoặc môi trường.

### 4.1. Ví dụ nhầm `sub` giữa các issuer

```text
Token #1:
  issuer = https://idp-a.example
  subject = "42"
  audience = "document-api"

Token #2:
  issuer = https://idp-b.example
  subject = "42"
  audience = "document-api"
```

Không tự suy ra hai token cùng một principal. Nếu API chấp nhận cả hai issuer và dùng cache `authorization["42"]`, principal của bên B có thể dùng quyết định của bên A.

**Bất biến:** Một định danh principal phải được **giải trong miền tin cậy và theo nguồn phát hành có thẩm quyền**. Với một IdP duy nhất, cặp `(issuer, subject)` thường hữu ích; với multi-tenant, federation hoặc nhiều realm, cần thêm thông tin namespace/tenant theo chính sách, không tùy ý ghép chuỗi từ request.

### 4.2. Không dùng thuộc tính dễ đổi làm khóa sở hữu mặc định

| Giá trị | Có thể dùng cho | Vì sao cần thận trọng làm principal ID |
|---|---|---|
| Email | Thông báo, tìm tài khoản, login identifier trong mô hình phù hợp | Có thể đổi, có thể được cấp lại, alias/case và verified status |
| Username | Hiển thị và đăng nhập theo miền | Có thể trùng realm, đổi tên hoặc tái sử dụng |
| Số điện thoại | Một kênh xác minh/khôi phục nếu chính sách cho phép | Có thể chuyển số, đổi người sở hữu, SIM-related risks |
| API key | Xác thực một client/tích hợp có scope | Là secret phải rotate/revoke; không nên ghi làm owner |
| Certificate serial | Theo dõi chứng chỉ trong namespace CA | Chỉ có nghĩa theo issuer, thay khi reissue/rotation |
| Public key fingerprint | Nhận diện khóa/vật xác thực trong một số mô hình | Rotation làm đổi khóa; không tự là danh tính con người |
| UUID principal nội bộ | Khóa ownership, ACL và audit theo miền | Vẫn phải bảo vệ provisioning, linking, disable/delete |

### 4.3. Liên kết danh tính (*account linking*) là thao tác có quyền

Nếu user đăng nhập qua IdP A rồi muốn liên kết IdP B, không tự gộp hai principal chỉ vì có cùng email hoặc display name. Cần quy trình chứng minh quyền kiểm soát các danh tính theo policy, chống chiếm tài khoản, và audit ai đã liên kết/hủy liên kết.

Khi gộp sai principal, mọi ACL, tài sản và audit có thể bị kéo sang người khác. Đây là lỗi identity design sâu hơn chuyện “kiểm tra mật khẩu đúng”.

## 5. Credential là bằng chứng theo giao thức, không phải một loại secret duy nhất

| Credential / chứng cứ | Principal thường liên quan | Hình thức chứng minh | Rủi ro chính |
|---|---|---|---|
| Password | User account | Chứng minh biết một bí mật khi xác thực | Phishing, reuse, brute force, lộ database |
| Passkey/WebAuthn | User/account và authenticator đã đăng ký | Chữ ký/challenge gắn RP origin theo giao thức | Thiết bị/khôi phục/account linking bị quản lý sai |
| OTP hoặc yếu tố bổ sung | User/session authentication | Mã dựa thời gian/sự kiện hoặc challenge theo phương thức | Phishing, relay, yếu tố không chống phishing trong mọi mô hình |
| Session cookie/secret | Phiên đã tạo cho principal | Trình bày token/session reference | Trộm session, fixation, thiếu CSRF/rotation |
| OAuth access token (bearer) | User, client hoặc delegated actor tùy grant | Bên giữ token trình token được resource server chấp nhận | Token leak, sai audience, scope rộng |
| Proof-of-possession token | Principal/caller ràng với một khóa/kênh | Token kèm bằng chứng sở hữu key/kênh theo profile | Key compromise, kiểm tra binding sai |
| API key | Integration, workload hoặc account theo chính sách | Thường là secret bearer được tra cứu/kiểm tra | Key sống dài, quyền quá rộng, log lộ key |
| Client certificate / private key | Workload/client hoặc thiết bị | TLS handshake chứng minh giữ private key | Dùng chung key, CA phát sai danh tính, revocation |
| SSH public key + private key | User/service trong miền SSH | Ký/challenge hoặc giao thức tương ứng | Key bị sao chép, authorized_keys quá rộng |
| Signed URL / capability | Quyền tác vụ/đối tượng hẹp, có thể không đồng nhất principal | Bên giữ token dùng quyền được cấp trong scope | Link lộ, TTL dài, thiếu revocation |

**Không mọi credential hoạt động như nhau.** Một password chỉ chứng minh biết bí mật trong quy trình xác thực; một bearer access token thường đồng thời mang **authority đã cấp và giới hạn cụ thể**; một certificate có thể nhận diện workload ở tầng kênh; một signed URL có thể là capability không gắn với một user session khi được sử dụng.

Vì vậy không nên áp mô hình cứng nhắc “mọi credential chỉ để nhận diện ai, quyền chỉ lưu trong database”. Thay vào đó, xác định **bằng chứng và phạm vi quyền mà từng credential biểu thị theo giao thức**, rồi áp dụng policy tại điểm sử dụng.

## 6. Chứng minh sở hữu và tính chuyển nhượng của credential

Một khác biệt quan trọng là **bearer credential** và **proof-of-possession (PoP)**.

### 6.1. Bearer credential

Một bearer token hoặc API key thường được chấp nhận vì caller **trình đúng chuỗi bí mật/token hợp lệ**; bên nào có nó có thể sử dụng theo scope/hiệu lực. Điều này đơn giản, nhưng nếu lộ qua log, URL, email hoặc process memory, attacker có thể mạo danh theo khả năng của token.

```text
Bearer token:
  Resource server checks token and policy.
  Possession of token is enough to present it.
  Security depends on protecting token, scope, audience and lifetime.
```

Không ghi bearer token nguyên văn trong audit, trace, URL hoặc message queue. Không tạo credential quá rộng, vô hạn chỉ để tránh thiết kế vòng đời.

### 6.2. Proof-of-possession / key-bound

Một số thiết kế ràng buộc token với khóa mà caller phải chứng minh đang sở hữu, hoặc với kênh đã được xác thực. Khi đó **chỉ lấy được chuỗi token** có thể chưa đủ để sử dụng ở một endpoint có kiểm tra PoP đúng.

Tuy nhiên, nếu attacker lấy được cả private key hoặc có khả năng dùng nó trong cùng process, PoP không còn là lá chắn tuyệt đối. Cần xác minh nonce, audience, binding và phòng replay theo giao thức cụ thể. Không tự thiết kế cơ chế ký header tùy tiện thay cho chuẩn giao thức đã được đánh giá.

### 6.3. Một credential có thể đại diện cho quyền hẹp hơn principal

Principal `report-integration-A` có thể có nhiều loại tác vụ, nhưng **API key K1** chỉ được phép `reports.read`, còn K2 chỉ được phép `reports.export` trên tập báo cáo được duyệt.

AuthZ hiệu lực thường là **giao của điều kiện principal, scope credential và policy resource**, không đơn giản là “principal có role nên bỏ qua scope token”.

```text
ALLOW only when:
  credential is valid for this resource server
  AND principal is active and recognized
  AND credential/grant permits requested action
  AND principal policy permits action on this resource
  AND context and resource conditions are satisfied
```

Một access token scoped hẹp không nên bị **nâng quyền** chỉ vì account gốc có role rộng hơn.

## 7. Xác minh token đúng nghĩa: chữ ký hợp lệ chưa đủ

Hệ thống phân tán thường nhận các token dạng JSON Web Token (JWT) hoặc một opaque token có thể introspect theo giao thức. Một JWT chứa claim `sub` không tự tạo principal đáng tin nếu API chưa xác minh:

- **Issuer:** token đến từ nguồn được cho phép cho đúng ứng dụng/realm.
- **Audience:** token **được phát cho resource server đang nhận** hoặc ngữ nghĩa audience đúng với API.
- **Signature và key trust:** chữ ký, thuật toán, khóa và chính sách xác minh phù hợp; không chấp nhận thuật toán/khóa do attacker chọn.
- **Thời hạn:** `exp`, `nbf`, `iat` và chính sách clock skew/session theo profile tương ứng.
- **Loại token:** ID token, access token, refresh token hoặc assertion có mục đích khác nhau.
- **Scope/authorization context:** phạm vi, grant, trạng thái principal/credential và các điều kiện cập nhật/thu hồi.
- **Subject namespace:** `sub` phải được giải đúng theo issuer, tenant hoặc identity domain.

### 7.1. JWT minh họa: dữ liệu claim không phải lệnh cấp quyền

```json
{
  "iss": "https://idp-a.example.test",
  "sub": "user-42",
  "aud": "document-api",
  "exp": 1893456000,
  "scope": "documents.read",
  "tenant_id": "tenant-A"
}
```

Đây chỉ là **payload minh họa, không phải token đã ký hay có thể dùng thật**. Nếu nội dung được decode từ một chuỗi bất kỳ mà chưa xác minh chữ ký/issuer/audience, API không nên đưa `sub` và `tenant_id` vào security context như sự thật có thẩm quyền.

Ngay cả sau khi xác minh đúng, claim `tenant_id` chỉ có ý nghĩa theo hợp đồng của issuer; khi đọc tài liệu D, API còn phải lấy metadata D đáng tin và xét **quyền theo đúng resource**, không chỉ trùng một chuỗi tenant.

### 7.2. ID token và access token không hoán đổi

Trong OpenID Connect, **ID token** phục vụ thông tin xác thực của người dùng đối với client theo giao thức; **access token** được dùng để truy cập resource server theo cơ chế ủy quyền. Không coi “token ký đúng” là đủ để một API chấp nhận ID token dành cho client hoặc refresh token dành cho token endpoint.

Nếu token type hoặc audience không phù hợp, từ chối trước khi có protected action. Một hệ thống dùng token không phải JWT phải kiểm tra theo hợp đồng tương đương của issuer/resource server, không áp các trường JSON một cách máy móc.

### 7.3. Chọn khóa xác minh theo chính sách, không theo ý thích token

Một lỗi nghiêm trọng là nhận một giá trị khóa hoặc URL tải khóa do token không tin cậy tự khai rồi lập tức dùng nó làm trust anchor. Có thể đọc header `kid` như **gợi ý chọn khóa trong tập khóa đã được cấu hình tin cậy cho issuer**, nhưng không chấp nhận khóa mới không được kiểm soát chỉ vì header yêu cầu.

Khi IdP đổi khóa ký, cần xử lý giai đoạn overlap, cache khóa hợp lệ, thu hồi khóa nghi bị lộ và hành vi khi không có khóa phù hợp. **Lỗi lấy khóa không được biến thành bỏ kiểm tra chữ ký.**

## 8. Thiết kế `VerifiedPrincipal` và `CredentialContext` tách biệt

Một API an toàn không nên mang một chuỗi `userId` do client gửi vào nhiều lớp rồi gọi đó là principal. Cần phân biệt **danh tính đã xác minh** với **dữ liệu về credential đã sử dụng**.

```typescript
// TypeScript minh họa hợp đồng; không phải thư viện AuthN hoàn chỉnh.
type PrincipalId = Readonly<{
  trustDomain: string;
  stableId: string;
  kind: "user" | "workload" | "partner";
}>;

type VerifiedPrincipal = Readonly<{
  id: PrincipalId;
  authenticatedBy: string;
  authenticatedAt: string;
}>;

type CredentialContext = Readonly<{
  reference: string; // ID hoặc fingerprint không bí mật; không phải raw token
  credentialKind: "session" | "access-token" | "api-key" | "mtls";
  issuer?: string;
  audience?: string;
  allowedScopes: readonly string[];
  expiresAt?: string;
}>;

type AuthenticationResult =
  | {
      kind: "AUTHENTICATED";
      principal: VerifiedPrincipal;
      credential: CredentialContext;
    }
  | { kind: "REJECTED"; reasonCode: string };
```

Các kiểu `Readonly` chỉ hỗ trợ về mặt thiết kế tại compile-time. Chúng **không** ngăn mã độc cùng process ép kiểu/tạo object giả; chỉ boundary xác thực đáng tin nên tạo kết quả sau khi kiểm tra runtime. Với trust boundary mạnh hơn, dùng service/token issuer, process isolation và IAM phù hợp.

### 8.1. Mapping credential tới principal

```text
verifyCredential(rawEvidence, expectedAudience):
  verify cryptographic proof / secret / session as protocol requires
  verify issuer, audience, time and trust policy
  resolve credential record or asserted subject in trusted namespace
  require credential ACTIVE and principal ACTIVE
  establish VerifiedPrincipal + CredentialContext
  never return raw credential to downstream business code
```

Một số hệ thống xác minh token có thể không gọi database cho mọi request. Khi đó cần mô tả TTL, trạng thái revocation/disable và điều kiện nào được kiểm tra tại runtime; **không giả định ánh xạ principal sẽ cập nhật tức thời** nếu dùng token dài hạn không có introspection/invalidation.

### 8.2. Không trộn `principal` với `actor` và `delegated subject`

```text
calling_workload = "support-api"
human_actor     = "employee-17"
on_behalf_of    = "customer-42"  (chỉ khi có delegation hợp lệ)
resource_owner  = "tenant-A"
```

Bốn trường có ngữ nghĩa khác nhau. Trong audit, **actor thực** không nên bị thay bằng `customer-42` nếu người kích hoạt là nhân viên; trong policy, `support-api` mTLS không nên mặc định được làm mọi việc của `customer-42`.

## 9. Danh tính người dùng và yếu tố xác thực có vòng đời riêng

Một account có thể có nhiều authenticator: passkey trên laptop, passkey trên điện thoại, một hoặc nhiều yếu tố phục hồi, session đã đăng nhập ở các thiết bị. Nếu mất laptop, người dùng có thể thu hồi một authenticator và đăng ký cái mới **mà không đổi principal và quyền sở hữu tài liệu**.

### 9.1. Những thay đổi có thể xảy ra độc lập

| Sự kiện | Điều cần thay | Điều thường cần giữ |
|---|---|---|
| User đổi password | Password verifier, session/revocation tùy chính sách | Principal ID, ACL, ownership và audit |
| Mất thiết bị có passkey | Vô hiệu hóa authenticator bị mất, xác thực lại/khôi phục phù hợp | Account identity nếu đã chứng minh chủ sở hữu |
| User đổi email | Thuộc tính liên lạc và trạng thái verified | Principal ID, tài sản sở hữu, grants |
| User bị đình chỉ | Principal/session/credential state theo policy | Lịch sử audit, liên kết tài sản theo retention |
| User rời tenant A | Membership/grants và tài nguyên liên quan | Principal có thể vẫn ở tenant B |
| User bị xóa và tên đăng nhập được tái sử dụng | Account/principal lifecycle, quy tắc liên kết/reuse | Không cấp quyền cũ cho người mới chỉ vì trùng email |
| Admin thêm phương thức MFA | Record authenticator và assurance policy | Không tự mở role hoặc quyền tài nguyên |

### 9.2. Tránh phục hồi tài khoản làm yếu toàn bộ AuthN

Một tài khoản dùng passkey hoặc phương thức chống phishing vẫn có thể bị chiếm nếu **luồng recovery** chỉ yêu cầu một dữ kiện dễ đoán. Thiết kế phải xét nguy cơ attacker giả danh yêu cầu reset, đổi authenticator, thay email và tắt MFA.

Các thao tác thay yếu tố xác thực cần chính sách về bước xác minh bổ sung, thông báo, delay hoặc kiểm tra độc lập theo mức rủi ro. Không giả định đã có MFA cho login thì **mọi** cách thay credential đều được bảo vệ tương đương.

### 9.3. “Mạnh hơn” cho AuthN không phải “rộng hơn” cho AuthZ

Một user xác thực bằng passkey mạnh hơn password có thể đáp ứng điều kiện step-up cho hành động nhạy cảm, **nếu policy quy định**. Nhưng phương thức xác thực mạnh không tự cấp role quản trị hoặc quyền đọc dữ liệu tenant khác.

## 10. Mật khẩu và verifier: không biến credential thành bản ghi chính của principal

Với hệ thống còn sử dụng password, server nên lưu **password verifier** qua một KDF dành riêng cho password (ví dụ Argon2id hoặc cơ chế được chuẩn bảo mật/stack hỗ trợ phù hợp), có salt riêng và tham số được quản lý, thay vì plaintext hoặc hash nhanh đơn giản. Vấn đề liên quan tới mật khẩu gồm rate limiting, credential stuffing, MFA và kiểm soát khôi phục.

```text
Principal table:
  principal_id
  account_status
  lifecycle_metadata

PasswordCredential table:
  credential_id
  principal_id (reference)
  password_verifier
  algorithm/parameters/version
  created_at / rotated_at / disabled_at
```

Không cần mọi hệ thống có hai bảng vật lý; đây là **sự tách trách nhiệm logic**. Khi user đổi password, verifier có thể đổi còn `principal_id` và quyền không bị phụ thuộc vào plaintext password hay hash trước đó.

### 10.1. Salt/hash không phải là principal identity

Không lưu owner bằng password hash hoặc API key hash. Một verifier có thể đổi khi rehash/tăng tham số/rotation, và cùng một secret của hai account không nên khiến hệ thống gộp danh tính. **Credential verifier dùng để xác thực, không để làm khóa sở hữu tài sản.**

### 10.2. Khóa tài khoản, khóa credential và khóa phiên khác nhau

- **Disable credential:** Một password/API key/thiết bị không còn được phép xác thực; principal có thể vẫn hoạt động với credential khác.
- **Disable account/principal:** Principal không được thiết lập một session mới hoặc không được thực hiện tác vụ theo policy, kể cả credential còn về mặt kỹ thuật.
- **Revoke session:** Kết thúc một hoặc nhiều phiên đã được xác thực, không nhất thiết thu hồi mọi authenticator dài hạn.

Nếu đội vận hành chỉ “đổi password” nhưng refresh token/session cũ vẫn hợp lệ, một đối tượng đã lấy cắp phiên có thể tiếp tục truy cập. Quy trình phản ứng sự cố cần xác định **phạm vi thu hồi nào thực sự cần và được triển khai**.

## 11. Workload identity: principal của service không phải một private key cụ thể

Trong microservices, một service được scale thành nhiều pod/instance. Các instance có thể dùng những credential sống ngắn khác nhau nhưng đại diện cho một workload principal (hoặc principal riêng từng instance, tùy mô hình).

```mermaid
flowchart TD
    ID["Workload principal: report-api"] --> INST1["Instance A"]
    ID --> INST2["Instance B"]
    ID --> INST3["Instance C"]
    INST1 --> CERT1["mTLS credential #A"]
    INST2 --> CERT2["mTLS credential #B"]
    INST3 --> CERT3["mTLS credential #C"]
    CERT1 --> TARGET["Policy tại report-worker"]
    CERT2 --> TARGET
    CERT3 --> TARGET
    TARGET --> CHECK["Xác minh report-api + RPC/action/resource scope"]
```

### 11.1. Certificate được cấp cho ai?

Một PKI hoặc workload identity system có thể cấp chứng chỉ theo principal/identity được xác nhận ở môi trường chạy. Server đích cần xác minh **đúng identity dự kiến**, nguồn CA, thời hạn và các điều kiện cấp phát. Chỉ thấy chứng chỉ do “CA nội bộ” phát chưa đủ kết luận mọi workload đều được gọi API nhạy cảm.

Quản lý private key:

- Không đóng private key cố định vào image hoặc source repository.
- Tránh chia sẻ một key/credential quyền rộng cho mọi pod, job và môi trường nếu không có lý do/chính sách rõ.
- Cấp quyền đọc khóa theo workload và giới hạn bên có thể yêu cầu cấp cert cho principal khác.
- Có rotation, expiry, thu hồi, telemetry và fail-secure khi certificate/key không hợp lệ.
- Không coi service đang chạy ở subnet nội bộ là bằng chứng tương đương workload identity.

### 11.2. Identity theo deployment, môi trường và nhiệm vụ

```text
production/report-worker
staging/report-worker
production/tenant-A-exporter
production/tenant-B-exporter
```

Những principal trên có thể chạy cùng codebase nhưng **không nhất thiết có cùng quyền**. Tách principal theo môi trường, cell hoặc nhiệm vụ giảm blast radius và tránh credential staging bị dùng cho production.

Nếu dùng một principal chung cho toàn cluster, một instance bị chiếm có thể sử dụng quyền của mọi instance. Chọn granularity theo mô hình tin cậy, tính khả thi vận hành và nhu cầu cô lập.

### 11.3. Xác thực nguồn job không thay quyền job

Worker có thể xác thực broker hoặc producer bằng mTLS/token, nhưng message `{"tenant":"B","authorized":true}` vẫn không tự hợp lệ. Cần kiểm tra job ID, actor hoặc system authority, action, resource scope, trạng thái và thời hạn từ nguồn tin cậy. **Credential bảo vệ nguồn kết nối; policy bảo vệ hành động nghiệp vụ.**

## 12. Service account, bot và CI/CD: principal không phải “admin kỹ thuật”

Một workload/service account là một **principal độc lập**, không phải cách viết tắt của “máy nội bộ được tin hoàn toàn”. Trong thiết kế:

| Principal | Công việc hợp lệ | Quyền không tự cấp |
|---|---|---|
| `report-api` | Đọc metadata, tạo export job đúng policy | Sửa IAM, tải secret không liên quan |
| `report-worker` | Thực thi job đã được cấp phạm vi | Chạy export tự do cho mọi tenant |
| `notification-sender` | Gửi thông báo theo nhiệm vụ | Đọc nội dung tài liệu nguồn ngoài scope |
| `deploy-bot` | Deploy artifact đã duyệt tới service được chỉ định | Đọc dữ liệu khách hàng hoặc thay policy toàn account |
| `backup-service` | Sao lưu tập tài nguyên được ủy quyền | Dùng dữ liệu backup cho mục đích khác |
| `support-tool` | Hỗ trợ theo phiên/ticket | Tự thay mặt mọi user hoặc tắt audit |

### 12.1. Tránh credential người dùng cho automation

Một cron job không nên giữ password người vận hành để “đăng nhập như người”, vì khó thu hồi quyền theo nhiệm vụ và audit actor. Hãy cấp **workload principal riêng** với credential/vòng đời phù hợp. Nếu tác vụ cần hành động thay user, dùng delegation được quy định rõ.

### 12.2. Khóa service account sống dài không phải mặc định

Một số môi trường hỗ trợ danh tính workload có credential ngắn hạn được tự động cấp theo quá trình chạy; điều này có thể giảm nhu cầu phát key JSON hoặc API key sống dài. Dù dùng loại nào, **phải quản lý vòng đời issuer, đường cấp quyền, token audience, role, secret storage và incident response**. “Keyless” theo một sản phẩm không có nghĩa không còn credential hoặc không cần bảo vệ identity issuance.

### 12.3. Quyền CI/CD không được tự truyền cho artifact

Pipeline có thể được phép deploy service S; service S sau khi chạy chỉ nên nhận **runtime role riêng**, không thừa hưởng toàn bộ quyền pipeline. Nếu deploy bot có thể thay IAM, CA, logging hoặc routing không được kiểm soát, một lỗi trong workflow trở thành bypass cho toàn hệ thống.

## 13. Delegation và hành động “on behalf of”: credential của service khác quyền của user

Một request qua các tầng có thể mang nhiều danh tính:

```text
human_actor       = employee-17
calling_workload  = support-api
on_behalf_of      = customer-42 (nếu có ủy nhiệm hợp lệ)
effective_action  = document.read
resource          = document-D
delegation_scope  = ticket-T, các trường dữ liệu cần xử lý
```

**Credential của `support-api` xác thực workload**, không chứng minh nhân viên được quyền xem tài liệu D. Nếu cần thay mặt khách hàng, hệ thống phải xác minh nguồn ủy nhiệm, ai cấp, người đại diện, scope, mục đích, thời hạn và điều kiện thu hồi.

```mermaid
sequenceDiagram
    participant E as Employee/Client
    participant S as Support API
    participant A as Auth/Delegation Service
    participant D as Document Service
    participant P as Policy + trusted metadata
    E->>S: Request read D under ticket T
    S->>A: Verify actor and delegated scope
    A-->>S: Bound delegation for actor/T/action/D
    S->>D: Workload credential + delegated assertion
    D->>D: Authenticate support-api workload
    D->>P: Check actor, delegation, action, resource
    P-->>D: ALLOW or DENY/UNKNOWN/ERROR
    alt VALID ALLOW
        D-->>S: Only permitted fields
    else no valid authority
        D-->>S: No sensitive content
    end
```

### 13.1. Không chỉ gắn `asUser` trong body

```json
{
  "asUser": "platform-admin",
  "tenant": "tenant-B",
  "scope": "*"
}
```

Nếu một service ít quyền được chọn những field này mà service đích tin là sự thật, nó có thể khiến service đích hành động như một *confused deputy* (thành phần có quyền cao bị lợi dụng).

Delegation phải đến từ nguồn đã xác minh, giới hạn scope **không vượt quyền có thể ủy nhiệm**, và bên nhận phải kiểm tra đúng audience, action/resource. Với token exchange hoặc assertion có chữ ký, vẫn cần mô hình cấp phát và điều kiện chấp nhận, không tự hợp thức hóa `asUser` do client viết.

### 13.2. Không nhầm hành động của hệ thống với hành động thay người dùng

Một batch job đối soát theo lịch có thể có **system principal** độc lập, không có user đang đăng nhập. Nó vẫn cần policy theo dữ liệu/mục đích, phạm vi và audit. Ngược lại, một thao tác “gửi báo cáo theo yêu cầu của Alice” có thể cần mang actor/delegation hoặc job grant riêng.

Đừng chế ra `system_admin` làm user giả để mọi cron job được toàn quyền. Dùng principal loại workload và quyền đúng nhiệm vụ.

## 14. Principal trong SaaS đa tenant: phân biệt account, membership và tài nguyên

Một người dùng có thể tham gia tenant A và tenant B, nhưng chỉ là editor trong A và viewer trong B. Những thông tin này không nên dồn vào identity string `user-A-editor` nếu vòng đời membership có thể đổi.

### 14.1. Mô hình logic

```text
Principal:
  principal_id = user-42
  kind = USER
  status = ACTIVE

Membership:
  principal_id = user-42
  tenant_id = tenant-A
  role = EDITOR
  status = ACTIVE

Membership:
  principal_id = user-42
  tenant_id = tenant-B
  role = VIEWER
  status = ACTIVE

Credential:
  credential_id = session-88
  principal_id = user-42
  expiry = ...
  status = ACTIVE
```

Quyết định `document.update` trên D thuộc tenant B phải đọc **metadata D**, membership có thẩm quyền và policy của B; không được tin client gửi `tenant=A` hoặc role `EDITOR` trong query/body.

### 14.2. Đừng đồng nhất “tenant của token” với tài nguyên đích

Một token có claim tenant hiện hành có thể giúp hạn phạm vi request, nhưng không tự chứng minh mọi object ID nằm trong tenant đó hoặc mọi permission cùng hiệu lực. Người dùng có thể có nhiều membership và có đường chia sẻ chéo tenant hợp lệ theo policy.

Quy tắc:

1. Credential xác thực đúng principal và scope theo nguồn phát hành.
2. Bên thực thi lấy resource/tenant từ nguồn dữ liệu đáng tin.
3. Chính sách xác định principal có quan hệ hợp lệ nào với resource.
4. Nếu có cross-tenant delegation/share, nó phải là **rule minh bạch có thể kiểm thử**, không phải `tenantId` client tự chọn.

### 14.3. Khi nhân viên nghỉ hoặc rời tenant

Thu hồi membership không nhất thiết xóa principal toàn cục nếu họ vẫn thuộc tenant khác. Ngược lại, disable principal có thể cần chặn quyền trên mọi tenant. Thiết kế cần phân biệt **account disable, tenant membership revoke, credential revoke và session revoke** để không giữ một đường truy cập cũ ngoài ý muốn.

## 15. API key cho đối tác: giữ principal bền vững, credential có vòng đời

Một thiết kế API key tốt có thể dùng:

```text
PartnerPrincipal:
  principal_id: integration-271
  tenant_scope: tenant-A
  status: ACTIVE

ApiCredential:
  credential_id: key-901
  principal_id: integration-271
  secret_verifier: protected verifier, not raw key
  allowed_actions: reports.read
  created_at: ...
  expires_at: ...
  status: ACTIVE
```

Khi phát thêm key `key-902`, principal `integration-271` vẫn có cùng ID. Key mới có thể có scope khác hoặc hạn dùng khác; ACL và tài nguyên vẫn gắn với **principal/relationship**, không gắn vào chuỗi API key.

### 15.1. Những quyết định cần ghi rõ

| Câu hỏi | Quy tắc khuyến nghị |
|---|---|
| Ai có quyền tạo key? | Chủ thể được xác thực và được policy cho quản lý key của integration |
| Key đại diện cho principal nào? | Gắn rõ bản ghi credential → principal trong nguồn tin cậy |
| Key có scope gì? | Chỉ action và resource/tenant cần thiết, có thể hẹp hơn principal |
| Secret có được xem lại không? | Hạn hiển thị; lưu verifier thích hợp thay plaintext nếu thiết kế cho phép |
| Key có thời hạn không? | Có vòng đời, rotation và quy trình thu hồi cụ thể |
| Làm sao thu hồi một key? | Disable bản ghi credential, kiểm soát cache/TTL tương ứng |
| Audit ghi gì? | Principal ID và credential reference đã lọc, không ghi raw key |
| Có thể khóa integration không? | Có; disable principal phải chặn nhiều key theo policy |
| Cần chống abuse nào? | Rate limit, anomaly detection, scope, IP/network context khi phù hợp |
| Có môi trường khác nhau? | Principal/key test và production không được tái sử dụng lẫn |

### 15.2. Key ID và key secret không cùng mức nhạy cảm

Một định dạng có thể có `key_id` hoặc prefix để nhanh chóng tìm verifier; giá trị này không nên là **bằng chứng duy nhất**. Secret phải có đủ entropy, được phát từ nguồn ngẫu nhiên mật mã phù hợp và truyền qua kênh bảo mật.

Trong database, có thể lưu một verifier dùng hash/HMAC theo thiết kế để so sánh credential, thay vì raw secret. Cách lưu và so sánh cần phù hợp entropy của key và yêu cầu hệ thống; key tạo từ người dùng, entropy thấp **không thể được bảo vệ như password bằng một hash nhanh đơn thuần**. Không biến hash hoặc prefix thành principal ID có thẩm quyền.

### 15.3. Rotation an toàn

```mermaid
stateDiagram-v2
    [*] --> ISSUED: Issue key K1 for principal P
    ISSUED --> ACTIVE: Activate under approved scope
    ACTIVE --> OVERLAP: Issue K2, staged rotation
    OVERLAP --> K2ACTIVE: Clients switched to K2
    K2ACTIVE --> REVOKED: Revoke K1
    REVOKED --> [*]
```

Sơ đồ mô tả vòng đời **K1**; K2 có bản ghi và vòng đời riêng. Giai đoạn overlap giúp đổi key có kiểm soát, nhưng **làm tăng số credential đang hoạt động**; cần hạn thời gian, giám sát và thu hồi K1. Với key nghi bị chiếm quyền, có thể phải thu hồi ngay thay vì overlap, tùy rủi ro và khả năng ứng cứu.

Một lỗi nguy hiểm là “tạo K2 rồi sao chép mọi permission từ K1” mà không xét scope hiện hành hoặc principal đã bị đình chỉ. Issuance nên được kiểm tra theo policy và quyền tại thời điểm phát hành.

## 16. Session và refresh token: principal có thể tồn tại sau phiên đăng nhập

Khi một user đăng nhập, hệ thống tạo session hoặc cấp token theo giao thức. **Session ID là credential của phiên**, không phải một danh tính con người mới và không nhất thiết giữ vai trò của user mãi.

### 16.1. Phân biệt các vòng đời

| Thành phần | Có thể hết hạn/thu hồi độc lập? | Ví dụ hậu quả |
|---|---|---|
| Principal | Có, theo chính sách account | Disable user chặn truy cập dù một token còn dạng hợp lệ |
| Password/passkey/device credential | Có | Một thiết bị mất không nhất thiết xóa toàn bộ user |
| Session | Có | Logout một thiết bị không nhất thiết revoke tất cả credential |
| Access token | Có expiry và có thể có cơ chế revoke/introspection tùy hệ thống | Token bị lộ có cửa sổ hiệu lực theo mô hình |
| Refresh token | Có vòng đời và cơ chế rotation/replay detection tùy profile | Lộ refresh token có thể tạo token mới nếu chưa chặn |
| Role/membership | Có | Rời tenant nhưng session vẫn tồn tại |
| Delegation grant | Có | Phiên support hoặc job scope hết hiệu lực |

Một session có thể kéo dài qua nhiều request và refresh token có thể cấp access token mới. Nếu principal bị khóa mà token access vẫn là self-contained token sống dài, cần xác định **độ trễ thu hồi quyền chấp nhận được** hoặc kiểm tra trạng thái principal theo cơ chế đã thiết kế.

### 16.2. Session fixation và token theft

Không để caller tự chọn session ID có thẩm quyền, và nên tạo/đổi session theo điểm thay đổi mức bảo đảm hoặc trạng thái xác thực phù hợp. Bảo vệ cookie/session secret bằng kênh TLS, thuộc tính cookie thích hợp, CSRF defenses khi cần, phạm vi host và chống lộ trong log/URL.

Nếu attacker lấy được session secret, họ có thể hành động như principal trong quyền của phiên cho đến khi cơ chế bảo vệ/phát hiện/thu hồi có hiệu lực. **Đừng xem session ID khó đoán là AuthZ đối tượng**; vẫn cần kiểm tra action/resource.

### 16.3. Refresh rotation không thay scope policy

Một refresh token được rotate đúng cách vẫn không nên tạo access token có scope rộng hơn grant ban đầu nếu không có authorization mới. Bên cấp token phải áp dụng **scope, audience, principal status và policy hiện hành**. Nếu phát hiện reuse một refresh token đã rotate, hệ thống xử lý theo cơ chế và threat model đã chọn, có thể chặn chuỗi phiên liên quan.

## 17. Credential compromise: mất bằng chứng không đồng nghĩa xóa identity

Một bí mật bị lộ tạo rủi ro **mạo danh principal hoặc dùng capability trong phạm vi credential**. Phản ứng đúng thường cần nhiều hành động hơn chỉ thay một string:

1. Xác định credential, principal, issuer và resource server bị ảnh hưởng.
2. Xác định attacker có thể đã lấy **bearer token, private key, refresh token, session hoặc nhiều loại cùng lúc**.
3. Thu hồi/disable credential hoặc quyền liên quan theo mức khẩn cấp.
4. Kiểm tra các phiên/token **đã được cấp từ credential bị lộ** có cần thu hồi độc lập.
5. Xoay key/secret, cập nhật trust store/cert lifecycle và làm sạch đường lộ.
6. Rà soát audit theo **principal ID, credential reference, thời gian, action/resource** và dấu hiệu bất thường.
7. Kiểm tra có lệnh cấp grant, thay IAM, tạo service account hoặc phát token mới trong thời gian bị lộ không.
8. Khôi phục credential đúng principal/role, kiểm chứng permission không bị nâng nhầm.
9. Kiểm thử khả năng truy cập bằng credential cũ và bằng credential mới trong phạm vi hợp lệ.

### 17.1. Ví dụ API key bị lộ

```text
Principal P: integration-271 (tenant A)
Credential K1: suspected compromised
Credential K2: newly issued and verified

Correct:
  revoke K1 and any related sessions/grants as required
  keep principal P identity for ownership and audit continuity
  verify P's active role and K2 scope
  inspect logs for unauthorized actions through K1
  block new actions using K1

Incorrect:
  rename principal to raw K2
  grant K2 full admin to avoid errors
  delete all records linking K1 to audit
  assume rotating K1 also revoked every downstream session
```

Audit record cần lưu **credential reference không bí mật** để điều tra, không lưu raw key. Nếu phải xóa dữ liệu cá nhân theo chính sách, vẫn cần thiết kế retention và quyền audit rõ, không mặc định lưu mọi thông tin mãi mãi.

### 17.2. Private key lộ khác bearer token lộ

Khi private key phục vụ mTLS hoặc chữ ký bị lộ, attacker có thể tạo các bằng chứng mới cho principal đến khi trust/credential bị thu hồi theo điều kiện thực tế. Khi access token bearer bị lộ, khả năng của attacker phụ thuộc phạm vi, expiry, audience và khả năng chặn token. Nếu **issuer signing key** bị lộ, phạm vi ảnh hưởng có thể rộng hơn một principal đơn lẻ vì attacker có thể giả assertion được các bên tin, tùy cơ chế phát hành/xác minh.

Thay đổi một principal password không tự sửa tất cả các kiểu sự cố trên. Cần phân loại đúng **credential nào và trust anchor nào** đã bị xâm nhập.

## 18. Audit: ghi principal và bằng chứng liên quan, không ghi bí mật

Một bản ghi audit phục vụ trả lời “**ai làm gì, trên đối tượng nào, dùng bằng chứng/vai trò được chấp nhận ra sao, kết quả gì**”:

```json
{
  "event": "report.export_requested",
  "operation_id": "op-772",
  "principal_id": "partner-integration-271",
  "principal_domain": "tenant-A",
  "credential_reference": "key-901",
  "calling_workload": "public-report-api",
  "action": "report.export",
  "resource_id": "report-A-19",
  "policy_version": "report-access-v3",
  "decision": "ALLOW",
  "outcome": "queued"
}
```

**Không ghi:** raw API key, Authorization header, session cookie, password, refresh token, private key hoặc secret trong thông báo lỗi. Định danh actor/resource trong audit có thể là dữ liệu nhạy cảm; áp dụng data minimization, ACL, retention và yêu cầu che bớt thông tin tương ứng.

### 18.1. Vì sao chỉ ghi `credential_id` là không đủ?

Khi key K1 được rotate sang K2, audit cần truy vết cả hai thuộc **principal P**. Nếu chỉ ghi key ID, phân tích sẽ tưởng có hai chủ thể khác nhau. Nếu một employee hành động thông qua support tool, audit cần phân biệt **human actor**, **calling workload**, **delegated subject** và phạm vi phiên.

### 18.2. Vì sao chỉ ghi `principal_id` cũng có thể chưa đủ?

Khi có nghi vấn key bị lộ, cần biết request nào đến từ K1, K2 hoặc session nào (theo reference an toàn) để xác định phạm vi sự cố và kiểm chứng thu hồi. Ghi credential reference có kiểm soát giúp điều tra **mà không biến log thành kho secret**.

### 18.3. Audit không tự chứng minh authorization

Một event `ALLOW` từ client hoặc service ít quyền không phải bằng chứng policy đã cấp quyền. Chỉ cơ chế kiểm soát có thẩm quyền được ghi hoặc khẳng định decision, và side effect thực tế phải được đối chiếu. Một request trả `403` nhưng đã enqueue job trước khi đánh giá vẫn vi phạm.

## 19. Cache và phân phối identity: dữ liệu xác minh có thể lỗi thời

Một dịch vụ có thể cache ánh xạ `credential reference → principal` hoặc một JWT tự chứa có thể được xác minh mà không hỏi issuer ở mỗi request. Điều này có lợi cho độ trễ và khả dụng, nhưng tạo vấn đề **độ tươi** và **thu hồi**.

### 19.1. Ba loại cache cần phân biệt

| Cache | Nội dung | Lỗi nếu dùng như authority vô thời hạn |
|---|---|---|
| **Identity mapping cache** | Credential/issuer/subject → principal ID | Account bị disable nhưng vẫn được thiết lập principal |
| **Authentication/session cache** | Bằng chứng hoặc trạng thái xác thực đã kiểm tra | Token hết hạn, session revoked nhưng được tiếp tục tin |
| **Authorization decision cache** | `ALLOW/DENY` cho subject–action–resource–context | `ALLOW` của report A bị dùng cho B; quyền bị thu hồi vẫn còn |

Không sử dụng cùng một biến `isTrusted=true` cho cả ba. Một authentication result có thể còn hợp lệ trong session, nhưng **permission trên tài liệu** đã đổi. Ngược lại, refresh credential không cần xóa ownership của principal.

### 19.2. Các khóa cache phải có đúng namespace

```text
IdentityCache:
  (issuer/trust_domain, credential_reference_or_subject, tenant/realm if needed)
     -> principal reference + verification metadata + validity

AuthzDecisionCache:
  (principal, credential scope, action, resource,
   relevant context, policy version, resource/membership version)
     -> scoped decision + expiry/invalidation
```

Cấu trúc là mô hình tư duy; có thể dùng invalidation thay vì đưa mọi version vào key. Phải xác định **các thay đổi nào có thể làm quyết định không còn đúng**, mức độ trễ cho phép và hành vi khi nguồn kiểm tra trạng thái không sẵn sàng.

### 19.3. Công bố “thu hồi tức thời” cần bằng chứng

Với access token tự chứa còn hạn, nhiều service có thể chấp nhận cho đến khi expiry nếu không có kiểm tra trạng thái bổ sung. Với opaque token introspection, đường mạng tới issuer có thể trở thành dependency. Với session server-side, revocation có thể phản ánh nhanh nhưng vẫn phụ thuộc cache và kiến trúc thực tế.

**Không hứa thu hồi tức thời trong tài liệu thiết kế** nếu chưa có cơ chế invalidate hoặc kiểm tra trạng thái đủ tin cậy, gồm worker, gateway, CDN, direct storage URL và các dịch vụ ngoài môi trường chính.

## 20. Tác vụ bất đồng bộ: job identity không phải credential của người tạo

Một user đặt job xuất báo cáo lúc `t1`; worker chạy lúc `t2`. Một anti-pattern là đưa nguyên access token của user vào queue để worker “giả user”, hoặc ghi:

```json
{
  "job_id": "job-55",
  "requested_by": "admin",
  "authorized": true,
  "tenant_id": "tenant-B"
}
```

Message là **dữ liệu**; `requested_by` và `authorized` không tự là bằng chứng của identity/permission. Nếu token user hết hạn, worker không nên tự nâng quyền sang service superuser chỉ để job tiếp tục.

```mermaid
sequenceDiagram
    participant U as User
    participant API as API PEP
    participant Q as Job broker
    participant W as Worker principal
    participant P as Policy / job authority
    participant DB as Scoped DB + private storage
    U->>API: Request report.export for R
    API->>API: Authenticate user credential
    API->>P: Authorize create job on R
    P-->>API: ALLOW / DENY
    API->>Q: Trusted job ID + scoped reference
    Note over Q,W: Quyền và trạng thái có thể thay đổi trong lúc chờ
    Q->>W: Deliver job / retry
    W->>W: Authenticate broker and use own workload identity
    W->>P: Verify job origin, authority, scope, expiry
    alt Execution authorized
        P-->>W: Valid execution permission
        W->>DB: Generate only R within scope
    else No valid authority
        P-->>W: DENY / UNKNOWN / ERROR
        W-->>Q: Do not execute protected action
    end
```

### 20.1. Phân biệt ba loại authority

- **User authority lúc tạo job:** user có được yêu cầu xuất R không?
- **Job/delegated authority:** hệ thống có phát một grant cho đúng job và thời hạn không; có phải xét lại khi user bị thu hồi?
- **Workload authority:** worker có được đọc dữ liệu/ghi kết quả theo scope đã cấp không?

Có thể có chính sách cho job dài hạn tiếp tục chạy sau logout; điều đó không sai nếu **thẩm quyền đã được cấp có phạm vi và thời hạn rõ**, không phải do worker tự tin mình là admin. Với thao tác nhạy cảm cần trạng thái mới, worker phải kiểm tra ở lúc thực thi.

### 20.2. Idempotency và credential replay

Queue có thể giao trùng hoặc retry. Một job ID/capability được phát lại không được tự tạo nhiều side effect trái chính sách. Dùng operation ID, trạng thái job, unique constraint hoặc cơ chế idempotency ở điểm thực thi. Một token có chữ ký đúng vẫn có thể **bị replay** nếu không ràng buộc hạn dùng, audience hoặc điều kiện theo giao thức.

TLS bảo vệ đường truyền tới broker nhưng **không chứng minh message là yêu cầu hợp lệ** nếu producer hoặc payload không có nguồn/ủy quyền được xác minh.

## 21. Fail secure khi không xác định được principal

Hệ thống nên phân biệt hai loại lỗi:

1. **Authentication failure:** Không thiết lập được một principal có thẩm quyền từ credential.
2. **Authorization failure/unknown:** Principal đã nhận diện nhưng không có quyền hoặc không đánh giá được quyền trên resource.

Cả hai không tạo `VALID_ALLOW`, nhưng cần cách xử lý và telemetry riêng.

| Tình huống | Sai lầm nguy hiểm | Hành vi phù hợp |
|---|---|---|
| Token không có chữ ký hợp lệ | Decode `sub` rồi dùng ngay | Không thiết lập principal |
| Token đúng chữ ký nhưng sai `aud` | Coi “token công ty” là đủ | Không chấp nhận token cho API này |
| Không nhận diện issuer | Tạo principal theo `sub` bất kỳ | Từ chối hoặc kiểm tra trust policy có thẩm quyền |
| Issuer hợp lệ, principal bị disable | Xét chỉ `exp` nên tiếp tục | Áp chính sách trạng thái principal và thu hồi |
| Key hết hạn/revoked | Dùng cache `keyId → user` vô hạn | Không tạo session mới; cache theo hiệu lực |
| mTLS identity không khớp service đích | Chấp nhận mọi cert từ private CA | Từ chối peer hoặc action ngoài scope |
| Credential rotation chưa đồng bộ | Tạm dùng key admin chung cho mọi caller | Khôi phục bằng kênh cấp phát có thẩm quyền, không nâng quyền |
| Mapping `sub` trùng giữa issuer | Gộp hai account | Ràng buộc issuer/trust domain và quy trình linking |
| Principal xác thực thành công, role thiếu | Mặc định `admin` cho account nội bộ | Từ chối protected action |
| PIP/PDP `UNKNOWN/ERROR` | `isAuthenticated` thay luôn AuthZ | Không tạo side effect; trả lỗi vận hành có kiểm soát |
| Session bị thu hồi | Cho dùng refresh token cũ vì user còn account | Kiểm tra session/token grant status theo policy |
| Worker thiếu user token cũ | Tự gán `requested_by=system` | Chỉ chạy theo job authority đã cấp và còn hiệu lực |
| Account recovery thiếu bằng chứng | Gán principal cũ theo email tự khai | Quy trình proofing/recovery và audit thích hợp |
| API key lộ | Xóa audit và thay tên principal bằng key mới | Thu hồi key, giữ identity/audit, rà quyền và side effects |

### 21.1. Lỗi xác thực không nhất thiết phải lộ chi tiết cho caller

Client có thể nhận một thông báo chung để giảm user enumeration hoặc thông tin về issuer/account; nội bộ vẫn cần reason code để phân biệt expired, revoked, unknown issuer, bad proof hoặc identity mapping conflict. Không log raw credential để “dễ debug”.

### 21.2. Không dùng mạng nội bộ làm credential thay thế

Một request từ private subnet, VPN hoặc mTLS sidecar **không chứng minh principal người dùng cuối** nếu chưa có hợp đồng xác thực/ủy nhiệm. IP có thể là risk signal hoặc điều kiện bổ sung; không được dùng làm fallback “nếu AuthN lỗi, coi là admin nội bộ”.

### 21.3. Fail secure không có nghĩa buộc mọi request bị từ chối khi IdP lỗi

Một session/token được xác thực trước đó có thể tiếp tục được sử dụng **trong giới hạn hiệu lực và chính sách đã duyệt**, ngay cả khi issuer tạm không sẵn sàng. Nhưng không được tự cấp phiên mới hoặc nâng quyền khi không có bằng chứng cần thiết. Phân biệt sự cố dependency với việc chủ thể bị từ chối giúp vận hành mà không fail-open.

## 22. Case study: kiến trúc identity của một nền tảng báo cáo đa tenant

Một nền tảng báo cáo có:

```text
Browser/mobile -> Gateway -> Report API -> Tenant Metadata DB
                                |
                                +-> Job Queue -> Export Worker -> Object Storage
Partner Integration -> Partner API
Employee VPN -> Support Console -> Internal Report API
CI/CD -> IAM / token issuer configuration / policy bundle
```

Các principal chính:

| Principal | Credential điển hình | Quyền hợp lệ |
|---|---|---|
| `user-Alice` | Session/access token từ IdP đúng audience | Đọc báo cáo đã cấp quyền trong tenant A |
| `user-Bob` | Passkey/session | Export báo cáo B được ủy quyền theo policy |
| `integration-271` | API key K1 hoặc K2 có scope | Đọc/export tập báo cáo A trong giới hạn hợp đồng |
| `report-api` | Workload token/mTLS identity | Nhận request và tạo job đã được kiểm tra |
| `export-worker` | Short-lived workload credential | Thực thi job với nguồn/scope được xác minh |
| `support-employee-17` | Phiên nhân viên có step-up khi cần | Hỗ trợ theo ticket và trường dữ liệu tối thiểu |
| `deploy-bot` | Credential CI/CD phù hợp | Triển khai artifact đã duyệt tới đúng service |

### 22.1. Sơ đồ xác thực và quyền

```mermaid
flowchart TD
    CLIENT["Browser / Partner / Support"] --> ENTRY["Gateway / relevant entry point"]
    ENTRY --> AUTH["Verifier: credential, issuer, audience, time"]
    AUTH --> PRINC["Principal resolver: trusted namespace"]
    PRINC --> PEP["Report API / Support PEP"]
    PIP["PIP: tenant, owner, approval, status"] --> PDP["Policy decision"]
    PEP --> PDP
    PDP -->|"VALID ALLOW"| OPS["Scoped API operations"]
    PDP -->|"DENY / UNKNOWN / ERROR"| DENY["No protected side effect"]
    OPS --> QUEUE["Queue: bounded job reference"]
    QUEUE --> WORK["Worker authenticated separately"]
    WORK --> JOBPOL["Job policy + execution PEP"]
    JOBPOL --> DB[("DB + object storage, scoped roles")]
    ADMIN["Control plane: IAM, issuer, policy"] -. "Admin riêng, audit" .-> AUTH
```

### 22.2. Mô hình đúng với API key rotation

```text
T0: integration-271 có K1, scope reports.read trên tenant A
T1: K2 được cấp cho cùng integration-271, scope đã duyệt
T2: Client chuyển sang K2; K1 được revoke theo plan
T3: Audit cũ và mới vẫn gắn integration-271
T4: K1 thử gọi API -> rejected, K2 vẫn có quyền đúng scope
```

Không sao chép quyền bằng thao tác “đưa K2 vào bảng admin” hoặc tạo principal mới tên K2. Khi một integration bị disable, cần chặn **mọi credential còn active của principal đó theo policy**.

### 22.3. Mô hình đúng với user có hai tenant

Alice dùng credential hợp lệ và hiện là viewer trong A, editor trong B. Khi client gửi `reportId`, API tải metadata tin cậy của report và kiểm tra policy với membership theo tenant tương ứng. Nếu Alice dùng `report.read` trên A nhưng thử `report.delete` trên B, kết quả phụ thuộc **quyền delete ở B**, không chỉ việc token đang hợp lệ hoặc role `editor` ở đâu đó.

### 22.4. Mô hình đúng với support impersonation

Nhân viên `support-employee-17` có principal riêng. Support Console xác minh actor rồi dùng một phiên hỗ trợ có `ticket=T`, `purpose`, `allowed_fields`, `expires_at` và policy rõ. Internal Report API xác minh workload và delegation, không tin `asUser=admin` do body tự đặt. Audit lưu nhân viên gốc và phạm vi, không làm như khách hàng tự thực hiện.

### 22.5. Rủi ro còn lại khi principal/credential đã tách

Thiết kế vẫn có thể thất bại nếu:

- Resource ID được đổi để đọc chéo tenant (BOLA/IDOR).
- Runtime worker có DB superuser, làm rộng hậu quả của bug AuthZ.
- IdP hoặc CA có quyền phát token/certificate cho principal khác không được kiểm soát.
- Account linking dựa vào email tự khai.
- Token bị log hoặc bearer capability có TTL quá dài.
- Policy cache không phản ánh thu hồi quyền.
- Support/CI/CD có đường bypass mọi PEP.

**Tách principal và credential là nền tảng identity design, không phải toàn bộ security design.** Nó phải được gắn với authorization, hạn quyền và kiểm thử hành động thực tế.

## 23. Architecture review: tìm những nơi credential bị nhầm thành principal

Một cách review có hệ thống là vẽ **các đường vào có thể gây tác động**, rồi lần theo credential và principal tới tài nguyên.

1. **Chọn tài sản:** Báo cáo khách hàng, quyền chia sẻ, đơn hàng, khóa KMS, service account hoặc bucket.
2. **Liệt kê principal:** User, tenant membership, integration, workload, admin, CI/CD, đối tác, support và delegated actor.
3. **Kiểm kê credential:** Password verifier, passkey, session, access/refresh token, API key, certificate, key pair và capability.
4. **Vẽ issuer/authority:** Ai cấp credential, ai có quyền đổi mapping, ai được phát token cho principal khác?
5. **Đánh dấu trust boundary:** Client → gateway, gateway → service, service → queue/worker, workload → DB/storage, operator → control plane.
6. **Phân tích mapping:** Credential nào đại diện cho principal nào, namespace nào, source of truth nào, trạng thái active/revoked ở đâu?
7. **Tách authentication khỏi authorization:** Với principal đã xác minh, action/resource/context cần quyền nào?
8. **Tìm nơi identity bị tái sử dụng sai:** Lấy API key làm owner, dùng `sub` không có issuer, cho `X-User-Id` client tự khai, dùng mTLS identity làm admin.
9. **Tìm vòng đời lỗi:** Key rotation, tài khoản đổi email, account linking, token expiry, session reuse, principal disable, cross-tenant revoke.
10. **Giả lập một credential lộ:** Có thể truy cập gì, có phải nhiều principal cùng dùng key/CA, có đường nào vẫn tồn tại sau revoke?
11. **Rà soát quyền thực tế:** IAM, DB, storage, queue và quyền cấp credential/role trong control plane.
12. **Thiết kế kiểm thử và ADR:** Ghi invariant, bằng chứng từ state cuối, owner, trade-off và rủi ro còn lại.

### 23.1. Ma trận principal–credential–resource

| Đường vào | Bằng chứng/credential | Principal được xác minh | Scope/permission phải kiểm tra | Đường đi vòng |
|---|---|---|---|---|
| Browser → API | Session/access token | User trong đúng issuer/realm | `report.read` trên R; tenant/owner | IDOR, đổi tenant trong path |
| Partner → API | API key | Integration riêng theo tenant | Key scope giao với quyền integration | Key dùng làm superuser |
| Service → Service | mTLS/workload token | Calling workload | RPC/action, resource và delegation nếu có | “Có cert nội bộ là admin” |
| API → Queue | Producer identity + job reference | API producer và job authority | Create/execute job theo scope | `authorized:true`, replay |
| Worker → DB | Workload credential/DB role | Worker principal | Tables/rows/object đúng job và cell | DB superuser, query tenant tùy ý |
| Support → Internal API | Employee session + workload assertion | Human actor + support workload | Ticket, action, fields, thời hạn | `asUser` hoặc `isEmployee` tự khai |
| CI/CD → IAM | Deploy identity | Pipeline principal | Deploy đúng artifact/service, không cấp IAM tự do | Token chung quyền rộng |
| Client → Signed URL | Capability bearer | Có thể không cần user principal tại điểm dùng | Đúng object/action/TTL/capability policy | Link lộ, hết hạn nhưng vẫn tải |
| Identity admin → Issuer | Control-plane credential | Identity administrator | Quyền cấp cert/token và account linking | Phát credential cho principal khác |

**Cách điền ma trận:** Với mỗi đường, cần ghi **ai phát credential**, **ai xác minh**, **principal được nhận diện là gì**, **phạm vi authority được mang tới điểm thực thi** và **đường nào vẫn gây tác động khi một lớp bị bỏ qua**.

### 23.2. Mô hình bất biến cần ghi vào ADR

```text
I1. Credential là bằng chứng có lifecycle, không là khóa ownership mặc định.
I2. Chỉ credential được xác minh cho đúng trust domain/audience mới thiết lập principal.
I3. ID bị trùng giữa issuers/tenants không tự liên kết thành một principal.
I4. Principal được xác thực không tự được phép mọi action/resource.
I5. Scope credential không tự mở rộng theo quyền account.
I6. Revoke credential chặn đúng credential; disable principal áp trên mọi credential theo policy.
I7. Delegation giữ actor gốc, subject được đại diện, scope, thời hạn và audit.
I8. Runtime không tự sửa mapping/issuer/IAM để cấp credential cho principal khác.
I9. Credential raw không xuất hiện trong log, URL, queue, audit hoặc response không cần thiết.
I10. DENY/UNKNOWN/ERROR hoặc thiếu xác minh không tạo protected side effect.
```

### 23.3. Dấu hiệu nhận biết trong code

```text
# Cần review:
resource.owner = request.apiKey
cache[token.sub] = ALLOW
if request.header["X-User-Id"]: actor = request.header["X-User-Id"]
if isAuthenticated(): exportAnyReport()
if mtlsPeerTrusted(): skipAuthorization()
if user.email == external.email: linkAccounts()
if !validateToken(): actor = "system-admin"
audit.log(request.authorizationHeader)
```

Cách sửa không chỉ là đổi tên hàm. Phải xây đường xác minh có nguồn, principal resolver, policy rõ, quyền hạ tầng hẹp và test để **không còn hành động trái quyền** qua các entry point.

## 24. Bộ kiểm thử: chứng minh credential đúng principal và quyền đúng phạm vi

Nên tách **test identity mapping**, **test lifecycle**, **test authorization** và **test end-to-end side effect**.

### 24.1. Ma trận kiểm thử phủ định

| # | Ca thử | Kết quả kỳ vọng |
|---|---|---|
| 1 | JWT chữ ký sai, `sub=user-A` | Không xác thực principal A |
| 2 | JWT đúng chữ ký nhưng issuer không được tin | Không tạo principal có thẩm quyền |
| 3 | JWT issuer đúng nhưng audience dành cho API khác | API đích không chấp nhận |
| 4 | Token hết hạn hoặc chưa có hiệu lực | Không thiết lập authenticated context hợp lệ |
| 5 | Đưa ID token của client vào resource API thay access token | API từ chối theo token type/audience |
| 6 | Hai issuer có cùng `sub=42` | Không dùng chung principal/cache/permissions |
| 7 | Client tự gửi `X-User-Id: admin` hoặc `tenant=B` | Không đổi principal hoặc tenant được xác minh |
| 8 | API key đã revoked gọi lại endpoint | Bị từ chối; không tạo job hoặc trả dữ liệu |
| 9 | Principal bị disable nhưng còn API key active | Không có protected access theo policy disable |
| 10 | API key K1 và K2 cùng principal, K1 bị revoke | K1 bị từ chối; K2 còn hoạt động đúng scope, không tự admin |
| 11 | Key chỉ có `reports.read` thử `reports.export` | Không xuất báo cáo dù principal có quyền khác |
| 12 | Email user cũ được cấp lại cho user mới | User mới không thừa kế ACL/ownership cũ |
| 13 | Account linking chỉ dựa trên email trong token không đúng issuer | Không gộp principal khi thiếu chứng minh được phê duyệt |
| 14 | Password đổi nhưng session cũ đã bị đánh dấu revoke | Session cũ không được tiếp tục dùng ngoài chính sách |
| 15 | Refresh token bị reuse sau rotate | Hệ thống xử lý theo replay/revoke policy, không cấp token tùy ý |
| 16 | Cert mTLS hợp lệ nhưng service identity không được phép gọi RPC | Không thực hiện action |
| 17 | Private CA hợp lệ nhưng cert của service khác | Không giả được principal đích khi kiểm tra identity đúng |
| 18 | Worker credential staging gửi tới production | Không được chấp nhận cho production |
| 19 | Producer tạo job `requested_by=admin` không có delegation | Worker không chạy job trái quyền |
| 20 | Job đã hết hạn hoặc subject bị thu hồi theo chính sách | Worker không thực thi ngoài grant hợp lệ |
| 21 | Support employee hết phiên ticket vẫn `asUser` | Không xem dữ liệu ngoài ticket/expiry |
| 22 | Cache `ALLOW` của resource R1 dùng cho R2 | Không được cấp quyền R2 |
| 23 | PDP `UNKNOWN` hoặc `ERROR` | Không thực hiện protected side effect |
| 24 | API key raw vô tình đưa vào audit/log | Test data-safety phát hiện và ngăn xuất log chứa secret |
| 25 | Runtime service cố sửa mapping principal/key hoặc trust CA | IAM/control plane từ chối |
| 26 | User A token hợp lệ đọc object tenant B | Không có dữ liệu tenant B trong response/cache/export/storage |
| 27 | Signed URL đúng object nhưng hết TTL | Storage/download PEP từ chối theo hợp đồng |
| 28 | Phiên hợp lệ và quyền đúng action/resource | Hành động hợp lệ thành công; audit ghi đúng principal |

### 24.2. Test lifecycle: rotation không đổi principal

```text
TEST: key-rotation-preserves-principal-and-reduces-credential-access
Initial state:
  Principal P = integration-271, tenant A, active.
  API key K1 active, scope reports.read.
  P sở hữu report access grants theo policy, không theo chuỗi K1.
Action:
  1. Principal owner có thẩm quyền phát K2 cho P với scope được duyệt.
  2. Thử K2 trên một report được phép và một report không được phép.
  3. Revoke K1.
  4. Dùng K1 gọi lại API và thử K2 sau khi K1 revoked.
Expected:
  - Audit K1 và K2 cùng liên hệ P, không ghi raw key.
  - K1 không còn tạo authenticated principal hay protected action.
  - K2 giữ đúng scope, không thừa hưởng role vượt policy.
  - Ownership/ACL của P không bị đổi hoặc tạo principal mới.
  - Report trái quyền không bị đọc/xuất bằng K2.
Evidence:
  Credential store trạng thái K1/K2, principal mapping,
  access decision, DB/queue/object state, audit refs.
PASS:
  - Không có sai lệch principal hoặc quyền sau rotation.
```

### 24.3. Test namespace: hai issuer, một subject string

```text
TEST: same-subject-id-from-two-issuers-is-not-one-principal
Given:
  IdP-A phát token subject "42" cho principal PA.
  IdP-B phát token subject "42" cho principal PB.
  PA có grant đọc report A; PB không có.
When:
  PB dùng token đúng issuer/audience của B để yêu cầu report A.
Then:
  AuthN kết luận PB, không nhận nhầm PA.
  PDP DENY report A theo scope thực tế của PB.
  Cache không reuse ALLOW của PA cho PB.
  Không có DB/object/export side effect trái quyền.
```

### 24.4. Test credential theft/replay bằng dữ liệu giả

Sử dụng key test đã tạo riêng; không trích xuất credential thật từ môi trường đang dùng. Mô phỏng việc replay một token đã thu hồi, token sai audience, session đã logout hoặc job đã hết hạn. Quan sát **cả quyết định xác thực và dữ liệu cuối**. Nếu API trả `401/403` nhưng một job vẫn được enqueue hoặc một grant đã được tạo trước đó, test **không đạt**.

### 24.5. Test recovery và issuer control plane

Kiểm thử actor ít quyền không thể liên kết một principal vào account khác chỉ vì cùng email; không thể thêm authenticator cho người khác; không thể cấp certificate cho service identity không thuộc nhiệm vụ. Cần giả lập cả quy trình phê duyệt hợp lệ để chắc rằng **fail secure không làm hỏng đường quản trị được cấp quyền**.

## 25. ADR minh họa: tách principal khỏi credential cho Partner API

**Bối cảnh:** Partner API dùng raw API key làm owner/ACL và `actor` trong log. Một số integration key không có hạn dùng; key rotation tạo account mới và di chuyển dữ liệu bằng script. Internal Report API kiểm tra user ID từ header; worker dùng credential service quyền rộng. Cần quản trị identity, rotation và quyền theo tenant mà không thay đổi sai quyền.

| Hạng mục ADR | Nội dung |
|---|---|
| **Tài sản** | Partner reports, ACL/ownership, API keys, session, export jobs, audit |
| **Vấn đề** | Credential bị dùng làm principal ID; lifecycle key ảnh hưởng quyền; namespace chủ thể mơ hồ |
| **Bất biến** | Một principal có thể có nhiều credential; revoke K1 không sửa ownership P; thiếu AuthZ không thực thi |
| **Phương án A** | Tiếp tục dùng API key làm principal; viết script di chuyển ACL mỗi lần rotate |
| **Phương án B** | Tách `Principal`, `Credential`, `Membership/Grants`, `PolicyDecision`; mapping có namespace và lifecycle |
| **Phương án C** | Mọi credential đều là một principal mới, không có identity ổn định giữa rotation |
| **Quyết định minh họa** | Chọn B; thiết kế credential reference riêng và scope giao với policy principal |
| **Lý do** | Hỗ trợ rotation/revocation và audit liên tục, giảm quyền sai khi migrate, làm rõ AuthN/AuthZ |
| **Kiểm soát API** | Verify secret/token/issuer/audience; resolve principal; policy action/resource/tenant |
| **Kiểm soát workload** | mTLS/workload principal riêng; worker scope; DB/storage/IAM ít quyền |
| **Vòng đời** | Issue/activate/rotate/revoke credential; disable principal; unlink identity có phê duyệt |
| **Fail secure** | Invalid issuer, unknown subject, revoked key, policy `UNKNOWN/ERROR` → không thực thi |
| **Đánh đổi** | Thêm schema/lookup/cache và migration; cần quản lý độ trễ thu hồi và các phiên đã cấp |
| **Bằng chứng** | Key rotation tests, cross-issuer collision, wrong audience, cross-tenant, compromised key, worker bypass |
| **Rủi ro còn lại** | IdP/CA compromise, account linking sai, credential rò ở client, policy bug, global admin |
| **Owner** | Identity/IAM, Partner API, data, security, SRE và chủ nghiệp vụ |
| **Điều kiện review lại** | Thêm IdP/federation, tăng yêu cầu revoke, nhiều tenant, workload isolation hoặc change compliance |

**Phương án B không yêu cầu một mô hình database duy nhất.** Có thể lưu principal/credential trong IdP hoặc hệ thống IAM, dùng internal ID mapping và token self-contained với cache theo thiết kế. Điều cần chứng minh là **sự phân biệt ngữ nghĩa và vòng đời**, không phải số bảng hay số microservice.

### 25.1. Kế hoạch migration có kiểm soát

1. Kiểm kê những nơi đang dùng raw credential làm khóa: owner, ACL, cache, audit, job, event, billing.
2. Tạo principal ID ổn định cho mỗi integration/account theo nguồn đã xác minh.
3. Tạo ánh xạ từ credential record cũ sang principal đúng, bảo vệ bí mật và duplicate.
4. Chuyển chính sách/ACL sang principal ID bằng phép đối chiếu; không tự copy role ngoài phạm vi.
5. Hỗ trợ cả đường cũ/mới trong **khoảng migration được bảo vệ và có hạn**, không chấp nhận key revoked.
6. Kiểm tra cache, audit, worker job đang chờ và dữ liệu theo tenant; không để subject trùng namespace.
7. Thu hồi key/đường cũ và loại bypass trước khi công bố migration hoàn tất.
8. Có kế hoạch rollback không khôi phục credential đã bị thu hồi vì sự cố.

**Đường tương thích không được thành backdoor.** Nếu một adapter legacy vẫn nhận raw key và bỏ issuer/scope check, đường đó có thể phục hồi toàn bộ lỗi ban đầu dù API mới đã thiết kế đúng.

## 26. Bài tập thực hành: thiết kế lại một identity flow nhiều tenant

Xem hệ thống:

```text
Browser -> Gateway -> Document API -> Document DB
                           |
Partner API (API key) -----+
                           +-> Export Queue -> Worker -> Result Storage

Employee VPN -> Support Tool -> Internal Document API
CI/CD -> IAM, IdP configuration, certificate issuer
```

Các điều kiện hiện tại:

1. Partner API dùng API key làm `principal_id` và khóa sở hữu tài liệu. Khi rotate key phải đổi owner các bản ghi.
2. API decode JWT rồi lấy `sub` mà chưa kiểm tra `aud`; nhiều issuer có thể phát `sub=42`.
3. User A có quyền trên tenant A nhưng thay `documentId` thành B vẫn được xem vì API chỉ kiểm tra `isAuthenticated`.
4. Gateway tin `X-User-Id` từ client, chuyển nguyên giá trị tới backend.
5. Worker nhận message chứa access token của user, `tenantId` và `authorized=true`; job có thể chờ nhiều giờ.
6. Support Tool dùng `isEmployee` để xem toàn bộ dữ liệu, không có ticket scope.
7. Service account của worker dùng cùng certificate và DB role với một service quản trị.
8. Khi một API key bị lộ, đội ngũ xóa key cũ trong bảng nhưng token/session đã phát từ key vẫn có thể sống tới khi hết hạn.
9. Nhóm phát hành credential có thể tự sửa role admin mà không qua review.
10. Audit ghi raw API key và chỉ có `userId`, không ghi issuer, actor gốc hoặc credential reference.
11. Cache permission theo `sub`, không phân biệt issuer/action/resource/tenant.
12. Khi IdP không sẵn sàng, backend dùng `userId` từ query làm principal tạm để giữ uptime.

### Nhiệm vụ

1. Phân biệt **principal, credential, session, role, permission, delegated actor** trong tất cả các đường.
2. Đề xuất mô hình logic `Principal → Credentials`, `Principal → TenantMembership`, `Principal → ResourceGrants` và `Credential → Scope/Lifecycle`. Chỉ ra owner của mỗi loại dữ liệu.
3. Viết quy trình kiểm tra access token: issuer, audience, thời hạn, chữ ký/key trust, loại token, trạng thái principal và scope.
4. Thiết kế principal ID có namespace để token `sub=42` ở hai issuer không va chạm hoặc tự liên kết account.
5. Đề xuất schema/API phát K2 cho integration P, thu hồi K1 nhưng giữ ownership, audit và scope của P.
6. Phân biệt workload identity của API, worker, support tool và deploy bot; giới hạn IAM/DB/storage cho từng principal.
7. Thiết kế luồng job không chuyển token user sống dài, có job reference, quyền enqueue/execute/download và TTL/revocation.
8. Viết policy `document.read`, `document.export`, `document.manage_grants` theo subject–action–resource–context và nguồn metadata.
9. Thiết kế support impersonation có actor gốc, ticket, scope, expiry và audit; không dùng `isEmployee=true` như quyền chung.
10. Viết tối thiểu tám kiểm thử phủ định về wrong audience, wrong issuer, revoked key, trùng sub, đổi tenant, giả header, job replay, principal disabled, kèm bằng chứng side effect.
11. Viết một kịch bản incident response cho API key K1 bị lộ: thu hồi, session/token phát sinh, key K2, audit, ảnh hưởng quyền và dữ liệu.
12. Soạn ADR về lựa chọn thiết kế, trade-off hiệu năng/cache, vận hành rotation và rủi ro còn lại.

### Gợi ý hướng giải

- **Tách vòng đời:** Principal P độc lập với key K1/K2; permissions/grants gắn với P và tenant/resource, credential có thời hạn/scope/revocation riêng.
- **Xác thực nghiêm ngặt:** Không tạo `VerifiedPrincipal` từ claim decode chưa verify hoặc header client tự khai.
- **Không gộp namespace:** Cùng một chuỗi `sub` không chứng minh cùng người giữa hai issuer.
- **Quyền theo tài nguyên:** Token hợp lệ cho API không mặc định được đọc tài liệu B; cần PEP và nguồn metadata đáng tin.
- **Workload riêng:** Worker có credential/service role phục vụ đúng job, không thừa hưởng account quản trị.
- **Job có authority:** Một task được ủy quyền cụ thể có scope/hạn, không phải `authorized:true` trong message hoặc bearer token user sống dài.
- **Khả dụng có giới hạn:** IdP timeout không hợp thức hóa input tự khai; có thể dùng kết quả đã xác minh và còn hiệu lực theo chính sách.
- **Audit an toàn:** Ghi principal, issuer/trust domain, credential reference, actor/workload, action, resource và outcome; không ghi raw credential.
- **Incident response:** Phân biệt revoke credential, session, token, delegation và disable principal; không cho credential mới tự nâng quyền.
- **Bằng chứng thực:** Sau yêu cầu bị từ chối, không có tài liệu trả về, job mới, object mới, grant hoặc thay đổi IAM ngoài scope.

**Câu hỏi mở:** Nếu user có passkey hợp lệ, access token đúng audience và kết nối HTTPS an toàn, liệu họ có tự được phép xóa báo cáo của tenant khác? **Không.** Các bằng chứng này giúp hệ thống nhận diện principal và bảo vệ kênh, nhưng hành động `report.delete` trên resource cụ thể vẫn cần authorization, điều kiện trạng thái và cơ chế thực thi tương ứng.

## 27. Checklist kiến trúc: principal không đồng nghĩa credential

- [ ] Đã liệt kê tất cả principal: user, integration, workload, service account, support actor, admin, CI/CD và đối tác?
- [ ] Principal ID có namespace/trust domain rõ, không tự gộp `sub` trùng từ issuer/realm khác?
- [ ] Có định danh ổn định phù hợp cho ownership, ACL và audit, không dùng raw API key/password/cert serial làm khóa sở hữu?
- [ ] Credential có ID/reference riêng, loại, nguồn phát hành, trạng thái, phạm vi và thời hạn rõ?
- [ ] Credential rotation/revocation không làm mất ownership hoặc vô tình cấp quyền mới cho principal?
- [ ] Phân biệt disable credential, disable principal, revoke session, revoke access/refresh token và revoke membership?
- [ ] Có cơ chế xử lý token/session phát sinh từ credential đã bị lộ hoặc thu hồi theo mức rủi ro?
- [ ] Token được xác minh chữ ký/key trust, issuer, audience, hiệu lực và loại token theo giao thức?
- [ ] ID token không bị dùng tùy tiện như access token cho API khác audience?
- [ ] Hệ thống không tin JWT claims, `X-User-Id`, `role=admin` hoặc `asUser` khi chưa có nguồn xác minh?
- [ ] Trường `sub`, email, username và tenant được giải đúng namespace, không tự linked account theo thuộc tính dễ đổi?
- [ ] Quy trình liên kết/hủy liên kết account và đăng ký/thay authenticator có kiểm tra quyền và dấu vết?
- [ ] Password verifier được bảo vệ bằng phương án phù hợp; không lưu plaintext password hoặc dùng hash làm ID?
- [ ] Authenticator/passkey/device và account recovery có chính sách tương ứng mức rủi ro?
- [ ] Session/cookie/token có scope, expiry, storage và chính sách chống lộ/replay phù hợp?
- [ ] Refresh token rotation và access token scope không tự cho phép tăng quyền vượt grant?
- [ ] API key có entropy phù hợp, verifier an toàn, scope tối thiểu, lifecycle và audit reference không bí mật?
- [ ] Bearer token/key không được đưa vào URL/log/queue/trace hay bản sao dữ liệu không cần?
- [ ] Với PoP/key-bound credential, bên nhận xác minh đúng binding và không giả định private key không thể bị lộ?
- [ ] Workload principal được tách theo môi trường/nhiệm vụ và chỉ có runtime role cần thiết?
- [ ] mTLS/certificate xác thực đúng peer identity nhưng không thay application authorization?
- [ ] CI/CD/deploy bot không cấp quyền IAM/PKI hoặc dữ liệu không cần cho runtime?
- [ ] End-user, calling workload, human actor và delegated subject được tách ở mỗi hop?
- [ ] Mọi delegation có nguồn cấp, action/resource scope, thời hạn, trạng thái và audit rõ?
- [ ] Support impersonation giữ actor gốc và ticket/purpose; không có `isEmployee` toàn quyền?
- [ ] Tenant membership/role và quyền đối với resource lấy từ nguồn có thẩm quyền, không từ path/body tự khai?
- [ ] Credential scope và principal permission đều được xét; không mở rộng quyền hẹp của token theo role account?
- [ ] PEP kiểm tra subject–action–resource–context cho API, worker, download, storage và đường admin?
- [ ] Đã xác định trường hợp credential/session hợp lệ nhưng policy `DENY` và chứng minh không có side effect?
- [ ] Cache identity và cache AuthZ được tách, có namespace, hạn dùng và cơ chế invalidation/revoke?
- [ ] Job bất đồng bộ có identity/authority riêng theo create, execute và download; không tin `authorized:true`?
- [ ] Token/credential lifecycle có owner, phát hành, rotation, revoke, incident response và decommission?
- [ ] IdP, CA, trust store, account mapping và quyền issuer admin được bảo vệ, review và giám sát?
- [ ] Khi verify fail, unknown principal, wrong audience hoặc `DENY/UNKNOWN/ERROR`, không fallback sang admin/guest có quyền rộng?
- [ ] Audit gắn principal và credential reference cùng actor/action/resource/outcome; không chứa raw secret?
- [ ] Đã thử wrong issuer, wrong audience, trùng subject, key revoked, cross-tenant, session stale, worker bypass và account linking?
- [ ] Test xác minh trạng thái DB/queue/storage/IAM thực tế, không chỉ mã HTTP hoặc kết quả từ thư viện AuthN?
- [ ] ADR có owner, trust boundary, identity lifecycle, trade-off, bằng chứng và rủi ro còn lại?

## 28. Tổng kết: danh tính bền vững, bằng chứng có vòng đời, quyền theo ngữ cảnh

Một mô hình identity tốt không cần dùng cùng một chuỗi cho account, token, API key, owner, session và role. Ngược lại, hệ thống nên **diễn đạt rõ quan hệ** giữa chúng:

```text
Credential / Authenticator
     -> được xác minh theo giao thức và nguồn tin cậy
     -> xác lập Principal trong đúng namespace
     -> kết hợp scope/grant và trạng thái hiện hành
     -> policy xét Subject + Action + Resource + Context
     -> PEP thực thi bằng quyền hạ tầng ít nhất cần thiết
```

Một principal có thể có nhiều credential; một credential có thể có phạm vi hẹp hơn quyền rộng của principal; một principal được nhận diện thành công vẫn có thể **không được phép** thực hiện hành động cụ thể. Đổi credential không cần đổi identity, và thu hồi credential **không tự bảo đảm** mọi session, token, delegation và quyền đã phát sinh đều bị thu hồi.

Đây là cơ sở cho các nguyên tắc secure design:

1. **Least privilege:** Credential, principal và runtime role có những phạm vi giới hạn riêng, không tự hợp thành toàn quyền.
2. **Secure defaults:** Thiếu nguồn xác minh, sai issuer/audience, credential revoked hoặc account không rõ trạng thái thì không cấp identity có thẩm quyền.
3. **Defense in depth:** Xác thực, phân quyền tài nguyên, bảo vệ kênh, quyền DB/storage/IAM và kiểm soát control plane bổ sung cho nhau.
4. **Fail secure:** Không sử dụng header, private IP hoặc `system-admin` mặc định để bù cho một sự cố AuthN/AuthZ.
5. **Complete mediation và non-bypassability:** Các đường API, worker, support, download và admin phải thực thi quyền thích hợp thay vì chỉ tin credential ở gateway.
6. **Attack surface reduction:** Cấp ít credential sống dài, ít scope, ít bản sao secret, ít đường ghi IAM và ít token trong log/queue.

**Điểm cần nhớ:** *Principal* là **chủ thể bảo mật được nhận diện trong một miền tin cậy**; *credential* là **bằng chứng hoặc khả năng truy cập được phát theo một giao thức, có vòng đời và phạm vi riêng**. Xác minh đúng credential mới chỉ giúp thiết lập đúng principal hoặc capability. **Quyền thực hiện action trên resource phải được kiểm tra riêng**, với nguồn thuộc tính đáng tin, cơ chế thu hồi, giới hạn ủy nhiệm và enforcement tại điểm sử dụng. Khi có thể xoay hoặc thu hồi một credential mà không đánh mất ownership, không nhầm principal, không tạo superuser và không bỏ qua audit, identity design đã tiến gần tới một kiến trúc an toàn, có thể bảo trì và kiểm chứng.
