# Giới hạn dữ liệu cá nhân trong thông báo và URL

## Mục tiêu và bối cảnh

Trong chương **Đăng ký và khôi phục**, Keycloak xử lý những luồng có nhiều dữ liệu nhạy cảm: đăng ký, xác minh email, quên mật khẩu, thay đổi địa chỉ liên hệ và tiếp tục đăng nhập sau một hành động. Thông báo và URL giúp người dùng hoàn thành các bước đó, nhưng cũng có thể tiết lộ địa chỉ email, sự tồn tại của tài khoản, tenant hoặc một liên kết có quyền thực hiện hành động.

Giới hạn dữ liệu cá nhân không có nghĩa là bỏ mọi thông tin khỏi giao diện. Mục tiêu là cung cấp đủ dữ liệu cho đúng người, đúng bước, đồng thời tránh đưa dữ liệu vào những nơi bị sao chép rộng như lịch sử trình duyệt, access log, công cụ phân tích, tiêu đề email và ảnh chụp hỗ trợ.

Bài học áp dụng cho Keycloak như nền tảng quản lý danh tính tập trung sử dụng OIDC/SAML, nhiều realm và nhiều ứng dụng. Nội dung không gắn với một ngôn ngữ hoặc framework cụ thể.

Sau bài học, người học có thể:

- Phân biệt dữ liệu cần thiết cho giao thức với dữ liệu cá nhân do ứng dụng tự thêm vào.
- Thiết kế thông báo không vô tình xác nhận sự tồn tại hoặc tình trạng nhạy cảm của tài khoản.
- Nhận diện những đường rò rỉ từ URL, token, callback, log và dịch vụ bên thứ ba.
- Giảm dữ liệu trong email, màn hình xác thực, claim và thuộc tính giao thức.
- Kiểm thử trên toàn chuỗi Keycloak, proxy, ứng dụng và công cụ vận hành.

## 1. Xác định dữ liệu cần bảo vệ

Email, số điện thoại và tên đầy đủ là dữ liệu cá nhân dễ nhận ra. Trong hệ thống định danh, nhiều giá trị kỹ thuật cũng có thể liên quan đến một người.

| Nhóm dữ liệu | Ví dụ | Vì sao cần giới hạn |
|---|---|---|
| Thông tin trực tiếp | Email, họ tên, số điện thoại | Nhận diện hoặc liên hệ với người dùng |
| Định danh tài khoản | User ID, `sub`, username | Có thể liên kết các hoạt động của cùng một người |
| Dữ liệu tổ chức | Realm, tenant, group, tên IdP doanh nghiệp | Có thể tiết lộ nơi làm việc hoặc quan hệ thành viên |
| Trạng thái tài khoản | Đã đăng ký, bị khóa, cần đổi mật khẩu, chưa xác minh email | Hỗ trợ dò tài khoản và xây dựng kịch bản lừa đảo |
| Dữ liệu xác thực | Action token, authorization code, session identifier | Có thể hỗ trợ tiếp tục hoặc thực hiện một luồng nhạy cảm |
| Ngữ cảnh hành vi | Thời điểm đăng nhập, IP, thiết bị, hành động khôi phục | Mô tả hoạt động và có thể nhận diện người dùng khi kết hợp |

Một `sub` ngẫu nhiên không chứa tên người dùng nhưng vẫn có thể là định danh liên kết lâu dài trong phạm vi một hệ thống. Dữ liệu được thay bằng mã không tự trở thành dữ liệu vô danh.

Tương tự, băm email bằng một hàm băm không có khóa không phải cách chắc chắn để ẩn danh. Tập địa chỉ email có thể đoán được và cùng một giá trị băm có thể liên kết nhiều bản ghi. Nếu cần mã tương quan có kiểm soát, thiết kế mục đích, phạm vi, quyền truy cập và cách tạo mã phù hợp, thay vì mặc định mọi chuỗi băm đều an toàn để công khai.

## 2. Nguyên tắc: dữ liệu cần cho bước nào thì xuất hiện ở bước đó

Với mỗi trường dữ liệu, đặt bốn câu hỏi:

1. Người nhận thông báo có thực sự cần biết giá trị này không?
2. Hệ thống đã xác thực người nhận và kiểm tra quyền xem dữ liệu chưa?
3. Giá trị có cần xuất hiện trong URL hay chỉ cần được giữ ở phía máy chủ?
4. Sau khi bước đó kết thúc, dữ liệu còn cần được lưu ở đâu và trong bao lâu?

Ví dụ, trước khi xác thực, người yêu cầu quên mật khẩu không cần được biết tài khoản có tồn tại hay không. Sau khi người dùng đã đăng nhập đúng tài khoản và yêu cầu đổi email, hiển thị một phần địa chỉ đích có thể giúp phát hiện lỗi nhập. Hai màn hình có mục đích và độ tin cậy khác nhau nên không cần dùng cùng một mức chi tiết.

Không chỉ xem phần nội dung chính. Thông tin có thể xuất hiện trong tiêu đề trang, `document.title`, thông báo toast, thông báo lỗi, tooltip, thuộc tính HTML, đoạn xem trước email và tên file tải về.

## 3. Thiết kế thông báo cho người chưa xác thực

### 3.1. Tránh xác nhận sự tồn tại tài khoản

Một thông báo như “Email này chưa được đăng ký” trong luồng quên mật khẩu có thể trở thành công cụ tra cứu tài khoản. Kẻ tấn công chỉ cần thử một danh sách địa chỉ để biết ai sử dụng dịch vụ.

Thông báo phù hợp hơn cho điểm vào công khai là:

```text
Nếu thông tin khớp với một tài khoản đủ điều kiện,
bạn sẽ nhận được hướng dẫn tiếp theo qua kênh đã đăng ký.
```

Thông báo này phải phản ánh quy trình thực tế. Không nên tuyên bố đã gửi thư thành công khi dịch vụ gửi bị lỗi mà hệ thống biết rõ, nhưng cũng không cần tiết lộ kết quả tra cứu tài khoản cho người chưa xác thực. Có thể báo lỗi dịch vụ chung hoặc hướng dẫn thử lại mà không chỉ ra trạng thái của một email cụ thể.

### 3.2. Kiểm tra cả tín hiệu ngoài câu chữ

Hai nhánh xử lý có cùng nội dung vẫn có thể khác nhau ở:

- Mã trạng thái HTTP hoặc kiểu response.
- Chuyển hướng sang trang khác.
- Độ dài phản hồi hoặc thông báo bổ sung.
- Thời gian xử lý khác biệt rõ rệt.
- Hành vi gửi lại, CAPTCHA hoặc hạn mức theo nhánh.

Cần đánh giá các tín hiệu này trên luồng thật. Không hứa hẹn thời gian xử lý giống hệt trong mọi tình huống, nhưng tránh khác biệt rõ ràng do hệ thống tự tạo ra và kết hợp giới hạn tốc độ, giám sát cùng kiểm soát lạm dụng.

Hành vi mặc định còn phụ thuộc phiên bản Keycloak, authentication flow, theme và phần mở rộng. Không suy ra rằng sửa một message bundle đã loại bỏ mọi khả năng dò tài khoản.

### 3.3. Phân biệt kiểm tra cú pháp và kiểm tra trạng thái tài khoản

| Trường hợp | Thông báo có thể phù hợp | Dữ liệu nên tránh |
|---|---|---|
| Email sai cú pháp | “Kiểm tra lại định dạng email.” | Không cần tra cứu hoặc công bố tài khoản có tồn tại |
| Yêu cầu quên mật khẩu | Thông báo chung cho thông tin hợp lệ về cú pháp | “Tài khoản này thuộc nhóm quản trị” hoặc “email không tồn tại” |
| Đăng nhập thất bại | Thông báo không phân biệt quá chi tiết | Phân biệt công khai sai mật khẩu, tài khoản bị khóa hoặc người dùng không tồn tại |
| Gửi lại xác minh từ điểm vào công khai | Phản hồi hạn chế thông tin | Địa chỉ đầy đủ, trạng thái xác minh và số lần đăng nhập |
| Đăng ký trùng định danh | Theo chính sách sản phẩm và khả năng của luồng | Không bổ sung thông tin về chủ tài khoản hoặc phương thức đăng nhập của họ |

Đăng ký có thể có xung đột giữa trải nghiệm và việc tránh dò tài khoản. Cần xác định chính sách rõ, kiểm tra các nhánh trùng email/username và không thêm chi tiết không cần thiết như tên chủ tài khoản, IdP đang liên kết hoặc ngày đăng ký. Một thông báo chung trong quên mật khẩu không tự giải quyết việc dò tài khoản qua luồng đăng ký.

## 4. Thông báo sau khi xác thực

Sau khi xác thực và kiểm tra quyền, có thể hiển thị thêm ngữ cảnh để người dùng thực hiện thao tác chính xác. Tuy nhiên, vẫn nên dùng ít dữ liệu nhất cần thiết.

Ví dụ cho màn hình chờ xác minh email:

```text
Kiểm tra hộp thư l***@example.net để hoàn tất xác minh.
Bạn có thể sửa địa chỉ nếu đã nhập nhầm.
```

Địa chỉ che bớt hữu ích khi người dùng vừa nhập địa chỉ và cần xác nhận đích gửi. Nó không nên được cung cấp cho bất kỳ ai nhập một username ở màn hình công khai. Che bớt dữ liệu không thay thế kiểm tra quyền.

Một mẫu che cũng có giới hạn. `a***@small-company.example` có thể nhận diện một người trong một nhóm rất nhỏ. Tên miền có thể tiết lộ tổ chức, và số ký tự có thể cung cấp thêm manh mối. Hãy chọn mức hiển thị theo ngữ cảnh thay vì áp dụng một quy tắc cố định cho mọi màn hình.

Không đưa thông tin của tài khoản khác vào lỗi để giải thích xung đột. Khi người dùng đổi email sang địa chỉ đã được sử dụng, giao diện không cần trả tên, user ID, role hoặc trạng thái của người đang giữ địa chỉ đó.

## 5. Vì sao URL là vị trí dễ rò rỉ

URL có thể được sao chép đến nhiều nơi ngoài trang hiện tại:

```mermaid
flowchart TD
    A[URL chứa dữ liệu] --> B[Lịch sử và đồng bộ trình duyệt]
    A --> C[Access log của proxy và ứng dụng]
    A --> D[Analytics, APM, báo cáo lỗi]
    A --> E[Ảnh chụp và yêu cầu hỗ trợ]
    A --> F[Referer theo chính sách trình duyệt]
    A --> G[Hệ thống quét hoặc viết lại liên kết email]
```

Dữ liệu trong path cũng có thể rò rỉ, không chỉ query string. Ví dụ `/recover/lan@example.net` vẫn đưa email vào đường dẫn. Fragment sau `#` thường không được gửi trong HTTP request đến máy chủ, nhưng vẫn có thể được JavaScript trên trang đọc, nằm trong lịch sử hoặc bị công cụ phía trình duyệt thu thập. Vì vậy, chuyển dữ liệu từ query sang fragment không tự giải quyết toàn bộ vấn đề.

HTTPS bảo vệ URL trong đường truyền giữa các đầu kết nối phù hợp, nhưng máy chủ nhận, reverse proxy kết thúc TLS và công cụ được cấp quyền vẫn có thể thấy URL. HTTPS không làm URL biến mất khỏi access log hoặc ảnh chụp màn hình.

### Ví dụ nên tránh trong thiết kế ứng dụng

```text
/recovery?email=lan@example.net&fullName=Nguyen%20Thi%20Lan
/verify?userId=12345&department=Finance&role=admin
/auth-result?email=lan@example.net&status=disabled
```

Các thông tin đó thường không cần xuất hiện trên URL. Một trạng thái nghiệp vụ có thể được giữ ở phía máy chủ và tham chiếu bằng một mã ngẫu nhiên, có thời hạn, gắn với phiên/ngữ cảnh thích hợp.

Mã tham chiếu cũng phải được bảo vệ. Nếu chỉ cần biết mã là xem được dữ liệu hoặc thực hiện hành động, nó là một bí mật có quyền sử dụng, không phải giá trị vô hại để đưa vào mọi log.

## 6. Không làm hỏng giao thức khi giảm dữ liệu

OIDC/OAuth và SAML cần một số tham số trong front channel. Mục tiêu là giảm dữ liệu tùy ý và bảo vệ tham số nhạy cảm, không xóa các trường giao thức bằng cách suy đoán.

### 6.1. Với OIDC

| Tham số/giá trị | Cách xem xét |
|---|---|
| `login_hint` | Có thể chứa email hoặc username; bỏ khi không cần, tránh đưa vào analytics/log |
| `state` | Dùng mã khó đoán để liên kết giao dịch và chống tấn công theo thiết kế; không nhét nguyên hồ sơ người dùng vào |
| `nonce` | Phục vụ ràng buộc giao dịch/token theo luồng; không dùng làm chỗ chứa dữ liệu cá nhân |
| `redirect_uri` | Dùng URI đã đăng ký và được kiểm soát; không chèn email hoặc dữ liệu hồ sơ vào URI callback |
| Authorization `code` | Nhạy cảm, có thời hạn; tránh log và xử lý theo giao thức cùng PKCE khi áp dụng |
| `id_token_hint` | Có thể chứa JWT với claim cá nhân; chỉ dùng khi luồng cần và kiểm tra cách vận chuyển được hỗ trợ |
| `error_description` | Không đưa chi tiết hồ sơ, truy vấn nội bộ hoặc dữ liệu người khác vào thông báo lỗi |

Một `state` đã được ký vẫn có thể đọc được nếu chỉ dùng mã hóa biểu diễn như Base64 hoặc dùng JWS không mã hóa. Chữ ký bảo vệ tính toàn vẹn, không bảo mật nội dung. Lưu trạng thái cần thiết phía máy chủ rồi dùng mã tham chiếu thường giúp giảm lượng dữ liệu đi qua trình duyệt.

Nếu thiết kế dùng trạng thái tự chứa, cần đánh giá bảo mật nội dung, thời hạn, ràng buộc phiên, khả năng dùng lại và việc lộ qua log. Không chỉ kiểm tra rằng tham số có chữ ký hợp lệ.

### 6.2. Với SAML

`SAMLResponse` có thể chứa assertion và thuộc tính cá nhân. Base64 không phải mã hóa. Dùng HTTP POST binding cũng không tự bảo đảm dữ liệu không bị ghi bởi công cụ debug, proxy được cấu hình ghi body hoặc tiện ích phía trình duyệt.

`RelayState` nên là tham chiếu phù hợp với luồng, không phải một bản JSON có họ tên, email và quyền truy cập. Thuộc tính gửi cho service provider cần đúng nhu cầu; không gửi toàn bộ group hoặc thông tin hồ sơ chỉ vì template cấu hình đã có sẵn.

Chữ ký SAML bảo vệ tính toàn vẹn và xác thực nguồn theo cấu hình; mã hóa assertion là một cơ chế riêng nếu mô hình yêu cầu và hai bên hỗ trợ. Không đánh đồng “đã ký” với “không ai đọc được”.

### 6.3. Các cơ chế giảm front channel

Một số giao thức/phiên bản có cơ chế đưa thêm dữ liệu qua back channel hoặc hỗ trợ response mode khác. Chỉ áp dụng khi cả Keycloak và client hỗ trợ, đã cấu hình đúng và đã kiểm thử các yêu cầu như chống CSRF, cookie và redirect.

Không tự đổi tất cả callback từ query sang POST rồi coi là đã giải quyết xong. POST giảm một số đường rò rỉ qua URL, nhưng body vẫn có thể bị log; chính sách cookie và cách client xử lý phản hồi cũng có thể thay đổi.

## 7. Action token trong liên kết email

Liên kết xác minh hoặc khôi phục có thể chứa một action token. Tùy loại và phiên bản, token có thể mang thông tin định danh hoặc ngữ cảnh hành động. Không nên giả định một chuỗi dài đã là dữ liệu được mã hóa.

Với JWT dạng JWS, phần payload thường có thể được giải mã biểu diễn mà không cần khóa ký. Không đưa token thật lên công cụ giải mã công khai để kiểm tra. Nếu cần xem cấu trúc, dùng tài khoản thử và công cụ nội bộ phù hợp.

Ví dụ biểu diễn đã lọc dữ liệu để hỗ trợ vận hành:

```text
GET /realms/{realm}/login-actions/action-token
    ?key=[REDACTED]
    &client_id=learning-web
```

Ví dụ này chỉ mô tả cách trình bày log đã che, không phải URL để người dùng mở. Token thật phải giữ nguyên cho cơ chế Keycloak sử dụng. Không cắt claim hoặc sửa query trong liên kết đã ký để “ẩn email”, vì có thể làm hỏng xác minh hoặc thay đổi ràng buộc bảo mật.

Nếu token tích hợp sẵn chứa dữ liệu mà chính sách không cho phép xuất hiện trong front channel, cần đánh giá kiến trúc hoặc cơ chế mở rộng được hỗ trợ. Giải pháp phải giữ được ràng buộc tài khoản, mục đích, thời hạn và trạng thái sử dụng. Việc chỉ đổi token thành một ID ngắn vẫn cần kho trạng thái và cơ chế bảo vệ tương ứng.

Thực hành cần có:

- Giới hạn thời hạn theo đúng loại action và mô hình rủi ro.
- Kiểm thử hành vi sau khi hoàn tất, sau yêu cầu mới và khi mở ở phiên khác.
- Không gửi token tới analytics, chat hỗ trợ hoặc công cụ theo dõi lượt nhấp không cần thiết.
- Không dùng liên kết hành động làm URL của ảnh, pixel hoặc tài nguyên tải tự động.
- Giảm số bên thứ ba được xử lý nội dung email và đường liên kết.

## 8. Giảm dữ liệu trong email và thông báo

Email có nhiều vùng hiển thị: tên người gửi, tiêu đề, phần xem trước, nội dung, chữ ký, HTML ẩn và header. Một tiêu đề như “Đặt lại mật khẩu cho tài khoản quản trị lan@example.net thuộc tenant X” có thể lộ thông tin ngay trên màn hình khóa.

Thông báo phục vụ hành động thường chỉ cần tên dịch vụ và mục đích:

```text
Tiêu đề: Xác nhận yêu cầu trên Cổng học tập

Có một yêu cầu liên quan đến tài khoản của bạn.
Hãy mở liên kết bên dưới nếu bạn là người thực hiện.
Liên kết có thời hạn. Không chia sẻ liên kết này.
```

Mức cụ thể của mục đích cần đủ rõ để tránh nhầm lẫn. Có thể nói “Xác minh địa chỉ email” hoặc “Đặt lại mật khẩu” mà không thêm role, group, địa chỉ đầy đủ hay thông tin nội bộ.

Khi tùy biến email theme trong Keycloak:

- Chỉ sử dụng thuộc tính thật sự cần cho nội dung.
- Kiểm tra các bản dịch, vì một ngôn ngữ có thể vô tình chứa nhiều thông tin hơn bản khác.
- Escape dữ liệu theo ngữ cảnh; không đưa dữ liệu người dùng vào HTML hoặc URL mà không xử lý.
- Không thêm metadata chứa user ID, email hoặc token vào URL ảnh và tracking.
- Kiểm tra văn bản thuần và HTML, kể cả nội dung ẩn dùng cho phần xem trước.

Một email được gửi đến đúng địa chỉ vẫn có thể bị chuyển tiếp, xem trên thiết bị dùng chung hoặc truy cập qua hệ thống kiểm duyệt thư. Giảm dữ liệu trong nội dung giúp giảm hậu quả ở các tình huống đó.

## 9. Giảm dữ liệu do client nhận được

Bài toán không chỉ nằm ở URL. Nếu client nhận nhiều claim hơn cần thiết rồi đưa nguyên token hoặc hồ sơ vào URL, frontend log hay thông báo lỗi, dữ liệu tiếp tục lan rộng.

Với OIDC, rà soát client scope, protocol mapper và nơi từng claim được phát hành: ID token, access token hoặc UserInfo theo khả năng cấu hình. Scope `profile` hoặc `email` không nên được yêu cầu theo thói quen nếu ứng dụng không cần.

Tuy nhiên, bỏ scope khỏi request chưa chắc loại bỏ mọi claim nếu realm/client còn default client scope hoặc mapper khác. Kiểm tra token và phản hồi thực tế bằng người dùng thử.

Ví dụ phân chia nhu cầu:

| Ứng dụng | Dữ liệu có thể cần | Dữ liệu cần có lý do riêng trước khi gửi |
|---|---|---|
| Trang xem nội dung đã đăng nhập | Định danh ổn định, quyền truy cập nội dung | Email, số điện thoại, toàn bộ group |
| Trang quản lý liên hệ | Email và trạng thái xác minh theo mục đích | Lịch sử xác thực, thông tin thiết bị |
| Dịch vụ chấm bài | Định danh phục vụ liên kết bài và quyền liên quan | Tên đầy đủ nếu chấm ẩn danh, địa chỉ liên hệ |
| Cổng quản trị | Thuộc tính cần cho chức năng được phân quyền | Mọi thuộc tính của tất cả người dùng theo mặc định |

Ứng dụng vẫn cần đủ dữ liệu cho nghiệp vụ và quyết định phân quyền. Giảm claim không có nghĩa là bỏ kiểm tra quyền hoặc suy ra quyền từ email. Role/group cần được cung cấp và sử dụng theo hợp đồng phù hợp, ở đúng nơi cần chúng.

Không đưa access token vào query string để gọi API. Sử dụng cơ chế truyền token mà giao thức và API yêu cầu, thường là header `Authorization` cho bearer token, và bảo vệ cả header khỏi log. Với các tham số token do một giao thức khác yêu cầu, áp dụng cơ chế được hỗ trợ thay vì thay đổi tùy tiện.

## 10. Làm sạch callback và giảm phụ thuộc bên thứ ba

Trang callback thường nhận authorization code, state hoặc dữ liệu giao thức khác. Nếu trang đó tải analytics và tài nguyên bên thứ ba trước khi xử lý, các đoạn mã có thể đọc URL và gửi dữ liệu ra ngoài.

Một thiết kế phù hợp là:

1. Callback được xử lý bởi thành phần tin cậy với ít phụ thuộc nhất.
2. Thành phần kiểm tra state, các ràng buộc giao thức và đổi code theo luồng phù hợp.
3. Dữ liệu phiên được lưu theo thiết kế an toàn.
4. Người dùng được chuyển đến một URL sạch không chứa code hoặc dữ liệu hồ sơ.
5. Chỉ sau đó mới tải các chức năng không cần thiết cho xác thực.

Nếu client xử lý callback trong trình duyệt, cần giữ đúng thứ tự xử lý của thư viện giao thức và dọn URL khi đã có đủ dữ liệu cho xác minh. Không xóa `state` hoặc `code` trước khi thành phần chịu trách nhiệm xử lý được dùng chúng.

Dọn URL bằng chuyển hướng hoặc `history.replaceState` chỉ tác động từ thời điểm đó trở đi. Nó không xóa query đã vào access log của proxy hoặc đã bị một công cụ thu thập trước đó.

Các kiểm soát bổ sung gồm:

- Chính sách `Referrer-Policy` phù hợp; cân nhắc `no-referrer` cho các trang nhạy cảm nếu tương thích luồng.
- CSP để giới hạn nguồn tài nguyên và mã chạy trên trang.
- Kiểm soát cache phù hợp cho phản hồi nhạy cảm, tránh cache dùng chung lưu nội dung cá nhân.
- Không dùng trang callback làm trang quảng cáo hoặc trang có nhiều công cụ theo dõi.
- Kiểm tra cấu hình service worker và cache phía ứng dụng nếu có.

Không dựa hoàn toàn vào mặc định trình duyệt về `Referer`. Hành vi còn phụ thuộc chính sách trang, loại điều hướng và mã chạy trên trang. Các thay đổi header/cookie phải được kiểm thử để không làm hỏng OIDC/SAML hoặc tạo lỗi bảo mật khác.

## 11. Log, APM và công cụ hỗ trợ

### 11.1. Ưu tiên danh sách dữ liệu được phép ghi

Chỉ che trường `password` là chưa đủ. URL có thể chứa `key`, `code`, `state`, `login_hint`, `id_token_hint`, `access_token`, `SAMLResponse`, `RelayState` và các tham số riêng của một luồng. Danh sách thật phụ thuộc phiên bản, ứng dụng và phần mở rộng.

Cách tiếp cận tốt là xác định những trường được phép ghi cho từng loại endpoint, sau đó kiểm tra đầu ra. Với URL nhạy cảm, có thể chỉ cần route mẫu, mã kết quả, thời gian xử lý và mã tương quan.

```json
{
  "route": "/realms/{realm}/login-actions/{action}",
  "result": "completed",
  "correlation_id": "flow-example-001",
  "duration_ms": 180
}
```

Đây là schema quan sát minh họa, không phải log mặc định của Keycloak. Realm thật hoặc mã tương quan cũng cần được xem xét theo phạm vi truy cập, vì có thể liên kết hoạt động.

### 11.2. Kiểm tra mọi lớp

Dữ liệu có thể được ghi bởi:

- Load balancer, reverse proxy, WAF hoặc CDN.
- Keycloak, authentication flow tùy biến và event listener.
- Backend/SDK của ứng dụng nhận callback.
- APM, error tracker, session replay và analytics.
- Công cụ hỗ trợ, clipboard, ảnh chụp hoặc bản ghi màn hình.

Một cấu hình lọc ở backend không bảo vệ log của proxy phía trước. Một công cụ error tracker có thể tự đính kèm URL, request body và trạng thái ứng dụng dù câu lệnh log chỉ chứa mã lỗi.

Đặc biệt thận trọng với session replay trên các trang xác thực và khôi phục. Chỉ che input mật khẩu không ngăn thu thập email trong văn bản, URL hoặc DOM. Cần loại trừ trang và trường nhạy cảm theo khả năng của công cụ, rồi kiểm tra dữ liệu thực sự được gửi đi.

### 11.3. Hỗ trợ và lưu trữ

Hướng dẫn người dùng không gửi nguyên liên kết khôi phục vào ticket. Dùng thời điểm, mã yêu cầu hoặc thông tin đã che để bắt đầu tra cứu. Khi phải thu thập ảnh chụp, yêu cầu che token và dữ liệu không cần thiết.

Áp dụng quyền truy cập và thời hạn lưu cho log theo mục đích. Một sự kiện đủ để điều tra trong ngắn hạn không nhất thiết cần giữ vô thời hạn cùng URL đầy đủ. Khi phát hiện log đã chứa token, xử lý dữ liệu đã thu thập và phạm vi ảnh hưởng, không chỉ sửa cấu hình cho các lần sau.

## 12. Lưu ý về nhiều realm và nhà cung cấp danh tính

Realm hoặc tên IdP có thể tiết lộ tên tổ chức, đơn vị hoặc tenant. Các giá trị này thường là một phần hợp lệ của kiến trúc và không phải lúc nào cũng có thể ẩn. Tuy nhiên, không thêm tên người, email hoặc thông tin nội bộ vào tên realm, client ID và đường dẫn nếu không có nhu cầu.

Khi chuyển người dùng sang IdP bên ngoài, kiểm tra những gì được gửi qua URL và những gì IdP ghi lại. Một `login_hint` giúp điền sẵn email có thể là quyết định trải nghiệm có chủ đích, nhưng cần cân nhắc việc chuyển dữ liệu cho bên nhận và tránh lưu ở các lớp không cần thiết.

Claim và thông báo do IdP trả về có thể được Keycloak hoặc ứng dụng hiển thị. Không đưa nguyên lỗi từ nguồn ngoài lên giao diện nếu nó chứa định danh, chi tiết nhóm hoặc thông tin cấu hình. Giữ mã lỗi nội bộ cần thiết cho tra cứu, rồi cung cấp thông báo người dùng phù hợp.

Với nhiều realm, kiểm tra theme, message bundle, client scope và callback của từng nhóm cấu hình. Một realm đã được giảm dữ liệu không chứng minh các realm khác dùng cùng chính sách.

## 13. Kiểm thử theo tình huống

Các tình huống sau phục vụ kiểm thử triển khai; không khẳng định mọi phiên bản Keycloak có sẵn cùng kiểm soát.

### Thông báo và khả năng dò tài khoản

- Nhập email tồn tại và không tồn tại trong quên mật khẩu; so sánh nội dung, mã phản hồi và chuyển hướng.
- Thử tài khoản chưa xác minh, bị vô hiệu hóa và có IdP ngoài; kiểm tra có tiết lộ trạng thái quá chi tiết không.
- Thử đăng ký trùng username/email và luồng gửi lại thư.
- Thử các bản dịch và theme khác nhau, kể cả thông báo từ thành phần tùy biến.
- Kiểm tra một người chưa xác thực không lấy được địa chỉ đã che của tài khoản tùy ý.

### URL và luồng giao thức

- Quan sát URL ở mọi bước bằng tài khoản thử; đánh dấu dữ liệu cá nhân và token.
- Kiểm tra `state`, `RelayState`, redirect URI và các trường hint có chứa hồ sơ tự thêm không.
- Kiểm tra callback không tải công cụ bên thứ ba trước khi xử lý dữ liệu nhạy cảm.
- Thử redirect không được cho phép và dữ liệu lỗi từ IdP.
- Kiểm tra hành vi khi mở action link ở trình duyệt khác, phiên khác và sau khi hoàn tất.

### Các bản sao dữ liệu

- Tìm dữ liệu thử trong access log, APM, error tracker, analytics và session replay.
- Kiểm tra hệ thống viết lại liên kết và tracking email có nhận URL chứa token không.
- Kiểm tra tiêu đề, phần xem trước, HTML ẩn và ảnh từ xa trong thư.
- Thử quá trình hỗ trợ để xác nhận ticket không mặc định thu thập liên kết đầy đủ.
- Kiểm tra cache và lịch sử trình duyệt sau khi hoàn tất luồng.

Dùng dữ liệu thử có thể nhận diện rõ, chẳng hạn một địa chỉ chỉ dành cho kiểm thử. Không dùng token production hoặc thông tin người thật để kiểm tra một công cụ phân tích công khai.

## 14. Ví dụ cải tiến cho cổng học tập

Một cổng học tập dùng Keycloak và có URL callback như sau:

```text
/auth/callback?code=...&state=...
```

Trước cải tiến, ứng dụng đưa nguyên đối tượng người dùng vào `state`, tải analytics ngay khi callback mở và ghi toàn bộ URL vào hệ thống lỗi. Thư đặt lại mật khẩu còn chứa email đầy đủ cùng tên tenant trong tiêu đề.

Thiết kế sau cải tiến:

1. `state` là mã giao dịch khó đoán, ràng buộc đúng luồng; dữ liệu điều hướng cần thiết được giữ ở phía tin cậy theo thiết kế.
2. Callback chỉ xử lý giao thức và chuyển người dùng tới URL sạch trước khi tải các công cụ không cần cho xác thực.
3. Proxy và ứng dụng lọc query của các endpoint nhạy cảm; APM không thu token hoặc hồ sơ ngoài mục đích.
4. Thông báo quên mật khẩu không công bố tài khoản có tồn tại hay không.
5. Màn hình đã xác thực chỉ hiển thị một phần địa chỉ khi cần giúp người dùng xác nhận đích gửi.
6. Email dùng tiêu đề rõ mục đích nhưng bỏ role, group và định danh không cần thiết.
7. Client scope và mapper được rà soát để ứng dụng chỉ nhận dữ liệu cần cho nghiệp vụ.
8. Đội hỗ trợ tra cứu bằng mã tương quan thay vì yêu cầu người dùng gửi nguyên liên kết.

Các bước này giảm số bản sao và số nơi nhìn thấy dữ liệu. Hệ thống vẫn giữ được những tham số giao thức cần thiết và đủ thông tin cho người dùng hoàn thành thao tác.

## 15. Những nguyên tắc cần nhớ

- Thông báo nên tiết lộ theo mức xác thực và quyền xem; một địa chỉ đã che vẫn có thể là dữ liệu nhận diện.
- URL là dữ liệu được sao chép rộng. Không đưa hồ sơ người dùng vào path, query, fragment, `state` hoặc `RelayState` chỉ vì thuận tiện.
- Base64 và chữ ký không mã hóa nội dung. Token dài vẫn có thể đọc được và có thể mang quyền thực hiện hành động.
- Giữ đúng giao thức OIDC/SAML khi giảm dữ liệu; không xóa hoặc sửa tham số bảo mật tùy tiện.
- Làm sạch URL sau callback không thay thế việc lọc log và ngăn thu thập từ sớm.
- Email, theme, mapper, proxy, APM và quy trình hỗ trợ đều tham gia vào phạm vi dữ liệu bị lộ.
- Kiểm thử luồng thực tế bằng dữ liệu thử là cách xác nhận các lớp giảm dữ liệu hoạt động đồng bộ.