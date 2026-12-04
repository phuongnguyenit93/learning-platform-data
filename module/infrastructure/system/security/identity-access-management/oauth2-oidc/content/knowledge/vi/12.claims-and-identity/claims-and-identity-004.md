# Email, email_verified và giới hạn dùng email làm khóa tài khoản

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Claim và danh tính**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Trong OpenID Connect (OIDC), `email` là claim chứa địa chỉ email của End-User; `email_verified` cho biết OpenID Provider (OP) đã thực hiện bước xác minh quyền kiểm soát địa chỉ đó theo định nghĩa của OIDC hay chưa. Hai claim này hữu ích cho liên lạc và một số quy trình tài khoản, nhưng email có thể thay đổi, được tái cấp cho người khác hoặc xuất hiện ở nhiều hệ thống với cách chuẩn hóa khác nhau. Vì vậy, email không phải khóa định danh bền vững của tài khoản.

OIDC cung cấp định danh người dùng qua cặp **`iss` + `sub`**: issuer xác định OP phát hành claim, còn subject xác định người dùng trong phạm vi issuer đó. Ứng dụng nên ánh xạ cặp này sang một internal account ID bất biến của mình. Email là thuộc tính liên hệ hoặc tên đăng nhập theo chính sách sản phẩm; không nên dùng nó làm primary key hoặc tự động gộp tài khoản chỉ vì hai danh tính có cùng email.

Sau bài học, người học có thể:

- Giải thích ý nghĩa và giới hạn của `email` và `email_verified` trong OIDC.
- Phân biệt email đã được OP xác minh với danh tính người dùng và quyền truy cập.
- Dùng `iss` + `sub` để nhận diện tài khoản OIDC ổn định trong đúng phạm vi issuer.
- Thiết kế liên kết tài khoản ngoài (account linking) mà không tự động gộp theo email.
- Xây dựng quy tắc cập nhật, chuẩn hóa, đăng nhập và khôi phục tài khoản bằng email an toàn.
- Xử lý trường hợp claim thiếu, `email_verified=false`, email thay đổi hoặc được tái sử dụng.

## Claim `email` và `email_verified` trong OIDC

OIDC định nghĩa `email` và `email_verified` là các Standard Claims của End-User.

- **`email`**: địa chỉ email của người dùng, thường dùng để liên lạc hoặc hiển thị. Claim có thể không xuất hiện nếu OP không có dữ liệu, không chia sẻ theo scope/consent hoặc chính sách của OP không cho phép.
- **`email_verified`**: giá trị Boolean cho biết OP đã thực hiện các bước khẳng định để xác minh rằng người dùng kiểm soát địa chỉ email tại thời điểm xác minh hay chưa. `true` có nghĩa OP đã xác minh theo quy trình của mình; `false` có nghĩa OP chưa xác minh địa chỉ đó.

Client thường yêu cầu scope `email` trong authorization request để xin các claim email:

```text
scope=openid profile email
```

Scope chỉ là yêu cầu phạm vi dữ liệu. Việc gửi `email` không bảo đảm OP sẽ trả cả hai claim; consent, dữ liệu có sẵn và chính sách của OP vẫn quyết định kết quả. Claim có thể xuất hiện trong ID Token hoặc UserInfo response tùy provider và cách phát hành.

Ví dụ payload ID Token sau khi đã được xác minh chữ ký và các claim bảo mật:

```json
{
  "iss": "https://identity.example",
  "sub": "00u8f2a1b9c7",
  "aud": "project-web-client",
  "exp": 1893456000,
  "iat": 1893452400,
  "email": "mai@example.net",
  "email_verified": true
}
```

Đây là dữ liệu minh họa. Ứng dụng không được chỉ giải mã JWT rồi tin `email_verified`; phải xác minh ID Token theo OIDC trước khi sử dụng bất kỳ claim nào.

### Ý nghĩa chính xác của `email_verified=true`

`email_verified=true` là khẳng định của OP rằng OP đã thực hiện các bước xác minh quyền kiểm soát địa chỉ email tại thời điểm xác minh. Cách xác minh có thể là gửi liên kết hoặc mã xác nhận, hoặc một quy trình khác do OP quản lý.

Claim này **không bảo đảm** rằng:

- Người dùng hiện vẫn kiểm soát hộp thư tại thời điểm ứng dụng đang xử lý yêu cầu.
- Địa chỉ email là duy nhất trên toàn Internet hoặc duy nhất trong mọi OP.
- Email là danh tính pháp lý, tên thật hoặc bằng chứng về một người cụ thể.
- Tài khoản email không bị chiếm quyền.
- Email sẽ không bị nhà cung cấp thu hồi hoặc cấp lại cho người khác trong tương lai.
- Người dùng có quyền truy cập vào một tenant, tổ chức, tài liệu hoặc tài nguyên cụ thể.

Do đó, `email_verified=true` là một tín hiệu về thuộc tính email do issuer tin cậy cung cấp, không phải chứng thư định danh tổng quát và cũng không phải quyết định phân quyền.

### `false` và claim bị thiếu khác nhau thế nào?

| Trạng thái | Cách diễn giải an toàn |
|---|---|
| `email_verified: true` | OP khẳng định đã xác minh quyền kiểm soát email theo quy trình của mình. |
| `email_verified: false` | OP cho biết email chưa được xác minh. Không dùng email này làm căn cứ cho quy trình đòi hỏi email đã xác minh. |
| Không có `email_verified` | Không có khẳng định xác minh trong response. Không tự suy ra là `true` hoặc `false`; coi trạng thái là chưa biết/chưa được chứng minh. |
| Không có `email` | Không có địa chỉ email để sử dụng. Không tự điền từ một nguồn không tin cậy hoặc suy ra từ `sub`. |

Ứng dụng cần phân biệt rõ “chưa xác minh” với “đã xác minh”. Nếu một tính năng yêu cầu email đã xác minh, chỉ chấp nhận giá trị `true` từ ID Token/UserInfo đã xác minh và từ issuer được tin cậy theo chính sách. Không chuyển giá trị thiếu thành `true` chỉ để tránh gián đoạn trải nghiệm.

## Vì sao email không phải khóa tài khoản bền vững?

Email được thiết kế để liên lạc và định tuyến thư. Nó không được thiết kế làm định danh bất biến của một tài khoản trong mọi hệ thống.

### Email có thể thay đổi

Người dùng có thể đổi địa chỉ email do thay đổi công việc, nhà cung cấp, tên miền, tình trạng gia đình hoặc nhu cầu riêng tư. OP có thể cập nhật claim `email` trong khi `sub` vẫn giữ nguyên. Nếu ứng dụng dùng email làm primary key, việc đổi email có thể khiến tài khoản bị coi là người dùng mới, làm đứt liên kết dữ liệu hoặc tạo ra hai bản ghi cho cùng một người.

### Email có thể được tái sử dụng

Một nhà cung cấp email hoặc tổ chức có thể thu hồi địa chỉ của người dùng cũ rồi cấp địa chỉ đó cho người khác. Nếu ứng dụng xem email giống nhau là cùng một tài khoản, người nhận mới có thể bị gắn nhầm vào dữ liệu, lịch sử hoặc quyền của người trước.

Ví dụ: nhân viên A rời công ty; tài khoản email công việc `linh@company.example` được thu hồi và sau đó cấp cho nhân viên B. Nếu hệ thống ứng dụng dùng email làm khóa duy nhất và tự động nhận diện B là A, B có thể được truy cập nhầm vào tài liệu hoặc lịch sử của A.

### Email không duy nhất giữa các issuer

Hai OP khác nhau có thể phát hành cùng một chuỗi email cho hai tài khoản khác nhau. Email `mai@example.net` ở OP A không chứng minh tài khoản có cùng email ở OP B là một danh tính. Ngay cả trong một OP, cách quản lý alias, miền email và chính sách tái cấp cũng phụ thuộc nhà cung cấp.

### Chuẩn hóa email không đơn giản

Các hệ thống thường muốn chuẩn hóa email để tìm kiếm hoặc áp dụng ràng buộc duy nhất, nhưng chuẩn hóa quá mức có thể gộp hai địa chỉ khác nhau:

- Phần domain không phân biệt chữ hoa/chữ thường theo quy tắc DNS, nhưng phần local-part về mặt chuẩn có thể phân biệt chữ hoa/chữ thường; provider thường có chính sách riêng.
- Một số nhà cung cấp xử lý dấu chấm hoặc hậu tố `+tag` như alias; quy tắc này không áp dụng chung cho mọi domain.
- Địa chỉ quốc tế hóa, Unicode và IDN có thể có nhiều biểu diễn; cần dùng thư viện và quy tắc chuẩn hóa phù hợp.
- Không được tự xóa dấu chấm, cắt `+tag` hoặc chuyển mọi chuỗi sang một dạng canonical mà không biết chính sách của domain.

Nếu sản phẩm cần email duy nhất để đăng nhập, hãy xác định quy tắc chuẩn hóa công khai, nhất quán và phù hợp với chính sách địa chỉ được hỗ trợ. Dùng email như một login handle có thể thay đổi, không dùng làm internal account ID.

## Định danh OIDC: dùng `iss` và `sub`

OIDC cung cấp hai claim cốt lõi để nhận diện subject:

- **`iss` (issuer)**: định danh OP phát hành ID Token. RP phải xác minh issuer khớp chính xác với issuer tin cậy đã cấu hình/discovery.
- **`sub` (subject)**: định danh End-User do issuer cấp. Trong phạm vi issuer, giá trị này là định danh duy nhất và không được tái sử dụng cho một End-User khác theo OIDC.

Vì `sub` chỉ có ý nghĩa trong phạm vi issuer, khóa nhận diện bên ngoài nên là cặp `(iss, sub)`, không phải chỉ `sub` hoặc chỉ email.

Ví dụ mô hình dữ liệu:

```text
ExternalIdentity
  issuer       = https://identity.example
  subject      = 00u8f2a1b9c7
  account_id   = acct_7b23d1

Account
  account_id   = acct_7b23d1
  display_name = Mai Nguyen
  email        = mai@example.net
```

`account_id` do ứng dụng tạo và quản lý. Bản ghi external identity ánh xạ cặp issuer/subject sang account nội bộ. Email có thể cập nhật mà không đổi account ID hoặc khóa external identity.

### Public subject và pairwise subject

OP có thể phát hành public subject hoặc pairwise subject:

- **Public subject**: cùng một người dùng có thể có cùng `sub` ở nhiều client của cùng OP.
- **Pairwise subject**: OP phát hành giá trị `sub` khác nhau theo sector/client group để hạn chế việc các RP liên kết hoạt động người dùng với nhau.

Vì pairwise subject có thể khác giữa các client, ứng dụng không được giả định rằng hai `sub` khác nhau ở hai client hoặc hai OP là cùng một người. Việc liên kết cần quy trình chứng minh rõ ràng và sự đồng ý của người dùng.

### `sub` cũng cần được sử dụng trong đúng ngữ cảnh

RP chỉ tin `sub` sau khi xác minh ID Token: chữ ký, issuer, audience, thời hạn, nonce và các điều kiện OIDC liên quan. Không nhận `sub` từ query parameter, form field hoặc header do trình duyệt tự gửi rồi xem đó là danh tính đã xác thực.

Nếu ứng dụng gọi UserInfo Endpoint, response UserInfo phải có `sub` trùng với `sub` trong ID Token đã xác minh. Nếu không khớp, RP phải từ chối kết hợp dữ liệu vì response có thể thuộc một subject khác.

## Thiết kế account linking an toàn

Account linking là quá trình gắn một danh tính từ OP bên ngoài với tài khoản nội bộ đã tồn tại. Không nên tự động liên kết chỉ vì claim email trùng nhau, kể cả khi `email_verified=true`.

Một quy trình liên kết an toàn có thể gồm:

1. Người dùng đã đăng nhập vào tài khoản nội bộ cần liên kết.
2. Ứng dụng yêu cầu xác thực lại hoặc bước xác nhận phù hợp với mức rủi ro.
3. Người dùng chủ động chọn OP/tài khoản bên ngoài cần liên kết.
4. Ứng dụng chạy OIDC Authorization Code Flow với PKCE, state và nonce riêng.
5. RP xác minh ID Token đầy đủ, lấy cặp `(iss, sub)` và kiểm tra cặp này chưa gắn với một account khác.
6. Ứng dụng hiển thị rõ danh tính/issuer sẽ được liên kết và yêu cầu người dùng xác nhận.
7. Lưu external identity vào account hiện tại với ràng buộc duy nhất trên `(issuer, subject)`.
8. Ghi audit event và thông báo cho người dùng theo chính sách bảo mật.

Nếu danh tính ngoài đã gắn với account khác, không tự chuyển hoặc gộp dữ liệu. Cần quy trình khôi phục/merge tài khoản có kiểm soát, xác minh quyền sở hữu của cả hai tài khoản và xử lý xung đột dữ liệu.

### Tình huống rủi ro khi auto-link theo email

Giả sử một ứng dụng đã có tài khoản nội bộ `mai@example.net`. Kẻ tấn công đăng nhập bằng một OP khác có thể phát hành cùng email nhưng quy trình xác minh email không đáng tin hoặc email đã được tái cấp. Nếu ứng dụng tự động liên kết theo email, danh tính của kẻ tấn công có thể được gắn vào tài khoản của người dùng thật.

Ngay cả khi OP được tin cậy và `email_verified=true`, việc auto-link vẫn cần đánh giá chính sách: issuer nào được phép, email thuộc domain nào, provider có bảo đảm vòng đời địa chỉ ra sao, và người dùng có chứng minh quyền sở hữu tài khoản nội bộ hiện tại không. Cặp `(iss, sub)` cùng một quy trình linking rõ ràng giúp tránh việc email trùng dẫn đến gộp nhầm danh tính.

## Sử dụng email trong đăng nhập và khôi phục tài khoản

Email vẫn hữu ích làm tên đăng nhập hoặc kênh liên hệ nếu sản phẩm định nghĩa chính sách phù hợp. Cần tách ba vai trò:

| Vai trò | Cách dùng an toàn |
|---|---|
| Định danh tài khoản nội bộ | Dùng internal account ID bất biến. Không dùng email làm primary key. |
| Tên đăng nhập | Có thể dùng email như login handle nếu có quy tắc duy nhất/chuẩn hóa, cập nhật và xác minh rõ ràng. |
| Kênh liên hệ/khôi phục | Dùng email đã xác minh theo chính sách, nhưng bổ sung kiểm soát rủi ro và thông báo khi thay đổi. |

### Khi người dùng đổi email

Quy trình đổi email nên xác minh địa chỉ mới trước khi chuyển nó thành địa chỉ liên hệ chính. Với thay đổi rủi ro cao, có thể yêu cầu xác thực lại, gửi thông báo đến địa chỉ cũ, áp dụng thời gian chờ hoặc bước xác nhận bổ sung. Không tự động thay đổi internal account ID hay liên kết external identity chỉ vì claim `email` thay đổi.

### Khi dùng email để khôi phục tài khoản

Email có thể là một kênh khôi phục, nhưng hộp thư có thể bị chiếm quyền. Không xem `email_verified=true` là bảo đảm rằng email vẫn an toàn tại thời điểm khôi phục. Quy trình recovery nên có token dùng một lần, thời hạn ngắn, rate limit, thông báo sau thay đổi và kiểm tra tăng cường cho tài khoản có quyền cao hoặc hành vi bất thường.

Không gửi mật khẩu hoặc access token qua email. Link khôi phục phải có entropy cao, được ràng buộc với đúng tài khoản và mục đích, chỉ dùng một lần; tránh để token xuất hiện trong log hoặc analytics.

## Claim email từ ID Token và UserInfo

RP có thể nhận email trong ID Token hoặc gọi UserInfo Endpoint bằng access token có quyền phù hợp. Dù lấy từ đâu, dữ liệu phải được xác minh theo đúng ngữ cảnh:

- Với ID Token: xác minh chữ ký, `iss`, `aud`, thời hạn, nonce và các điều kiện OIDC trước khi đọc claim.
- Với UserInfo: gửi access token đến UserInfo Endpoint của issuer tin cậy qua HTTPS; xác minh response theo profile áp dụng và kiểm tra `sub` trùng với ID Token.
- Không trộn claim email từ hai issuer hoặc hai subject khác nhau chỉ vì chuỗi email giống nhau.
- Nếu email thay đổi giữa ID Token và UserInfo hoặc giữa các lần đăng nhập, xử lý như cập nhật thuộc tính cần chính sách, không tự đổi chủ sở hữu tài khoản.

Ví dụ response UserInfo:

```json
{
  "sub": "00u8f2a1b9c7",
  "email": "mai@example.net",
  "email_verified": true
}
```

Nếu ID Token đã xác minh có `sub=00u8f2a1b9c7` nhưng UserInfo trả một `sub` khác, RP không được sử dụng email trong response đó để cập nhật tài khoản hiện tại.

## Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Dùng email làm primary key | Đổi email hoặc email được tái cấp có thể làm mất liên kết hoặc gán nhầm dữ liệu | Dùng internal account ID; lưu external identity bằng `(iss, sub)`. |
| Auto-link tài khoản chỉ vì email trùng | Kẻ tấn công có thể chiếm hoặc liên kết nhầm tài khoản | Yêu cầu người dùng chủ động linking, xác thực lại và xác minh cả hai phía theo chính sách. |
| Coi `email_verified=true` là danh tính pháp lý | Gán nhầm mức tin cậy cho một địa chỉ liên hệ | Hiểu claim đúng nghĩa: OP đã xác minh quyền kiểm soát email tại thời điểm xác minh. |
| Coi claim thiếu là `true` | Email chưa được xác minh vẫn được dùng cho chức năng nhạy cảm | Phân biệt true, false và absent; yêu cầu true khi policy cần. |
| Chỉ dùng `sub` mà không lưu `iss` | Hai issuer có thể cấp cùng chuỗi subject | Lưu cặp issuer/subject và xác minh issuer. |
| Ghép UserInfo chỉ theo email | Dữ liệu có thể đến từ subject khác | Kiểm tra UserInfo `sub` khớp ID Token `sub`. |
| Chuẩn hóa email quá mức | Hai địa chỉ khác nhau có thể bị gộp thành một | Dùng quy tắc chuẩn hóa rõ ràng, không áp dụng quy tắc alias riêng của provider cho mọi domain. |
| Dùng email domain làm bằng chứng membership | Email domain có thể không phản ánh quyền hiện tại trong tổ chức | Xác minh membership qua directory/IdP hoặc quy trình quản trị đáng tin cậy. |
| Dùng email làm yếu tố xác thực duy nhất cho recovery | Hộp thư bị chiếm quyền có thể dẫn đến chiếm tài khoản | Thêm kiểm soát recovery, rate limit, xác thực tăng cường và thông báo thay đổi. |

## Ví dụ tổng hợp

Một ứng dụng quản lý dự án cho phép đăng nhập bằng hai OP: OP của tổ chức và một OP cá nhân. Tài khoản nội bộ được tạo với `account_id` riêng.

1. Người dùng đăng nhập qua OP tổ chức. RP xác minh ID Token và nhận `iss=https://login.company.example`, `sub=emp-8421`, `email=mai@company.example`, `email_verified=true`.
2. RP tìm external identity theo cặp `(iss, sub)`. Nếu đã tồn tại, RP lấy account nội bộ tương ứng; nếu chưa, ứng dụng thực hiện quy trình tạo/link account theo chính sách.
3. Người dùng đổi email công việc sang địa chỉ mới. OP cập nhật claim email nhưng giữ subject. RP cập nhật thuộc tính liên hệ sau khi áp dụng quy trình xác minh, còn account ID và external identity không đổi.
4. Người dùng sau đó đăng nhập qua OP cá nhân với cùng email. Dù email giống nhau và provider trả `email_verified=true`, RP không tự động liên kết. Người dùng phải đăng nhập vào account hiện tại, chủ động chọn liên kết và hoàn tất xác minh.
5. RP kiểm tra cặp `(iss, sub)` mới chưa gắn với account khác rồi lưu liên kết và ghi audit event.

Nếu OP cá nhân trả `email_verified` thiếu hoặc `false`, RP không coi email là đã xác minh. Nếu UserInfo trả `sub` khác ID Token, RP từ chối response. Những quy tắc này giúp ứng dụng giữ ổn định danh tính trong khi email vẫn có thể thay đổi.

## Nguyên tắc ghi nhớ

- `email` là thuộc tính liên hệ có thể thay đổi; `email_verified` là khẳng định của OP về việc đã xác minh quyền kiểm soát email tại thời điểm xác minh.
- `email_verified=true` không chứng minh danh tính pháp lý, quyền hiện tại đối với hộp thư, tính duy nhất toàn cầu hoặc quyền truy cập tài nguyên.
- Claim `email_verified=false` và claim bị thiếu đều không đáp ứng chính sách yêu cầu email đã xác minh; không tự mặc định thiếu là true.
- Dùng cặp `(iss, sub)` làm khóa nhận diện external OIDC identity; ánh xạ nó sang internal account ID bất biến.
- Không tự động gộp hoặc liên kết tài khoản chỉ vì email trùng, kể cả khi email được đánh dấu verified.
- Chuẩn hóa email theo chính sách rõ ràng; không áp dụng quy tắc alias của một provider cho mọi domain.
- Xác minh ID Token/UserInfo trước khi sử dụng claim; UserInfo `sub` phải khớp ID Token `sub`.
- Khi email đổi hoặc dùng cho recovery, áp dụng xác minh, kiểm soát rủi ro và thông báo phù hợp; không để email quyết định quyền nghiệp vụ.
