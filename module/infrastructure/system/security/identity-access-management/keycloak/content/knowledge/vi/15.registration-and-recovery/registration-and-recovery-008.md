# Bảo vệ SMTP credential cùng nội dung email

## Mục tiêu và bối cảnh

Trong chương **Đăng ký và khôi phục**, Keycloak dùng email để xác minh địa chỉ, đặt lại mật khẩu và yêu cầu người dùng thực hiện những hành động liên quan đến tài khoản. Hạ tầng gửi thư vì vậy là một phần của chuỗi bảo vệ danh tính. Nếu mất thông tin xác thực SMTP, kẻ tấn công có thể gửi thư giả danh dịch vụ hoặc gây gián đoạn luồng khôi phục. Nếu lộ nội dung thư, liên kết hành động có thể rơi vào tay người không được phép.

Bài học xem xét cả hai nhóm dữ liệu: **quyền gửi thư** nằm trong SMTP credential và **quyền thực hiện hành động** có thể nằm trong liên kết gửi cho người dùng. Bảo vệ mật khẩu SMTP mà vẫn ghi nguyên liên kết đặt lại mật khẩu vào log là một quy trình chưa hoàn chỉnh.

Nội dung áp dụng cho Keycloak như một nền tảng quản lý danh tính tập trung, bao gồm nhiều realm, nhiều client, cụm nhiều node và các nhà cung cấp SMTP khác nhau. Các nguyên tắc không phụ thuộc ngôn ngữ lập trình hay framework ứng dụng.

Sau bài học, người học có thể:

- Nhận diện các nơi SMTP credential và email chứa token có thể bị lộ.
- Cấu hình kênh gửi thư có mã hóa, xác minh máy chủ và phạm vi quyền phù hợp.
- Phân biệt bảo vệ đường truyền SMTP, chống giả mạo tên miền và bảo mật nội dung thư.
- Quản lý secret trong triển khai, sao lưu, luân chuyển và xử lý sự cố.
- Thiết kế template thư và khả năng quan sát mà không phát tán dữ liệu nhạy cảm.

## 1. Nhìn toàn bộ đường đi của một email

```mermaid
flowchart LR
    U[Người dùng yêu cầu hành động] --> K[Keycloak]
    S[Kho secret được kiểm soát] --> K
    K -->|SMTP qua TLS| R[SMTP relay hoặc nhà cung cấp]
    R --> D[Hệ thống thư của người nhận]
    D --> M[Hộp thư người dùng]
    M -->|HTTPS: liên kết hành động| K
    K --> O[Sự kiện và số liệu đã lọc dữ liệu]
```

Trong sơ đồ, TLS từ Keycloak đến relay chỉ bảo vệ **một chặng**. Relay và các thành phần xử lý thư sau đó vẫn có thể nhìn thấy nội dung tùy kiến trúc. Thư có thể được lưu trong hàng đợi, kho thư gửi, hệ thống chống spam, cổng bảo mật email hoặc bản sao lưu hộp thư.

Không nên giả định email thông thường là một kênh mã hóa đầu cuối. Nếu thư chứa liên kết đặt lại mật khẩu, bất kỳ hệ thống nào được quyền đọc nội dung cũng có thể nhìn thấy liên kết đó. Cần giới hạn hiệu lực của liên kết và giảm dữ liệu trong thư, đồng thời chọn nhà cung cấp với mô hình truy cập phù hợp.

### Hai loại bí mật khác nhau

| Đối tượng | Quyền mà dữ liệu có thể mang lại | Phạm vi ảnh hưởng khi lộ |
|---|---|---|
| Mật khẩu hoặc khóa dùng xác thực SMTP | Gửi thư qua relay theo quyền được cấp | Nhiều người nhận, uy tín tên miền, hạn mức gửi và độ tin cậy của dịch vụ |
| Token trong liên kết email | Thực hiện một hành động của tài khoản theo điều kiện token | Tài khoản hoặc yêu cầu cụ thể; có thể rất nghiêm trọng với khôi phục mật khẩu |
| Dữ liệu hồ sơ trong nội dung thư | Thông tin cá nhân và ngữ cảnh tài khoản | Rò rỉ dữ liệu, hỗ trợ lừa đảo hoặc dò sự tồn tại tài khoản |
| Khóa ký DKIM | Ký thư cho một miền theo cấu hình | Khả năng giả mạo thư có chữ ký của miền; thường do hạ tầng thư quản lý |

Bí mật SMTP và khóa DKIM không phải cùng một thứ. Keycloak có thể chỉ giữ thông tin kết nối relay, còn nhà cung cấp thư quản lý khóa DKIM. Cần xác định rõ đội nào sở hữu từng loại bí mật và thao tác nào được phép.

## 2. Mô hình đe dọa thực tế

| Điểm tấn công | Ví dụ | Kiểm soát cần có |
|---|---|---|
| Cấu hình realm | Người có quyền quản trị đổi relay sang máy chủ do họ kiểm soát | Phân quyền tối thiểu, ghi nhận thay đổi và bảo vệ tài khoản quản trị |
| Database và backup | Bản sao dữ liệu chứa cấu hình nhạy cảm bị chia sẻ ra ngoài | Mã hóa, giới hạn truy cập, quản lý khóa và kiểm soát phục hồi |
| Pipeline triển khai | Secret nằm trong log của một bước CI/CD | Secret injection, che dữ liệu và hạn chế quyền chạy/chỉnh pipeline |
| Đường truyền SMTP | Kết nối không mã hóa hoặc không kiểm tra chứng thư | TLS bắt buộc và xác minh danh tính máy chủ |
| Quan sát hệ thống | Log ghi toàn bộ nội dung thư hoặc URL chứa token | Lọc dữ liệu nhạy cảm, số liệu tổng hợp và mã tương quan |
| Template email | Dữ liệu người dùng được chèn thành HTML hoặc liên kết không tin cậy | Escape theo ngữ cảnh, kiểm soát nguồn URL và rà soát template |
| Hệ thống nhận thư thử nghiệm | Mail catcher nhận thư thật từ production | Tách môi trường, chặn gửi nhầm và kiểm soát nội dung test |
| Tài khoản nhà cung cấp email | Người dùng quản trị provider bị chiếm quyền | MFA, quyền riêng theo chức năng và giám sát thay đổi |

Một rủi ro đáng chú ý là thay cấu hình relay. Kẻ tấn công không nhất thiết phải đọc được mật khẩu SMTP hiện tại. Nếu có thể hướng các thư đặt lại mật khẩu đến một relay của mình, họ đã có thể quan sát nội dung thư trong các lần gửi tiếp theo. Vì vậy, bảo vệ quyền sửa cấu hình SMTP quan trọng ngang với bảo vệ giá trị mật khẩu.

## 3. Cấp thông tin xác thực với phạm vi nhỏ nhất

Tạo tài khoản hoặc credential dành riêng cho việc gửi email của Keycloak. Không dùng tài khoản cá nhân của quản trị viên hoặc một hộp thư doanh nghiệp có nhiều quyền không liên quan.

Tùy nhà cung cấp, quyền gửi thư có thể được giới hạn theo miền, người gửi, ứng dụng, hạn mức hoặc mạng nguồn. Chọn những giới hạn mà nhà cung cấp thực sự hỗ trợ và kiểm tra bằng thử nghiệm. Không giả định mọi SMTP username đều có khả năng phân quyền chi tiết giống nhau.

Các nguyên tắc thực hành:

- Tách credential giữa production, staging và development.
- Tách các miền gửi có mức độ tin cậy khác nhau khi cần giới hạn phạm vi sự cố.
- Chỉ cho phép các địa chỉ hoặc miền `From` cần thiết nếu relay hỗ trợ.
- Giới hạn tốc độ và số lượng thư phù hợp tải bình thường, có khả năng nâng hạn mức theo quy trình.
- Giới hạn mạng nguồn của máy gửi khi hạ tầng và nhà cung cấp hỗ trợ.
- Không cấp quyền đọc hộp thư, quản lý người dùng hoặc thay đổi cấu hình toàn tài khoản cho một thành phần chỉ cần gửi email.
- Dùng tài khoản quản trị nhà cung cấp tách khỏi credential dùng bởi Keycloak.

Nếu relay dùng chính sách tin cậy theo mạng thay vì mật khẩu, rủi ro vẫn tồn tại. Relay phải nhận diện đúng nguồn gửi và không trở thành open relay. Việc không có mật khẩu không có nghĩa là không cần xác thực hoặc kiểm soát nguồn.

Với OAuth hoặc một cơ chế xác thực khác, phải kiểm tra khả năng hỗ trợ của cả relay lẫn phiên bản/cấu hình Keycloak đang dùng. Không chỉ đổi một mật khẩu thành chuỗi access token rồi mặc định việc gia hạn, scope và cơ chế xác thực đã hoạt động.

## 4. Bảo vệ kết nối SMTP bằng TLS đúng cách

TLS cần bảo đảm hai thuộc tính: mã hóa đường truyền và xác minh rằng Keycloak đang kết nối tới đúng máy chủ SMTP được tin cậy.

### 4.1. STARTTLS và TLS ngay khi kết nối

| Mô hình | Cách hoạt động | Cổng thường gặp |
|---|---|---|
| SMTP với STARTTLS | Bắt đầu phiên SMTP rồi nâng cấp sang TLS trước khi gửi thông tin nhạy cảm | 587 cho message submission; cấu hình khác có thể dùng 25 |
| TLS ngay khi kết nối | Phiên TLS được thiết lập trước hội thoại SMTP | 465 |

Các cổng chỉ là quy ước thường gặp. Cần làm theo cấu hình của relay. Không bật đồng thời những lựa chọn SSL/STARTTLS một cách suy đoán rồi coi việc kết nối được là đủ an toàn.

Trong cấu hình Email/SMTP của realm, kiểm tra host, port, tùy chọn TLS và xác thực theo phiên bản triển khai. Với STARTTLS, yêu cầu phiên triển khai phải từ chối gửi credential hoặc nội dung thư khi không thiết lập được TLS. Xác nhận hành vi này bằng kiểm thử; một tùy chọn có tên liên quan đến STARTTLS chưa tự chứng minh rằng hệ thống không cho phép hạ xuống kết nối rõ.

SMTP `AUTH PLAIN` hoặc `AUTH LOGIN` không tự mã hóa mật khẩu. Khi sử dụng các cơ chế này, kênh TLS được xác minh là điều kiện bảo vệ quan trọng. Không gửi credential trước khi kết nối an toàn được thiết lập.

### 4.2. Kiểm tra chứng thư và trust

Máy chủ phải có chứng thư hợp lệ cho hostname đã cấu hình. Keycloak cần tin cậy chuỗi chứng thư theo cơ chế trust phù hợp của bản triển khai. Nếu dùng CA nội bộ, đưa CA đúng vào cơ chế trust được phiên bản hỗ trợ; không dùng giải pháp tin cậy mọi chứng thư để bỏ qua lỗi.

Cần thử các trường hợp:

- Chứng thư hết hạn hoặc chưa có hiệu lực.
- Chứng thư không khớp hostname SMTP.
- Chuỗi chứng thư thiếu thành phần trung gian hoặc dùng CA không được tin cậy.
- Relay không cung cấp STARTTLS trong một cấu hình yêu cầu TLS.
- Mạng bị chặn, kết nối bị ngắt hoặc quá thời gian chờ.

Kết quả mong muốn trong các lỗi xác thực máy chủ là không gửi thông tin nhạy cảm. Nếu triển khai không đáp ứng, sửa cấu hình hoặc bổ sung một relay nội bộ được kiểm soát phù hợp, thay vì tắt kiểm tra an toàn.

## 5. Lưu và phân phối SMTP credential

### 5.1. Không nhầm che giao diện với mã hóa dữ liệu

Một trường mật khẩu hiển thị bằng dấu chấm chỉ ngăn người đứng cạnh nhìn thấy trực tiếp. Nó không chứng minh dữ liệu được mã hóa ở database, không chứng minh API luôn che giá trị và cũng không chứng minh realm export đã loại bỏ secret.

Hành vi lưu trữ, trả về cấu hình và hỗ trợ tham chiếu secret có thể thay đổi theo phiên bản, provider và công cụ triển khai. Phải kiểm tra đường đi thật của giá trị trong môi trường đang dùng. Không đưa ra bảo đảm kiểu “Keycloak tự bảo vệ tất cả secret trong mọi bản export” nếu chưa xác nhận.

Các nơi cần xét gồm:

| Vị trí | Rủi ro | Cách giảm rủi ro |
|---|---|---|
| File realm import hoặc cấu hình triển khai | Secret bị commit hoặc đóng gói vào image | Chỉ dùng dữ liệu mẫu, tham chiếu hoặc chèn secret khi triển khai theo cơ chế hỗ trợ |
| Terraform state/công cụ quản lý cấu hình | Giá trị nhạy cảm được lưu lâu dài ngoài Keycloak | Backend mã hóa, quyền truy cập riêng và chính sách lưu trữ |
| Biến môi trường hoặc file mount | Người có quyền với tiến trình/container có thể đọc | Giới hạn quyền runtime, tránh dump môi trường và bảo vệ file |
| Database và bản sao | Cấu hình nhạy cảm theo dữ liệu sao lưu | Mã hóa và quản trị khóa, phân quyền cho tài khoản truy cập |
| Log, history và tham số lệnh | Giá trị được lưu ngoài dự kiến | Tránh secret trong tham số dễ quan sát, không in payload nhạy cảm |
| Gói hỗ trợ, heap dump, core dump | Có thể chứa giá trị đang nằm trong bộ nhớ | Hạn chế thu thập, truyền và lưu; lọc hoặc xử lý như dữ liệu nhạy cảm |

### 5.2. Dùng kho secret theo khả năng được hỗ trợ

Nếu dùng cơ chế vault hoặc tích hợp secret manager, xác nhận cả provider lẫn trường cấu hình SMTP có hỗ trợ cơ chế tham chiếu đó trong phiên bản triển khai. Một mẫu tham chiếu dùng được ở cấu hình database không tự có nghĩa là dùng được cho mật khẩu SMTP của realm.

Không tự ghi chuỗi dạng `${...}` vào trường mật khẩu rồi cho rằng Keycloak sẽ tra biến môi trường. Nếu đường cấu hình không hỗ trợ nội suy, relay có thể nhận chính chuỗi đó như mật khẩu.

Có ba cách tiếp cận thường gặp:

1. **Tham chiếu secret được Keycloak hỗ trợ:** cấu hình chứa tham chiếu; cơ chế được hỗ trợ giải quyết giá trị khi cần.
2. **Chèn secret lúc triển khai qua công cụ quản trị:** công cụ đọc secret với quyền hẹp và cập nhật cấu hình realm; cần bảo vệ request, log và trạng thái của công cụ.
3. **Relay nội bộ tách quyền gửi ra ngoài:** Keycloak gửi tới một relay được kiểm soát; relay giữ credential của nhà cung cấp. Cần bảo vệ mạng và xác thực giữa Keycloak với relay, vì trách nhiệm đã chuyển chứ không biến mất.

Lựa chọn phụ thuộc môi trường. Mục tiêu là tránh sao chép secret ra nhiều nơi và làm rõ thành phần nào có quyền đọc giá trị thật.

### 5.3. Mã hóa backup và quản lý khóa

Database được mã hóa trên ổ đĩa vẫn cần kiểm soát người có quyền truy vấn và xuất dữ liệu. Backup được mã hóa vẫn cần phân quyền người có thể giải mã. Nếu khóa giải mã được đặt cạnh bản sao lưu với cùng quyền truy cập, nhiều lợi ích của mã hóa bị mất đi.

Kiểm tra cả phục hồi: một bản backup cũ có thể chứa SMTP credential đã bị thu hồi. Không đưa cấu hình cũ vào production rồi vô tình thay lại secret hoặc gửi thư thật trong bài diễn tập. Môi trường phục hồi cần chế độ gửi thư được kiểm soát, địa chỉ thử nghiệm và quy trình cập nhật secret trước khi mở dịch vụ.

## 6. Nội dung email cần được tối thiểu hóa

Email đặt lại mật khẩu không nên chứa mật khẩu mới, mật khẩu tạm có thể tái sử dụng hoặc thông tin xác thực SMTP. Thay vào đó, dùng liên kết hành động do cơ chế được hỗ trợ tạo ra, có phạm vi và thời hạn phù hợp.

Các nội dung thường đủ cho một thư hành động:

- Tên dịch vụ rõ ràng và mục đích của yêu cầu.
- Nút hoặc liên kết hành động trỏ tới miền tin cậy.
- Thời hạn hoặc hướng dẫn rằng liên kết chỉ dùng trong khoảng thời gian giới hạn.
- Hướng dẫn bỏ qua hoặc báo cáo nếu người nhận không yêu cầu.
- Kênh hỗ trợ chính thức, không yêu cầu người dùng gửi lại mật khẩu hoặc token.

Ví dụ nội dung văn bản:

```text
Bạn vừa yêu cầu đặt lại mật khẩu cho tài khoản trên Cổng học tập.

Hãy mở liên kết bên dưới để tiếp tục:
[Liên kết hành động do Keycloak tạo]

Liên kết có thời hạn. Nếu bạn không yêu cầu thao tác này,
hãy bỏ qua thư và liên hệ bộ phận hỗ trợ qua kênh chính thức.

Bộ phận hỗ trợ không yêu cầu bạn gửi mật khẩu hoặc liên kết này.
```

Không cần đưa danh sách role, group, số điện thoại, địa chỉ đầy đủ hoặc chi tiết nội bộ của tài khoản vào thư. Tiêu đề thư và phần xem trước có thể xuất hiện trên màn hình khóa thiết bị; dữ liệu nhạy cảm nên được giảm ngay từ những vị trí này.

### Thời hạn và khả năng dùng lại của token

Action token không phải access token của ứng dụng. Không suy ra thời hạn liên kết từ thời hạn access token. Xác định đúng loại token, cấu hình lifespan và hành vi khi đã hoàn tất action theo phiên bản/luồng đang dùng.

Với thao tác chỉ nên hoàn thành một lần, kiểm thử việc dùng lại liên kết sau khi thành công và sau khi có yêu cầu mới. Không mặc định mọi loại email action có cùng cơ chế vô hiệu hóa hoặc cùng điều kiện phiên.

Thư bị chuyển tiếp vẫn mang theo liên kết. Người dùng cần được hướng dẫn không gửi nguyên liên kết cho người khác. Nhân viên hỗ trợ nên tra cứu bằng mã tương quan, thời điểm và định danh nội bộ thay vì yêu cầu chụp toàn bộ email có token.

## 7. Bảo vệ URL hành động và template

### 7.1. URL phải đến từ cấu hình tin cậy

Liên kết trong thư phải dùng URL công khai đúng của Keycloak hoặc miền được thiết kế cho luồng hành động. Kiểm tra hostname, HTTPS, reverse proxy và cách xử lý forwarded headers. Proxy phải thiết lập hoặc làm sạch header theo kiến trúc đã cấu hình, tránh để nguồn không tin cậy quyết định host xuất hiện trong thư.

Không lấy một giá trị `returnUrl` tùy ý từ form rồi đưa thẳng vào email. Redirect sau hành động phải nằm trong cơ chế client và danh sách URI được cho phép. Phân biệt hai vấn đề: miền của liên kết xác nhận và điểm đến sau khi xác nhận; cả hai đều cần được kiểm soát.

### 7.2. Template là mã ảnh hưởng đến bảo mật

Keycloak cho phép tùy biến giao diện email qua theme và các thành phần được hỗ trợ. Những thay đổi này cần được quản lý như mã: có phiên bản, người rà soát, triển khai có kiểm soát và đường quay lại.

Các nguyên tắc khi sửa template:

- Escape dữ liệu người dùng theo đúng ngữ cảnh HTML, thuộc tính và URL.
- Dùng cơ chế escape và helper được theme/template hỗ trợ, kiểm tra hành vi của phiên bản triển khai.
- Không tắt escape hoặc đánh dấu dữ liệu người dùng là HTML an toàn chỉ để hiển thị đúng định dạng.
- Không cho người dùng điều khiển `From`, `Reply-To`, tiêu đề hoặc header qua dữ liệu chưa kiểm tra.
- Không xây URL hành động bằng cách nối chuỗi từ dữ liệu không tin cậy.
- Kiểm tra cả phần HTML và văn bản thuần, nội dung nhiều ngôn ngữ và phần xem trước.
- Không đưa script hoặc biểu mẫu thu thập mật khẩu vào thư.

Chèn tên người dùng vào văn bản HTML và chèn dữ liệu vào thuộc tính `href` là hai ngữ cảnh khác nhau. Một bộ kiểm tra định dạng email ở backend không thay thế việc escape đúng trong template.

### 7.3. Giảm rò rỉ qua nội dung từ xa và tracking

Ảnh từ xa và pixel theo dõi có thể tiết lộ thời điểm mở thư, địa chỉ mạng hoặc mã nhận diện cho bên thứ ba. Thư phục vụ xác thực nên tối thiểu các phụ thuộc đó và không đặt token trong URL ảnh, tham số analytics hoặc mã chiến dịch.

Một số nhà cung cấp tự viết lại liên kết để đo lượt nhấp. Việc này có thể chuyển URL chứa token qua hệ thống tracking và làm thay đổi trải nghiệm xác minh. Cân nhắc tắt click tracking cho email hành động nếu nhà cung cấp hỗ trợ, rồi kiểm tra lại đường đi của liên kết thực tế.

Cổng bảo mật email cũng có thể mở hoặc quét liên kết trước người dùng. Không giải quyết bằng cách tắt kiểm tra token. Hãy thử luồng với hạ tầng nhận thư thực tế và bảo đảm bước hoàn thành hành động phù hợp, không bị thực hiện ngoài ý muốn chỉ vì bộ quét truy cập URL.

## 8. Chống giả mạo miền gửi và hiểu giới hạn

TLS bảo vệ đường truyền không ngăn một kẻ khác tự gửi email giả `From`. Để giúp máy chủ nhận đánh giá nguồn gửi, cấu hình miền gửi cần phối hợp với hạ tầng thư.

| Cơ chế | Vai trò | Không thay thế được |
|---|---|---|
| SPF | Cho phép máy chủ nhận kiểm tra nguồn gửi có được miền dùng trong kiểm tra SPF cho phép không | Mã hóa nội dung và xác minh người dùng bấm liên kết |
| DKIM | Dùng chữ ký để kiểm tra tính toàn vẹn những phần được ký và miền ký | Bảo mật nội dung trước bên có thể đọc thư |
| DMARC | Kiểm tra alignment với miền `From` hiển thị dựa trên SPF hoặc DKIM và công bố chính sách | Bảo đảm mọi thư vào inbox hoặc ngăn mọi hình thức lừa đảo |

Cần kiểm tra alignment thực tế khi sử dụng relay bên thứ ba: miền trong `From`, miền ký DKIM và danh tính dùng kiểm tra SPF phải đáp ứng chính sách đã chọn. Có chữ ký DKIM hợp lệ cho một miền không liên quan chưa đủ để kết luận thư đã đáp ứng DMARC cho miền hiển thị.

Chọn địa chỉ gửi rõ ràng và ổn định. `Reply-To` nên dẫn đến kênh hỗ trợ phù hợp khi cần phản hồi, không dẫn đến địa chỉ do người dùng tùy ý cung cấp. Việc thiết lập SPF/DKIM/DMARC thường thuộc quản trị DNS và nhà cung cấp thư; phối hợp trách nhiệm thay vì chỉ sửa một trường trong Keycloak.

## 9. Luân chuyển SMTP credential có kiểm soát

Luân chuyển là thay credential mà vẫn duy trì khả năng gửi các email cần thiết. Không chỉ sửa giá trị rồi chờ lỗi xuất hiện.

### Quy trình khi nhà cung cấp cho phép hai credential cùng tồn tại

1. Tạo credential mới với quyền và giới hạn tương đương hoặc hẹp hơn.
2. Lưu vào kho secret theo quy trình, xác nhận không ghi ra log.
3. Cập nhật tham chiếu/cấu hình của đúng realm và môi trường.
4. Xác nhận các node có thể sử dụng giá trị mới theo cơ chế triển khai; không mặc định file được thay là mọi cache đã cập nhật.
5. Gửi thư thử tới hộp thư kiểm soát, xác nhận nội dung và hoàn tất một luồng hành động thực.
6. Theo dõi tỷ lệ lỗi xác thực/gửi thư và kiểm tra các realm liên quan.
7. Thu hồi credential cũ sau khi xác nhận thành công.
8. Xóa bản sao không còn cần thiết và ghi nhận thời điểm, người thực hiện, phạm vi thay đổi.

Nếu nhà cung cấp chỉ có một credential hiệu lực, lên lịch chuyển đổi và xác định rõ cửa sổ có thể gián đoạn. Đường quay lại phải khả thi theo cơ chế của provider; không ghi “rollback bằng mật khẩu cũ” khi mật khẩu cũ đã bị vô hiệu hóa vĩnh viễn.

### Khi nghi ngờ đã lộ credential

Ưu tiên chặn quyền sử dụng trái phép theo mức độ sự cố. Không giữ credential đã lộ chỉ vì chưa hoàn thành một quy trình chuyển đổi thông thường. Có thể cần thu hồi ngay, tạm dừng gửi thư hoặc chuyển sang relay dự phòng đã được chuẩn bị.

Song song, kiểm tra tài khoản nhà cung cấp, thay đổi cấu hình realm, lịch sử gửi, địa chỉ nguồn và các bản sao secret trong pipeline hoặc log. Nếu chỉ đổi secret mà không gỡ điểm rò rỉ, credential mới có thể bị lộ ngay sau đó.

Thu hồi SMTP credential không tự làm vô hiệu các action token đã được gửi trong thư. Nếu nội dung thư đã bị lộ, phải xử lý phạm vi tài khoản và khả năng sử dụng các liên kết đó bằng biện pháp của đúng luồng, thay vì coi việc đổi mật khẩu SMTP đã kết thúc sự cố.

## 10. Tách môi trường và bảo vệ nhiều realm

Một mail catcher trong development tiện cho kiểm thử, nhưng thường lưu nguyên nội dung và token để người phát triển xem. Vì vậy, chỉ dùng người dùng thử, địa chỉ thử và dữ liệu phù hợp. Không chuyển bản sao production có người dùng thật sang môi trường này rồi bật gửi thư.

Staging nên có cơ chế chặn gửi nhầm như danh sách người nhận cho phép hoặc relay chỉ nhận miền kiểm thử. Lớp kiểm soát ở relay hữu ích hơn việc chỉ nhắc người vận hành chọn đúng email.

Trong mô hình nhiều realm:

- Ghi rõ realm nào dùng credential nào, ai sở hữu và phạm vi gửi được cho phép.
- Kiểm tra template, `From`, hostname và liên kết hành động cho từng realm.
- Không coi việc thay SMTP ở một realm là đã thay cho tất cả realm.
- Cân nhắc tách credential khi cần giới hạn ảnh hưởng giữa các đơn vị hoặc tenant.
- Bảo vệ công cụ cập nhật hàng loạt để không ghi nhầm cấu hình của production sang tenant khác.

Dùng chung relay có thể thuận tiện về vận hành, nhưng lỗi hạn mức hoặc sự cố uy tín gửi của một tenant có thể ảnh hưởng tenant khác. Việc chia sẻ nên là quyết định có theo dõi và giới hạn phù hợp.

## 11. Quan sát mà không thu thập nguyên thư

Cần biết hệ thống có gửi được email và người dùng có hoàn thành hành động không. Không cần ghi toàn bộ MIME body hoặc token để trả lời hai câu hỏi đó.

Các trường quan sát có thể gồm:

```json
{
  "correlation_id": "request-example-001",
  "realm": "learning",
  "mail_purpose": "account_action",
  "smtp_result_category": "accepted",
  "duration_ms": 240,
  "recipient": "l***@example.net"
}
```

Đây là ví dụ cho lớp quan sát do hệ thống vận hành thiết kế, không phải schema log mặc định của Keycloak. Nếu địa chỉ đã che vẫn đủ nhận diện trong một tập dữ liệu nhỏ, tiếp tục hạn chế quyền truy cập và lưu trữ.

Không ghi các trường sau vào log thông thường:

```text
smtp_password
Authorization header
Nội dung MIME đầy đủ
URL đầy đủ có action token
Token trong query string
Payload cấu hình realm có secret chưa lọc
```

Access log của reverse proxy và hệ thống analytics có thể ghi query string dù log ứng dụng đã được lọc. Cần kiểm tra toàn bộ chuỗi: proxy, load balancer, APM, hệ thống lỗi frontend và công cụ hỗ trợ.

Số liệu nên theo dõi gồm tỷ lệ gửi lỗi, lỗi xác thực SMTP, lỗi TLS, độ trễ gửi, tỷ lệ hoàn tất hành động và mức tiêu thụ hạn ngạch. Phân biệt relay chấp nhận thư với thư đã được giao, được đọc và hành động đã hoàn tất. Mỗi bước là một tín hiệu khác nhau.

Không bật SMTP debug chi tiết lâu dài trên production để xử lý một lỗi đơn lẻ. Khi thật sự cần chẩn đoán, giới hạn thời gian, người được xem, dữ liệu thử và nơi lưu; kiểm tra đầu ra trước khi đưa vào hệ thống log tập trung.

## 12. Kiểm thử triển khai

Các kiểm thử dưới đây dùng để đánh giá cấu hình và quy trình thực tế. Chúng không phải bảo đảm rằng mọi phiên bản Keycloak đều có cùng cách quản lý secret hoặc cùng hành vi token.

### Kênh gửi và credential

- Thư thử đi qua đúng relay, đúng miền gửi và đúng môi trường.
- Kết nối lỗi khi chứng thư SMTP không hợp lệ hoặc TLS bắt buộc không thiết lập được.
- Credential bị thu hồi không còn gửi được; credential mới hoạt động trên các node cần thiết.
- Credential không có quyền quản trị nhà cung cấp hoặc đọc hộp thư ngoài nhu cầu.
- Thử gửi với `From` ngoài phạm vi để xác nhận giới hạn nếu provider có hỗ trợ.
- Kiểm tra output của công cụ triển khai, export, backup và trạng thái cấu hình theo phiên bản thực tế, bằng dữ liệu thử phù hợp.

### Nội dung và liên kết

- Thư HTML và văn bản thuần đều chỉ chứa dữ liệu cần thiết.
- Tên người dùng có ký tự đặc biệt không trở thành HTML hoặc header ngoài ý muốn.
- Liên kết dùng đúng hostname công khai, HTTPS và realm.
- Thử liên kết hết hạn, liên kết đã hoàn tất và liên kết được mở bởi bộ quét email.
- Thử luồng qua hộp thư và cổng bảo mật email thực tế của tổ chức.
- Không có token trong tracking, ảnh từ xa, log truy cập hoặc báo cáo lỗi.

### Tính sẵn sàng và phục hồi

- Relay chậm hoặc mất kết nối không làm luồng người dùng chờ vô hạn.
- Có thông báo phù hợp khi gửi thất bại, không tiết lộ thông tin tài khoản không cần thiết.
- Gửi lại có hạn tốc độ và không tạo bão email khi provider khôi phục.
- Phục hồi backup vào môi trường diễn tập không gửi thư đến người dùng thật.
- SMTP chấp nhận thư nhưng phản hồi bị mất được xử lý như trạng thái cần đối chiếu, tránh mặc định thất bại tuyệt đối rồi gửi lặp vô hạn.
- Credential của realm khác hoặc môi trường khác không bị thay nhầm trong quá trình luân chuyển.

Kết quả kiểm thử nên gắn với phiên bản Keycloak, relay, loại kết nối, đường cấp secret và môi trường. Thử gửi thành công từ một node chưa chứng minh luồng đặt lại mật khẩu hoạt động đầy đủ trên toàn cụm.

## 13. Ví dụ vận hành cho một nền tảng học tập

Một nền tảng dùng Keycloak cho nhiều cổng học tập và gửi thư xác minh cùng đặt lại mật khẩu. Đội vận hành chọn relay có credential riêng cho production và staging.

Thiết kế bảo vệ gồm:

1. Realm production chỉ dùng địa chỉ gửi thuộc miền đã được cấu hình SPF, DKIM và DMARC phù hợp.
2. Keycloak kết nối relay bằng TLS được xác minh; triển khai từ chối gửi thông tin nhạy cảm khi không có kênh an toàn.
3. Credential được lấy từ cơ chế phân phối secret đã kiểm chứng, không nằm trong repository hoặc image.
4. Template chỉ chứa tên dịch vụ, mục đích, liên kết hành động và hướng dẫn hỗ trợ; không đưa role, group hoặc lịch sử học tập vào thư.
5. Nhà cung cấp không theo dõi lượt nhấp cho thư hành động nếu tính năng và cấu hình hỗ trợ đáp ứng yêu cầu này; đường liên kết được kiểm thử lại sau thay đổi.
6. Reverse proxy không ghi query string chứa token vào log thông thường.
7. Staging gửi qua relay chỉ cho phép người nhận thử nghiệm.
8. Khi luân chuyển, đội vận hành thử luồng xác minh và đặt lại mật khẩu, kiểm tra nhiều node rồi thu hồi credential cũ.
9. Khi phát hiện lộ secret, đội xử lý thu hồi quyền gửi và điều tra điểm rò rỉ; nếu lộ cả nội dung thư, đánh giá riêng những action token và tài khoản liên quan.

Thiết kế này bảo vệ cả quyền gửi, đường truyền, dữ liệu email và khả năng tiếp tục vận hành. Mỗi lớp giải quyết một vấn đề khác nhau và cần được kiểm chứng trên hệ thống thực tế.

## 14. Những nguyên tắc cần nhớ

- Credential SMTP là quyền gửi thư; token trong email có thể là quyền thực hiện hành động tài khoản. Cả hai đều cần được bảo vệ.
- TLS từ Keycloak tới relay không phải mã hóa đầu cuối cho toàn bộ hành trình email.
- Che trường mật khẩu trên giao diện không chứng minh database, export, backup hoặc công cụ triển khai không chứa secret.
- Không giả định cơ chế tham chiếu secret của một loại cấu hình áp dụng cho mọi trường SMTP.
- Phân quyền sửa relay và template quan trọng như phân quyền đọc mật khẩu.
- SPF, DKIM và DMARC hỗ trợ chống giả mạo miền gửi; chúng không bảo mật nội dung hoặc bảo đảm email vào inbox.
- Giảm nội dung nhạy cảm, kiểm soát liên kết và loại token khỏi log giúp giới hạn hậu quả khi một lớp bị lộ.
- Luân chuyển credential cần kiểm tra luồng gửi thực tế; thu hồi credential không tự thu hồi các liên kết đã phát hành.