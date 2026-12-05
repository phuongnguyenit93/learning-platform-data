# Quản lý phiên tại Authorization Server với opaque access token

> **Chương:** Authorization Server  
> **Chủ đề:** Quản lý phiên  
> **Phạm vi:** OAuth 2.0, opaque access token, Authorization Server (AS), Resource Server (RS) và cơ chế Token Introspection.  
> **Mục tiêu:** Thiết kế vòng đời phiên đăng nhập, quyền cấp token, refresh token và thu hồi một cách nhất quán; hiểu tác động của đăng xuất, cache, sự cố mạng và nhiều thiết bị đến quyết định xác thực.

## 1. “Phiên” trong hệ thống OAuth 2.0 nghĩa là gì?

Một người đăng nhập trên trình duyệt, nhận access token, gọi API rồi bấm **Đăng xuất**. Nghe có vẻ mọi thứ đều thuộc “một phiên”, nhưng thực tế có nhiều thực thể có **thời hạn, nơi lưu và cách thu hồi khác nhau**. Không phân biệt chúng sẽ dẫn đến những lỗi như người dùng đăng xuất rồi access token vẫn gọi API được, hoặc một trình duyệt hết cookie nhưng refresh token của ứng dụng di động vẫn còn.

| Khái niệm | Tồn tại ở đâu? | Mục đích | Khi hết hạn/thu hồi |
| --- | --- | --- | --- |
| **Phiên đăng nhập tại AS (AS login session)** | Trình duyệt giữ session cookie; AS giữ trạng thái hoặc xác thực cookie bằng cơ chế an toàn | Ghi nhận lần người dùng đã xác thực với AS để phục vụ các tương tác tiếp theo, ví dụ đăng nhập một lần (SSO) | Người dùng có thể phải xác thực lại với AS; token đã cấp **không tự động** bị thu hồi |
| **Phiên của ứng dụng (application session)** | Cookie/session riêng của ứng dụng hoặc BFF | Duy trì trạng thái đăng nhập trong chính ứng dụng | Ứng dụng ngừng công nhận phiên; AS login session và OAuth token có thể vẫn còn |
| **Authorization grant** | AS lưu quyền mà resource owner/client đã được cấp theo cơ chế grant | Xác định client được nhận token gì, scope và tài nguyên nào | AS có thể ngăn cấp token tiếp và thu hồi token liên quan theo chính sách |
| **Access token** | Client giữ token; AS quản lý trạng thái nếu là reference token | Cho phép client trình token tới RS trong phạm vi được cấp | RS từ chối khi token không còn hiệu lực hoặc sai audience/scope |
| **Refresh token / token family** | Client giữ bí mật; AS quản lý trạng thái, rotation/binding | Xin access token mới mà không phải lặp toàn bộ luồng ủy quyền | Không thể xin access token mới sau khi refresh token/grant bị vô hiệu hóa |
| **Trạng thái quyền tại RS** | Database/ACL/tenant/role nghiệp vụ | Kiểm tra được phép thao tác trên tài nguyên cụ thể hay không | RS từ chối thao tác dù access token vẫn `active: true` |

**OAuth 2.0 không quy định một mô hình session đăng nhập chung hoặc một endpoint logout phổ quát.** Authorization Server có thể tổ chức phiên đăng nhập để phục vụ grant có người dùng, còn OpenID Connect (OIDC) cung cấp các khái niệm và đặc tả bổ sung về đăng nhập/đăng xuất. Vì thế, khi nói “thu hồi phiên” phải chỉ rõ **phiên nào**, **token nào**, **thiết bị nào**, và **mức độ đồng bộ thu hồi** mong muốn.

Đối với `client_credentials`, access token có thể chỉ đại diện cho client dịch vụ và **không có phiên người dùng**. Không thiết kế mọi access token đều phải liên kết với `login_session_id`.

## 2. Các mối liên kết cần mô hình hóa

Giả sử một người dùng mở hai trình duyệt và một ứng dụng di động. Authorization Server có thể quản lý quan hệ logic:

```mermaid
flowchart TD
    U[Người dùng customer-42]
    S1[AS login session: browser A]
    S2[AS login session: browser B]
    G1[OAuth grant: web client]
    G2[OAuth grant: mobile client]
    RT1[Refresh token family: web]
    RT2[Refresh token family: mobile]
    T1[Opaque access token 1]
    T2[Opaque access token 2]
    T3[Opaque access token 3]
    RS[Orders Resource Server]
    U --> S1
    U --> S2
    S1 -. xác thực khi cấp quyền .-> G1
    S2 -. có thể xác thực thêm .-> G1
    U --> G2
    G1 --> RT1
    G2 --> RT2
    RT1 --> T1
    RT1 --> T2
    RT2 --> T3
    T1 --> RS
    T2 --> RS
    T3 --> RS
```

Sơ đồ là **một ví dụ thiết kế**, không phải quan hệ bắt buộc của OAuth: grant có thể tồn tại lâu hơn session trình duyệt, một người dùng có thể có nhiều grant, và một grant có thể phát hành nhiều access token nối tiếp nhau. Mối liên kết giữa grant và phiên đăng nhập nếu có cần được thiết kế tường minh.

Có thể biểu diễn mỗi thực thể bằng định danh **nội bộ** khác với bí mật mà client nắm:

```text
user_id            = customer-42
as_login_session   = session-870
app_session        = app-session-550
oauth_grant_id     = grant-610
refresh_family_id  = family-044
access_token_id    = token-913
opaque_token       = <random-secret-known-to-client>
```

Không dùng `session_id`, `grant_id` hoặc `token_id` tuần tự làm bearer token. Định danh nội bộ hỗ trợ liên kết và audit; bearer token/cookie là bí mật cần bảo vệ riêng.

## 3. Tạo và duy trì phiên đăng nhập tại Authorization Server

Một Authorization Server hỗ trợ luồng **authorization code** tương tác thường phải biết người dùng đã xác thực với AS chưa để quyết định có cần màn hình đăng nhập lại khi client xin cấp quyền. Quá trình điển hình:

1. Client chuyển trình duyệt đến authorization endpoint của AS cùng yêu cầu cấp quyền đã được bảo vệ (`state`, PKCE, redirect URI hợp lệ và các yêu cầu khác theo cấu hình).
2. AS xác định trình duyệt đang có **AS login session** hợp lệ hay không. Nếu chưa, AS xác thực người dùng bằng phương pháp được cấu hình, có thể gồm MFA.
3. AS tạo hoặc luân chuyển session identifier, ghi nhận thời điểm xác thực, mức độ xác thực, thời điểm hoạt động và ràng buộc bảo mật.
4. AS cấp cookie phiên qua HTTPS với các thuộc tính bảo vệ thích hợp.
5. Sau khi xử lý consent/chính sách cấp quyền, AS tạo authorization code; client đổi code lấy token tại token endpoint theo quy trình OAuth.
6. Các lần tương tác tiếp theo có thể tận dụng AS login session, nhưng AS vẫn phải kiểm xem yêu cầu hiện tại cần xác thực lại hoặc nâng mức bảo đảm hay không.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant SS as Session Store
    B->>C: Mở chức năng cần đăng nhập
    C-->>B: Redirect tới AS /authorize
    B->>AS: GET /authorize + AS cookie nếu có
    AS->>SS: Xác minh AS login session
    alt Chưa có session hợp lệ
        AS-->>B: Màn hình xác thực
        B->>AS: Người dùng xác thực và MFA khi cần
        AS->>SS: Tạo/luân chuyển session
        AS-->>B: Set-Cookie session an toàn
    end
    AS->>AS: Kiểm grant, client, consent, PKCE
    AS-->>B: Redirect authorization code
    B->>C: Chuyển code + state
    C->>AS: POST /token + code verifier
    AS-->>C: Opaque access token và có thể refresh token
```

Cookie AS và token OAuth phục vụ hai hướng giao tiếp khác nhau: cookie được trình duyệt gửi tới **AS**, còn access token được client gửi tới **RS**. Tránh coi cookie AS là access token rồi chuyển thẳng tới API nghiệp vụ.

### Thuộc tính cookie và bảo vệ session

Nếu dùng cookie phiên tại AS, cấu hình cần cân nhắc:

- `Secure`: chỉ truyền qua HTTPS; áp dụng HSTS và TLS đúng chuẩn.
- `HttpOnly`: ngăn JavaScript đọc trực tiếp cookie, giảm một số hậu quả của XSS.
- `SameSite=Lax` hoặc `Strict` khi phù hợp luồng redirect; chỉ dùng `SameSite=None; Secure` khi có nhu cầu cross-site được kiểm soát.
- `Path`, `Domain` hẹp nhất phù hợp; xem xét tiền tố cookie `__Host-` khi mô hình cho phép.
- Session identifier ngẫu nhiên, không đoán được; luân chuyển khi đăng nhập, nâng mức xác thực hoặc thay đổi đặc quyền để giảm nguy cơ **session fixation**.
- Kiểm soát CSRF cho các hành động nhạy cảm như logout, consent và thay đổi cài đặt; `SameSite` không phải biện pháp thay thế duy nhất cho CSRF protection.
- Thời hạn nhàn rỗi và tuyệt đối, chính sách xác thực lại, giới hạn thiết bị và thông báo phiên bất thường.

Ngay cả `HttpOnly` cũng không loại bỏ mọi rủi ro XSS: mã độc cùng origin có thể gửi những request mà trình duyệt tự đính kèm cookie. Cần kết hợp phòng XSS, CSRF, kiểm soát origin, xác thực lại khi nhạy cảm và giám sát.

## 4. Mô hình lưu trạng thái phiên

Authorization Server cần một cách nhất quán để lưu và kiểm tra session. Một schema logic minh họa (không bắt buộc theo OAuth):

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `session_id` | `session-870` | Định danh nội bộ cho phiên |
| `session_lookup_hash` | HMAC của cookie phiên | Tra cứu mà không cần lưu nguyên session secret |
| `subject_id` | `customer-42` | Chủ thể đã xác thực |
| `created_at` | UTC timestamp | Thời điểm phiên được lập |
| `authenticated_at` | UTC timestamp | Thời điểm xác thực gần nhất đủ mức yêu cầu |
| `last_activity_at` | UTC timestamp | Thời điểm hoạt động có ý nghĩa theo chính sách |
| `idle_expires_at` | UTC timestamp | Thời hạn khi không hoạt động |
| `absolute_expires_at` | UTC timestamp | Hạn tuyệt đối bất kể có hoạt động |
| `revoked_at` | `null` hoặc timestamp | Thời điểm phiên bị vô hiệu hóa |
| `auth_methods` / `assurance` | `pwd + mfa` | Phương pháp/mức độ xác thực phục vụ bước tăng bảo đảm |
| `device_label` | `Laptop` | Thông tin hiển thị, không được tin làm định danh bảo mật độc lập |
| `session_version` | `6` | Hỗ trợ từ chối trạng thái cũ hoặc kiểm soát cạnh tranh |

Thông tin thiết bị, địa chỉ IP, vị trí và user-agent nếu thu thập cần giới hạn theo nhu cầu chống gian lận, giảm rò rỉ và tuân thủ chính sách riêng tư. Không dựa **chỉ** vào IP hay user-agent để chứng minh phiên hợp lệ: người dùng có thể chuyển mạng, còn giá trị header có thể bị giả mạo.

Phiên có thể có các trạng thái logic sau:

```mermaid
stateDiagram-v2
    [*] --> Unauthenticated
    Unauthenticated --> Active: Xác thực thành công
    Active --> Active: Hoạt động hợp lệ và cập nhật idle deadline
    Active --> ReauthenticationRequired: Yêu cầu xác thực lại / step-up
    ReauthenticationRequired --> Active: Xác thực lại thành công
    Active --> Expired: Quá idle hoặc absolute deadline
    Active --> Revoked: Đăng xuất / khóa phiên / chính sách
    ReauthenticationRequired --> Revoked: Vô hiệu hóa
    Expired --> [*]
    Revoked --> [*]
```

Đây là mô hình phục vụ **AS login session**, không nên đồng nhất trạng thái `Active` của session với trường `active` của **introspection access token**. Hai trạng thái có thể được liên kết bằng chính sách, nhưng không bắt buộc tương đương.

### Lưu session trong database hay cookie?

Hai nhóm phương án phổ biến là:

- **Session server-side:** cookie chứa một bí mật ngẫu nhiên; AS tra cứu bản ghi session. Thu hồi dễ vì có trạng thái tập trung, nhưng phụ thuộc session store và cache.
- **Session tự mang dữ liệu có bảo vệ mật mã:** cookie chứa dữ liệu có chữ ký hoặc mã hóa; AS có thể xác minh một phần cục bộ. Việc thu hồi sớm vẫn cần denylist, phiên bản session hoặc một nguồn trạng thái bổ sung.

Dù chọn cách nào, **thời hạn phiên, luân chuyển khóa, chống phát lại và sự nhất quán thu hồi** vẫn cần giải quyết. Không đưa thông tin nhạy cảm vào cookie chỉ được ký, vì chữ ký bảo vệ tính toàn vẹn chứ không mã hóa dữ liệu.

## 5. Idle timeout, absolute timeout và hạn access token

Trong quản lý phiên, cần thiết kế riêng ít nhất ba mốc:

- **Idle timeout:** phiên AS ngừng hợp lệ sau một khoảng không có hoạt động được AS công nhận; ví dụ 15 phút không có tương tác. Không bắt buộc mọi request đến RS phải cập nhật `last_activity_at` của phiên AS.
- **Absolute timeout:** thời điểm phiên AS chắc chắn hết hạn, dù người dùng liên tục hoạt động; ví dụ 8 giờ từ lúc đăng nhập hoặc mốc tái xác thực theo chính sách.
- **Access token expiry:** `exp` của token được cấp, ví dụ sau 10 phút. Thời gian sống token độc lập với thời gian sống của cookie trừ khi AS thiết kế ràng buộc riêng.

Một ví dụ:

```text
08:00  Người dùng xác thực tại AS.
       AS session absolute expiry = 16:00.
       AS session idle expiry     = 08:15.

08:03  Client nhận opaque access token (hết hạn 08:13).

08:10  Client gọi Orders API.
       RS introspect token -> active=true.
       Không mặc nhiên cập nhật idle timer của AS session.

08:15  AS session hết hạn do không có tương tác AS.
       Access token đã hết hạn từ 08:13.
       Refresh grant có thể còn hoặc đã bị chặn tùy chính sách.

16:00  Mốc hết hạn tuyệt đối, kể cả session đã được gia hạn nhàn rỗi.
```

Số phút/giờ là **ví dụ thiết kế**, không phải quy định chung của OAuth. Những sản phẩm rủi ro cao có thể cần hạn ngắn hơn và xác thực lại ngay trước thao tác nhạy cảm.

### Gia hạn phiên khác gia hạn token

Khi người dùng hoạt động hợp lệ, AS có thể gia hạn idle deadline theo chính sách. Điều đó **không có nghĩa** AS tự kéo dài `exp` của một access token đã phát hành. Client cần nhận access token mới qua quy trình OAuth được phép; không được tự sửa chuỗi opaque token hay gắn hạn sử dụng mới.

Ngược lại, refresh token có thể giúp client xin access token mới **khi phiên đăng nhập tại AS đã hết hạn**, nếu chính sách grant/refresh token cho phép. Nếu sản phẩm yêu cầu hết phiên AS là phải ngừng cấp token mới, AS phải bổ sung kiểm tra ràng buộc đó vào refresh flow; không tự giả định OAuth làm sẵn.

## 6. Đăng xuất: phải xác định chính xác phạm vi

Một nút **Đăng xuất** có thể mang nhiều ngữ nghĩa. Trước khi triển khai, thiết kế nên ghi rõ người dùng muốn:

1. **Đăng xuất ứng dụng hiện tại:** vô hiệu hóa app session/cookie của ứng dụng. Có thể không ảnh hưởng AS SSO session, access token hoặc refresh token ở nơi khác.
2. **Đăng xuất khỏi Authorization Server:** vô hiệu hóa AS login session của trình duyệt đó. Các access token đã cấp không mặc nhiên mất hiệu lực.
3. **Đăng xuất thiết bị hiện tại:** thu hồi phiên và các refresh grant/token family gắn với thiết bị đó theo liên kết được AS quản lý; tùy chính sách có thể thu hồi cả access token.
4. **Đăng xuất mọi thiết bị:** vô hiệu hóa toàn bộ session/grant/token thuộc phạm vi tài khoản được xác định và đồng bộ đến các RS trong giới hạn thời gian cho phép.

**Không có một endpoint logout OAuth 2.0 chuẩn dùng chung cho mọi sản phẩm.** Nếu hệ thống dùng OpenID Connect, có thể áp dụng các đặc tả logout tương ứng như **RP-Initiated Logout**, **Front-Channel Logout** và **Back-Channel Logout** khi các bên hỗ trợ. Các thông báo logout này chủ yếu liên quan session đăng nhập/SSO; **không mặc định tương đương thu hồi toàn bộ OAuth access token**. Muốn thu hồi token, cần chính sách và bước revocation cụ thể.

### Ví dụ đăng xuất một thiết bị

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as Web App / BFF
    participant AS as Authorization Server
    participant DB as Session / Grant Store
    participant R as Orders Resource Server
    U->>C: Đăng xuất thiết bị này
    C->>C: Vô hiệu ứng dụng session và xóa cookie phù hợp
    C->>AS: Yêu cầu thu hồi grant/refresh token (nếu được phép)
    AS->>DB: Đánh dấu refresh family/grant bị thu hồi
    AS->>DB: Vô hiệu access token liên quan nếu chính sách yêu cầu
    AS-->>C: Kết quả yêu cầu thu hồi
    C-->>U: Giao diện đăng xuất
    R->>AS: Introspect lần tiếp theo
    AS-->>R: active=false nếu access token đã bị thu hồi
```

Sơ đồ minh họa chính sách chủ động **vô hiệu hóa access token liên quan**. Nếu chỉ xóa cookie app hoặc AS session mà không có bước thu hồi tương ứng, RS có thể tiếp tục chấp nhận opaque access token đến `exp`.

**RFC 7009** định nghĩa endpoint thu hồi token và lưu ý việc thu hồi refresh token có thể kéo theo các access token thuộc cùng grant theo chính sách/khả năng hỗ trợ của AS; không nên suy đoán mọi AS sẽ thu hồi ngay toàn bộ token có liên quan. Cần kiểm thử hành vi thực tế.

### Cảnh giác CSRF và logout giả mạo

Hành động đăng xuất, nhất là đăng xuất mọi thiết bị, có thể gây gián đoạn lớn. Các request thay đổi trạng thái đăng nhập/consent nên có bảo vệ CSRF và xác thực phù hợp. Không để một liên kết GET không kiểm soát đủ điều kiện làm thao tác thu hồi trên diện rộng.

## 7. Refresh token và phiên dài hạn

AS thường sử dụng **refresh token** để cho client nhận access token mới mà không yêu cầu tương tác với người dùng ở mỗi lần access token hết hạn. Về mặt bảo mật, refresh token là credential **nhạy cảm và sống lâu hơn** access token; AS cần quản lý vòng đời riêng, không dùng cùng hạn và cùng nơi lưu mặc định.

Một số chính sách điển hình:

| Chính sách | Cách làm | Lợi ích / đánh đổi |
| --- | --- | --- |
| **Refresh token rotation** | Khi refresh thành công, cấp refresh token mới, vô hiệu token cũ trong cùng family | Phát hiện khả năng phát lại khi token cũ xuất hiện; cần xử lý đồng thời và lưu trạng thái |
| **Sender-constrained refresh token** | Ràng buộc token với khóa/chứng chỉ của client theo cơ chế phù hợp | Hạn chế dùng refresh token đánh cắp nếu không có khóa tương ứng |
| **Idle expiry** | Refresh family hết hiệu lực khi không sử dụng trong khoảng định trước | Giới hạn credential ít được dùng kéo dài |
| **Absolute expiry** | Không gia hạn vượt quá hạn tổng kể từ lần cấp ban đầu | Hạn chế phiên dài vô hạn |
| **Per-device grant/family** | Mỗi cài đặt/thiết bị có refresh family riêng | Cho phép đăng xuất một thiết bị mà không ảnh hưởng tất cả |
| **Risk-triggered revocation** | Khóa family/grant khi có hành vi bất thường hoặc nghi ngờ bị lộ | Hạn chế phát lại, nhưng có thể yêu cầu người dùng đăng nhập lại |

Theo khuyến nghị bảo mật OAuth hiện đại, refresh token cho **public client** cần có biện pháp phát hiện phát lại phù hợp, thường là **rotation hoặc sender constraint**. Khi triển khai rotation, phải xử lý cạnh tranh: hai request refresh gần đồng thời không được khiến cả hai cùng tạo hai nhánh token sống độc lập.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant F as Refresh Family Store
    C->>AS: POST /token refresh_token=R1
    AS->>F: Giao dịch: kiểm R1 còn là current
    F-->>AS: Hợp lệ, khóa/đánh dấu R1 đã sử dụng
    AS->>F: Lưu R2 current + access token metadata
    AS-->>C: Access token A2 + refresh token R2
    C->>AS: Gửi lại R1 cũ (phát lại/race)
    AS->>F: R1 đã được dùng
    AS->>F: Áp dụng chính sách phát hiện reuse/thu hồi family
    AS-->>C: Từ chối hoặc xử lý theo chính sách an toàn
```

Không thể xác định mọi lần dùng lại `R1` đều chắc chắn là tấn công: mạng chập chờn hoặc retry có thể tạo tình huống tương tự. Tuy vậy AS cần có quy tắc nhất quán, cơ chế phát hiện/phản ứng và không cho phép token cũ tiếp tục nhân bản refresh family. Không log refresh token thô để điều tra.

## 8. Liên kết trạng thái phiên với opaque access token

**Opaque token giúp AS kiểm trạng thái tập trung, nhưng không tự quy định access token phụ thuộc vào AS login session.** Có hai chính sách cơ bản:

**Chính sách A – token độc lập sau cấp phát.** Khi AS login session hết hạn hoặc bị xóa, access token vẫn có thể `active: true` cho đến `exp` hoặc đến khi token/grant bị thu hồi riêng. Phù hợp khi client tiếp tục làm việc nền hoặc grant phải tồn tại độc lập với tương tác trình duyệt.

**Chính sách B – token phụ thuộc trạng thái phiên/grant.** AS lưu liên kết `token -> grant -> session` hoặc một phiên bản trạng thái tương đương; introspection chỉ báo `active: true` khi mọi điều kiện liên quan còn hợp lệ. Đăng xuất hoặc khóa grant có thể làm token mất hiệu lực ở lần tra cứu mới. Cần giải thích rõ với client vì nó có thể mất token trước `exp`.

| Sự kiện | Chính sách A | Chính sách B |
| --- | --- | --- |
| Cookie AS hết hạn do idle | Token đã cấp có thể tiếp tục active | Có thể inactive nếu policy buộc token theo phiên |
| Người dùng đăng xuất SSO | Cần thu hồi token/grant riêng nếu muốn chặn API | Policy có thể tự đánh dấu access token inactive |
| Refresh token family bị thu hồi | Ngăn refresh, còn access token cũ tùy chính sách | Có thể inactive nếu introspection kiểm family/grant |
| AS session store không sẵn sàng | Introspection có thể vẫn xử lý nếu không phụ thuộc session | Không đủ dữ liệu để xác minh điều kiện phiên, cần fail closed |

Không nên tự động gắn **client credentials** hoặc tích hợp máy–máy vào AS login session. Những token không đại diện người dùng cuối nên được kiểm theo chính sách client/grant của chính chúng.

### Pseudocode xác minh phiên tại Authorization Server

Ví dụ giả định hệ thống áp dụng **chính sách B** cho access token của người dùng tương tác, nhưng cho phép client credentials độc lập. Hàm này biểu diễn logic miền, không phải toàn bộ server HTTP:

```javascript
async function introspectReferenceToken(rawToken, authenticatedRs) {
  // authenticateResourceServer() chạy trước hàm này.
  const lookup = hmacTokenLookup(rawToken);
  const token = await tokenStore.findByLookup(lookup);
  if (!token) return { active: false };

  const now = Math.floor(Date.now() / 1000);
  if (token.revokedAt || now >= token.expiresAt) {
    return { active: false };
  }
  if (token.notBefore != null && now < token.notBefore) {
    return { active: false };
  }

  // Tra cứu nguồn trạng thái đáng tin cậy.
  const grant = await grantStore.get(token.grantId);
  if (!grant || grant.revokedAt) return { active: false };

  if (token.requiresLiveAsSession) {
    const session = await sessionStore.get(token.asSessionId);
    if (
      !session ||
      session.revokedAt ||
      now >= session.idleExpiresAt ||
      now >= session.absoluteExpiresAt
    ) {
      return { active: false };
    }
  }

  // Giới hạn thông tin AS tiết lộ cho từng RS.
  if (!mayIntrospect(authenticatedRs, token.audiences)) {
    return { active: false };
  }

  return {
    active: true,
    client_id: token.clientId,
    sub: token.subjectId ?? undefined,
    scope: token.scopes.join(" "),
    aud: token.audiences,
    iss: "https://auth.example.com",
    exp: token.expiresAt,
  };
}
```

**Điều kiện vận hành thiết yếu:** `tokenStore`, `grantStore` hoặc `sessionStore` bị timeout/lỗi phải phát sinh **lỗi hạ tầng**, không được ngầm chuyển thành trạng thái `active: true`. AS cũng không nên báo `active: false` chỉ vì mạng lỗi nếu muốn RS phân biệt lỗi hệ thống với token thực sự không hợp lệ. Caller introspection phải được xác thực, response có schema hợp lệ, endpoint được bảo vệ qua HTTPS và có giới hạn thời gian chờ.

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), `active` là trường bắt buộc; các metadata như `sub`, `scope`, `aud`, `exp`, `iss` là tùy chọn theo chuẩn. Trong ví dụ này AS cam kết trả đủ các claim cần thiết để RS kiểm token, và RS vẫn **phải tự kiểm audience, scope, issuer, thời hạn và quyền nghiệp vụ**; `active: true` không phải quyết định “cho phép mọi API”.

## 9. Đăng xuất nhiều thiết bị và thu hồi hàng loạt

Một tài khoản có thể có phiên trình duyệt, ứng dụng iOS, ứng dụng Android và các refresh family khác nhau. Quản lý phiên hiệu quả nên cho người dùng hoặc quản trị viên thấy và kiểm soát:

- **Danh sách phiên/thiết bị:** thời điểm đăng nhập, lần hoạt động gần đây, nhãn thiết bị, tình trạng hiện tại; thông tin hiển thị phải được giới hạn và không lộ token.
- **Đăng xuất phiên này:** chỉ vô hiệu hóa session/grant/family được chỉ định.
- **Đăng xuất thiết bị khác:** định danh đúng phiên/grant liên quan và thu hồi các credential đó.
- **Đăng xuất mọi thiết bị:** có cơ chế thu hồi có thể mở rộng tới hàng loạt session/grant và token, tránh quét đồng bộ khổng lồ trong request người dùng.
- **Đổi mật khẩu / nghi ngờ lộ tài khoản:** policy có thể yêu cầu xác thực lại, nâng cấp MFA và thu hồi các phiên phù hợp.

### Cách thực hiện thu hồi hàng loạt

Một lựa chọn là đánh dấu `revoked_at` cho mọi session/grant/token liên quan. Cách khác là dùng **phiên bản trạng thái người dùng**:

```text
user.auth_version = 7
token.auth_version_at_issue = 7

Khi thu hồi toàn bộ phiên:
  user.auth_version = 8

Introspection:
  token.auth_version_at_issue != user.auth_version
  => inactive (nếu policy áp dụng cho loại token đó)
```

Phiên bản ở đây là **một mẫu triển khai tùy chọn**, không phải claim OAuth tiêu chuẩn. Cần xử lý đồng bộ atomic, cache, nhất quán đọc và các loại grant khác nhau. Đặc biệt, việc tăng phiên bản không tự động thông báo đến các RS đang cache `active: true`; vẫn cần giới hạn TTL hoặc invalidation.

Để tránh sai sót khi người dùng mở nhiều tab/thiết bị, thao tác thu hồi phải định danh đúng mục tiêu và idempotent. Một request logout gửi lặp lại không được làm phiên đã thu hồi sống lại. AS không nên khôi phục token cũ; khi cần quyền lại phải cấp token mới theo quy trình hợp lệ.

## 10. Cache và độ mới của quyết định thu hồi phiên

Cùng một opaque access token có thể được dùng nhiều lần. RS thường cache phản hồi introspection để giảm số lần gọi AS. Vì vậy **thu hồi phiên tại AS không nhất thiết được RS nhìn thấy ngay**.

```text
09:00:00  RS introspect token A -> active=true, cache 30 giây.
09:00:04  AS nhận lệnh đăng xuất và thu hồi grant của A.
09:00:05  RS vẫn có thể dùng cache -> chấp nhận A.
09:00:30  Cache hết hạn, RS introspect lại -> active=false.
```

Tình huống này giả định policy liên kết token A với grant bị thu hồi. Nếu logout chỉ xóa app cookie mà không thu hồi grant, token A còn có thể active ngay cả khi cache hết hạn.

Một công thức TTL minh họa, khi AS cung cấp `exp`:

```text
ttl = max(0, min(max_cache_ttl, exp - now - safety_margin))
```

Để thu hồi nhanh, cần đồng thời xem xét:

| Nơi chứa trạng thái/copy | Rủi ro | Phương án |
| --- | --- | --- |
| **AS session store** | Phiên đã thu hồi nhưng replica đọc bản cũ | Nhất quán phù hợp, theo dõi replication lag |
| **Grant/refresh family store** | Một AS replica chưa thấy grant bị khóa | Transaction, sự kiện đồng bộ và giới hạn độ trễ |
| **Cache nội bộ của AS** | AS vẫn xem phiên hoặc grant là active | Invalidation theo session/grant/version |
| **RS introspection cache** | RS tiếp tục dùng `active: true` cũ | TTL ngắn, invalidation, kiểm expiry mọi request |
| **API Gateway / sidecar** | Cache hoặc xác thực ủy nhiệm chưa cập nhật | Quản lý TTL/invalidations tại mọi điểm kiểm token |
| **ACL/tenant cache của RS** | Quyền trên đối tượng đổi nhưng token vẫn hợp lệ | Tách kiểm quyền đối tượng khỏi kiểm token |

Một hệ thống yêu cầu “đăng xuất mọi thiết bị có hiệu lực trong vòng 10 giây” phải đo **thời gian tính từ lúc AS xác nhận thu hồi cho đến khi tất cả RS liên quan từ chối token**, kể cả khi có lỗi replica hoặc sự kiện invalidation đến muộn. Không nên ghi SLA 10 giây chỉ vì database cập nhật trong 10 giây.

### Cache kết quả introspection phải phân biệt ngữ cảnh

Nếu có nhiều issuer, audience hoặc mức quyền introspection, cache key cần phân biệt đúng ngữ cảnh, ví dụ HMAC token + issuer + định danh RS. Không đưa bearer token thô vào log hoặc nhãn metric. Khi cache còn hạn, RS vẫn kiểm `exp` và quyền nghiệp vụ trên request hiện tại. Không tiếp tục phục vụ dựa trên cache đã quá TTL chỉ vì AS lỗi.

## 11. Xử lý sự cố trong quản lý phiên

AS thường là hạ tầng chung của nhiều dịch vụ. Session store, grant store và token store có thể trở thành điểm lỗi chung nếu không thiết kế dự phòng.

| Tình huống | Ứng xử phù hợp |
| --- | --- |
| AS login session hết hạn | Tương tác yêu cầu xác thực lại; chỉ ảnh hưởng token/grant nếu chính sách quy định |
| Refresh token đã thu hồi | Từ chối đổi token mới; quyết định vô hiệu access token cũ theo phạm vi thu hồi |
| Introspection trả `{"active": false}` | RS từ chối token, thường `401 invalid_token` |
| Introspection trả `401` do RS sai credential | RS coi là lỗi xác thực giữa dịch vụ; fail closed, thường trả `503` cho client |
| AS không đọc được session/grant store | Không tạo ra kết quả token hợp lệ khi chưa xác minh; trả lỗi hạ tầng thích hợp |
| Lỗi mạng khi RS introspect | RS chỉ dùng cache **còn hiệu lực** nếu chính sách cho phép; không fail open |
| Hai lệnh logout/refresh xảy ra đồng thời | Dùng transaction, version/CAS hoặc cơ chế đồng bộ bảo đảm không tái kích hoạt credential cũ |
| Replica chưa nhận sự kiện thu hồi | Theo dõi lag, cấu hình consistency cho thao tác nhạy cảm, có giới hạn thời gian áp dụng |

Nếu một RS cần phiên vẫn còn hiệu lực nhưng chính dữ liệu session không thể đọc được, việc xử lý an toàn là **không cho phép request khi chưa có bằng chứng xác minh**. Hệ thống có thể trả lỗi tạm thời cho client để phân biệt sự cố hạ tầng với người dùng sai token.

### Chỉ báo vận hành và giám sát

Các chỉ báo hữu ích gồm:

- Số phiên active, số phiên hết hạn/thu hồi và tỷ lệ đăng nhập lại.
- Tỷ lệ lỗi login, MFA, refresh, reuse refresh token và số lần thu hồi bất thường.
- Thời gian phản hồi `/authorize`, `/token`, `/introspect`, `/revoke`.
- Tỷ lệ cache hit và timeout introspection theo RS.
- Thời gian từ một lệnh thu hồi được ghi nhận đến lúc token bị từ chối tại RS; đo p95/p99 và trường hợp tệ nhất theo mục tiêu vận hành.
- Tỷ lệ xác thực thất bại từ RS hoặc client; quan sát dấu hiệu dò session/token.

Dùng correlation ID và định danh nội bộ được bảo vệ để audit. Không log cookie phiên, access token, refresh token hay mật khẩu. Giới hạn retention của log/metadata theo chính sách bảo mật và quyền riêng tư.

## 12. Các rủi ro bảo mật chính

| Rủi ro | Ví dụ | Biện pháp |
| --- | --- | --- |
| **Session fixation** | Kẻ tấn công ép trình duyệt dùng một session identifier biết trước | Luân chuyển ID sau xác thực, không chấp nhận ID do client tự tạo |
| **Đánh cắp session cookie** | XSS, malware, mạng không bảo vệ | HTTPS, `Secure`, `HttpOnly`, phòng XSS, session expiry và kiểm bất thường |
| **CSRF** | Trình duyệt có cookie tự gửi yêu cầu logout/consent nguy hiểm | CSRF token/kiểm origin và SameSite phù hợp |
| **Đánh cắp bearer access token** | Token bị đưa vào URL hoặc log | Không log token, không gửi qua query string, TLS và ràng buộc sender khi cần |
| **Lộ refresh token** | Thiết bị hoặc browser lưu bí mật sai cách | Refresh rotation hoặc sender constraint, bảo vệ lưu trữ, phát hiện reuse |
| **Thu hồi trễ** | AS revoke nhưng RS cache `active: true` | TTL thấp, invalidation, kiểm thử lag, expiry tuyệt đối |
| **Sai phạm vi logout** | Đăng xuất một trình duyệt lại làm hỏng tất cả thiết bị | Liên kết session/grant/family rõ ràng, policy minh bạch |
| **Fail open** | Introspection timeout vẫn xem token hợp lệ | Từ chối khi chưa có bằng chứng, chỉ dùng cache còn hạn nếu được phép |
| **Mở rộng quyền sai** | RS tin role/scope của token mà bỏ qua quyền owner/tenant mới nhất | RS kiểm audience, scope, ACL và chính sách nghiệp vụ |
| **Lạm dụng introspection** | Bên không có quyền đoán token để tra thông tin | Xác thực RS, phân quyền, rate limit, response tối thiểu |

Khi dùng token ràng buộc người trình như **DPoP** hoặc **mTLS**, cần kiểm bằng chứng sở hữu khóa/chứng chỉ theo cơ chế tương ứng tại RS. Một phản hồi introspection `active: true` đơn lẻ không đủ để xác nhận sender hợp lệ.

## 13. Ví dụ kiến trúc: đăng xuất một thiết bị và mọi thiết bị

Giả sử tài khoản `customer-42` có ba phiên:

| Thiết bị | AS session | OAuth grant | Refresh family | Access token |
| --- | --- | --- | --- | --- |
| Browser laptop | `S-A` | `G-A` | `F-A` | `AT-A` |
| Browser tablet | `S-B` | `G-B` | `F-B` | `AT-B` |
| App mobile | Không nhất thiết có AS cookie hiện tại | `G-C` | `F-C` | `AT-C` |

Giả định policy hệ thống là: **đăng xuất thiết bị sẽ thu hồi grant/refresh family và toàn bộ opaque access token còn hoạt động gắn với grant đó**.

**Kịch bản A – Đăng xuất laptop:** AS thu hồi `S-A` (nếu còn), `G-A`, `F-A`, `AT-A`. `S-B`, `G-B`, `F-B`, `G-C`, `F-C` và các token khác vẫn hoạt động theo chính sách. RS không chấp nhận `AT-A` sau khi nhận trạng thái mới; thời gian cập nhật phụ thuộc cache và đồng bộ.

**Kịch bản B – Đăng xuất mọi thiết bị:** AS tăng `auth_version` của tài khoản hoặc đánh dấu thu hồi mọi session/grant/family thuộc phạm vi tài khoản. Các opaque access token liên quan trở thành inactive theo hợp đồng introspection. Nếu RS còn cache kết quả cũ, cần có cơ chế invalidation hoặc giới hạn TTL phù hợp mục tiêu.

**Kịch bản C – Browser cookie hết hạn:** chỉ AS login session của browser có thể hết hạn. Refresh family của mobile vẫn được phép hoạt động nếu policy không buộc nó phụ thuộc cookie đó. Trình duyệt có thể phải đăng nhập lại khi cần tương tác với AS, ngay cả khi access token đã cấp còn hạn.

**Kịch bản D – Tài khoản bị khóa vì nghi ngờ bị xâm nhập:** AS có thể vô hiệu hóa toàn bộ grant và session liên quan, yêu cầu xác thực lại và nâng mức bảo đảm. Một số service token độc lập thuộc cùng tổ chức có thể cần xử lý riêng; không tự giả định mọi token thuộc cùng `sub` đều có cùng chính sách.

Các kịch bản này cần được chuyển thành bài kiểm thử tích hợp, nhất là trường hợp nhiều lần logout trùng nhau, refresh song song, token bị thu hồi khi RS đang cache, AS bị chia mạng và clock skew giữa các nút.

## 14. Checklist thiết kế và kiểm thử

### Mô hình và chính sách

- [ ] Mô tả tách biệt AS login session, application session, authorization grant, refresh family và access token.
- [ ] Xác định phiên nào cần session cookie; không buộc client credentials vào phiên người dùng.
- [ ] Ghi rõ định nghĩa logout khỏi app, logout khỏi AS, logout một thiết bị và logout mọi thiết bị.
- [ ] Xác định access token có bị vô hiệu khi session/grant hết hạn hay không; công bố hợp đồng cho client và RS.
- [ ] Định nghĩa idle/absolute timeout, xác thực lại và quản lý nhiều thiết bị.

### Token, lưu trữ và bảo mật

- [ ] Cookie phiên dùng TLS, `Secure`, `HttpOnly`, `SameSite`, chính sách CSRF và luân chuyển ID phù hợp.
- [ ] Refresh family có rotation hoặc ràng buộc sender phù hợp và xử lý reuse/race condition.
- [ ] Opaque access token đủ entropy, không đưa token/cookie vào URL, log hoặc hệ thống phân tích.
- [ ] AS introspection xác thực RS; RS kiểm `active`, issuer, audience, scope, expiry và quyền nghiệp vụ.
- [ ] Thu hồi theo định danh session/grant/token đáng tin cậy; không dựa độc nhất vào IP, user-agent hoặc tên thiết bị.

### Vận hành

- [ ] Có kế hoạch dự phòng session/grant/token store và phân biệt lỗi hạ tầng với token bất hoạt.
- [ ] TTL cache bị giới hạn bởi thời hạn token và yêu cầu thu hồi; có invalidation khi cần.
- [ ] Đo độ trễ thu hồi từ AS đến các RS, cả khi đa vùng hoặc sự kiện đồng bộ thất bại.
- [ ] Kiểm thử logout một thiết bị, logout mọi thiết bị, hết phiên nhưng token còn hạn, refresh song song và fail closed.
- [ ] Audit bằng định danh nội bộ, bảo vệ dữ liệu cá nhân và không log credential.

## 15. Câu hỏi tự kiểm tra

**1. Người dùng bấm logout tại web app. Opaque access token đang giữ có chắc lập tức inactive không?**

Không. Nếu logout chỉ xóa app session/cookie, token vẫn có thể active đến khi hết hạn hoặc bị thu hồi riêng. Nếu AS policy gắn access token với grant/session và đồng bộ kịp thời, introspection mới có thể trả `active: false`.

**2. AS login cookie hết hạn, nhưng refresh token của mobile còn hợp lệ. Mobile có thể xin access token mới không?**

Có thể, nếu refresh grant vẫn hợp lệ và chính sách không bắt nó phụ thuộc vào AS login session đang hết hạn. Đây là quyết định thiết kế.

**3. Lệnh logout mọi thiết bị được AS ghi lúc 14:00:00, RS đang cache `active: true` trong 30 giây. Có chắc đến 14:00:02 RS từ chối token không?**

Không. Nếu thiếu invalidation và cache chưa hết hạn, RS có thể tiếp tục chấp nhận token. Phải đo cửa sổ trạng thái cũ và thiết kế theo SLA thu hồi.

**4. AS có thể dùng `active: true` để bảo đảm người dùng được đọc mọi đơn hàng không?**

Không. RS phải kiểm audience, scope và quyền trên đơn hàng cụ thể; quyền owner hoặc tenant có thể thay đổi độc lập.

**5. Dùng `client_credentials` để gọi API thì cần gắn token vào `as_login_session_id` không?**

Không. Đây thường là grant cho ứng dụng/dịch vụ, không cần phiên người dùng cuối. Kiểm quyền theo client/grant và chính sách AS.

**6. Vì sao refresh token rotation phải xử lý hai request đồng thời?**

Để ngăn cả hai request cùng chấp nhận refresh token cũ và tạo ra hai nhánh family hợp lệ. Cần transaction hoặc cơ chế đồng bộ tương đương; xử lý reuse phải phù hợp chính sách an toàn.

**7. AS không đọc được grant store nên không biết grant đã bị thu hồi hay chưa. Có được trả `active: true` để API không gián đoạn không?**

Không. Nếu policy yêu cầu grant còn hợp lệ, AS thiếu bằng chứng xác thực phải trả lỗi hạ tầng; RS fail closed hoặc dùng cache còn hạn theo chính sách đã định.

## 16. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): vai trò AS/RS/client, authorization grant và access/refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): sử dụng và bảo vệ bearer access token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): yêu cầu thu hồi token và ảnh hưởng đến grant liên quan.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): trạng thái `active`, metadata, quyền introspection và caching.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): các yêu cầu và thực hành bảo mật OAuth hiện đại, trong đó có refresh token.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ngữ nghĩa phiên xác thực, `auth_time` và các yêu cầu xác thực lại trong OIDC.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html), [Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html), [Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): các lựa chọn phối hợp đăng xuất giữa OpenID Provider và ứng dụng.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) và [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): token gắn với người trình.

> **Ghi nhớ:** Authorization Server quản lý **phiên xác thực, quyền cấp token và trạng thái token** theo các vòng đời liên quan nhưng độc lập. Khi thiết kế logout và thu hồi opaque access token, phải xác định chính xác quan hệ session–grant–token, kiểm soát cache và đồng bộ trạng thái, rồi để Resource Server xác minh hiệu lực và quyền trên từng request. Không suy ra một access token đã hết hiệu lực chỉ vì cookie phiên của trình duyệt bị xóa.
