# Đối chiếu `sub` giữa UserInfo và ID token

Trong OpenID Connect (OIDC), client có thể nhận ID token tại token endpoint rồi dùng access token để gọi UserInfo endpoint lấy thêm thông tin về người dùng. Hai phản hồi này phải nói về cùng một chủ thể. OIDC quy định claim `sub` trong UserInfo response **MUST** giống hệt claim `sub` trong ID token của cùng giao dịch xác thực. Nếu thiếu `sub` hoặc hai giá trị khác nhau, client không được sử dụng các claim UserInfo như dữ liệu của người đã đăng nhập.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Vai trò của ID token và UserInfo

OIDC bổ sung lớp xác thực người dùng trên OAuth 2.0. Trong Authorization Code Flow, client thường nhận ID token và access token sau khi đổi authorization code.

- **ID token** là JWT do OpenID Provider phát hành để client xác minh kết quả xác thực. Claim `sub` định danh chủ thể trong phạm vi issuer.
- **Access token** là thông tin xác thực được cấp để gọi một resource được bảo vệ, trong trường hợp này là UserInfo endpoint.
- **UserInfo endpoint** là protected resource trả về các claim về người dùng theo quyền được cấp và chính sách của OpenID Provider.

ID token và UserInfo response là hai nguồn dữ liệu có vai trò khác nhau. Client xác minh ID token để chấp nhận kết quả đăng nhập. Sau đó, client có thể lấy thêm thuộc tính hồ sơ từ UserInfo. Việc UserInfo trả về một email hoặc tên hiển thị giống với thông tin trong ID token không thay thế yêu cầu đối chiếu `sub`.

| Thành phần | Mục đích | Cách xác minh/sử dụng |
|---|---|---|
| ID token | Xác nhận kết quả xác thực OIDC cho client | Xác minh chữ ký, issuer, audience, thời hạn, nonce và các điều kiện OIDC khác; lấy `sub` đã xác minh. |
| Access token | Cho phép truy cập UserInfo endpoint | Gửi qua header `Authorization: Bearer`; không dùng ID token thay thế. |
| UserInfo response | Cung cấp thêm claim của cùng chủ thể | Yêu cầu có `sub`; so sánh chính xác với `sub` trong ID token trước khi dùng các claim khác. |

## 2. `sub` là định danh chủ thể trong phạm vi issuer

Claim `sub` (Subject Identifier) là định danh ổn định, không tái sử dụng trong phạm vi issuer theo quy tắc OIDC. Đây là định danh máy đọc được, không nhất thiết là tên đăng nhập, email, số điện thoại hoặc tên hiển thị.

Ví dụ ID token đã được xác minh có:

```json
{
  "iss": "https://login.example.test",
  "sub": "00u7a9b2c3d4e5f6g7h8",
  "aud": "planner-web",
  "exp": 1893456000,
  "iat": 1893452400
}
```

Ứng dụng dùng `sub` để nhận diện chủ thể trong issuer này. Định danh tài khoản OIDC nên được gắn với cặp `(iss, sub)`, vì cùng một chuỗi `sub` ở hai issuer khác nhau không mặc nhiên là cùng một người.

### Public và pairwise subject identifier

OpenID Provider có thể cấp public subject identifier hoặc pairwise subject identifier:

- **Public subject:** cùng một giá trị `sub` có thể được dùng cho nhiều client của cùng issuer, theo chính sách provider.
- **Pairwise subject:** provider tạo giá trị `sub` khác nhau cho các sector/client khác nhau nhằm hạn chế khả năng các ứng dụng liên kết hoạt động người dùng với nhau.

Vì vậy, hai ứng dụng khác nhau có thể nhận `sub` khác nhau cho cùng một người dùng. Điều này không làm thay đổi quy tắc trong một giao dịch OIDC: UserInfo response được gọi bằng access token gắn với client và chủ thể đó phải trả `sub` trùng chính xác với `sub` trong ID token mà client đã xác minh. Không so sánh `sub` giữa các client hoặc sector khác nhau để kết luận hai tài khoản là một.

## 3. Quy tắc bắt buộc của OIDC Core

OIDC Core, mục UserInfo Response Validation, quy định `sub` trong UserInfo response **MUST** giống hệt `sub` trong ID token. Đây là kiểm tra bắt buộc, không phải khuyến nghị tùy chọn.

Client phải áp dụng các quy tắc sau:

1. Xác minh ID token trước và lấy `sub` từ payload đã được xác minh.
2. Gọi UserInfo endpoint bằng access token của cùng giao dịch/client.
3. Kiểm tra UserInfo response có claim `sub`.
4. So sánh giá trị `sub` theo phép so sánh chuỗi chính xác, phân biệt chữ hoa/thường.
5. Chỉ sử dụng các claim UserInfo nếu `sub` khớp.
6. Nếu `sub` thiếu hoặc không khớp, loại bỏ toàn bộ UserInfo response và không gắn bất kỳ claim nào của response đó vào người dùng hiện tại.

Không chuẩn hóa hai giá trị trước khi so sánh. Không trim khoảng trắng, đổi chữ hoa/thường, giải mã, băm hoặc so sánh gần đúng. OIDC yêu cầu giá trị giống hệt; một phép biến đổi có thể làm hai subject khác nhau bị coi nhầm là một.

## 4. Quy trình đúng: xác minh ID token rồi gọi UserInfo

Quy trình phổ biến với Authorization Code Flow:

1. Client khởi tạo Authorization Code Flow với scope `openid` và các scope hồ sơ cần thiết; dùng PKCE theo loại client và thực hành bảo mật hiện hành.
2. OpenID Provider xác thực người dùng và trả authorization code qua redirect URI.
3. Client xác minh `state`, đổi code tại token endpoint và nhận ID token cùng access token.
4. Client xác minh ID token: chữ ký, `iss`, `aud`, thời hạn, `nonce` nếu có và các điều kiện OIDC khác.
5. Client lưu tạm `iss` và `sub` đã xác minh cho giao dịch hiện tại.
6. Client gọi UserInfo endpoint qua HTTPS bằng access token trong header Authorization.
7. Client kiểm tra cấu trúc response và yêu cầu có `sub`.
8. Client so sánh chính xác UserInfo `sub` với ID token `sub`.
9. Nếu khớp, client mới chấp nhận các claim được phép từ UserInfo và áp dụng chính sách cập nhật hồ sơ.
10. Nếu không khớp hoặc thiếu `sub`, client từ chối response, không cập nhật danh tính/hồ sơ và xử lý như một lỗi bảo mật hoặc lỗi tích hợp.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as OIDC client
    participant OP as OpenID Provider
    participant UI as UserInfo endpoint
    U->>C: Bắt đầu đăng nhập
    C->>OP: Authorization Code request (scope openid, PKCE)
    OP-->>C: Authorization code
    C->>OP: Đổi code + code_verifier
    OP-->>C: ID token + access token
    C->>C: Xác minh ID token và lấy (iss, sub)
    C->>UI: GET /userinfo với Bearer access token
    UI-->>C: UserInfo response chứa sub và claims
    C->>C: So khớp UserInfo.sub với ID token.sub
    alt sub giống hệt
        C->>C: Chấp nhận claims theo scope và chính sách
    else sub thiếu hoặc khác
        C->>C: Từ chối toàn bộ UserInfo response
    end
```

Điểm quan trọng là thứ tự. Không gọi UserInfo rồi dùng response đó để quyết định ID token nào cần tin. Danh tính chuẩn để đối chiếu phải đến từ ID token đã được xác minh của giao dịch hiện tại.

## 5. Gọi UserInfo endpoint đúng cách

Client lấy URL UserInfo từ metadata của OpenID Provider đã được tin cậy, thường qua OIDC Discovery. Kết nối phải dùng HTTPS và xác minh chứng thư cùng hostname. Access token được gửi trong header Authorization, ví dụ:

```http
GET /userinfo HTTP/1.1
Host: login.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Không đưa access token vào query string. Không ghi token vào log, analytics hoặc trace. Client chỉ gọi endpoint được lấy từ metadata của issuer đã cấu hình và xác minh; không lấy URL tùy ý từ dữ liệu do người dùng hoặc token chưa xác minh cung cấp.

UserInfo endpoint có thể trả JSON hoặc response được ký/mã hóa theo khả năng và cấu hình của provider. Nếu response được ký hoặc mã hóa, client phải xử lý theo OIDC và metadata tương ứng, xác minh chữ ký/giải mã theo cấu hình tin cậy trước khi sử dụng claim. Dù response ở định dạng nào, quy tắc đối chiếu `sub` vẫn áp dụng.

## 6. Ví dụ response hợp lệ

Giả sử ID token đã được xác minh có:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-7f31a2",
  "aud": "planner-web",
  "exp": 1893456000,
  "iat": 1893452400
}
```

UserInfo endpoint trả:

```json
{
  "sub": "user-7f31a2",
  "name": "Nguyen An",
  "given_name": "An",
  "family_name": "Nguyen",
  "email": "an@example.test",
  "email_verified": true,
  "picture": "https://images.example.test/profile/7f31a2.png"
}
```

Hai giá trị `sub` giống hệt nhau. Client có thể xem xét sử dụng các claim bổ sung theo scope đã được cấp và chính sách hồ sơ của ứng dụng. Điều này không có nghĩa mọi claim phải được ghi đè lên dữ liệu nội bộ; ứng dụng vẫn cần quy tắc nguồn dữ liệu có thẩm quyền, thời điểm cập nhật và sự đồng ý phù hợp.

## 7. Ví dụ response không hợp lệ

### `sub` khác nhau

ID token đã xác minh:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-7f31a2",
  "aud": "planner-web"
}
```

UserInfo response:

```json
{
  "sub": "user-91bd44",
  "name": "Nguyen An",
  "email": "an@example.test"
}
```

Client phải từ chối toàn bộ UserInfo response. Không được lấy `name` hoặc `email` từ response này rồi gắn vào phiên của `user-7f31a2`, dù email có vẻ đúng. Mismatch có thể chỉ ra token bị dùng sai ngữ cảnh, cache sai, lỗi cấu hình issuer/client, lỗi tích hợp provider hoặc một cuộc tấn công.

### Thiếu `sub`

```json
{
  "name": "Nguyen An",
  "email": "an@example.test"
}
```

Response này không đáp ứng yêu cầu UserInfo của OIDC vì thiếu `sub`. Client không thể chứng minh các claim thuộc cùng chủ thể với ID token, nên phải từ chối response.

### `sub` chỉ khác chữ hoa/thường

```json
// ID token
{ "sub": "User-7F31A2" }

// UserInfo
{ "sub": "user-7f31a2" }
```

Hai giá trị không giống hệt nhau. Client không được chuyển về chữ thường hoặc so sánh không phân biệt hoa/thường để chấp nhận response.

## 8. Vì sao không đối chiếu bằng email hoặc tên?

Email, tên hiển thị và số điện thoại là thuộc tính hồ sơ, không phải khóa liên kết OIDC thay thế `sub`.

- Email có thể thay đổi, được tái cấp cho người khác hoặc có thể chưa được xác minh.
- Tên hiển thị có thể trùng nhau và thường do người dùng tự thay đổi.
- Số điện thoại có thể được chuyển chủ hoặc thay đổi theo thời gian.
- Hai issuer khác nhau có thể trả cùng email cho hai chủ thể khác nhau.

Ứng dụng nên dùng `(iss, sub)` làm khóa định danh liên kết cho tài khoản OIDC. Nếu cần liên kết tài khoản theo email, phải có quy trình riêng để xác minh quyền sở hữu và xử lý xung đột; không tự động hợp nhất tài khoản chỉ vì email trong UserInfo khớp email nội bộ.

Claim `email_verified: true` có ý nghĩa theo issuer và chính sách của provider, nhưng không thay thế kiểm tra `sub`. Tương tự, việc UserInfo trả cùng `name` hoặc `picture` với dữ liệu cũ không chứng minh response thuộc đúng phiên.

## 9. Scope và giới hạn claim UserInfo

Scope OIDC quyết định nhóm claim mà client có thể yêu cầu. Ví dụ:

| Scope | Nhóm claim thường liên quan |
|---|---|
| `openid` | Bắt buộc để xác định request là OIDC; cho phép phát hành ID token. |
| `profile` | Các claim hồ sơ như `name`, `family_name`, `given_name`, `picture`, `locale` và các claim liên quan. |
| `email` | `email` và `email_verified`. |
| `address` | Claim `address`. |
| `phone` | `phone_number` và `phone_number_verified`. |

Việc yêu cầu scope không đảm bảo provider sẽ trả mọi claim. Người dùng có thể không consent một số quyền, dữ liệu có thể không tồn tại hoặc provider có chính sách giới hạn. Client phải xử lý claim vắng mặt một cách bình thường và không tự điền giá trị suy đoán.

`sub` là claim bắt buộc của UserInfo response theo OIDC, độc lập với việc client có yêu cầu scope `profile` hay `email` hay không. Client không được bỏ qua việc so khớp `sub` chỉ vì đang cần một claim hồ sơ cụ thể.

## 10. Xử lý khi `sub` mismatch

Khi UserInfo `sub` thiếu hoặc khác ID token `sub`, áp dụng fail-closed:

1. Không sử dụng bất kỳ claim nào trong response đó.
2. Không cập nhật tên, email, ảnh, tenant, vai trò hoặc thuộc tính tài khoản dựa trên response.
3. Không liên kết hoặc hợp nhất tài khoản dựa trên email hay thông tin hồ sơ trong response.
4. Ghi nhận lỗi bảo mật bằng mã sự kiện và request/correlation ID nội bộ; không ghi access token, ID token hoặc toàn bộ response nhạy cảm.
5. Kiểm tra access token có được phát hành bởi đúng issuer/client và được gửi đến đúng UserInfo endpoint hay không.
6. Kiểm tra cache token, cache UserInfo, ánh xạ phiên và việc đổi tài khoản trong cùng trình duyệt/thiết bị.
7. Xem xét lỗi cấu hình provider, sector identifier/pairwise subject hoặc lỗi tích hợp; không tự động bỏ qua mismatch để tiếp tục đăng nhập.
8. Nếu có dấu hiệu token bị dùng sai hoặc phiên bị trộn, dừng giao dịch, kết thúc phiên liên quan và điều tra theo quy trình ứng phó sự cố.

Không nhất thiết phải khóa tài khoản người dùng chỉ vì một mismatch đơn lẻ; có thể là lỗi tích hợp hoặc cache. Tuy nhiên, response phải bị từ chối và không được dùng làm dữ liệu danh tính cho phiên hiện tại.

## 11. Cache và trạng thái tài khoản

UserInfo có thể được cache để giảm số lần gọi endpoint, nhưng cache phải gắn với đúng ngữ cảnh xác thực. Không cache chỉ theo email hoặc tên hiển thị. Khóa cache nên gắn với issuer, subject và các yếu tố cần thiết của client/tenant theo mô hình hệ thống.

Các nguyên tắc:

- Không dùng cache UserInfo của tài khoản trước sau khi người dùng chuyển tài khoản.
- Xóa hoặc cô lập cache khi logout, đổi issuer, đổi tenant hoặc liên kết lại danh tính.
- Xem xét thời hạn cache theo độ nhạy và độ thay đổi của claim.
- Không coi dữ liệu hồ sơ cache là bằng chứng rằng access token hiện tại còn hiệu lực.
- Không dùng UserInfo thay cho kiểm tra quyền API; scope và quyền tài nguyên vẫn phải được Resource Server thực thi.

Nếu UserInfo response mới có `sub` khác cache key, không cập nhật cache bằng response đó. Ghi nhận mismatch và yêu cầu xác minh lại giao dịch theo chính sách.

## 12. Ma trận kiểm thử

| Ca kiểm thử | ID token `sub` | UserInfo `sub` | Kết quả mong đợi |
|---|---|---|---|
| 1. Khớp chính xác | `user-a` | `user-a` | Chấp nhận response nếu các kiểm tra khác đạt. |
| 2. Khác chủ thể | `user-a` | `user-b` | Từ chối toàn bộ UserInfo response. |
| 3. UserInfo thiếu `sub` | `user-a` | Không có | Từ chối response. |
| 4. Khác chữ hoa/thường | `User-A` | `user-a` | Từ chối; không chuẩn hóa. |
| 5. Có khoảng trắng khác | `user-a` | `user-a ` | Từ chối; không trim để ép khớp. |
| 6. Email giống nhưng `sub` khác | `user-a` | `user-b`, email giống | Từ chối; email không thay thế subject. |
| 7. ID token chưa xác minh | Chưa đáng tin | `user-a` | Không gọi hoặc không chấp nhận UserInfo trước khi xác minh ID token. |
| 8. Access token thuộc giao dịch/tài khoản khác | `user-a` | `user-b` | Từ chối; điều tra token/phiên bị trộn. |
| 9. UserInfo response ký số hợp lệ, `sub` khác | `user-a` | `user-b` | Vẫn từ chối do mismatch; chữ ký hợp lệ không thay thế đối chiếu subject. |
| 10. Pairwise subject ở client khác | Subject của client A | Subject của client B | Không so sánh chéo client; mỗi giao dịch phải so khớp ID token và UserInfo của cùng client/issuer context. |

## 13. Những lỗi triển khai thường gặp

- **Chỉ xác minh chữ ký ID token rồi tin UserInfo bất kỳ:** cần so khớp `sub` trước khi dùng claim UserInfo.
- **Gọi UserInfo bằng ID token:** UserInfo endpoint được gọi bằng access token theo OIDC.
- **Dùng email làm khóa định danh:** email là thuộc tính có thể thay đổi; dùng `(iss, sub)` để liên kết danh tính OIDC.
- **Bỏ qua `sub` nếu các claim hồ sơ trông hợp lý:** OIDC yêu cầu `sub` và so khớp chính xác.
- **So sánh `sub` không phân biệt hoa/thường:** có thể gộp hai subject khác nhau.
- **Tự trim hoặc chuẩn hóa `sub`:** làm sai yêu cầu giống hệt của OIDC.
- **Dùng `sub` của client khác để so sánh:** pairwise subject có thể khác theo client/sector.
- **Dùng UserInfo để quyết định quyền API:** UserInfo cung cấp claim hồ sơ; API vẫn cần access token và kiểm tra quyền riêng.
- **Cache theo email:** có thể trộn hồ sơ khi email đổi hoặc trùng.
- **Bỏ qua mismatch như lỗi hiển thị:** mismatch là lỗi ràng buộc danh tính, cần từ chối response và điều tra.

## 14. Ghi nhớ

OIDC yêu cầu `sub` trong UserInfo response phải giống hệt `sub` trong ID token của cùng giao dịch. Client cần xác minh ID token trước, gọi UserInfo bằng access token qua HTTPS, kiểm tra response có `sub` và so sánh chính xác trước khi sử dụng các claim khác. Nếu `sub` thiếu hoặc khác, phải từ chối toàn bộ UserInfo response; không dùng email, tên hoặc số điện thoại để thay thế phép kiểm tra. Dùng cặp `(iss, sub)` để liên kết tài khoản OIDC và lưu ý pairwise subject có thể khác giữa các client/sector. UserInfo bổ sung dữ liệu hồ sơ, không thay thế xác thực ID token hoặc phân quyền API.

## Tài liệu chuẩn tham khảo

- OpenID Connect Core 1.0 — mục 5.3 UserInfo Endpoint và 5.3.2 UserInfo Response Validation.
- OpenID Connect Core 1.0 — mục 2 ID Token và Subject Identifier.
- OpenID Connect Discovery 1.0 — metadata và `userinfo_endpoint`.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
