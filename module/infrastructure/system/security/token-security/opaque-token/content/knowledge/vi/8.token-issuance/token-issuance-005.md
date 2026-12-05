# Refresh token grant: Authorization Server cấp access token mới như thế nào?

## 1. Bài toán của refresh token grant

Một Client trong OAuth 2.0 sử dụng **access token** để gọi API của **Resource Server (RS)**. Access token nên có thời hạn giới hạn: khi bị lộ, thời gian kẻ tấn công có thể lợi dụng nó sẽ bị giới hạn phần nào. Nhưng nếu cứ hết hạn access token là bắt người dùng xác thực và đồng ý cấp quyền từ đầu, trải nghiệm sẽ bị gián đoạn.

**Refresh token grant** giải quyết bài toán đó: nếu Authorization Server (AS) đã cấp **refresh token** cho Client, Client có thể đưa refresh token tới **token endpoint của AS** để xin **access token mới** mà không nhất thiết yêu cầu người dùng tương tác lại. Đây là một grant được định nghĩa trong OAuth 2.0, RFC 6749, mục 6.

Ví dụ: ứng dụng báo cáo nhận access token sống 10 phút để đọc `orders-api`. Sau khoảng 9 phút, nó trao đổi refresh token đang còn hiệu lực tại AS và nhận access token mới. Người dùng tiếp tục làm việc mà không phải đăng nhập lại mỗi 10 phút. Nếu người dùng đã rút quyền, refresh token bị thu hồi, Client bị khóa hoặc grant không còn hợp lệ, **AS phải từ chối việc cấp mới** theo chính sách.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, kết quả của refresh token grant thường là **opaque access token mới**: một chuỗi tham chiếu mà RS không thể tự diễn giải. RS xác minh token mới thông qua **introspection (RFC 7662)** hoặc cơ chế tin cậy tương đương, rồi kiểm tra scope, audience và quyền trên từng tài nguyên. Refresh token grant và introspection thuộc hai đường giao tiếp khác nhau.

| Khái niệm | Dùng ở đâu? | Mục đích |
| --- | --- | --- |
| **Access token** | Client → RS | Mang quyền truy cập API trong thời gian được cấp |
| **Refresh token** | Client → AS, tại token endpoint | Xin access token mới trong phạm vi grant còn hợp lệ |
| **Authorization grant** | AS quản lý | Quyền và điều kiện làm căn cứ cấp phát token |
| **Introspection** | RS → AS | Hỏi trạng thái/metadata của access token, không cấp token mới |

Refresh token **không phải access token “sống lâu”** và **không được gửi tới RS** để gọi API.

## 2. Điều kiện để có thể sử dụng refresh token grant

Refresh token chỉ tồn tại nếu AS **quyết định phát hành** nó trong một luồng OAuth thích hợp; không phải mọi grant, mọi Client đều có refresh token.

Ví dụ trong Authorization Code Flow kết hợp PKCE:

1. Client bắt đầu luồng ủy quyền và yêu cầu các scope cần thiết.
2. AS xác thực người dùng, kiểm tra quyền, Client và chính sách consent khi áp dụng.
3. Client nhận authorization code rồi đổi code lấy access token.
4. Nếu chính sách cho phép, AS **có thể cấp thêm refresh token** cho Client.
5. Sau đó Client dùng `grant_type=refresh_token` để nhận access token mới.

Việc một hệ thống sử dụng scope `offline_access` để yêu cầu khả năng truy cập lâu dài là quy ước trong một số cấu hình, đặc biệt với OpenID Connect; **OAuth 2.0 cốt lõi không yêu cầu mọi AS hỗ trợ hoặc diễn giải `offline_access` giống nhau**. Cần theo tài liệu và chính sách cụ thể của AS.

### Confidential Client và public Client

| Loại Client | Ví dụ | Yêu cầu khi refresh |
| --- | --- | --- |
| **Confidential Client** | Backend web giữ được bí mật | Xác thực Client bằng phương thức đã đăng ký (ví dụ client secret, mTLS hoặc private-key JWT) và xuất trình refresh token |
| **Public Client** | Ứng dụng di động, mã JavaScript chạy trong trình duyệt | Không thể dựa vào client secret nhúng sẵn để xác thực như confidential Client; AS phải kiểm soát ràng buộc token với Client và áp dụng biện pháp chống replay thích hợp |
| **Machine-to-machine với client_credentials** | Dịch vụ báo cáo gọi API nội bộ bằng quyền của chính ứng dụng | Thường xin access token mới bằng lại `client_credentials`; refresh token không phải cơ chế mặc định cho grant này |

**PKCE bảo vệ quá trình đổi authorization code**, không tự bảo đảm refresh token về sau không bị sao chép. Việc bảo vệ refresh token cần chính sách riêng về nơi lưu, thời hạn, rotation hoặc sender-constraining.

## 3. Trình tự xử lý từ Client đến Authorization Server

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Kho trạng thái token/grant
    participant R as Resource Server
    Note over C: Access token sắp hoặc đã hết hạn
    C->>A: POST /token với grant_type=refresh_token
    A->>A: Xác thực Client khi bắt buộc
    A->>S: Kiểm tra refresh token, ràng buộc Client, grant và scope
    S-->>A: Trạng thái hiện hành
    alt Refresh token và chính sách hợp lệ
        A->>S: Ghi access token mới, xử lý rotation nếu áp dụng
        A-->>C: access_token mới, expires_in, refresh_token mới nếu có
        C->>R: Gọi API với access token mới
        R->>A: Introspect nếu token opaque và dùng cơ chế này
        A-->>R: active và metadata được phép công bố
        R-->>C: Phản hồi sau kiểm tra quyền
    else Refresh token/grant không còn hợp lệ
        A-->>C: OAuth error, thường invalid_grant
        Note over C: Xử lý kết thúc phiên hoặc cấp quyền lại
    end
```

Các trách nhiệm quan trọng:

- **Client:** biết khi nào cần token mới, bảo vệ refresh token, chỉ gửi một yêu cầu refresh phù hợp cho mỗi phiên/token hiện hành, cập nhật token nhận được một cách an toàn.
- **AS:** xác thực Client theo yêu cầu, kiểm tra refresh token và grant, xác định scope/audience có thể cấp, phát hành token mới, xử lý rotation, ghi audit và trả kết quả.
- **RS:** xác minh **access token mới** trong từng request, áp dụng quyền trên API và dữ liệu. RS không nhận refresh token.

Việc cấp phát token có thể dùng opaque hoặc JWT; **refresh token grant là quy trình cấp phát**, không phải định dạng token.

## 4. Request chuẩn tại token endpoint

Theo RFC 6749, Client gọi token endpoint qua **HTTPS** bằng HTTP **POST**, đặt dữ liệu trong body `application/x-www-form-urlencoded`. Hai tham số bắt buộc cho grant này:

- `grant_type=refresh_token`;
- `refresh_token`: refresh token đã được AS cấp trước đó.

Tham số `scope` là **tùy chọn**. Scope yêu cầu, nếu có, **không được vượt quá scope đã được cấp ban đầu**. Việc yêu cầu một audience/resource khác, nếu AS hỗ trợ theo cơ chế mở rộng (ví dụ RFC 8707), cũng phải chịu giới hạn grant và chính sách.

### Ví dụ với confidential Client

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=rt_example_1&scope=orders.read
```

`Authorization: Basic ...` ở đây chỉ minh họa một phương thức Client authentication. Trong hệ thống thật, có thể dùng các phương thức được AS hỗ trợ khác. Không đặt `client_secret` vào mã nguồn công khai hoặc gửi credential đến URL không thuộc AS tin cậy.

### Ví dụ với public Client

Một số AS cho phép public Client gửi định danh `client_id` trong body cùng refresh token:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example_public&client_id=mobile-app
```

Đây là **ví dụ phụ thuộc cấu hình AS**; `client_id` trong request **không tự chứng minh danh tính Client** như một bí mật. Nếu AS ràng buộc refresh token với mTLS/DPoP hay một khóa bên gửi, Client phải xuất trình bằng chứng tương ứng theo giao thức đã thỏa thuận. Không tự bỏ qua bước ràng buộc vì “đã có refresh token”.

### Cách lập request an toàn

1. Lấy `token_endpoint` từ cấu hình issuer tin cậy, không nhận endpoint tùy ý từ request người dùng.
2. Dùng thư viện form encoder, tránh tự ghép token chứa ký tự đặc biệt vào URL.
3. Kiểm tra TLS/chứng chỉ, không tự động chuyển tiếp credential qua redirect đến host lạ.
4. Gửi refresh token **trong body của yêu cầu được bảo vệ**, không trong query string.
5. Giới hạn timeout, số lần retry và kích thước response; không ghi token, client secret hay bằng chứng DPoP/mTLS nhạy cảm vào log.

## 5. Authorization Server xác minh refresh token như thế nào?

AS không nên xử lý `grant_type=refresh_token` bằng quy tắc “refresh token tồn tại trong database là cấp token mới”. Nó phải quyết định dựa trên trạng thái hiện hành, ràng buộc cấp quyền và chính sách an ninh.

| Kiểm tra | Câu hỏi cần trả lời | Nếu không đạt |
| --- | --- | --- |
| **Client authentication** | Với loại Client/grant này, bên gọi đã xác thực theo yêu cầu chưa? | Từ chối với lỗi phù hợp, như `invalid_client` |
| **Refresh token tồn tại** | Token có được AS phát hành không, có đúng định dạng/tra cứu hợp lệ không? | `invalid_grant` theo hợp đồng |
| **Đúng Client** | Refresh token có được phát hành cho Client hiện tại không? | Không phát access token mới |
| **Còn thời hạn** | Refresh token và phiên/grant còn trong lifetime, idle timeout, absolute lifetime cho phép? | Không phát token mới |
| **Chưa bị thu hồi/tiêu thụ** | Refresh token có bị revoke, rotation consume hay replay detection khóa không? | Từ chối và có thể xử lý sự kiện bảo mật |
| **Sender constraint** | Nếu token ràng buộc với khóa/bên gửi, bằng chứng có hợp lệ không? | Từ chối |
| **Grant và chính sách hiện tại** | Người dùng, Client, consent, quyền truy cập có còn hợp lệ? | Từ chối hoặc thu hẹp quyền theo chính sách |
| **Scope mới** | Scope yêu cầu có nằm trong phạm vi đã cấp và còn cho phép không? | Thu hẹp/từ chối theo chính sách, không mở rộng |
| **Audience/resource** | Access token mới có dành cho API được phép không? | Không phát token vượt ràng buộc |
| **Giới hạn chống lạm dụng** | Rate limit, sự kiện nghi ngờ, quota và giới hạn phiên có được thỏa? | Chặn hoặc yêu cầu xác thực lại theo chính sách |

Trong OAuth 2.0, với Client có credential được cấp, AS phải **xác thực Client nếu yêu cầu** và bảo đảm refresh token thuộc Client đó. AS không để một Client dùng refresh token của Client khác, ngay cả khi hai Client đại diện cùng một người dùng.

### Mô hình xử lý tại Authorization Server

```text
function refresh_token_grant(request, now):
    require request.grant_type == "refresh_token"
    client = authenticate_or_identify_client_by_policy(request)
    token = securely_lookup_refresh_token(request.refresh_token)

    if token missing or revoked or expired or consumed:
        return oauth_error("invalid_grant")
    if token.client_id != client.id:
        return oauth_error("invalid_grant")
    if token.sender_binding exists and !binding_matches_request():
        return oauth_error("invalid_grant")
    if grant_is_revoked_or_no_longer_acceptable(token.grant):
        return oauth_error("invalid_grant")

    scopes = permitted_scopes_intersection(
        request.scope if provided else token.granted_scopes,
        token.granted_scopes,
        current_policy
    )
    if requested_scopes_violate_grant_or_policy:
        return oauth_error("invalid_scope")
    audience = determine_allowed_audience(request, grant, current_policy)

    transaction:
        if rotating_refresh_tokens:
            assert token is still current and unconsumed
            invalidate_old_refresh_token_atomically()
            create_successor_refresh_token()
        create_new_access_token(scopes, audience, bounded_lifetime)

    return oauth_success(new_access_token, optional_new_refresh_token)
```

Pseudocode mô tả trách nhiệm và tính nguyên tử, **không là mã chạy thực tế hoặc quy trình RFC quy định từng bước nội bộ**. AS phải dùng giao dịch/điều kiện cập nhật phù hợp để không chấp nhận hai yêu cầu cạnh tranh cùng tiêu thụ một refresh token dùng một lần.

## 6. Phản hồi thành công và cách Client hiểu kết quả

Ví dụ AS phát hành opaque access token mới và quay vòng refresh token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_access_2",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read",
  "refresh_token": "rt_example_2"
}
```

Các chuỗi trên chỉ minh họa, **không phải token dùng thật**.

| Trường | Ý nghĩa | Client cần làm gì? |
| --- | --- | --- |
| `access_token` | Access token mới do AS cấp | Dùng token mới khi gọi đúng RS |
| `token_type` | Kiểu dùng token, ví dụ `Bearer` | Gửi đúng cách theo token type |
| `expires_in` | Thời gian sống dự kiến của **access token mới**, tính bằng giây | Lưu hạn dự kiến và thiết lập khoảng đệm gia hạn hợp lý |
| `scope` (khi có) | Phạm vi quyền của access token mới | Không tự gán quyền ngoài phản hồi hoặc ngoài hợp đồng AS |
| `refresh_token` (khi có) | Refresh token mới, có thể là token thay thế khi rotation | Lưu/đổi token theo chính sách, bảo vệ như credential dài hạn |

Trong OAuth 2.0, **`access_token` và `token_type` là các trường cần có trong token response thành công**; `expires_in` được khuyến nghị và `refresh_token` có thể xuất hiện hoặc không tùy chính sách. Không được mặc định mọi refresh response đều trả một refresh token mới, trừ khi hệ thống đã thống nhất cơ chế rotation với AS.

Khi có refresh token mới và AS sử dụng rotation, Client phải **thay thế trạng thái token một cách nhất quán**. Không lưu hai token như hai credential có thể sử dụng song song nếu token cũ đã bị AS vô hiệu hóa. Khi response không có trường refresh token mới, Client phải tuân thủ hợp đồng AS về token đang dùng; không tự giả định token cũ đã bị revoke hoặc còn hạn vô tận.

`expires_in` mô tả **thời hạn access token**, không phải “refresh token được phép dùng thêm bao lâu”. Lifetime của refresh token và grant được AS quản lý riêng, có thể phụ thuộc idle timeout, absolute lifetime hoặc sự kiện revoke.

## 7. Ràng buộc scope, audience và quyền trong refresh token grant

Giả sử grant ban đầu cho Client `orders-dashboard` có:

```text
granted scopes  = orders.read profile.read
allowed RS      = https://orders-api.example.test
client_id       = orders-dashboard
subject         = user-123
```

Một request refresh xin scope `orders.read` có thể hợp lệ. Request xin `orders.write` **không được tự mở rộng grant**. Nếu quyền `profile.read` đã bị thu hồi từ chính sách, AS không được cấp lại nó chỉ vì refresh token được tạo trước thời điểm thay đổi.

| Request khi refresh | AS cần đánh giá | Kết quả theo chính sách |
| --- | --- | --- |
| Không gửi `scope` | Giới hạn grant ban đầu và quyền hiện tại | Có thể phát token trong phạm vi còn được phép |
| `scope=orders.read` | Scope nằm trong grant, hiện vẫn được phép | Có thể cấp token scope hẹp hơn |
| `scope=orders.write` | Không có trong grant ban đầu | Không mở rộng quyền, thường lỗi `invalid_scope` |
| Xin access token cho `billing-api` | Grant có cho phép resource mới không? | Không cấp token ngoài audience/resource được phép |
| Tài khoản/grant bị vô hiệu hóa | Quyền đã mất hiệu lực | Từ chối hoặc yêu cầu quy trình ủy quyền lại |

**Scope** quy định nhóm thao tác; **audience** xác định đối tượng nhận token; **quyền trên bản ghi** là quyết định nghiệp vụ của RS. Token có `orders.read` và đúng audience vẫn không mặc nhiên được xem mọi đơn hàng. Việc phát token mới cũng không tự thay thế quyền kiểm tra tại RS.

RFC 8707 định nghĩa tham số **resource indicator** cho những hệ thống hỗ trợ chỉ định RS đích. AS phải xác nhận resource được yêu cầu thuộc phạm vi ủy quyền và chính sách, không chấp nhận thay audience tùy ý chỉ vì Client gửi một URL mới.

## 8. Refresh token rotation và phát hiện sử dụng lại

Nếu refresh token bị sao chép, kẻ tấn công có thể cố dùng nó để lấy access token mới. **Refresh token rotation** làm giảm giá trị của bản sao bằng cách **phát refresh token thay thế và vô hiệu hóa token trước** khi nó được dùng thành công.

```text
Thời điểm ban đầu:    access_1 + refresh_1
Refresh hợp lệ lần 1: access_2 + refresh_2  (refresh_1 đã tiêu thụ)
Refresh hợp lệ lần 2: access_3 + refresh_3  (refresh_2 đã tiêu thụ)
Replay refresh_1:     từ chối; kích hoạt xử lý reuse theo chính sách
```

Theo yêu cầu OAuth 2.0 khi AS **phát hành refresh token thay thế**, nó có thể thu hồi token cũ và trong trường hợp refresh token rotation, token cũ cần bị vô hiệu hóa để bảo đảm đặc tính dùng một lần. AS nên có khả năng liên kết một **token family/grant** để phản ứng khi phát hiện sử dụng lại token đã tiêu thụ.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant A as Authorization Server
    participant X as Bên có token bị sao chép
    C->>A: Refresh bằng refresh_1
    A->>A: Đánh dấu refresh_1 đã dùng, cấp refresh_2
    A-->>C: access_2 + refresh_2
    X->>A: Dùng lại refresh_1
    A->>A: Phát hiện replay/reuse
    A-->>X: invalid_grant
    Note over A: Có thể revoke family/grant và yêu cầu xác thực lại
```

Trong OAuth 2.0 Security Best Current Practice (RFC 9700), refresh token được cấp cho **public Client** phải được bảo vệ bằng **sender-constraining** hoặc **rotation** để phát hiện/ngăn replay. Sender-constraining có thể dùng mTLS hoặc DPoP nếu AS và Client hỗ trợ; ngoài token còn phải bảo vệ khóa tương ứng. Rotation cũng không cứu được mọi trường hợp: nếu kẻ tấn công sử dụng token trước Client hợp lệ, Client sau đó có thể bị từ chối, và AS không luôn xác định được ai là người sử dụng hợp lệ.

### Hai trường hợp cần thiết kế rõ

**Hai refresh cùng lúc:** nhiều request đến Client trong cùng một giây có thể đều muốn refresh bằng `refresh_1`. Nếu gửi đồng thời, một request thành công còn các request khác có thể bị xem như reuse. Client cần **single-flight** theo phiên, còn AS cần cập nhật trạng thái nguyên tử.

**Phản hồi bị thất lạc:** AS đã tiêu thụ `refresh_1` và cấp `refresh_2`, nhưng kết nối đứt trước khi Client nhận response. Nếu Client tự retry `refresh_1`, yêu cầu sau có thể bị đánh dấu replay. Client phải xử lý theo chính sách AS về retry, grace period (nếu được hỗ trợ với đánh đổi an ninh) hoặc yêu cầu người dùng xác thực lại; **không mặc định retry cùng refresh token là an toàn**.

## 9. Gia hạn đồng thời: thiết kế Client và kho trạng thái

Trong hệ thống có nhiều API request, một refresh token hiện hành cần được quản lý như tài nguyên **có phiên bản**. Nếu rotation đang bật, việc cập nhật refresh token mới phải được đồng bộ giữa request, tab trình duyệt và instance backend có thể cùng phục vụ một phiên.

Ví dụ **giả mã Client**:

```javascript
// Chỉ minh họa single-flight trong một tiến trình.
// refreshAtAS() phải thực hiện HTTP POST, xác thực/binding đúng,
// và lưu refresh token mới một cách an toàn.
let inFlightRefresh = null;

async function getFreshAccessToken() {
  if (inFlightRefresh) {
    return inFlightRefresh;
  }

  inFlightRefresh = (async () => {
    const result = await refreshAtAS();

    // Cập nhật access token, expires_in, và refresh token thay thế
    // bằng giao dịch phù hợp. Không ghi log các credential.
    await persistNewTokenStateAtomically(result);
    return result.access_token;
  })();

  try {
    return await inFlightRefresh;
  } finally {
    inFlightRefresh = null;
  }
}
```

Ví dụ trên **không phải thư viện OAuth hoàn chỉnh**: nó chưa xử lý token chưa gần hạn, refresh thất bại, multi-tab, multi-process hoặc điều kiện tranh chấp khi lưu. Với nhiều tiến trình hoặc tab, nên dùng khóa theo phiên và cập nhật có điều kiện (ví dụ compare-and-swap theo token version), đồng thời tránh chia sẻ refresh token giữa nhiều người dùng.

Điều phải bảo đảm là request thứ hai **không tự gửi token cũ sau khi request thứ nhất đã thành công**. Khi kết quả refresh không chắc chắn vì lỗi mạng, không làm lộ token hoặc gây vòng lặp retry vô hạn.

## 10. Hết hạn, thu hồi, đăng xuất và refresh token grant

Lúc xử lý refresh, AS có thể từ chối dù refresh token từng hợp lệ:

| Sự kiện | Tác động cần xem xét |
| --- | --- |
| **Access token cũ hết hạn** | Không tự làm refresh token hết hạn; Client có thể xin token mới nếu refresh token và grant còn hợp lệ |
| **Refresh token hết hạn** | Không thể dùng token đó để refresh; cần grant/ủy quyền mới khi thích hợp |
| **Refresh token bị revoke** | AS từ chối dùng token bị thu hồi |
| **Grant/consent bị hủy** | AS không cấp token mới từ grant đã mất hiệu lực |
| **Client bị khóa hoặc người dùng bị vô hiệu hóa** | AS áp dụng chính sách hiện hành, có thể vô hiệu hóa cả token liên quan |
| **Scope/role bị rút** | Không tự cấp lại quyền bị rút khi refresh |
| **Đăng xuất** | Client xóa trạng thái phiên; khi hỗ trợ, yêu cầu AS revoke token/grant liên quan |
| **Phát refresh token thay thế** | Token cũ có thể bị vô hiệu hóa trong chính sách rotation; Client phải dùng token mới |

RFC 7009 định nghĩa **token revocation endpoint** để yêu cầu AS thu hồi token; hiệu ứng lên các token liên quan tùy thiết kế và chính sách AS. Việc chỉ xóa token tại Client **không vô hiệu hóa bản sao đã bị đánh cắp**. Trường hợp rủi ro cao, hệ thống cần liên kết grant và trạng thái revocation với các access token đang hoạt động.

**Refresh thành công không bắt buộc làm access token cũ bị thu hồi ngay.** Token cũ có thể còn hiệu lực tới khi hết hạn nếu AS không áp dụng chính sách thu hồi access token cũ; điều này quan trọng khi đánh giá cửa sổ sử dụng token bị lộ.

### Giới hạn lifetime của refresh token

Chính sách AS nên xác định **absolute lifetime**, **idle expiration**, giới hạn phiên, yêu cầu xác thực lại và cơ chế logout. Nếu dùng rotation, việc phát refresh token mới **không có nghĩa thời hạn của phiên được kéo dài vô hạn**. Cần xét thời hạn grant ban đầu và giới hạn thời gian mới theo chính sách hiện hành.

## 11. Refresh token grant với opaque access token và introspection

Giả sử AS trả token opaque mới:

```json
{
  "access_token": "otk_example_access_2",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
```

Client gửi `otk_example_access_2` tới `orders-api`. RS nhận giá trị opaque **không tự parse** để xác nhận scope, user hoặc hạn sử dụng. Nó có thể gọi endpoint introspection:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=otk_example_access_2&token_type_hint=access_token
```

AS có thể trả (chỉ minh họa):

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

RS phải kiểm tra `active` đúng kiểu boolean và là `true`, các điều kiện issuer, audience và thời hạn theo hợp đồng, scope của route và quyền trên bản ghi. **Không tái dùng kết quả introspection của access token cũ cho access token mới**: hai giá trị là hai đối tượng cần xác minh độc lập.

Nếu AS thu hồi token, introspection mới có thể trả `{"active": false}`. RS đang cache kết quả dương có thể chỉ thấy thay đổi sau khi TTL hết hoặc nhận invalidation. TTL phải bị giới hạn bởi `exp` nếu có và ngân sách độ trễ thu hồi. Client **không thể dùng refresh token để buộc RS kéo dài hiệu lực của access token cũ**.

### So với JWT access token

Khi AS phát JWT access token mới, RS thường có thể xác minh chữ ký và claim tại chỗ bằng khóa đáng tin cậy, thay cho introspection mỗi request. Tuy vậy, RS vẫn cần kiểm tra issuer, audience, thời hạn, scope và quyền dữ liệu; thu hồi trước hạn có thể cần kiểm tra trạng thái bổ sung. **Refresh token grant là một bước cấp phát của OAuth 2.0 bất kể access token mới là opaque hay JWT.**

## 12. Xử lý lỗi từ token endpoint

Một request refresh không hợp lệ thường được AS trả JSON lỗi theo RFC 6749. Ví dụ refresh token hết hạn/không hợp lệ:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

Những trường hợp điển hình:

| Lỗi/tình huống | Ý nghĩa | Hành vi gợi ý tại Client |
| --- | --- | --- |
| `invalid_grant` | Refresh token hết hạn, bị thu hồi, không đúng Client hoặc grant không hợp lệ | Dừng sử dụng refresh token này; khởi động ủy quyền lại khi cần |
| `invalid_client` | Client authentication thất bại hoặc Client không được xác thực theo yêu cầu | Kiểm tra cấu hình credential/binding, không retry vô hạn |
| `invalid_scope` | Scope yêu cầu không hợp lệ, vượt quyền hoặc không được chấp nhận | Sửa scope hoặc thực hiện luồng cấp quyền đúng |
| `unsupported_grant_type` | AS không hỗ trợ `refresh_token` grant tại endpoint/cấu hình này | Kiểm tra Client registration và grant cho phép |
| `unauthorized_client` | Client không được phép dùng grant này | Kiểm tra chính sách AS/Client, không cố bypass |
| `invalid_request` | Thiếu/sai tham số, encode không đúng, request bị trùng tham số | Sửa request |
| Timeout, mất kết nối, HTTP `5xx` | Chưa biết AS đã tiêu thụ refresh token hay chưa | Không retry token đã có thể bị rotation consume một cách mù quáng |

**Không đồng nhất `invalid_grant` với lỗi AS bị gián đoạn.** Một token bị từ chối hợp lệ thường đòi hỏi người dùng/cấp quyền lại; lỗi hạ tầng cần báo tình trạng dịch vụ và chính sách retry. Với confidential Client dùng HTTP Basic, AS có thể trả `401` cùng `WWW-Authenticate` phù hợp khi xác thực Client thất bại.

### Retry request API sau khi refresh

Client có thể nhận `401 invalid_token` từ RS do access token hết hạn và thử refresh để lấy token mới. Tuy nhiên không phải mọi `401` đều do hết hạn; token có thể sai audience hoặc bị thu hồi vì chính sách. Chỉ thử gia hạn theo tín hiệu phù hợp và giới hạn số lần.

Đặc biệt, **không tự động gửi lại request thay đổi dữ liệu khi không biết request trước đã được xử lý hay chưa**. Với thao tác tạo đơn hàng/thanh toán, cần idempotency key hoặc xác minh trạng thái trước khi retry. `403 insufficient_scope` không tự biến thành quyền cao hơn chỉ nhờ refresh.

## 13. Bảo vệ refresh token và khả năng chịu lỗi

Refresh token là một **credential có giá trị lớn**, vì nó có thể tạo ra access token mới. Một access token sống 10 phút không giúp nhiều nếu refresh token bị lộ và có thể sử dụng trong nhiều ngày.

### Lưu trữ và kênh truyền

- **Backend/confidential Client:** lưu refresh token trong vùng lưu trữ bí mật được mã hóa hoặc bảo vệ quyền truy cập, giới hạn tiến trình được đọc và kiểm soát bản sao lưu.
- **Ứng dụng di động:** sử dụng vùng lưu trữ bảo mật do hệ điều hành hỗ trợ, Authorization Code + PKCE và chính sách AS thích hợp; vẫn tính đến thiết bị bị xâm nhập.
- **Browser:** cân nhắc kiến trúc backend-for-frontend để giữ refresh token phía server; nếu public browser Client trực tiếp nhận refresh token thì phải tuân thủ yêu cầu AS, bảo vệ trước XSS và dùng rotation hoặc sender-constraining thích hợp.
- **Tất cả Client:** dùng HTTPS; không đưa token vào URL, log, trace, crash report, analytics hoặc thông báo lỗi. Hạn chế thời gian lưu và phạm vi quyền.

### Khi AS không sẵn sàng

Nếu token endpoint timeout/`5xx`:

1. Tách **lỗi xác thực/ủy quyền** khỏi **lỗi mạng/hạ tầng**, để tránh yêu cầu người dùng đăng nhập lại hàng loạt khi AS chỉ đang gián đoạn.
2. Áp dụng timeout, giới hạn concurrency và backoff/jitter theo hợp đồng; tránh **retry storm**.
3. Với rotation, nhận biết rằng **một request chưa có response có thể đã thành công tại AS**. Cần quy trình recovery được hỗ trợ, thay vì dùng lại refresh token cũ vô điều kiện.
4. Nếu access token cũ vẫn còn hiệu lực, Client có thể sử dụng nó **trong phạm vi còn hạn và được phép**; không kéo dài `exp` hoặc tự tạo token mới.
5. Khi không có access token hợp lệ và không thể refresh, dừng gọi API và thông báo phiên/dịch vụ tạm không sẵn sàng theo chính sách.

Trong trường hợp RS dùng introspection để xác minh opaque access token, một outage khác có thể xảy ra: RS không hỏi được AS dù Client đã có token. Khi không có metadata đã xác minh còn hợp lệ, RS phải **fail closed**. Không dùng refresh token grant để “đi vòng” một introspection outage; đó là hai cơ chế giải quyết hai bài toán khác nhau.

## 14. Checklist triển khai và kiểm thử token issuance qua refresh

| Tình huống kiểm thử | Kết quả cần quan sát |
| --- | --- |
| Refresh token còn hạn, Client đúng, grant hợp lệ | AS phát access token mới, thời hạn và scope đúng |
| Không có `grant_type` hoặc thiếu `refresh_token` | AS từ chối request không hợp lệ |
| Confidential Client xác thực sai | AS không cấp token, trả lỗi xác thực thích hợp |
| Refresh token thuộc Client khác | AS không cấp token cho Client hiện tại |
| Refresh token hết hạn/đã thu hồi | AS từ chối, không phát access token |
| Grant hoặc tài khoản mất quyền | AS không cấp lại quyền đã bị rút |
| Request scope vượt phạm vi ban đầu | Không cấp quyền vượt grant; lỗi phù hợp |
| Request audience không được phép | Không phát token sử dụng sai RS |
| Rotation một lần | Token cũ bị tiêu thụ, Client chuyển sang token mới |
| Replay refresh token cũ | AS từ chối và thực thi chính sách phát hiện reuse |
| Hai request refresh đồng thời | Không tạo hai refresh hợp lệ trái chính sách; Client có single-flight |
| Phản hồi refresh thất lạc | Không retry mù quáng token có thể đã tiêu thụ |
| AS timeout hoặc HTTP 5xx | Client dừng/retry có kiểm soát, không để lộ credential |
| Opaque access token mới được cấp | RS introspect đúng token mới, kiểm tra `active`, audience, scope và quyền dữ liệu |
| Thu hồi khi RS có cache introspection | Độ trễ RS ngừng chấp nhận nằm trong ngân sách bảo mật |
| Gia hạn khi phiên đạt absolute lifetime | AS từ chối theo giới hạn, không kéo dài phiên vô hạn |

Các chỉ số hữu ích gồm tỷ lệ refresh thành công, lỗi theo `invalid_grant`/`invalid_client`/`invalid_scope`, token endpoint latency p50/p95/p99, tỷ lệ rotation reuse, số yêu cầu refresh đồng thời cùng phiên, thời gian AS phát hành access token mới và độ trễ RS chấp nhận token mới. **Không ghi nguyên refresh token hoặc access token vào metric hay log.**

## 15. Bài toán thực hành: ứng dụng báo cáo trong một phiên 45 phút

Giả sử AS cấp cho một người dùng:

```json
{
  "access_token": "otk_report_A",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "reports.read",
  "refresh_token": "rt_report_1"
}
```

Token dành cho `https://reports-api.example.test` theo chính sách AS. Client muốn duy trì phiên 45 phút nếu người dùng và grant vẫn hợp lệ:

| Thời điểm minh họa | Sự kiện | Hành động |
| --- | --- | --- |
| 09:00 | Client nhận token A, hạn 10 phút | Bảo vệ token, ghi lại thời điểm hết hạn dự kiến |
| 09:09 | Token A gần hết hạn | Chỉ một request refresh dùng `rt_report_1` |
| 09:09 | AS xác minh grant và rotation | Cấp token B, có thể cấp `rt_report_2` |
| 09:10 | Client gọi RS bằng token B | RS xác minh token B qua introspection và kiểm tra `reports.read` |
| 09:20 | Quản trị viên rút quyền xem báo cáo | AS cập nhật quyền/grant, áp dụng revoke khi cần |
| 09:29 | Client dùng refresh token còn lại để xin token mới | AS không được tái cấp quyền `reports.read` đã bị rút |
| 09:45 | Người dùng đăng xuất | Client xóa token và yêu cầu revoke theo chính sách nếu AS hỗ trợ |

Các mốc thời gian chỉ là ví dụ, không phải giá trị chuẩn. Nếu token B đã cấp trước lúc thu hồi quyền và RS đang cache `active: true`, **RS có thể nhận biết chậm**, tùy TTL, invalidation và đồng bộ trạng thái. Do đó, **kiểm soát token issuance và xác minh token là hai phần phải được đánh giá cùng nhau**.

Để giải quyết bài tập, hãy trả lời: (1) sau thời điểm 09:20, AS cần từ chối hoặc thu hẹp những lần refresh nào; (2) RS phải làm gì khi nhận token đã cấp trước thu hồi; (3) điều gì xảy ra nếu Client nhận response refresh không đầy đủ tại 09:09; (4) đội vận hành đo thời gian thu hồi thực tế như thế nào?

## 16. Những hiểu lầm thường gặp

1. **“Refresh token grant gia hạn chính access token cũ.”** Không. Nó yêu cầu AS **phát hành access token mới**.
2. **“Mọi Client đều được cấp refresh token.”** Không. Việc cấp token phụ thuộc loại grant, Client và chính sách AS.
3. **“Refresh token được dùng để gọi API khi access token hết hạn.”** Không. Refresh token chỉ đến token endpoint của AS.
4. **“Chỉ cần refresh token là AS phải cấp token mới.”** Không. AS còn xác minh Client, grant, thời hạn, rotation, scope và quyền hiện hành.
5. **“Refresh có thể xin thêm scope bất kỳ.”** Không. Scope yêu cầu không được vượt grant đã cấp.
6. **“Phát refresh token mới đồng nghĩa Client có thể giữ cả token cũ để dự phòng.”** Không nếu AS áp dụng rotation làm token cũ hết hiệu lực.
7. **“Có lỗi mạng thì retry refresh token cũ vô hạn.”** Không. AS có thể đã tiêu thụ token cũ trước khi response thất lạc.
8. **“Access token mới là opaque thì RS có thể bỏ introspection vì vừa refresh thành công.”** Không. RS phải xác minh token mới bằng cơ chế tin cậy.
9. **“Refresh thành công có nghĩa access token cũ đã bị thu hồi.”** Không bắt buộc; chính sách AS quyết định việc này.
10. **“Thêm thời gian sống cho cache introspection sẽ giúp gia hạn phiên.”** Sai. Cache chỉ lưu trạng thái đã xác minh; nó không thay đổi `exp` hoặc quyền của token.

## 17. Câu hỏi tự kiểm tra

1. Trong refresh token grant, những tham số request nào bắt buộc theo RFC 6749?
2. Vì sao token endpoint phải xác thực confidential Client và bảo đảm refresh token thuộc đúng Client đó?
3. `expires_in` trong token response mô tả thời hạn của access token hay refresh token?
4. Nếu Client muốn thay `scope=reports.read` thành `reports.write` khi refresh, AS nên kiểm tra điều gì?
5. Refresh token rotation giúp phát hiện replay bằng cách nào? Vì sao cần cập nhật nguyên tử?
6. Vì sao hai request refresh đồng thời có thể khiến một phiên bị từ chối?
7. Làm gì khi AS đã tiêu thụ refresh token nhưng response bị mất?
8. RS xác minh opaque access token mới ra sao sau khi Client refresh thành công?
9. Nếu người dùng bị rút quyền giữa phiên, AS và RS phải phối hợp ở những điểm nào?
10. Cần phân biệt `invalid_grant` với AS timeout như thế nào để tránh retry hoặc đăng xuất sai?

**Ghi nhớ:** **Refresh token grant** là cơ chế **Client gửi refresh token đến token endpoint của Authorization Server để xin access token mới** trong phạm vi quyền còn được phép. AS phải kiểm tra **Client, refresh token, grant, thời hạn, trạng thái thu hồi, scope, audience và ràng buộc bảo mật**, đồng thời quản lý rotation/reuse theo chính sách. Với **opaque access token**, Resource Server vẫn xác minh token mới qua introspection hoặc cơ chế tin cậy tương đương; cache và xử lý lỗi phải bảo đảm rằng quyền đã bị rút không tiếp tục được chấp nhận vượt giới hạn an ninh.
