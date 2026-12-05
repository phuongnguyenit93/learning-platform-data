# Thời hạn refresh token trong OAuth 2.0 và hệ thống opaque token

## 1. Vì sao phải quản lý thời hạn refresh token?

Trong OAuth 2.0, **access token** giúp Client gọi **Resource Server (RS)** trong một khoảng thời gian hữu hạn. Khi access token hết hạn, Client có thể yêu cầu **Authorization Server (AS)** phát access token mới bằng **refresh token**, nếu AS đã cấp refresh token và grant còn hiệu lực.

Chẳng hạn, ứng dụng quản lý công việc nhận access token chỉ có hiệu lực 5 phút. Nếu cứ 5 phút người dùng phải đăng nhập lại thì trải nghiệm kém. AS có thể cấp một refresh token được phép sử dụng lâu hơn, ví dụ tối đa 30 ngày theo chính sách; Client dùng nó tại token endpoint để nhận access token mới mà không nhất thiết bắt người dùng lặp lại authorization flow.

Tuy nhiên, nếu refresh token bị đánh cắp và sống không giới hạn, kẻ tấn công có thể tiếp tục xin access token mới ngay cả khi access token cũ đã hết hạn. Vì thế **thời hạn refresh token** là một giới hạn bảo mật quan trọng:

- Giới hạn khoảng thời gian một grant có thể được làm mới mà không cần cấp quyền lại.
- Giảm tác động khi refresh token bị lộ hoặc thiết bị không còn được sử dụng.
- Cho phép chấm dứt phiên/ủy quyền khi logout, thu hồi grant, khóa Client hoặc thay đổi chính sách.
- Kết hợp **hạn tuyệt đối, thời gian không hoạt động, rotation và chống replay**.
- Tạo kỳ vọng rõ cho ứng dụng về lúc nào nên refresh âm thầm và lúc nào phải yêu cầu người dùng xác thực/ủy quyền lại.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, refresh token không thay thế việc RS xác minh **opaque access token** qua introspection. Refresh token được xử lý tại **AS token endpoint**; access token mới được cấp vẫn phải thỏa các điều kiện **active, audience, scope, thời hạn, revocation** và quyền nghiệp vụ khi RS nhận request.

> **Nguyên tắc:** Access token có hạn ngắn không tự làm phiên an toàn nếu refresh token được giữ lâu, không ràng buộc đúng Client, không thể thu hồi hoặc có thể bị replay. Chính sách refresh token phải được thiết kế độc lập với TTL của access token và phải được thực thi ở AS.

## 2. Access token và refresh token khác nhau thế nào?

| Đặc điểm | Access token | Refresh token |
|---|---|---|
| Mục đích | Trình cho RS để truy cập API. | Trình cho AS token endpoint để xin access token mới. |
| Bên xác minh chủ yếu | RS, thường qua introspection khi là opaque token. | AS tại refresh token grant. |
| Thời hạn | Thường ngắn, theo rủi ro API. | Có thể dài hơn, theo chính sách phiên/grant/Client. |
| Phạm vi | Gắn với scope, audience và thời hạn sử dụng ở RS. | Gắn với Client/grant và giới hạn quyền được làm mới. |
| Cách dùng | `Authorization: Bearer <access-token>` tới API. | `grant_type=refresh_token` cùng `refresh_token` tới token endpoint. |
| Dạng token | Có thể opaque hoặc JWT. | Thường là chuỗi khó đoán; định dạng cụ thể do AS quyết định. |
| Thu hồi | AS/RS cần phản ánh trạng thái theo mô hình xác minh và cache. | AS có thể chặn các lần đổi token mới, thu hồi family/grant theo policy. |
| Khi bị lộ | Có thể dùng để truy cập API đến khi hết hạn/bị chặn. | Có thể liên tục xin access token mới đến khi hết hạn/bị chặn, nên cần bảo vệ mạnh. |

Một **opaque refresh token** không mặc nhiên dùng làm access token. RS không được nhận refresh token trong header Bearer chỉ vì nó cũng là chuỗi opaque.

### 2.1. Thời hạn thông báo cho Client không đồng nhất với thời hạn refresh token

Một token response phổ biến:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_access_demo_7V",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read",
  "refresh_token": "opq_refresh_demo_2K"
}
```

Trong **RFC 6749**, `expires_in=300` cho biết **lifetime của access token** tính bằng giây. Nó **không** có nghĩa refresh token cũng hết hạn sau 300 giây.

RFC 6749 không bắt buộc một trường chuẩn chung kiểu `refresh_token_expires_in` trong token response. Một số AS/provider có thể trả trường mở rộng để thông báo thời hạn refresh token, nhưng **ý nghĩa và độ tin cậy phải dựa trên hợp đồng của provider**. Client không được tự coi một field tùy biến là bảo đảm AS sẽ chấp nhận refresh token tới mốc đó bất chấp revoke, inactivity hoặc policy.

### 2.2. “Token chưa hết hạn” không có nghĩa “token được phép dùng”

Refresh token có thể bị từ chối trước hạn tự nhiên vì:

- Chủ thể logout/thu hồi consent hoặc grant.
- Client bị disabled, sai phương thức xác thực hoặc bị chặn theo policy.
- AS phát hiện refresh token reuse/replay và thu hồi token family.
- Session cha hoặc quy tắc xác thực lại đã kết thúc.
- Scope/resource/tenant policy thay đổi và AS không còn chấp nhận grant.
- Refresh token không gắn đúng Client/sender hoặc khóa/chứng chỉ ràng buộc đã thay đổi không hợp lệ.

**Expiration** là một giới hạn thời gian; **revocation** và **authorization policy** là những điều kiện độc lập.

## 3. Các khái niệm thời gian cần phân biệt

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Issue time** (`issued_at`) | Thời điểm AS tạo refresh token hoặc token family. | 01/01 lúc 10:00 UTC. |
| **Absolute lifetime** | Khoảng thời gian tối đa từ mốc được xác định, không được kéo dài theo từng refresh. | 30 ngày. |
| **Absolute expiry** (`absolute_expires_at`) | Mốc thời gian cuối cùng family/grant được refresh theo chính sách. | 31/01 lúc 10:00 UTC. |
| **Idle timeout / inactivity timeout** | Khoảng không hoạt động tối đa kể từ lần sử dụng thành công hoặc mốc được policy định nghĩa. | 7 ngày. |
| **Last successful use** (`last_used_at`) | Mốc được AS ghi nhận thành công để tính idle, không nhất thiết mọi request thất bại. | 04/01 lúc 10:00 UTC. |
| **Idle deadline** | Mốc hết quyền vì không hoạt động. | 11/01 lúc 10:00 UTC. |
| **Rotation** | Dùng refresh token hiện tại để đổi lấy token kế nhiệm; token trước không được tiếp tục sử dụng bình thường. | `RT-A → RT-B → RT-C`. |
| **Grant/session lifetime** | Tuổi thọ của ủy quyền/phiên làm nền cho refresh token. | Có thể ngắn hơn absolute lifetime của token family. |
| **Access token lifetime** | Thời hạn của access token được cấp sau mỗi lần refresh. | 300 giây. |

Mốc thời gian chính xác thường được AS lưu bằng timestamp UTC hoặc Unix epoch và so sánh bằng đồng hồ tin cậy. **Không trộn epoch giây với mili-giây** hoặc tùy ý dựa vào đồng hồ Client để quyết định token còn hoạt động.

### 3.1. Ba giới hạn chính

Một mô hình chính sách dễ hiểu:

```text
canRefresh = currentTokenIsValidAndCurrent
          AND now < absoluteExpiresAt
          AND now < idleExpiresAt
          AND sessionOrGrantIsValid
          AND clientAndSenderAreAcceptable
          AND requestedScopeAndResourceAreAllowed
```

Nếu một trong các điều kiện bắt buộc không đạt, AS không được phát token mới chỉ vì các điều kiện còn lại đúng.

**Đặc biệt:** refresh lúc còn một phút trước hạn tuyệt đối **không** tự tạo thêm 30 ngày nếu family bị ràng buộc absolute deadline cố định.

## 4. Hạn tuyệt đối: absolute refresh token lifetime

**Absolute lifetime** là giới hạn cố định cho thời gian refresh được phép tiếp diễn, dù Client sử dụng đều đặn.

Ví dụ AS xác định:

```text
Family issued_at        = 2026-01-01 10:00:00 UTC
Absolute lifetime       = 30 ngày
Absolute expires_at     = 2026-01-31 10:00:00 UTC
Access token lifetime   = 5 phút
```

Giả sử Client refresh lúc 04/01, 10/01 và 30/01. Các lần refresh đó có thể tạo refresh token mới nhờ rotation, **nhưng không được tự động xóa mốc 31/01** nếu chính sách đặt absolute deadline cho family.

### 4.1. Tại ranh giới expiration

Nếu policy dùng so sánh:

```text
now >= absoluteExpiresAt  -> không được refresh
now < absoluteExpiresAt   -> mới có thể tiếp tục kiểm các điều kiện khác
```

Ngay tại 10:00:00 UTC ngày 31/01, token không còn đủ điều kiện. Hệ thống không nên nhận request đến sau deadline chỉ vì cache, batch job hoặc một replica chưa cập nhật.

### 4.2. Rotation không phải gia hạn thời hạn vô điều kiện

**Refresh token rotation** đổi token hiện tại sang token kế nhiệm để chống replay. Nó không đồng nghĩa gia hạn **absolute family expiry** mỗi lần đổi.

Nếu AS phát refresh token với thời hạn kết thúc đã được xác lập từ ban đầu, chính sách bảo mật hiện đại cần giữ giới hạn đó qua các lần rotation, trừ khi có một sự kiện ủy quyền mới rõ ràng và một grant/family mới được cấp theo policy. Điều này tránh việc Client có thể “giữ phiên mãi mãi” bằng cách refresh đều đặn.

### 4.3. Absolute expiry và phiên đăng nhập

Một số AS ràng buộc refresh token với **user session**; phiên đăng nhập có thể hết hạn hoặc yêu cầu xác thực lại trước absolute expiry của refresh token. Có hệ thống không dùng cùng một session clock, nên phải định nghĩa hợp đồng rõ ràng.

Không nên giả định refresh token lifetime = thời hạn cookie đăng nhập, hoặc = `max_age` của OIDC. Đây là **các loại thời hạn khác nhau** và chỉ ràng buộc khi AS có chính sách tương ứng.

## 5. Thời gian không hoạt động: idle timeout

**Idle timeout** chấm dứt khả năng dùng refresh token nếu Client không refresh thành công trong một khoảng thời gian được quy định.

Ví dụ:

```text
Refresh token family tạo:   2026-01-01 10:00 UTC
Absolute deadline:         2026-01-31 10:00 UTC
Idle timeout:              7 ngày

Không sử dụng sau khi tạo:
  Idle deadline ban đầu:    2026-01-08 10:00 UTC

Refresh thành công:        2026-01-04 10:00 UTC
  Idle deadline mới:        2026-01-11 10:00 UTC

Không có refresh thêm:
  2026-01-11 10:00 UTC -> không được dùng tiếp.
```

**Lưu ý:** ví dụ quy ước `last_used_at` được cập nhật khi refresh **thành công**. Nếu Client liên tục gửi refresh token sai, hoặc một kẻ tấn công thử token cũ, không được tự cộng thời gian hoạt động chỉ vì có request tới AS.

### 5.1. Idle deadline có thể trượt, absolute deadline thì không

Với policy idle 7 ngày, sau lần dùng thành công ngày 04/01, idle deadline chuyển từ 08/01 sang 11/01. Đây là **sliding inactivity window**.

Nếu Client tiếp tục refresh hợp lệ tới 30/01, idle deadline lý thuyết có thể là 06/02, nhưng family vẫn bị chặn tại **absolute deadline 31/01**.

Do đó mốc hợp lệ hiệu dụng có thể tính:

```text
effectiveRefreshDeadline =
    min(absoluteExpiresAt, lastSuccessfulUseAt + idleTimeout)
```

Đây là mô hình cho **hai giới hạn thời gian**; AS vẫn phải kiểm thêm grant, Client, sender binding và revocation.

### 5.2. Idle timeout có giống “không mở ứng dụng” không?

Không nhất thiết. **AS chỉ biết những sự kiện mà chính sách tính là hoạt động**, ví dụ refresh thành công. Một ứng dụng mở mỗi ngày nhưng không thực hiện refresh có thể không cập nhật `last_used_at` nếu hệ thống tính idle theo lần dùng refresh token.

Ngược lại, một tiến trình nền tự refresh hàng giờ có thể giữ idle window luôn mới, ngay cả khi người dùng không thực sự tương tác. Nếu sản phẩm cần “người dùng không hoạt động” chứ không phải “Client không refresh”, cần **tín hiệu phiên/hoạt động được xác thực khác**. Không dùng timestamp do Client tự gửi để cho phép kéo dài phiên vô điều kiện.

## 6. Chính sách kết hợp absolute, idle, phiên và quyền

AS có thể chọn mô hình nhiều giới hạn:

```text
Family absolute deadline:       30 ngày kể từ lần cấp ban đầu
Idle timeout:                   7 ngày kể từ refresh thành công
User session maximum age:       12 giờ cho thao tác nhạy cảm
Access token TTL:               5 phút
Risk revocation:                có thể chặn bất kỳ lúc nào
```

Không có một bộ số **chuẩn áp dụng cho mọi hệ thống**. Các con số trong bài chỉ để minh họa và cần điều chỉnh theo mức độ rủi ro, loại Client, hành vi người dùng, quy định và trải nghiệm sản phẩm.

### 6.1. Mô hình kiểm tra nhiều điều kiện

```mermaid
flowchart TD
    A[Nhận refresh token tại AS token endpoint] --> B{Client authentication hoặc identification đúng?}
    B -->|Không| X[Không cấp token]
    B -->|Có| C{Refresh token còn là token hiện tại và ràng buộc đúng Client?}
    C -->|Không| Y[Từ chối, xem xét replay]
    C -->|Có| D{Chưa tới absolute deadline?}
    D -->|Không| Z[Hết hạn tuyệt đối]
    D -->|Có| E{Chưa vượt idle timeout?}
    E -->|Không| I[Hết hạn không hoạt động]
    E -->|Có| F{Grant/session/sender binding và chính sách còn hợp lệ?}
    F -->|Không| W[Từ chối theo chính sách]
    F -->|Có| G{Scope/resource yêu cầu nằm trong quyền được cấp?}
    G -->|Không| W
    G -->|Có| H[Atomic rotate nếu policy áp dụng]
    H --> J[Phát access token mới và refresh token kế nhiệm nếu có]
```

Ở bước `H`, trạng thái refresh token hiện tại phải được cập nhật **một cách nguyên tử** với việc ghi nhận token kế nhiệm theo mô hình lưu trữ. Nếu một tiến trình khác đã dùng token, không được bỏ qua và tự cho cả hai request cùng thành công.

## 7. Ai quyết định refresh token được sống bao lâu?

**Authorization Server** đặt chính sách lifetime. Client không được tự gửi một giá trị `refresh_ttl=forever` để yêu cầu AS chấp nhận vô hạn.

Một số yếu tố thiết kế:

| Yếu tố | Ảnh hưởng đến chính sách |
|---|---|
| **Loại Client** | Backend confidential có khả năng bảo vệ secret; SPA/native public có bề mặt rủi ro khác. |
| **Grant type** | Authorization Code + PKCE thường có ngữ cảnh người dùng; Client Credentials thường không cần refresh token. |
| **Mức nhạy cảm** | Ứng dụng tài chính/admin có thể cần lifetime ngắn và yêu cầu xác thực lại. |
| **Khả năng ràng buộc người gửi** | DPoP/mTLS làm giảm giá trị token bị đánh cắp nếu kẻ tấn công không có khóa. |
| **Thiết bị tin cậy** | Thiết bị được quản lý có thể áp policy khác thiết bị công cộng. |
| **Session/consent** | Grant có thể bị rút lại hoặc hết hạn dù refresh token chưa tới absolute deadline. |
| **Khả năng thu hồi và giám sát** | Có rotation, reuse detection, audit, cơ chế phản ứng sự cố. |
| **Tính sẵn sàng** | Offline-first và kết nối chập chờn có thể cần idle timeout khác, nhưng không được bỏ bảo mật. |

Không nên cấp refresh token chỉ vì Client có thể đọc access token. RFC 6749 cho phép AS quyết định có cấp refresh token hay không; đặc biệt với **Client Credentials**, AS thường **không nên cấp refresh token** vì Client đã có thể tự xác thực để xin access token mới.

### 7.1. Ví dụ policy theo loại Client

| Client | Access TTL minh họa | Absolute refresh | Idle timeout | Điều kiện bổ sung |
|---|---|---|---|---|
| Ứng dụng web qua BFF | 5 phút | 30 ngày | 7 ngày | Refresh token chỉ giữ ở backend, cookie phiên được bảo vệ. |
| Mobile native | 5 phút | 30 ngày | 14 ngày | Lưu an toàn trên hệ điều hành, rotation/sender constraint theo hỗ trợ. |
| SPA public | 5 phút | Tùy chính sách AS, có thể ngắn | Ngắn theo rủi ro | Chỉ cấp nếu AS triển khai các biện pháp BCP phù hợp như rotation hoặc sender constraint. |
| Admin console nhạy cảm | 2 phút | 8 giờ | 30 phút | Có thể yêu cầu xác thực lại và giới hạn thiết bị/session. |
| Batch service dùng Client Credentials | 5 phút | Thường không cấp | Không áp dụng | Dùng client authentication để xin access token mới. |

**Không coi bảng là khuyến nghị thời hạn cố định.** Các giá trị chỉ là kịch bản để hiểu việc thiết kế và đánh đổi.

## 8. Chuẩn OAuth nói gì về refresh token expiry?

### 8.1. RFC 6749: refresh token là tùy chọn

RFC 6749 mô tả refresh token là credential dùng để lấy access token mới tại AS. Việc phát refresh token thuộc quyết định AS. Khi Client refresh, AS phải kiểm grant và ràng buộc Client thích hợp; scope yêu cầu không được bao hàm quyền ngoài grant ban đầu.

`expires_in` trong token response là **access token lifetime**, không phải một chuẩn bắt buộc về refresh token expiry.

### 8.2. RFC 9700: an toàn cho refresh token

**RFC 9700 — OAuth 2.0 Security Best Current Practice** bổ sung định hướng bảo vệ refresh token, gồm:

- Ràng buộc refresh token với **Client** và phạm vi ủy quyền liên quan.
- Với refresh token dành cho **public clients**, AS phải sử dụng cơ chế **sender-constrained refresh tokens hoặc refresh token rotation** để giảm rủi ro replay.
- Refresh token nên có chính sách **hết hạn khi không hoạt động** trong một khoảng do AS xác định, tùy rủi ro và loại Client.
- Rotation cần phát hiện **reuse** của refresh token đã bị thay thế và phản ứng theo cơ chế phát hiện xâm nhập.
- Khi refresh token có một thời điểm hết hạn xác lập trước, việc rotation không được tự mở rộng ra ngoài giới hạn ban đầu.

Đây là **các nguyên tắc an toàn của AS**, không phải lý do để Client tự tạo những trường expiry không được AS công bố.

### 8.3. Một số profile/provider có field mở rộng

AS có thể đưa metadata tùy biến như:

```json
{
  "access_token": "opq_access_demo",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "opq_refresh_demo",
  "refresh_token_expires_in": 2592000
}
```

`refresh_token_expires_in` trong ví dụ là **trường mở rộng giả định của provider**, không thuộc tập field bắt buộc của token response RFC 6749. Hệ thống phải xem provider định nghĩa trường đó cho token hiện tại, family, remaining lifetime hay một mốc khác; không tự suy diễn.

Ngay cả khi provider trả thời gian còn lại 30 ngày, AS vẫn có thể chặn refresh sớm do **revocation, idle timeout hoặc session policy**.

## 9. Refresh grant từ Client đến Authorization Server

### 9.1. Request của confidential Client

Một backend đã đăng ký `client_secret_basic` gửi:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=opq_rt_demo_A&scope=tasks%3Aread
```

Thông tin Basic là placeholder. Client credential phải được bảo vệ và dùng đúng phương thức mà AS đăng ký; refresh token cũng là bí mật riêng, không nên lộ trong log hoặc truy vấn URL.

### 9.2. Public Client và binding

Public Client không được giả định có client secret giữ kín được. AS có thể nhận diện Client bằng `client_id` và áp dụng các ràng buộc refresh token/sender constraint theo profile hỗ trợ. Ví dụ định dạng request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&client_id=mobile-app&refresh_token=opq_rt_demo_A
```

Đây là minh họa **không đầy đủ mọi profile bảo mật**: nếu AS yêu cầu DPoP hoặc ràng buộc bổ sung, request còn phải trình bằng chứng tương ứng. Không lấy client secret nhúng trong mobile/SPA làm bảo đảm an toàn.

### 9.3. AS kiểm tra gì?

AS cần xác minh tối thiểu theo hợp đồng:

1. Request đúng định dạng OAuth và `grant_type=refresh_token`.
2. Client authentication/identification phù hợp loại Client, phương thức và đăng ký.
3. Token được nhận diện trong **authoritative refresh-token store** và gắn đúng Client/grant.
4. Token chưa hết hạn tuyệt đối, chưa idle timeout, chưa bị thu hồi/đã dùng khi có rotation.
5. Subject/session/consent/tenant và sender binding còn đáp ứng policy.
6. Scope/resource yêu cầu **không vượt phạm vi đã cấp** trong grant.
7. State transition/rotation được ghi nhận một cách nguyên tử trước khi trả token mới.

Thứ tự kiểm tra và thông tin trả lỗi có thể được thiết kế để tránh **enumeration** và rò trạng thái token. Không tiết lộ cho bên gọi chưa xác thực rằng token thuộc ai hoặc chính xác vì sao một family đã bị vô hiệu.

## 10. Rotation và tuổi thọ token family

**Refresh token rotation**: sau khi refresh thành công, AS cấp refresh token mới và làm token cũ không còn được sử dụng lại như token hiện tại.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Authoritative Token Store
    C->>AS: Refresh với RT-A và client binding
    AS->>DB: Atomic check RT-A còn current, deadline, grant
    DB-->>AS: Hợp lệ
    AS->>DB: Đánh dấu RT-A consumed, tạo RT-B, giữ family deadline
    DB-->>AS: Commit thành công
    AS-->>C: Access token mới + RT-B
    Note over C,AS: RT-A không dùng cho lần refresh tiếp
    C->>AS: Refresh với RT-B
    AS->>DB: Kiểm current và giới hạn family
    AS-->>C: Token mới nếu mọi điều kiện đạt
```

Các tên `RT-A` và `RT-B` chỉ là ký hiệu, không phải cấu trúc chuỗi token hay format bắt buộc.

### 10.1. Token family là gì?

**Token family** là khái niệm triển khai để liên kết các refresh token kế tiếp của một lần cấp quyền/thiết bị/phiên. AS có thể lưu:

```text
family_id
client_id
subject_or_service
grant_id
created_at
absolute_expires_at
idle_timeout_seconds
last_successful_use_at
current_refresh_token_digest
current_generation
family_revoked_at
sender_binding_if_any
```

Không có RFC yêu cầu database phải dùng đúng tên các trường này. Mục tiêu là AS biết **token nào đang là token hiện tại**, token nào đã sử dụng, grant nào liên quan và mốc thời hạn không được vượt.

### 10.2. Ví dụ rotation không kéo dài absolute deadline

```text
01/01 10:00  Tạo family F, absolute expiry 31/01 10:00.
01/01 10:00  Phát RT-A.
04/01 10:00  Dùng RT-A thành công, phát RT-B.
10/01 10:00  Dùng RT-B thành công, phát RT-C.
30/01 09:59  Dùng RT-C thành công, phát RT-D nếu policy cho phép.
31/01 10:00  Family F hết hạn tuyệt đối, RT-D không refresh thêm.
```

AS có thể quyết định **không phát RT-D** nếu chỉ còn vài giây và policy yêu cầu một lifetime tối thiểu, hoặc phát token kế nhiệm có hạn còn lại rất ngắn. Nhưng AS không được tự tạo lại **một absolute deadline 30 ngày mới** cho cùng family chỉ vì có refresh.

### 10.3. New authorization có thể tạo một family mới

Nếu user thực hiện authorization/consent mới, AS có thể phát một grant/family mới theo policy. Đây là **sự kiện cấp quyền khác**, không phải “rotation tự gia hạn vĩnh viễn”.

Cần định nghĩa khi nào user phải đăng nhập/ủy quyền lại, có bắt buộc step-up authentication hay không và phiên cũ được thu hồi thế nào.

## 11. Reuse detection: dùng lại refresh token đã xoay

Nếu RT-A đã đổi thành RT-B, một request mới dùng RT-A có thể là:

- Kẻ tấn công đã lấy được RT-A và thử replay.
- Client có hai tiến trình refresh đồng thời.
- Một retry do response thành công trước đó bị mất trên mạng.
- Ứng dụng chưa lưu RT-B mà vẫn giữ RT-A ở thiết bị.

**AS không thể suy ra chính xác nguyên nhân chỉ từ việc thấy token cũ**. Vì vậy rotation phải đi kèm **reuse policy và telemetry** phù hợp; chính sách bảo mật có thể thu hồi cả family khi phát hiện token đã consumed bị dùng lại, nhất là với public Client.

### 11.1. Race giữa hai request

```text
Request 1: refresh(RT-A)  ----┐
                              ├-- đều đến AS gần như cùng thời điểm
Request 2: refresh(RT-A)  ----┘

Cách sai:
  cả hai đọc state=ACTIVE từ cache
  cả hai phát RT-B1 và RT-B2
  cả hai đánh dấu request thành công

Cách đúng về nguyên tắc:
  chỉ một atomic transition được phép tiêu thụ RT-A
  request còn lại không được phát successor độc lập
  xử lý reuse theo policy
```

Đừng dùng một cache `active=true` đã cũ làm bằng chứng đủ để thực hiện rotation. Cần **compare-and-swap/transaction** ở nguồn có thẩm quyền hoặc cơ chế tương đương bảo đảm một lần tiêu thụ.

### 11.2. Client nên dùng single-flight refresh

Ở phía Client, nhiều API request cùng phát hiện access token hết hạn có thể đồng thời gọi token endpoint. Nên dùng **single-flight**: trong một phiên, chỉ một tiến trình refresh thực sự diễn ra, các request khác chờ cùng kết quả.

```text
if currentAccessToken is fresh:
    return accessToken

if refreshInProgress:
    return await sameRefreshResult

refreshInProgress = performOneRefresh()
try:
    result = await refreshInProgress
    atomicallyReplaceStoredTokens(result)
    return result.accessToken
finally:
    refreshInProgress = null
```

Pseudocode chỉ minh họa ứng dụng trong **một phạm vi đồng bộ**. Nhiều browser tabs, app processes, BFF replicas hoặc thiết bị cần coordination phù hợp hơn; không giả định một mutex trong một tiến trình đã bảo vệ toàn hệ thống.

### 11.3. Mất response khi rotation đã commit

Một failure mode khó:

1. AS đã **commit RT-A consumed và tạo RT-B**.
2. Response chứa RT-B bị mất trước khi Client lưu.
3. Client chỉ còn RT-A và retry.
4. AS nhìn thấy RT-A đã dùng, có thể xử lý như replay.

Không nên “sửa” bằng cách cho phép RT-A sống vô hạn hoặc bỏ reuse detection. Cần quyết định tradeoff:

- Có chính sách **grace/retry có giới hạn và ràng buộc mạnh** khi AS hỗ trợ, được phân tích rủi ro rõ.
- Có cơ chế protocol/provider idempotency hoặc khóa người gửi đủ tin cậy nếu thiết kế sử dụng.
- Hoặc yêu cầu Client thực hiện authorization lại khi không thể khôi phục an toàn.

Không có một quy tắc chung rằng mọi lần retry refresh token cũ phải được trả successor như cũ. Với bearer refresh token không ràng buộc người gửi, việc “cho dùng lại vì có thể là retry” mở đường cho kẻ đánh cắp token.

## 12. Ràng buộc refresh token với Client và người gửi

**Thời hạn dài càng làm tăng yêu cầu bảo vệ token**. Một token có absolute lifetime 30 ngày bị lộ sẽ nguy hiểm hơn nếu kẻ tấn công có thể refresh vô hạn trong 30 ngày.

Các biện pháp:

- **Client binding:** refresh token chỉ được chấp nhận cho Client/grant mà AS đã cấp.
- **Client authentication:** confidential Client xác thực với AS khi refresh; secret/key/cert phải có bảo vệ và rotation.
- **Sender-constrained refresh token:** token gắn với khóa/chứng chỉ; bên refresh phải chứng minh sở hữu khóa theo giao thức.
- **Refresh token rotation:** token đã dùng bị thay bằng token mới; có thể phát hiện reuse và phản ứng.
- **Scope/resource binding:** token refresh không được dùng để xin access token vượt phạm vi được phép.
- **Absolute + idle expiry:** dù credential chưa bị phát hiện lộ, khả năng sử dụng vẫn có giới hạn.

### 12.1. Public Client

Với browser/mobile public Client, không nên dựa vào static client secret nhúng trong mã ứng dụng. **PKCE** bảo vệ việc đổi authorization code ban đầu nhưng **không tự bảo vệ** một refresh token đã bị trộm sau đó.

Do đó nếu AS cấp refresh token cho public Client, cần áp dụng **rotation hoặc sender constraint** theo Best Current Practice và kiểm soát cách lưu trữ. Không được hiểu “SPA có PKCE” là đủ để phát một refresh token Bearer sống vô hạn, không rotation và không binding.

### 12.2. DPoP và mTLS

- **DPoP** có thể ràng buộc token với khóa mà Client chứng minh sở hữu qua DPoP proof theo profile.
- **mTLS** có thể ràng buộc token với client certificate khi AS/Client/RS hỗ trợ.
- Cả hai đòi hỏi quản lý khóa/chứng chỉ, thay khóa và xử lý mất khóa theo chính sách.

Ràng buộc người gửi giúp giảm giá trị của **chuỗi token bị lộ**, nhưng nếu kẻ tấn công có cả token **và khóa** thì vẫn có rủi ro. Sender constraint cũng không thay expiration hoặc revocation.

## 13. Lưu refresh token an toàn ở Client

Refresh token là credential nhạy cảm, thường có thời hạn dài hơn access token. Lưu ở đâu ảnh hưởng lớn đến khả năng bị đánh cắp.

| Kiến trúc Client | Cách tiếp cận và lưu ý |
|---|---|
| **BFF/web backend** | Lưu refresh token trong storage server-side được bảo vệ; trình duyệt chỉ giữ cookie phiên `HttpOnly`, `Secure`, `SameSite` phù hợp, kèm CSRF protection. |
| **Web SPA** | Ưu tiên kiến trúc giảm lộ token như BFF nếu phù hợp. Nếu AS cấp refresh token trực tiếp, tuân policy rotation/sender constraint, giảm lifetime và phòng XSS; không coi `localStorage` là kho an toàn. |
| **Mobile native** | Dùng Keychain/Keystore hoặc hệ thống lưu credential an toàn của OS, quản lý sao lưu và mất thiết bị; tránh log token. |
| **Backend service** | Nếu dùng grant có refresh token, lưu trong secret store/encrypted database và giới hạn quyền; với Client Credentials thường xin access token mới bằng client auth thay vì giữ refresh token. |
| **Public/shared device** | Nên cân nhắc lifetime ngắn hơn, yêu cầu xác thực lại sớm, logout xóa local state và revoke tại AS khi có thể. |

### 13.1. Cookie bảo vệ phiên không đồng nghĩa bảo vệ mọi tấn công

Một cookie `HttpOnly` không thể đọc trực tiếp bởi JavaScript trong một số bối cảnh, nhưng ứng dụng vẫn cần **CSRF protection, chống XSS, session fixation và quyền truy cập backend**. Nếu backend làm lộ refresh token qua log hoặc API debug, lợi ích của HttpOnly cookie không còn đủ.

### 13.2. Xóa local token và revoke tại AS là hai hành động

Xóa refresh token khỏi thiết bị giảm việc Client tiếp tục sử dụng nó. Nhưng **nếu kẻ tấn công đã sao chép token**, xóa local không khiến bản sao đó tự hết hạn. Logout từ xa cần **AS revocation/grant invalidation** theo chính sách, và vẫn phải tính trạng thái access token đã phát cùng cache ở RS.

Không khẳng định “logout có hiệu lực tức thì ở mọi API” nếu RS cache introspection vẫn có entry `active=true`.

## 14. Lưu refresh token tại AS: metadata thời hạn

Một mô hình logic cho refresh-token family:

```json
{
  "family_id": "family-17",
  "grant_id": "grant-42",
  "client_id": "tasks-web",
  "subject_id": "user-42",
  "created_at": 1767261600,
  "absolute_expires_at": 1769853600,
  "idle_timeout_seconds": 604800,
  "last_successful_use_at": 1767520800,
  "current_generation": 2,
  "current_token_digest": "hmac-digest-placeholder",
  "revoked_at": null,
  "scopes_allowed": ["tasks:read"],
  "audiences_allowed": ["https://tasks-api.example.com"]
}
```

Đây là **mẫu schema nội bộ, không phải response chuẩn OAuth**. Timestamp dùng Unix epoch giây **minh họa các trường**; không dùng các số này để suy một timeline chính xác nếu chưa xác minh bằng đồng hồ/hàm chuyển đổi. Dữ liệu thực có thể tách family, token và grant thành các bảng hoặc key riêng.

### 14.1. Lưu digest thay vì raw token

Với refresh token có entropy đủ mạnh, AS có thể lưu hash/HMAC của giá trị token để tra cứu mà không lưu token thô. Ví dụ:

```text
digest = HMAC_SHA256(
    server_side_key,
    token_kind + issuer_partition + client_partition + raw_refresh_token
)
```

Các thành phần partition phải đến từ **ngữ cảnh tin cậy**, không chỉ từ header tenant do Client tự khai. Digest không mã hóa metadata, và khóa HMAC phải được bảo vệ.

Không lưu raw refresh token ở database/cache chỉ vì “cần biết nó hết hạn khi nào”: thời hạn lưu ở metadata `absolute_expires_at` và `last_successful_use_at`, không đòi giữ chuỗi gốc.

### 14.2. Dữ liệu nào nên authoritative?

Với rotation, những trường như `current_generation`, `current_token_digest`, `consumed_at`, `revoked_at`, `last_successful_use_at` và `absolute_expires_at` phải được thay đổi/kiểm tra theo một **cơ chế trạng thái có thẩm quyền**.

Cache có thể tăng tốc đọc metadata, nhưng **không nên là nguồn quyết định cuối nếu cho phép stale state gây double-use**. Nếu Redis thực sự là authoritative store, cần persistence, atomicity, failover và recovery đáp ứng yêu cầu tương ứng.

## 15. Thuật toán kiểm thời hạn tại token endpoint

AS nên đánh giá refresh token với **đồng hồ server-side** và cập nhật trạng thái thành công theo một giao dịch an toàn.

### 15.1. Pseudocode nguyên tắc

```text
function refreshAccessToken(refreshToken, request, now):
    client = authenticateOrIdentifyClient(request)
    if client is not acceptable:
        return OAUTH_ERROR_FOR_CLIENT_AUTH

    tokenDigest = secureDigest(refreshToken, trustedPartition(client))

    transaction:
        record = authoritativeStore.lockOrCompare(tokenDigest)

        if record absent:
            return INVALID_GRANT

        family = authoritativeStore.lockOrCompare(record.familyId)
        grant = authoritativeStore.getGrant(family.grantId)

        if record.clientId != client.id:
            return INVALID_GRANT

        if record.notCurrent or record.consumed or record.revoked:
            detectPotentialReuseAndApplyPolicy(family, record)
            return INVALID_GRANT

        if family.revoked:
            return INVALID_GRANT

        if now >= family.absoluteExpiresAt:
            markExpiredIfNeeded(family)
            return INVALID_GRANT

        if now >= family.lastSuccessfulUseAt + family.idleTimeout:
            markIdleExpiredIfNeeded(family)
            return INVALID_GRANT

        if not grantAndSessionAreStillAllowed(grant, now):
            return INVALID_GRANT_OR_POLICY_ERROR

        if not validateSenderBindingAndRequestedRights(
            request, family, grant
        ):
            return OAUTH_ERROR_AS_APPROPRIATE

        nextRefreshToken = generateSecureOpaqueToken()
        newAccessToken = issueAccessTokenWithGrantedRights(
            client, grant, request.requestedScope, request.resource
        )

        consumeCurrentToken(record, now)
        saveSuccessorAndFamilyState(
            family,
            secureDigest(nextRefreshToken),
            now,
            keepOriginalAbsoluteDeadline = true
        )
        commitAtomically()

    return tokenResponse(newAccessToken, nextRefreshToken)
```

Đây là **pseudocode khái niệm**, không phải transaction triển khai trực tiếp. Trong production phải quản lý rollback nếu phát token/ghi successor thất bại, tránh token được trả trước commit, chống race, kiểm Client/sender đúng profile và đồng bộ metadata trong token store.

### 15.2. Vì sao dùng `now >= deadline`?

Nếu một refresh token hết hạn **đúng** 10:00:00 UTC, request tại 10:00:00 không còn hợp lệ. Việc dùng `now > deadline` sẽ tạo một khoảng chấp nhận tại ranh giới không mong muốn khi timestamp có độ phân giải thấp.

Với clock skew, AS có thể có chính sách sai số có giới hạn cho một số chứng cứ thời gian, nhưng **không được tùy tiện kéo dài hạn tuyệt đối**. Không lấy `Date.now()`/thời gian thiết bị Client làm nguồn quyết định.

### 15.3. Cập nhật idle time lúc nào?

Một lựa chọn an toàn: cập nhật `last_successful_use_at` **chỉ sau khi refresh transaction thành công**. Nếu request bị từ chối vì sai Client, token cũ, scope vượt quyền hoặc lỗi schema, idle timeout không tự được kéo dài.

Trong rotation, mốc này có thể nằm trên **family** để bảo toàn lịch sử qua các token kế nhiệm. Nếu mỗi successor được gán một idle deadline mới, vẫn phải kiểm **absolute deadline cũ**.

## 16. Caching refresh token state và lỗi nhất quán

Refresh token thường dùng ít thường xuyên hơn access token nhưng liên quan tới **thay đổi trạng thái**. Vì vậy cache refresh token không thể thiết kế giống cache introspection chỉ đọc.

### 16.1. Cache hit không được thay phép kiểm atomic

Một tình huống sai:

```text
Node A: cache says RT-A active
Node B: cache says RT-A active

Node A: returns RT-B
Node B: returns RT-C
```

Nếu cả hai request được chấp nhận, hệ thống có thể tạo hai nhánh successor và làm reuse detection vô hiệu. **Dữ liệu đọc từ cache có thể hỗ trợ tra cứu, nhưng consumption/rotation phải có một điểm quyết định atomic**.

### 16.2. Invalidation sau rotation

Sau khi RT-A được consumed, cache chứa bản ghi `active=true` cho RT-A phải được vô hiệu hóa hoặc được bảo vệ bởi version/tombstone/epoch. Một response đọc cũ về trễ không được ghi đè trạng thái mới.

### 16.3. Khi cache hoặc DB lỗi

| Sự cố | Cách xử lý |
|---|---|
| Cache miss, authoritative store hoạt động | Đọc nguồn sự thật, không coi miss là token invalid hay active theo mặc định. |
| Cache timeout, authoritative store hoạt động | Có thể bypass cache và đọc DB theo timeout/rate limiting. |
| Authoritative store không thể kiểm tra hoặc commit rotation | **Không cấp token mới bằng cách phỏng đoán**; báo lỗi dịch vụ phù hợp. |
| Cache lưu RT-A active nhưng DB đã consumed | DB/version authoritative phải thắng, không phát successor thứ hai. |
| Replica chưa thấy rotation | Đọc/commit qua đường bảo đảm consistency cần thiết; không tin replica stale cho quyết định consume. |
| Backup restore có trạng thái cũ | Phải bảo toàn/áp lại revocation và consumed history hoặc fail closed, tránh hồi sinh RT-A. |

### 16.4. Refresh token còn hạn nhưng source-of-truth outage

Một refresh token có `absolute_expires_at` trong tương lai vẫn **không đủ** để AS phát access token nếu AS không thể xác minh grant, Client binding, current generation và replay state.

Đây là **INDETERMINATE do lỗi hạ tầng**, không phải lý do bỏ qua rotation. AS nên có fault-tolerant token store và recovery plan thay vì tự kéo dài lifetime lúc lỗi.

## 17. Thu hồi refresh token và ảnh hưởng tới access token

**Expiration** và **revocation** khác nhau:

- **Expiration:** token vượt thời hạn theo chính sách, không cần một lệnh revoke riêng.
- **Revocation:** AS vô hiệu hóa token/grant theo sự kiện, có thể xảy ra bất kỳ lúc nào trước expiration.

Theo **RFC 7009**, Client có thể gọi revocation endpoint khi AS hỗ trợ để yêu cầu thu hồi token. Ví dụ:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_refresh_demo_A&token_type_hint=refresh_token
```

`token_type_hint` chỉ là gợi ý. AS phải xác thực/ủy quyền bên gọi theo profile và kiểm token có thuộc Client/grant được phép không; không cho một Client tùy ý thu hồi token Client khác.

### 17.1. Thu hồi refresh token có thu hồi access token không?

Tùy hệ thống và chính sách. Thu hồi refresh token **ngăn việc dùng nó để lấy access token mới**. Các access token đã phát có thể:

- Bị AS đồng thời vô hiệu hóa/grant bị chặn, để introspection mới trả `active=false`; hoặc
- Tiếp tục tồn tại đến `exp` nếu chính sách không cascade revocation cho token đã phát.

Không mặc định rằng logout/revoke refresh token khiến **mọi API request** ngay lập tức thất bại. RS cache introspection có thể giữ `active=true` đến hết TTL hợp lệ.

### 17.2. Các loại logout/thu hồi

| Sự kiện | Chính sách có thể cần |
|---|---|
| Người dùng logout trên một thiết bị | Thu hồi refresh family/phiên thiết bị đó; xóa local storage. |
| Người dùng logout khỏi mọi thiết bị | Thu hồi mọi family/session được xác định thuộc người dùng. |
| Mất thiết bị | Thu hồi family gắn với thiết bị và đánh giá access token còn hiệu lực. |
| Thay đổi mật khẩu, khóa tài khoản | Áp chính sách thu hồi session/grant trên nhiều thiết bị theo yêu cầu rủi ro. |
| Client bị disable/compromised | Chặn refresh, có thể revoke access token/grant liên quan và rotate credentials. |
| User rút consent | Thu hồi grant và token liên quan theo hợp đồng AS. |

**Không nên xóa record trước khi hoàn tất trạng thái thu hồi đáng tin** nếu điều đó khiến backup, replica hoặc cache active cũ có thể hồi sinh token. Retention và cleanup vật lý là vấn đề riêng.

## 18. HTTP lỗi khi refresh token hết hạn hoặc không được phép

Khi Client gọi token endpoint, cần phân biệt lỗi **Client authentication**, **grant/refresh token**, **scope** và **AS tạm không khả dụng**.

| Tình huống | OAuth error thường gặp | Ý nghĩa |
|---|---|---|
| Refresh token hết hạn tuyệt đối | `invalid_grant` | Credential/grant không còn được AS chấp nhận. |
| Vượt idle timeout | `invalid_grant` | Hết hiệu lực do không hoạt động theo policy. |
| Token đã revoke/consumed | `invalid_grant` | Refresh không còn dùng được; có thể kích hoạt reuse detection. |
| Refresh token thuộc Client khác | `invalid_grant` hoặc xử lý bảo mật tương ứng | Không đúng Client binding. |
| Confidential Client gửi secret sai | `invalid_client` | AS không xác thực được Client; khác với refresh token hết hạn. |
| Client không được phép dùng refresh grant | `unauthorized_client` | Grant type không được đăng ký/cho phép. |
| Scope yêu cầu vượt quyền | `invalid_scope` | Yêu cầu scope không hợp lệ theo hợp đồng. |
| Request thiếu tham số hoặc sai cấu trúc | `invalid_request` | Request không hợp lệ. |
| AS/database không thể xử lý | Lỗi dịch vụ phù hợp | Không tự suy token đã hết hạn, không cấp token từ state không tin cậy. |

Ví dụ response khi refresh token không được chấp nhận:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

**Không đưa nguyên nhân chi tiết** “RT-A bị replay lúc 10:01 từ IP X” vào error response cho Client chưa được phép. Chi tiết điều tra nên ở audit AS có kiểm soát quyền.

### 18.1. Hết hạn refresh token không phải lỗi RS `invalid_token`

Khi Client đã giữ một access token còn hiệu lực, việc refresh token hết hạn **không tự làm access token đó lập tức vô hiệu** trừ khi AS có chính sách cascade/grant invalidation.

Ngược lại, khi Client đưa **access token hết hạn** tới RS, RS có thể trả `401 invalid_token`. Client sau đó thử refresh. Nếu AS trả `invalid_grant` vì refresh token cũng đã hết hạn, Client phải thực hiện authorization/authentication lại theo luồng phù hợp.

### 18.2. Retry có giới hạn

- `invalid_grant` thường không được giải quyết bằng retry vô hạn cùng token.
- HTTP `5xx`, timeout hoặc `429` có thể được xử lý bằng backoff/jitter theo policy, nhưng cần cân nhắc **ambiguous commit** của rotation.
- Không tự mở rộng expiry, dùng lại token đã consumed hoặc đổi sang grant không được phép.
- Khi không thể refresh an toàn, Client nên kết thúc phiên/đưa người dùng vào luồng cấp quyền lại thay vì rơi vào retry storm.

## 19. Tính toán thời hạn có hiệu lực trong một timeline

### 19.1. Bảng timeline

Giả sử family được cấp ngày **01/01/2026, 10:00 UTC** với absolute 30 ngày, idle 7 ngày; sau mỗi refresh hợp lệ AS cập nhật `last_successful_use_at`, còn absolute deadline cố định.

| Mốc | Sự kiện | Idle deadline sau sự kiện | Absolute deadline | Refresh được phép? |
|---|---|---|---|---|
| 01/01 10:00 | Phát RT-A | 08/01 10:00 | 31/01 10:00 | Có khi mọi điều kiện khác đạt. |
| 04/01 10:00 | Dùng RT-A, phát RT-B | 11/01 10:00 | 31/01 10:00 | Có, RT-A trở thành consumed. |
| 10/01 10:00 | Dùng RT-B, phát RT-C | 17/01 10:00 | 31/01 10:00 | Có. |
| 17/01 10:00 | Không refresh từ ngày 10/01 | 17/01 10:00 | 31/01 10:00 | **Không**, idle deadline đã tới. |
| 18/01 10:00 | Thử dùng RT-C | Đã hết idle | 31/01 10:00 | Không, thường `invalid_grant`. |

Trong timeline này, gia đình refresh token **kết thúc vì idle timeout**, mặc dù absolute deadline vẫn còn 13 ngày.

### 19.2. Trường hợp liên tục hoạt động tới gần absolute deadline

Nếu Client tiếp tục refresh hợp lệ ngày 16/01, 22/01 và 29/01, idle deadline liên tục trượt về sau. Nhưng khi tới **31/01 10:00 UTC**, absolute deadline vẫn chấm dứt quyền refresh.

### 19.3. Việc cấp access token sát absolute deadline

Một tình huống phải định nghĩa rõ: refresh thành công ngay trước khi family hết hạn, AS có thể phát access token TTL 5 phút dù family hết hạn sau vài giây hay không?

Đây là **chính sách AS** cần quyết định:

- Có thể cho access token được phát **sống tới expiration riêng** nếu grant vẫn hợp lệ và không có cascade rule.
- Hoặc cắt access token lifetime theo session/grant deadline, nếu policy yêu cầu mọi access token dừng cùng phiên.
- Nếu refresh grant/session hết hạn, AS có thể không phát token mới trong khoảng sát deadline.

**Không có quy tắc phổ quát** rằng access token `exp` luôn phải bằng refresh token family expiry. Nhưng phải làm rõ behavior và kiểm thử tránh access token sống ngoài ranh giới được sản phẩm cam kết.

## 20. Trải nghiệm người dùng và chiến lược refresh phía Client

### 20.1. Refresh trước khi access token hết hạn

Client có thể đặt lịch refresh sớm hơn `expires_in` để giảm lỗi do network latency và clock skew:

```text
Access token expires_in = 300 giây
Client refresh dự kiến   = trước hạn 30-60 giây
Jitter / backoff         = theo policy và tải hạ tầng
```

Đây là ví dụ lịch Client, **không phải yêu cầu OAuth chung**. Việc refresh access token sớm không được tự tạo kỳ vọng refresh token family không bao giờ hết hạn.

### 20.2. Khi Client offline lâu hơn idle timeout

Một ứng dụng mobile offline 10 ngày có thể vẫn giữ refresh token trong secure storage, nhưng AS đặt idle timeout 7 ngày. Khi có mạng trở lại:

1. Client thử refresh qua token endpoint theo policy.
2. AS phát hiện idle deadline đã qua và trả `invalid_grant` hoặc lỗi phù hợp.
3. Client phải đưa người dùng vào luồng xác thực/ủy quyền lại.
4. Không reset idle deadline bằng thời gian thiết bị tự báo hoặc sửa local token storage.

### 20.3. Không refresh vòng lặp

Khi access token hết hạn, Client có thể refresh **một lần** cho nhóm request đang chờ. Nếu token endpoint trả `invalid_grant`, Client không nên tiếp tục thử ngay với cùng refresh token mỗi request API mới; nếu response token mới đã được cấp và lưu thành công, phải thay thế refresh token cũ **một cách nguyên tử**.

## 21. Nhiều thiết bị, nhiều phiên và giới hạn refresh token family

Một người dùng có thể đăng nhập trên điện thoại, laptop và máy tính công ty. Nếu AS dùng cùng một refresh token cho mọi thiết bị, một lần logout/mất thiết bị có thể khó xử lý mà không ảnh hưởng phiên khác.

### 21.1. Family theo phiên/thiết bị

Một lựa chọn thường gặp:

```text
user-42
  family-mobile-A:
    client=mobile-app
    device_context=phone-1
    absolute_expiry=...
    idle_deadline=...
  family-web-B:
    client=tasks-web-bff
    session_context=browser-B
    absolute_expiry=...
    idle_deadline=...
  family-web-C:
    client=tasks-web-bff
    session_context=browser-C
    absolute_expiry=...
    idle_deadline=...
```

`device_context` ở đây là metadata ứng dụng **được xác minh theo policy**, không phải một string Client tự nêu là đủ tin cậy.

### 21.2. Logout một thiết bị hay toàn bộ?

- Logout một thiết bị: thu hồi family tương ứng, xóa local token của thiết bị đó.
- Logout mọi thiết bị: thu hồi tất cả family/grant/session có liên quan theo policy.
- Mất thiết bị: chặn refresh family bị lộ, đánh giá liệu các access token đã phát cần thu hồi theo cascade.
- Với Client chung dùng ở nhiều thiết bị, không đồng nhất **Client ID** với **một thiết bị**.

### 21.3. Giới hạn số family đang hoạt động

AS có thể giới hạn số phiên/thiết bị, mỗi family có absolute và idle deadline riêng. Khi vượt giới hạn, có thể yêu cầu xác nhận để thu hồi phiên cũ. Đây là **chính sách sản phẩm**, không phải thuộc tính bắt buộc của OAuth.

Cần tránh việc người dùng đăng nhập lại trên một thiết bị vô tình thu hồi refresh token của thiết bị khác nếu sản phẩm không chủ định như vậy.

## 22. Clock skew, timezone và sai đơn vị thời gian

Thời hạn là chính sách bảo mật nên phải tính nhất quán.

### 22.1. Dùng UTC/epoch và server time

AS nên dùng timestamp UTC hoặc Unix epoch nhất quán. Timezone chỉ phục vụ hiển thị cho người dùng; việc thay đổi múi giờ của điện thoại không được làm absolute expiry trượt.

### 22.2. Giây và mili-giây

```javascript
// Chỉ minh họa chuyển đơn vị; không thay OAuth token validator.
const expiresAtSeconds = 1893456000;
const nowSeconds = Math.floor(Date.now() / 1000);

const expired = nowSeconds >= expiresAtSeconds;
```

`Date.now()` trả mili-giây. Không so trực tiếp với epoch giây hoặc dùng `PX` Redis mà nhầm với `EX`.

### 22.3. Đồng hồ AS nhiều node

Nếu AS chạy nhiều region, đồng hồ lệch hoặc replica lag có thể khiến một node chấp nhận refresh token mà node khác đã cho hết hạn. Cần đồng bộ thời gian, chọn nguồn giờ tin cậy cho transaction và giới hạn leeway theo policy.

Một hệ thống có hard absolute deadline không nên “cộng thêm 5 phút” mặc định ở mọi node chỉ để tránh lỗi time sync.

### 22.4. Khi deadline không có giá trị

Nếu bản ghi refresh token thiếu `absolute_expires_at` mà hợp đồng yêu cầu, AS phải xử lý như **lỗi dữ liệu/chính sách**, không tự hiểu token sống vô hạn. Tương tự `idle_timeout_seconds` phải có giá trị hợp lệ theo cấu hình; không suy từ tham số Client tự gửi.

## 23. Multi-region, backup và lỗi hồi sinh refresh token

Refresh token rotation có yêu cầu consistency khắt khe vì mỗi token hiện tại thường chỉ được phép tiêu thụ một lần.

### 23.1. Replica stale

```text
Region A: RT-A được consume, RT-B là current.
Region B: replica chưa nhận cập nhật, vẫn thấy RT-A current.
Client/attacker: gửi RT-A đến Region B.
```

Nếu Region B chỉ đọc replica cũ rồi phát RT-C, hệ thống có thể tạo hai successor. **Không được cho rotation quyết định dựa duy nhất trên eventual-consistent read** nếu policy yêu cầu one-time use.

Các giải pháp có thể gồm:

- Route một family tới một authoritative leader/partition.
- Transaction/CAS trên storage đảm bảo atomicity cần thiết.
- Quản lý monotonically increasing family generation/version.
- Replication, failover và fencing để node cũ không commit trái phép.
- Từ chối tạm thời khi không đạt mức consistency bắt buộc, thay vì mặc định active.

### 23.2. Backup restore

Nếu AS khôi phục snapshot trước khi RT-A được consume, snapshot có thể ghi RT-A vẫn còn active. Cần cơ chế **revocation/consumed log, epoch, recovery checkpoint** hoặc làm vô hiệu các refresh family không chứng minh được trạng thái sau restore.

Không tuyên bố “restore DB thành công nên refresh token cũ an toàn” nếu replay state đã mất.

### 23.3. Phân vùng issuer và tenant

Refresh token phải gắn với issuer/Client/tenant theo ngữ cảnh đáng tin. Cache key hoặc token store lookup không được dựa đơn thuần vào `tenant_id` do caller tự gửi. Nếu một AS phục vụ nhiều tenant, binding và quyền refresh phải được kiểm trong authoritative record và policy.

## 24. Độ sẵn sàng và fail-closed khi refresh token không xác minh được

Một hệ thống cần phân biệt:

- **Token hết hạn/thực sự không hợp lệ:** AS có bằng chứng để từ chối bằng OAuth error thích hợp.
- **AS/token store không khả dụng:** AS chưa thể xác minh token và không được cấp token mới bằng phỏng đoán.
- **Client mất kết nối sau khi AS commit rotation:** có thể tồn tại trạng thái không rõ kết quả ở Client; xử lý theo chính sách retry/idempotency/re-authorization, không tự cấp lại từ token đã consumed.

### 24.1. Các failure mode

| Sự cố | Hành vi an toàn |
|---|---|
| DB refresh token không truy cập được | Không cấp access token mới nếu không xác minh/commit state; trả lỗi dịch vụ phù hợp. |
| Cache refresh token miss nhưng DB khỏe | Đọc authoritative store; không coi miss là token active. |
| Thông điệp rotation đến muộn | Kiểm generation/version; không đảo ngược trạng thái consumed. |
| Network timeout sau refresh request | Không retry vô hạn cùng refresh token; xử lý khả năng AS đã commit. |
| Client credential sai | Lỗi Client authentication; không bỏ xác thực chỉ vì refresh token còn hạn. |
| RS introspection outage | RS fail closed nếu không có metadata access token còn tin cậy; không suy refresh token vẫn dùng được. |
| Đồng hồ bất thường | Giới hạn sự sai lệch và cảnh báo; không kéo dài deadline tự động. |
| Load quá cao | Rate limit, backpressure, retry giới hạn; không giảm tiêu chuẩn xác minh. |

### 24.2. Lỗi refresh không được che bằng gia hạn access token

Một lỗi nguy hiểm là Client/server đổi `expires_in` hoặc AS “nới” access token cũ mỗi khi token endpoint lỗi. Nếu access token đã hết hạn, RS phải từ chối theo validation của nó, không dựa vào mong muốn của Client.

Tăng availability bằng storage HA, replication/consistency phù hợp, timeout, circuit breaker và observability, **không** bằng cho token hết hạn sống lại.

## 25. Case study: ứng dụng quản lý công việc nhiều thiết bị

### 25.1. Bối cảnh

Hệ thống minh họa:

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Client Web: `tasks-web-bff`, dùng Authorization Code + PKCE.
- Client Mobile: `tasks-mobile`, dùng Authorization Code + PKCE.
- Access token: opaque, TTL 5 phút, `aud=tasks-api`.
- Refresh token: absolute family lifetime 30 ngày, idle timeout 7 ngày.
- Rotation: token hiện tại được tiêu thụ sau refresh thành công, AS phát successor.
- RS introspect access token và có thể cache `active=true` trong TTL ngắn theo revocation SLO.

### 25.2. Người dùng hoạt động đều

Ngày 01/01, `tasks-web-bff` được cấp RT-A. Ngày 04/01 Client refresh hợp lệ thành RT-B. AS cập nhật last successful use, idle deadline chuyển từ ngày 08/01 sang 11/01, absolute deadline vẫn ngày 31/01.

Khi Client dùng RT-B tiếp vào ngày 10/01, idle deadline chuyển sang 17/01. Client có thể tiếp tục refresh nếu grant/session/Client policy còn hợp lệ và các deadline chưa tới.

### 25.3. Người dùng không hoạt động

Sau lần refresh 10/01, người dùng ngừng sử dụng web Client; không có refresh thành công thêm. Tới ngày 17/01 10:00 UTC, idle timeout đạt giới hạn. Ngày 18/01 Client thử refresh nhưng AS từ chối, dù absolute deadline 31/01 chưa tới.

Client nên yêu cầu người dùng thực hiện authorization/authentication lại theo luồng phù hợp, không tự kéo dài idle deadline từ local storage.

### 25.4. Điện thoại mất và logout từ xa

Family mobile có refresh token khác family web. Người dùng báo mất điện thoại; AS thu hồi family mobile và có thể cascade revoke access token theo security policy.

Family web không nhất thiết bị thu hồi nếu chính sách chỉ xử lý một thiết bị. Tuy nhiên nếu có dấu hiệu tài khoản bị compromise, AS có thể thu hồi mọi family và yêu cầu đăng nhập lại.

### 25.5. Token bị lấy cắp và reuse

Kẻ tấn công sao chép RT-B của web Client. Client hợp lệ refresh RT-B thành RT-C. Kẻ tấn công thử RT-B: AS nhận biết token đã consumed. Nếu policy cho phép phát hiện reuse, AS đánh dấu sự cố và có thể thu hồi family để cắt cả Client hợp lệ lẫn attacker, rồi yêu cầu xác thực lại.

Không nên trả chi tiết “token của user-42 bị dùng từ IP X” cho bên gọi token endpoint không được phép. Telemetry/audit nội bộ phải giữ đủ dấu vết an toàn để điều tra.

### 25.6. Trạng thái ở Resource Server

Access token do refresh mới phát vẫn phải có `aud=tasks-api`, scope đã cấp, thời hạn phù hợp và trạng thái introspection hoạt động. Tasks API không được chấp nhận refresh token làm Bearer token, và không được cho Client có `tasks:read` xóa task cần `tasks:delete`.

**Kết luận case study:** Refresh token lifetime quyết định **khả năng tiếp tục xin access token**; access token validation tại RS quyết định **request API hiện tại** có được phép hay không.

## 26. Ma trận kiểm thử thời hạn refresh token

Một bài test tốt cần kiểm **mốc thời gian, trạng thái grant/family, concurrency và lỗi mạng**, không chỉ thử refresh một lần thành công.

| Kịch bản | Điều kiện | Kết quả kỳ vọng |
|---|---|---|
| Refresh hợp lệ | Token current, chưa hết absolute/idle, Client đúng. | AS cấp token mới theo policy. |
| Đúng absolute deadline | `now == absolute_expires_at`. | Không refresh. |
| Sau absolute deadline | `now > absolute_expires_at`. | Từ chối, thường `invalid_grant`. |
| Trước absolute deadline một giây | Không có giới hạn khác vi phạm. | Có thể refresh theo policy; successor không kéo dài absolute. |
| Idle timeout đúng ranh giới | `now == last_use + idle_timeout`. | Từ chối theo phép so sánh deadline. |
| Không hoạt động lâu hơn idle | Family chưa hết absolute nhưng đã hết idle. | Từ chối. |
| Refresh thành công trước idle deadline | Token current, hợp lệ. | Cập nhật last successful use, giữ absolute deadline. |
| Refresh thất bại | Scope sai/Client sai. | Không tự cập nhật idle deadline. |
| Rotation liên tục | RT-A → RT-B → RT-C. | Chỉ token hiện tại dùng được; giữ family absolute. |
| Reuse token cũ | RT-A sau khi RT-B đã cấp. | Từ chối và xử lý replay theo policy. |
| Hai refresh đồng thời | Cả hai dùng RT-A. | Chỉ một atomic consumption thành công; không tạo hai successor độc lập. |
| Timeout sau commit | AS đã tạo RT-B, Client chưa nhận. | Hành vi recovery/re-auth theo policy; không cho RT-A sống lại tùy tiện. |
| Refresh token đã revoke | Family/token bị thu hồi. | Không cấp token mới. |
| User session hết hạn | Refresh vẫn trước absolute/idle nhưng session policy yêu cầu reauth. | Từ chối/reauthorize phù hợp. |
| Client bị disabled | Credential/Client không còn được AS chấp nhận. | Không cấp token mới. |
| Sai Client binding | Token thuộc Client A nhưng Client B gửi. | Từ chối, không tiết lộ metadata nhạy cảm. |
| Sender binding sai | Thiếu/sai DPoP/mTLS proof khi AS yêu cầu. | Từ chối. |
| Scope mở rộng | Grant chỉ có `tasks:read`, xin `tasks:delete`. | Không cấp quyền vượt grant. |
| Audience ngoài phạm vi | Xin token cho Billing khi grant chỉ cho Tasks. | Từ chối theo resource/scope policy. |
| Client Credentials | Client không được cấp refresh token theo policy. | Xin access token bằng Client authentication, không dùng refresh. |
| Token response `expires_in=300` | Refresh token absolute 30 ngày. | `expires_in` phản ánh access token, không coi refresh hết hạn sau 300 giây. |
| Timestamp giây/mili-giây | Converter dùng sai đơn vị. | Test phát hiện và không cho vượt hạn. |
| Multiple AS nodes | Rotation qua hai node/region. | Không double-consume token hiện tại. |
| DB authoritative outage | Không thể xác minh/commit rotation. | Không cấp token từ cache stale. |
| Redis cache miss | DB còn token hợp lệ. | Read-through/cache-aside đúng, không coi miss là hết hạn. |
| Backup restore | Snapshot trước rotation/revoke. | Token đã consumed/revoked không sống lại. |
| Logout một thiết bị | Chỉ family của device bị revoke theo policy. | Family khác không bị chặn ngoài ý muốn. |
| Logout toàn bộ | Tất cả family liên quan bị revoke. | Không refresh trên những thiết bị cũ. |
| RS access token validation | Access token hết hạn, refresh token còn hạn. | RS từ chối token cũ; Client có thể refresh qua AS. |
| RS cache sau revoke | AS đã revoke, RS còn cache active. | Độ trễ chặn access token nằm trong SLO đã cam kết. |
| Telemetry an toàn | Có invalid_grant/reuse/expiry. | Log reason code không lộ raw token hoặc Client secret. |

### 26.1. Test với đồng hồ giả lập

Thay vì chờ 30 ngày, test nên dùng đồng hồ giả lập ở AS để kiểm:

```text
family_created_at = T0
absolute_deadline = T0 + 30 days
idle_deadline     = T0 + 7 days

assert refresh(T0 + 6 days) succeeds if other checks pass
assert family.absolute_deadline remains T0 + 30 days
assert refresh(exactly idle_deadline) fails without another use
assert refresh(exactly absolute_deadline) fails
```

Bài test cần lưu ý **sau một lần refresh thành công idle deadline đã thay đổi**, do đó mỗi assertion phải dùng state mới hoặc dựng family riêng cho từng tình huống để tránh test sai.

### 26.2. Test bảo mật và distributed consistency

- Hai request dùng cùng refresh token được gửi song song vào **hai AS node khác nhau**.
- Sau khi AS commit consumed, cache/replica stale không được tạo successor mới.
- Reuse detection không bị vô hiệu bởi retry storm hay failover.
- Backup restore giữ được consumed/revocation history hoặc buộc token không rõ state bị từ chối.
- Logout/revoke được phản ánh qua mọi token family và RS đúng cam kết.

## 27. Observability: đo tuổi thọ và sự cố làm mới token

Một số chỉ số hữu ích phía AS:

| Nhóm | Metric/điều cần đo | Ý nghĩa |
|---|---|---|
| Token lifetime | Phân phối absolute lifetime được cấp theo Client loại/risk tier. | Phát hiện policy quá rộng. |
| Idle expiry | Số family hết hạn do không hoạt động. | Đánh giá trải nghiệm/offline usage. |
| Absolute expiry | Số lần refresh thất bại vì absolute deadline. | Đánh giá nhu cầu reauthorization. |
| Rotation | Thành công/thất bại theo Client, lỗi commit và concurrency conflict. | Phát hiện race/lỗi lưu trạng thái. |
| Replay | Số sự kiện reuse đã xác định và family bị revoke. | Phát hiện token bị lộ hoặc bug Client. |
| Client auth | `invalid_client` theo authentication method. | Phân biệt credential rotation với refresh expiry. |
| Token endpoint | `invalid_grant`, `invalid_scope`, `429`, `5xx`, latency p95/p99. | Tách lỗi người dùng và hạ tầng. |
| Retention | Số token/family hết hạn chờ cleanup. | Ngăn dữ liệu nhạy cảm tích tụ vô hạn. |
| Revocation | Từ lúc AS revoke tới lúc không thể refresh và RS ngừng chấp nhận access token. | Đo đúng tác động end-to-end. |
| Reliability | DB/cache failure, replication lag, stale state detection. | Bảo vệ kết luận expiration/rotation. |

**Không log** raw refresh token, access token, client secret, JWT assertion, private key hoặc nguyên HTTP `Authorization` header. Mã lý do audit nên được bảo vệ và không tiết lộ chi tiết subject/Client không được phép.

Một dashboard chỉ cho biết “refresh success rate 99,9%” chưa chứng minh bảo mật; cần đo các ca **rotation double-consumption, token dùng sau deadline và revocation lag**.

## 28. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`expires_in` là thời hạn refresh token.” | Theo RFC 6749, nó là **access token lifetime**; refresh expiry cần policy/metadata riêng. |
| “Refresh token không bao giờ hết hạn.” | AS có thể và nên áp giới hạn theo policy, gồm absolute/idle, session và revocation. |
| “Refresh mỗi ngày thì tuyệt đối không phải đăng nhập lại.” | Idle window có thể trượt, nhưng absolute/session limit vẫn chấm dứt khả năng refresh. |
| “Rotation sinh RT mới thì reset lại absolute 30 ngày.” | Không tự vượt deadline family đã xác lập trước. |
| “Access token hết hạn nghĩa refresh token cũng hết hạn.” | Hai loại có vòng đời khác nhau. |
| “Refresh token hết hạn làm mọi access token đã cấp mất hiệu lực ngay.” | Tùy cascade/grant policy; RS còn cache có thể làm tác động trễ. |
| “Client đã có `client_id` là refresh được.” | Confidential Client cần xác thực khi policy yêu cầu; refresh token phải bound đúng Client. |
| “PKCE đủ để bảo vệ refresh token bị lộ.” | PKCE bảo vệ authorization code; refresh cần rotation hoặc sender constraint và lưu trữ an toàn. |
| “Dùng lại RT-A sau rotation chỉ là retry bình thường.” | Có thể là replay; AS phải có policy xử lý và không mặc định cho lại successor. |
| “Cache thấy RT-A active thì cho refresh.” | Rotation cần atomic authoritative state transition. |
| “AS DB lỗi thì có thể cấp token vì record cache còn sống.” | Không cấp nếu không chứng minh trạng thái/grant/rotation theo yêu cầu. |
| “Đổi múi giờ trên điện thoại kéo dài refresh token.” | AS dùng UTC/server clock đáng tin. |
| “Xóa token khỏi Client là đã thu hồi token ở AS.” | Local deletion không vô hiệu bản sao bị đánh cắp; cần revocation/expiry theo policy. |
| “Refresh token có thể gọi API như Bearer access token.” | RS chỉ chấp nhận access token đúng loại/profile/audience. |
| “Client Credentials luôn phải có refresh token.” | Thông thường có thể xin access token mới bằng Client auth; AS thường không nên phát refresh token cho grant này. |
| “Lỗi `invalid_grant` luôn nghĩa refresh token hết hạn.” | Có thể là revoked, reuse, Client binding, grant sai hoặc các điều kiện khác. |

## 29. Câu hỏi tự kiểm tra

**1.** Client nhận token response `expires_in=300` và một refresh token. Có thể kết luận refresh token hết hạn sau 5 phút không?  
**Trả lời:** Không. `expires_in` mô tả access token lifetime; refresh token lifetime do AS đặt và có thể không được trả bằng field chuẩn chung.

**2.** AS đặt absolute 30 ngày và idle 7 ngày. Client refresh thành công sau 3 ngày. Điều gì thay đổi?  
**Trả lời:** Idle deadline có thể trượt theo lần sử dụng thành công; absolute deadline của family vẫn cố định nếu đã xác lập.

**3.** Family còn 1 ngày trước absolute deadline. Client refresh thành công và AS phát token kế nhiệm. Token mới có được tự sống thêm 30 ngày không?  
**Trả lời:** Không tự động. Việc rotation không được mở rộng vượt deadline đã xác lập trước, trừ khi có một grant/authorization mới theo policy.

**4.** Client không refresh trong 8 ngày, idle timeout 7 ngày nhưng absolute deadline còn 20 ngày. AS nên làm gì?  
**Trả lời:** Từ chối refresh do idle timeout nếu policy tính hoạt động theo lần refresh thành công và không có sự kiện khác hợp lệ.

**5.** Hai request đồng thời dùng RT-A để đổi token. Cả hai đều đọc `active=true` trong Redis cache. Có được phát hai token kế nhiệm không?  
**Trả lời:** Không. Phải dùng atomic authoritative transition/compare-and-swap để chỉ một lần tiêu thụ hợp lệ.

**6.** AS commit RT-A → RT-B nhưng response RT-B bị mất. Client còn RT-A và retry. Có chắc lần retry được chấp nhận không?  
**Trả lời:** Không. AS có thể coi RT-A là token đã consumed/replay. Cần xử lý ambiguity theo policy/recovery/reauthorization; không nới reuse detection tùy tiện.

**7.** Refresh token còn absolute/idle hạn nhưng Client bị khóa. Có tiếp tục phát token mới không?  
**Trả lời:** Không nếu AS policy không cho phép Client/grant đó. Expiry chưa tới không thắng revocation/Client policy.

**8.** Public SPA dùng PKCE thì có thể giữ refresh token Bearer không rotation vô hạn không?  
**Trả lời:** Không. PKCE không thay bảo vệ refresh token; nếu AS cấp cho public Client, cần tuân security BCP về rotation hoặc sender-constrained tokens.

**9.** User logout, Client xóa local refresh token. Một bản sao token đã bị đánh cắp trước đó có tự mất hiệu lực không?  
**Trả lời:** Không. Cần AS revoke hoặc chờ expiry/policy; local deletion không tác động tới bản sao.

**10.** Refresh token đã hết hạn nhưng access token hiện tại vẫn còn hiệu lực. RS có cần từ chối access token ngay không?  
**Trả lời:** Không nhất thiết, tùy AS/grant cascade policy. RS xác minh access token theo trạng thái, audience, scope, expiration và revocation của access token.

**11.** AS authoritative store không khả dụng, cache báo refresh token `active=true`. Có được cấp access token mới không?  
**Trả lời:** Không nếu không thể xác minh và commit rotation/grant state an toàn. Fail closed, báo lỗi dịch vụ thích hợp.

**12.** Tại đúng `absolute_expires_at`, refresh token có còn được chấp nhận không?  
**Trả lời:** Không theo mô hình `now >= deadline` là hết hạn. Phải test biên thời gian và đồng bộ clock.

## 30. Tài liệu tiêu chuẩn và liên hệ

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant (`6), token response (`5.1), ràng buộc Client, scope và các mã lỗi token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách RS sử dụng access token; refresh token không phải Bearer access token cho API.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và ảnh hưởng đến các token/grant liên quan.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ authorization code grant; PKCE không tự thay rotation của refresh token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh opaque **access token** qua `active` và metadata; RS cần kiểm scope/audience/expiration.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication và token binding khi dùng mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens và proof-of-possession theo profile.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc tài nguyên/audience khi xin token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): rotation/sender constraint cho public Client, refresh token lifetime/idle expiry và thực hành giảm replay.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): phân biệt claims/lifetime của JWT access token với refresh token trong AS.

**Kết luận:** **Thời hạn refresh token** là chính sách mà Authorization Server thực thi để giới hạn **khả năng cấp lại access token**, không phải một phần kéo dài của `expires_in`. Thiết kế an toàn kết hợp **absolute deadline**, **idle timeout**, **Client/grant/session binding**, **rotation hoặc sender constraint**, **reuse detection**, **revocation** và **atomic state transition**. Các lần refresh thành công có thể làm mới **idle deadline** nhưng không tự xóa **absolute deadline** đã xác lập. Khi AS không thể xác minh trạng thái, không được phát token theo phỏng đoán; còn khi Client nhận access token mới, Resource Server vẫn phải xác minh **active, audience, scope, expiration và quyền trên tài nguyên** như bình thường.
