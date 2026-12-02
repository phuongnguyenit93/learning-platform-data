# Chống dò tài khoản, thư rác và tự động hóa lạm dụng

Một biểu mẫu Quên mật khẩu có thể xác minh đúng token mà vẫn trở thành công cụ gửi hàng nghìn email tới một nạn nhân. Một trang đăng ký có CAPTCHA vẫn có thể cho biết nhân viên nào đang có tài khoản. Một hệ thống khóa đăng nhập rất chặt vẫn có thể bị bot tạo vô số tài khoản mới.

Trong nền tảng quản lý danh tính tập trung Keycloak, bảo vệ đăng ký và khôi phục đòi hỏi kiểm soát cả thông tin mà hệ thống tiết lộ, số lần thực hiện hành động và chi phí phát sinh ở từng bước. Bài này trình bày cách thiết kế các lớp bảo vệ đó cho realm, client và các luồng gửi email, áp dụng độc lập với ngôn ngữ hoặc framework của ứng dụng.

## 1. Ba nhóm lạm dụng cần phân biệt

| Nhóm | Kẻ tấn công muốn đạt điều gì? | Ví dụ trong đăng ký và khôi phục |
|---|---|---|
| Dò tài khoản, hay account enumeration | Biết một định danh có tồn tại hoặc đang ở trạng thái nào | So sánh thông báo khi nhập email đã đăng ký và email chưa tồn tại |
| Lạm dụng gửi thư | Làm phiền người nhận, tăng chi phí hoặc phá uy tín gửi thư | Gửi lại email xác minh hàng trăm lần tới cùng hộp thư |
| Tự động hóa lạm dụng | Thực hiện nhiều hành động với chi phí thấp | Tạo tài khoản hàng loạt, phân tán yêu cầu khôi phục qua nhiều IP |

Ba nhóm có thể kết hợp. Một bot đầu tiên tìm email tồn tại, sau đó gửi email khôi phục liên tục tới nhóm người dùng đó. Một nhóm bot khác dùng nhiều địa chỉ khác nhau để vượt giới hạn theo người nhận nhưng làm cạn hạn mức SMTP của cả realm.

Không thể dùng một nút cấu hình để giải quyết toàn bộ. Cần biết chính xác lớp nào kiểm soát thông tin công khai, lớp nào giới hạn việc gửi thư và lớp nào bảo vệ khả năng phục vụ.

### Tài sản cần bảo vệ

Đối với chương Đăng ký và khôi phục, ít nhất cần xem xét:

- Tính riêng tư của danh sách tài khoản và trạng thái tài khoản.
- Quyền truy cập của người dùng hợp lệ, kể cả người đang mất mật khẩu.
- Hộp thư người nhận, uy tín tên miền gửi và hạn mức nhà cung cấp email.
- Tài nguyên Keycloak: CPU, kết nối, authentication session và cơ sở dữ liệu.
- Tài nguyên ứng dụng phía sau: giấy phép, ưu đãi, dung lượng hoặc dữ liệu được cấp sau đăng ký.
- Khả năng phục vụ của từng tenant khi có một tenant bị tấn công.

Xác minh email chứng minh khả năng nhận thư tại thời điểm xác minh theo quy trình. Nó không chứng minh mỗi người chỉ có một tài khoản, không loại trừ bot và không tự kiểm soát quyền dùng ưu đãi nghiệp vụ.

## 2. Dò tài khoản qua nhiều kênh

### 2.1. Thông báo nhìn thấy trên giao diện

Hai phản hồi sau tạo ra một phép thử trực tiếp:

```text
Email A: Không tìm thấy tài khoản.
Email B: Email khôi phục đã được gửi.
```

Đối với một yêu cầu khôi phục công khai, có thể dùng thông báo theo điều kiện:

> Nếu thông tin khớp với một tài khoản đủ điều kiện, hệ thống sẽ gửi hướng dẫn khôi phục. Vui lòng kiểm tra hộp thư và mục thư rác.

Thông báo này không khẳng định tài khoản có tồn tại, đang hoạt động, dùng mật khẩu cục bộ hay đã được liên kết với nhà cung cấp danh tính bên ngoài.

Sự thống nhất cần bao phủ cả trường hợp tài khoản bị khóa, vô hiệu hóa, chưa xác minh email hoặc không có credential được khôi phục tại Keycloak. Không biến mỗi trạng thái nội bộ thành một thông báo công khai khác nhau.

### 2.2. HTTP, chuyển hướng và dữ liệu ẩn

Dù hai trang đều có cùng câu chữ, kẻ tấn công vẫn có thể so sánh:

- Mã HTTP, URL đích và chuỗi chuyển hướng.
- Mã lỗi hoặc trường dữ liệu trong JSON.
- Nội dung HTML, phần tử ẩn, kích thước phản hồi và cookie được tạo.
- Thời gian phản hồi và hành vi khi gọi nhiều lần.
- Thông báo trên một ngôn ngữ khác hoặc ở một ứng dụng dùng chung realm.

Nguyên tắc phản hồi thống nhất và tránh các khác biệt phân biệt được giữa tài khoản tồn tại/không tồn tại được trình bày trong [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages).

Đổi câu chữ trong theme không chứng minh rằng toàn bộ luồng đã chống dò tài khoản. Các lớp xử lý phía máy chủ và endpoint ứng dụng phải được kiểm tra cùng lúc.

### 2.3. Khác biệt thời gian

Ví dụ một nhánh tra cứu không thấy tài khoản trả ngay, còn nhánh có tài khoản phải chờ SMTP. Khi lặp nhiều lần, khác biệt có thể trở thành tín hiệu dù câu chữ giống nhau.

Cần giảm khác biệt có thể khai thác, không đặt mục tiêu mọi request có đúng cùng số mili giây. Với một kiến trúc điều phối riêng, xử lý gửi thư bất đồng bộ có thể giúp tách thời gian phản hồi công khai khỏi SMTP. Tuy nhiên, đây là thiết kế cần triển khai và giới hạn hàng đợi; không phải khẳng định Keycloak mặc định đã có một hàng đợi email như vậy.

Thêm một khoảng ngủ ngẫu nhiên không sửa được mọi kênh thời gian. Khi nhánh có tài khoản vẫn chậm hơn một cách ổn định, người tấn công có thể lấy nhiều mẫu để giảm ảnh hưởng của nhiễu. Khoảng chờ dài còn làm tăng số kết nối và tài nguyên bị giữ.

### 2.4. Đăng ký là một quyết định sản phẩm khó hơn

Thông báo **Tên đăng nhập đã được dùng** giúp người dùng chọn tên mới nhưng cũng tiết lộ tên đó có tồn tại. Một luồng tự động đăng nhập ngay sau khi tạo tài khoản có thể tiếp tục phân biệt tài khoản mới với tài khoản cũ, dù đã thay thông báo ban đầu.

Nếu danh sách tài khoản có yêu cầu riêng tư cao, có thể thiết kế quy trình bắt đầu bằng email và trả cùng một phản hồi công khai, rồi chỉ gửi hướng dẫn phù hợp qua hộp thư. Cách này cần thiết kế toàn bộ vòng đời đăng ký, xử lý tài khoản đã tồn tại, xác minh, quyền truy cập và khả năng gửi thư. Không thể đạt được chỉ bằng cách đổi một chuỗi thông báo của Keycloak.

Nếu sản phẩm vẫn cần thông báo tên bị trùng, phải ghi nhận phần thông tin được công khai và giới hạn khả năng khai thác ở quy mô lớn. Không tuyên bố đã chống dò tài khoản hoàn toàn trong trường hợp vẫn giữ kênh phân biệt đó.

## 3. Phạm vi của các cơ chế trong Keycloak

### 3.1. Brute Force Detection bảo vệ việc đoán credential

Trong Admin Console, kiểm tra **Realm settings → Security defenses → Brute force detection**. Tùy phiên bản và cấu hình, Keycloak có thể áp dụng khóa tạm thời hoặc vĩnh viễn sau các lần xác thực thất bại vượt ngưỡng. Tài liệu cũng nêu rủi ro kẻ tấn công cố ý gây khóa tài khoản để từ chối dịch vụ. Tham khảo [Server Administration Guide: Brute force attacks](https://www.keycloak.org/docs/26.6.4/server_admin/#_brute_force_attacks).

Cơ chế này không phải bằng chứng rằng mọi thao tác đăng ký, yêu cầu khôi phục hoặc gửi lại email đều đã có hạn mức phù hợp. Kiểm thử từng đường thao tác thực tế.

Đặc biệt, không khóa tài khoản chỉ vì nhiều người gửi yêu cầu Quên mật khẩu cho tài khoản đó. Bất kỳ ai biết email của nạn nhân cũng có thể kích hoạt yêu cầu này; gắn nó với khóa đăng nhập sẽ tạo thêm cách ngăn nạn nhân truy cập.

### 3.2. CAPTCHA trong luồng đăng ký

Keycloak có tích hợp reCAPTCHA cho registration flow. Khi dùng, cần xác nhận luồng đang được realm bind, execution tương ứng, cấu hình khóa, tên miền và theme thực tế. Các lựa chọn hỗ trợ phụ thuộc phiên bản; hướng dẫn nằm trong [Server Administration Guide: Enabling reCAPTCHA](https://www.keycloak.org/docs/latest/server_admin/#_recaptcha).

Một CAPTCHA được bật ở đăng ký không tự bảo vệ trang Quên mật khẩu, nút gửi lại email hay API tùy chỉnh. Mỗi đường đó cần được đánh giá riêng. Với luồng cần CAPTCHA mà nền tảng chưa có thành phần phù hợp, phải có thiết kế tích hợp phía máy chủ, không chỉ chèn widget vào HTML.

### 3.3. Các thiết lập hỗ trợ khác

Cần rà soát chính sách của realm và ứng dụng:

| Thành phần | Vai trò | Giới hạn cần nhớ |
|---|---|---|
| Bật/tắt tự đăng ký | Quyết định có cho người dùng tự tạo tài khoản không | Chỉ tắt khi phù hợp yêu cầu nghiệp vụ |
| Xác minh email | Yêu cầu chứng minh khả năng nhận thư trước các quyền liên quan | Bot vẫn có thể sở hữu nhiều hộp thư |
| Required actions | Buộc hoàn tất bước cần thiết trước khi tiếp tục | Không thay thế kiểm soát số lần phát hành email |
| Default roles và group được cấp khi tạo tài khoản | Giới hạn quyền mà tài khoản mới nhận được | Một tài khoản chưa đủ độ tin cậy không nên có quyền quá lớn |
| Quyền quản trị và dịch vụ gửi thư | Hạn chế ai được tạo người dùng hay yêu cầu gửi email | Một API quản trị bị lộ có thể vượt luồng công khai |
| Sự kiện và log | Cung cấp bằng chứng điều tra | Log không tự chặn được yêu cầu lạm dụng |

Không dùng việc ẩn nút trên giao diện làm biện pháp duy nhất. Đường phía máy chủ tương ứng vẫn phải áp dụng đúng chính sách.

## 4. Đặt giới hạn ở đúng tầng

Một mô hình bảo vệ có thể gồm các lớp sau:

```mermaid
flowchart TD
    A[Trình duyệt hoặc ứng dụng] --> B[Gateway hoặc reverse proxy]
    B --> C[Luồng Keycloak và thành phần điều phối phù hợp]
    C --> D[Quyết định có phát hành và gửi thư]
    D --> E[SMTP hoặc nhà cung cấp email]
    B --> F[Giám sát lưu lượng và hạn mức]
    C --> F
    E --> F
```

Gateway thường phù hợp với giới hạn lưu lượng thô, kích thước request và kết nối. Lớp hiểu ngữ nghĩa luồng phù hợp với giới hạn theo định danh và loại hành động. Lớp gửi thư cần kiểm soát số email thực sự được phát hành.

Không phải triển khai Keycloak nào cũng có sẵn một dịch vụ điều phối ở giữa. Nếu dùng luồng gốc của Keycloak, xác định nơi có thể thực thi từng kiểm soát qua cấu hình được hỗ trợ, gateway hoặc phần mở rộng được thiết kế phù hợp. Không tự dựng request gọi các URL hành động nội bộ để bỏ qua authentication session và cơ chế kiểm tra của Keycloak.

### 4.1. Vì sao chỉ giới hạn theo IP chưa đủ?

Một IP có thể đại diện cả trường học hoặc doanh nghiệp sau NAT. Chặn quá thấp làm nhiều người hợp lệ không đăng ký được. Ngược lại, bot phân tán có thể gửi ít request từ mỗi IP và vẫn tạo lượng gửi thư rất lớn.

Nên phối hợp nhiều chiều:

| Chiều giới hạn | Bảo vệ trước tình huống | Rủi ro cần quản lý |
|---|---|---|
| Nguồn truy cập | Một nguồn gửi request dồn dập | NAT, proxy dùng chung, thay đổi IP |
| Định danh được nhập | Nhiều nguồn cùng nhắm một hộp thư | Chuẩn hóa định danh sai hoặc lộ trạng thái qua phản hồi |
| Tài khoản sau khi đã xác định nội bộ | Email và username cùng trỏ một tài khoản | Chỉ áp dụng nội bộ, không làm lộ tài khoản qua mã lỗi |
| Realm hoặc tenant | Một tenant tạo quá nhiều tác vụ | Tenant lớn có nhu cầu hợp lệ cao hơn |
| Loại hành động | Spam riêng một tính năng như gửi lại xác minh | Đường thao tác tương đương có thể bị bỏ sót |
| Tổng ngân sách gửi thư | Bảo vệ nhà cung cấp và khả năng giao thư toàn hệ thống | Cần ưu tiên và cô lập để tránh ảnh hưởng dây chuyền |

Giới hạn theo miền email có thể hỗ trợ phát hiện bất thường nhưng cần thận trọng: một miền doanh nghiệp lớn không tương đương một người dùng.

### 4.2. Ngưỡng minh họa

Ví dụ chính sách để nhóm vận hành thảo luận:

```text
Cùng định danh, cùng loại email: có khoảng chờ 60 giây
Cùng định danh: tối đa 5 email trong một giờ
Theo nguồn truy cập: hạn mức riêng theo loại hành động và mức rủi ro
Theo realm: ngân sách phát hành email trong cửa sổ thời gian
Toàn hệ thống: giới hạn đồng thời, độ dài hàng đợi và tốc độ gửi
```

Đây là chính sách minh họa, không phải các khóa cấu hình mặc định của Keycloak. Đơn vị, cửa sổ thời gian và ngưỡng phải được chọn từ lưu lượng thực tế và kiểm thử khả năng phục vụ.

Thực thi hạn mức phía máy chủ. Nút gửi lại bị vô hiệu hóa trong 60 giây ở trình duyệt chỉ là trợ giúp giao diện; một HTTP client có thể bỏ qua nó.

### 4.3. Định danh chưa tồn tại cũng cần được xử lý nhất quán

Nếu chỉ email tồn tại mới bị áp dụng hạn mức rồi trả `429`, kẻ tấn công có thể dò tài khoản bằng cách gửi lặp lại. Có thể tách hai quyết định:

- Giới hạn công khai theo nguồn và định danh đầu vào, được đánh giá nhất quán trước khi tiết lộ bất kỳ kết quả tra cứu tài khoản nào.
- Giới hạn gửi thư nội bộ sau khi xác định tài khoản đủ điều kiện, với kết quả công khai không tiết lộ việc đã gửi, bị gộp hay bị chặn theo tài khoản.

Không cần che mọi thông báo quá tải. Có thể trả một phản hồi giới hạn theo nguồn cho tất cả định danh theo cùng chính sách. Điều cần tránh là để chính sự khác biệt hạn mức tiết lộ tài khoản có tồn tại hay không.

## 5. Nhận diện nguồn truy cập và định danh đúng cách

### 5.1. IP phải đến từ chuỗi proxy tin cậy

Nếu Keycloak chỉ nhìn thấy IP của load balancer, giới hạn theo IP có thể áp dụng nhầm lên toàn bộ người dùng. Nếu hệ thống tin mọi `X-Forwarded-For` do Internet gửi tới, bot có thể tự khai một IP khác cho mỗi request.

Cần xác định chuỗi proxy được tin cậy, chặn đường truy cập vòng qua lớp bảo vệ và cấu hình ghi đè hoặc xử lý header đúng với topology. Hướng dẫn chính thức nêu các ràng buộc của forwarded headers và trusted proxies tại [Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy).

Không sao chép mù một cấu hình header giữa TLS termination và TLS passthrough. Hai mô hình có khả năng quan sát, thay đổi request khác nhau.

### 5.2. Chuẩn hóa theo quy tắc danh tính của hệ thống

Một người dùng có thể thử chữ hoa, chữ thường hoặc khoảng trắng để tránh bộ đếm đơn giản. Tuy nhiên, chuẩn hóa tùy tiện có thể gộp hai định danh khác nhau.

Quy trình tạo khóa giới hạn phải nhất quán với quy tắc tra cứu của realm. Không tự động bỏ mọi dấu chấm hoặc phần sau dấu `+` của mọi địa chỉ email; quy tắc alias khác nhau giữa nhà cung cấp và miền.

Nếu cả username và email đều dùng để khởi động khôi phục, sau khi xác định được tài khoản ở phía nội bộ nên cân nhắc bộ đếm chung cho tài khoản đó. Nếu không, mỗi dạng định danh có thể có một hạn mức riêng và tổng số thư thực tế tăng lên.

### 5.3. Khóa bộ đếm cũng là dữ liệu cần bảo vệ

Một lựa chọn thiết kế là tạo khóa từ định danh chuẩn hóa bằng HMAC với khóa bí mật ở máy chủ:

```text
identifier_key = HMAC(secret, realm || action || normalized_identifier)
```

Đây là công thức minh họa. Khi triển khai, dùng mã hóa các thành phần không nhập nhằng thay cho việc nối chuỗi tùy tiện. Khóa HMAC phải được bảo vệ và có kế hoạch thay đổi phù hợp với thời gian sống của bộ đếm.

Hash thông thường của email vẫn có thể bị đối chiếu với một danh sách email phổ biến. HMAC giảm khả năng đối chiếu đó khi người đọc kho bộ đếm không có khóa. Nó không làm bộ đếm trở thành dữ liệu công khai hay loại bỏ nhu cầu hạn chế quyền truy cập.

## 6. Chặn lạm dụng gửi thư tại thời điểm phát hành

OWASP khuyến nghị bảo vệ yêu cầu quên mật khẩu khỏi gửi tự động quá mức, đồng thời không thay đổi trạng thái tài khoản trước khi người dùng cung cấp bằng chứng hợp lệ. Tham khảo [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

Đối với Keycloak, phải đưa vào phạm vi tất cả nguồn gửi thư liên quan:

- Yêu cầu Quên mật khẩu.
- Email xác minh khi đăng ký và thao tác gửi lại.
- Email cho required actions do quản trị viên hoặc dịch vụ phát hành.
- Các cổng hỗ trợ, tác vụ đồng bộ hoặc API ứng dụng có quyền gọi thao tác quản trị tương ứng.

Một hạn mức trên trang công khai không ngăn một backend bị lạm dụng gọi chức năng gửi thư bằng credential quản trị.

### 6.1. Gộp các lần bấm và chống xử lý trùng

Trong một khoảng ngắn, nhiều lần bấm cùng hành động có thể được gộp thành một yêu cầu gửi. Cần bảo vệ cả hai lớp:

1. Kiểm tra khoảng chờ và ngân sách phát hành trước khi tạo tác dụng phụ.
2. Dùng cơ chế đồng bộ hoặc thao tác nguyên tử để hai request đồng thời không cùng vượt qua.

Trên nhiều instance, biến đếm chỉ nằm trong bộ nhớ của từng instance không tạo ra hạn mức toàn cụm. Kho trạng thái chia sẻ hoặc cơ chế phân phối hạn mức phải có ngữ nghĩa phù hợp.

Nếu dùng hàng đợi, cần xét việc worker xử lý lại sau lỗi và nhà cung cấp trả kết quả không rõ đã nhận thư hay chưa. Không tuyên bố giao email chính xác một lần nếu hệ thống thực tế có cơ chế thử lại có thể tạo bản sao. Hạn chế bản sao bằng định danh tác vụ, ghi nhận kết quả và chính sách retry có giới hạn.

### 6.2. Kiểm soát thử lại và quá tải

Một SMTP server lỗi không nên dẫn tới việc thử lại không giới hạn rồi gửi dồn hàng nghìn email cũ khi dịch vụ phục hồi. Xác định số lần retry, khoảng cách thử lại, tuổi tối đa của tác vụ và ngân sách phục hồi.

Với thư chứa action token, độ trễ còn làm giảm thời gian người dùng có thể sử dụng liên kết. Khi có lớp điều phối phát hành riêng, cân nhắc thời điểm yêu cầu Keycloak tạo email để tránh tạo token rồi giữ tác vụ quá lâu. Không sửa nội dung token đã ký để kéo dài hạn.

Khi kho hạn mức hoặc dịch vụ CAPTCHA gặp lỗi, lựa chọn đóng hay tiếp tục phục vụ phải được xác định trước cho từng hành động. Có thể sử dụng ngân sách cục bộ khẩn cấp bị giới hạn, cơ chế giảm chức năng hoặc trả thông báo tạm thời. Không để lỗi của lớp chống lạm dụng mặc nhiên mở toàn bộ khả năng gửi thư vô hạn.

### 6.3. Nội dung thư cũng có thể bị lợi dụng

Không chèn tùy ý dữ liệu người dùng nhập vào tiêu đề hoặc nội dung thư. Tên hiển thị, mô tả tổ chức hoặc URL không được kiểm soát có thể biến email hợp lệ của hệ thống thành phương tiện phát tán nội dung lừa đảo.

Giữ mục đích thư rõ ràng, tạo URL từ cấu hình hostname và client được phép, và xử lý dữ liệu động an toàn theo ngữ cảnh hiển thị. Không cung cấp API công khai cho phép chọn tùy ý người nhận, realm và nội dung thư rồi gửi bằng uy tín tên miền của tổ chức.

## 7. CAPTCHA và tín hiệu rủi ro

CAPTCHA làm tăng chi phí tự động hóa nhưng có thể bị vượt qua, được giải thuê hoặc gây khó cho người dùng hợp lệ. Vì vậy, đặt nó cùng các lớp giới hạn và quan sát.

Các tiêu chí triển khai gồm:

- Kết quả được xác minh phía máy chủ trước tác dụng phụ cần bảo vệ.
- Luồng đăng ký đang hoạt động thực sự chứa bước bắt buộc tương ứng.
- Giao diện tùy chỉnh vẫn hỗ trợ bước xác minh và xử lý lỗi.
- Có chính sách cho việc nhà cung cấp không truy cập được hoặc trả lỗi.
- Đánh giá khả năng tiếp cận, thiết bị, mạng và khu vực người dùng.
- Không coi việc tải được JavaScript hay có một trường form là bằng chứng đã vượt thử thách.

Nếu dùng đánh giá rủi ro, kết hợp các tín hiệu như tần suất, sự phân tán nguồn, số định danh khác nhau và kết quả hành động. User-Agent hay dấu hiệu trình duyệt riêng lẻ đều có thể bị giả mạo.

Có thể tăng yêu cầu xác minh với yêu cầu rủi ro cao. Tuy nhiên, quy tắc kích hoạt không nên chỉ khác nhau theo việc tài khoản có tồn tại, vì chính thử thách xuất hiện hay không cũng có thể tạo thêm tín hiệu dò tài khoản.

## 8. Hạn chế hậu quả của đăng ký hàng loạt

Chặn bot ở cửa vào và giới hạn quyền sau đăng ký bổ sung cho nhau. Nếu tài khoản vừa tạo lập tức được tài nguyên đắt tiền, vài lần bot vượt qua vẫn có thể gây thiệt hại.

Trong Keycloak và ứng dụng, cần xác định rõ:

- Role/group mặc định nào được gán khi tài khoản được tạo.
- Điều kiện nào phải hoàn thành trước khi nhận quyền truy cập thực tế.
- Quyền nào chỉ được cấp sau phê duyệt hoặc kiểm tra nghiệp vụ riêng.
- Tài nguyên nào được cấp một lần và dựa trên tín hiệu đáng tin cậy nào.
- Tài khoản hoặc đăng ký chưa hoàn tất được giữ bao lâu và xử lý theo chính sách nào.

Ứng dụng phải thực thi các điều kiện trên bằng dữ liệu và quyền được tin cậy. Chỉ ẩn nút trên giao diện khi email chưa xác minh không bảo vệ được API nghiệp vụ.

Với realm nhiều tenant, quota cần có mức cô lập phù hợp. Một tenant bị lạm dụng không nên chiếm hết ngân sách thư của tenant khác. Đồng thời cần một mức tổng để việc tạo nhiều tenant không nhân vô hạn năng lực gửi thư.

Trong luồng liên kết danh tính, không gộp tài khoản chỉ vì bot cung cấp cùng chuỗi email. Quyết định liên kết cần dựa trên mức tin cậy của nhà cung cấp và quy trình xác minh tài khoản; chống đăng ký hàng loạt không được làm yếu việc liên kết danh tính.

## 9. Một thuật toán điều phối minh họa

Pseudocode dưới đây mô tả ý tưởng cho thành phần hiểu ngữ nghĩa yêu cầu. Nó không phải cấu hình sẵn hay mã nguồn nội bộ của Keycloak.

```text
handle_public_recovery(request):
    context = resolve_trusted_realm_and_action(request)
    validate_request_shape_and_flow_state(request)

    source = resolve_source_from_trusted_proxy_chain(request)
    identifier = normalize_using_realm_policy(request.identifier)
    input_key = protected_key(context, identifier)

    apply_source_and_input_limits_consistently(source, input_key)
    verify_required_anti_automation_controls(request)

    decision = evaluate_eligibility_privately(identifier, context)

    if decision.eligible:
        if reserve_send_budget_atomically(decision.account, context):
            issue_through_authorized_keycloak_flow(context, decision)
        else:
            record_internal_suppression_without_public_account_details()

    return_generic_public_outcome()
```

Các điểm quan trọng của thuật toán:

1. Realm, hành động và nguồn truy cập được xác định qua ngữ cảnh tin cậy, không nhận tùy ý từ payload rồi cấp quyền quản trị.
2. Giới hạn công khai được áp dụng nhất quán trước khi kết quả tra cứu tài khoản bị lộ.
3. Kiểm tra ngân sách và giữ chỗ gửi phải có hiệu lực khi có request đồng thời.
4. Phát hành thư đi qua luồng được cấp quyền và duy trì các kiểm tra cần thiết của Keycloak.
5. Kết quả nội bộ đủ chi tiết để điều tra nhưng kết quả công khai không xác nhận sự tồn tại của tài khoản.

Việc một dịch vụ có khả năng gọi Admin REST API không có nghĩa nó được phép bỏ qua chính sách khôi phục. Quyền đó phải được giới hạn theo mục đích, realm và quy trình được tổ chức cho phép.

## 10. Quan sát mà không tạo kho dữ liệu nhạy cảm mới

Các số đo hữu ích gồm:

| Số đo | Câu hỏi giúp trả lời |
|---|---|
| Số yêu cầu theo hành động và realm | Tính năng hoặc tenant nào đang tăng bất thường? |
| Số định danh khác nhau theo nguồn | Có dấu hiệu quét danh sách tài khoản không? |
| Số nguồn khác nhau nhắm một định danh | Có chiến dịch gửi thư tới một nạn nhân không? |
| Số yêu cầu, số lần bị gộp và số thư thực gửi | Giới hạn có giảm tác dụng phụ thực tế không? |
| Kết quả CAPTCHA theo nhóm lưu lượng | Có tín hiệu lạm dụng hoặc chặn nhầm không? |
| Lỗi SMTP, độ trễ và lượng tồn đọng | Người dùng có nhận được thư hữu ích đúng lúc không? |
| Tỉ lệ hoàn tất đăng ký/khôi phục | Biện pháp mới có làm người dùng hợp lệ bỏ cuộc không? |

Không ghi mật khẩu, action token, access token, toàn bộ URL chứa bí mật hoặc credential SMTP. Dữ liệu định danh cần được giảm thiểu, che hoặc bảo vệ theo nhu cầu điều tra; kho log phải có kiểm soát truy cập và thời gian lưu phù hợp. Xem [OWASP Logging Cheat Sheet: Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Đối với metrics, tránh dùng email, username hoặc IP làm label có số lượng giá trị không giới hạn. Có thể dùng metrics tổng hợp và giữ chi tiết cần thiết trong kho sự kiện được bảo vệ riêng.

Ví dụ schema sự kiện do tổ chức thiết kế:

```text
realm: workforce
operation: password-recovery-request
source_class: public-web
identifier_key: <HMAC_VALUE>
public_outcome: generic-accepted
internal_outcome: suppressed-by-recipient-budget
policy_version: recovery-2026-11
correlation_id: req-example-001
```

Tên trường và giá trị này không phải sự kiện mặc định của Keycloak. Khi tích hợp, đối chiếu loại event và log thực tế của phiên bản triển khai, tránh giả định mỗi thư đều có sẵn một event với đầy đủ chi tiết mong muốn.

Một `public_outcome` được chấp nhận chỉ mô tả điều đã trả cho trình duyệt. Nó không khẳng định đã gửi thư hoặc người dùng đã hoàn tất quy trình.

## 11. Kiểm thử theo tình huống đối kháng

Thực hiện bằng realm thử nghiệm, tài khoản do nhóm kiểm soát và email sink hoặc miền thử nghiệm. Không gửi thư hàng loạt tới hộp thư người thật để kiểm tra hạn mức.

### 11.1. Kiểm thử dò tài khoản

Chuẩn bị tập định danh gồm tài khoản tồn tại, không tồn tại, vô hiệu hóa, chưa xác minh email và dùng nhà cung cấp danh tính bên ngoài. Với cùng loại request:

- So sánh nội dung công khai, mã HTTP, chuyển hướng và dữ liệu trả về.
- Kiểm tra cả các ngôn ngữ và theme được hỗ trợ.
- Quan sát nhiều mẫu thời gian trong điều kiện tương đương; không kết luận từ một cặp request.
- Lặp qua khoảng chờ và hạn mức để xem phản hồi giới hạn có tạo kênh phân biệt không.
- Kiểm tra API hoặc cổng hỗ trợ khác có vô tình trả trạng thái chi tiết hơn không.

Mục tiêu là phát hiện khác biệt có thể khai thác. Không ép mọi luồng về một mã HTTP nếu điều đó làm sai hợp đồng giao thức hoặc che lỗi hệ thống cần xử lý; thay vào đó, thiết kế kết quả công khai nhất quán theo từng nhóm tình huống hợp lệ.

### 11.2. Kiểm thử gửi thư và tự động hóa

| Kịch bản | Kết quả cần xác minh |
|---|---|
| Một nguồn gửi dồn dập | Có giới hạn trước khi tài nguyên bị cạn |
| Nhiều nguồn cùng nhắm một hộp thư | Số thư thực tế vẫn bị giới hạn theo người nhận/tài khoản |
| Một nguồn thử rất nhiều định danh | Phát hiện được hành vi quét và giới hạn phù hợp |
| Người dùng sau NAT cùng đăng ký | Không chặn hàng loạt chỉ vì chia sẻ IP |
| Đổi chữ hoa/thường, khoảng trắng và dạng định danh | Bộ đếm nhất quán với quy tắc tra cứu |
| Username và email cùng trỏ một tài khoản | Không nhân hạn mức thực gửi ngoài ý muốn |
| Request gửi đồng thời tới nhiều instance | Hạn mức toàn cụm vẫn có hiệu lực |
| Bỏ qua giao diện và gọi trực tiếp đường xử lý | Các kiểm soát bắt buộc vẫn được áp dụng |
| Giả mạo forwarded header | Không tự thay đổi nguồn truy cập được tin cậy |
| SMTP hoặc kho hạn mức lỗi | Hành vi suy giảm đúng chính sách, không gửi vô hạn |
| Worker xử lý lại cùng tác vụ | Bản sao được kiểm soát và không có vòng lặp retry |
| Một tenant sử dụng hết quota | Tenant khác còn khả năng phục vụ theo thiết kế |
| Bot vượt được CAPTCHA | Quyền và tác dụng phụ sau đăng ký vẫn bị giới hạn |

Cần đo cả số request bị chặn và số email thật được gửi. Hệ thống có thể hiển thị nhiều lần bị chặn nhưng vẫn gửi thư trùng do tranh chấp đồng thời hoặc một đường phát hành khác chưa được bảo vệ.

## 12. Triển khai và ứng phó khi bị lạm dụng

Có thể đưa chính sách vào vận hành theo các bước:

1. **Lập bản đồ hành động.** Liệt kê đăng ký, quên mật khẩu, gửi lại xác minh, thao tác quản trị và các API ứng dụng tạo tác dụng phụ tương đương.
2. **Quan sát lưu lượng hợp lệ.** Xác định nhóm người dùng sau NAT, thời điểm cao điểm và mức gửi thư bình thường theo tenant.
3. **Kiểm chứng nguồn và định danh.** Sửa chuỗi proxy, quy tắc chuẩn hóa và nơi thực thi hạn mức trước khi dựa vào bộ đếm.
4. **Áp dụng theo phạm vi.** Đặt ngưỡng, khoảng chờ và chính sách suy giảm; nếu có chế độ chỉ quan sát thì dùng để đánh giá tác động trước khi cưỡng chế rộng.
5. **Kiểm thử các đường vòng.** Xác minh hành động không thể vượt qua qua client khác, endpoint tương đương hoặc quyền quản trị không phù hợp.
6. **Theo dõi kết quả người dùng.** Đánh giá tỉ lệ hoàn tất, số thư thật, chặn nhầm và yêu cầu hỗ trợ; điều chỉnh dựa trên bằng chứng.

Khi đang có chiến dịch gửi thư hàng loạt, có thể giảm ngân sách của hành động hoặc tenant bị ảnh hưởng, tăng thử thách phù hợp và chặn nguồn có bằng chứng lạm dụng. Giữ lối khôi phục cho người dùng hợp lệ theo chính sách tổ chức. Không khóa mọi tài khoản bị nhắm đến chỉ vì chúng nhận nhiều yêu cầu khôi phục.

Sau sự cố, đối chiếu nguồn phát hành email, quyền của dịch vụ, mức cô lập giữa tenant và tác động lên uy tín gửi thư. Nếu chỉ chặn IP tấn công hiện tại mà không có hạn mức theo người nhận và ngân sách tổng, cùng kiểu lạm dụng có thể xuất hiện trở lại từ các nguồn khác.

Khả năng bảo vệ tốt được thể hiện bằng ba kết quả đo được: phản hồi công khai không trở thành công cụ tra cứu tài khoản ngoài chính sách; số email và tác dụng phụ được kiểm soát ngay cả khi bot phân tán; người dùng hợp lệ vẫn có đường đăng ký và khôi phục đáng tin cậy.