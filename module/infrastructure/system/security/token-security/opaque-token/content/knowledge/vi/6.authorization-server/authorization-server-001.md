# Vai trò của Authorization Server trong OAuth 2.0

## 1. Authorization Server là gì và giải quyết bài toán nào?

Trong OAuth 2.0, **Authorization Server (AS)** là thành phần chịu trách nhiệm **cấp access token cho Client sau khi xác định những điều kiện cấp quyền cần thiết đã được đáp ứng**. Access token cho phép Client truy cập tài nguyên được bảo vệ tại **Resource Server (RS)** với phạm vi quyền và thời hạn mà hệ thống cho phép. Với các grant phù hợp, AS cũng có thể phát hành refresh token để Client xin access token mới.

Ví dụ một ứng dụng quản lý đơn hàng cần đọc dữ liệu từ `orders-api`. Thay vì trao thông tin đăng nhập của người dùng cho ứng dụng, OAuth 2.0 cho phép ứng dụng xin quyền thông qua AS. AS quản lý việc cấp quyền và phát hành token; `orders-api` tiếp nhận token, xác minh nó và quyết định liệu yêu cầu đọc đơn hàng cụ thể có được phép hay không.

Đây là một điểm phân tách trách nhiệm quan trọng:

- **AS quyết định việc có cấp token hay không, cấp cho Client nào, với điều kiện và phạm vi nào.** AS quản lý những thông tin cần thiết về token, authorization grant và khả năng thu hồi.
- **RS quyết định có chấp nhận token trong từng request hay không**, đồng thời thực thi quyền truy cập tài nguyên cụ thể.
- **Client sử dụng token trong phạm vi được cấp**, phải bảo vệ token và gửi nó đến đúng RS.
- **Resource Owner** (thường là người dùng) có thể cho phép ứng dụng truy cập tài nguyên của mình theo những luồng áp dụng; với `client_credentials` không có bước người dùng trực tiếp cấp quyền.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, AS đặc biệt quan trọng vì **opaque access token thường không mang thông tin mà RS có thể tự xác minh cục bộ**. AS có thể cung cấp **token introspection endpoint**, cho phép RS hỏi trạng thái và metadata của token theo OAuth 2.0 Token Introspection (RFC 7662). Vì vậy, cách AS quản lý token trực tiếp tác động đến **scope, audience, thời hạn, thu hồi, caching và độ ổn định của API**.

> **Trọng tâm:** AS là nơi có thẩm quyền **phát hành và quản lý token**; RS là nơi **xác minh và thực thi quyết định truy cập trên từng API request**. Một token hợp lệ không tự động cấp phép mọi thao tác trên mọi dữ liệu.

## 2. Bốn vai trò OAuth 2.0 và ranh giới tin cậy

| Vai trò | Trách nhiệm điển hình | Ví dụ trong hệ thống đơn hàng |
| --- | --- | --- |
| **Resource Owner** | Chủ thể có thể cấp quyền truy cập vào tài nguyên được bảo vệ | Người dùng muốn ứng dụng quản lý đơn hàng đọc dữ liệu của mình |
| **Client** | Ứng dụng đề nghị cấp quyền, lấy token và gọi API | Ứng dụng dashboard |
| **Authorization Server (AS)** | Kiểm tra điều kiện grant, xác thực các bên theo luồng áp dụng, cấp và quản lý token | `https://auth.example.test` |
| **Resource Server (RS)** | Bảo vệ API, xác minh token và kiểm tra quyền trên tài nguyên | `https://orders-api.example.test` |

AS và RS có thể nằm trong cùng sản phẩm hoặc triển khai tại các dịch vụ khác nhau. Chúng là **vai trò logic**, không phải yêu cầu “mỗi vai trò phải có một máy chủ”.

Không đồng nhất ba khái niệm:

1. **Authentication (xác thực):** xác minh chủ thể là ai. AS thường cần xác thực người dùng hoặc Client trong một số luồng; AS có thể ủy nhiệm bước xác thực người dùng cho một hệ thống danh tính khác.
2. **Authorization (ủy quyền):** xác định Client được cấp khả năng truy cập tài nguyên với giới hạn nào. Đây là vai trò trung tâm của OAuth 2.0 và AS.
3. **Resource authorization (phân quyền trên tài nguyên):** đánh giá yêu cầu cụ thể, ví dụ user A có được xem đơn hàng số 42 không. RS cần chính sách này ngay cả khi access token đã hợp lệ.

**OAuth 2.0 là framework ủy quyền, không tự nó là giao thức đăng nhập.** Nếu ứng dụng cần biết và xác thực danh tính người dùng để đăng nhập, **OpenID Connect (OIDC)** bổ sung giao thức và `ID token` phù hợp. Không dùng access token của API như bằng chứng đăng nhập thay cho ID token khi thiết kế OIDC.

## 3. Authorization Server thực hiện những chức năng nào?

AS có các trách nhiệm trải dài toàn bộ quá trình từ cấp quyền đến kết thúc vòng đời:

| Chức năng | Điều AS phải giải quyết | Điểm liên quan đến opaque token |
| --- | --- | --- |
| **Đăng ký và quản lý Client** | Nhận diện Client, cấu hình `redirect_uri`, phương thức xác thực Client và các quyền được phép yêu cầu | Liên kết opaque token với Client được cấp |
| **Kiểm tra grant** | Xác nhận loại grant, người dùng/quyền đã cấp, chính sách và điều kiện bảo mật | Không cấp token chỉ vì Client biết tên một scope |
| **Phát hành access token** | Sinh token an toàn và ràng buộc scope, audience, thời hạn, issuer, Client/chủ thể khi thích hợp | Sinh chuỗi opaque khó đoán và duy trì cách xác minh tin cậy |
| **Phát hành, quản lý refresh token** | Chỉ cấp khi chính sách cho phép, giới hạn vòng đời, hỗ trợ rotation/reuse detection | Refresh token không được gửi đến RS |
| **Introspection** | Trả lời câu hỏi token còn hoạt động không cho RS được phép hỏi | Endpoint trả `active` và metadata được phép công bố |
| **Thu hồi token/grant** | Vô hiệu hóa token hoặc quyền trước khi hết hạn | Introspection mới phản ánh thay đổi theo chính sách và độ trễ đồng bộ |
| **Quản trị chính sách** | Kiểm soát Client, scope, audience/resource, độ dài phiên, cấp và rút quyền | Hạn chế token được phát hành sai đích hoặc quá quyền |
| **Bảo mật, audit và vận hành** | Bảo vệ endpoint, bí mật, trạng thái, khóa nếu có; đo lỗi và latency | AS có thể nằm trên đường kiểm tra của nhiều request tại RS |

Một AS có thể triển khai thêm metadata discovery, dynamic client registration hoặc các cơ chế mở rộng khác. **Không phải mọi endpoint hoặc tính năng mở rộng đều bắt buộc trong mọi triển khai OAuth 2.0**.

## 4. Các endpoint của Authorization Server

Các endpoint có nhiệm vụ khác nhau. Việc phân biệt rõ giúp Client không gửi token hoặc bí mật đến sai nơi.

| Endpoint | Bên gọi điển hình | Công dụng | Lưu ý |
| --- | --- | --- | --- |
| **Authorization endpoint** | Trình duyệt/user agent theo luồng có người dùng | Bắt đầu authorization code flow, xác thực người dùng và xử lý cấp quyền khi cần | `state`, `redirect_uri` và PKCE phải được xử lý đúng |
| **Token endpoint** | Client | Đổi authorization code, refresh token hoặc grant tương ứng lấy token | Xác thực Client theo loại Client; bảo vệ bằng TLS |
| **Introspection endpoint** (RFC 7662) | RS hoặc bên được AS ủy quyền | Hỏi token còn hoạt động không và thuộc tính token | Bảo vệ và phân quyền bên introspect; `active: false` không tiết lộ nguyên nhân |
| **Revocation endpoint** (RFC 7009) | Client được cho phép | Yêu cầu AS chấm dứt hiệu lực token | Cần áp dụng chính sách cho các token liên quan |
| **Metadata endpoint** (RFC 8414, nếu có) | Client/RS | Công bố cấu hình OAuth Authorization Server | Chỉ tin metadata của issuer đã được cấu hình/xác minh |
| **JWKS endpoint** (nếu triển khai token ký/JWT) | RS/Client cần xác minh chữ ký | Công bố khóa công khai phục vụ verify | Không cần có chỉ vì AS phát hành opaque token |

Trong một luồng OAuth 2.0 thông thường, **Client không gọi introspection thay cho RS để tự chứng minh token có thể dùng trên mọi API**, và RS **không gọi token endpoint để tự gia hạn access token**. Chức năng gia hạn thuộc quá trình tương tác giữa Client và AS.

## 5. Ví dụ: Authorization Code Flow kết hợp PKCE

Một ứng dụng có người dùng tương tác muốn lấy quyền `orders.read` có thể sử dụng **Authorization Code + PKCE**. AS xử lý phần cấp quyền và phát hành token:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    U->>C: Chọn kết nối tài khoản
    C->>A: Redirect /authorize với state và code_challenge
    A->>U: Xác thực và hỏi cấp quyền khi cần
    U-->>A: Hoàn thành theo chính sách
    A-->>C: Redirect với authorization code và state
    C->>A: POST /token: code và code_verifier
    A->>A: Kiểm tra code, PKCE, Client và grant
    A-->>C: Access token và metadata, có thể có refresh token
    C->>R: GET /orders + Authorization: Bearer token
    R->>A: Introspection nếu access token opaque và RS dùng cơ chế này
    A-->>R: active, scope, aud, exp... khi được phép
    R->>R: Kiểm tra quyền trên tài nguyên
    R-->>C: Dữ liệu được phép hoặc lỗi phù hợp
```

**Bước 1 — Đề nghị cấp quyền:** Client chuyển người dùng đến authorization endpoint với `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state` và tham số PKCE phù hợp. AS kiểm tra Client, URI chuyển hướng, phạm vi được phép và các điều kiện khác.

**Bước 2 — Xác thực/đồng ý:** AS xác thực người dùng theo chính sách, có thể yêu cầu màn hình chấp thuận. Màn hình consent **không bắt buộc xuất hiện ở mọi request**: AS có thể áp dụng quyết định đã lưu, chính sách quản trị hoặc điều kiện khác. Điều này không có nghĩa Client tự cấp quyền.

**Bước 3 — Phát authorization code:** AS đưa code ngắn hạn về redirect URI được phép. Client kiểm tra `state` rồi gửi code và `code_verifier` đến token endpoint. PKCE giúp ngăn kẻ khác lợi dụng authorization code bị đánh cắp; AS xác minh mã thử thách tương ứng. Với confidential Client, AS còn xác thực Client theo cách đã đăng ký.

**Bước 4 — Phát token:** AS đánh giá lại điều kiện grant rồi phát access token. Token nên giới hạn theo phạm vi tối thiểu, đối tượng nhận và thời hạn phù hợp. AS có thể phát refresh token nếu chính sách và loại Client cho phép.

**Bước 5 — Gọi RS:** Client đưa access token vào `Authorization: Bearer ...` qua HTTPS. RS xác minh token và kiểm tra quyền dữ liệu; AS cung cấp thông tin introspection nếu kiến trúc sử dụng cách đó.

Một **authorization code không phải access token**; Client không dùng code để gọi RS. Client cũng không được giả định rằng có token sẽ có mọi quyền mà người dùng từng có trên hệ thống.

### Khi không có người dùng: Client Credentials

Với dịch vụ gọi dịch vụ bằng quyền của chính ứng dụng, Client có thể xin token bằng `grant_type=client_credentials`. AS xác thực Client, áp dụng chính sách và cấp access token đại diện quyền của Client. **Không có bước consent của người dùng** trong grant này và không nên tự gắn bừa danh tính người dùng vào token. Refresh token thường không dùng cho grant này; Client có thể yêu cầu access token mới bằng chính grant `client_credentials`.

## 6. AS phát hành opaque access token như thế nào?

**Opaque access token** là giá trị mà RS không thể dựa vào nội dung hiển thị để tự suy ra các claim và trạng thái. Một thiết kế phổ biến là AS tạo **chuỗi tham chiếu bí mật, có entropy cao**, lưu trạng thái/metadata tương ứng, rồi cấp chuỗi này cho Client.

Ví dụ phản hồi token endpoint (chỉ minh họa):

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_random_reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

Chuỗi `otk_example_random_reference` chỉ là placeholder; **không phải cấu trúc token chuẩn**. Tiền tố `otk_` không xác thực được token và không chứng minh token thuộc issuer nào. Trong hệ thống thật, AS phải dùng bộ sinh số ngẫu nhiên mật mã, bảo đảm token khó đoán và giới hạn thông tin mà token tiết lộ. Với bearer token, bất kỳ ai giữ token đều có thể sử dụng trong phạm vi nó cho phép nếu không có ràng buộc bên gửi bổ sung.

AS thường quản lý các thuộc tính như:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ minh họa |
| --- | --- | --- |
| **Token reference** | Tìm đúng bản ghi token bằng phương thức tra cứu an toàn | Khóa tra cứu nội bộ/fingerprint đã bảo vệ |
| **Issuer** | AS nào phát hành và chịu trách nhiệm? | `https://auth.example.test` |
| **Client** | Token cấp cho ứng dụng nào? | `orders-dashboard` |
| **Subject** (khi có) | Chủ thể nào liên quan? | `user-123` |
| **Scope** | Nhóm thao tác nào được phép? | `orders.read` |
| **Audience/resource** | RS nào được nhận token? | `https://orders-api.example.test` |
| **Expiration** | Token còn giá trị tới lúc nào? | `exp` hoặc thời điểm hết hạn nội bộ |
| **State/revocation** | Token hoặc grant đã bị chấm dứt chưa? | `revoked_at`, trạng thái phiên/grant |
| **Binding** (nếu có) | Token có ràng buộc với Client/khóa bên gửi không? | Cơ chế sender-constrained token |

Ví dụ **schema nội bộ giả định** tại AS:

```json
{
  "token_lookup_key": "protected-lookup-digest",
  "client_id": "orders-dashboard",
  "subject": "user-123",
  "issuer": "https://auth.example.test",
  "scope": ["orders.read"],
  "audience": ["https://orders-api.example.test"],
  "expires_at": "2026-12-05T03:00:00Z",
  "revoked_at": null,
  "grant_ref": "grant-42"
}
```

Đây không phải schema bắt buộc theo OAuth 2.0 hay RFC 7662. AS có thể dùng database, kho trạng thái phân tán hoặc cách lưu khác; token thô không nên xuất hiện trong log và telemetry. Nếu tạo fingerprint/token key để theo dõi, phải bảo đảm phương pháp tạo khóa, phân quyền kho lưu trữ và truy cập nội bộ phù hợp yêu cầu an toàn.

AS không được **phát access token cho bất kỳ scope hoặc audience nào chỉ vì Client tự đưa tên đó vào request**. Nó phải giới hạn theo quyền của Client, grant, người dùng và chính sách AS.

## 7. Token introspection: AS đóng vai trò nguồn trạng thái có thẩm quyền

Với opaque access token, RS thường xác minh token bằng **OAuth 2.0 Token Introspection (RFC 7662)**. RS gọi endpoint được cấu hình sẵn của AS bằng HTTPS và xác thực chính nó theo phương thức AS yêu cầu.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=otk_example_random_reference&token_type_hint=access_token
```

Nếu token còn hoạt động và RS được phép biết thông tin, AS có thể trả:

```json
{
  "active": true,
  "client_id": "orders-dashboard",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Nếu token không hoạt động đối với bên đang introspect, AS thường chỉ cần trả:

```json
{
  "active": false
}
```

Theo RFC 7662, **`active` là trường bắt buộc của phản hồi introspection thành công**; những trường như `scope`, `client_id`, `sub`, `aud`, `exp`, `iss` là thông tin phụ thuộc loại token và chính sách. AS phải bảo vệ introspection endpoint để tránh lộ thông tin token, giới hạn bên hỏi và dữ liệu được trả.

**`active: false` không nêu nguyên nhân chính xác.** Nó có thể biểu thị token không tồn tại, hết hạn, bị thu hồi hoặc không được phép coi là hoạt động trong ngữ cảnh truy vấn. RS không nên đoán lý do rồi trả dữ liệu nhạy cảm cho Client. AS có thể lưu nguyên nhân chi tiết trong audit nội bộ được bảo vệ.

Khi AS trả `HTTP 200` cùng `{"active": false}`, điều đó nghĩa là introspection xử lý thành công nhưng **token không hoạt động**. Trái lại, nếu endpoint timeout hoặc trả `5xx`, RS **chưa xác minh được token**; không được diễn giải lỗi hạ tầng thành `active: true`.

### Logic đánh giá trạng thái tại AS

Pseudocode để minh họa cách AS có thể đưa ra quyết định:

```text
function introspect(token, authenticated_caller, now):
    require authenticated_caller được phép introspect
    record = lookup_token_securely(token)

    if record không tồn tại:
        return { active: false }
    if token/grant/client đã bị thu hồi hoặc bị khóa theo chính sách:
        return { active: false }
    if record.not_before tồn tại và now < record.not_before:
        return { active: false }
    if now >= record.expires_at:
        return { active: false }
    if authenticated_caller không được phép biết token này hoạt động:
        return { active: false }

    return {
        active: true,
        ...metadata được phép tiết lộ cho caller
    }
```

Đây là mô hình minh họa; AS cần thực thi chính sách issuer, Client, grant, token type, tenant, audience và sender constraint khi áp dụng. **Định nghĩa của `active` và metadata được AS công bố phải thống nhất với hợp đồng bảo mật của RS**. Không giả định rằng `active: true` thay thế được kiểm tra audience, scope và quyền trên bản ghi của RS.

## 8. Scope và audience: AS giới hạn phạm vi quyền ngay khi cấp token

AS giúp thực thi nguyên tắc **đặc quyền tối thiểu** từ thời điểm token được phát hành:

| Ràng buộc | AS cần làm gì? | RS cần làm gì? |
| --- | --- | --- |
| **Scope** | Không cấp scope vượt quyền cho phép của Client/grant | Kiểm tra scope cho thao tác API, ví dụ `orders.read` |
| **Audience/resource** | Ràng buộc token tới RS dự kiến khi hệ thống hỗ trợ | Từ chối token cấp cho API khác |
| **Time** | Thiết lập lifetime có giới hạn, xử lý not-before/expiration | Không chấp nhận token quá hạn |
| **Client/subject** | Ghi lại chủ thể/Client phù hợp grant | Kiểm tra ngữ cảnh và phân quyền đối tượng |
| **Revocation** | Chấm dứt quyền và phản ánh trạng thái cho cơ chế xác minh | Nhận biết thay đổi theo TTL/cache/chính sách |

Ví dụ Client chỉ được cấp `orders.read` cho `orders-api`. Nếu Client yêu cầu cả `orders.write` hoặc muốn đổi audience sang `billing-api`, AS phải **đánh giá và giới hạn hoặc từ chối** theo chính sách. RFC 8707 mô tả Resource Indicators để Client chỉ rõ resource dự kiến khi AS hỗ trợ; cách AS diễn đạt audience cho RS có thể khác nhau giữa các sản phẩm.

Giả sử introspection trả `active: true`, `scope=orders.read` và audience đúng API. Khi Client gọi `GET /orders/42`, RS vẫn phải kiểm tra liệu người dùng hoặc Client có quyền xem đơn hàng 42 hay không. **Scope không thay thế quyền trên một bản ghi cụ thể.**

Nếu hợp đồng RS–AS yêu cầu audience bắt buộc mà phản hồi introspection thiếu `aud`, RS phải coi đó là **thiếu bằng chứng hợp lệ**, không tự ngầm hiểu token dùng được cho mọi RS. Các claim bắt buộc cần được thỏa thuận trước, không “mặc định mở quyền” khi metadata không đầy đủ.

## 9. AS quản lý thời hạn, gia hạn và thu hồi token

### 9.1. Thời hạn access token

AS chọn thời hạn dựa trên mức độ nhạy cảm, loại Client, yêu cầu trải nghiệm, mạng và chính sách hệ thống. Ví dụ access token sống 15 phút có thể giúp giảm cửa sổ lạm dụng nếu bị lộ, nhưng Client sẽ phải lấy token mới thường xuyên hơn. **Không có một TTL cố định phù hợp mọi hệ thống**.

Với opaque token, trạng thái hết hạn có thể được tính từ metadata mà AS quản lý. AS trả `active: false` khi token không còn giá trị theo chính sách của endpoint. Dọn dẹp bản ghi token đã hết hạn khỏi database là nhiệm vụ vận hành riêng; **không dọn bản ghi không có nghĩa token còn hợp lệ**.

### 9.2. Refresh token và gia hạn

AS có thể cấp refresh token để Client yêu cầu access token mới bằng `grant_type=refresh_token` tại token endpoint. AS phải kiểm tra refresh token thuộc đúng Client, còn hiệu lực, grant vẫn hợp lệ, các ràng buộc sender-constraining nếu có, và scope mới không vượt quyền được cấp. Refresh token **không được đưa cho RS**.

Với public Client, các khuyến nghị bảo mật OAuth hiện đại yêu cầu biện pháp phát hiện/ngăn replay phù hợp, thường bằng **refresh token rotation** hoặc **sender-constrained refresh token**. Khi rotation, token mới thay thế token cũ; sử dụng lại token cũ có thể kích hoạt từ chối và thu hồi token family/grant theo chính sách. AS cần xử lý cập nhật trạng thái nguyên tử để tránh hai yêu cầu đồng thời cùng tiêu thụ một refresh token.

### 9.3. Thu hồi

AS cần cơ chế chấm dứt hiệu lực access token, refresh token hoặc grant khi chính sách yêu cầu: người dùng rút quyền, Client bị khóa, tài khoản bị vô hiệu hóa, nghi ngờ rò rỉ token. **RFC 7009** định nghĩa revocation endpoint cho Client yêu cầu thu hồi token; mức độ hỗ trợ và ảnh hưởng đến các token liên quan tùy AS.

Điểm đặc biệt của opaque token là AS có thể phản ánh việc thu hồi tại introspection ngay khi trạng thái có thẩm quyền đã thay đổi và được tầng introspection nhìn thấy. Tuy nhiên, nếu RS đang giữ **cache `active: true`**, token có thể còn được RS chấp nhận đến khi cache hết hạn hoặc bị invalidation; **thu hồi ở AS không đảm bảo mọi RS chặn tức thì**.

### 9.4. Vòng đời token ở AS

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Đến thời điểm được dùng
    Active --> Expired: Hết hạn
    Active --> Revoked: Thu hồi token hoặc grant
    Issued --> Revoked: Thu hồi trước khi dùng
    Issued --> Expired: Hết hạn trước khi dùng
    Expired --> [*]
    Revoked --> [*]
```

Đây là sơ đồ logic, không bắt buộc AS phải lưu các nhãn `Issued`, `Active`, `Expired`, `Revoked` trong database. **Hết hạn là điều kiện theo thời gian; thu hồi là thay đổi trạng thái/chính sách**. Một token có thể vừa hết hạn vừa bị thu hồi, và trạng thái nội bộ có thể được suy ra thay vì lưu thành một enum đơn.

## 10. AS và RS phối hợp qua cache introspection như thế nào?

Nếu RS gọi AS cho mọi API request, introspection có thể trở thành chi phí đáng kể về độ trễ và tải tại AS. RS có thể cache kết quả introspection một khoảng ngắn, miễn là tuân thủ giới hạn an toàn.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache introspection tại RS
    participant A as Authorization Server
    C->>R: Gọi API với opaque token
    R->>K: Tra metadata đã xác minh
    alt Cache hit còn hạn
        K-->>R: active + metadata
    else Cache miss hoặc hết TTL
        R->>A: POST /introspect
        A-->>R: active + metadata theo quyền của RS
        R->>K: Lưu bản dương với TTL giới hạn
    end
    R->>R: Kiểm tra scope, audience và quyền dữ liệu
    R-->>C: Phản hồi API
```

Một chính sách cache có thể giới hạn:

```text
positive_cache_ttl = min(
    max_ttl_theo_chính_sách,
    thời_gian_còn_lại_trước_exp,
    các_giới_hạn_khác
)
```

Nếu AS không trả `exp`, RS cần hợp đồng khác đủ tin cậy để kiểm soát TTL; khi thiếu bằng chứng, áp dụng chính sách bảo thủ hoặc không cache. **TTL không được kéo dài tuổi thọ access token**. Cache âm `active: false` nếu dùng cần TTL phù hợp để tránh làm chậm nhận biết trạng thái mới trong một số hệ thống.

Ví dụ AS thu hồi token lúc 10:00:05 nhưng RS vừa cache `active: true` lúc 10:00:00 với TTL 30 giây. RS có thể tiếp tục dùng metadata cũ một khoảng thời gian sau thu hồi. Nếu yêu cầu an ninh là “mọi RS từ chối trong tối đa 10 giây”, TTL 30 giây **không đáp ứng** khi không có invalidation hoặc cơ chế bổ sung; ngay cả TTL 10 giây cũng phải chừa ngân sách cho đồng bộ mạng, clock skew và hệ thống nhiều tầng.

AS có thể phát sự kiện thu hồi đáng tin cậy để các RS xóa cache sớm hơn, nhưng cần thiết kế tính xác thực, giao nhận và phục hồi sau khi sự kiện bị bỏ lỡ. Cách này là lựa chọn kiến trúc bổ sung, không phải yêu cầu bắt buộc của RFC 7662.

## 11. Điều gì xảy ra khi Authorization Server không sẵn sàng?

Với opaque access token cần introspection từ xa, **AS có thể nằm trên đường xử lý nóng của API khi RS cache miss**. Điều này tạo ra phụ thuộc đáng kể về độ trễ và khả dụng.

| Tình huống | Hành vi an toàn của RS | Hệ quả cần xử lý tại AS/hạ tầng |
| --- | --- | --- |
| AS trả `active: false` | Từ chối token, thường `401` | Không tiết lộ lý do trạng thái nhạy cảm |
| AS trả `active: true`, token đủ ràng buộc | Tiếp tục kiểm tra quyền dữ liệu | Có thể cache trong TTL cho phép |
| Token hợp lệ nhưng thiếu scope/quyền trên bản ghi | Từ chối thao tác, thường `403` | Chính sách AS không thay thế phân quyền RS |
| Introspection timeout/`5xx` và không có cache hợp lệ | **Không cấp quyền chưa xác minh**; có thể báo `503` theo hợp đồng API | Cảnh báo outage và kiểm soát retry |
| Cache dương còn hạn, chính sách cho phép sử dụng | Có thể chấp nhận bản cache sau khi kiểm tra quyền | Rủi ro stale phải nằm trong ngân sách đã cam kết |
| Cache dương hết hạn, AS vẫn lỗi | Không tự gia hạn cache | Thiết kế dự phòng AS và phản hồi lỗi rõ ràng |

AS nên có **SLO** về latency, độ sẵn sàng, năng lực xử lý introspection và thời gian phản ánh thu hồi. Ở RS, có thể dùng timeout có giới hạn, connection pool, cache hợp lệ, giới hạn concurrency và backoff/jitter để tránh **retry storm**. Các thao tác retry phải có giới hạn; không thay lỗi mạng bằng kết quả `active: true`.

Với JWT access token được xác minh cục bộ, RS thường không cần AS trên từng request khi đã cache khóa xác minh đáng tin cậy. Đổi lại, việc thu hồi trước hạn có thể cần denylist hoặc cơ chế kiểm tra trạng thái bổ sung. JWT là **định dạng token**, OAuth 2.0 là **mô hình ủy quyền**; AS có thể phát hành cả opaque và JWT theo thiết kế.

## 12. Bảo vệ Authorization Server như một thành phần an ninh trọng yếu

AS không chỉ cần đúng giao thức mà còn cần an toàn vận hành vì sai sót tại đây có thể ảnh hưởng đến nhiều API cùng lúc.

### 12.1. Bảo vệ token và giao tiếp

- Dùng **TLS** cho token endpoint, introspection, revocation và các giao tiếp có dữ liệu nhạy cảm. Không truyền bearer token hoặc refresh token trong URL/log.
- **Xác thực Client theo loại Client và grant**; không nhúng `client_secret` vào SPA hoặc ứng dụng di động rồi coi đó là confidential Client.
- Bảo vệ authorization code flow bằng **PKCE**, kiểm tra `redirect_uri` và liên kết `state` với phiên yêu cầu phù hợp. Không chấp nhận chuyển hướng tùy ý do Client cung cấp.
- Phát sinh opaque token với **entropy cao**, tránh token dễ đoán, tuần tự hoặc mang dữ liệu nhạy cảm đọc được.
- Giới hạn scope, audience và thời gian sống; áp dụng **sender-constrained token** (ví dụ mTLS/DPoP khi phù hợp) nếu yêu cầu mức bảo vệ cao hơn bearer token thông thường.
- Áp dụng xác thực và phân quyền cho introspection; không để bất kỳ bên nào chỉ cần biết token là đọc được metadata của chủ thể.

### 12.2. Bảo vệ trạng thái và tính nhất quán

- Cập nhật thu hồi và refresh token rotation **nguyên tử**; ngăn cấp song song hai token thay thế không hợp lệ theo chính sách.
- Theo dõi đồng bộ trạng thái giữa các instance/vùng AS; giảm rủi ro **replication lag** khiến một điểm introspection trả kết quả cũ.
- Không tự động cho phép token khi kho trạng thái hoặc introspection gặp lỗi.
- Bảo vệ kho bí mật, kho token, dấu vân tay token, audit và cấu hình Client khỏi đọc/ghi trái phép.
- Quản lý tuổi thọ token/grant và cơ chế xóa dữ liệu đã hết hạn theo chính sách lưu trữ.

### 12.3. Quan sát, vận hành và audit

Những chỉ số cần theo dõi:

| Chỉ số | Cách dùng | Điều tránh |
| --- | --- | --- |
| Token issuance rate, lỗi theo loại grant | Phát hiện tăng tải, cấu hình Client sai hoặc grant bị từ chối | Không ghi raw token |
| Token endpoint p50/p95/p99 | Đo tốc độ cấp và gia hạn token | Không đưa refresh token vào tracing |
| Introspection RPS, latency, lỗi/timeout | Đo khả năng phục vụ nhiều RS | Không dùng giá trị token làm nhãn metric |
| Tỷ lệ `active: true/false` tổng hợp | Nhìn xu hướng token hợp lệ và không hoạt động | Không tiết lộ lý do nhạy cảm cho Client |
| Revocation propagation delay | Đo thời gian từ AS thu hồi đến RS ngừng chấp nhận | Không chỉ đo thời điểm AS ghi database |
| Refresh-token reuse detection | Cảnh báo replay hoặc lỗi race giữa các Client | Không giả định mọi reuse đều là tấn công |
| Introspection cache hit/miss tại RS | Cân bằng tải AS, latency và giới hạn trễ thu hồi | Không tăng TTL mà bỏ qua yêu cầu an ninh |

Audit nội bộ cần ghi nhận sự kiện phát hành, thu hồi, grant/Client liên quan và mã tương quan được bảo vệ; tránh lưu nguyên access token hoặc refresh token. Nếu cần liên kết sự kiện theo token, cân nhắc fingerprint/HMAC nội bộ với khóa và quyền truy cập hạn chế, kết hợp thời hạn lưu và chính sách bảo vệ dữ liệu cá nhân.

## 13. Kiến trúc tham khảo với opaque access token

Một thiết kế triển khai phổ biến:

```mermaid
flowchart LR
    U[Người dùng] --> C[Client]
    C -->|Đề nghị cấp quyền, token và refresh| A[Authorization Server]
    A -->|Trạng thái token và grant| D[(Kho trạng thái có thẩm quyền)]
    C -->|Bearer opaque access token| R[Resource Server]
    R -->|Tra cache introspection| K[(Cache RS)]
    R -->|Introspection khi cần| A
    R -->|Kiểm tra quyền dữ liệu| B[(Cơ sở dữ liệu nghiệp vụ)]
    A -->|Thu hồi và chính sách| D
```

Đường đi **cấp token** là Client ↔ AS; đường đi **truy cập tài nguyên** là Client ↔ RS; đường đi **xác minh opaque token** là RS ↔ AS (khi introspection được chọn). Mỗi giao tiếp cần quy định cụ thể bên nào xác thực, dữ liệu nào được trao đổi, thời hạn cache và hành vi khi lỗi.

### Một quyết định thiết kế cụ thể

Giả sử hệ thống có ba API: `orders-api`, `billing-api` và `admin-api`:

1. **AS cấp token cho `orders-api`** với `aud=https://orders-api.example.test` và `scope=orders.read`. Token không mặc nhiên dùng được cho `billing-api`.
2. **RS orders-api introspect** và nhận `active: true`. Nó vẫn phải kiểm tra người dùng có quyền xem đơn hàng được yêu cầu.
3. **Quản trị viên thu hồi quyền lúc 14:00**. AS cập nhật trạng thái grant/token; những lần introspection mới phản ánh thay đổi.
4. **Cache RS TTL 15 giây** tạo ra độ trễ có thể nhận biết quyền bị thu hồi muộn hơn; hệ thống phải so sánh với giới hạn an ninh và thời gian đồng bộ thực tế.
5. **Nếu AS bị lỗi**, RS không có cache hợp lệ phải từ chối an toàn; đồng thời trả loại lỗi giúp Client phân biệt sự cố hạ tầng với token hết hạn khi có thể.

Các thông số TTL chỉ để minh họa. AS không thể một mình bảo đảm rằng mọi RS phát hiện thu hồi ngay; yêu cầu đó cần hợp đồng và kiểm thử **end-to-end** bao gồm cả cache, mạng, đồng bộ và xử lý tại RS.

## 14. Checklist thiết kế và kiểm thử vai trò AS

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| Client xin scope vượt quyền | AS giới hạn hoặc từ chối, không âm thầm cấp quyền quá mức |
| Client xin token cho audience không được phép | AS từ chối hoặc áp dụng chính sách chặt; RS cũng kiểm tra audience |
| Authorization Code Flow + PKCE | Kiểm tra redirect URI, code, verifier, Client và grant trước khi cấp token |
| Client Credentials | Token đại diện Client theo chính sách, không tự gán người dùng |
| Opaque token mới | RS introspect hợp lệ, nhận metadata được phép, kiểm tra quyền |
| Token không tồn tại, hết hạn hoặc thu hồi | AS trả `active: false` cho bên introspect được phép trong ngữ cảnh tương ứng |
| Introspection caller không được xác thực/ủy quyền | AS không tiết lộ metadata nhạy cảm và xử lý lỗi xác thực đúng |
| Thu hồi grant/token | Introspection mới phản ánh trạng thái; đo trễ lan truyền đến từng RS |
| Cache RS còn `active: true` | Không kéo dài quá TTL/`exp`; ghi nhận trễ thu hồi thực |
| AS timeout hoặc kho trạng thái lỗi | RS không cho phép request thiếu bằng chứng; metrics và cảnh báo hoạt động |
| Refresh token rotation | Token cũ bị vô hiệu, reuse được xử lý theo chính sách, cập nhật nguyên tử |
| Hệ thống nhiều AS/RS instance | Các vùng không chấp nhận trạng thái stale vượt giới hạn bảo mật |
| JWT access token (nếu có) | Cấu hình xác minh chữ ký, issuer, audience, lifetime, khóa và thu hồi rõ ràng |

Kiểm thử nên tách riêng **đúng giao thức**, **đúng phân quyền** và **đúng hành vi khi lỗi**. Ví dụ introspection trả JSON đúng schema chưa chứng minh hệ thống sẽ chặn token trong giới hạn thời gian yêu cầu sau khi quản trị viên thu hồi nó.

## 15. Những nhầm lẫn thường gặp

1. **“Authorization Server chính là API dữ liệu.”** Không. AS cấp/quản lý token; RS phục vụ tài nguyên và thực thi quyền truy cập.
2. **“Client yêu cầu scope nào, AS phải cấp scope đó.”** Không. AS phải áp dụng chính sách grant, Client và quyền của chủ thể.
3. **“AS chỉ cấp token, không liên quan đến thu hồi.”** Không. AS thường quản lý trạng thái/thu hồi và cung cấp cơ chế như introspection.
4. **“`active: true` đủ để gọi mọi API.”** Không. RS còn phải kiểm tra audience, scope và quyền dữ liệu.
5. **“Opaque token có thể giải mã để đọc scope như JWT.”** Không. RS cần nguồn xác minh tin cậy; introspection là một cách phổ biến.
6. **“HTTP 200 từ introspection nghĩa token hợp lệ.”** Không. Phản hồi `active: false` vẫn có thể đi cùng HTTP 200.
7. **“Thu hồi ở AS làm mọi RS chặn ngay.”** Không nếu RS cache metadata hoặc trạng thái phân tán chưa đồng bộ.
8. **“AS timeout thì cho qua để giữ uptime.”** Không. Không đủ bằng chứng hợp lệ thì không được cấp quyền.
9. **“OAuth 2.0 và JWT là hai giao thức thay thế nhau.”** Không. OAuth 2.0 mô tả ủy quyền, JWT là một định dạng token có thể được dùng trong hệ thống OAuth.
10. **“Token hợp lệ cũng là bằng chứng đăng nhập người dùng.”** Không mặc nhiên. OIDC xử lý bài toán xác thực danh tính trong trường hợp cần thiết.

## 16. Câu hỏi tự kiểm tra

1. Authorization Server và Resource Server khác nhau ở trách nhiệm nào khi một Client gọi API?
2. Vì sao AS phải kiểm tra Client, grant, scope và audience trước khi cấp opaque access token?
3. Trong Authorization Code + PKCE, vai trò của AS ở authorization endpoint và token endpoint khác nhau thế nào?
4. Tại sao một access token opaque không tự cho RS biết `exp` hoặc `scope` bằng cách xem nội dung token?
5. Introspection trả HTTP 200 với `{"active": false}` có nghĩa là gì? Nó khác trường hợp timeout thế nào?
6. Nếu AS thu hồi token nhưng RS cache `active: true` trong 30 giây, ai phải chịu trách nhiệm bảo đảm mục tiêu thu hồi trong tối đa 10 giây?
7. Khi AS cấp token đúng `scope=orders.read` và đúng audience, RS còn phải kiểm tra gì trước khi trả đơn hàng số 42?
8. AS cần quản lý những trạng thái và giới hạn nào để refresh token rotation ngăn hoặc phát hiện replay?
9. Vì sao thiết kế introspection cần tính cả p99 latency, cache hit, số lượng RS và sự cố AS?
10. Khi một Client dùng `client_credentials`, vì sao không nên xem token của Client như token đại diện cho một người dùng cụ thể?

**Ghi nhớ:** Trong OAuth 2.0, **Authorization Server** là trung tâm **đánh giá điều kiện cấp quyền, phát hành và quản lý token**. Với **opaque access token**, AS thường là nguồn có thẩm quyền về **hiệu lực, thời hạn, scope, audience và thu hồi**, được RS hỏi qua **introspection**. Tuy nhiên, **Resource Server** vẫn phải xác minh ràng buộc của token và **phân quyền trên tài nguyên cụ thể**. Một thiết kế an toàn cần kết hợp AS, RS và Client trong cùng hợp đồng về **token lifecycle, cache, thu hồi, giám sát và xử lý lỗi theo nguyên tắc không cấp quyền khi thiếu bằng chứng hợp lệ**.
