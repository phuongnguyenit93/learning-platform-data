# Refresh token authorization: Kiểm soát quyền khi dùng refresh token

Trong các hệ thống sử dụng OAuth 2.0 hoặc cơ chế phiên tương tự, **access token** thường chỉ sống trong thời gian ngắn. Khi access token hết hạn, ứng dụng có thể dùng **refresh token** để yêu cầu một access token mới mà không bắt người dùng đăng nhập lại ở mỗi request. Cơ chế này cải thiện trải nghiệm, nhưng cũng tạo ra một đường duy trì phiên lâu dài. Nếu refresh token bị đánh cắp, bị dùng sai client hoặc tiếp tục hoạt động sau khi quyền bị thu hồi, kẻ tấn công có thể duy trì khả năng truy cập lâu hơn dự kiến.

**Refresh token authorization** là tập hợp các kiểm tra ở **authorization server** nhằm quyết định một refresh token có còn được phép đổi lấy token mới hay không, token mới được mang quyền gì, cho client, tenant và tài nguyên nào, và refresh token cũ phải được xử lý ra sao. Đây là bài học thuộc chương **Session và token** của mô-đun `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung gắn với phân quyền theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, RBAC, ABAC, quyền theo đối tượng/tenant, kiểm soát tại server, quản lý policy, audit và kiểm thử lỗ hổng truy cập.

Nguyên tắc xuyên suốt: **sở hữu refresh token hợp lệ không đồng nghĩa với được phép thực hiện mọi hành động trên tài nguyên**. Refresh token cho phép yêu cầu cấp token mới trong phạm vi một grant/session còn hiệu lực; resource server vẫn phải kiểm tra quyền thực tế đối với từng thao tác.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò và sự khác nhau giữa access token, refresh token, phiên đăng nhập, OAuth grant và quyết định cấp quyền truy cập tài nguyên.
2. Xác định các điều kiện server phải kiểm tra trước khi đổi refresh token: client, subject, grant, tenant, scope, audience, thời hạn, ngữ cảnh và chính sách.
3. Thiết kế **refresh token rotation**, phát hiện replay, thu hồi cả token family và xử lý request đồng thời.
4. Phân tích ảnh hưởng của việc thay đổi role, ACL hoặc chính sách ABAC đến quyền được cấp trong access token mới.
5. Áp dụng cách lưu trữ, audit, giám sát và kiểm thử để hạn chế rò rỉ token, leo thang đặc quyền và truy cập chéo tenant.

## 1. Refresh token thực hiện nhiệm vụ gì?

### 1.1. Phân biệt các khái niệm

| Thành phần | Được dùng để làm gì? | Điều cần nhớ về phân quyền |
| --- | --- | --- |
| **Phiên đăng nhập (session)** | Theo dõi trạng thái đăng nhập, thiết bị, thời hạn và điều kiện bảo mật | Phiên còn tồn tại không tự chứng minh user được thao tác trên tài nguyên |
| **Access token** | Trình cho API/resource server để gọi một số tài nguyên, hành động trong thời hạn giới hạn | Phải kiểm tra issuer, audience, hạn dùng và quyền cụ thể của request |
| **Refresh token** | Trình cho authorization server/token endpoint để xin token mới | Không dùng như bearer credential truy cập API nghiệp vụ |
| **OAuth grant** | Ghi nhận việc client được ủy quyền truy cập một tập scope/resource cho subject | Token mới không được vượt phạm vi grant còn hợp lệ |
| **Role/ACL/policy** | Quy định quyền thực tế của subject trên đối tượng/tenant/ngữ cảnh | Có thể thay đổi giữa hai lần refresh; không lấy quyết định cũ làm chân lý vĩnh viễn |

Ví dụ user `u_42` đăng nhập ứng dụng quản lý dự án thuộc tenant `t_acme`. Client nhận:

```text
access_token:
  dùng để gọi API trong audience=project-api
  scope="project:read document:update"
  thời hạn 10 phút (chỉ là ví dụ)

refresh_token:
  chỉ gửi đến token endpoint của authorization server
  thuộc grant của user u_42, client web-bff, tenant t_acme
  có thể bị thu hồi, luân chuyển và hết hạn độc lập
```

Nếu access token hết hạn sau 10 phút, client có thể gửi refresh token đến token endpoint. Nhưng nếu trong 10 phút đó admin đã thu hồi quyền `project_editor` của user, authorization server cần phát hành token mới theo **quyền và grant còn được cho phép tại thời điểm refresh**. Resource server cũng phải kiểm tra phân quyền theo yêu cầu hiện tại.

### 1.2. Xác thực và phân quyền ở hai điểm khác nhau

1. **Khi refresh:** authorization server xác minh token đã phát hành, client hoặc khóa nắm giữ hợp lệ, grant còn hiệu lực, subject/session vẫn được phép tiếp tục, và quyền được yêu cầu không vượt giới hạn.
2. **Khi gọi API:** resource server xác minh access token và quyết định hành động cụ thể có được phép trên tài nguyên, tenant và ngữ cảnh hiện tại hay không.

Hai quyết định này có mục đích khác nhau. Token endpoint có thể cấp scope `document:update` theo một grant còn hiệu lực, nhưng API vẫn từ chối `PATCH /documents/doc_17` nếu tài liệu đã khóa, không thuộc tenant hoặc subject không còn role thích hợp. Ngược lại, từ chối refresh không tự làm các access token đã phát hành trước đó hết hiệu lực ngay nếu chúng còn thời hạn và hệ thống không có cơ chế thu hồi/introspection hoặc kiểm tra quyền động.

## 2. Luồng refresh token có kiểm soát

Ví dụ request OAuth 2.0 cơ bản:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh_token_value>
```

Ví dụ này chỉ minh họa cấu trúc. Trong triển khai thực tế, token endpoint phải đi qua HTTPS, áp dụng **client authentication** nếu là confidential client, hoặc kiểm tra ràng buộc sender/rotation phù hợp nếu là public client. Không bao giờ cho refresh token xuất hiện trong query string, URL, analytics hoặc log request thô.

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant DB as Grant/Token store
    participant PDP as Policy / Identity state
    participant RS as Resource server

    C->>AS: POST token (grant_type=refresh_token)
    AS->>AS: Xác minh client, TLS, holder proof nếu có
    AS->>DB: Tra token, kiểm tra trạng thái/rotation
    AS->>PDP: Kiểm tra grant, subject, tenant, scope, policy
    alt Token, grant và ngữ cảnh hợp lệ
        AS->>DB: Transaction: consume token cũ, lưu token mới, audit
        DB-->>AS: Commit thành công
        AS-->>C: Access token mới + refresh token mới nếu rotation
        C->>RS: Request với access token mới
        RS->>RS: Xác minh token và authorize action/resource
        RS-->>C: Kết quả API
    else Không hợp lệ hoặc bị thu hồi
        AS-->>C: invalid_grant hoặc lỗi tương ứng
    end
```

Không nên phát access token mới trước khi server đã xác minh và commit trạng thái refresh token theo cơ chế bảo vệ đã chọn. Nếu một bước thất bại, không trả token như thể đã refresh thành công.

### 2.1. Checklist quyết định ở token endpoint

| Câu hỏi | Ý nghĩa | Kết quả khi không đạt |
| --- | --- | --- |
| Refresh token có tồn tại và còn hiệu lực? | Kiểm tra token đã cấp, hạn dùng, trạng thái active/revoked/used | Từ chối; không phát token mới |
| Client có đúng client được gắn với grant? | Tránh client B đổi token của client A | Từ chối theo `invalid_grant` hoặc lỗi xác thực client thích hợp |
| Client có chứng minh đúng bí mật/khóa ràng buộc? | Kiểm tra confidential client hoặc sender-constrained proof | Từ chối; không bỏ qua kiểm tra |
| Grant/phiên và subject còn hợp lệ? | Logout, admin revoke, user bị disable, session timeout | Từ chối hoặc yêu cầu đăng nhập lại |
| Tenant và resource audience còn được phép? | Không cho refresh chuyển sang tenant hoặc API không thuộc grant | Từ chối hoặc giới hạn về tập đã được phép |
| Scope được yêu cầu có nằm trong grant hiện có? | Ngăn xin thêm `admin` hoặc quyền mới | Từ chối yêu cầu vượt grant |
| Chính sách hiện hành cho phép tiếp tục? | Rủi ro, MFA, consent, vòng đời phiên, quản trị tổ chức | Từ chối, yêu cầu tương tác/step-up khi phù hợp |
| Token có bị dùng lại sau rotation? | Phát hiện replay có thể do lộ token | Xử lý theo chính sách phát hiện reuse và thu hồi family |
| Thao tác có đồng thời với đổi quyền? | Tránh cấp token dựa trên snapshot quyền đã hết hiệu lực | Sử dụng cơ chế nhất quán/version phù hợp |

Chỉ dựa vào chữ ký của refresh token dạng JWT và trường `exp` **chưa đủ**: cần kiểm tra grant/session hoặc trạng thái thu hồi trên server. Nhiều hệ thống dùng refresh token **opaque ngẫu nhiên** với trạng thái lưu tại authorization server để thuận tiện rotation và revoke. Nếu sử dụng self-contained token, thiết kế vẫn phải xử lý trạng thái đã dùng/thu hồi và replay; chữ ký không giải quyết các vấn đề này.

## 3. Scope, audience và tenant: Refresh không làm tăng quyền

### 3.1. Không nâng scope vượt grant ban đầu

Giả sử một OAuth grant đã cấp:

```text
subject:      user:u_42
client:       web-bff
tenant:       t_acme
audience:     project-api
scopes:       [project:read, document:update]
```

Khi refresh, client có thể yêu cầu giữ nguyên hoặc **thu hẹp scope** trong phạm vi grant/chính sách đang có hiệu lực. Nếu gửi `scope=tenant:admin` mà grant không chứa quyền đó, server phải từ chối. Cũng không được âm thầm nâng scope vì người dùng vừa được thêm role cao hơn; quyền OAuth mới thường cần luồng cấp phép/chấp thuận tương ứng.

Điều này yêu cầu phân biệt:

- **Scope được ủy quyền cho client**: giới hạn trên mà client có thể dùng từ grant hiện tại.
- **Quyền hiệu lực của user**: RBAC/ABAC/ACL trên các tenant và tài nguyên ở thời điểm đánh giá.
- **Scope của access token mới**: không vượt grant; nếu policy đang có hiệu lực yêu cầu thu hẹp, có thể giảm scope hoặc từ chối refresh.

Có thể diễn đạt giới hạn trong ví dụ đơn giản:

```text
newAccessScopes ⊆ priorGrantScopes
newAccessScopes ⊆ scopesAllowedByCurrentPolicy
```

**Không dùng phép giao scope này làm thay thế phân quyền theo đối tượng.** Scope `document:update` chưa nói tài liệu nào được sửa. Khi thực hiện cập nhật, resource server vẫn kiểm tra `documentId`, chủ sở hữu, dự án, tenant và điều kiện ABAC.

### 3.2. Tránh chuyển tenant hoặc audience bằng refresh

Một người dùng có thể là thành viên của `t_acme` và `t_beta`, nhưng refresh token phát hành cho grant ở `t_acme` không nên mặc nhiên đổi thành access token cho `t_beta`. Tương tự, refresh token ràng buộc với `project-api` không thể tự xin quyền `billing-api` nếu grant không bao gồm resource đó.

Trong hệ thống đa tenant, lưu rõ `tenant_id` (hoặc tập tenant được phép nếu thiết kế grant hỗ trợ) và các audience/resource indicator tương ứng. Khi có nhu cầu chuyển tenant, server phải kiểm tra membership, chính sách và grant cho tenant đích. Nếu chuyển tenant đòi hỏi authorization mới, thực hiện luồng đó thay vì sử dụng refresh token làm đường tắt.

Ví dụ request đáng ngờ:

```json
{
  "grant_type": "refresh_token",
  "requested_tenant": "t_beta",
  "requested_scope": "tenant:owner",
  "requested_audience": "billing-api"
}
```

Các tên trường trên là ví dụ giao thức nội bộ, không phải bộ tham số mặc định của token endpoint OAuth. Server phải từ chối mọi ý định vượt grant hoặc chuyển phạm vi không được phê duyệt, dù client gửi đủ trường hay access token cũ từng có vai trò cao.

### 3.3. Quyền bị thu hồi giữa hai lần refresh

Một chuỗi điển hình:

```text
10:00 User có project_editor, nhận access token AT-1.
10:04 Admin thu hồi project_editor tại project:p_17.
10:05 Client gửi refresh token để xin AT-2.

Authorization server:
  - xác minh refresh token + client + grant;
  - tải thông tin quyền hiện tại theo yêu cầu nhất quán;
  - không đưa quyền project_editor đã thu hồi vào AT-2;
  - có thể giảm scope, từ chối refresh hoặc cấp AT-2 với
    scope còn hợp lệ, tùy hợp đồng ứng dụng và policy.

Resource server:
  - vẫn phải authorize mỗi thao tác theo tài nguyên cụ thể.
```

Một access token `AT-1` đã phát hành vẫn có thể chưa hết hạn. Nếu là JWT self-contained và resource server chỉ kiểm tra chữ ký/`exp`, việc thu hồi role có thể chưa tác động đến `AT-1`. Để đáp ứng yêu cầu thu hồi tức thời, cần cơ chế phù hợp như introspection/revocation, kiểm tra quyền động tại API, phiên bản quyền có hiệu lực hoặc access token có tuổi thọ rất ngắn kết hợp mức chấp nhận chậm thu hồi đã xác định. **Refresh token rotation không tự thu hồi access token cũ.**

## 4. Phát hành refresh token ban đầu: Ai được phép có token lâu dài?

Không phải mọi client hoặc mọi luồng OAuth đều cần refresh token. Authorization server nên quyết định dựa trên loại client, rủi ro, phạm vi yêu cầu, nhu cầu duy trì phiên và chính sách tổ chức.

| Mô hình client | Hướng quản lý thường dùng | Điều cần tránh |
| --- | --- | --- |
| Web backend/BFF (confidential client) | Lưu refresh token ở server, xác thực client tại token endpoint; browser chỉ giữ cookie phiên được bảo vệ | Gửi refresh token xuống HTML/JavaScript khi không cần |
| SPA chạy trong browser (public client) | Cân nhắc BFF; nếu giữ refresh token trong browser, áp dụng biện pháp bảo vệ phù hợp như rotation/sender constraint theo khả năng nền tảng | Lưu token dài hạn trong `localStorage` rồi giả định không thể bị XSS lấy cắp |
| Ứng dụng mobile/native (public client) | Authorization Code + PKCE; lưu token trong kho bảo mật do OS cung cấp, rotation/sender constraint khi khả dụng | Hardcode client secret vào ứng dụng phát hành đại trà |
| Service-to-service dùng client credentials | Thường yêu cầu access token mới bằng client authentication khi cần | Tự phát refresh token dài hạn cho client credentials nếu không có nhu cầu và chính sách rõ ràng |

Một **public client** không thể giữ một client secret chung thật sự bí mật như server. Những biện pháp như **refresh token rotation** hoặc **sender-constrained token** (ví dụ ràng buộc với khóa DPoP/mTLS khi phù hợp) giúp hạn chế replay của token bị lộ. Rotation và sender constraint giải quyết những rủi ro khác nhau; có thể kết hợp khi phù hợp với kiến trúc và chính sách.

Khi phát hành, xác định ít nhất: subject, client, grant ID/family ID, phạm vi và audience, tenant, thời gian tạo, hết hạn tuyệt đối, thời gian không hoạt động tối đa, phiên/thiết bị và chính sách thu hồi. Người dùng đăng xuất hoặc admin thu hồi phiên phải có tác dụng lên refresh grant tương ứng.

### 4.1. Lưu refresh token ở đâu?

- **Backend/BFF:** token nằm trong kho server có kiểm soát truy cập; cookie browser chỉ đại diện cho session. Cookie nên có `Secure`, `HttpOnly`, `SameSite` phù hợp, phạm vi `Domain/Path` tối thiểu, và cơ chế bảo vệ CSRF nếu endpoint dựa vào cookie.
- **Native/mobile:** sử dụng Keychain/Keystore hoặc cơ chế lưu bí mật của hệ điều hành; tránh log, clipboard, backup không được bảo vệ.
- **Browser JavaScript:** giảm tối đa thời gian/khả năng truy cập token từ script; XSS có thể đọc token hoặc gửi request với tư cách user. Nếu kiến trúc cho phép, BFF hạn chế việc browser trực tiếp nắm giữ refresh token.
- **Hạ tầng:** chỉ gửi qua TLS, không đưa trong URL/query, analytics, exception dump, request tracing hoặc crash report.

**Hash token tại kho server:** với refresh token opaque ngẫu nhiên có entropy cao (ví dụ ít nhất 256 bit), lưu giá trị băm/HMAC thay vì chuỗi token thô. Hash chỉ dùng để tra cứu/xác minh; vẫn cần giới hạn quyền đọc bảng, mã hóa dữ liệu nhạy cảm ở trạng thái nghỉ, bảo vệ khóa HMAC nếu sử dụng và không ghi nguyên token vào log.

## 5. Refresh token rotation và phát hiện reuse

**Refresh token rotation** có nghĩa là một refresh token chỉ được dùng thành công một lần: khi refresh, server đánh dấu token cũ đã sử dụng và trả token mới thuộc cùng **token family/grant**. Token mới tiếp tục bị ràng buộc bởi subject, client, tenant, audience và phạm vi grant.

```mermaid
flowchart TD
    A[RT-1 active] --> B[Client refresh hợp lệ]
    B --> C[Transaction: RT-1 used, RT-2 active]
    C --> D[Client nhận AT-2 và RT-2]
    D --> E[Client dùng RT-2 lần tiếp theo]
    C --> F{Ai đó dùng lại RT-1?}
    F -- Có --> G[Phát hiện reuse/replay]
    G --> H[Thu hồi token family và audit]
    H --> I[Yêu cầu xác thực/cấp phép lại]
```

| Trạng thái token | Có thể refresh? | Ý nghĩa |
| --- | --- | --- |
| `active` và chưa hết hạn | Có, nếu client/grant/context hợp lệ | Sau thành công phải chuyển thành `used` |
| `used` | Không | Gửi lại có thể là replay, mất response hoặc request đồng thời |
| `revoked` | Không | Logout, xử lý sự cố, admin revoke hoặc chính sách |
| `expired` | Không | Vượt thời hạn của token/grant/session |

### 5.1. Vì sao cần token family?

Nếu RT-1 bị lộ, client hợp lệ có thể đã đổi RT-1 thành RT-2, còn kẻ tấn công giữ RT-1. Khi RT-1 xuất hiện lần nữa, authorization server nhận diện reuse. Vì server không luôn phân biệt được đâu là client thật và đâu là kẻ tấn công, biện pháp phổ biến là **thu hồi toàn bộ family** để chặn khả năng tiếp tục sử dụng RT-2 hoặc các token kế tiếp, rồi yêu cầu đăng nhập lại.

Một family thường gắn với một lần cấp phép/client/phiên thiết bị. Tránh thu hồi mọi phiên của người dùng nếu chính sách chỉ cần hủy một family; ngược lại, sự cố diện rộng có thể yêu cầu revoke toàn bộ phiên. Audit cần nêu rõ phạm vi đã thu hồi.

### 5.2. Race condition khi refresh đồng thời

Giả sử hai tab hoặc hai request trên cùng thiết bị cùng gửi RT-1:

```text
Request A: RT-1 -> thành công, RT-1 used, nhận RT-2.
Request B: RT-1 -> thấy used; cơ chế replay có thể revoke family.
```

Hai request đều xuất phát từ client hợp lệ nhưng có thể gây khóa phiên. Giải pháp ưu tiên là **serialize refresh ở client**, ví dụ một Promise/lock chia sẻ cho các request trong một BFF/ứng dụng. Nếu nhiều process cùng nắm phiên, cần phối hợp hoặc định tuyến thích hợp. Tránh retry refresh tự động khi chưa biết request trước đã commit hay chưa.

Một số hệ thống dùng khoảng chấp nhận lặp rất ngắn hoặc trả lại cùng kết quả đã được ghi trước đó; cách này đòi hỏi ràng buộc client/holder chặt chẽ, idempotency thực sự và đánh giá rủi ro replay. Không mặc định cho phép dùng lại RT-1 trong một grace period vì chính kẻ tấn công cũng có thể lợi dụng cửa sổ đó. Cần chọn rõ chính sách giữa **bảo mật replay** và **độ ổn định trước retry**.

### 5.3. Thu hồi, thời hạn tuyệt đối và thời hạn không hoạt động

Server nên quản lý riêng:

- **Absolute lifetime:** thời điểm muộn nhất grant/family được phép refresh, không tự kéo dài vô hạn vì mỗi lần rotation.
- **Idle timeout:** family hết hiệu lực nếu không có lần refresh hợp lệ trong khoảng thời gian quy định.
- **Token expiration:** hạn dùng của từng refresh token; không vượt giới hạn của grant.
- **Revocation:** có thể hủy do logout, đổi mật khẩu/chính sách, user bị disable, admin điều tra hoặc phát hiện replay.

Một refresh token mới phải bị giới hạn bởi các mốc này. Không tạo token mới có hiệu lực qua `grant.absolute_expires_at` bằng cách lấy `now + TTL` không giới hạn.

## 6. Thiết kế trạng thái và transaction ở authorization server

### 6.1. Mô hình dữ liệu tối thiểu

Có thể tách **grant/family** và **các token đã phát hành**. Ví dụ SQL rút gọn:

```sql
CREATE TABLE refresh_grants (
    family_id           uuid PRIMARY KEY,
    subject_id          text NOT NULL,
    client_id           text NOT NULL,
    tenant_id           text NOT NULL,
    allowed_scopes      text[] NOT NULL,
    allowed_audiences   text[] NOT NULL,
    holder_key_id       text,
    absolute_expires_at timestamptz NOT NULL,
    idle_expires_at     timestamptz NOT NULL,
    revoked_at          timestamptz,
    revoke_reason       text,
    revision            bigint NOT NULL DEFAULT 1
);

CREATE TABLE refresh_token_instances (
    id           uuid PRIMARY KEY,
    family_id    uuid NOT NULL REFERENCES refresh_grants(family_id),
    token_digest text NOT NULL UNIQUE,
    status       text NOT NULL
        CHECK (status IN ('active', 'used', 'revoked')),
    issued_at    timestamptz NOT NULL,
    expires_at   timestamptz NOT NULL,
    used_at      timestamptz
);

CREATE UNIQUE INDEX uq_active_refresh_per_family
    ON refresh_token_instances(family_id)
    WHERE status = 'active';
```

Đây là mô hình học thuật; production có thể cần thêm versioning, chỉ mục, khóa ngoại, phân vùng dữ liệu, trạng thái thiết bị và chính sách xóa lịch sử. Bảng token cũ có thể được giữ trong thời gian điều tra phù hợp để phát hiện reuse bằng digest; nếu xóa ngay mọi record của token đã dùng, server khó nhận biết token cũ thuộc family nào để xử lý replay.

Token gốc nên sinh bằng bộ tạo số ngẫu nhiên mật mã (`CSPRNG`), không dùng ID dễ đoán. Token digest có thể là HMAC với khóa bí mật trên token có entropy cao; so sánh/xử lý phải chống rò rỉ, và kho lưu trữ/khóa HMAC cần bảo vệ độc lập.

### 6.2. Mã giả kiểm tra và rotation

Ví dụ TypeScript sau minh họa quy tắc giao dịch. Những hàm như `verifyClientAndHolder`, `currentGrantPolicy` và `issueAccessToken` là giao diện giả định, phải được hiện thực an toàn theo kiến trúc thật:

```ts
async function refresh(request: RefreshRequest): Promise<TokenResponse> {
  // HTTP layer: chỉ nhận qua TLS, parse an toàn, rate-limit, không log token.
  const client = await verifyClientAndHolder(request);
  const digest = hmacTokenDigest(request.refreshToken);

  // Sinh token ngẫu nhiên mới trước giao dịch; chỉ phát sau khi commit.
  const nextSecret = randomOpaqueToken(32); // 32 bytes ngẫu nhiên.
  const nextDigest = hmacTokenDigest(nextSecret);

  const outcome = await db.transaction(async (tx) => {
    const record = await tx.refreshTokens.findByDigest(digest);
    if (!record) return { kind: "invalid" } as const;

    // Khóa theo family để serialize mọi rotation thuộc family này.
    const grant = await tx.refreshGrants.lockById(record.familyId);
    const token = await tx.refreshTokens.lockById(record.id);
    if (!grant || !token) return { kind: "invalid" } as const;

    // Token không được chuyển sang một client/tenant khác.
    // Client binding phải xác minh TRƯỚC quyết định reuse.
    if (grant.clientId !== client.id ||
        !verifyHolderBinding(grant, client)) {
      await tx.audit.appendRejected(grant, "client_binding_mismatch");
      return { kind: "invalid" } as const;
    }

    if (grant.revokedAt) return { kind: "invalid" } as const;

    if (token.status === "used") {
      // Không throw ở đây: throw sẽ rollback cả thao tác revoke.
      await tx.refreshGrants.revoke(grant.familyId, "reuse_detected");
      await tx.refreshTokens.revokeActiveInFamily(grant.familyId);
      await tx.audit.appendReuseDetected(grant, token.id);
      return { kind: "replay" } as const;
    }

    const now = tx.databaseNow();
    if (token.status !== "active" ||
        token.expiresAt <= now ||
        grant.absoluteExpiresAt <= now ||
        grant.idleExpiresAt <= now) {
      await tx.audit.appendRejected(grant, "expired_or_revoked");
      return { kind: "invalid" } as const;
    }

    // Subject, tenant, resource audience, scopes, consent,
    // trạng thái phiên và policy được đọc/kiểm tra đủ nhất quán.
    const policy = await currentGrantPolicy(tx, grant, client, request);
    if (!policy.allowed) {
      await tx.audit.appendRejected(grant, policy.reason);
      return { kind: "invalid" } as const;
    }

    // Không bao giờ nâng scope/audience vượt grant.
    const scopes = intersect(
      grant.allowedScopes,
      policy.currentAllowedScopes,
      policy.requestedScopes
    );
    const audiences = intersect(
      grant.allowedAudiences,
      policy.currentAllowedAudiences
    );
    if (!policy.requestIsWithinGrant) {
      await tx.audit.appendRejected(grant, "scope_or_audience_escalation");
      return { kind: "invalid" } as const;
    }

    const nextRefreshExpiry = minTime(
      grant.absoluteExpiresAt,
      now.plus(policy.refreshIdleTtl)
    );
    if (nextRefreshExpiry <= now) {
      return { kind: "invalid" } as const;
    }

    await tx.refreshTokens.markUsed(token.id, now);
    await tx.refreshTokens.insert({
      familyId: grant.familyId, digest: nextDigest,
      status: "active", issuedAt: now, expiresAt: nextRefreshExpiry
    });
    await tx.refreshGrants.updateIdleExpiry(
      grant.familyId, nextRefreshExpiry
    );
    await tx.audit.appendRotated(grant, token.id);

    // Access token phản ánh grant và policy đã kiểm tra ở transaction.
    const access = await issueAccessToken({
      clientId: client.id, subjectId: grant.subjectId,
      tenantId: grant.tenantId, scopes, audiences,
      policyRevision: policy.revision
    });
    return { kind: "issued", access } as const;
  });

  if (outcome.kind !== "issued") {
    // OAuth error mapping có thể là invalid_grant; không lộ token tồn tại.
    throw new OAuthError("invalid_grant");
  }
  return { accessToken: outcome.access, refreshToken: nextSecret };
}
```

**Giới hạn cần hiểu:** mã giả ưu tiên minh họa atomic rotation, phát hiện replay và kiểm tra scope. Nó chưa xử lý mọi chi tiết của protocol (response type, client authentication method, proof DPoP/mTLS, giới hạn lifetime, crash recovery, consent, transaction isolation và lỗi ký token). Với transaction chứa mã ký access token, cần cân nhắc tác dụng phụ bên ngoài DB; chỉ trả token sau commit. Nếu tạo JWT đã ký trong transaction nhưng transaction rollback, JWT đó tuyệt đối không được trả cho client.

Ngoài ra, `currentGrantPolicy` phải kiểm tra scope được yêu cầu **hợp lệ**, không chỉ lấy giao của một yêu cầu vượt grant rồi trả token có vẻ thành công. Nếu policy yêu cầu scope bị thu hồi thì server có thể giảm quyền hoặc từ chối, theo hợp đồng ứng dụng. Với tenant, mọi truy vấn account, membership, role và resource phải áp dụng ranh giới tenant từ dữ kiện tin cậy.

### 6.3. Đồng thời, replay và phục hồi sau lỗi

| Tình huống | Hành vi mong muốn |
| --- | --- |
| Hai request dùng cùng token ở cùng thời điểm | Khóa/transaction cho phép nhiều nhất một lần rotation hợp lệ; request còn lại được xử lý theo reuse policy |
| Token cũ được dùng lại sau khi đã phát token mới | Nhận diện `used`, audit reuse, revoke family theo chính sách |
| Request không biết token đã tồn tại hay không | Phản hồi lỗi đồng nhất, không tiết lộ dữ liệu token/grant |
| DB commit thất bại | Không phát access/refresh token mới; không ghi nhận rotation thành công |
| Response bị mất sau commit | Client có thể phải xác thực lại; tránh retry mù quáng RT cũ |
| Authorization state thay đổi đồng thời | Kiểm soát isolation/revision và đánh giá trên dữ kiện đủ mới; không cấp token theo policy đã bị thay |
| Audit/transaction record lỗi | Với thao tác nhạy cảm, ưu tiên rollback để không tạo session mới thiếu dấu vết |
| Token endpoint quá tải | Rate limit/backpressure, trả lỗi phù hợp; tuyệt đối không mặc định phát token |

Đối với audit sự kiện **bị từ chối** trong một transaction bị rollback, cần ghi qua luồng quan sát riêng đáng tin cậy theo kiến trúc; không trông chờ dữ liệu bị rollback vẫn tồn tại. Ngược lại, sự kiện rotation thành công nên commit cùng trạng thái token hoặc qua transactional outbox để tránh có token active mà thiếu chứng cứ.

## 7. Ngữ cảnh ABAC, session và step-up authentication

Refresh có thể phụ thuộc nhiều yếu tố ngoài chữ ký token:

- User vừa đổi mật khẩu, bị khóa tài khoản hoặc bị admin yêu cầu đăng nhập lại.
- Session được tạo sau MFA đã quá lâu so với yêu cầu của hành động nhạy cảm.
- Thiết bị hoặc mạng trở nên không tin cậy; risk engine yêu cầu xác minh lại.
- Grant hết consent, điều kiện pháp lý/tổ chức thay đổi hoặc tenant đã ngừng hoạt động.
- Access scope chứa hành động quản trị nhưng policy yêu cầu authentication assurance cao hơn phiên hiện tại.

Với hành động như thay đổi phân quyền tenant, xuất dữ liệu lớn hoặc thao tác tài chính, ứng dụng có thể yêu cầu **step-up authentication** tại luồng tương tác trước khi cấp grant/quyền cao hơn. Refresh token không tự nâng mức MFA chỉ vì phiên trước đó đã từng qua MFA. Server cần nắm `auth_time`, `amr`/`acr` hoặc dữ kiện assurance đáng tin cậy khi chính sách sử dụng chúng.

Trong flow OAuth, token endpoint thường không phải nơi hoàn thành một tương tác MFA đầy đủ. Nếu policy yêu cầu người dùng xác thực lại, phản hồi lỗi phù hợp và chuyển client sang luồng authorization tương tác theo thiết kế hệ thống. Không được trả access token quyền cao khi điều kiện xác thực lại chưa hoàn thành.

## 8. Kiểm toán và giám sát refresh token

Các sự kiện quan trọng nên được quan sát:

| Sự kiện | Dữ kiện cần lưu | Mục đích |
| --- | --- | --- |
| `refresh_token.issued` | grant/family ID, subject/client, tenant, scope/audience, thời hạn | Điều tra phiên được phát hành |
| `refresh_token.rotated` | family ID, ID token cũ/mới hoặc ID tham chiếu, thời gian, request ID | Xác định chuỗi rotation |
| `refresh_token.rejected` | client/tenant nếu đã xác minh, reason code, request/trace ID | Phát hiện timeout, revoke, scope escalation |
| `refresh_token.reuse_detected` | family ID, token reference, thời gian, nguồn đã xác minh | Phát hiện token bị dùng lại |
| `refresh_token.family_revoked` | chủ thể thực hiện, nguyên nhân, phạm vi, thời điểm | Khẳng định trạng thái thu hồi |

**Không ghi giá trị refresh token, access token, cookie, client secret hoặc DPoP private key** trong log/audit. ID token nội bộ hoặc digest được giới hạn quyền đọc thường đủ để tương quan. Dữ liệu về IP/user-agent cần cân đối với chính sách dữ liệu cá nhân và không dùng làm bằng chứng danh tính độc lập.

Cảnh báo vận hành nên xem:

- Tỷ lệ `invalid_grant` hoặc `reuse_detected` tăng đột ngột theo client/tenant.
- Nhiều lần refresh bất thường từ các vùng mạng hoặc thiết bị khác nhau cho cùng family.
- Refresh sau logout/admin revoke hoặc sau khi subject bị disable.
- Tỷ lệ lỗi rotation transaction, độ trễ DB/authorization server và số lần refresh đồng thời của cùng một family.
- Token family sống quá dài, số phiên hoạt động bất thường hoặc access token có scope cao được phát sau thay đổi quyền.

Đừng kết luận ngay mỗi lần reuse là tấn công: request đồng thời, response mất trên mạng hoặc client retry sai cũng có thể gây hiện tượng này. Dù vậy, chính sách bảo vệ family phải nhất quán và các dấu hiệu cần được phân tích qua audit.

## 9. Kiểm thử refresh token authorization

Để xác minh, cần kiểm tra cả **kết quả token endpoint** lẫn **effective authorization** khi sử dụng access token mới tại API.

| Kịch bản kiểm thử | Kết quả mong đợi |
| --- | --- |
| Refresh token hợp lệ, đúng client/tenant/grant | Phát access token mới trong scope/audience được phép; rotation nếu áp dụng |
| Token chưa từng cấp hoặc bị sửa | Từ chối theo giao thức; không lộ token có tồn tại |
| Token hết hạn tuyệt đối hoặc idle timeout | Không refresh; yêu cầu xác thực/cấp phép lại theo chính sách |
| Token đã bị revoke do logout hoặc admin | Không phát token mới |
| Dùng token của client A tại client B | Từ chối ngay cả khi token còn thời hạn |
| Sai/mất holder proof của sender-constrained token | Từ chối; không bỏ qua binding |
| Xin thêm scope `tenant:admin` ngoài grant | Từ chối, không nâng quyền |
| Xin audience khác hoặc tenant khác | Từ chối nếu không nằm trong grant và chính sách |
| Admin thu hồi role trước refresh | Access token mới không mang quyền đã mất; API từ chối hành động không còn được phép |
| Admin thu hồi role sau khi access token cũ đã phát hành | API thực thi theo cam kết thu hồi của hệ thống; không giả định rotation đã hủy token cũ |
| Hai refresh đồng thời dùng RT-1 | Có tối đa một rotation thành công; request còn lại theo reuse/race policy |
| Kẻ tấn công replay RT-1 sau khi có RT-2 | Phát hiện reuse và revoke family nếu policy yêu cầu |
| DB lỗi trước commit hoặc ký token thất bại | Không phát hành token mới như thể thành công |
| Grant bị disable trong lúc refresh | Không cấp token dựa trên snapshot hết hiệu lực; sử dụng isolation/revision thích hợp |
| Session MFA không đáp ứng ngữ cảnh mới | Yêu cầu re-authentication/step-up; không tự nâng assurance |
| Refresh token bị gửi qua URL hoặc token xuất hiện trong log | Test phát hiện và chặn rò rỉ, bảo vệ audit |

### 9.1. Bài tập tình huống

Hệ thống có hai tenant `t_red` và `t_blue`. Người dùng `u_8` đăng nhập vào client `web-bff` và nhận refresh token RT-1 thuộc grant:

```text
subject: u_8
client:  web-bff
tenant:  t_red
aud:     project-api
scopes:  [project:read, document:update]
grant absolute expiration: 2026-12-01T00:00:00Z
rotation: enabled
```

Hãy xử lý các yêu cầu:

1. `web-bff` dùng RT-1 để refresh hợp lệ; server trả AT-2 và RT-2.
2. Một request khác dùng lại RT-1.
3. Client dùng RT-2 yêu cầu `tenant:owner` và audience `billing-api`.
4. Admin thu hồi `project_editor` của `u_8` trong dự án `p_17`, nhưng grant vẫn còn hiệu lực; client dùng refresh token hợp lệ tiếp theo.
5. Sau thời hạn tuyệt đối của grant, client tiếp tục refresh dù đã rotation nhiều lần.

**Đáp án tham khảo:** Yêu cầu 1 được phép nếu client, holder, subject, grant và policy hợp lệ; RT-1 chuyển thành `used`, RT-2 thành `active`. Yêu cầu 2 là reuse, cần xử lý theo chính sách, thông thường thu hồi family và yêu cầu đăng nhập lại; trong thực tế bước này khiến các request dùng RT-2 tiếp theo thất bại cho đến khi cấp grant mới. Để xem xét độc lập các tình huống 3–5, giả sử bước 2 xảy ra trên một bản sao của kịch bản hoặc không xảy ra. Yêu cầu 3 phải bị từ chối vì scope/audience vượt grant. Ở yêu cầu 4, token mới không được chứa quyền đã thu hồi; API `document:update` trên `p_17` phải từ chối nếu chính sách không còn cho phép. Yêu cầu 5 phải bị từ chối vì rotation không kéo dài `absolute_expires_at`.

## 10. Những nguyên tắc cần nhớ

Refresh token là **credential duy trì khả năng xin token mới trong phạm vi một grant/phiên**, không phải bằng chứng đủ để truy cập tài nguyên. Authorization server phải kiểm tra **đúng client, đúng chủ thể, đúng tenant/audience/scope, đúng ngữ cảnh và đúng trạng thái token/grant**. Sử dụng **rotation hoặc sender constraint** tùy mô hình client và chính sách, nhận diện replay, quản lý thời hạn và thu hồi có kiểm toán. Khi role hoặc policy đổi, token mới phải tuân theo trạng thái quyền còn hiệu lực; resource server vẫn chịu trách nhiệm kiểm tra phân quyền ở mỗi hành động, kể cả khi access token chưa hết hạn.
