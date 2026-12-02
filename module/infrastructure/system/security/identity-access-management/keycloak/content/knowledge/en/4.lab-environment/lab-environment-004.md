# Tạo realm thử nghiệm thay vì dùng realm quản trị cho ứng dụng

Khi mới cài Keycloak, người học thường đăng nhập được Admin Console trong realm `master` rồi bắt đầu tạo client và người dùng ứng dụng ngay tại đó. Cách làm này trộn không gian quản trị nền tảng với không gian danh tính của ứng dụng, khiến các lần thử cấu hình có thể ảnh hưởng tới phạm vi nhạy cảm hơn dự kiến.

Bài thực hành này tạo một realm riêng tên `learning-lab`, xác minh issuer của realm, thêm một người dùng thử nghiệm và kiểm tra đăng nhập trong đúng không gian đó. Mục tiêu là hình thành thói quen chọn đúng realm trước mỗi thao tác quản trị. Các bước áp dụng cho mọi loại ứng dụng tích hợp Keycloak, không phụ thuộc ngôn ngữ hay framework.

## 1. Hiểu vai trò của realm trước khi thao tác

Realm là một không gian quản lý danh tính trong Keycloak. Realm có cấu hình riêng cho người dùng, client, role, group, chính sách đăng nhập và nhiều thành phần liên quan.

`master` là realm đặc biệt phục vụ quản trị Keycloak. Một quản trị viên có quyền phù hợp trong phạm vi nền tảng có thể tạo hoặc quản lý các realm khác. Realm của ứng dụng nên được tạo riêng để việc thử nghiệm user, client và authentication flow diễn ra trong phạm vi đã xác định.

| Nội dung | Realm `master` | Realm `learning-lab` |
| --- | --- | --- |
| Mục đích trong bài | Đăng nhập quản trị nền tảng theo quyền được cấp | Chứa cấu hình và người dùng ứng dụng thử nghiệm |
| Người dùng ví dụ | Tài khoản quản trị đã có | `learner01` |
| Client ứng dụng do người học tạo | Không tạo ở đây cho bài lab | Tạo trong các bước tích hợp ứng dụng tiếp theo |
| Issuer dự kiến | Có đường dẫn `/realms/master` | Có đường dẫn `/realms/learning-lab` |
| Phạm vi thay đổi | Cần thận trọng vì liên quan quản trị | Được giới hạn theo mục đích thực hành |

Không xóa các client, role hoặc thành phần tích hợp sẵn của `master` để “làm sạch” môi trường. Chúng có thể phục vụ chức năng quản trị. Tách realm cho lab giúp giữ các thay đổi thử nghiệm có chủ đích và dễ kiểm tra hơn.

### 1.1. Tách realm là phân tách logic

Realm riêng không tự tạo một tiến trình, máy chủ hoặc database riêng. Các realm có thể dùng chung cụm Keycloak, tài nguyên xử lý và tầng dữ liệu.

Vì vậy:

- Sự cố của cụm vẫn có thể tác động đến nhiều realm.
- Quản trị viên có quyền nền tảng vẫn có thể có quyền quản lý realm lab.
- Cần kiểm tra issuer, audience và quyền ở ứng dụng để thực thi ranh giới danh tính.
- Nhu cầu cách ly vận hành mạnh hơn có thể cần tách triển khai, ngoài việc tách realm.

Việc tạo realm riêng là bước nền cho phân tách danh tính, không thay thế mọi yêu cầu bảo vệ của một hệ thống nhiều tenant.

## 2. Chuẩn bị đầu vào của bài lab

Giả sử Keycloak đã chạy tại địa chỉ sau:

```text
https://id.auth-lab.test:8443
```

Nếu môi trường có địa chỉ khác, thay nhất quán trong toàn bộ ví dụ. Trình duyệt và công cụ HTTP cần tin chứng chỉ HTTPS đang sử dụng.

Chuẩn bị:

- Tài khoản có quyền tạo realm.
- Hồ sơ trình duyệt riêng cho quản trị.
- Một hồ sơ trình duyệt khác cho người dùng thử nghiệm.
- Công cụ HTTP như cURL hoặc một HTTP client tương đương.
- Tên realm chưa được dùng cho một mục đích khác.

Bộ giá trị của bài:

| Thuộc tính | Giá trị |
| --- | --- |
| Realm name | `learning-lab` |
| Display name nếu sử dụng | `Learning Lab` |
| Trạng thái realm | Bật hoạt động |
| Người dùng thử nghiệm | `learner01` |
| Email giả lập | `learner01@example.test` |
| Issuer | `https://id.auth-lab.test:8443/realms/learning-lab` |

Realm name là một phần của URL giao thức và issuer. Display name chủ yếu phục vụ hiển thị, không thay thế realm name trong endpoint.

Nếu đã có realm tên `learning-lab`, xác định nó có đúng là realm dành cho bài của mình không. Không ghi đè, xóa hoặc nhập lại cấu hình vào một realm không rõ người sở hữu. Có thể chọn tên khác cho lab riêng, nhưng phải cập nhật đồng bộ mọi URL trong quá trình thực hành.

## 3. Bước 1: đăng nhập Admin Console và xác định ngữ cảnh

1. Mở Admin Console bằng hồ sơ quản trị.
2. Đăng nhập với tài khoản đã được cấp quyền tạo realm.
3. Quan sát bộ chọn realm trong giao diện.
4. Xác nhận đang ở ngữ cảnh quản trị phù hợp trước khi thực hiện tạo mới.

Tên và vị trí nút có thể thay đổi theo phiên bản, nhưng giao diện cần cho biết realm hiện đang được quản lý. Không chỉ nhìn thấy một danh sách người dùng hoặc client rồi giả định đó là realm của ứng dụng.

Có một điểm cần phân biệt: chuyển bộ chọn sang một realm khác không nhất thiết là đăng nhập lại bằng một người dùng thuộc realm đó. Quản trị viên đã xác thực qua realm quản trị có thể đang quản lý realm đích nhờ quyền được cấp.

```mermaid
flowchart LR
    Admin[Quản trị viên nền tảng]
    Console[Admin Console]
    Master[Realm master: quản trị]
    Lab[Realm learning-lab: ứng dụng thử nghiệm]
    User[Người dùng learner01]
    Admin -->|Đăng nhập quản trị| Console
    Console -->|Ngữ cảnh và quyền quản trị| Master
    Console -->|Tạo và quản lý theo quyền| Lab
    User -->|Đăng nhập ứng dụng hoặc tài khoản| Lab
```

Sơ đồ phân biệt người đang vận hành với người dùng được tạo cho ứng dụng. Không cấp quyền quản trị nền tảng cho người dùng lab để làm cho một lần đăng nhập thông thường thành công.

## 4. Bước 2: tạo realm `learning-lab`

Trong bộ chọn hoặc chức năng quản lý realm:

1. Chọn thao tác tạo realm mới, thường có nhãn tương tự `Create realm`.
2. Nhập realm name là `learning-lab`.
3. Bật realm để có thể sử dụng sau khi tạo.
4. Tạo realm theo luồng giao diện.
5. Kiểm tra bộ chọn đã hiển thị `learning-lab`.

Không nhập một file cấu hình không rõ nguồn gốc chỉ để tạo realm nhanh. Trong bài cơ bản, tạo realm trống giúp quan sát chính xác những gì đã được thêm.

Sau khi tạo, mở phần thiết lập realm và đối chiếu:

```text
Realm đang chọn: learning-lab
Tên dùng trong URL: learning-lab
Realm đang được bật: có
```

Nếu dùng display name, có thể đặt `Learning Lab`. Đừng dùng display name để suy ra endpoint; endpoint phải theo realm name thực tế.

### 4.1. Xem realm name là định danh ổn định của bài

Đổi realm name giữa chừng có thể làm các cấu hình phụ thuộc URL không còn khớp: issuer tin cậy ở API, discovery URL, endpoint đăng nhập hoặc cấu hình client.

Trong quá trình học, giữ ổn định tên đã chọn. Nếu cần thử một mô hình khác, tạo realm lab khác theo mục đích rõ ràng sẽ dễ phân biệt hơn việc liên tục đổi định danh đang được ứng dụng sử dụng.

## 5. Bước 3: kiểm tra thiết lập ban đầu có chủ đích

Không cần bật mọi tính năng ngay khi có realm. Chọn một cấu hình tối thiểu đủ kiểm tra đăng nhập rồi bổ sung từng phần ở các bài sau.

| Thiết lập | Lựa chọn cho lần thực hành đầu | Lý do |
| --- | --- | --- |
| Realm enabled | Bật | Cho phép dùng các endpoint của realm |
| Tự đăng ký người dùng | Tắt nếu bài chưa kiểm tra đăng ký | Giữ số lượng và nguồn người dùng có kiểm soát |
| Khôi phục mật khẩu qua email | Chỉ bật khi SMTP và luồng đã sẵn sàng | Tránh luồng có giao diện nhưng không thể gửi email |
| Xác minh email | Theo kế hoạch lab; chưa yêu cầu nếu đang dùng email giả và chưa có dịch vụ thư | Không tạo bước bắt buộc không thể hoàn tất |
| Chính sách HTTPS | Giữ phù hợp với URL HTTPS của môi trường | Kiểm tra đúng hành vi bảo vệ kết nối |
| Authentication flow | Giữ cấu hình ban đầu cho bước đầu | Tách việc tạo realm khỏi các thử nghiệm MFA hoặc flow tùy chỉnh |

Tên mục cụ thể tùy phiên bản giao diện. Cần kiểm tra trạng thái thực tế thay vì giả định tất cả môi trường có cùng mặc định.

Các lựa chọn về email giả phục vụ một lab cô lập. Khi triển khai thật, chính sách email và khôi phục tài khoản phải được thiết kế cùng hệ thống thư, xác thực người dùng và yêu cầu bảo mật của tổ chức.

Không tắt yêu cầu bảo vệ kết nối chỉ để che lỗi chứng chỉ. Nếu HTTPS chưa hoạt động, sửa địa chỉ, chứng chỉ hoặc cấu hình proxy trước khi dùng chúng làm nền cho các bài đăng nhập.

## 6. Bước 4: kiểm tra discovery và issuer của realm

Metadata OIDC giúp kiểm tra rằng realm tồn tại và đang được công bố dưới đúng địa chỉ.

Mở URL sau bằng trình duyệt hoặc HTTP client:

```text
https://id.auth-lab.test:8443/realms/learning-lab/.well-known/openid-configuration
```

Ví dụ với cURL trên Windows:

```powershell
curl.exe --connect-timeout 3 --max-time 10 --include "https://id.auth-lab.test:8443/realms/learning-lab/.well-known/openid-configuration"
```

Trên hệ điều hành khác, gọi `curl` theo cách tương đương. Nếu công cụ dùng một kho tin cậy riêng, thiết lập CA phù hợp thay vì bỏ kiểm tra TLS.

Một phần phản hồi mong đợi có dạng:

```json
{
  "issuer": "https://id.auth-lab.test:8443/realms/learning-lab",
  "authorization_endpoint": "https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/auth",
  "token_endpoint": "https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/token",
  "jwks_uri": "https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/certs"
}
```

Đây là phần trích minh họa, không phải toàn bộ tài liệu discovery. Giá trị thực tế phải được đọc từ triển khai của mình.

Cần xác nhận:

- Phản hồi là metadata JSON của Keycloak, không phải trang mặc định của proxy.
- `issuer` có đúng `/realms/learning-lab`.
- Scheme và hostname khớp URL bên ngoài đã chọn.
- Endpoint không vô tình trỏ về `master`, `localhost` hoặc tên dịch vụ nội bộ ngoài thiết kế.

Có thể so sánh với issuer của `master` để thấy chúng là hai không gian phát hành khác nhau. Việc metadata của hai realm dùng cùng một máy chủ không làm token của chúng có thể được ứng dụng chấp nhận thay thế cho nhau.

### 6.1. Vì sao kiểm tra này phải làm sớm?

Nếu ứng dụng được cấu hình tin issuer của `master` rồi sau đó mới chuyển người dùng sang `learning-lab`, luồng đăng nhập có thể gặp lỗi issuer hoặc API từ chối token. Kiểm tra discovery trước khi tạo client giúp tránh sao chép URL sai sang nhiều nơi.

Một token có chữ ký hợp lệ vẫn phải thuộc issuer được API cho phép và có audience phù hợp. Không sửa bộ xác minh thành “chấp nhận mọi realm trên máy chủ” để làm cho bài lab hoạt động.

## 7. Bước 5: tạo người dùng thử nghiệm trong đúng realm

Trở lại Admin Console và kiểm tra bộ chọn đang là `learning-lab` ngay trước khi tạo user.

1. Mở chức năng quản lý người dùng của realm.
2. Tạo người dùng có username `learner01`.
3. Bật người dùng theo cấu hình giao diện.
4. Nếu cần email, dùng `learner01@example.test` để biểu thị dữ liệu giả.
5. Lưu người dùng.
6. Mở lại chi tiết để xác nhận user nằm trong `learning-lab`.

Không dùng email hoặc mật khẩu của tài khoản cá nhân thật làm dữ liệu lab. Không gán quyền quản trị để phục vụ một lần đăng nhập của người dùng thông thường.

### 7.1. Đặt mật khẩu khởi tạo

Trong phần quản lý credential của người dùng, đặt một mật khẩu tạm dành riêng cho lab. Khi đánh dấu mật khẩu là tạm thời, lần đăng nhập đầu có thể yêu cầu người dùng đổi mật khẩu.

Lựa chọn này giúp quan sát một required action thường gặp:

```text
Nhập mật khẩu tạm
    -> Xác thực thành công
    -> Thực hiện yêu cầu đổi mật khẩu
    -> Tiếp tục vào ứng dụng hoặc trang tài khoản
```

Nếu xuất hiện thêm bước bắt buộc khác, đối chiếu required actions và cấu hình realm. Không kết luận tài khoản bị lỗi chỉ vì lần đăng nhập đầu chưa đi thẳng tới trang đích.

Việc đặt mật khẩu bằng giao diện quản trị là tác vụ có quyền cao. Trong môi trường thật, cần quản lý cách giao mật khẩu hoặc kích hoạt tài khoản phù hợp; không sao chép quy trình lab thành cách gửi mật khẩu qua kênh không được bảo vệ.

## 8. Bước 6: đăng nhập bằng hồ sơ người dùng

Dùng hồ sơ trình duyệt người dùng để tránh nhầm cookie với phiên quản trị. Một cách kiểm tra cơ bản là mở trang tài khoản của realm, nếu tính năng này được triển khai và cho phép:

```text
https://id.auth-lab.test:8443/realms/learning-lab/account/
```

Trang tài khoản sử dụng các thành phần tích hợp sẵn của Keycloak. Nó hữu ích để kiểm tra người dùng đăng nhập được trong realm, nhưng không thay thế bài tích hợp client ứng dụng riêng.

Thực hiện:

1. Mở URL trang tài khoản bằng hồ sơ người dùng.
2. Xác nhận luồng đăng nhập đang thuộc realm `learning-lab`.
3. Đăng nhập bằng `learner01` và mật khẩu khởi tạo.
4. Hoàn tất đổi mật khẩu nếu được yêu cầu.
5. Xác nhận trang hiển thị thông tin của người dùng lab.
6. Đăng xuất theo luồng giao diện.

Nếu trang tài khoản không có trong phạm vi tính năng của môi trường, có thể dùng client thử nghiệm được cấu hình ở bài tiếp theo để xác minh cùng mục tiêu. Không tạo một client có quyền quản trị chỉ để thay thế trang kiểm tra này.

### 8.1. Những gì lần đăng nhập này chứng minh

Một lần đăng nhập thành công chứng minh rằng:

- Realm đang hoạt động và luồng xác thực cơ bản có thể chạy.
- User và credential được xử lý trong realm dự kiến.
- Trình duyệt có thể đi qua các redirect cần thiết của luồng đang dùng.

Nó chưa chứng minh API nghiệp vụ đã kiểm tra audience hoặc phân quyền đúng. Các vấn đề đó cần được kiểm tra khi có client và resource server tương ứng.

## 9. Kiểm tra ranh giới giữa hai realm

Realm tách người dùng và cấu hình theo không gian quản lý. Một username giống nhau ở hai realm không làm chúng tự trở thành cùng một tài khoản.

Ví dụ:

```text
Realm learning-lab:
    username = learner01
    subject = một định danh thuộc issuer learning-lab

Realm khác:
    username = learner01
    subject = một định danh trong không gian của realm đó
```

Nếu sau này hai realm cùng liên kết một nhà cung cấp danh tính, người dùng có thể được ánh xạ theo cấu hình federation hoặc brokering. Đó là một thiết kế liên kết có chủ đích, không phải hành vi có được chỉ vì đặt cùng username.

Các kiểm tra nên làm sau bài này:

| Kiểm tra | Kết quả cần thấy |
| --- | --- |
| Bộ chọn realm trước khi tạo user | `learning-lab` |
| Metadata discovery | Issuer của `learning-lab` |
| Trang tài khoản được mở | URL thuộc realm `learning-lab` |
| User `learner01` | Nằm trong danh sách người dùng của realm lab |
| Quyền của người dùng lab | Không có quyền quản trị nền tảng do bài này cấp |
| Client ứng dụng mới ở các bài tiếp theo | Được tạo trong realm lab đã chọn |
| Thành phần tích hợp sẵn của `master` | Không bị xóa hoặc sửa để phục vụ bài |

Không cần thử đoán mật khẩu hoặc thực hiện hàng loạt đăng nhập sai vào `master` để chứng minh sự tách biệt. Bộ chọn realm, metadata và cấu hình đối tượng đã cung cấp bằng chứng trực tiếp hơn cho mục tiêu của bài.

## 10. Chẩn đoán các lỗi thường gặp

### Không thấy thao tác tạo realm

Tài khoản có thể không có quyền tạo realm hoặc đang ở giao diện không cung cấp thao tác đó. Kiểm tra tài khoản và phạm vi quyền với người quản lý môi trường. Không cấp một gói quyền quản trị rộng cho người dùng ứng dụng để xử lý vấn đề này.

### Realm tạo xong nhưng discovery trả `404`

Kiểm tra tên realm, chữ hoa chữ thường trong URL, trạng thái bật realm và context path thực tế. Đồng thời xác nhận proxy đang chuyển request tới đúng Keycloak.

### Issuer vẫn chứa `/realms/master`

Có thể đang mở nhầm discovery URL hoặc đã sao chép biến môi trường cũ. Kiểm tra đầy đủ URL đang gọi trước khi sửa cấu hình ký token hay trust của API.

### Issuer chứa hostname hoặc cổng nội bộ

Đây có thể là vấn đề cấu hình hostname hoặc proxy. Sửa địa chỉ công bố và cách nhận thông tin chuyển tiếp phù hợp. Không sửa ứng dụng để tin hàng loạt issuer ngoài kế hoạch chỉ nhằm che sự không nhất quán.

### Tạo user nhưng không đăng nhập được

Kiểm tra user có ở đúng realm, đang bật, đã có credential và có required action nào đang chờ. Quan sát sự kiện hoặc thông báo theo quyền vận hành được cấp, tránh đưa mật khẩu vào log.

### Không nhận được email xác minh hoặc khôi phục

Xem môi trường có SMTP hoạt động và địa chỉ nhận thực sự dùng được không. Email `example.test` trong bài là dữ liệu giả, không phải hộp thư để nhận thông báo.

### Giao diện vẫn hiển thị tài khoản cũ

Kiểm tra hồ sơ trình duyệt và phiên SSO đang được dùng. Xác định đó là phiên quản trị hay phiên người dùng của realm lab trước khi xóa trạng thái.

### Client của ứng dụng đã bị tạo nhầm trong `master`

Xác định cấu hình nào thuộc ứng dụng thử nghiệm và tạo lại đúng trong realm lab. Sau khi ứng dụng đã chuyển issuer và endpoint, có thể dọn các đối tượng thử nghiệm nhầm theo quyền và quy trình của môi trường. Không xóa các client tích hợp sẵn hoặc đối tượng không rõ mục đích.

## 11. Ghi nhận cấu hình để dùng cho các bài tiếp theo

Sau khi thực hành, lưu lại các giá trị cấu hình không nhạy cảm theo quy ước của nhóm:

```text
Realm: learning-lab
Base URL: https://id.auth-lab.test:8443
Issuer: https://id.auth-lab.test:8443/realms/learning-lab
Discovery URL: https://id.auth-lab.test:8443/realms/learning-lab/.well-known/openid-configuration
Người dùng thử nghiệm: learner01
Mục đích: thực hành client, role, group và luồng đăng nhập
```

Không đưa password, client secret, cookie hoặc token vào ghi chú cấu hình chia sẻ. Nếu xuất cấu hình realm, phải hiểu loại export đó chứa gì, có dữ liệu nhạy cảm nào và có phục hồi đầy đủ được môi trường hay không. Một bản export chọn lọc từ giao diện không nên mặc nhiên được coi là bản sao lưu hoàn chỉnh của hệ thống.

Nếu muốn bắt đầu lại bài, ưu tiên dọn hoặc tạo lại đúng realm lab theo quy trình đã được cho phép. Không reset cả Keycloak hoặc xóa `master` để làm sạch một bài thực hành ứng dụng.

## 12. Tiêu chí hoàn thành

Bài thực hành đạt khi:

- Có realm `learning-lab` riêng, đang bật và đúng mục đích thử nghiệm.
- Các đối tượng ứng dụng của bài được đặt trong realm này.
- Discovery trả về issuer đúng địa chỉ đã chọn.
- Có người dùng lab với credential và required actions được hiểu rõ.
- Người dùng có thể hoàn tất đăng nhập thử trong đúng realm bằng luồng được cung cấp.
- Không cấp quyền quản trị nền tảng cho người dùng chỉ để đăng nhập ứng dụng.
- Không thay đổi hoặc xóa các thành phần quản trị tích hợp sẵn của `master` để phục vụ lab.

Thói quen kiểm tra realm hiện tại trước khi tạo user, client hoặc role giúp tránh sai phạm vi ngay từ đầu. Khi chuyển sang các bài phân quyền, MFA, federation hoặc quản lý phiên, realm thử nghiệm riêng sẽ là nơi kiểm chứng hành vi với issuer và ranh giới danh tính đã rõ ràng.