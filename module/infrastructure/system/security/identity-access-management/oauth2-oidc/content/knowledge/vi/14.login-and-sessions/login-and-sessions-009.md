# Phiên nhiều thiết bị và quản lý đăng xuất

Một người dùng có thể đăng nhập cùng lúc trên laptop, điện thoại, máy tính bảng và nhiều trình duyệt. Mỗi lần đăng nhập có thể tạo một **phiên cục bộ (RP session)** riêng tại ứng dụng, trong khi OpenID Provider (OP) có thể duy trì một **phiên đăng nhập trung tâm (OP session)** để hỗ trợ Single Sign-On (SSO). Quản lý nhiều thiết bị an toàn đòi hỏi hệ thống phân biệt các phiên này, cho phép người dùng xem và kết thúc từng phiên, đồng thời phối hợp logout và thu hồi token theo đúng phạm vi.

OAuth 2.0 cấp quyền truy cập API thông qua access token và có thể cấp refresh token; OpenID Connect (OIDC) bổ sung xác thực người dùng và các cơ chế logout liên quan. Việc xóa cookie tại một trình duyệt không tự động kết thúc phiên ở thiết bị khác, thu hồi refresh token hoặc đóng phiên SSO tại OP. Ngược lại, kết thúc phiên OP cũng không đảm bảo mọi RP đã xóa phiên cục bộ nếu các RP không nhận hoặc không xử lý thông báo logout.

Nội dung áp dụng cho web server, SPA, native app, API và dịch vụ; không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. Phân biệt các loại phiên và token

Trong một hệ thống OIDC, từ “phiên đăng nhập” có thể chỉ nhiều trạng thái khác nhau. Cần xác định rõ đối tượng nào đang được quản lý trước khi thiết kế logout.

| Thành phần | Được quản lý bởi | Phạm vi | Ví dụ kết thúc |
| --- | --- | --- | --- |
| OP session | OpenID Provider | Phiên đăng nhập của người dùng tại máy chủ định danh; có thể phục vụ SSO cho nhiều RP. | Người dùng đăng xuất khỏi OP hoặc OP hết hạn phiên. |
| RP session | Ứng dụng/Relying Party | Phiên người dùng tại một ứng dụng trên một trình duyệt hoặc thiết bị. | Xóa phiên hiện tại, hết hạn hoặc nhận logout notification. |
| Access token | Authorization Server và Resource Server | Quyền gọi một API/audience trong thời hạn và scope được cấp. | Hết hạn, bị thu hồi hoặc bị Resource Server từ chối qua kiểm tra trạng thái. |
| Refresh token | Authorization Server và client | Khả năng xin access token mới theo grant và chính sách. | Thu hồi, rotation phát hiện reuse, hết hạn hoặc client xóa credential. |
| Browser/app credential | Trình duyệt hoặc ứng dụng native | Cookie phiên, secure storage hoặc credential cục bộ. | Xóa cookie, xóa secure storage hoặc reset ứng dụng. |

Một người dùng có thể có một OP session nhưng nhiều RP session ở các ứng dụng khác nhau. Một ứng dụng cũng có thể có nhiều RP session cho cùng một người dùng trên nhiều thiết bị. `sub` xác định chủ thể trong miền issuer; nó không phải mã định danh của một phiên cụ thể. Claim `sid`, nếu OP hỗ trợ và phát hành theo OIDC Session Management/Logout, có thể xác định một phiên OP cụ thể.

### 1.1. Một thiết bị không đồng nghĩa với một tài khoản

Không nên dùng riêng `sub` để đại diện cho một phiên. Nếu hệ thống lưu một bản ghi duy nhất theo `(iss, sub)`, đăng nhập từ điện thoại có thể ghi đè phiên laptop hoặc thao tác logout một thiết bị có thể vô tình kết thúc mọi thiết bị.

Nên dùng một mã phiên nội bộ ngẫu nhiên cho mỗi lần đăng nhập tại RP. Bản ghi phiên liên kết với `(iss, sub)`, client, thiết bị/trình duyệt và các mốc thời gian. Nếu OP cung cấp `sid`, lưu nó như một thuộc tính liên kết để nhận thông báo logout từ OP.

### 1.2. Mô hình dữ liệu phiên gợi ý

Một bản ghi phiên có thể gồm:

```json
{
  "session_id": "rp_sess_7f3c...",
  "issuer": "https://identity.example.com",
  "subject": "user-8f31a2",
  "client_id": "employee-portal",
  "op_sid": "op-session-31ab",
  "device_label": "Laptop cá nhân",
  "created_at": "2026-12-04T08:00:00Z",
  "last_seen_at": "2026-12-04T09:12:00Z",
  "idle_expires_at": "2026-12-04T09:42:00Z",
  "absolute_expires_at": "2026-12-04T20:00:00Z",
  "status": "ACTIVE",
  "refresh_token_reference": "rt_family_4d92"
}
```

Đây là mô hình minh họa. Không lưu refresh token thô trong bản ghi hiển thị hoặc log. Nếu ứng dụng cần giữ refresh token, lưu ở kho bí mật phù hợp, mã hóa và giới hạn quyền truy cập. `device_label` nên là tên dễ hiểu do ứng dụng tạo hoặc người dùng đặt; không dựa vào fingerprint xâm lấn để khẳng định danh tính thiết bị.

Các trạng thái thường dùng:

- `ACTIVE`: phiên đang hoạt động.
- `IDLE_EXPIRED`: quá thời gian không hoạt động.
- `ABSOLUTE_EXPIRED`: đã đạt thời hạn tối đa.
- `REVOKED`: người dùng, quản trị viên hoặc chính sách đã kết thúc phiên.
- `LOGOUT_PENDING`: đang xử lý logout hoặc thông báo logout chưa được hoàn tất.

Chuyển trạng thái phải được thực hiện nhất quán để request đang chạy không thể tạo lại phiên đã bị thu hồi.

## 2. Tách phiên theo từng thiết bị

Khi người dùng đăng nhập trên một thiết bị mới, RP tạo một phiên mới. Mỗi phiên có cookie/session identifier hoặc credential riêng, thời gian hoạt động và trạng thái độc lập. Nếu người dùng đăng nhập trên laptop và điện thoại, họ có thể nhìn thấy hai mục trong trang “Thiết bị và phiên đang đăng nhập”.

Ví dụ:

| Phiên | Thiết bị | Hoạt động gần nhất | Trạng thái |
| --- | --- | --- | --- |
| Phiên A | Laptop cá nhân – trình duyệt web | 09:12 hôm nay | Đang hoạt động |
| Phiên B | Điện thoại – ứng dụng mobile | 08:45 hôm nay | Đang hoạt động |
| Phiên C | Máy tính bảng – trình duyệt web | Hôm qua | Không hoạt động, sắp hết hạn |

Người dùng nên có thể:

- Đăng xuất thiết bị hiện tại.
- Đăng xuất một thiết bị khác đã chọn.
- Đăng xuất tất cả thiết bị, ngoại trừ phiên hiện tại nếu sản phẩm hỗ trợ lựa chọn đó.
- Xem thời gian đăng nhập, hoạt động gần nhất và thông tin thiết bị ở mức vừa đủ để nhận biết.
- Nhận thông báo bảo mật khi có đăng nhập mới hoặc khi một phiên bị kết thúc do hoạt động bất thường.

Thông tin thiết bị hiển thị có thể không chính xác tuyệt đối vì user-agent có thể bị giả mạo, IP thay đổi và thiết bị có thể dùng VPN. Giao diện nên nói rõ đây là thông tin ước lượng, không phải bằng chứng pháp y.

## 3. Bảo vệ cookie và vòng đời RP session

Đối với web server, trình duyệt thường giữ một session identifier trong cookie. Cookie phiên nên có các thuộc tính bảo mật phù hợp:

```http
Set-Cookie: __Host-app_session=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `Secure`: chỉ gửi cookie qua HTTPS.
- `HttpOnly`: JavaScript không đọc trực tiếp được cookie.
- `SameSite`: giảm rủi ro CSRF; chọn `Lax`, `Strict` hoặc `None` theo luồng điều hướng và callback OIDC. `SameSite=None` yêu cầu `Secure`.
- Tiền tố `__Host-` yêu cầu `Secure`, `Path=/` và không có `Domain`, giúp giới hạn phạm vi cookie theo host.

Không đưa access token, refresh token hoặc ID token vào cookie phiên nếu kiến trúc không có thiết kế bảo vệ phù hợp. Với mô hình BFF, cookie thường chỉ chứa session identifier opaque; backend giữ token trong kho được bảo vệ.

### 3.1. Xoay vòng session identifier

Sau khi đăng nhập thành công, xác thực lại hoặc nâng quyền, RP nên tạo session identifier mới và vô hiệu hóa identifier cũ. Điều này giúp chống session fixation, trong đó kẻ tấn công tìm cách khiến nạn nhân sử dụng một session identifier mà kẻ tấn công đã biết.

Không tái sử dụng session identifier trước đăng nhập làm phiên đã xác thực. Khi logout, xóa phiên ở server-side trước hoặc đồng thời với việc xóa cookie trên trình duyệt. Xóa cookie phía client mà không vô hiệu hóa bản ghi phía server có thể để lại một phiên vẫn dùng được nếu identifier bị đánh cắp.

### 3.2. Idle timeout và absolute timeout

RP nên áp dụng ít nhất hai giới hạn:

- **Idle timeout:** kết thúc phiên sau một khoảng thời gian không có hoạt động phù hợp.
- **Absolute timeout:** kết thúc phiên sau thời hạn tối đa tính từ lúc tạo, kể cả khi người dùng vẫn hoạt động.

Refresh token hoặc request nền không nên tự động kéo dài absolute timeout vô hạn. Với thao tác nhạy cảm, có thể yêu cầu xác thực lại hoặc step-up authentication dựa trên `auth_time`, `acr` hoặc chính sách riêng. Thời hạn cụ thể phụ thuộc mức độ rủi ro và yêu cầu nghiệp vụ; không có một con số phù hợp cho mọi ứng dụng.

## 4. Đăng xuất cục bộ tại một thiết bị

Logout cục bộ kết thúc phiên tại RP hiện tại. Ví dụ người dùng chọn “Đăng xuất khỏi thiết bị này” trên laptop:

1. RP xác thực yêu cầu logout và kiểm tra CSRF nếu thao tác được khởi tạo từ trình duyệt.
2. RP đánh dấu bản ghi session hiện tại là `REVOKED` hoặc trạng thái kết thúc tương đương.
3. RP xóa liên kết với refresh token family và yêu cầu thu hồi refresh token nếu chính sách/OP hỗ trợ.
4. RP xóa cookie phiên trên trình duyệt với cùng tên, domain/path và thuộc tính tương ứng.
5. RP điều hướng đến trang đã đăng xuất và không để lại token trong URL, history hoặc log.

Logout cục bộ không nhất thiết đăng xuất người dùng khỏi OP. Nếu OP session vẫn còn, lần truy cập sau có thể SSO và đăng nhập lại mà không yêu cầu nhập thông tin xác thực. Đây là hành vi có thể mong muốn nếu sản phẩm chỉ muốn thoát khỏi một ứng dụng.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Browser/Device A
    participant RP as Ứng dụng (RP)
    participant S as Session Store

    U->>B: Chọn Đăng xuất thiết bị này
    B->>RP: POST /logout với CSRF protection
    RP->>S: Đánh dấu RP session A là REVOKED
    S-->>RP: Đã kết thúc phiên A
    RP->>RP: Thu hồi refresh token nếu cần
    RP-->>B: Xóa cookie và redirect đến trang logout
    Note over U,S: Phiên trên thiết bị B vẫn còn hoạt động
```

## 5. Đăng xuất khỏi OP và SSO

OIDC RP-Initiated Logout cho phép RP yêu cầu OP kết thúc phiên đăng nhập của người dùng tại OP. RP thường lấy `end_session_endpoint` từ OpenID Provider metadata đã tin cậy.

Request có thể gồm:

- `id_token_hint`: ID token gần đây của người dùng, giúp OP nhận biết phiên cần kết thúc. Đây là giá trị nhạy cảm, không ghi log và chỉ gửi đến endpoint logout của OP.
- `post_logout_redirect_uri`: URI đích sau khi OP xử lý logout; phải được đăng ký trước với OP.
- `state`: giá trị ngẫu nhiên để RP liên kết phản hồi sau logout với yêu cầu đã khởi tạo.
- `client_id`: có thể được dùng theo profile/nhà cung cấp, đặc biệt khi không gửi `id_token_hint`.

Ví dụ redirect khái niệm:

```text
https://identity.example.com/logout?
  id_token_hint=ID_TOKEN_HINT&
  post_logout_redirect_uri=https%3A%2F%2Fportal.example.com%2Flogged-out&
  state=RANDOM_LOGOUT_STATE
```

RP phải dùng URL `end_session_endpoint` từ metadata của issuer đã xác minh, không lấy endpoint tùy ý từ request của người dùng. `post_logout_redirect_uri` phải khớp URI đã đăng ký; không cho phép open redirect. Khi nhận phản hồi có state, RP kiểm tra state trước khi sử dụng.

### 5.1. RP-Initiated Logout không tự kết thúc mọi RP session

Người dùng có thể đã đăng nhập vào nhiều ứng dụng dùng chung OP. Việc RP A chuyển người dùng đến OP logout không đảm bảo RP B, RP C đã xóa phiên cục bộ. Muốn logout lan truyền, OP và các RP cần hỗ trợ cơ chế Front-Channel Logout hoặc Back-Channel Logout, hoặc một cơ chế thông báo tương đương.

Ngoài ra, OP có thể có nhiều phiên đăng nhập hoặc nhiều phương thức xác thực. Hành vi cụ thể khi logout phụ thuộc OP và cấu hình. RP nên phân biệt rõ “đăng xuất khỏi ứng dụng này”, “đăng xuất khỏi OP” và “đăng xuất mọi thiết bị/ứng dụng”.

## 6. Front-Channel Logout

Front-Channel Logout cho phép OP thông báo logout đến RP thông qua trình duyệt của người dùng, thường bằng cách tải các logout URI của RP trong iframe. RP nhận yêu cầu từ trình duyệt và kết thúc các phiên liên quan.

RP có thể đăng ký `frontchannel_logout_uri` và khai báo hỗ trợ `frontchannel_logout_session_required` theo OIDC Front-Channel Logout. Nếu cần liên kết chính xác với một OP session, RP có thể nhận `iss` và `sid` theo cấu hình và xử lý phiên tương ứng.

**Ưu điểm:** thông báo đi qua trình duyệt, phù hợp khi OP cần điều phối nhiều RP trong phiên SSO.

**Hạn chế:** trình duyệt có thể chặn third-party cookies hoặc iframe; chính sách theo dõi và quyền riêng tư có thể ảnh hưởng việc tải; thiết bị ngoại tuyến hoặc tab đã đóng không nhận được thông báo. Front-channel không nên được coi là cơ chế đảm bảo giao nhận tuyệt đối.

RP cần xử lý logout endpoint an toàn, idempotent và không yêu cầu người dùng tương tác. Không thực hiện redirect vòng lặp giữa OP và RP. Không tin tham số logout chỉ vì nó đến trong một request HTTP; phải xác định ngữ cảnh issuer/session theo quy tắc của profile và cấu hình tin cậy.

## 7. Back-Channel Logout

Back-Channel Logout cho phép OP gửi một **Logout Token** trực tiếp đến back-channel logout URI của RP qua server-to-server. Nó không phụ thuộc trình duyệt đang mở hay cookie third-party có được gửi hay không, nên phù hợp hơn cho việc thông báo đến backend khi người dùng đăng xuất khỏi OP.

RP đăng ký `backchannel_logout_uri`. OP gửi Logout Token dưới dạng JWT đã ký. RP phải xác minh token theo OIDC Back-Channel Logout, bao gồm:

- Chữ ký hợp lệ bằng khóa của issuer tin cậy.
- `iss` khớp chính xác OP đã cấu hình.
- `aud` chứa `client_id` của RP.
- `iat` hợp lệ và token nằm trong khoảng thời gian chấp nhận.
- `jti` có giá trị để phát hiện token bị phát lại; lưu dấu đã xử lý trong thời gian phù hợp.
- Claim `events` chứa sự kiện `http://schemas.openid.net/event/backchannel-logout`.
- Có `sub` hoặc `sid` để xác định chủ thể/phiên cần kết thúc.
- Không có claim `nonce` trong Logout Token.

Ví dụ payload đã được giải mã sau khi xác minh chữ ký (giá trị chỉ minh họa):

```json
{
  "iss": "https://identity.example.com",
  "aud": "employee-portal",
  "iat": 1796396400,
  "jti": "logout-event-81a2",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  },
  "sub": "user-8f31a2",
  "sid": "op-session-31ab"
}
```

RP dùng `sid` để tìm những phiên cục bộ gắn với OP session đó. Nếu chỉ có `sub`, RP xử lý các phiên thuộc chủ thể theo quy tắc OIDC và chính sách client. Nếu cả `sub` và `sid` cùng có, việc đối chiếu phải nhất quán với cả hai giá trị. Không kết thúc phiên của người dùng khác chỉ vì nhận được một Logout Token có chữ ký hợp lệ nhưng claim không khớp bản ghi.

### 7.1. Xử lý Logout Token idempotent

OP có thể retry khi RP không phản hồi hoặc xảy ra lỗi mạng. RP cần lưu `jti` đã xử lý trong một khoảng thời gian phù hợp để cùng một Logout Token không tạo tác động lặp. Việc kết thúc session phải idempotent: đánh dấu phiên đã bị thu hồi nhiều lần vẫn cho kết quả cuối giống nhau.

Endpoint back-channel nên:

- Chỉ nhận phương thức và định dạng được đặc tả.
- Xác minh chữ ký và claim trước khi thay đổi session store.
- Giới hạn kích thước request và chống request flood.
- Không ghi toàn bộ Logout Token hoặc token nhạy cảm vào log.
- Trả response theo hợp đồng đã thống nhất; xử lý retry có kiểm soát.
- Không yêu cầu cookie trình duyệt vì request là server-to-server.

### 7.2. Chọn phạm vi phiên để kết thúc

| Dữ liệu trong Logout Token | Phạm vi xử lý |
| --- | --- |
| `sid` | Kết thúc các RP session đã liên kết với OP session tương ứng. |
| `sub` | Kết thúc các RP session của chủ thể thuộc client theo quy tắc Logout và chính sách đã cấu hình. |
| Cả `sub` và `sid` | Chỉ kết thúc các phiên khớp chủ thể và session identifier tương ứng. |

Không giả định mọi OP đều phát `sid` trong ID token hoặc Logout Token. Nếu OP không hỗ trợ session identifier, RP cần xác định cách xử lý theo `sub` và ranh giới client, tránh ảnh hưởng các ứng dụng/issuer khác.

## 8. Thu hồi token và kết thúc phiên là hai việc khác nhau

Logout thường cần phối hợp nhiều thao tác. **Kết thúc RP session** làm ứng dụng hiện tại từ chối cookie/session cục bộ. **Thu hồi token** làm Authorization Server đánh dấu token hoặc grant không còn được sử dụng theo cơ chế hỗ trợ. **Kết thúc OP session** làm người dùng không còn phiên SSO tại OP. Ba hành động có thể được thực hiện cùng lúc nhưng không đồng nghĩa.

OAuth Token Revocation (RFC 7009) định nghĩa endpoint để client yêu cầu thu hồi token, thường là refresh token hoặc access token. Client cần xác thực theo phương thức đã đăng ký và gửi token qua HTTPS trong request body, không đặt token trong URL.

Ví dụ request khái niệm:

```http
POST /revoke HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN&token_type_hint=refresh_token
```

Endpoint revocation thường được công bố trong metadata theo khả năng của OP. Client phải tuân theo yêu cầu xác thực và chính sách của nhà cung cấp.

### 8.1. Access token JWT có thể vẫn còn hiệu lực

Nếu Resource Server chỉ xác minh chữ ký và claim của JWT access token mà không kiểm tra trạng thái tập trung, một token đã được phát hành có thể tiếp tục hợp lệ cho đến `exp`, dù refresh token đã bị thu hồi. Muốn thu hồi hiệu lực nhanh hơn, hệ thống có thể dùng access token ngắn hạn, introspection, denylist/session state hoặc cơ chế kiểm tra trạng thái khác phù hợp.

Vì vậy, giao diện “đăng xuất tất cả thiết bị” cần xác định rõ cam kết: kết thúc RP session, thu hồi refresh token, gửi logout đến RP khác và thời gian tối đa access token cũ còn được chấp nhận. Không nên tuyên bố mọi token mất hiệu lực tức thì nếu Resource Server không có cơ chế kiểm tra tương ứng.

## 9. Quy trình đăng xuất một thiết bị và mọi thiết bị

### 9.1. Đăng xuất thiết bị hiện tại

1. Xác thực yêu cầu và kiểm tra CSRF.
2. Kết thúc RP session hiện tại tại server-side.
3. Thu hồi refresh token family hoặc credential gắn với phiên nếu chính sách yêu cầu.
4. Xóa cookie/credential trên thiết bị hiện tại.
5. Có thể điều hướng qua OP logout nếu người dùng chọn kết thúc SSO; nếu không, giữ OP session theo trải nghiệm đã thiết kế.
6. Ghi audit event tối thiểu, không chứa token hoặc cookie.

### 9.2. Đăng xuất một thiết bị khác

1. Người dùng xác thực lại nếu thao tác có rủi ro cao.
2. RP xác nhận phiên đích thuộc cùng tài khoản và cùng client.
3. Đánh dấu phiên đích là `REVOKED` trong session store.
4. Thu hồi refresh token family/credential liên quan nếu được hỗ trợ.
5. Các request tiếp theo từ phiên đó bị từ chối; access token đã phát hành có thể cần cơ chế trạng thái hoặc chờ hết hạn.
6. Thông báo cho người dùng rằng thiết bị đã bị đăng xuất và có thể cần mở lại ứng dụng.

### 9.3. Đăng xuất mọi thiết bị

1. Xác thực lại người dùng bằng phương thức đủ mạnh.
2. Tìm tất cả RP session đang hoạt động của chủ thể trong phạm vi ứng dụng.
3. Đánh dấu các phiên là `REVOKED`, hủy refresh token family và credential gắn với từng phiên theo khả năng.
4. Nếu cần logout SSO, gọi OP logout và dựa vào Front-Channel/Back-Channel Logout để thông báo các RP khác.
5. Thu hồi grant/token liên quan theo chính sách và khả năng của OP.
6. Thông báo kết quả và nêu rõ nếu một số thiết bị ngoại tuyến hoặc access token cũ có thể còn hiệu lực đến khi hết hạn.
7. Ghi audit event với actor, phạm vi, thời điểm và kết quả, không ghi credential.

```mermaid
flowchart TD
    A[Người dùng chọn quản lý phiên] --> B{Phạm vi logout?}
    B --> C[Thiết bị hiện tại]
    B --> D[Một thiết bị khác]
    B --> E[Tất cả thiết bị]
    C --> F[Thu hồi RP session hiện tại]
    D --> G[Xác thực lại và chọn session đích]
    G --> H[Thu hồi session và refresh token family đích]
    E --> I[Xác thực lại mạnh]
    I --> J[Thu hồi tất cả RP session và refresh token family]
    J --> K{Cần kết thúc OP SSO?}
    K -- Có --> L[RP-Initiated Logout tại OP]
    L --> M[OP gửi Front/Back-Channel Logout đến RP khác]
    K -- Không --> N[Giữ OP session theo chính sách]
    F --> O[Hiển thị kết quả]
    H --> O
    M --> O
    N --> O
```

## 10. Quản lý phiên trên native app và SPA

### 10.1. Native app

Native app thường dùng Authorization Code Flow với PKCE và external user-agent. Sau khi đăng nhập, ứng dụng có thể giữ token trong secure storage của hệ điều hành và có session state cục bộ. Khi logout:

- Xóa token và credential khỏi secure storage.
- Thu hồi refresh token nếu OP hỗ trợ và chính sách yêu cầu.
- Xóa dữ liệu phiên cục bộ, cache nhạy cảm và khóa mã hóa phiên nếu có.
- Có thể mở OP `end_session_endpoint` để kết thúc SSO, theo hành vi sản phẩm.
- Xử lý callback logout và deep link an toàn; không đưa token vào URI hoặc log.

Xóa dữ liệu cục bộ không tự thu hồi token đã sao chép ra ngoài thiết bị. Vì vậy, cần bảo vệ secure storage, giới hạn thời hạn token, rotation và cơ chế phát hiện reuse.

### 10.2. SPA và BFF

SPA thuần có thể lưu token trong bộ nhớ hoặc một cơ chế lưu trữ khác; mỗi lựa chọn có rủi ro XSS và persistence khác nhau. Logout cần xóa trạng thái ứng dụng, credential phía client theo thiết kế và gọi revocation/logout endpoint khi phù hợp.

Với BFF, browser thường giữ cookie session opaque còn backend giữ token. Logout cần kết thúc session ở backend, xóa cookie trình duyệt và xử lý refresh token/revocation. Cần chống CSRF cho các endpoint thay đổi trạng thái và không dựa vào việc xóa cookie để thay thế xóa session server-side.

## 11. Thời hạn, refresh token và giới hạn phiên

Refresh token có thể kéo dài khả năng truy cập qua nhiều lần cấp access token. Với phiên nhiều thiết bị, nên gắn refresh token family hoặc token handle với một RP session cụ thể để có thể thu hồi riêng thiết bị.

Các biện pháp thường dùng:

- Cấp refresh token chỉ khi client và tính năng cần truy cập dài hạn.
- Áp dụng rotation, phát hiện reuse và thu hồi token family theo chính sách OP.
- Giới hạn idle và absolute lifetime; refresh không được tự kéo dài phiên vô hạn.
- Tách token theo client, thiết bị hoặc phiên khi OP hỗ trợ.
- Dùng sender-constrained token như DPoP hoặc mTLS khi phù hợp với loại client và hạ tầng.
- Không lưu refresh token trong log, analytics, URL hoặc nơi đồng bộ không được bảo vệ.
- Thu hồi credential khi người dùng logout, mất thiết bị hoặc có dấu hiệu xâm nhập.

Không phải mọi OP đều cung cấp một refresh token riêng cho từng thiết bị hoặc khả năng revoke theo family. Cần xác minh semantics cụ thể của OP; nếu không có, RP vẫn phải kết thúc RP session cục bộ và dùng thời hạn access token/kiểm tra trạng thái để giới hạn rủi ro.

## 12. Phản ứng khi thiết bị bị mất hoặc nghi bị xâm nhập

Khi người dùng báo mất điện thoại hoặc phát hiện hoạt động lạ, quy trình nên cho phép kết thúc phiên đích mà không cần truy cập thiết bị đó:

1. Người dùng đăng nhập trên thiết bị tin cậy hoặc hoàn tất quy trình khôi phục tài khoản.
2. Mở trang quản lý phiên và nhận diện thiết bị nghi ngờ bằng thời điểm hoạt động, loại ứng dụng và vị trí gần đúng nếu có.
3. Thu hồi phiên thiết bị đó và refresh token family/credential liên quan.
4. Nếu nghi ngờ tài khoản bị chiếm, kết thúc mọi phiên, thu hồi grant/token phù hợp và yêu cầu đổi thông tin xác thực hoặc step-up.
5. Kiểm tra audit log và hoạt động API trong khoảng thời gian có thể bị ảnh hưởng.
6. Thông báo kết quả và hướng dẫn đăng nhập lại trên thiết bị hợp lệ.

Nếu OP có cơ chế quản trị phiên tập trung, RP có thể phối hợp với OP để kết thúc OP session. Nếu không, RP không nên giả định rằng logout tại một ứng dụng đã kết thúc phiên SSO trên tất cả dịch vụ.

## 13. Audit và quyền riêng tư trong trang quản lý thiết bị

Thông tin phiên giúp người dùng phát hiện đăng nhập lạ, nhưng cũng có thể tiết lộ vị trí và thói quen sử dụng. Chỉ thu thập dữ liệu đủ để nhận biết phiên:

- Thời gian đăng nhập và hoạt động gần nhất.
- Loại thiết bị/trình duyệt ở mức tổng quát.
- Địa chỉ IP hoặc vị trí gần đúng nếu có mục đích bảo mật rõ ràng và chính sách minh bạch.
- Trạng thái phiên và ứng dụng/client đang sử dụng.
- Thời điểm và lý do kết thúc phiên.

Không hiển thị token, session cookie, refresh token, mã bí mật hoặc dữ liệu định danh nội bộ nhạy cảm. Audit log cần giới hạn quyền truy cập, có thời hạn lưu và tránh ghi raw request chứa credential.

Sự kiện có thể ghi gồm `session_created`, `session_revoked`, `logout_requested`, `backchannel_logout_received`, `refresh_token_revoked` và `session_expired`. Ghi mã tương quan và kết quả, không ghi giá trị bí mật.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng một session cho mọi thiết bị | Logout một thiết bị có thể làm mất phiên các thiết bị khác hoặc ghi đè trạng thái. | Tạo RP session riêng cho từng lần đăng nhập. |
| Coi `sub` là session ID | Không thể xác định chính xác phiên cần kết thúc. | Dùng session ID nội bộ; liên kết với `(iss, sub)` và `sid` nếu có. |
| Chỉ xóa cookie ở browser | Session server-side hoặc refresh token vẫn có thể còn hiệu lực. | Vô hiệu hóa session store và xử lý token/credential liên quan. |
| Chỉ revoke refresh token rồi tuyên bố logout tức thì | JWT access token đã cấp có thể còn hợp lệ đến `exp`. | Dùng token ngắn hạn, introspection hoặc kiểm tra session state khi cần thu hồi nhanh. |
| Kết thúc RP session nhưng không xử lý OP session | Người dùng có thể SSO trở lại ngay. | Giải thích phạm vi logout và dùng RP-Initiated Logout khi cần. |
| Kết thúc OP session nhưng không thông báo RP khác | Phiên cục bộ ở ứng dụng khác vẫn còn. | Hỗ trợ Front-Channel hoặc Back-Channel Logout. |
| Phụ thuộc hoàn toàn vào Front-Channel Logout | Iframe/cookie có thể bị chặn hoặc thiết bị không hoạt động. | Dùng Back-Channel Logout khi cần thông báo server-to-server đáng tin cậy hơn. |
| Chấp nhận Logout Token mà không xác minh | Kẻ tấn công có thể giả mạo logout để kết thúc phiên người dùng. | Xác minh chữ ký, `iss`, `aud`, `iat`, `jti`, `events`, `sub`/`sid`. |
| Xử lý logout token nhiều lần không idempotent | Retry có thể gây lỗi hoặc side effect lặp. | Lưu `jti` đã xử lý và kết thúc phiên theo thao tác idempotent. |
| Không có absolute timeout | Phiên có thể tồn tại vô hạn nhờ hoạt động nền/refresh. | Kết hợp idle timeout và absolute timeout. |
| Không xoay session ID sau login | Có nguy cơ session fixation. | Tạo session identifier mới sau xác thực và nâng quyền. |
| Lưu token trong log hoặc trang quản lý thiết bị | Credential có thể bị lộ cho người không có nhu cầu truy cập. | Redact token/cookie và giới hạn dữ liệu audit. |

## 15. Checklist triển khai

**Mô hình phiên**

- [ ] Phân biệt OP session, RP session, access token và refresh token.
- [ ] Tạo session ID riêng cho từng thiết bị/lần đăng nhập.
- [ ] Liên kết session với `(iss, sub)` và `sid` nếu OP cung cấp.
- [ ] Lưu trạng thái, thời điểm tạo, hoạt động gần nhất, idle expiry và absolute expiry.
- [ ] Xoay session identifier sau đăng nhập và nâng quyền.

**Cookie và vòng đời**

- [ ] Cookie có `Secure`, `HttpOnly`, `SameSite` và scope host/path phù hợp.
- [ ] Logout vô hiệu hóa server-side session và xóa cookie.
- [ ] Có idle timeout và absolute timeout.
- [ ] Refresh không kéo dài phiên vô hạn.
- [ ] Có quy trình kết thúc phiên khi mất thiết bị hoặc nghi bị xâm nhập.

**Logout và revocation**

- [ ] Phân biệt logout cục bộ, RP-Initiated Logout và logout lan truyền đến RP khác.
- [ ] `end_session_endpoint` lấy từ metadata issuer tin cậy; redirect URI sau logout được đăng ký.
- [ ] Có CSRF protection cho thao tác logout được khởi tạo từ browser.
- [ ] Nếu dùng Front-Channel Logout, tính đến giới hạn iframe và third-party cookie.
- [ ] Nếu dùng Back-Channel Logout, xác minh Logout Token đầy đủ và xử lý idempotent.
- [ ] Thu hồi refresh token/credential gắn với phiên theo khả năng của OP.
- [ ] Có cơ chế xử lý access token còn hiệu lực sau khi refresh token bị thu hồi.

**Người dùng và vận hành**

- [ ] Người dùng xem và kết thúc một phiên hoặc tất cả phiên theo chính sách.
- [ ] Thông tin thiết bị hiển thị vừa đủ, không khẳng định IP/fingerprint là bằng chứng chắc chắn.
- [ ] Audit log không chứa token, cookie hoặc bí mật.
- [ ] Có kiểm thử logout trên nhiều trình duyệt, thiết bị, RP và trạng thái ngoại tuyến.
- [ ] Giao diện nêu rõ phạm vi và thời gian hiệu lực của thao tác logout.

Quản lý nhiều thiết bị an toàn bắt đầu từ việc tạo một RP session độc lập cho mỗi lần đăng nhập và liên kết nó với đúng chủ thể, issuer và OP session nếu có. Khi logout, hãy xác định người dùng muốn kết thúc một phiên cục bộ, phiên SSO tại OP hay mọi phiên trên các thiết bị; sau đó phối hợp session store, refresh token, token revocation và cơ chế Front-Channel/Back-Channel Logout theo đúng khả năng của hệ thống.
