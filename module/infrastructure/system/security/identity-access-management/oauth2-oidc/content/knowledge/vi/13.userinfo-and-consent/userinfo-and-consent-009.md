# Thông tin hồ sơ thay đổi và chiến lược cập nhật

Trong OpenID Connect (OIDC), **UserInfo endpoint** cung cấp các claim về người dùng cuối cho Relying Party (RP) sau khi người dùng đã cấp quyền phù hợp. RP gọi endpoint này bằng access token nhận được từ Authorization Server/OpenID Provider (OP). Thông tin hồ sơ như tên hiển thị, email, số điện thoại, ảnh đại diện hoặc địa chỉ có thể thay đổi theo thời gian; vì vậy RP cần có chiến lược lấy mới, lưu trữ, xác minh và cập nhật dữ liệu phù hợp.

UserInfo bổ sung dữ liệu hồ sơ cho trải nghiệm ứng dụng. Nó không thay thế việc xác minh ID token, không phải nguồn phân quyền API và không bảo đảm mọi claim luôn phản ánh tức thời trạng thái mới nhất của tài khoản. Một thiết kế tốt xác định dữ liệu nào cần dùng, thời điểm cần lấy lại, cách xử lý claim thay đổi hoặc biến mất, và cách phản ứng khi quyền truy cập bị thu hồi.

Chủ đề này thuộc phạm vi bảo mật danh tính và truy cập OAuth 2.0/OIDC tổng quát. Các nguyên tắc áp dụng cho web server, SPA, native app, API và dịch vụ; không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. UserInfo endpoint cung cấp điều gì?

UserInfo endpoint là một protected resource do OP công bố trong OIDC Discovery metadata qua trường `userinfo_endpoint`. RP gửi access token trong HTTP Authorization header để yêu cầu các claim được phép trả về.

Ví dụ request:

```http
GET /userinfo HTTP/1.1
Host: identity.example.com
Authorization: Bearer ACCESS_TOKEN
Accept: application/json
```

Ví dụ phản hồi JSON:

```json
{
  "sub": "user-8f31a2",
  "name": "Nguyen An",
  "given_name": "An",
  "family_name": "Nguyen",
  "email": "an@example.com",
  "email_verified": true,
  "picture": "https://identity.example.com/avatar/user-8f31a2.png",
  "updated_at": 1796396400
}
```

Đây là dữ liệu minh họa. OP chỉ trả các claim mà người dùng đã cho phép, client đã yêu cầu và OP có thể cung cấp theo chính sách. Một số claim có thể không tồn tại, bị lược bỏ hoặc có giá trị thay đổi giữa các lần gọi.

### 1.1. Claim `sub` là điều kiện liên kết bắt buộc

UserInfo response phải chứa claim `sub`. RP phải xác minh `sub` trong phản hồi khớp chính xác với `sub` trong ID token đã được xác minh của cùng giao dịch. Nếu không khớp, RP phải từ chối toàn bộ UserInfo response và không gắn các claim đó vào tài khoản đang đăng nhập.

Quy tắc này rất quan trọng với pairwise subject. Cùng một người dùng có thể có `sub` khác nhau ở các sector khác nhau; RP phải dùng đúng định danh của client/issuer hiện tại. Không dùng email, tên hiển thị hoặc số điện thoại để thay thế phép so khớp `sub`.

### 1.2. UserInfo không phải ID token thứ hai

ID token là assertion của OP về kết quả xác thực người dùng dành cho RP. UserInfo là tài nguyên được truy cập bằng access token để lấy thêm claim. Hai nguồn có thể chứa một số claim trùng nhau nhưng có mục đích và thời điểm phát hành khác nhau.

| Thành phần | ID token | UserInfo response |
| --- | --- | --- |
| Mục đích | Xác nhận kết quả xác thực OIDC cho client. | Cung cấp claim hồ sơ được phép truy cập. |
| Cách nhận | Token response hoặc authorization response tùy luồng OIDC. | Gọi UserInfo endpoint bằng access token. |
| Bên nhận | RP/client; kiểm tra `aud` có chứa `client_id`. | RP đã có access token hợp lệ và gọi đúng endpoint của OP. |
| Kiểm tra chủ thể | Xác minh chữ ký, `iss`, `aud`, thời hạn, nonce và quy tắc OIDC khác. | Bắt buộc so khớp `sub` với ID token đã xác minh. |
| Cập nhật hồ sơ | Là snapshot claim tại thời điểm phát hành token. | Có thể lấy lại ở lần gọi sau để nhận thông tin mới hơn. |

RP không được bỏ qua xác minh ID token chỉ vì UserInfo trả về tên hoặc email có vẻ hợp lệ. Tương tự, UserInfo response không tự cấp quyền truy cập tài nguyên nội bộ; quyền phải được kiểm tra tại API theo access token và chính sách nghiệp vụ.

## 2. Các nhóm claim và scope liên quan

OIDC định nghĩa các scope chuẩn để yêu cầu nhóm claim người dùng. OP có thể trả claim trong ID token, UserInfo hoặc cả hai tùy đặc tả, cấu hình và chính sách. Client không được giả định rằng mọi claim trong một nhóm đều luôn có mặt.

| Scope | Một số claim thường liên quan | Ý nghĩa sử dụng |
| --- | --- | --- |
| `openid` | `sub` và các claim xác thực OIDC | Kích hoạt yêu cầu OIDC; là scope bắt buộc trong Authentication Request. |
| `profile` | `name`, `given_name`, `family_name`, `middle_name`, `nickname`, `preferred_username`, `profile`, `picture`, `website`, `gender`, `birthdate`, `zoneinfo`, `locale`, `updated_at` | Thông tin hồ sơ và hiển thị. |
| `email` | `email`, `email_verified` | Địa chỉ email và trạng thái OP xác nhận email. |
| `phone` | `phone_number`, `phone_number_verified` | Số điện thoại và trạng thái OP xác nhận số điện thoại. |
| `address` | `address` | Địa chỉ bưu chính theo cấu trúc claim OIDC. |

Scope là yêu cầu về phạm vi dữ liệu, không phải bảo đảm rằng dữ liệu chắc chắn có hoặc đã được người dùng đồng ý trong mọi cấu hình. OP có thể giới hạn claim theo consent, chính sách tổ chức, mức xác thực, nguồn dữ liệu hoặc quyền của client.

### 2.1. `email_verified` và `phone_number_verified`

Các claim xác minh biểu thị trạng thái xác minh theo OP tại thời điểm cung cấp claim. Ví dụ `email_verified: true` cho biết OP đã thực hiện quy trình xác minh địa chỉ email theo chính sách của mình. Điều đó không bảo đảm người dùng vẫn kiểm soát địa chỉ đó mãi mãi.

Khi email thay đổi, ứng dụng không nên tự coi địa chỉ mới là đã xác minh chỉ vì tài khoản cũ có `email_verified: true`. Cần dựa vào giá trị và trạng thái mới từ OP, đồng thời áp dụng quy trình xác minh lại theo chính sách. Không dùng email làm khóa tài khoản hoặc tự động liên kết hai tài khoản chỉ vì chúng có cùng email.

### 2.2. `updated_at` không phải luồng sự kiện thay đổi

Claim `updated_at` có thể cho biết thời điểm thông tin người dùng được cập nhật gần nhất theo OP. Giá trị này là NumericDate, biểu diễn số giây kể từ Unix epoch. Nó hữu ích để nhận biết hồ sơ có thể đã thay đổi kể từ lần đồng bộ trước.

Tuy nhiên, `updated_at` không phải webhook, không mô tả claim nào thay đổi và không bảo đảm OP cập nhật giá trị này cho mọi thay đổi nội bộ. RP không nên chỉ dựa vào nó để phát hiện mọi sự kiện bảo mật như khóa tài khoản, thu hồi phiên hoặc thay đổi quyền. Khi cần trạng thái chính xác, phải dùng cơ chế quản lý tài khoản/phiên hoặc API quản trị được OP hỗ trợ.

## 3. Vì sao thông tin hồ sơ có thể thay đổi?

Thông tin người dùng có thể thay đổi vì nhiều lý do:

- Người dùng tự cập nhật tên hiển thị, ảnh đại diện, ngôn ngữ hoặc múi giờ.
- Người dùng đổi email hoặc số điện thoại và phải thực hiện xác minh lại.
- Tổ chức cập nhật tên, đơn vị, mã nhân viên hoặc địa chỉ từ hệ thống nguồn.
- Tài khoản được hợp nhất, tách, đổi trạng thái hoặc chuyển sang miền quản lý khác.
- OP thay đổi nguồn dữ liệu, chính sách chia sẻ claim hoặc cách tính pairwise subject.
- Người dùng thu hồi consent hoặc quản trị viên thay đổi quyền truy cập của client.

RP cần phân biệt **thay đổi hồ sơ** với **thay đổi trạng thái tài khoản hoặc quyền**. Đổi ảnh đại diện thường chỉ ảnh hưởng giao diện. Đổi email có thể ảnh hưởng liên hệ và quy trình khôi phục tài khoản. Tài khoản bị vô hiệu hóa hoặc quyền bị thu hồi là sự kiện có thể cần kết thúc phiên, chặn truy cập hoặc yêu cầu xác thực lại.

UserInfo endpoint chủ yếu cung cấp claim được phép chia sẻ. Không mặc định rằng endpoint này luôn thông báo tài khoản đã bị khóa hoặc mọi phiên đã bị thu hồi. Cần xác định rõ nguồn sự thật cho từng loại dữ liệu và trạng thái.

## 4. Chiến lược lấy và cập nhật UserInfo

Không có một tần suất cập nhật phù hợp cho mọi claim. RP nên phân loại dữ liệu theo mức độ thay đổi, độ nhạy cảm và hậu quả nếu dữ liệu cũ.

| Loại dữ liệu | Ví dụ | Chiến lược thường phù hợp |
| --- | --- | --- |
| Hiển thị ít rủi ro | Ảnh đại diện, tên hiển thị, locale | Lấy khi đăng nhập hoặc khi mở hồ sơ; cache ngắn nếu cần hiệu năng. |
| Liên hệ | Email, số điện thoại | Làm mới khi cần gửi thông báo quan trọng hoặc trước thao tác nhạy cảm; kiểm tra trạng thái verified. |
| Hồ sơ tổ chức | Đơn vị, chức danh, mã nhân viên | Lấy theo chu kỳ đồng bộ đã thống nhất hoặc qua hệ thống provisioning chính thức. |
| Trạng thái bảo mật | Tài khoản hoạt động, phiên, quyền truy cập | Dùng cơ chế trạng thái/ủy quyền riêng; không dựa duy nhất vào UserInfo cache. |
| Dữ liệu nhạy cảm | Địa chỉ hoặc thông tin hồ sơ đặc biệt | Chỉ yêu cầu khi có mục đích rõ ràng; hạn chế lưu và thời gian giữ. |

### 4.1. Cập nhật tại thời điểm đăng nhập

Đây là cách đơn giản cho ứng dụng chỉ cần dữ liệu hồ sơ khi người dùng đăng nhập. Sau khi hoàn tất OIDC:

1. Xác minh ID token đầy đủ.
2. Gọi UserInfo bằng access token phù hợp.
3. So khớp `sub` với ID token.
4. Chỉ lấy các claim ứng dụng thực sự cần.
5. Cập nhật bản sao hồ sơ nội bộ theo chính sách nguồn dữ liệu.
6. Lưu thời điểm đồng bộ và nguồn dữ liệu để có thể đánh giá độ mới.

Cách này có thể khiến hồ sơ trong ứng dụng cũ cho đến lần đăng nhập tiếp theo. Phù hợp với ảnh đại diện hoặc tên hiển thị ít rủi ro, nhưng không phù hợp nếu ứng dụng cần nhận biết ngay thay đổi trạng thái tài khoản hoặc quyền.

### 4.2. Cập nhật khi người dùng mở hồ sơ hoặc tính năng cần dữ liệu

Ứng dụng có thể gọi UserInfo khi người dùng mở trang hồ sơ, chỉnh sửa thông tin hoặc thực hiện thao tác cần claim mới. Cách này giảm số lần gọi và làm mới đúng lúc cần, nhưng cần xử lý độ trễ, lỗi OP và token hết hạn.

Không gọi UserInfo lặp lại ở mọi request API nếu dữ liệu không cần cập nhật liên tục. Thay vào đó, đặt thời gian cache phù hợp và chỉ làm mới khi cache hết hạn, khi người dùng chủ động refresh hoặc khi nghiệp vụ yêu cầu.

### 4.3. Đồng bộ theo chu kỳ

Với ứng dụng cần bản sao hồ sơ nội bộ, có thể lên lịch lấy lại UserInfo theo chu kỳ hoặc theo lần hoạt động. Chu kỳ cần dựa trên độ nhạy dữ liệu, giới hạn API của OP và yêu cầu cập nhật. Không polling quá dày nếu OP không hỗ trợ hoặc không có nhu cầu.

Nếu có `updated_at`, RP có thể dùng giá trị này để nhận biết snapshot mới hơn so với lần đồng bộ trước. Tuy nhiên, vẫn phải gọi endpoint theo chiến lược đã thống nhất; `updated_at` không tự đẩy thay đổi đến RP.

### 4.4. Cập nhật dựa trên sự kiện

OIDC Core không định nghĩa một cơ chế webhook chung để OP gửi mọi thay đổi UserInfo đến RP. Một số nhà cung cấp có thể cung cấp event, webhook, event stream hoặc API provisioning riêng. Nếu dùng:

- Xác minh chữ ký hoặc cơ chế xác thực thông báo theo tài liệu nhà cung cấp.
- Kiểm tra issuer, loại sự kiện, timestamp và định danh sự kiện.
- Chống replay và xử lý idempotent để một sự kiện lặp không cập nhật nhiều lần.
- Không tin payload sự kiện nếu chưa xác minh nguồn và tính toàn vẹn.
- Khi cần, gọi lại nguồn dữ liệu chính thức để xác nhận trạng thái mới.
- Có cơ chế đối soát định kỳ vì sự kiện có thể bị trễ hoặc thất lạc.

Webhook là phần mở rộng theo nhà cung cấp hoặc hệ thống provisioning, không phải hành vi mặc định của UserInfo endpoint.

## 5. Cache và độ mới của dữ liệu

Cache giảm số lần gọi UserInfo và độ trễ, nhưng có thể khiến ứng dụng tiếp tục dùng claim cũ sau khi người dùng cập nhật hồ sơ. Cần đặt chính sách theo loại dữ liệu.

### 5.1. Chọn TTL theo rủi ro

- Ảnh đại diện hoặc tên hiển thị có thể dùng TTL dài hơn nếu việc chậm cập nhật không gây rủi ro.
- Email và số điện thoại cần làm mới trước các thao tác dựa trên thông tin liên hệ hoặc khi thay đổi được phát hiện.
- Trạng thái tài khoản, phiên và quyền không nên dựa vào cache hồ sơ dài hạn.
- Claim nhạy cảm cần TTL ngắn, giới hạn người đọc và xóa khi không còn mục đích.

Không có TTL chuẩn chung cho mọi OP. Hãy xác định thời gian tối đa chấp nhận dữ liệu cũ (freshness objective), rồi chọn TTL, lịch đồng bộ và cơ chế làm mới phù hợp.

### 5.2. HTTP caching và ETag

Nếu UserInfo endpoint cung cấp header cache hoặc `ETag`, RP có thể dùng conditional request như `If-None-Match` để hỏi dữ liệu có thay đổi hay không. Chỉ áp dụng khi OP hỗ trợ và chính sách HTTP caching cho phép.

Thông tin hồ sơ gắn với access token và người dùng, vì vậy không được đưa response vào shared cache dùng chung giữa các người dùng. Tôn trọng `Cache-Control` do OP trả về; không tự lưu dữ liệu nhạy cảm vượt quá chính sách. Nếu OP trả `Cache-Control: no-store`, RP phải tuân thủ và không cache response.

### 5.3. Phân biệt cache hồ sơ với cache quyền

Không dùng snapshot UserInfo làm cache phân quyền dài hạn. Một claim như `department` hoặc `role` có thể thay đổi ở hệ thống nguồn; nếu API dựa vào bản sao cũ, người dùng có thể giữ quyền quá lâu. Quyền truy cập nên được xác định tại Resource Server từ access token, policy engine, nguồn phân quyền hoặc cơ chế kiểm tra trạng thái được thiết kế riêng.

## 6. Xử lý claim thay đổi, biến mất hoặc không còn được chia sẻ

Một lần gọi UserInfo mới có thể trả về giá trị khác, không trả một claim trước đây hoặc trả lỗi. RP cần quy định cách cập nhật từng trường, không áp dụng một quy tắc chung kiểu “mọi claim không có trong response đều xóa”.

| Tình huống | Cách hiểu có thể có | Hành động gợi ý |
| --- | --- | --- |
| Claim có giá trị mới | Người dùng hoặc OP đã cập nhật hồ sơ. | Kiểm tra nguồn, trạng thái xác minh và cập nhật bản sao theo chính sách. |
| Claim trước đây có, nay bị thiếu | Người dùng thu hồi consent, scope không còn, OP không có dữ liệu hoặc chính sách đã thay đổi. | Không tự suy ra giá trị rỗng; xác định semantics và đánh dấu dữ liệu không còn được chia sẻ nếu cần. |
| Claim `email_verified` chuyển thành false hoặc không còn | Email có thể chưa được xác minh hoặc trạng thái xác minh không còn được OP khẳng định. | Không dùng email đó cho quy trình cần email đã xác minh; yêu cầu xác minh lại khi phù hợp. |
| `sub` khác ID token | Phản hồi không thuộc chủ thể của giao dịch hiện tại. | Từ chối toàn bộ response, không cập nhật hồ sơ. |
| UserInfo trả `401` hoặc `invalid_token` | Access token hết hạn, sai audience/scope hoặc bị thu hồi. | Làm mới token theo chính sách nếu được phép; nếu không, yêu cầu xác thực lại. |
| UserInfo trả `403` | Client không đủ quyền hoặc người dùng không còn cho phép dữ liệu đó. | Không retry vô hạn; kiểm tra scope/consent và giảm chức năng tương ứng. |
| Endpoint timeout hoặc lỗi mạng | Không thể xác định dữ liệu mới. | Giữ bản sao theo freshness policy, đánh dấu stale và thử lại có giới hạn. |
| Tài khoản bị vô hiệu hóa | Có thể không còn truy cập được UserInfo, nhưng không có một semantics lỗi chung cho mọi OP. | Dùng cơ chế trạng thái tài khoản/phiên do OP hoặc tổ chức công bố; chặn truy cập theo chính sách. |

### 6.1. Claim biến mất không luôn có nghĩa giá trị bị xóa

Một claim không xuất hiện trong response có thể do client không còn scope, consent bị thu hẹp, OP thay đổi chính sách chia sẻ hoặc dữ liệu không có sẵn tại thời điểm đó. RP cần phân biệt “giá trị đã bị xóa tại nguồn” với “client không còn được phép nhận giá trị”.

Với dữ liệu cá nhân, việc ngừng chia sẻ có thể yêu cầu RP xóa hoặc hạn chế xử lý bản sao theo nghĩa vụ và chính sách dữ liệu. Nhưng hành động xóa phải dựa trên semantics đã thỏa thuận, không dựa trên giả định rằng mọi trường bị thiếu đều là lệnh xóa.

### 6.2. Không ghi đè dữ liệu từ nguồn đáng tin cậy hơn

Trong môi trường doanh nghiệp, một số thuộc tính có thể do HR hoặc hệ thống quản trị tài khoản kiểm soát. Nếu UserInfo trả `department` khác với hệ thống HR, RP cần biết nguồn nào là nguồn sự thật cho thuộc tính đó. Không nên ghi đè dữ liệu được quản lý bởi nguồn chính thức bằng một claim không có thẩm quyền tương đương.

Có thể duy trì metadata cho từng thuộc tính: nguồn, thời điểm nhận, trạng thái xác minh, consent hoặc scope liên quan và thời gian đồng bộ. Cách này giúp xử lý xung đột mà không trộn lẫn dữ liệu từ các nguồn khác nhau.

## 7. Thay đổi email, số điện thoại và trạng thái xác minh

Email và số điện thoại thường được dùng để liên hệ, khôi phục tài khoản hoặc gửi thông báo nhạy cảm. Vì vậy, cần quản lý giá trị và trạng thái xác minh riêng biệt.

Ví dụ hồ sơ trước:

```json
{
  "email": "an.old@example.com",
  "email_verified": true
}
```

Sau khi người dùng đổi email, OP có thể trả:

```json
{
  "email": "an.new@example.com",
  "email_verified": false
}
```

RP không nên tiếp tục gửi thông tin nhạy cảm đến email cũ hoặc xem email mới là địa chỉ đã xác minh. Tùy nghiệp vụ, ứng dụng có thể yêu cầu OP hoàn tất xác minh, giới hạn một số thao tác hoặc yêu cầu người dùng cập nhật phương thức liên hệ.

Các nguyên tắc:

- Lưu email và trạng thái `email_verified` như hai thuộc tính liên quan nhưng khác nhau.
- Không dùng email làm khóa định danh duy nhất cho tài khoản OIDC; dùng `(iss, sub)`.
- Khi email thay đổi, không tự động chuyển quyền sở hữu dữ liệu hoặc liên kết tài khoản chỉ dựa trên email mới.
- Với số điện thoại, áp dụng tương tự cho `phone_number` và `phone_number_verified`.
- Chỉ dùng địa chỉ liên hệ đã xác minh cho thao tác có yêu cầu xác minh theo chính sách.
- Ghi nhận thời điểm nhận claim mới và nguồn cung cấp để có thể điều tra khi có tranh chấp.

## 8. Consent và thay đổi phạm vi claim

Người dùng có thể cấp, thu hẹp hoặc thu hồi consent theo chính sách của OP. Khi scope thay đổi, UserInfo có thể trả ít claim hơn. RP cần thiết kế trải nghiệm để giải thích chức năng nào cần quyền bổ sung, không gây áp lực buộc người dùng cấp toàn bộ quyền.

### 8.1. Scope ban đầu và scope bổ sung

Ví dụ, ứng dụng ban đầu chỉ yêu cầu `openid profile`. Khi người dùng bật tính năng gửi thông báo qua email, ứng dụng có thể cần `email` nếu chưa có claim phù hợp. Nếu người dùng từ chối, ứng dụng vẫn có thể giữ các tính năng không cần email.

Không yêu cầu `profile`, `email`, `phone` hoặc `address` chỉ vì các scope đó có sẵn. Mỗi claim phải có mục đích rõ ràng, thời gian sử dụng và chính sách lưu trữ phù hợp.

### 8.2. Khi consent bị thu hồi

Nếu người dùng thu hồi quyền truy cập UserInfo, RP có thể nhận lỗi khi gọi endpoint hoặc nhận phản hồi không còn các claim trước đó. RP cần:

1. Dừng yêu cầu dữ liệu không còn được phép.
2. Đánh dấu bản sao claim theo chính sách retention và nghĩa vụ xóa dữ liệu.
3. Không tiếp tục sử dụng claim cũ cho mục đích đã bị thu hồi nếu không còn cơ sở xử lý.
4. Giải thích chức năng nào bị giới hạn và chỉ xin consent lại khi người dùng chủ động sử dụng tính năng cần quyền.
5. Xử lý access token/refresh token theo cơ chế thu hồi riêng; không giả định UserInfo lỗi đồng nghĩa mọi token đã bị thu hồi.

Thu hồi consent, thu hồi token và kết thúc phiên đăng nhập là các hành động liên quan nhưng khác nhau. Cần xác định semantics của OP và thiết kế từng bước phù hợp.

## 9. UserInfo và hệ thống provisioning

Trong tổ chức, RP có thể cần dữ liệu tài khoản để tạo, cập nhật hoặc vô hiệu hóa tài khoản nội bộ. UserInfo cung cấp claim cho một người dùng trong ngữ cảnh OIDC; nó không phải giao thức provisioning đầy đủ.

**SCIM (System for Cross-domain Identity Management)** là một tiêu chuẩn riêng thường dùng để trao đổi vòng đời danh tính và nhóm giữa hệ thống quản trị danh tính và ứng dụng. SCIM có thể phù hợp cho tạo/cập nhật/vô hiệu hóa tài khoản doanh nghiệp, trong khi UserInfo phục vụ việc RP lấy claim của người dùng đã xác thực. Hai cơ chế có thể bổ sung cho nhau nhưng không thay thế lẫn nhau.

| Nhu cầu | Cơ chế phù hợp hơn |
| --- | --- |
| Lấy tên, email, ảnh đại diện trong phiên OIDC | UserInfo endpoint |
| Xác nhận người dùng vừa đăng nhập | ID token đã xác minh |
| Tạo hoặc vô hiệu hóa nhiều tài khoản nhân viên | Provisioning/SCIM hoặc API quản trị được tổ chức hỗ trợ |
| Kiểm tra access token còn hiệu lực tại Authorization Server | Token introspection hoặc cơ chế trạng thái token được công bố |
| Kiểm tra quyền truy cập tài nguyên | Resource Server và policy engine |

Không dùng UserInfo polling để thay thế hệ thống provisioning khi cần cập nhật tài khoản nhân viên đúng hạn. Cũng không dùng SCIM response thay cho ID token để xác nhận phiên đăng nhập OIDC.

## 10. Bảo vệ dữ liệu UserInfo

UserInfo có thể chứa dữ liệu cá nhân. RP cần áp dụng nguyên tắc tối thiểu hóa dữ liệu:

- Chỉ yêu cầu scope cần cho tính năng đang sử dụng.
- Chỉ lưu claim cần thiết; tránh sao chép toàn bộ UserInfo response vào cơ sở dữ liệu nếu không có mục đích.
- Hạn chế quyền đọc dữ liệu hồ sơ theo vai trò và nhu cầu công việc.
- Mã hóa dữ liệu nhạy cảm khi lưu và khi truyền; dùng HTTPS cho UserInfo request.
- Không ghi access token, raw UserInfo response hoặc dữ liệu cá nhân không cần thiết vào log.
- Đặt thời hạn lưu trữ và quy trình xóa/cập nhật bản sao khi consent thay đổi hoặc mục đích kết thúc.
- Tránh dùng claim hồ sơ để quyết định quyền truy cập nếu claim đó không phải nguồn phân quyền chính thức.
- Kiểm tra URL ảnh đại diện hoặc website trước khi hiển thị; không tải tài nguyên tùy ý từ URL không tin cậy theo cách gây SSRF ở backend.

Access token chỉ nên gửi trong Authorization header đến đúng UserInfo endpoint được OP công bố. Không đặt token trong query string. Không chuyển access token của UserInfo sang API khác hoặc origin khác.

## 11. Ví dụ chiến lược cập nhật hồ sơ

Một cổng dịch vụ doanh nghiệp dùng OIDC để đăng nhập. Ứng dụng cần tên hiển thị, ảnh đại diện, email liên hệ và đơn vị công tác.

| Thuộc tính | Nguồn chính | Cách cập nhật | Xử lý khi thay đổi |
| --- | --- | --- | --- |
| `(iss, sub)` | ID token đã xác minh | Không lấy email thay thế; dùng để nhận diện tài khoản OIDC. | Nếu thay đổi, xử lý như thay đổi định danh/issuer và yêu cầu quy trình liên kết riêng. |
| `name` | UserInfo hoặc hệ thống hồ sơ được chỉ định | Lấy khi đăng nhập, làm mới khi mở hồ sơ hoặc cache hết hạn. | Cập nhật tên hiển thị, giữ audit theo chính sách. |
| `picture` | UserInfo | Cache URL/tham chiếu ngắn hạn; làm mới theo nhu cầu. | Cập nhật ảnh và tránh tải URL không tin cậy từ backend. |
| `email` | UserInfo/OP | Làm mới khi đăng nhập hoặc trước tác vụ liên hệ quan trọng. | Cập nhật địa chỉ; kiểm tra `email_verified` trước khi dùng cho mục đích cần xác minh. |
| `department` | HR/SCIM hoặc nguồn tổ chức chính thức | Đồng bộ theo lịch hoặc sự kiện provisioning. | Không ghi đè từ claim UserInfo nếu HR là nguồn sự thật. |
| Trạng thái tài khoản | OP/IdP hoặc hệ thống quản trị | Dùng API trạng thái, sự kiện hoặc quy trình provisioning. | Có thể kết thúc phiên/chặn truy cập theo chính sách; không dựa vào cache UserInfo. |

Quy trình minh họa:

```mermaid
flowchart TD
    A[Hoàn tất OIDC login] --> B[Xác minh ID token]
    B --> C[Gọi UserInfo bằng access token]
    C --> D{UserInfo sub khớp ID token sub?}
    D -- Không --> X[Từ chối response và ghi sự kiện an toàn]
    D -- Có --> E[Chọn claim cần thiết]
    E --> F[Kiểm tra nguồn và trạng thái verified]
    F --> G[Cập nhật hồ sơ theo field policy]
    G --> H[Lưu thời điểm đồng bộ và freshness metadata]
    H --> I[Phục vụ ứng dụng]
    I --> J{Đến hạn hoặc có sự kiện làm mới?}
    J -- Không --> I
    J -- Có --> C
```

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi UserInfo là ID token thứ hai | Bỏ qua xác minh danh tính và ngữ cảnh token. | Xác minh ID token riêng; UserInfo chỉ bổ sung claim. |
| Không so khớp `sub` | Có thể gắn hồ sơ của chủ thể khác vào phiên hiện tại. | Bắt buộc so khớp `sub` với ID token đã xác minh. |
| Giả định claim luôn có mặt | Ứng dụng lỗi khi OP không có dữ liệu hoặc consent thay đổi. | Xử lý claim tùy chọn và trạng thái thiếu rõ ràng. |
| Coi `email_verified` là vĩnh viễn | Dùng email mới hoặc email cũ sai mục đích. | Đọc lại trạng thái xác minh và yêu cầu xác minh lại khi cần. |
| Dùng `updated_at` như webhook | Bỏ lỡ sự kiện hoặc cho rằng mọi thay đổi đều được báo. | Dùng timestamp như tín hiệu; có lịch đồng bộ và nguồn trạng thái riêng. |
| Cache hồ sơ quá lâu | Ứng dụng hiển thị hoặc dùng dữ liệu lỗi thời. | Đặt freshness objective và TTL theo rủi ro của từng claim. |
| Đưa UserInfo vào shared cache | Có thể rò rỉ dữ liệu giữa người dùng. | Cache riêng theo người dùng/ngữ cảnh hoặc không cache; tuân thủ Cache-Control. |
| Xóa mọi trường bị thiếu trong response | Mất dữ liệu do consent/scope hoặc chính sách OP thay đổi. | Phân biệt dữ liệu bị xóa với dữ liệu không còn được chia sẻ. |
| Dùng UserInfo làm nguồn quyền duy nhất | Quyền cũ có thể tồn tại sau khi tài khoản hoặc role thay đổi. | Dùng nguồn phân quyền và trạng thái riêng; kiểm tra tại Resource Server. |
| Polling quá thường xuyên | Tăng tải, độ trễ và nguy cơ bị giới hạn API. | Chọn chu kỳ dựa trên nhu cầu; dùng event/provisioning nếu được hỗ trợ. |
| Dùng UserInfo thay SCIM/provisioning | Không quản lý đầy đủ vòng đời tài khoản. | Dùng giao thức provisioning cho tạo, cập nhật và vô hiệu hóa tài khoản. |

## 13. Checklist triển khai

**Lấy dữ liệu và xác minh**

- [ ] Lấy `userinfo_endpoint` từ metadata của issuer đã tin cậy.
- [ ] Gọi endpoint qua HTTPS và gửi access token trong Authorization header.
- [ ] Không đặt access token trong URL hoặc log.
- [ ] Xác minh ID token trước khi dùng claim xác thực.
- [ ] So khớp chính xác UserInfo `sub` với ID token `sub`.
- [ ] Xử lý claim tùy chọn, scope thiếu và lỗi endpoint một cách rõ ràng.

**Cập nhật và độ mới**

- [ ] Xác định nguồn sự thật cho từng thuộc tính hồ sơ.
- [ ] Chọn cập nhật lúc đăng nhập, theo nhu cầu, theo chu kỳ hoặc theo event phù hợp.
- [ ] Dùng `updated_at` như tín hiệu thời gian, không coi là cơ chế event delivery.
- [ ] Đặt TTL/freshness objective theo độ nhạy và hậu quả của dữ liệu cũ.
- [ ] Chỉ dùng ETag/conditional request khi OP hỗ trợ và chính sách cache cho phép.
- [ ] Phân biệt claim bị xóa với claim không còn được chia sẻ.

**Consent và quyền riêng tư**

- [ ] Chỉ xin scope/claim cần thiết cho tính năng.
- [ ] Xử lý `email_verified` và `phone_number_verified` như trạng thái có thể thay đổi.
- [ ] Có chính sách khi consent bị thu hẹp hoặc thu hồi.
- [ ] Giới hạn lưu trữ, quyền đọc, log và chia sẻ dữ liệu hồ sơ.
- [ ] Dùng SCIM/provisioning hoặc API quản trị cho vòng đời tài khoản khi cần.
- [ ] Không dùng UserInfo cache thay cho xác minh trạng thái phiên hoặc phân quyền API.

UserInfo giúp RP lấy thông tin hồ sơ trong phạm vi người dùng và OP cho phép. Khi hồ sơ thay đổi, RP cần biết claim nào có thể làm mới, nguồn nào có thẩm quyền, dữ liệu cũ được chấp nhận trong bao lâu và phải làm gì khi consent bị thu hẹp. Hãy giữ `sub` làm liên kết chủ thể, xác minh email/số điện thoại theo trạng thái mới nhất có thể, và tách dữ liệu hiển thị khỏi trạng thái bảo mật cùng quyền truy cập.
