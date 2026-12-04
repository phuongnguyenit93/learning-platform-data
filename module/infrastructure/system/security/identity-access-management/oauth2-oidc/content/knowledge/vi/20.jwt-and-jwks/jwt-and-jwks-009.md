# Profile access token JWT và claim theo hợp đồng

Một API cần biết access token do ai phát hành, được cấp cho API nào, đại diện cho chủ thể nào và cho phép thực hiện những hành động gì. Khi access token dùng định dạng JSON Web Token (JWT), các thông tin này được biểu diễn bằng những claim trong payload. Resource server chỉ có thể dựa vào chúng khi token tuân theo một profile rõ ràng và được xác minh đầy đủ.

Trong OAuth 2.0, access token là thông tin xác thực mà client gửi đến resource server để truy cập tài nguyên. OAuth không bắt buộc access token phải là JWT; authorization server cũng có thể cấp token opaque để resource server tra cứu hoặc introspect. Bài này tập trung vào access token dạng JWT theo profile dành cho OAuth 2.0, đặc biệt là RFC 9068, và cách hai phía thống nhất hợp đồng claim.

## 1. Access token JWT là gì?

JWT là một định dạng biểu diễn các claim dưới dạng JSON. Một JWT có thể được bảo vệ bằng chữ ký hoặc MAC thông qua JSON Web Signature (JWS), hoặc được mã hóa bằng JSON Web Encryption (JWE). Access token theo profile JWT thường được ký để resource server kiểm tra tính toàn vẹn và nguồn phát hành.

Một JWS compact có ba phần, ngăn cách bằng dấu chấm:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

- **Protected header** mô tả cách bảo vệ token, thường có `alg`, `kid` và `typ`.
- **Payload** chứa các claim như issuer, subject, audience, thời hạn và quyền.
- **Signature** cho phép bên nhận xác minh rằng header và payload không bị thay đổi kể từ khi được ký bằng khóa tương ứng.

Chữ ký không mã hóa payload. Người có token thường có thể giải mã Base64URL và đọc các claim mà không cần khóa. Vì vậy, không đưa mật khẩu, khóa bí mật, dữ liệu cá nhân không cần thiết hoặc thông tin nội bộ nhạy cảm vào payload chỉ vì token đã được ký.

Với profile access token JWT theo RFC 9068, protected header phải có `typ` nhận một trong hai giá trị `at+jwt` hoặc `application/at+jwt`. Giá trị này giúp resource server nhận diện loại token. Resource server vẫn phải kiểm tra chữ ký và toàn bộ claim theo hợp đồng; chỉ nhìn thấy `typ` không chứng minh token hợp lệ.

Ví dụ header minh họa:

```json
{
  "alg": "RS256",
  "kid": "signing-key-2026-02",
  "typ": "at+jwt"
}
```

`alg` phải thuộc danh sách thuật toán mà hệ thống cho phép. Không chấp nhận `alg: none`, không để token tự quyết định thuật toán được tin cậy và không suy ra độ tin cậy chỉ từ tên `kid`. `kid` là gợi ý để tìm khóa phù hợp trong JWKS của issuer đã được cấu hình tin cậy.

## 2. Các claim nền tảng của access token

RFC 9068 xác định các claim cốt lõi mà JWT access token phải có. Hợp đồng của hệ thống cần quy định thêm kiểu dữ liệu, ý nghĩa và cách API sử dụng từng claim.

| Claim | Ý nghĩa trong access token | Cách resource server sử dụng |
|---|---|---|
| `iss` | Issuer, định danh authorization server phát hành token | So khớp chính xác với issuer đã cấu hình tin cậy |
| `sub` | Subject, định danh chủ thể mà token đại diện | Xác định principal để áp dụng quyền và kiểm tra quyền sở hữu tài nguyên |
| `aud` | Audience, một hoặc nhiều resource server mà token được cấp cho | Xác nhận token được cấp cho chính API đang xử lý yêu cầu |
| `exp` | Thời điểm token hết hạn, tính bằng Unix time theo giây | Từ chối token đã hết hạn, có xét clock skew nhỏ theo chính sách |
| `iat` | Thời điểm token được phát hành, tính bằng Unix time theo giây | Phát hiện token có thời điểm phát hành bất hợp lý hoặc quá cũ theo chính sách |
| `jti` | Định danh duy nhất của token | Hỗ trợ truy vết, đối soát hoặc cơ chế chặn token khi hệ thống có lưu trạng thái |
| `client_id` | Định danh OAuth client đã yêu cầu token | Phân biệt ứng dụng gọi API và subject mà token đại diện |

Một số điểm cần thống nhất ngay trong hợp đồng:

- `iss` là định danh issuer chính xác, thường là URL HTTPS. Không tự chuẩn hóa khác đi khi so sánh nếu điều đó làm thay đổi giá trị đã cấu hình.
- `sub` phải có ý nghĩa ổn định trong phạm vi issuer. Với luồng có người dùng, đây thường là định danh người dùng; với luồng máy-với-máy, hợp đồng phải xác định rõ subject đại diện cho workload hoặc principal nào. Không mặc định `sub` luôn bằng `client_id`.
- `aud` phải xác định đúng API đích. Một token hợp lệ về chữ ký nhưng có audience của API khác vẫn phải bị từ chối. JWT cho phép `aud` là một chuỗi hoặc một mảng chuỗi; hai phía cần thống nhất dạng được phát hành và cách kiểm tra.
- `exp`, `iat` và `nbf` (nếu có) là thời điểm Unix tính bằng giây, không phải mili giây. Chính sách thời hạn nên ngắn tương ứng với mức độ nhạy cảm của API và khả năng làm mới token của client.
- `jti` giúp định danh một token, nhưng bản thân claim này không làm token mất hiệu lực. Muốn thu hồi ngay hoặc chống phát lại bằng `jti`, resource server cần một cơ chế trạng thái như denylist hoặc kho tra cứu có thời hạn.
- `client_id` không thay thế `sub`: một giá trị nhận diện ứng dụng OAuth, giá trị còn lại nhận diện chủ thể mà token đại diện.

## 3. Scope và claim mở rộng

Claim `scope` có thể xuất hiện để biểu diễn các quyền OAuth đã được cấp. Theo profile RFC 9068, nếu claim này xuất hiện thì giá trị phải là một chuỗi JSON gồm các scope phân tách bằng dấu cách, ví dụ:

```json
{
  "scope": "orders:read orders:cancel"
}
```

Resource server phải kiểm tra scope cần thiết cho từng thao tác. Có token hợp lệ không đồng nghĩa có đủ quyền: token chỉ có `orders:read` không được phép thực hiện thao tác hủy đơn hàng. Nếu token thiếu scope hoặc claim quyền bắt buộc, API nên trả về lỗi 403 sau khi đã xác thực token thành công.

Hệ thống có thể định nghĩa claim mở rộng cho tenant, nhóm, vai trò hoặc ngữ cảnh xác thực. Ví dụ:

```json
{
  "https://api.example.com/claims/tenant_id": "tenant-42",
  "https://api.example.com/claims/roles": ["order-reader"]
}
```

Claim mở rộng phải có tên tránh xung đột, kiểu dữ liệu cố định và ý nghĩa được mô tả trong hợp đồng. Nếu API cần một giá trị đơn, đừng lúc phát hành gửi chuỗi, lúc khác lại gửi mảng. Cũng cần quy định claim có bắt buộc hay không, giá trị vắng mặt được hiểu thế nào và phiên bản nào hỗ trợ claim đó.

Scope và role không phải hai khái niệm thay thế trực tiếp cho nhau. Scope thường mô tả hành động mà client được phép yêu cầu trên API; role thường mô tả vai trò hoặc nhóm quyền của principal trong một miền nghiệp vụ. Nếu API dùng cả hai, phải xác định rõ quy tắc kết hợp. Không nên tự động cấp mọi quyền của một role chỉ vì token chứa tên role đó.

Chỉ đưa claim mà resource server thực sự cần. Các trường như email, tên hiển thị, số điện thoại hoặc thông tin hồ sơ có thể làm tăng lượng dữ liệu cá nhân bị lộ khi token được ghi log, sao chép hoặc gửi nhầm. Nếu API chỉ cần một subject ID ổn định thì hãy dùng subject ID.

## 4. Ví dụ payload và hợp đồng claim

Payload dưới đây là ví dụ minh họa cho một access token được cấp để gọi API đơn hàng:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-8f31a2",
  "aud": ["https://api.example.com/orders"],
  "client_id": "web-storefront",
  "iat": 1796383000,
  "exp": 1796386600,
  "jti": "9b2b1f7d-2b8d-4a36-a0c7-5d37b49f19a2",
  "scope": "orders:read orders:cancel",
  "https://api.example.com/claims/tenant_id": "tenant-42"
}
```

Khi tiếp nhận token này, API đơn hàng cần xác minh ít nhất rằng issuer là `https://identity.example.com/`, audience chứa định danh API đơn hàng, token chưa hết hạn, thời điểm phát hành hợp lý và chữ ký hợp lệ theo khóa của issuer. Sau đó API mới sử dụng `sub`, `scope` và `tenant_id` đã được xác minh để quyết định yêu cầu có được phép hay không.

Một hợp đồng claim hữu ích nên mô tả các nội dung sau:

1. **Issuer và audience:** issuer nào được tin cậy, định danh audience của từng API và quy tắc khi token có nhiều audience.
2. **Subject và client:** `sub` đại diện cho người dùng, workload hay principal nào; `client_id` định danh ứng dụng nào; hai giá trị có thể thay đổi theo grant type ra sao.
3. **Claim bắt buộc và tùy chọn:** tên claim, kiểu JSON, định dạng, miền giá trị, tính bắt buộc và hành vi khi thiếu.
4. **Quyền:** quy ước đặt tên scope, role hoặc permission; thao tác API nào yêu cầu quyền nào; cách kết hợp nhiều quyền.
5. **Thời hạn:** đơn vị thời gian, TTL tối đa, clock skew và cách xử lý token quá cũ.
6. **Bảo vệ token:** thuật toán được phép, cách chọn khóa, `typ` mong đợi, nguồn JWKS tin cậy và quy trình luân chuyển khóa.
7. **Tương thích:** cách bổ sung claim, ngừng claim cũ và phối hợp phiên bản giữa authorization server với các resource server.

Ví dụ trên không phải token có thể dùng thật. Trong môi trường thực tế, giá trị `iss`, `aud`, tên claim riêng, thuật toán, thời hạn và scope phải được thay bằng hợp đồng đã thống nhất giữa các hệ thống.

## 5. Phân biệt access token với ID token

Access token và ID token đều có thể được biểu diễn bằng JWT, nhưng chúng phục vụ hai mục đích khác nhau:

| Tiêu chí | Access token JWT | ID token của OpenID Connect |
|---|---|---|
| Mục đích | Cấp quyền truy cập resource server | Cung cấp thông tin xác thực về người dùng cho OIDC client |
| Audience | API hoặc resource server | OIDC client có `client_id` tương ứng |
| Bên tiêu thụ chính | Resource server | OIDC client |
| Quyết định truy cập API | Dựa trên audience, scope và chính sách API | Không dùng ID token thay access token để gọi API |

Không suy luận rằng một JWT có `sub`, `iss` và `exp` thì có thể dùng ở mọi nơi. Resource server phải kiểm tra token theo đúng profile access token và audience của mình. Tương tự, OIDC client phải xác minh ID token theo quy tắc OIDC, bao gồm audience dành cho client và các kiểm tra liên quan như `nonce` khi luồng yêu cầu.

## 6. Resource server xác minh JWT và JWKS

JWKS (JSON Web Key Set) là tập hợp các JWK công khai mà issuer cung cấp để bên nhận xác minh chữ ký hoặc thực hiện thao tác mật mã được công bố. Với chữ ký bất đối xứng, authorization server giữ khóa riêng để ký; resource server lấy khóa công khai từ JWKS. Không đưa khóa riêng ký token vào JWKS công khai.

Một quy trình xác minh điển hình gồm các bước sau:

1. **Nhận token qua kênh phù hợp.** Với bearer token, client thường gửi `Authorization: Bearer <token>` qua HTTPS. Không ghi nguyên token vào log hoặc URL.
2. **Phân tích có giới hạn.** Kiểm tra định dạng, kích thước và cấu trúc JWT trước khi xử lý sâu. Không coi payload vừa giải mã là dữ liệu đáng tin.
3. **Kiểm tra loại token và thuật toán.** Yêu cầu `typ` đúng profile access token; chỉ chấp nhận thuật toán trong allowlist cấu hình sẵn. Từ chối `none` và các tổ hợp khóa/thuật toán không phù hợp.
4. **Chọn khóa từ issuer tin cậy.** Dùng `kid` để tìm JWK tương ứng trong JWKS đã cấu hình cho `iss`. Kiểm tra loại khóa, mục đích sử dụng và thuật toán phù hợp trước khi xác minh chữ ký.
5. **Xác minh chữ ký.** Chỉ sau khi chữ ký hợp lệ mới tiếp tục tin các claim trong payload. Không tự tải khóa từ URL tùy ý như `jku` do token cung cấp; việc đó có thể tạo lỗ hổng SSRF hoặc khiến API tin nhầm khóa.
6. **Kiểm tra claim chuẩn.** So khớp `iss`, xác nhận `aud` có API hiện tại, kiểm tra `exp`, `iat` và `nbf` nếu có. Chỉ áp dụng clock skew nhỏ, có giới hạn và đồng nhất giữa các dịch vụ.
7. **Áp dụng hợp đồng quyền.** Kiểm tra scope, tenant, subject và các claim mở rộng cần thiết cho thao tác. Kiểm tra quyền sở hữu tài nguyên ở cấp nghiệp vụ; scope rộng không tự chứng minh người gọi sở hữu một bản ghi cụ thể.
8. **Kiểm tra ràng buộc người gửi nếu có.** Nếu token dùng cơ chế sender-constrained như mTLS hoặc DPoP, xác minh bằng chứng tương ứng và claim `cnf` theo profile đã triển khai. Không bỏ qua bước này rồi xử lý token như bearer token thông thường.

Lỗi xác thực token thường dẫn đến 401. Token đã xác thực nhưng thiếu scope hoặc không đáp ứng chính sách truy cập thường dẫn đến 403. Thông báo trả về client nên đủ hữu ích để xử lý nhưng không tiết lộ chi tiết khóa, chữ ký hoặc cấu hình nội bộ.

## 7. Luân chuyển khóa và cache JWKS

Issuer có thể thay khóa ký theo chu kỳ hoặc khi cần ứng phó sự cố. Resource server cần có chính sách cache JWKS và cập nhật khóa rõ ràng:

- Cache JWKS trong thời gian hợp lý để tránh tải khóa ở mỗi request; chỉ lấy JWKS từ endpoint HTTPS đã cấu hình cho issuer.
- Khi gặp `kid` chưa biết, có thể làm mới JWKS một lần theo cơ chế có giới hạn tốc độ rồi thử xác minh lại. Không để mỗi token có `kid` lạ kích hoạt một lượt tải mạng không giới hạn.
- Khi luân chuyển khóa bình thường, issuer công bố khóa công khai mới trước khi dùng khóa riêng tương ứng để ký. Trong giai đoạn chuyển tiếp, JWKS có thể chứa cả khóa cũ và mới.
- Giữ khóa cũ đủ lâu để xác minh các token còn hiệu lực đã ký bằng khóa đó. Sau khi token hết hạn và thời gian lệch đồng hồ hợp lý trôi qua, issuer mới gỡ khóa cũ theo kế hoạch.
- Khi khóa bị lộ, phối hợp thu hồi khóa, vô hiệu hóa token liên quan và cập nhật cache khẩn cấp. Thời gian cache và TTL token ảnh hưởng trực tiếp đến thời gian một khóa cũ còn được chấp nhận.

JWT tự chứa giúp resource server xác minh mà không cần gọi issuer ở mỗi request, nhưng việc thu hồi tức thời khó hơn token opaque. `jti` chỉ hữu ích cho thu hồi nếu hệ thống kiểm tra nó với trạng thái bên ngoài. Các lựa chọn gồm TTL ngắn, denylist theo `jti`, introspection hoặc cơ chế thu hồi theo phiên/subject tùy yêu cầu. Cần cân bằng độ trễ, tính sẵn sàng và mức độ tức thời của việc thu hồi.

## 8. Những lỗi thiết kế thường gặp

- **Dùng chung một audience cho mọi API:** token bị phát hành quá rộng và một API có thể chấp nhận token vốn dành cho API khác. Hãy xác định audience theo resource server và kiểm tra chính xác.
- **Tin claim trước khi xác minh chữ ký:** kẻ tấn công có thể tự tạo payload với `role: admin` hoặc `tenant_id` tùy ý. Chỉ sử dụng claim sau khi toàn bộ bước xác minh thành công.
- **Nhầm `sub` với `client_id`:** hệ thống mất khả năng phân biệt người dùng/workload và ứng dụng OAuth đã yêu cầu token. Hãy quy định ý nghĩa riêng cho từng claim.
- **Coi role là quyền API:** role nghiệp vụ có thể quá rộng hoặc không phản ánh quyền đã consent/cấp cho client. Hãy xác định rõ chính sách ánh xạ role, scope và quyền tài nguyên.
- **Đưa dữ liệu nhạy cảm vào payload:** chữ ký không che giấu nội dung. Hãy giảm claim xuống mức tối thiểu cần thiết.
- **Chỉ kiểm tra chữ ký:** token vẫn có thể sai issuer, sai audience, hết hạn hoặc thiếu quyền. Chữ ký hợp lệ chỉ là một phần của xác minh.
- **Tải khóa theo URL do token chỉ định:** tạo đường đi cho SSRF và nguồn khóa không đáng tin. Hãy lấy JWKS từ cấu hình issuer tin cậy.
- **Cho rằng `jti` tự thu hồi token:** định danh duy nhất không tạo ra trạng thái thu hồi. Cần một cơ chế kiểm tra trạng thái nếu yêu cầu thu hồi tức thời.
- **Dùng ID token gọi API:** ID token dành cho OIDC client. API cần access token có audience và quyền dành cho chính API đó.

## 9. Checklist thiết kế và tích hợp

Trước khi đưa một profile access token JWT vào vận hành, nhóm phát triển nên xác nhận:

- [ ] Issuer, audience và chủ thể `sub` được định nghĩa rõ cho từng loại client và grant.
- [ ] Token tuân theo profile đã chọn, có `typ` access token và các claim bắt buộc.
- [ ] Kiểu dữ liệu, định dạng và ngữ nghĩa của scope cùng claim mở rộng được ghi thành hợp đồng.
- [ ] Resource server dùng allowlist thuật toán, JWKS tin cậy và kiểm tra chữ ký trước khi tin claim.
- [ ] API kiểm tra issuer, audience, thời hạn và quyền cho từng thao tác.
- [ ] TTL, clock skew, cache JWKS và quy trình luân chuyển khóa đã được thống nhất.
- [ ] Chính sách log không để lộ bearer token hoặc dữ liệu cá nhân không cần thiết.
- [ ] Yêu cầu thu hồi, sender constraint và xử lý khi issuer/JWKS tạm thời không truy cập được đã được xác định.

Một hợp đồng claim tốt giúp authorization server và resource server hiểu token theo cùng một cách. Nhờ đó, API có thể xác minh đúng nguồn phát hành, đúng đối tượng nhận, đúng chủ thể và đúng phạm vi quyền trước khi xử lý yêu cầu.
