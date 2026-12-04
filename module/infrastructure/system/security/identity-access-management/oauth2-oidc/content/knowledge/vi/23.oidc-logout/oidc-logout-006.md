# Sid, sub và ánh xạ phiên cần hủy theo profile

## Mục tiêu bài học

Sau bài học, người học có thể phân biệt `sub` định danh chủ thể với `sid` định danh phiên OpenID Provider; thiết kế ánh xạ từ `(iss, sub, sid)` sang các phiên cục bộ của Relying Party (RP); xác định đúng phạm vi phiên cần hủy khi nhận Logout Token; và triển khai xử lý logout có xác minh, chống phát lại, an toàn khi có nhiều phiên hoặc request đồng thời.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## Vì sao cần ánh xạ phiên?

Một người dùng có thể đăng nhập vào cùng ứng dụng từ nhiều trình duyệt, thiết bị hoặc profile trình duyệt. Mỗi lần đăng nhập có thể tạo một phiên cục bộ riêng tại RP. Trong khi đó, OpenID Provider (OP) quản lý phiên đăng nhập SSO của riêng mình.

Khi OP gửi thông báo logout, RP cần biết phiên cục bộ nào tương ứng với chủ thể hoặc phiên OP được thông báo. Nếu RP chỉ lưu một trường `user_id` trong session mà không lưu liên kết với issuer và OP session, RP có thể:

- Hủy nhầm phiên của một tài khoản khác có cùng giá trị `sub` tại issuer khác.
- Chỉ hủy một phiên trong khi OP yêu cầu hủy tất cả phiên của chủ thể.
- Hủy quá rộng, ví dụ đăng xuất mọi người dùng trong ứng dụng khi chỉ một OP session bị kết thúc.
- Không tìm thấy phiên cục bộ do đã mất thông tin liên kết giữa ID token và session store.

OIDC cung cấp hai claim quan trọng để định danh trong quá trình này: `sub` và `sid`. Chúng có ý nghĩa khác nhau và phải được lưu, đối chiếu trong đúng phạm vi issuer/client.

## `sub` định danh chủ thể, không định danh một lần đăng nhập

`sub` (subject) là định danh của End-User tại issuer phát hành token. Trong OIDC, giá trị này là chuỗi phân biệt chữ hoa/chữ thường, duy nhất trong phạm vi issuer và không được issuer tái cấp cho một người dùng khác. Tuy nhiên, với pairwise subject identifier, cùng một người có thể nhận `sub` khác nhau ở các sector/client khác nhau. Vì vậy, RP chỉ nên dùng `sub` trong phạm vi issuer và client/sector đã đăng ký, không coi nó là định danh toàn cục để nối tài khoản giữa mọi ứng dụng.

Không nên dùng riêng `sub` làm khóa toàn cục. Hai issuer khác nhau có thể phát hành cùng chuỗi `sub` cho hai người khác nhau. Khóa danh tính bên ngoài nên là cặp:

```text
(iss, sub)
```

Trong đó:

- `iss` xác định OP/issuer đã phát hành ID token hoặc Logout Token.
- `sub` xác định chủ thể bên trong phạm vi issuer đó.

`sub` không phải email, username hoặc tên hiển thị. Không suy ra danh tính từ email giống nhau khi `sub` khác nhau; email có thể thay đổi hoặc được tái sử dụng.

Một chủ thể `(iss, sub)` có thể có nhiều phiên đăng nhập đồng thời. Ví dụ người dùng mở cổng nhân viên trên laptop và điện thoại, hoặc đăng nhập hai profile trình duyệt. Vì vậy, `sub` thích hợp để tìm tất cả phiên của một chủ thể trong phạm vi RP, nhưng không đủ để chỉ ra duy nhất một lần đăng nhập.

## `sid` định danh phiên OP

`sid` (session identifier) là định danh phiên liên quan đến OP trong ngữ cảnh RP. Khi OP hỗ trợ session identification/logout, claim `sid` có thể xuất hiện trong ID token và được dùng lại trong Logout Token để RP nhận biết phiên OP cần kết thúc.

`sid` có các đặc điểm cần nhớ:

- Là giá trị opaque: RP không được phân tích cấu trúc hoặc suy ra thông tin người dùng từ nội dung của nó.
- Không phải session ID cục bộ do RP tự sinh.
- Không thay thế `sub`; `sid` nhận diện phiên, còn `sub` nhận diện chủ thể.
- Phải được đối chiếu trong phạm vi issuer và client tương ứng; không dùng một `sid` nhận từ issuer này để tìm phiên ở issuer khác.
- Một chủ thể có thể có nhiều `sid` theo các phiên OP khác nhau.

Ví dụ minh họa:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-82a1",
  "sid": "op-session-7f39",
  "aud": "employee-portal"
}
```

ID token trên cho biết chủ thể `user-82a1` tại issuer `https://identity.example.com` đang được xác thực trong phiên OP được nhận diện bằng `op-session-7f39`, với token dành cho client `employee-portal`. Các giá trị chỉ là ví dụ; ứng dụng không được tự tạo hoặc sửa claim này.

## Phân biệt `sub`, `sid` và local session ID

| Giá trị | Do ai tạo/quản lý? | Định danh điều gì? | Phạm vi sử dụng |
|---|---|---|---|
| `sub` | OP | Chủ thể người dùng tại issuer. | Kết hợp với `iss`; có thể tìm mọi phiên của chủ thể tại RP. |
| `sid` | OP | Phiên OP liên quan đến RP. | Kết hợp với issuer và client/RP; tìm phiên cục bộ gắn với phiên OP đó. |
| Local session ID | RP | Phiên ứng dụng do RP quản lý. | Chỉ dùng trong session store/cookie của RP. |
| Internal user ID | Hệ thống ứng dụng/IAM | Tài khoản nội bộ sau khi ánh xạ danh tính ngoài. | Phạm vi dữ liệu nội bộ của tổ chức/tenant. |

Không đặt `sid` trực tiếp làm cookie session ID. Không trả `sub` hoặc `sid` cho trình duyệt như credential đăng nhập. RP nên giữ các claim này trong session store phía server và chỉ gửi cho browser một local session ID ngẫu nhiên, khó đoán, có thể thu hồi.

## Ánh xạ danh tính và phiên tại RP

Khi xác minh ID token thành công, RP nên lưu các giá trị cần thiết để quản lý phiên và xử lý logout về sau. Một bản ghi phiên có thể có cấu trúc logic như sau:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `local_session_id_hash` | Hash của local session ID | Tra cứu phiên mà không lưu raw session ID trong chỉ mục. |
| `issuer` | `https://identity.example.com` | Phân biệt namespace của OP. |
| `client_id` | `employee-portal` | Phân biệt RP/client nhận thông báo logout. |
| `subject` | `user-82a1` | Ánh xạ chủ thể `(iss, sub)` sang tài khoản nội bộ. |
| `op_sid` | `op-session-7f39` | Liên kết local session với phiên OP. Có thể vắng mặt nếu OP không cung cấp `sid`. |
| `internal_user_id` | `account-1042` | Tham chiếu tài khoản nội bộ đã liên kết. |
| `status` | `ACTIVE` | Trạng thái phiên cục bộ. |
| `created_at`, `last_seen_at`, `expires_at` | Timestamp | Quản lý vòng đời local session. |

Đây là mô hình dữ liệu minh họa, không phải schema bắt buộc của OIDC. Ứng dụng có thể tách bảng danh tính và bảng phiên, miễn là có thể tìm phiên theo các khóa OIDC cần thiết một cách chính xác.

Các chỉ mục tra cứu nên hỗ trợ ít nhất:

```text
issuer + client_id + op_sid
issuer + client_id + subject
```

Nếu một hệ thống phục vụ nhiều tenant hoặc nhiều client, cần bổ sung phạm vi tenant/client theo mô hình triển khai. Không tìm phiên chỉ bằng `sid` hoặc `sub` không kèm issuer.

## Lưu `sid` từ ID token như thế nào?

`sid` có thể xuất hiện trong ID token nếu OP hỗ trợ cơ chế session/logout liên quan. RP chỉ lưu `sid` sau khi xác minh ID token đầy đủ:

1. Xác minh chữ ký bằng khóa phù hợp của issuer tin cậy.
2. Kiểm tra `iss`, `aud`, thời hạn và các điều kiện OIDC bắt buộc.
3. Kiểm tra `nonce` nếu giao dịch đăng nhập có gửi nonce.
4. Lấy `sub` và `sid` nguyên vẹn từ payload đã xác minh.
5. Liên kết `(iss, sub)` với tài khoản nội bộ theo quy trình account linking.
6. Lưu `sid` cùng local session record nếu claim có mặt.
7. Tạo local session ID riêng và lưu session store trước khi gửi cookie cho trình duyệt.

Nếu ID token không có `sid`, RP vẫn có thể tạo phiên cục bộ và ánh xạ bằng `(iss, sub)`. Khi đó, RP có thể xử lý logout theo `sub` nếu OP gửi Logout Token chứa claim này; không tự tạo một `sid` giả.

Không lấy `sid` từ query string, request header do client tự đặt hoặc UserInfo response rồi dùng để hủy phiên. `sid` cần đến từ ID token đã xác minh hoặc Logout Token đã xác minh theo giao thức tương ứng.

## Logout Token và các claim dùng để tìm phiên

Trong Back-Channel Logout, OP gửi Logout Token đến back-channel logout URI đã đăng ký của RP. Logout Token là JWT chứa thông tin về sự kiện logout và chủ thể/phiên liên quan.

Các claim quan trọng theo OIDC Back-Channel Logout:

| Claim | Yêu cầu/vai trò |
|---|---|
| `iss` | Bắt buộc; xác định issuer phát hành Logout Token. |
| `aud` | Bắt buộc; phải bao gồm client ID của RP nhận thông báo. |
| `iat` | Bắt buộc; thời điểm token được phát hành. |
| `jti` | Bắt buộc; định danh duy nhất của Logout Token, hỗ trợ chống phát lại. |
| `events` | Bắt buộc; phải chứa sự kiện `http://schemas.openid.net/event/backchannel-logout` với giá trị là JSON object rỗng `{}`. |
| `sid` | Tùy chọn; xác định phiên OP cần logout. |
| `sub` | Tùy chọn; xác định chủ thể cần logout. |
| `nonce` | Không được xuất hiện trong Logout Token. |

Logout Token phải chứa ít nhất một trong hai claim `sid` hoặc `sub`. Giá trị của event `http://schemas.openid.net/event/backchannel-logout` trong `events` phải là JSON object rỗng `{}`. Header JWT phải có `typ` với giá trị `logout+jwt`; chữ ký phải được xác minh theo cấu hình issuer/client, không chấp nhận thuật toán không an toàn hoặc token không chữ ký.

Ví dụ payload minh họa:

```json
{
  "iss": "https://identity.example.com",
  "aud": "employee-portal",
  "iat": 1796400000,
  "jti": "logout-event-9c12",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  },
  "sub": "user-82a1",
  "sid": "op-session-7f39"
}
```

Đây là payload ví dụ, không phải token dùng thật. RP không được chọn phiên cần hủy trước khi xác minh chữ ký và các claim bảo mật của Logout Token.

## Quy tắc ánh xạ `sid` và `sub` khi nhận logout

Sau khi xác minh Logout Token, RP dùng issuer/client đã kiểm tra để giới hạn tìm kiếm.

- Nếu Logout Token có `sid`, RP phải hủy local session gắn với `sid` đó trong phạm vi issuer và client tương ứng.
- Nếu Logout Token có `sub`, RP phải hủy các local session của chủ thể `(iss, sub)` trong phạm vi RP/client đó.
- Nếu token có cả `sid` và `sub`, phải áp dụng ngữ nghĩa của cả hai claim theo Back-Channel Logout: session được chỉ ra bởi `sid` và các session của chủ thể được chỉ ra bởi `sub` đều thuộc phạm vi logout.
- Nếu chỉ có `sid`, không suy rộng thành logout mọi tài khoản hoặc mọi phiên của người dùng không được định danh.
- Nếu chỉ có `sub`, không chỉ hủy một local session ngẫu nhiên; cần tìm toàn bộ phiên thuộc chủ thể tại RP.

Việc hủy phải có phạm vi issuer/client rõ ràng. Ví dụ `sub=user-82a1` tại `https://identity.example.com` không được dùng để hủy phiên của `user-82a1` tại một issuer khác.

Pseudocode minh họa:

```text
function handleVerifiedLogoutToken(token):
    issuer = token.iss
    client = currentRegisteredClient
    sessionsToEnd = emptySet()

    if token.sid exists:
        sessionsToEnd += findActiveSessions(
            issuer = issuer,
            clientId = client,
            opSid = token.sid
        )

    if token.sub exists:
        sessionsToEnd += findActiveSessions(
            issuer = issuer,
            clientId = client,
            subject = token.sub
        )

    atomically:
        invalidateAll(sessionsToEnd)
        markJtiAsProcessed(issuer, client, token.jti)
```

Đây là logic minh họa. Trong triển khai, phải xác minh Logout Token trước khi gọi hàm xử lý; việc lưu `jti` chống replay và vô hiệu hóa session cần có tính nguyên tử hoặc cơ chế nhất quán tương đương.

## Xác minh Logout Token trước khi tìm phiên

Back-channel logout là request server-to-server. RP không được tin request chỉ vì nó đến từ một địa chỉ IP quen thuộc hoặc có tham số `sid`/`sub`. Logout Token phải được xác minh theo OIDC Back-Channel Logout.

Các bước kiểm tra quan trọng:

1. Nhận POST tại đúng `backchannel_logout_uri` đã đăng ký; đọc tham số `logout_token` theo định dạng endpoint quy định.
2. Xác minh JWT signature bằng khóa của issuer tin cậy, lấy từ JWKS đã cấu hình/Discovery và xử lý key rotation an toàn.
3. Kiểm tra `typ=logout+jwt` trong JWT header.
4. Kiểm tra `iss` khớp chính xác issuer đã cấu hình.
5. Kiểm tra `aud` bao gồm client ID của RP.
6. Kiểm tra `iat` hợp lệ và không quá cũ theo cửa sổ chấp nhận của RP.
7. Kiểm tra `jti` chưa từng được xử lý trong thời gian chống replay.
8. Kiểm tra `events` có event URI back-channel logout với cấu trúc hợp lệ.
9. Xác nhận Logout Token không có `nonce`.
10. Xác nhận có ít nhất `sid` hoặc `sub`.
11. Chỉ sau khi mọi kiểm tra thành công mới tìm và hủy các phiên tương ứng.

Không chỉ decode JWT rồi tin payload. Không chấp nhận `alg=none`, không lấy `jku`/`x5u` tùy ý từ token để tải khóa, và không dùng JWKS của issuer khác. Nếu token sai chữ ký, sai issuer/audience, thiếu event hoặc đã phát lại, từ chối xử lý logout và ghi nhận sự kiện an toàn.

## Chống phát lại bằng `jti`

Kẻ tấn công có thể phát lại một Logout Token hợp lệ nếu lấy được request hoặc token. Nếu RP xử lý lặp lại không kiểm soát, các phiên mới được tạo sau lần logout đầu tiên có thể bị hủy ngoài ý muốn khi token cũ được gửi lại.

`jti` là định danh duy nhất của Logout Token. RP nên lưu khóa chống replay theo `(iss, client_id, jti)` trong một khoảng thời gian phù hợp với thời hạn chấp nhận `iat` và chính sách vận hành.

Quy trình:

- Xác minh chữ ký và claim trước.
- Dùng thao tác atomic insert-if-absent để ghi nhận `jti`.
- Nếu `jti` đã tồn tại, coi request là replay/duplicate và không chạy lại tác động logout.
- Nếu `jti` mới, xử lý hủy phiên và ghi nhận hoàn tất.
- Giữ bản ghi replay đủ lâu để token cũ không thể được chấp nhận lại trong cửa sổ hợp lệ.

Logout nên idempotent: gửi lại một sự kiện logout đã xử lý không được làm hệ thống hỏng hoặc tạo phiên mới. Có thể trả phản hồi thành công cho duplicate hợp lệ theo chính sách endpoint, nhưng tuyệt đối không thực hiện lại tác động không mong muốn.

## Ánh xạ nhiều local session cho cùng một `sid` hoặc `sub`

Tùy kiến trúc, một OP session có thể liên quan đến một hoặc nhiều local session của RP. Ví dụ ứng dụng có nhiều cookie/session riêng cho các subdomain hoặc có nhiều phiên cục bộ được tạo từ cùng một lần xác thực. Ngược lại, một subject có thể có nhiều OP session và nhiều local session.

Do đó, thiết kế lưu trữ nên hỗ trợ quan hệ một-nhiều:

```text
Issuer + Client + sid  --->  local session A
                          -> local session B

Issuer + Client + sub  --->  local session A
                          -> local session B
                          -> local session C
```

Khi logout theo `sid`, hủy tất cả local session record được ánh xạ đến `sid` đó. Khi logout theo `sub`, hủy tất cả phiên của subject trong phạm vi RP. Không giả định một subject chỉ có một phiên hoặc một `sid` chỉ có đúng một local session.

## Xử lý request logout đồng thời

Hai Logout Token có thể đến gần như đồng thời: một token nhắm vào `sid`, token khác nhắm vào `sub`. Cùng một session record có thể xuất hiện trong cả hai tập kết quả. Hủy phiên cần an toàn khi chạy lặp:

- Chuyển trạng thái `ACTIVE` sang `REVOKED/LOGGED_OUT` theo thao tác nguyên tử.
- Thu hồi local session ID hoặc đánh dấu không còn hiệu lực tại session store.
- Xóa cookie khi có tương tác browser tương ứng; back-channel không thể trực tiếp xóa cookie trong trình duyệt người dùng.
- Không xóa hoặc hủy nhầm tài khoản nội bộ; chỉ kết thúc các session record được ánh xạ.
- Ghi audit event với issuer/client/session reference và thời điểm, không ghi token thô.

Nếu request logout đến trong lúc login callback đang tạo phiên mới, cần kiểm soát thứ tự sự kiện. Ví dụ, lưu `sid` và `sub` đã xác minh vào session record trước khi đánh dấu phiên hoạt động; khi nhận logout, kiểm tra sự kiện có áp dụng cho phiên vừa tạo hay không. Có thể dùng version, transaction hoặc trạng thái tombstone ngắn hạn để tránh callback đến trễ tạo lại phiên đã bị logout.

## Back-Channel Logout và Front-Channel Logout

Hai cơ chế có đường truyền và đặc điểm khác nhau:

| Tiêu chí | Back-Channel Logout | Front-Channel Logout |
|---|---|---|
| Đường truyền | OP gọi trực tiếp endpoint server-side của RP. | OP điều hướng/nhúng trang logout của RP trong user agent, thường qua iframe. |
| Bằng chứng | Logout Token JWT được ký, RP xác minh trước khi hủy phiên. | Thông tin được chuyển qua browser theo cơ chế front-channel đã đăng ký; RP phải kiểm tra issuer/session theo đặc tả. |
| Phụ thuộc browser | Ít phụ thuộc cookie third-party và trạng thái browser. | Có thể bị ảnh hưởng bởi chính sách chặn third-party cookie, iframe hoặc tracking protection. |
| Khả năng tin cậy | Có thể xác minh token server-to-server và chống replay bằng `jti`. | Khó bảo đảm delivery khi browser chặn hoặc đóng iframe; không coi query parameter là Logout Token đã ký. |
| Vai trò `sid`/`sub` | Ánh xạ từ claim trong Logout Token đã xác minh. | Có thể nhận thông tin issuer/session theo front-channel protocol và ánh xạ đến local session. |

Nếu OP hỗ trợ cả hai, Back-Channel Logout thường phù hợp để thông báo kết thúc phiên từ server đến server đáng tin cậy hơn. Dù dùng cơ chế nào, RP vẫn cần ánh xạ issuer và session chính xác, xử lý idempotent và không hủy rộng hơn phạm vi được thông báo.

## Ví dụ: người dùng đăng xuất một thiết bị

Một nhân viên đăng nhập vào cổng nội bộ trên laptop và điện thoại. Cả hai phiên đều có cùng `(iss, sub)` nhưng mỗi phiên OP có `sid` riêng:

```text
Issuer: https://identity.example.com
Subject: user-82a1

Laptop:
  sid = op-session-laptop
  local session = rp-session-A

Điện thoại:
  sid = op-session-mobile
  local session = rp-session-B
```

Người dùng đăng xuất khỏi laptop tại OP. OP gửi Logout Token có `sid=op-session-laptop` và có thể kèm `sub=user-82a1`. RP xác minh token, rồi:

- Tìm và hủy local session gắn với `op-session-laptop`.
- Nếu token chỉ có `sid`, phiên điện thoại vẫn hoạt động vì nó có sid khác.
- Nếu token có cả `sub`, áp dụng yêu cầu logout theo `sub` của giao thức, nghĩa là các phiên của subject tại RP cũng nằm trong phạm vi xử lý.

Ví dụ này cho thấy RP phải đọc đúng tập claim có mặt và áp dụng đúng ngữ nghĩa của chúng. Không tự giả định rằng mọi logout đều chỉ ảnh hưởng một thiết bị hoặc luôn ảnh hưởng tất cả thiết bị.

## Ví dụ: quản trị viên thu hồi mọi phiên của một người dùng

Một tài khoản bị xâm phạm và OP kết thúc mọi phiên liên quan. Logout Token có `sub=user-82a1` nhưng không có `sid`. RP xác minh token rồi tìm mọi local session có issuer tương ứng, client hiện tại và subject `user-82a1`; tất cả phiên phù hợp được hủy.

RP không dùng email hoặc username để tìm phiên, vì các giá trị đó có thể thay đổi hoặc trùng lặp. Cũng không hủy phiên của subject cùng chuỗi nhưng thuộc issuer khác.

## Những lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Dùng riêng `sub` làm khóa toàn cục | Hai issuer có thể phát hành cùng subject string. | Dùng `(iss, sub)`. |
| Coi `sid` là local session ID | Nhầm phiên OP với phiên do RP quản lý. | Lưu `sid` như khóa ánh xạ và tạo local session ID riêng. |
| Tìm session chỉ bằng `sid` | Có thể trùng giữa issuer/client hoặc phạm vi triển khai. | Giới hạn bằng issuer và client/RP. |
| Không lưu `sid` từ ID token đã xác minh | RP không thể xác định chính xác phiên OP cần hủy. | Lưu `sid` cùng local session record khi claim có mặt. |
| Chỉ lưu một local session cho mỗi subject | Các thiết bị hoặc browser profile khác không được xử lý đúng. | Thiết kế quan hệ một-nhiều và chỉ mục tra cứu. |
| Xử lý `sub` như `sid` | Logout một subject có thể bị hiểu nhầm là logout một phiên hoặc ngược lại. | Áp dụng đúng ngữ nghĩa từng claim. |
| Hủy phiên trước khi xác minh Logout Token | Kẻ tấn công có thể gửi request giả để ép người dùng logout. | Xác minh chữ ký, issuer, audience, event và replay trước khi tra cứu. |
| Bỏ qua `jti` | Logout Token hợp lệ có thể bị phát lại. | Lưu replay key và xử lý idempotent. |
| Không kiểm tra `aud` | Logout Token dành cho RP khác có thể hủy phiên sai client. | Bắt buộc audience chứa client ID hiện tại. |
| Chấp nhận Logout Token có `nonce` | Token không tuân thủ profile back-channel logout. | Từ chối token có nonce. |
| Chỉ dùng email để tìm tài khoản | Đổi email hoặc email trùng có thể hủy nhầm phiên. | Dùng issuer/subject đã xác minh. |
| Không xử lý race giữa login và logout | Callback login đến trễ có thể tạo lại phiên vừa bị kết thúc. | Dùng transaction/version/tombstone và kiểm soát trạng thái. |

## Checklist triển khai ánh xạ phiên

- RP có lưu issuer và `sub` từ ID token đã xác minh không?
- Nếu ID token có `sid`, RP có lưu nó gắn với local session record không?
- Khóa tra cứu có bao gồm issuer và client/RP không?
- Một subject có thể có nhiều local session record không?
- Logout Token có được xác minh chữ ký, `typ`, `iss`, `aud`, `iat`, `jti` và `events` không?
- RP có từ chối Logout Token chứa `nonce` hoặc không có cả `sid` lẫn `sub` không?
- Có cơ chế chống replay cho `jti` không?
- Logout theo `sid` có hủy phiên OP tương ứng không?
- Logout theo `sub` có hủy tất cả phiên của subject trong phạm vi RP không?
- Nếu cả `sid` và `sub` xuất hiện, RP có áp dụng ngữ nghĩa của cả hai không?
- Session invalidation có nguyên tử, idempotent và an toàn với request đồng thời không?
- Có xử lý callback login đến trễ sau sự kiện logout không?
- Log/audit có tránh lưu raw Logout Token, access token, cookie hoặc session ID không?
- Có phân biệt Back-Channel và Front-Channel Logout về độ tin cậy và khả năng delivery không?

## Tự kiểm tra

1. `sub` và `sid` khác nhau như thế nào trong OIDC?
2. Vì sao phải dùng `(iss, sub)` thay vì chỉ dùng `sub` để liên kết tài khoản?
3. `sid` có phải local session ID của RP không? Vì sao?
4. Nếu Logout Token chỉ có `sid`, RP cần hủy phạm vi phiên nào?
5. Nếu Logout Token chỉ có `sub`, RP cần hủy phạm vi phiên nào?
6. Khi cả `sid` và `sub` có mặt, vì sao cần áp dụng ngữ nghĩa của cả hai claim?
7. Những claim nào bắt buộc trong Logout Token và vì sao `jti` quan trọng?
8. Vì sao Logout Token không được chứa `nonce`?
9. Làm thế nào để chống phát lại Logout Token và xử lý duplicate idempotent?
10. Back-Channel Logout khác Front-Channel Logout như thế nào khi ánh xạ phiên?
11. Vì sao RP cần xử lý race condition giữa login callback và logout notification?

`sub` nhận diện chủ thể tại issuer, `sid` nhận diện phiên OP, còn local session ID nhận diện phiên ứng dụng do RP quản lý. Hãy lưu liên kết giữa chúng ngay sau khi xác minh ID token, giới hạn mọi truy vấn bằng issuer và client, rồi chỉ hủy phiên sau khi Logout Token được xác minh đầy đủ. Ánh xạ chính xác giúp logout đúng một phiên hoặc toàn bộ phiên của chủ thể theo đúng claim OP đã gửi, tránh cả việc bỏ sót phiên lẫn hủy nhầm người dùng.
