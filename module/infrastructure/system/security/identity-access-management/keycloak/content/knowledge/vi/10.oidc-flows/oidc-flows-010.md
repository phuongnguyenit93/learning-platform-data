# Userinfo và phân biệt với dữ liệu giải mã từ token

Giải mã một JWT chỉ cho biết chuỗi token đang chứa những dữ liệu nào. UserInfo là một yêu cầu tới endpoint của nhà cung cấp danh tính để lấy thông tin chủ thể theo access token và cấu hình hiện hành. Hai cách lấy dữ liệu này khác nhau về nguồn, thời điểm, điều kiện truy cập và cách thiết lập niềm tin.

Trong Keycloak, UserInfo hữu ích khi ứng dụng cần thông tin hồ sơ được cho phép mà không muốn đưa mọi trường vào mọi token. Tuy nhiên, gọi UserInfo thành công không thay thế toàn bộ kiểm tra token hoặc quyền tại API, và cũng không có nghĩa dữ liệu luôn mới tức thì từ mọi nguồn ngoài.

Bài học thuộc chương **Luồng OIDC**, giúp phân biệt việc giải mã, xác minh token và gọi UserInfo trong nhiều kiến trúc ứng dụng. Nội dung không phụ thuộc ngôn ngữ hay framework bảo mật.

## 1. Ba thao tác khác nhau

| Thao tác | Đầu vào | Kết quả | Điều nó không tự chứng minh |
|---|---|---|---|
| Giải mã JWT | Một chuỗi có định dạng JWT | Header/payload có thể đọc được | Chữ ký đúng, token còn hạn, đúng issuer/audience |
| Xác minh token | Token và cấu hình tin cậy | Claim đã vượt qua các kiểm tra phù hợp | Chủ thể được phép thao tác mọi tài nguyên |
| Gọi UserInfo | Access token phù hợp và endpoint tin cậy | Thông tin chủ thể theo scope/mapper | Mọi quyền API, mọi dữ liệu hồ sơ hoặc mọi phiên đều còn hiệu lực theo cùng một nghĩa |

Một ứng dụng an toàn cần xác định mình đang thực hiện thao tác nào. Tên hàm `decodeToken` hoặc `getUser` trong thư viện không đủ để biết dữ liệu đã được kiểm tra tới đâu; phải đọc hợp đồng của thư viện.

## 2. Giải mã JWT thực sự làm gì?

Trong cấu trúc JWT được ký thường gặp, header và payload được mã hóa Base64URL để truyền tải. Chúng có thể được đọc mà chưa xác minh chữ ký.

Ví dụ payload minh họa:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-subject",
  "aud": "course-api",
  "exp": 1800000300,
  "name": "Nguyễn An",
  "email": "an@example.com"
}
```

Việc một bộ giải mã trả về object trên không chứng minh các field do Keycloak phát hành. Một chuỗi bị thay đổi vẫn có thể là JSON hợp lệ và vẫn giải mã được, trong khi chữ ký không còn hợp lệ.

### 2.1. Payload có thể cũ nhưng vẫn được ký đúng

Ngay cả khi chữ ký đúng, dữ liệu trong JWT là dữ liệu được phát ở thời điểm tạo token. Người dùng đổi tên sau đó không làm token cũ tự cập nhật.

### 2.2. Không phải mọi access token là hợp đồng JWT cho client

Keycloak thường phát JWT trong cấu hình phổ biến. Tuy nhiên, OAuth nói chung không đòi hỏi client phải giải mã access token, và các chế độ token đặc thù có thể thay đổi lượng claim nhìn thấy.

Client nên dùng token theo hợp đồng. Không xây ứng dụng dựa vào một claim nội bộ chỉ vì hôm nay có thể đọc được nó.

### 2.3. Giải mã không tạo bí mật

JWT chỉ ký không mặc định được mã hóa. Bên giữ token có thể đọc payload trong cấu hình đó. Không đưa password, client secret, OTP seed hoặc dữ liệu không cần thiết vào claim.

## 3. Xác minh token bổ sung những kiểm tra nào?

Bên sử dụng token cần các kiểm tra phù hợp với loại token và mục đích, thường gồm:

- Chữ ký và thuật toán theo cấu hình tin cậy.
- Issuer mong đợi.
- Audience mong đợi.
- Thời hạn và các ràng buộc thời gian liên quan.
- Loại token/luồng đang dùng theo hợp đồng.
- Các ràng buộc giao dịch OIDC khi xác minh ID token, như nonce nếu đã được yêu cầu.

API nhận access token và OIDC client xác minh ID token có trách nhiệm khác nhau. Không chỉ viết một hàm `verifyAnyJwt` rồi chấp nhận mọi JWT cùng realm cho mọi mục đích.

### 3.1. Niềm tin phải có trước khi đọc token

Issuer và nguồn khóa xác minh phải xuất phát từ cấu hình/metadata tin cậy theo kiến trúc. Không dùng một URL bất kỳ trong token chưa xác minh để quyết định máy chủ nào được tin hoặc nơi tải khóa.

Thư viện cần xử lý vòng đời khóa và cache đúng, nhưng không vì thế chấp nhận một thuật toán tùy ý do người gửi chọn.

### 3.2. Token hợp lệ vẫn cần phân quyền

Một access token hợp lệ cho `course-api` có thể chỉ cho phép đọc. API phải kiểm tra role, scope hoặc permission và điều kiện tenant/tài nguyên trước khi cho sửa.

Xác minh token là bước xác lập đầu vào đáng tin theo hợp đồng, không phải quyết định cuối cùng cho mọi hành động.

## 4. UserInfo là một endpoint giao thức

UserInfo trả thông tin về chủ thể theo access token và phạm vi được phép. Endpoint thường được công bố trong metadata OIDC bằng thuộc tính `userinfo_endpoint`.

Ví dụ discovery của một realm:

```text
https://sso.example.com/realms/learning/.well-known/openid-configuration
```

URL thực tế phụ thuộc hostname và context path triển khai. Dùng issuer đã cấu hình tin cậy và cơ chế discovery của thư viện, không nhận địa chỉ UserInfo tùy ý từ tham số người dùng.

Nếu gửi bearer token tới một endpoint do người khác điều khiển, token có thể bị lộ ngay cả khi request dùng HTTPS. HTTPS bảo vệ kênh tới đích được chọn, không làm một đích tùy ý trở nên đáng tin.

## 5. Gọi UserInfo đúng cách

Hình dạng yêu cầu thường gặp:

```http
GET /realms/learning/protocol/openid-connect/userinfo HTTP/1.1
Host: sso.example.com
Authorization: Bearer <user-access-token>
Accept: application/json
```

Dùng access token phù hợp với OIDC và scope/cấu hình liên quan. Không dùng ID token, refresh token hoặc management token thay thế chỉ vì chúng cũng là chuỗi credential.

Không đưa access token vào query string. Tránh ghi header Authorization vào log của proxy, ứng dụng hoặc công cụ theo dõi.

### 5.1. Ví dụ phản hồi

```json
{
  "sub": "opaque-subject",
  "name": "Nguyễn An",
  "preferred_username": "an",
  "email": "an@example.com",
  "email_verified": true,
  "preferred_language": "vi"
}
```

Đây là ví dụ, không phải tập claim mặc định bắt buộc của mọi realm. Ngoài `sub` theo hợp đồng UserInfo, các trường hồ sơ có thể không có nếu nguồn không chứa dữ liệu hoặc cấu hình không cho phát.

### 5.2. Không xin thêm quyền chỉ bằng tham số UserInfo

UserInfo không phải nơi client tự mở rộng phạm vi đã được cấp bằng cách thêm một chuỗi như `scope=email` vào URL. Tập dữ liệu trả về phải theo token, scope và cấu hình giao thức tương ứng.

Nếu ứng dụng cần phạm vi mới, phải thiết kế yêu cầu cấp phép phù hợp và xử lý consent/chính sách liên quan. Không coi một request hồ sơ là quyền tự chọn mọi trường.

### 5.3. JSON và phản hồi được ký

UserInfo thường trả JSON qua HTTPS; triển khai cũng có thể dùng dạng phản hồi ký hoặc mã hóa khi được hỗ trợ và cấu hình. Client phải biết dạng phản hồi đã thỏa thuận.

Không cố giải mã JSON thông thường như JWT. Nếu nhận dạng JWT được ký, phải xác minh theo hợp đồng của phản hồi đó trước khi sử dụng, thay vì chỉ giải mã payload.

## 6. Đối chiếu subject với kết quả đăng nhập

Khi dùng UserInfo trong ngữ cảnh đăng nhập OIDC, `sub` trong phản hồi phải khớp subject của ID token tương ứng trước khi client dùng dữ liệu đó cho phiên.

```text
ID token đã xác minh: sub = subject-A
UserInfo:             sub = subject-A
→ đúng điều kiện subject để tiếp tục xử lý hồ sơ

ID token đã xác minh: sub = subject-A
UserInfo:             sub = subject-B
→ không ghép dữ liệu vào phiên A
```

Đừng đối chiếu bằng email để bỏ qua sai khác subject. Email có thể thay đổi, không có hoặc được tái sử dụng.

### 6.1. Subject là giá trị opaque

Không tự chuyển chữ hoa/thường, cắt chuỗi hoặc suy đoán ý nghĩa của subject. So sánh theo quy tắc giao thức và thư viện.

Không mặc định `sub` luôn bằng user-id trong Admin API hoặc giống nhau giữa mọi client. Cấu hình subject có thể tạo biểu diễn theo client, nên việc đối chiếu phải đúng ngữ cảnh.

### 6.2. UserInfo không nhất thiết có mọi field của ID token

Một phản hồi JSON UserInfo không cần có hình dạng giống ID token. Không mặc định nó luôn có `iss`, `aud`, `exp` hoặc nonce như một ID token.

Issuer tin cậy và quan hệ giao dịch phải được xác lập từ cấu hình OIDC, kết quả đăng nhập đã xác minh và endpoint đang gọi. Đừng yêu cầu ứng dụng tìm một claim không thuộc hợp đồng rồi tự bỏ qua toàn bộ kiểm tra khác khi không thấy.

## 7. Mapper và client scope quyết định dữ liệu trả về

Một mapper có thể được bật cho access token, ID token và UserInfo riêng biệt theo khả năng của phiên bản.

Ví dụ:

| Claim | Access token | ID token | UserInfo |
|---|---|---|---|
| `preferred_language` | Không nếu API không cần | Có theo nhu cầu client | Có |
| `organization.department_code` | Có nếu API cần | Theo chính sách | Theo chính sách |
| Role API | Theo mapper và phạm vi | Không mặc định cần | Không mặc định cần |

Bảng là thiết kế minh họa, không phải mặc định của Keycloak.

### 7.1. Có trong token không đồng nghĩa có trong UserInfo

Nếu mapper không phát vào UserInfo, endpoint có thể không trả claim dù access token hoặc ID token đã có. Ngược lại, một claim UserInfo không bắt buộc phải được đặt sẵn trong access token.

### 7.2. Scope phải được áp dụng

Kiểm tra:

- Scope đã được gắn đúng client chưa?
- Là default hay optional?
- Optional scope có được yêu cầu không?
- Người dùng có đủ điều kiện áp dụng scope khi có role mapping liên quan không?
- Mapper có nguồn và loại dữ liệu đúng không?

Yêu cầu `openid profile email` không đảm bảo mọi thuộc tính hồ sơ đều được phát. Nguồn, mapper và chính sách còn quyết định kết quả.

### 7.3. Nguồn dữ liệu vẫn phải có thẩm quyền

UserInfo do Keycloak trả về không tự biến một thuộc tính tự khai thành tư cách tổ chức đã được cấp. Nếu người dùng tự sửa `tenant_id`, một mapper có thể phát giá trị đó ra endpoint đúng cấu hình nhưng ứng dụng vẫn không nên tin nó như bằng chứng membership đã được phê duyệt.

Tương tự, `email_verified` cần đi từ cơ chế xác minh và nguồn được tin theo chính sách, không phải một field tùy ý người dùng ghi.

## 8. Độ mới: UserInfo có thể khác token mà không phải lỗi

Ví dụ:

```text
09:00  Token được phát với name = Nguyễn An
09:05  Người dùng đổi tên hiển thị thành An Nguyễn
09:06  Ứng dụng đọc payload token cũ
09:07  Ứng dụng gọi UserInfo
09:08  Ứng dụng nhận token mới theo luồng phù hợp
```

Payload token cũ vẫn giữ giá trị lúc 09:00. UserInfo có thể đọc dữ liệu theo nguồn và mapper tại thời điểm gọi, còn token mới phản ánh lần phát mới.

Tuy nhiên, không nên hứa UserInfo luôn là dữ liệu thời gian thực tuyệt đối:

- Keycloak hoặc provider có thể dùng cache.
- Nguồn ngoài có chu kỳ đồng bộ.
- Mapper có thể lấy dữ liệu gắn với phiên hoặc nguồn đặc thù.
- Ứng dụng có thể cache phản hồi UserInfo.

Cần kiểm thử yêu cầu về độ mới với cấu hình thực tế. Khác biệt thời điểm là một nguyên nhân cần xem xét, không phải lý do mặc định chọn giá trị bất kỳ thuận tiện hơn.

### 8.1. Với thông tin hiển thị

Tên hoặc ngôn ngữ có thể cho phép cập nhật chậm theo chính sách sản phẩm. Ứng dụng cần biết dữ liệu đang lấy từ token, UserInfo hay bản sao trong cơ sở dữ liệu.

### 8.2. Với thông tin ảnh hưởng quyền

Nếu thông tin tổ chức hay cấp phê duyệt thay đổi, độ trễ có thể dẫn đến truy cập ngoài dự kiến. Không dùng UserInfo như một lời hứa thu hồi quyền tức thì nếu chưa thiết kế và kiểm chứng cơ chế đó.

## 9. UserInfo không phải introspection

| Thành phần | Mục tiêu chính | Ví dụ dữ liệu |
|---|---|---|
| UserInfo | Thông tin chủ thể theo hợp đồng OIDC | `sub`, tên, email, claim hồ sơ được phép |
| Introspection | Trạng thái và metadata token theo endpoint/cấu hình | Trạng thái active và dữ liệu liên quan được phép trả |
| JWT verification tại chỗ | Kiểm tra token theo cấu hình tin cậy | Chữ ký, issuer, audience, thời hạn |

Một phản hồi UserInfo thành công không nên được dùng để bỏ qua audience của access token tại API. API cần bảo đảm token dùng cho chính tài nguyên của mình.

Tương tự, `active: true` từ introspection không tự cho biết người dùng được sửa mọi khóa học. Trạng thái token và quyết định quyền tài nguyên là hai lớp khác nhau.

Việc gọi endpoint nào trên mỗi request phải theo kiến trúc token và yêu cầu độ mới, không phải vì endpoint đó có tên nghe giống `kiểm tra người dùng`.

## 10. UserInfo không phải cơ chế làm mới phiên

Gọi UserInfo không tự:

- Gia hạn access token.
- Cấp một refresh token mới.
- Thực hiện lại MFA.
- Chứng minh người dùng vừa tương tác với trình duyệt.
- Kết thúc hoặc đồng bộ mọi phiên ứng dụng.

Nếu access token hết hạn, cần dùng luồng refresh hoặc xác thực lại phù hợp. Không tiếp tục gọi UserInfo vô hạn rồi coi một phản hồi lỗi là lý do nới thời hạn cục bộ.

Với logout hoặc thu hồi tài khoản, hành vi UserInfo phụ thuộc kiểm tra endpoint và trạng thái của triển khai. Không suy ra từ kết quả ở UserInfo rằng mọi API xác minh JWT tại chỗ cũng có cùng độ trễ và cùng quyết định.

## 11. Chọn cách lấy dữ liệu theo nhu cầu

| Nhu cầu | Cách tiếp cận phù hợp |
|---|---|
| Xác nhận kết quả đăng nhập cho OIDC client | Xác minh ID token và giao dịch theo thư viện |
| API quyết định truy cập | Xác minh access token hoặc cơ chế được thiết kế, rồi kiểm tra quyền tài nguyên |
| Hiển thị hồ sơ tối thiểu đã có trong ID token | Dùng claim sau xác minh theo hợp đồng |
| Lấy thêm thông tin hồ sơ được cấp phép | Gọi UserInfo đúng endpoint/token và đối chiếu subject |
| Tìm hiểu token đang chứa gì khi debug | Giải mã trong công cụ kiểm soát, đánh dấu dữ liệu chưa xác minh |
| Kiểm tra trạng thái token trực tuyến | Dùng introspection nếu kiến trúc hỗ trợ và yêu cầu |
| Quản trị đầy đủ hồ sơ người dùng | Dùng cơ chế quản trị có phân quyền; UserInfo không thay Admin API |

Không nên thêm gọi UserInfo vào mọi request chỉ vì ứng dụng có thể gọi. Mỗi cuộc gọi tạo phụ thuộc mạng, tải lên IAM và thêm một nơi xử lý dữ liệu cá nhân.

Ngược lại, không cố nhét toàn bộ hồ sơ vào access token chỉ để tránh mọi truy vấn. Cần cân bằng dữ liệu tối thiểu, độ mới, kích thước token và tính sẵn sàng theo nhu cầu thật.

## 12. Cache UserInfo có kiểm soát

Nếu cache phản hồi, cần xác định:

- Dữ liệu nào được cache và trong bao lâu?
- Khóa cache gắn với issuer, client, subject và phạm vi chia sẻ nào?
- Làm gì khi người dùng logout, đổi hồ sơ hoặc thu hồi chấp thuận?
- Có chia sẻ cache giữa các tenant hoặc ứng dụng không?
- Ứng dụng xử lý khi token hết hạn nhưng hồ sơ cache vẫn còn thế nào?

Không cache theo email làm khóa duy nhất. Email thay đổi hoặc được tái sử dụng có thể khiến dữ liệu gắn nhầm người.

Dữ liệu hồ sơ cache không phải bằng chứng truy cập mới. Một object `userInfo` còn nằm trong bộ nhớ không cho phép ứng dụng bỏ qua trạng thái xác thực hoặc quyền cần kiểm tra cho yêu cầu hiện tại.

## 13. Browser, backend và ranh giới gửi token

### 13.1. Gọi từ trình duyệt

SPA có thể cần CORS được cấu hình phù hợp với origin thật. Khi lỗi CORS, kiểm tra endpoint và origin; không mở mọi origin hoặc thêm client secret vào frontend để thử sửa.

Token nằm trong ranh giới JavaScript nên cần thiết kế phòng chống XSS và quản lý vòng đời token phù hợp.

### 13.2. Gọi từ backend/BFF

Backend có thể giữ token và gọi UserInfo phía máy chủ, sau đó chỉ trả dữ liệu cần thiết cho frontend. Backend vẫn phải xác định đúng phiên và không tạo endpoint cho phép người dùng tùy ý yêu cầu gửi token tới một URL bên ngoài.

Không trả nguyên mọi claim nội bộ chỉ vì UserInfo đã trả chúng. BFF có thể có hợp đồng dữ liệu riêng, tối thiểu hơn với giao diện.

### 13.3. Danh tính máy

Token client credentials không tương đương một lần đăng nhập người dùng cuối. Không dựa vào một phản hồi có field giống hồ sơ để gán hành động máy thành hành động của một con người.

Chọn cách định danh và kiểm toán phù hợp với luồng thực sự đã cấp token.

## 14. Xử lý lỗi mà không bỏ kiểm tra

| Hiện tượng | Điểm cần xem |
|---|---|
| UserInfo từ chối token | Thời hạn, loại token, issuer, trạng thái và scope/cấu hình OIDC |
| Thiếu email hoặc tên | Dữ liệu nguồn, client scope, consent khi dùng và cờ UserInfo của mapper |
| Nhận HTML thay JSON | Sai endpoint, proxy hoặc đang truy cập trang đăng nhập thay endpoint giao thức |
| Browser lỗi CORS | Origin và cấu hình truy cập tương ứng |
| UserInfo có sub khác ID token | Không ghép hồ sơ; điều tra token/giao dịch bị nhầm |
| Token giải mã được nhưng xác minh thất bại | Không dùng payload để tiếp tục như dữ liệu tin cậy |
| UserInfo 200 nhưng API 403 | Kiểm tra audience và quyền tài nguyên; hai endpoint có trách nhiệm khác nhau |
| UserInfo khác dữ liệu UI | Thời điểm, nguồn và cache riêng của ứng dụng |

Mã HTTP và lỗi cụ thể có thể khác theo tình huống/phiên bản. Không suy ra duy nhất một nguyên nhân từ một mã lỗi.

Nếu UserInfo thất bại, không khắc phục bằng cách tin payload chưa xác minh. Sản phẩm có thể dùng dữ liệu đã xác minh/cached cho phần hiển thị theo chính sách, nhưng không được tự suy ra quyền cao hơn hoặc coi việc lấy hồ sơ đã thành công.

## 15. Quy trình kiểm tra end-to-end

1. Xác nhận issuer, client, người dùng và endpoint từ cấu hình tin cậy.
2. Hoàn tất một lần đăng nhập OIDC bằng thư viện phù hợp.
3. Phân biệt access token và ID token, ghi thời điểm phát bằng metadata cần thiết.
4. Xác minh ID token theo giao dịch trước khi tạo quan hệ danh tính.
5. Giải mã token trong môi trường kiểm soát để quan sát, không coi bước này là xác minh.
6. Gọi UserInfo bằng đúng access token.
7. Đối chiếu `sub` với ID token tương ứng.
8. So sánh mapper và các đích phát với claim quan sát được.
9. Thay đổi một thuộc tính thử nghiệm và kiểm tra token cũ, UserInfo, token mới.
10. Thử API bằng token đúng và token sai audience để tách hồ sơ khỏi quyền truy cập.

Chỉ lưu bằng chứng tối thiểu, không chép toàn bộ token thật vào biên bản. Các mã định danh và claim được chọn cũng cần nằm trong phạm vi công cụ được bảo vệ.

## 16. Bài thực hành

Tạo một thuộc tính không nhạy cảm như `preferred_language` và mapper cho client thử nghiệm:

```text
ID token: bật theo nhu cầu bài thực hành
Access token: tắt
UserInfo: bật
```

Sau đó:

1. Đăng nhập và quan sát claim không bắt buộc phải nằm trong access token.
2. Gọi UserInfo và đối chiếu subject với ID token.
3. Đổi ngôn ngữ, so sánh với token cũ và lần lấy dữ liệu mới theo cấu hình thực tế.
4. Tắt đích UserInfo của mapper rồi phát token/giao dịch mới phù hợp để quan sát thay đổi.
5. Thử trường hợp token hết hạn hoặc không đúng ngữ cảnh theo môi trường kiểm soát.
6. Kiểm tra ứng dụng không dùng UserInfo như một quyết định được sửa mọi tài nguyên.

Kết quả cần đạt là phân biệt được dữ liệu đọc từ chuỗi token, claim đã qua xác minh và hồ sơ trả từ endpoint tin cậy. Chỉ khi hiểu nguồn, thời điểm và giới hạn của từng kết quả, ứng dụng mới có thể dùng UserInfo để bổ sung dữ liệu mà vẫn giữ đúng ranh giới xác thực và phân quyền.