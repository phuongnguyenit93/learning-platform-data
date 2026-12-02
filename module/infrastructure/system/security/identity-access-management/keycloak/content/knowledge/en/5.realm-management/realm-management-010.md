# Đánh giá ảnh hưởng trước khi đổi tên hoặc URL realm

## 1. Đổi tên có thể là một thay đổi giao thức

Một realm Keycloak thường được tham chiếu từ nhiều nơi: ứng dụng đăng nhập, API kiểm tra token, nhà cung cấp danh tính, hệ thống email, công cụ quản trị và các bookmark của người dùng. Tên realm có thể xuất hiện trong URL, còn URL công bố tham gia vào định danh của bên phát hành.

Vì vậy, đổi tên realm hoặc đổi URL của nền tảng danh tính không nên được xem như đổi nhãn giao diện. Dù Keycloak vẫn có cùng người dùng, khóa ký và database, các hệ thống bên ngoài có thể xem đây là một nguồn danh tính khác.

Ví dụ:

```text
Trước: https://sso.example.vn/realms/learning-old
Sau:   https://sso.example.vn/realms/learning
```

Hoặc:

```text
Trước: https://login-old.example.vn/realms/learning
Sau:   https://sso.example.vn/realms/learning
```

Hai thay đổi đều có thể làm issuer OIDC thay đổi. Cần kiểm tra giá trị công bố thực tế trong metadata của môi trường, không chỉ nhìn tên nút vừa sửa trong giao diện.

Bài học xây dựng cách đánh giá và lập kế hoạch trước thay đổi. Các bước áp dụng cho Keycloak như nền tảng danh tính chung, không phụ thuộc ngôn ngữ của ứng dụng sử dụng nó.

## 2. Trước hết, xác định đúng điều muốn thay đổi

| Thao tác | Mục tiêu thường gặp | Mức ảnh hưởng cần xem xét |
|---|---|---|
| Đổi display name | Thay tên thương hiệu hoặc nhãn trên giao diện | Thường chủ yếu là trình bày; kiểm tra theme và nội dung hiển thị |
| Đổi tên kỹ thuật của realm | Đổi định danh được dùng trong đường dẫn realm | URL, issuer, tích hợp và công cụ quản trị |
| Đổi hostname/scheme/port/base path công bố | Chuyển miền, TLS, proxy hoặc cấu trúc đường dẫn | Có thể ảnh hưởng nhiều realm và mọi bên gọi |
| Chuyển hạ tầng nhưng giữ URL công khai | Đổi cụm, load balancer hoặc địa chỉ IP phía sau | DNS, TLS, định tuyến, dữ liệu và tính sẵn sàng; có thể giữ issuer ổn định |
| Tạo realm mới rồi chuyển người dùng | Tách tenant, đổi miền tin cậy hoặc di chuyển cấu hình | Danh tính, credential, quyền, phiên và dữ liệu tham chiếu |

Nếu chỉ muốn người dùng nhìn thấy một tên mới, hãy đánh giá display name trước. Không cần đưa toàn bộ hệ thống qua một lần đổi issuer chỉ để thay nhãn thương hiệu.

Ngược lại, không gọi một thao tác clone/import sang realm mới là “chỉ đổi tên”. Nó có thể tạo một phạm vi người dùng, client, phiên và định danh mới, dù cấu hình trông giống realm cũ.

Cũng không giả định mọi phiên bản cho phép cùng một thao tác giao diện hoặc cùng cách cấu hình hostname. Kế hoạch phải dựa trên phiên bản Keycloak, cấu hình proxy và cách công bố URL thực tế.

## 3. OIDC: issuer là định danh phải đối chiếu chính xác

### 3.1. Tên miền và đường dẫn có ý nghĩa bảo mật

Một issuer có thể có dạng:

```text
https://sso.example.vn/realms/learning
```

Đối với client/API xác minh OIDC, issuer không chỉ là một địa chỉ có thể thay bằng bất kỳ alias nào trỏ về cùng máy chủ. Scheme, hostname, port nếu có và đường dẫn tham gia vào định danh được kiểm tra theo giao thức.

Hai URL trỏ đến cùng địa chỉ IP không tự trở thành cùng issuer. Cùng chứng chỉ hoặc cùng khóa ký cũng không làm chúng tương đương.

Khi issuer đổi, token mới có thể mang `iss` mới trong khi các API còn cấu hình issuer cũ. Token có chữ ký đúng vẫn phải bị từ chối nếu nguồn phát hành không nằm trong chính sách tin cậy của API.

Không sửa vấn đề bằng cách bỏ kiểm tra `iss`, chấp nhận mọi realm hoặc tự tải khóa từ URL bất kỳ được token khai báo.

### 3.2. Metadata kéo theo nhiều endpoint

Một discovery document có thể công bố:

- Issuer.
- Authorization endpoint.
- Token endpoint.
- JWKS URI để lấy khóa xác minh.
- Endpoint logout và các endpoint giao thức khác tùy khả năng.

Ứng dụng dùng discovery vẫn cần được cập nhật issuer/địa chỉ discovery đầu vào và xử lý cache phù hợp. Discovery không có nghĩa ứng dụng tự biết tổ chức vừa đổi hostname sang đâu.

Ứng dụng hard-code từng endpoint có thêm nhiều vị trí cần sửa. Việc cập nhật authorization endpoint nhưng quên token endpoint có thể làm trang đăng nhập hoạt động rồi thất bại sau callback.

### 3.3. Các giá trị còn tồn tại sau thay đổi

Sau thời điểm chuyển đổi, hệ thống có thể đồng thời có:

```text
Access token cũ: iss = URL cũ
Access token mới: iss = URL mới
Client còn cache metadata cũ
API đã chuyển sang issuer mới
Phiên và refresh token được tạo trước chuyển đổi
Giao dịch đăng nhập chưa hoàn tất
```

Chính sách chấp nhận phải được quyết định cho từng nhóm. Không mặc định mọi token cũ tự vô hiệu hóa, cũng không mặc định chúng sẽ tiếp tục hoạt động.

Nếu khóa và chính sách kiểm tra vẫn cho phép issuer cũ, một API xác minh tại chỗ có thể tiếp tục chấp nhận token cũ đến giới hạn được thiết kế. Nếu API chỉ tin issuer mới, nó có thể từ chối ngay các token còn hạn mang issuer cũ.

## 4. Định danh người dùng và dữ liệu nghiệp vụ

Trong OIDC, nên xét danh tính bên ngoài bằng cặp:

```text
(issuer, subject)
```

Giả sử trước thay đổi:

```text
issuer  = https://sso.example.vn/realms/learning-old
subject = user-123
```

Sau thay đổi, dù `subject` vẫn là `user-123`, cặp định danh đã khác nếu issuer đổi. Ứng dụng dùng cặp này có thể coi đây là một danh tính mới nếu không có kế hoạch chuyển ánh xạ.

Các hệ thống cần kiểm kê gồm:

| Nơi lưu tham chiếu | Rủi ro khi chưa xử lý |
|---|---|
| Hồ sơ người học | Tạo bản ghi trùng hoặc không tìm thấy người dùng |
| Chủ sở hữu khóa học | Mất liên kết quyền sở hữu |
| Lịch sử học tập/chứng nhận | Không ghép được với danh tính mới |
| Thành viên tenant | Người dùng mất quyền hoặc bị ghép sai tổ chức |
| Audit | Sự kiện trước/sau thay đổi bị xem như hai thực thể không liên quan |
| Tài khoản tích hợp | Tác vụ nền hoặc quyền dịch vụ không còn ánh xạ đúng |

Không dùng email làm khóa tự động hợp nhất duy nhất. Email có thể thay đổi, tái cấp hoặc có mức xác minh khác nhau giữa các nguồn danh tính.

Nếu đổi tên tại chỗ, một số định danh nội bộ có thể được giữ. Nếu tạo realm mới, import hoặc chuyển nguồn người dùng, kết quả phụ thuộc quy trình cụ thể. Trong mọi trường hợp, phải kiểm chứng ánh xạ thực tế; không suy ra từ việc username vẫn giống nhau.

## 5. Lập danh mục các bên phụ thuộc

Trước khi thay đổi, cần một bảng có người sở hữu và cách kiểm chứng. Ví dụ:

| Nhóm | Tham chiếu cần tìm | Người/cơ chế chịu trách nhiệm |
|---|---|---|
| Ứng dụng OIDC | Issuer, discovery URL, endpoint, cấu hình logout | Nhóm ứng dụng |
| API | Issuer được chấp nhận, JWKS cache, audience | Nhóm dịch vụ/tài nguyên |
| SAML SP | Entity ID của IdP, metadata, SSO/SLO endpoints | Nhóm tích hợp SAML |
| IdP bên ngoài | Callback broker đã đăng ký, metadata và chính sách tin cậy | Chủ sở hữu tích hợp danh tính |
| Hạ tầng | DNS, TLS, proxy, WAF, route, health check | Nhóm nền tảng |
| Email | URL hành động, template, link đang chờ xử lý | Nhóm danh tính và thư |
| Quản trị | Admin API, script, đường dẫn realm | Nhóm vận hành |
| Quan sát | Dashboard, cảnh báo, truy vấn log, synthetic check | Nhóm vận hành/quan sát |
| Người dùng | Bookmark, hướng dẫn, liên kết nội bộ | Chủ sở hữu trải nghiệm |

Không chỉ tìm trong mã nguồn ứng dụng. Giá trị cũ có thể nằm trong biến môi trường, secret metadata, cấu hình SaaS, script CI/CD, tài liệu hỗ trợ, theme hoặc database của một dịch vụ khác.

Đặc biệt, các client hiếm khi đăng nhập hoặc tác vụ chạy theo lịch có thể chưa lộ lỗi trong vài phút đầu sau chuyển đổi. Cần liệt kê để kiểm tra chủ động.

## 6. Tác động đến client, callback và giao dịch đang dở

### 6.1. Phân biệt hai phía callback

Callback của ứng dụng thường nằm tại ứng dụng:

```text
https://learn.example.vn/auth/callback
```

Đổi hostname của Keycloak không nhất thiết làm callback này thay đổi. Tuy nhiên, cấu hình issuer của ứng dụng, nơi đổi code và metadata tin cậy vẫn có thể cần đổi.

Callback mà Keycloak dùng khi đóng vai client của một IdP khác lại thường nằm dưới URL Keycloak, nên có thể bị ảnh hưởng trực tiếp. Hai loại callback không được trộn lẫn trong kế hoạch.

### 6.2. Giao dịch đăng nhập có thể đi qua thời điểm chuyển đổi

Một người dùng có thể đã bắt đầu tại issuer cũ, đang nhập MFA, rồi quay về trong lúc hệ thống đã đổi URL. Giao dịch ban đầu có thể chứa:

- Issuer và client dự kiến.
- Redirect URI đã chọn.
- State, nonce và PKCE verifier.
- Ngữ cảnh authentication session phía Keycloak.

Không đổi nguồn tin cậy của một giao dịch đang dở chỉ vì callback đến sau giờ chuyển đổi. Ứng dụng cần biết giao dịch đó thuộc cấu hình nào. Tùy kế hoạch, có thể hoàn tất qua đường cũ được duy trì trong giới hạn hoặc kết thúc giao dịch và yêu cầu bắt đầu lại.

Authorization code có tính chất ngắn hạn và một lần. Không chuyển code sang endpoint của một realm khác để thử, không tắt PKCE và không chấp nhận state thiếu chỉ để cứu một lượt đăng nhập.

## 7. Tác động đến SAML

Với ứng dụng SAML, cần kiểm tra metadata của Keycloak trong vai trò Identity Provider và cách SP xác định bên phát hành.

Các mục có thể bị ảnh hưởng:

- Entity ID của IdP, đặc biệt nếu đang gắn với URL realm.
- Single Sign-On endpoint.
- Single Logout endpoint.
- Địa chỉ tải metadata và quy trình làm mới metadata.
- Cấu hình issuer/audience và điều kiện xác minh thông điệp.
- Chứng chỉ ký nếu thay đổi đi kèm luân chuyển khóa.

Không giả định SP tự tải lại metadata liên tục. Một số hệ thống lưu cấu hình tĩnh hoặc yêu cầu thao tác nhập lại có kiểm soát.

Trong một AuthnRequest đang dở, SP có thể đang chờ phản hồi từ thực thể và endpoint cũ. Kế hoạch cần xét tương quan `InResponseTo`, destination/recipient và các điều kiện của profile SAML thực tế.

Giữ nguyên chứng chỉ ký không đủ để bỏ qua thay đổi Entity ID hoặc endpoint. Cũng không nên chấp nhận mọi issuer chỉ vì chữ ký dùng một chứng chỉ quen thuộc.

Nếu Keycloak còn là broker cho một IdP SAML phía trên, phải đánh giá thêm chiều tích hợp đó. Một hệ thống có thể vừa là IdP với ứng dụng vừa là bên sử dụng một IdP khác, với hai bộ metadata/callback khác nhau.

## 8. Tác động đến identity brokering và nguồn danh tính ngoài

Một callback broker OIDC thường có hình thức tương tự:

```text
https://sso.example.vn/realms/learning/broker/provider-alias/endpoint
```

Đường dẫn cụ thể cần lấy từ cấu hình thực tế và phiên bản triển khai. Khi realm hoặc URL gốc đổi, IdP bên ngoài có thể cần cho phép callback mới.

Nếu không cập nhật, người dùng có thể mở được màn hình Keycloak nhưng bị từ chối ngay khi trở về từ IdP. Lỗi này không được sửa bằng cách thêm callback của ứng dụng vào chỗ callback của broker.

Cần đánh giá:

| Thành phần | Câu hỏi |
|---|---|
| Đăng ký OAuth/OIDC tại IdP | Callback mới đã được cho phép chưa, có khoảng chuyển tiếp không? |
| Metadata SAML phía trên | Entity ID/callback liên quan có cần cập nhật không? |
| Mapping danh tính | Tài khoản bên ngoài còn liên kết đúng người dùng nội bộ không? |
| Chính sách MFA | Điều kiện xác thực từ IdP có còn được hiểu và chấp nhận đúng không? |
| Logout | Các địa chỉ và phạm vi kết thúc phiên có còn tương thích không? |
| Tài liệu hỗ trợ | Người dùng chọn đúng đường đăng nhập sau thay đổi không? |

Nguồn directory như LDAP có thể không dùng URL realm theo cùng cách, nhưng vẫn cần kiểm tra tác động nếu chuyển realm hoặc tái tạo cấu hình liên kết. Đừng mặc định mọi provider đều không bị ảnh hưởng chỉ vì hostname LDAP không đổi.

## 9. Cookie, SSO và phiên đang hoạt động

Cookie được gửi theo hostname, path và các thuộc tính trình duyệt. Vì vậy:

- Đổi hostname có thể làm trình duyệt không gửi cookie của hostname cũ.
- Đổi đường dẫn realm có thể ảnh hưởng phạm vi path hoặc tham chiếu của các cơ chế phiên.
- Đổi scheme có thể làm hành vi Secure/SameSite và các điều kiện khác thay đổi.
- Có bản ghi phiên trong database không đảm bảo trình duyệt tìm lại được phiên qua URL mới.

Không thể tùy ý sao chép cookie từ miền cũ sang miền mới bằng cấu hình máy chủ. Cần dự kiến khả năng người dùng phải đăng nhập lại và kiểm chứng trải nghiệm thực tế.

Cũng cần tách ba điều:

```text
Phiên Keycloak còn tồn tại
Client còn giữ token hoặc phiên ứng dụng
Trình duyệt có thể tái sử dụng SSO qua URL đang dùng
```

Ba điều có thể không đồng thời đúng. Một ứng dụng vẫn phục vụ từ phiên riêng trong khi lần refresh token sau đó mới lỗi. Một API vẫn chấp nhận token cũ tại chỗ trong khi đăng nhập mới đã bị gián đoạn.

Kế hoạch phải quyết định cách xử lý refresh token, phiên dài hạn và các loại quyền truy cập đặc biệt được sử dụng. Không chọn thời gian chuyển tiếp chỉ bằng tuổi thọ access token ngắn nhất.

## 10. Email và liên kết đã phát hành

Các email đặt lại mật khẩu, xác minh email hoặc hành động tài khoản có thể chứa URL cũ. Sau khi đổi tên/URL realm, các liên kết đang nằm trong hộp thư có thể:

- Không đến được endpoint.
- Đến đúng máy chủ nhưng không tìm thấy realm/path.
- Không hoàn tất hành động do ràng buộc hoặc trạng thái không phù hợp.
- Được xử lý khác nhau giữa đường cũ và đường mới nếu có alias.

Cần xem thời hạn hành động, độ trễ chuyển phát và khả năng gửi lại theo quy trình. Không hứa mọi liên kết cũ sẽ tiếp tục hoạt động chỉ vì có một redirect HTTP.

Các template chứa URL viết cứng cũng phải được kiểm tra. Sau thay đổi, gửi một email kiểm thử đến hộp thư kiểm soát và xác nhận hostname, HTTPS, đường dẫn, hạn dùng và kết quả hành động.

Không thu thập toàn bộ action link vào log hay bảng theo dõi để “kiểm kê”. Những liên kết đó có thể mang quyền thực hiện một hành động nhạy cảm.

## 11. Hạ tầng, công cụ quản trị và quan sát

### 11.1. Hạ tầng công bố

Đổi hostname hoặc base path có thể cần cập nhật:

- DNS và kế hoạch cache/TTL.
- Chứng chỉ có tên phù hợp và chuỗi tin cậy.
- Route ingress, proxy và chính sách header chuyển tiếp.
- Firewall/WAF và danh sách cho phép tại các bên gọi.
- Health check, synthetic check và cấu hình cân bằng tải.
- HSTS hoặc các chính sách ở cấp hostname.

Một redirect ở proxy không thay đổi nội dung `iss` bên trong JWT đã ký. Cũng không được sửa payload token trên đường đi để làm nó trông như token của issuer mới; điều đó phá vỡ tính toàn vẹn và mô hình tin cậy.

### 11.2. Công cụ quản trị

Script quản trị có thể dùng đường dẫn dạng:

```text
/admin/realms/learning-old
```

Khi tên realm đổi, script có thể lỗi hoặc thao tác nhầm nếu có logic fallback không an toàn. Cần cập nhật cấu hình của CI/CD, provisioning, backup/export và các tác vụ theo lịch.

Đường admin hostname có thể được công bố riêng trong một số triển khai. Không suy ra nó luôn thay đổi cùng URL frontend; kiểm kê cấu hình thực tế của từng bên gọi.

### 11.3. Giám sát và điều tra

Dashboard có thể lọc theo realm name, issuer, hostname hoặc đường dẫn. Sau thay đổi, dữ liệu mới có thể tách sang nhãn khác làm biểu đồ cũ trông như không còn lỗi, trong khi sự cố chỉ bị lọc mất.

Cần giữ khả năng ghép sự kiện trước và sau chuyển đổi, có mốc thời gian và ánh xạ định danh. Kiểm tra cảnh báo và các tài khoản tổng hợp, không chỉ kiểm tra giao diện quản trị.

## 12. Chọn chiến lược chuyển đổi

### 12.1. Giữ định danh công khai khi chỉ đổi hạ tầng

Nếu mục tiêu là chuyển cụm hoặc máy chủ, duy trì hostname và đường dẫn công khai có thể tránh một lần đổi issuer. DNS, TLS, định tuyến và dữ liệu vẫn cần kế hoạch nhưng các client không nhất thiết phải đổi nguồn tin cậy.

Đây là một lựa chọn thiết kế, không phải khả năng tự động. Phải xác nhận hệ thống mới thật sự công bố cùng issuer và endpoint hợp lệ.

### 12.2. Cắt chuyển có khoảng gián đoạn đã định

Với hệ thống có số tích hợp vừa phải và chấp nhận yêu cầu đăng nhập lại, có thể tổ chức một khoảng thay đổi được phối hợp:

1. Chốt cấu hình và kiểm chứng trước trên môi trường tương đương.
2. Thông báo phạm vi tác động theo quy trình tổ chức.
3. Cập nhật Keycloak, hạ tầng và các client theo thứ tự đã thử.
4. Xử lý phiên/giao dịch cũ theo chính sách.
5. Chạy các phép kiểm tra bắt buộc rồi mở lại đầy đủ.

Khoảng gián đoạn vẫn cần dự kiến cho tác vụ nền và token đang có. Không chỉ nhìn lượng người đang ở màn hình login.

### 12.3. Chuyển tiếp có kiểm soát

Một số hệ thống cần hỗ trợ cấu hình cũ và mới trong thời gian giới hạn. Khi đó phải mô tả rõ:

- Những endpoint nào còn hoạt động ở đường cũ.
- Những issuer nào từng API chấp nhận.
- Ánh xạ danh tính cũ/mới và điều kiện không tạo tài khoản trùng.
- Cách giao dịch đang dở được hoàn tất hoặc bắt đầu lại.
- Thời điểm ngừng đăng nhập/refresh theo đường cũ.
- Thời điểm loại bỏ trust cũ khỏi client/API.

Một số yêu cầu có thể cần triển khai song song hoặc lớp tích hợp chuyên biệt, không chỉ thêm alias DNS. Phải kiểm tra tính phù hợp với cấu hình hostname và giao thức của phiên bản đang dùng.

Không biến khoảng chuyển tiếp thành việc chấp nhận mọi issuer vô thời hạn. Dung sai giao thức không phải một chiến lược di chuyển.

## 13. Vì sao redirect HTTP đơn thuần thường chưa đủ?

Một redirect có thể giúp người dùng theo bookmark đến trang mới. Nó không tự xử lý:

- Issuer đã ghi trong token.
- Cấu hình trust của API.
- Metadata SAML được lưu tĩnh.
- Callback broker đã đăng ký tại IdP.
- Cookie của hostname cũ.
- Ánh xạ `(issuer, subject)` trong dữ liệu ứng dụng.
- Giao dịch đổi code hoặc refresh đang hướng tới endpoint cũ.

Đối với POST và các client không phải trình duyệt, cách xử lý redirect còn khác nhau theo mã trạng thái và thư viện. Không thiết kế việc vận chuyển thông tin xác thực dựa trên giả định mọi client sẽ chuyển tiếp cùng cách.

Nếu dùng redirect hoặc alias như một phần kế hoạch, cần ghi rõ nó phục vụ hành trình nào và thử đúng phương thức/request của hành trình đó. Một lần mở URL bằng trình duyệt không đại diện mọi luồng.

## 14. Ma trận kiểm chứng trước và sau thay đổi

| Nhóm kiểm tra | Trước thay đổi | Sau thay đổi |
|---|---|---|
| Discovery | Ghi issuer và endpoint đã biết | So sánh chính xác với giá trị mới dự kiến |
| Đăng nhập mới | User lab qua từng flow cần thiết | Callback, nonce/state/PKCE và phiên hợp lệ |
| Phiên hiện hữu | Ghi hành vi mong đợi | Tiếp tục hoặc yêu cầu đăng nhập lại đúng chính sách |
| Refresh token | Xác định phạm vi và thời hạn | Hành vi cũ/mới đúng kế hoạch, không lỗi bất ngờ |
| API | Token cũ và token mới theo trường hợp thử | Issuer/audience/quyền được kiểm tra đúng |
| Danh tính | Bản ghi nghiệp vụ trước chuyển | Không tạo trùng, không ghép nhầm, không mất quyền |
| SAML | Metadata, Entity ID và flow | Đăng nhập/logout và kiểm tra thông điệp hợp lệ |
| Broker | Mỗi IdP cần dùng | Callback đăng ký đúng, liên kết tài khoản đúng |
| Email | Link trước chuyển và email mới | Kết quả theo chính sách, có đường gửi lại khi cần |
| Quản trị | API/script và quyền | Tác vụ theo lịch chạy trên đúng realm |
| Quan sát | Dashboard/cảnh báo/synthetic | Không mất tín hiệu do nhãn hoặc URL thay đổi |

Không cần dùng tài khoản quyền cao cho mọi phép thử. Chuẩn bị user và client kiểm thử có phạm vi phù hợp, đồng thời bảo vệ code, token, cookie và credential trong bằng chứng.

Chỉ đổi cấu hình ở một ứng dụng mẫu rồi kết luận toàn bộ nền tảng đã sẵn sàng là chưa đủ. Cần danh sách tích hợp có chủ sở hữu và kết quả cho từng loại giao thức/hành trình.

## 15. Rollback cần tính cả những gì đã phát hành mới

Đổi tên hoặc URL trở lại không chắc hoàn tác toàn bộ quá trình. Trong thời gian cấu hình mới hoạt động, hệ thống có thể đã:

- Phát hành token mang issuer mới.
- Gửi email chứa liên kết mới.
- Tạo phiên hoặc giao dịch đăng nhập mới.
- Tạo/cập nhật ánh xạ danh tính ở ứng dụng.
- Đổi đăng ký callback tại IdP hoặc metadata ở SP.
- Ghi audit theo tên/URL mới.

Kế hoạch rollback cần quyết định cách xử lý những trạng thái này. Nếu API quay lại chỉ tin issuer cũ, token mới có thể lập tức thất bại. Nếu có người dùng mới được tạo, phục hồi một bản database cũ có thể làm mất các thay đổi hợp lệ sau mốc backup.

Do đó, cần tách:

```text
Quay lại cấu hình URL
Quay lại cấu hình trust của client/API
Quay lại đăng ký tại hệ thống bên ngoài
Xử lý dữ liệu và ánh xạ đã phát sinh
Xử lý token, phiên và liên kết đã phát hành
```

Backup là một thành phần của khả năng phục hồi, không phải lời giải tự động cho mọi lớp. Trước thay đổi, thử quy trình phục hồi trên phạm vi phù hợp và xác định điểm nào cần dừng cắt chuyển nếu không đạt kiểm chứng.

## 16. Mẫu hồ sơ đánh giá ảnh hưởng

Một hồ sơ ngắn có thể dùng cấu trúc sau:

```text
Mục tiêu thay đổi:
Chỉ đổi hiển thị hay đổi định danh/URL:
Realm và deployment bị ảnh hưởng:
Issuer trước/sau:
Các endpoint trước/sau:
Các client/API/SP/IdP phụ thuộc và chủ sở hữu:
Ánh xạ danh tính cần thay đổi:
Chính sách cho token, phiên và giao dịch cũ:
Cách xử lý email/link đã phát hành:
Thứ tự chuyển đổi và khoảng chuyển tiếp:
Tiêu chí kiểm chứng bắt buộc:
Điều kiện dừng và rollback:
Thời điểm loại bỏ URL/trust cũ:
```

Nếu chưa trả lời được các mục như issuer, danh tính hoặc phạm vi token cũ, thay đổi chưa đủ rõ để thực hiện an toàn. Có thể tiếp tục kiểm kê và thử nghiệm trong lab trước khi chạm đến realm đang phục vụ người dùng.

Tên realm và URL công bố là một phần giao diện tích hợp của hệ thống danh tính. Đánh giá trước thay đổi giúp giữ đúng nguồn tin cậy, bảo toàn liên kết người dùng và tránh để một thao tác có vẻ nhỏ trở thành sự cố đăng nhập trên nhiều ứng dụng.