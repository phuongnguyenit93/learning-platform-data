# Brute-force detection cùng đánh đổi về khóa tài khoản

Brute-force detection của Keycloak làm chậm hoặc chặn các lần xác thực sai lặp lại. Cơ chế này giúp giảm số lần một kẻ tấn công có thể thử mật khẩu, OTP hoặc mã khôi phục. Tuy nhiên, nếu chỉ cần biết username là có thể làm tài khoản bị khóa, chính cơ chế bảo vệ cũng có thể trở thành công cụ gây từ chối dịch vụ cho người dùng hợp lệ.

Vì vậy, cấu hình tốt không chỉ hỏi “khóa sau bao nhiêu lần sai”, mà còn phải cân bằng khả năng chống đoán credential, ảnh hưởng đến đăng nhập thật, khả năng khôi phục và năng lực vận hành. Bài học trình bày mô hình xử lý của Keycloak, cách đọc các tham số và cách kiểm thử chính sách trong một nền tảng danh tính tập trung.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt brute force, password spraying và credential stuffing.
- Đọc các tham số đếm thất bại, thời gian chờ và đặt lại bộ đếm.
- So sánh khóa tạm thời, khóa vĩnh viễn và chế độ kết hợp.
- Nhận diện rủi ro kẻ tấn công chủ động khóa tài khoản của người khác.
- Xem trạng thái và xử lý mở khóa bằng công cụ quản trị phù hợp.
- Thiết kế các lớp bảo vệ, quan sát và kiểm thử cho nhiều client hoặc nhiều node.

Các ví dụ sử dụng cấu hình quản trị và HTTP chung, không phụ thuộc Java, Spring hoặc framework ứng dụng.

## 2. Các kiểu tấn công cần phân biệt

| Kiểu | Mẫu hành vi | Giới hạn của khóa theo tài khoản |
| --- | --- | --- |
| Brute force tập trung | Thử nhiều credential cho một user | Bộ đếm của user dễ nhận ra mẫu này |
| Password spraying | Thử rất ít mật khẩu phổ biến trên nhiều user | Mỗi user có thể chưa chạm ngưỡng |
| Credential stuffing | Thử các cặp tài khoản/mật khẩu đã bị lộ | Một cặp đúng có thể thành công ngay, không cần nhiều lần sai |
| Đoán OTP | Thử nhiều mã sau khi đã biết hoặc vượt qua yếu tố đầu | Cần kiểm soát thất bại của yếu tố bổ sung |
| Khóa tài khoản có chủ đích | Cố tình nhập sai cho user mục tiêu | Có thể kích hoạt khóa mà không cần biết mật khẩu đúng |

Một bộ đếm trên user là một lớp bảo vệ cần thiết cho những mẫu thích hợp, nhưng không tự giải quyết mọi kiểu lạm dụng đăng nhập.

## 3. Keycloak bảo vệ ở đâu?

Trong Admin Console, cấu hình thường nằm tại:

```text
Realm settings → Security defenses → Brute force detection
```

Cần kiểm tra đúng realm và phiên bản. Tài liệu hiện hành mô tả brute-force detection mặc định chưa được bật và các chế độ khóa tương ứng. Không suy ra một realm đang được bảo vệ chỉ vì nó có màn hình cấu hình.

Keycloak áp dụng cơ chế này cho các phương thức dễ bị đoán như mật khẩu, OTP và recovery code theo khả năng phiên bản. Không coi đây là một lớp chặn mạng chung cho tất cả request hoặc mọi phương thức xác thực. [Hướng dẫn Keycloak về brute force attacks](https://www.keycloak.org/docs/latest/server_admin/index.html#_brute_force_attacks).

### 3.1. Phạm vi tập trung ảnh hưởng nhiều ứng dụng

Một user trong cùng realm có thể đăng nhập qua nhiều client. Trạng thái bảo vệ của user tại Keycloak có thể tác động tới việc xác thực ở nhiều ứng dụng đó, không chỉ trang vừa nhập sai.

Do đó, việc một ứng dụng cũ tự động gửi lại credential sai có thể làm người dùng gặp lỗi khi đăng nhập ứng dụng khác. Khi chẩn đoán, cần xem client và đường xác thực gây thất bại, không chỉ ứng dụng nơi user báo lỗi.

### 3.2. Khóa xác thực khác thu hồi mọi quyền truy cập

Không giả định khóa brute force tự chấm dứt mọi phiên SSO, hủy mọi refresh token hoặc làm mọi access token JWT bị API từ chối ngay.

Nếu mục tiêu là xử lý tài khoản đã bị xâm nhập, cần xem riêng trạng thái phiên, token, IdP upstream và thông tin xác thực. Brute-force detection không thay thế một quy trình thu hồi truy cập.

## 4. Ba chế độ khóa và đánh đổi chính

### 4.1. Khóa tạm thời

User bị hạn chế xác thực trong một khoảng chờ. Sau khoảng đó, hệ thống có thể cho thử lại nếu không có điều kiện khóa khác.

Ưu điểm là người dùng có thể tự phục hồi sau khi nhập sai vô ý. Nhược điểm là kẻ tấn công có thể tiếp tục gây các đợt chờ, còn cơ chế khóa không tự chứng minh tài khoản đã an toàn.

### 4.2. Khóa vĩnh viễn

“Vĩnh viễn” ở đây có nghĩa không tự hết hạn như một khoảng chờ thông thường; cần thao tác quản trị phù hợp để cho phép tài khoản hoạt động lại.

Cách này dừng chuỗi thử cho tới khi có người xử lý, nhưng tăng rủi ro từ chối dịch vụ có chủ đích và chi phí hỗ trợ. Một username dễ đoán có thể trở thành mục tiêu bị khóa trước thời điểm quan trọng.

### 4.3. Khóa vĩnh viễn sau một số lần khóa tạm

Chế độ kết hợp áp dụng khóa tạm trước, rồi có thể chuyển sang khóa vĩnh viễn theo bộ đếm và ngưỡng được cấu hình.

Không coi một lần khóa tạm tương đương một lần nhập sai. Bộ đếm khóa và bộ đếm thất bại có vai trò khác nhau; quick-login protection, đăng nhập thành công và khoảng đặt lại cũng có thể tác động theo thuật toán của phiên bản.

| Chế độ | Khả năng người dùng tự phục hồi | Rủi ro gây khóa có chủ đích | Yêu cầu vận hành |
| --- | --- | --- | --- |
| Tạm thời | Có sau cửa sổ chờ phù hợp | Vẫn tồn tại, có thể bị lặp lại | Theo dõi và xử lý nguồn gây sai liên tục |
| Vĩnh viễn | Thường cần quản trị | Cao nếu username đã biết và ngưỡng dễ kích hoạt | Quy trình xác minh và mở khóa sẵn sàng |
| Kết hợp | Có ở giai đoạn đầu | Tăng khi chuyển sang khóa vĩnh viễn | Hiểu rõ các bộ đếm và ngưỡng chuyển chế độ |

Không có chế độ phù hợp cho mọi đối tượng. Cổng người học công khai, tài khoản vận hành nội bộ và tài khoản quản trị có mô hình sử dụng và khả năng hỗ trợ khác nhau.

## 5. Các tham số cần hiểu theo nhóm

| Tham số | Vai trò |
| --- | --- |
| Max Login Failures | Ngưỡng thất bại dùng trong quyết định khóa hoặc tính thời gian chờ |
| Strategy to increase wait time | Cách tăng thời gian chờ, chẳng hạn By multiples hoặc Linear |
| Wait Increment | Đơn vị thời gian tăng thêm theo chiến lược |
| Max Wait | Trần thời gian khóa tạm được áp dụng theo cơ chế tương ứng |
| Failure Reset Time | Khoảng không có thất bại tương ứng để bộ đếm được đặt lại theo thuật toán |
| Quick Login Check Milliseconds | Khoảng thời gian dùng để nhận diện các lần thất bại quá sát nhau |
| Minimum Quick Login Wait | Khoảng chờ tối thiểu do cơ chế quick login áp dụng |
| Maximum temporary Lockouts | Tham số chuyển từ khóa tạm sang khóa vĩnh viễn trong chế độ kết hợp |
| Maximum Secondary Authentication Failures | Ngưỡng riêng liên quan thất bại yếu tố thứ hai khi được phiên bản hỗ trợ và bật |

Không nhập các số theo một ảnh chụp cũ mà không kiểm tra đơn vị. Milliseconds, seconds, minutes và hours khác nhau đáng kể. Tên tham số, mặc định và những field xuất hiện theo chế độ có thể thay đổi theo phiên bản.

### 5.1. Failure Reset Time không phải lịch dọn bộ đếm cố định

Không nên hiểu tham số này là “đúng mỗi một giờ, mọi user được xóa lỗi một lần”. Tài liệu thuật toán mô tả việc xét thời gian giữa thất bại hiện tại và thất bại trước đó để đặt lại bộ đếm trong các chế độ tương ứng.

Nếu có các thất bại lặp lại, thời điểm phục hồi có thể khác điều người vận hành dự đoán từ một lịch cố định.

### 5.2. Max Wait và Failure Reset Time cần phối hợp

Nếu bộ đếm được reset quá sớm so với khoảng chờ đang muốn tăng, chiến lược có thể không đạt được mức chờ dự kiến. Tài liệu Keycloak khuyến nghị Failure Reset Time lớn hơn Max Wait cho thuật toán được mô tả.

Ngược lại, giữ lịch sử lỗi quá lâu có thể làm những sai sót rời rạc tích lũy và ảnh hưởng người dùng thật. Cần chọn theo dữ liệu sử dụng và kiểm thử, không chỉ theo trực giác “lâu hơn thì an toàn hơn”.

## 6. Cách tính thời gian chờ trong một ví dụ

Dùng bộ số **chỉ để học thuật toán**, không phải cấu hình đề xuất mặc định cho production:

```text
N = Max Login Failures = 5
W = Wait Increment = 30 giây
C = Max Wait = 180 giây
Failure Reset Time = 3600 giây
```

Gọi `n` là số thất bại đang được bộ đếm ghi nhận. Tạm bỏ qua quick-login protection và các điều kiện khóa khác để so sánh hai chiến lược.

### 6.1. By multiples

Thời gian chờ cơ sở:

```text
wait_base = W × floor(n / N)
wait_effective = min(wait_base, C)
```

Thời gian tăng khi bộ đếm đi qua các bội số của ngưỡng.

### 6.2. Linear

Trong phần chưa chạm ngưỡng, chờ cơ sở bằng 0. Khi đã chạm ngưỡng:

```text
wait_base = W × (1 + n - N)
wait_effective = min(wait_base, C)
```

Có thể viết gộp phần chưa đạt ngưỡng bằng `max(0, W × (1 + n - N))` cho ví dụ này.

### 6.3. So sánh

| `n` được ghi nhận | By multiples | Linear |
| --- | --- | --- |
| 1–4 | 0 giây | 0 giây |
| 5 | 30 giây | 30 giây |
| 6 | 30 giây | 60 giây |
| 7 | 30 giây | 90 giây |
| 9 | 30 giây | 150 giây |
| 10 | 60 giây | 180 giây |
| 15 | 90 giây | 180 giây |

Bảng không có nghĩa cứ gửi 15 HTTP request thật nhanh là bộ đếm chắc chắn đạt 15. Tài liệu Keycloak nêu rằng thất bại khi tài khoản đang bị khóa tạm không làm `count` tăng theo cùng cách. Để quan sát các hàng sau ngưỡng, phải xét các lần thử được phép diễn ra sau thời gian chờ, đồng thời chưa làm bộ đếm reset.

Công thức, cách giới hạn Max Wait và nhánh quick login được mô tả trong [thuật toán brute-force detection của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_brute_force_attacks).

### 6.4. Quick login có thể gây chờ trước ngưỡng chính

Nếu các lần thất bại quá sát nhau và thời gian chờ theo ngưỡng chưa dương, cơ chế quick login có thể áp dụng Minimum Quick Login Wait.

Vì vậy, người dùng hoặc bộ kiểm thử có thể gặp khóa tạm trước số lần mà họ dự đoán chỉ từ Max Login Failures. Đây là lý do phải ghi thời điểm từng lần thử thay vì chỉ đếm số lần bấm nút.

## 7. Vòng đời bộ đếm không giống số dòng log

Một mô hình khái niệm cho khóa tạm:

```mermaid
flowchart TD
    A[Nhận một lần xác thực liên quan] --> B{Đang bị khóa?}
    B -->|Có| C[Từ chối theo trạng thái khóa]
    B -->|Không| D[Thực hiện xác thực phù hợp]
    D --> E{Kết quả?}
    E -->|Thành công| F[Cập nhật/reset bộ đếm theo cơ chế]
    E -->|Thất bại| G[Xét khoảng reset và tăng bộ đếm]
    G --> H[Tính wait theo chiến lược và quick-login]
    H --> I{Có điều kiện khóa?}
    I -->|Có| J[Cập nhật trạng thái khóa]
    I -->|Không| K[Cho phép lần thử tiếp theo theo chính sách]
```

Sơ đồ không thay thế thuật toán chi tiết của từng phiên bản, nhất là chế độ kết hợp và bộ đếm yếu tố thứ hai.

Những điểm cần giữ:

- Một request bị chặn vì đã khóa không nhất thiết là một lần kiểm tra mật khẩu mới.
- Đăng nhập thành công có thể đặt lại các bộ đếm tương ứng.
- Các log event, bộ đếm tổng và bộ đếm riêng của yếu tố thứ hai không phải cùng một đại lượng.
- Mật khẩu đúng không tự chứng minh người dùng đã hoàn thành toàn bộ MFA và vào ứng dụng.

Khi có nhiều authenticator trong một flow, cần kiểm thử những sự kiện thành công/thất bại mà các authenticator thực sự báo cho cơ chế bảo vệ.

## 8. Bảo vệ OTP và thất bại yếu tố thứ hai

Kẻ tấn công đã biết mật khẩu có thể tập trung vào đoán OTP. Nếu chỉ quan sát tổng thất bại password hoặc chỉ thấy bước đầu thành công, nhóm vận hành có thể bỏ sót việc yếu tố thứ hai đang bị thử liên tục.

Các bản Keycloak có hỗ trợ **Maximum Secondary Authentication Failures** cung cấp một ngưỡng riêng cho những thất bại yếu tố bổ sung thích hợp, được tài liệu hiện hành mô tả với OTP. Khi cơ chế này được bật và vượt ngưỡng, tài khoản có thể bị khóa vĩnh viễn.

Điểm cần chú ý là cơ chế riêng này có thể tác động ngay cả khi chế độ brute force chính là tạm thời. Không hứa với người dùng rằng “mọi khóa đều tự hết sau Max Wait” nếu còn một đường dẫn tới khóa vĩnh viễn.

Cần thử:

```text
Mật khẩu sai nhiều lần
Mật khẩu đúng rồi OTP sai nhiều lần
OTP thành công sau một chuỗi sai
Hủy và bắt đầu lại luồng xác thực
User có phương thức thứ hai khác ngoài OTP
```

Không mặc định mọi authenticator đều dùng cùng bộ đếm thứ hai. Kiểm tra đúng khả năng và thuật toán của bản đang chạy. [Keycloak về secondary authentication failures lockout](https://www.keycloak.org/docs/latest/server_admin/index.html#_brute_force_attacks).

## 9. Đánh đổi: chống đoán credential và từ chối dịch vụ

### 9.1. Ngưỡng thấp làm giảm thử nhưng tăng ảnh hưởng lỗi thật

Người dùng có thể nhập sai vì:

- Bàn phím hoặc bộ gõ khác với dự kiến.
- Password manager giữ thông tin cũ.
- Một ứng dụng hoặc thiết bị tiếp tục dùng mật khẩu đã thay đổi.
- Đồng hồ hoặc quy trình sử dụng OTP có vấn đề.
- Người dùng không phân biệt các tài khoản/realm.

Ngưỡng quá thấp hoặc khoảng chờ quá dài có thể biến các lỗi này thành mất khả năng làm việc kéo dài.

### 9.2. Kẻ tấn công có thể chủ động khóa tài khoản

Nếu một tài khoản bị khóa chỉ bởi các lần nhập sai, kẻ tấn công không cần biết mật khẩu để gây ảnh hưởng. Với username công khai hoặc dễ đoán, họ có thể nhắm vào người dùng cụ thể.

Khóa vĩnh viễn làm chi phí khôi phục cao hơn. Ngay cả khóa tạm cũng có thể gây tác động lớn nếu bị tái kích hoạt đúng lúc người dùng cần đăng nhập.

Keycloak nêu rõ rủi ro denial of service này trong tài liệu brute-force detection. Cần bổ sung kiểm soát nguồn và quan sát thay vì chỉ hạ ngưỡng tài khoản. [Đánh đổi được Keycloak mô tả](https://www.keycloak.org/docs/latest/server_admin/index.html#_brute_force_attacks).

### 9.3. Password spraying có thể nằm dưới ngưỡng từng user

Một mẫu ít thất bại trên rất nhiều tài khoản có thể không làm một user riêng lẻ bị khóa. Hệ thống cần phát hiện mẫu ở cấp nhiều user, client, nguồn mạng và thời gian.

### 9.4. Credential stuffing có thể dùng credential đúng

Bộ đếm sai không ngăn được một lần đăng nhập bằng mật khẩu bị lộ nhưng còn đúng. Cần phối hợp chính sách mật khẩu, hạn chế sử dụng mật khẩu đã lộ theo khả năng hệ thống, MFA/passkey và giám sát đăng nhập bất thường.

Không thông báo “tài khoản không thể bị chiếm” chỉ vì brute-force detection đã bật.

## 10. Bảo vệ nhiều lớp mà không tạo một điểm nghẽn mới

| Lớp | Mục đích | Rủi ro cần tránh |
| --- | --- | --- |
| Keycloak theo user | Hạn chế thử lặp lại vào tài khoản | Bị dùng để khóa user mục tiêu |
| Reverse proxy/API gateway/WAF | Giới hạn tải và nguồn lạm dụng trước khi xử lý sâu | Chặn nhầm nhiều user cùng NAT/VPN |
| Phát hiện liên tài khoản | Nhận ra spraying, nguồn phân tán hoặc client lỗi | Chỉ nhìn từng IP hoặc một ngưỡng đơn lẻ |
| MFA/passkey | Giảm khả năng mật khẩu bị lộ dẫn ngay tới chiếm tài khoản | Flow yếu hoặc recovery tạo đường bỏ qua |
| Quan sát và hỗ trợ | Phát hiện, xác minh, mở khóa và xử lý nguyên nhân | Mở khóa tự động vô điều kiện hoặc gây chậm phục hồi |

### 10.1. Rate limiting theo IP chưa đủ

Một botnet có thể phân tán nhiều IP. Ngược lại, nhiều người dùng hợp lệ có thể dùng chung IP của trường học hoặc doanh nghiệp.

Chính sách giới hạn cần xem đồng thời nguồn, tài khoản mục tiêu, client và tổng lưu lượng theo khả năng hạ tầng. Không dùng một ngưỡng IP quá chặt cho toàn bộ điểm đăng nhập mà chưa thử mẫu NAT thực tế.

### 10.2. Xác định đúng địa chỉ nguồn sau proxy

Nếu Keycloak chỉ thấy IP của reverse proxy, log và các quyết định dựa vào nguồn có thể mất ý nghĩa. Ngược lại, tin một forwarded header do client tùy ý gửi có thể làm dữ liệu nguồn sai.

Cần cấu hình proxy tin cậy và đường đi mạng theo mô hình triển khai. Không dùng việc đổi một header trong request làm bằng chứng đáng tin về nguồn đăng nhập.

### 10.3. Hạn chế tải trước những bước tốn tài nguyên

Các request xác thực sai vẫn có thể gây chi phí xử lý. Rate limiting hoặc kiểm soát ở lớp biên giúp bảo vệ năng lực phục vụ; khóa theo tài khoản không tự bảo đảm hệ thống chịu được mọi tải tấn công.

Những biện pháp bổ sung như challenge tương tác cần được đánh giá theo khả năng tích hợp, khả năng tiếp cận và tác động UX. Không coi một CAPTCHA đặt ở một màn hình là tự bảo vệ mọi endpoint xác thực.

## 11. Quan sát trạng thái khóa và xử lý mở khóa

### 11.1. Không chỉ đọc field enabled của user

Trạng thái tạm khóa do brute force khác trạng thái tài khoản bị vô hiệu hóa theo quản trị. Các bản Keycloak có thay đổi về cách biểu diễn user tạm khóa trong API user.

Tài liệu nâng cấp nêu cần dùng endpoint Attack Detection để kiểm tra trạng thái khóa tạm, thay vì suy ra chỉ từ `enabled` trong UserRepresentation. [Hướng dẫn Keycloak về đọc user tạm khóa](https://www.keycloak.org/docs/latest/upgrading/index.html).

### 11.2. Đọc trạng thái brute force

Yêu cầu minh họa:

```http
GET /admin/realms/training/attack-detection/brute-force/users/USER_ID HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

`USER_ID` là định danh nội bộ đúng của user trong realm, không phải username hoặc email.

Phản hồi là một đối tượng trạng thái; các field cụ thể cần đối chiếu bản triển khai. Hệ thống hỗ trợ nên hiển thị dữ liệu theo đúng ý nghĩa về số thất bại, trạng thái/thời điểm khóa và nguồn thất bại nếu có.

### 11.3. Xóa trạng thái thất bại của một user

API được tài liệu hóa:

```http
DELETE /admin/realms/training/attack-detection/brute-force/users/USER_ID HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
```

Tài liệu mô tả thao tác này xóa các thất bại đăng nhập của user và có thể giải phóng user đang bị khóa tạm. Không mặc định nó giải quyết mọi trạng thái vô hiệu hóa hay mọi nguyên nhân không đăng nhập được. [Keycloak Admin REST API, Attack Detection](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Không dùng endpoint xóa trạng thái của tất cả user để xử lý một trường hợp đơn lẻ. Danh tính quản trị phải có quyền phù hợp và được giữ ở công cụ vận hành/backend, không đưa token quản trị cho người dùng cuối.

### 11.4. Quy trình mở khóa cần xử lý nguyên nhân

1. Xác định đúng realm/user và trạng thái khóa.
2. Phân biệt nhập sai vô ý, client dùng credential cũ, tấn công có chủ đích và dấu hiệu tài khoản bị lộ.
3. Xác minh người yêu cầu theo quy trình hỗ trợ.
4. Xử lý nguồn gây thất bại tiếp diễn trong phạm vi có thể.
5. Xóa trạng thái thất bại hoặc khôi phục trạng thái tài khoản bằng thao tác phù hợp.
6. Đọc lại trạng thái và thử đăng nhập có kiểm soát.
7. Theo dõi xem tài khoản có bị khóa trở lại hay không.

Nếu tài khoản bị vô hiệu hóa vì một quyết định nghiệp vụ khác, không bật lại chỉ vì nhận yêu cầu “mở khóa brute force”. Nếu nghi lộ credential, mở khóa mà không xử lý credential và phiên liên quan không hoàn thành việc bảo vệ tài khoản.

## 12. Thông báo cho người dùng và tránh dò tài khoản

Tài liệu Keycloak mô tả thông báo lỗi mặc định khi bị khóa có thể giống lỗi username/password không hợp lệ để không tiết lộ trạng thái khóa cho người ngoài.

Ứng dụng hoặc theme không nên vô tình phá mục tiêu này bằng một thông báo công khai như:

```text
Username này tồn tại và còn đúng 2 lần thử trước khi bị khóa.
```

Tuy nhiên, người dùng hợp lệ vẫn cần một đường hỗ trợ dễ hiểu, chẳng hạn thử lại sau, dùng quy trình khôi phục phù hợp hoặc liên hệ hỗ trợ theo chính sách.

Thông báo chi tiết có thể được cung cấp trong ngữ cảnh đã xác minh đáng tin cậy hơn. Cần kiểm soát tần suất thông báo để kẻ tấn công không biến một chuỗi nhập sai thành đợt spam email/SMS cho nạn nhân.

## 13. Chính sách theo bối cảnh sử dụng

Không đưa một bộ số vào mọi realm chỉ vì nó từng hoạt động ở môi trường khác.

| Bối cảnh | Ưu tiên cần cân nhắc |
| --- | --- |
| Cổng người học công khai | Khả năng tự phục hồi, chống khóa có chủ đích, tải lớn và hỗ trợ số đông |
| Ứng dụng nhân viên nội bộ | Tích hợp nguồn danh tính, nhiều user cùng mạng, client cũ giữ credential |
| Tài khoản quản trị | Hạn chế bề mặt truy cập, phương thức mạnh, giám sát và đường khôi phục được kiểm soát |
| Tổ chức có thời điểm cao điểm | Ảnh hưởng của khóa nhầm trước kỳ thi, đăng ký hoặc vận hành quan trọng |

Khi điều chỉnh, quan sát cả hai phía:

```text
Số lần đoán bị hạn chế và khả năng phát hiện lạm dụng
```

và:

```text
Tỷ lệ user hợp lệ bị chặn, thời gian phục hồi, tải hỗ trợ
```

Một cấu hình khiến rất ít người đăng nhập thành công không tự chứng minh hiệu quả bảo mật cao.

## 14. Nhiều node, federation và IdP upstream

### 14.1. Tính nhất quán giữa các node

Kiểm thử qua nhiều node để xác minh các lần thất bại và trạng thái khóa được xử lý nhất quán theo kiến trúc được hỗ trợ.

Không dựa vào sticky session như lý do bỏ qua việc kiểm tra khi failover. Cũng không khởi động lại một node như một phương pháp mở khóa chuẩn; trạng thái và cơ chế lưu trữ có vòng đời riêng.

### 14.2. LDAP hoặc nguồn credential bên ngoài

Một user có thể chịu cả chính sách khóa của Keycloak và của thư mục bên ngoài. Một bộ đếm được xóa ở Keycloak không tự mở khóa tài khoản tại LDAP/Active Directory hoặc nguồn tương ứng.

Cần xác định credential được kiểm tra ở đâu và lỗi phát sinh từ lớp nào. Nếu hai lớp có chính sách không được phối hợp, người dùng có thể hết thời gian chờ ở một lớp nhưng vẫn bị từ chối ở lớp khác.

### 14.3. Keycloak làm broker

Nếu mật khẩu được nhập ở IdP upstream, khả năng kiểm soát thất bại mật khẩu nằm chủ yếu ở nơi thực hiện xác thực đó. Không giả định mọi lần mật khẩu sai tại upstream đều được cộng giống nhau vào bộ đếm local Keycloak.

Ngược lại, nếu Keycloak còn chạy OTP local sau broker, bước đó có cơ chế thất bại riêng cần kiểm thử. Giám sát nên liên kết các tầng phù hợp mà không thu thập token hoặc credential nhạy cảm vào log.

## 15. Chỉ số và bằng chứng vận hành

Các nhóm thông tin hữu ích:

| Nhóm | Ví dụ |
| --- | --- |
| Thất bại | Theo realm, client, user mục tiêu và nguồn phù hợp |
| Khóa | Số khóa tạm, khóa vĩnh viễn, nguyên nhân và thời gian |
| Phục hồi | Số lần mở khóa, thời gian xử lý, tỷ lệ khóa lại |
| Mẫu liên tài khoản | Một nguồn nhắm nhiều user hoặc nhiều nguồn nhắm một user |
| Tác động thực | User hợp lệ bị chặn và khối lượng yêu cầu hỗ trợ |

Cần cấu hình lưu sự kiện/log phù hợp; không giả định mọi dashboard có sẵn hoặc mọi field đều được ghi tự động. Không ghi mật khẩu, OTP, recovery code, cookie hay token quản trị.

Một bản ghi mở khóa có thể gồm:

```json
{
  "action": "CLEAR_USER_LOGIN_FAILURES",
  "realm": "training",
  "targetUserId": "USER_ID",
  "reason": "STALE_CREDENTIAL_ON_OLD_DEVICE",
  "performedBy": "support-operator-12",
  "verification": "STATUS_RECHECKED"
}
```

Đây là mô hình gợi ý cho hệ thống vận hành, không phải định dạng event bắt buộc của Keycloak.

## 16. Kiểm thử có kiểm soát

Chỉ dùng realm và tài khoản thử nghiệm do nhóm kiểm soát, với số lần thử được giới hạn. Không dùng tài khoản thật đang cần phục vụ để tìm hiểu thời điểm bị khóa.

### 16.1. Ma trận kiểm thử

| Ca | Điều cần xác minh |
| --- | --- |
| Một vài lần mật khẩu sai rồi đúng | Hành vi reset bộ đếm phù hợp |
| Đạt ngưỡng chiến lược chính | Thời điểm bắt đầu chờ đúng |
| Thất bại rất sát nhau | Quick-login protection có thể tác động trước ngưỡng |
| Thử khi đang khóa tạm | Không nhầm request bị chặn với lần kiểm tra credential mới |
| Hết chờ rồi tiếp tục sai | Thời gian tăng đúng chiến lược và trần |
| Khoảng cách vượt Failure Reset Time | Bộ đếm reset theo thuật toán |
| Chế độ kết hợp | Số khóa tạm và thời điểm chuyển khóa vĩnh viễn đúng bản triển khai |
| Mật khẩu đúng nhưng OTP sai lặp lại | Bộ đếm/khóa yếu tố thứ hai đúng chính sách |
| Một user qua hai client | Hiểu được phạm vi trạng thái tập trung |
| Nhiều user cùng IP | Rate limiting không gây ảnh hưởng vượt mức chấp nhận |
| Một user qua nhiều node | Hành vi nhất quán khi đổi node/failover |
| Mở khóa trong khi nguồn lỗi còn chạy | Phát hiện khóa lại và không kết luận xử lý xong |
| User liên kết nguồn bên ngoài | Phân biệt trạng thái Keycloak và upstream |
| Phiên/token đã cấp trước khóa | Ghi nhận chính sách truy cập thực, không tự suy ra thu hồi toàn bộ |

### 16.2. Bài thực hành thuật toán

1. Ghi phiên bản Keycloak và cấu hình trước thay đổi.
2. Bật chế độ khóa tạm trong realm thử nghiệm.
3. Dùng một bộ số nhỏ, có đơn vị rõ ràng, để quan sát thời gian chờ.
4. Thử các lần thất bại cách nhau đủ để phân biệt chiến lược chính với quick login.
5. Ghi thời điểm, số thất bại được phản ánh và trạng thái đọc qua Attack Detection.
6. Thử lại với khoảng thất bại rất ngắn để quan sát quick-login protection.
7. Xóa trạng thái của đúng user thử nghiệm, readback và kiểm tra phục hồi.
8. Nếu thử chế độ kết hợp hoặc secondary lockout, ghi rõ điều kiện khóa vĩnh viễn và cách khôi phục.
9. Khôi phục cấu hình dự kiến sau khi hoàn tất bài thực hành.

Kết quả cần thể hiện cả khả năng hạn chế thử credential và ảnh hưởng tới người dùng hợp lệ. Một chính sách brute-force detection đáng tin cậy có ngưỡng được hiểu rõ, các lớp kiểm soát bổ sung và quy trình phục hồi không bị biến thành đường vô hiệu hóa bảo vệ.