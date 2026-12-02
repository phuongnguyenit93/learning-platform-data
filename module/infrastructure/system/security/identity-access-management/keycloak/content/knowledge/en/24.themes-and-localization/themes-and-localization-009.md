# Kiểm thử giao diện với MFA, khôi phục và identity broker

Một theme đăng nhập có thể hiển thị đẹp ở trang nhập mật khẩu nhưng bị lỗi khi người dùng cần nhập OTP, mở liên kết khôi phục hoặc xác nhận liên kết một tài khoản bên ngoài. Những trang ít xuất hiện trong bản demo lại thường nằm trên hành trình quan trọng nhất: người dùng phải chứng minh danh tính, lấy lại quyền truy cập hoặc quyết định tài khoản nào được liên kết.

Kiểm thử giao diện Keycloak vì thế cần đi theo luồng và trạng thái. Kết quả không chỉ là một ảnh chụp đúng thiết kế, mà còn là người dùng hoàn thành đúng thao tác và hệ thống giữ đúng danh tính, phiên và chính sách xác thực. Bài học hướng dẫn xây dựng bộ ca kiểm thử; các ca dưới đây là thiết kế thực hành, không phải kết quả kiểm thử một hệ thống đang chạy.

## 1. Tách ba loại kết quả cần quan sát

Một ca kiểm thử nên có ba lớp đánh giá độc lập:

| Lớp | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| Trình bày và khả năng sử dụng | Người dùng có đọc, hiểu và thao tác được không? | Nút đổi phương thức nằm ngoài màn hình điện thoại |
| Chuyển trạng thái chức năng | Hành động có đưa tới đúng bước tiếp theo không? | Nút tiếp tục làm mất dữ liệu giao dịch và quay về đầu luồng |
| Kết quả bảo mật | Đúng người, đúng yêu cầu xác thực và đúng phiên chưa? | Trang báo thành công nhưng ứng dụng nhận nhầm tài khoản |

Một ảnh chụp không chứng minh được hai lớp sau. Ngược lại, đăng nhập thành công cũng chưa chứng minh người dùng bàn phím có thể tìm và sử dụng lựa chọn phương thức thay thế.

Khi chỉ đổi theme, hãy giữ một cấu hình đối chứng với giao diện phù hợp do bản Keycloak cung cấp. Chạy cùng ca, cùng dữ liệu và cùng chính sách trên theme đối chứng và theme tùy biến giúp khoanh vùng lỗi. Nếu thay cả luồng xác thực và theme trong cùng lần thử, cần ghi nhận hai biến thay đổi đó thay vì quy mọi khác biệt cho CSS.

Tài liệu Keycloak lưu ý rằng template tùy biến có thể phải cập nhật theo bản mới. Vì vậy, bộ kiểm thử cần được dùng lại khi sửa theme, đổi bản máy chủ hoặc thay các phần kế thừa. [Keycloak: Working with themes](https://www.keycloak.org/ui-customization/themes#_creating_a_custom_html_template)

## 2. Chốt cấu hình và dữ liệu trước khi viết kỳ vọng

Đừng bắt đầu bằng câu “mọi lần đăng nhập phải hiện OTP” nếu realm đang dùng điều kiện MFA. Kỳ vọng phải xuất phát từ cấu hình được duyệt cho môi trường kiểm thử.

Thông tin nền cần ghi nhận:

- Phiên bản Keycloak, bản theme, theme cha và các loại theme đang sử dụng.
- Browser flow, các required action và các điều kiện áp dụng MFA.
- Loại OTP, độ dài, cửa sổ chấp nhận và chính sách dùng lại mã nếu bản triển khai hỗ trợ cấu hình này.
- Reset Credentials flow, thời hạn liên quan, cách xử lý OTP và yêu cầu xác thực lại sau khôi phục.
- Identity provider, giao thức OIDC hoặc SAML, First Login Flow và các bước sau đăng nhập broker nếu có.
- Chính sách tạo mới, liên kết tài khoản và dữ liệu hồ sơ bắt buộc.
- Ngôn ngữ, trình duyệt, thiết bị và đường dẫn công khai cần hỗ trợ.

Một bộ dữ liệu giả định có thể gồm:

| Mã dữ liệu | Trạng thái chuẩn bị | Nhóm ca sử dụng |
| --- | --- | --- |
| U-OTP | Người dùng có OTP hợp lệ | Đúng mã, sai mã, đổi phương thức |
| U-ENROLL | Người dùng phải thiết lập phương thức theo chính sách | Trang thiết lập và required action |
| U-RECOVER | Tài khoản nội bộ có hộp thư thử nghiệm | Quên mật khẩu, liên kết hết hạn, mật khẩu mới |
| U-BACKUP | Có mã khôi phục nếu môi trường hỗ trợ và đã bật | Dùng mã dự phòng, mã đã dùng |
| U-LINKED | Đã liên kết một danh tính IdP kiểm thử | Broker đăng nhập lại |
| U-NEW | Danh tính IdP chưa có liên kết hoặc tài khoản tương ứng | First Broker Login |
| U-COLLISION | Tài khoản cục bộ và danh tính ngoài có dữ liệu trùng theo kịch bản | Xác minh liên kết, từ chối liên kết |
| U-DENIED | Không được phép hoàn tất theo chính sách thử nghiệm | Nhánh từ chối và thông báo |

Dùng hộp thư, IdP và dữ liệu kiểm thử mà nhóm kiểm soát. Tách dữ liệu giữa các ca cần thay mật khẩu, dùng mã một lần hoặc tạo liên kết mới. Không để một ca đã thay đổi credential làm ca sau thất bại mà không rõ nguyên nhân.

Cũng cần xác định trạng thái phiên ban đầu. Một ca “bắt buộc MFA” có thể không đi qua trang dự kiến nếu đang có SSO phù hợp. Hãy tách ca bắt đầu từ trình duyệt sạch với ca cố ý kiểm tra việc tái sử dụng phiên; đừng trộn hai điều kiện này.

## 3. Lập ma trận theo trạng thái, không theo tên trang

Mỗi nhóm luồng cần có thành công, dữ liệu không hợp lệ, hủy và hết hạn. Sơ đồ dưới đây là bản đồ tư duy kiểm thử, không phải cấu hình flow mặc định của mọi realm:

```mermaid
flowchart TD
    A[Bắt đầu từ ứng dụng kiểm thử] --> B{Nhánh được cấu hình}
    B --> C[Mật khẩu và MFA]
    B --> D[Khôi phục]
    B --> E[Identity broker]
    C --> F[Thành công, sai mã, đổi phương thức, hết hạn]
    D --> G[Thư, liên kết, cập nhật credential, xác thực lại]
    E --> H[IdP thành công, hủy, lỗi, liên kết lần đầu]
    F --> I[Kiểm tra kết quả danh tính và phiên]
    G --> I
    H --> I
```

Trong từng ca, mô tả ít nhất tiền điều kiện, hành động và kết quả mong đợi. Với nhánh thất bại, nêu rõ việc gì không được xảy ra: chẳng hạn không tạo liên kết ngoài ý muốn, không xác thực mới khi chưa đáp ứng điều kiện hoặc không đổi credential của tài khoản khác.

Không cố định mọi kỳ vọng bằng một chuỗi thông báo lỗi hoặc một mã HTTP nếu giao diện và phiên bản có thể thể hiện khác nhau. Điều cần giữ ổn định là ý nghĩa, khả năng tiếp tục hợp lệ và kết quả bảo mật. Sau đó mới xác định các dấu hiệu cụ thể dùng để tự động hóa cho bản triển khai đó.

## 4. Kiểm thử MFA đã cấu hình

### Nhập và xác minh OTP

Với U-OTP, kiểm tra ít nhất các trường hợp:

| Ca | Hành động | Kỳ vọng cần xác nhận |
| --- | --- | --- |
| MFA-01 | Nhập mật khẩu đúng và mã hợp lệ | Tới đúng bước tiếp theo; ứng dụng nhận đúng danh tính sau khi hoàn tất |
| MFA-02 | Nhập mã sai đã kiểm soát | Thấy lỗi, có thể sửa hoặc tiếp tục theo chính sách; không xác thực mới trái yêu cầu |
| MFA-03 | Bỏ trống hoặc nhập định dạng không hợp lệ | Lỗi rõ ràng, không mất ngữ cảnh tài khoản hoặc giao dịch |
| MFA-04 | Dùng mã bắt đầu bằng số 0 | Trường nhập không tự làm mất số 0 hoặc đổi mã thành số khác |
| MFA-05 | Dùng mã ngoài cửa sổ được chấp nhận | Bị xử lý đúng chính sách; thông điệp giúp người dùng thử lại hợp lệ |
| MFA-06 | Thử lại mã trong điều kiện được kiểm soát | Hành vi phù hợp chính sách dùng lại mã của môi trường |

Mã OTP nên được xử lý như chuỗi ký tự trong dữ liệu kiểm thử, vì số 0 đầu chuỗi có ý nghĩa. Không dùng một phép chuyển số làm biến đổi dữ liệu rồi kết luận giao diện hoặc máy chủ sai.

Đối với TOTP, thời gian của bộ sinh mã, thời gian máy chủ và cửa sổ chấp nhận ảnh hưởng kết quả. Chờ qua một chu kỳ hiển thị chưa chắc đã đưa mã ra ngoài toàn bộ cửa sổ. Chính sách OTP của Keycloak cũng có cấu hình liên quan việc dùng lại mã ở những bản hỗ trợ; cần lấy kỳ vọng từ chính sách hiệu lực. [Tài liệu chính sách OTP trong mã nguồn Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/authentication/otp-policies.adoc)

Đừng tăng số lần thử sai không giới hạn để kiểm tra giao diện. Một ca có thể kích hoạt cơ chế bảo vệ đăng nhập và làm thay đổi tiền điều kiện của ca tiếp theo. Nên có dữ liệu riêng hoặc kế hoạch đặt lại trạng thái trong môi trường thử nghiệm.

### Thiết lập và lựa chọn phương thức

Với U-ENROLL, kiểm tra phần hướng dẫn, QR hoặc dữ liệu thiết lập, xác minh mã đầu tiên, xác nhận hoàn tất và lần đăng nhập sau. Đóng trang giữa chừng cần dẫn tới trạng thái phù hợp; không xem việc đã mở trang thiết lập là bằng chứng credential đã được đăng ký thành công.

Nếu có nhiều phương thức, kiểm tra lựa chọn thay thế bằng cả chuột và bàn phím. Phương thức không được phép không nên trở thành đường tắt chỉ vì theme còn giữ một liên kết cũ. Ngược lại, phương thức hợp lệ không nên bị che bởi CSS hoặc bị mất accessible name sau khi thay biểu tượng.

Nếu có WebAuthn hoặc passkey, tách phần hộp thoại của trình duyệt hoặc thiết bị khỏi phần theme điều khiển. Cần kiểm tra hướng dẫn trước thao tác, hủy hộp thoại, thiết bị không sẵn sàng và đường tiếp tục hợp lệ. Một ảnh chụp của theme không thể thay thế ca dùng trình duyệt và thiết bị đại diện.

Nếu có Recovery Codes, kiểm tra theo chức năng đã bật và bản đang dùng. Keycloak mô tả chúng như phương thức dự phòng, với mã được tiêu thụ theo cơ chế tương ứng. Cần kiểm tra mã đã dùng, cảnh báo liên quan và nội dung hướng dẫn; không mặc định mọi realm đều có cùng cấu hình dự phòng. [Keycloak Server Administration Guide: Recovery Codes](https://www.keycloak.org/docs/latest/server_admin/#_recovery-codes)

Không đưa QR, secret thiết lập hoặc danh sách mã khôi phục vào báo cáo công khai. Đây là dữ liệu credential, dù được tạo trong quá trình kiểm thử.

## 5. Kiểm thử khôi phục theo cả email và kết quả credential

Khôi phục không kết thúc ở thông báo “đã gửi email”. Cần đi từ trang yêu cầu tới hộp thư, mở liên kết, hoàn tất các bước được cấu hình rồi kiểm tra việc truy cập sau đó.

Luồng Reset Credentials của Keycloak có thể cấu hình cách xử lý OTP và việc buộc đăng nhập lại sau reset. Kỳ vọng của tài khoản nội bộ và tài khoản liên quan hệ thống ngoài có thể khác nhau. Không dùng một giả định duy nhất cho mọi người dùng. [Tài liệu Forgot Password trong mã nguồn Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/login-settings/forgot-password.adoc?plain=1)

Các ca cần ưu tiên:

| Ca | Tiền điều kiện và hành động | Điểm kiểm tra chính |
| --- | --- | --- |
| REC-01 | U-RECOVER yêu cầu và hoàn tất khôi phục hợp lệ | Thư đúng người, đúng dịch vụ; credential đổi đúng tài khoản |
| REC-02 | Nhập địa chỉ không có tài khoản thử nghiệm | Nội dung phù hợp chính sách tiết lộ thông tin; không lộ dữ liệu ngoài dự kiến |
| REC-03 | Mở liên kết đã hết hiệu lực theo thời hạn thực tế | Hiểu trạng thái, có đường bắt đầu lại; không thực hiện thay đổi trái phép |
| REC-04 | Mở lại liên kết sau khi đã hoàn tất | Không lặp lại tác vụ một lần ngoài điều kiện cho phép |
| REC-05 | Mật khẩu mới không đạt chính sách | Lỗi đọc được, giữ các dữ liệu không nhạy cảm cần thiết để sửa |
| REC-06 | Mở thư trên trình duyệt hoặc thiết bị khác | Hành vi phù hợp cấu hình và chính sách; không giả định cùng phiên ban đầu |
| REC-07 | Yêu cầu nhiều thư rồi mở theo thứ tự khác nhau | Kiểm tra hiệu lực từng tác vụ theo thiết kế thực tế, không suy đoán |
| REC-08 | Hoàn tất reset với người dùng đang có OTP | Có hoặc không có bước cấu hình lại đúng với flow hiệu lực |

Không mặc định rằng yêu cầu thư mới luôn vô hiệu hóa mọi liên kết cũ. Cần kiểm tra cơ chế và chính sách của bản triển khai. Tương tự, không lấy một thời gian ghi cứng trong bản dịch làm nguồn xác định hiệu lực thực tế.

Với tài khoản nội bộ dùng mật khẩu, sau khi hoàn tất có thể kiểm tra mật khẩu mới dùng được và mật khẩu cũ không còn đáp ứng việc xác thực bằng credential đó. Bắt đầu từ bối cảnh không có SSO làm che khuất bước kiểm tra mật khẩu. Nếu sau reset còn MFA hoặc required action, ca thành công phải tiếp tục tới điểm hoàn tất đã định.

Với tài khoản dùng IdP ngoài, đừng viết ca yêu cầu mật khẩu của IdP phải được đổi tại Keycloak nếu kiến trúc không cung cấp chức năng đó. Kiểm thử phải phản ánh nơi quản lý credential và đường hỗ trợ tương ứng.

Nội dung email cần được kiểm tra ở bản HTML và văn bản thuần, khi chặn ảnh và khi mở trên màn hình hẹp. Tên dịch vụ, lời hướng dẫn và hành động chính phải tiếp tục hiểu được. Khi lưu bằng chứng, che URL chứa action token và dữ liệu nhận dạng không cần thiết.

## 6. Kiểm thử identity broker theo vòng đời liên kết

Identity broker đưa thêm một hệ thống và một trạng thái phiên vào hành trình. Hãy phân biệt danh tính đã có liên kết với lần đăng nhập đầu tiên từ IdP. Keycloak có First Login Flow để xử lý lần đầu; việc tự động tạo hoặc liên kết tài khoản phụ thuộc cấu hình. Tài liệu chính thức cũng cảnh báo về liên kết tự động khi thông tin bên ngoài chưa đủ tin cậy. [Keycloak Server Administration Guide: First Login Flow](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker_first_login)

Với môi trường giả định, lập các ca sau:

| Ca | Kịch bản | Kết quả cần kiểm tra |
| --- | --- | --- |
| BRO-01 | U-LINKED đăng nhập qua IdP hợp lệ | Quay về đúng ứng dụng và đúng tài khoản Keycloak đã liên kết |
| BRO-02 | U-NEW đăng nhập lần đầu | Các bước rà soát hồ sơ hoặc tạo tài khoản đúng chính sách |
| BRO-03 | Dữ liệu email hoặc tên trùng theo kịch bản | Thực hiện bước chứng minh hoặc từ chối theo cấu hình; không liên kết chỉ vì giao diện báo khớp |
| BRO-04 | Người dùng hủy tại IdP | Trạng thái hủy rõ ràng; có đường thử lại; không tạo liên kết ngoài ý muốn |
| BRO-05 | IdP trả lỗi trong môi trường kiểm soát | Thông báo phù hợp, không lộ bí mật kỹ thuật, không lặp chuyển hướng vô hạn |
| BRO-06 | Thiếu thuộc tính hồ sơ bắt buộc | Form hiển thị đủ trường, lỗi đúng vị trí và gửi được dữ liệu hợp lệ |
| BRO-07 | Mở lại bước callback hoặc dùng giao dịch hết hiệu lực | Không xác thực mới hoặc tạo liên kết trái điều kiện; có đường bắt đầu lại |
| BRO-08 | IdP không được phép hoặc đã bị tắt trong kịch bản | Không biến nút cũ hoặc liên kết cũ thành đường truy cập hợp lệ |

Ở BRO-03, phải kiểm tra bản ghi hoặc dấu hiệu danh tính được phép quan sát, không chỉ tên hiển thị. Hai tài khoản có thể cùng tên hoặc cùng dữ liệu trông giống nhau nhưng vẫn là hai định danh khác nhau. Kỳ vọng cần nêu tài khoản nào được liên kết, IdP nào, và việc gì phải giữ nguyên nếu xác minh thất bại.

Các nút “tiếp tục”, “xác nhận” hoặc “liên kết” phải diễn đạt đúng tác động. Không để một nhãn thương hiệu chung làm mất sự khác biệt giữa tạo tài khoản mới và nối một danh tính ngoài vào tài khoản đã tồn tại.

Đối với IdP do bên khác quản lý, xác định rõ phần có thể tự động hóa và phần cần môi trường thử nghiệm của đối tác. Không quy lỗi CSS trong trang Keycloak cho hộp thoại hoặc trang thuộc miền của IdP. Tuy nhiên, vẫn cần kiểm tra việc chuyển tiếp giữa hai nơi có dễ hiểu và quay về đúng bối cảnh không.

## 7. Kiểm tra các luồng kết hợp

Các ca riêng rẽ chưa bao phủ hết việc broker và xác thực bổ sung có thể cùng xuất hiện. Hệ thống có thể yêu cầu các bước sau khi IdP trả về, rà soát hồ sơ hoặc bổ sung credential. Kỳ vọng phải dựa trên chính sách đã chốt, không dựa vào suy đoán rằng “IdP đã đăng nhập thì mọi điều kiện đều xong”.

Ví dụ một ca kết hợp:

```text
Tiền điều kiện:
  U-LINKED đã liên kết IdP kiểm thử.
  Chính sách thử nghiệm yêu cầu một bước bổ sung tại Keycloak.
  Trình duyệt bắt đầu không có phiên đáp ứng yêu cầu đó.

Hành động:
  Bắt đầu từ ứng dụng.
  Chọn IdP và xác thực tại IdP.
  Quay về Keycloak.
  Thử một dữ liệu sai tại bước bổ sung, rồi dùng dữ liệu hợp lệ.

Kỳ vọng:
  Bước bổ sung không bị bỏ qua bởi theme.
  Dữ liệu sai không hoàn tất lần xác thực mới.
  Dữ liệu hợp lệ đưa đúng tài khoản về đúng ứng dụng.
  Lỗi và lựa chọn hợp lệ vẫn thao tác được.
```

Một ca khác có thể là broker lần đầu cần cập nhật hồ sơ, sau đó tiếp tục required action. Nếu chỉ kiểm tra nút IdP đưa trình duyệt quay về Keycloak, nhóm sẽ bỏ sót các template xuất hiện ở phần sau.

Tương tự, cần kiểm tra khôi phục rồi cấu hình lại một phương thức nếu flow yêu cầu. Những chuỗi này đặc biệt hữu ích khi theme đã ghi đè template, vì lỗi có thể chỉ xuất hiện ở tổ hợp bước ít gặp.

## 8. Kiểm tra bối cảnh phiên, tab và thời gian

Giao diện xác thực làm việc với một giao dịch có vòng đời. Bộ kiểm thử nên có các tình huống:

- Mở hai lần đăng nhập ở hai tab và hoàn tất theo thứ tự khác nhau.
- Dùng nút Back hoặc tải lại sau khi đã gửi một bước.
- Để giao dịch hết hạn rồi tiếp tục từ trang đang mở.
- Đóng trang giữa chừng và bắt đầu lại từ ứng dụng.
- Giữ một phiên IdP nhưng bắt đầu lại phiên Keycloak, nếu đó là điều kiện cần hỗ trợ.

Không kỳ vọng mọi tình huống đều hiện cùng một trang lỗi. Điều cần bảo đảm là không nhầm tài khoản, không gắn kết quả vào một giao dịch không phù hợp và người dùng có cách bắt đầu lại rõ ràng.

Đối với ca thất bại, cụm từ “không có phiên” cần được viết chính xác. Một trình duyệt có thể đã có phiên trước đó. Nếu mục tiêu là chứng minh mã sai không tạo lần xác thực mới, hãy dùng bối cảnh sạch hoặc quan sát được trạng thái trước và sau; không kết luận chỉ từ việc ứng dụng vẫn mở được bằng phiên cũ.

Kiểm soát thời gian ở môi trường thử nghiệm theo phương pháp đã chuẩn bị. Thay đồng hồ trên production để làm ca hết hạn là một phạm vi vận hành khác, không cần thiết cho bài kiểm thử giao diện. Ghi rõ cách tạo dữ liệu hết hạn để ca có thể tái hiện.

## 9. Khả năng tiếp cận, ngôn ngữ và thiết bị cần đi cùng luồng

Mỗi luồng ưu tiên cần được thử bằng bàn phím và ít nhất các điều kiện hiển thị đại diện cho sản phẩm. Kiểm tra focus sau lỗi, nhãn của trường, tên của nút chỉ có biểu tượng, thứ tự tab và khả năng đọc khi phóng to.

Với password manager và mã xác thực, hãy kiểm tra nhập tự động và dán theo khả năng được hỗ trợ. Một script của theme chặn dán để buộc gõ tay có thể làm người dùng mất cơ chế hỗ trợ cần thiết. Hướng dẫn Accessible Authentication của WCAG giải thích vai trò của password manager và copy/paste trong việc giảm gánh nặng nhận thức. [W3C: Accessible Authentication Minimum](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html)

Ngôn ngữ cũng phải được thử ở nhánh lỗi. Một bản dịch có đủ nút đăng nhập nhưng thiếu lỗi của bước broker vẫn có thể làm người dùng mắc kẹt. Cần kiểm tra thông điệp dài, tên người dùng dài và nội dung có dấu; không chấp nhận việc lỗi quan trọng bị cắt chỉ vì ảnh chụp mẫu dùng chuỗi ngắn.

Nếu hỗ trợ sáng/tối hoặc bố cục di động, chọn những trạng thái khó: lỗi dưới ô OTP, danh sách phương thức, trang rà soát hồ sơ và thông báo liên kết hết hạn. Đừng chỉ chụp lại màn hình đăng nhập đầu tiên ở mọi kích thước.

Tài nguyên CSS và ảnh cũng cần được kiểm tra khi cache hoạt động bình thường. Một bản theme mới có thể đầy đủ trên máy phát triển nhưng thiếu tài nguyên trên một node hoặc ở một trạng thái chưa từng mở. Đây là phần tương thích triển khai của ca giao diện.

## 10. Tự động hóa những gì có kết quả quan sát được

Có thể tự động hóa các ca ổn định như nhập dữ liệu, xác nhận bước, đọc thư ở hệ thống thư thử nghiệm và kiểm tra danh tính ứng dụng nhận được. Dùng locator theo vai trò và tên truy cập khi phù hợp; hạn chế phụ thuộc vào vị trí tuyệt đối hoặc chuỗi class dài chỉ phục vụ trang trí.

Mã giả sau mô tả ý tưởng, không phải API của một thư viện cụ thể:

```text
du_lieu = tao_tai_khoan_thu_nghiem_co_otp()
trinh_duyet = tao_ngu_canh_trinh_duyet_sach()

bat_dau_dang_nhap_tu_ung_dung(trinh_duyet)
nhap_thong_tin_buoc_dau(du_lieu)
cho_buoc_mfa_theo_trang_thai()

nhap_ma_sai_da_kiem_soat()
kiem_tra_loi_doc_duoc_va_co_the_sua()
kiem_tra_chua_hoan_tat_xac_thuc_moi()

nhap_ma_hop_le_theo_chinh_sach(du_lieu)
cho_quay_lai_ung_dung()
kiem_tra_danh_tinh_nhan_duoc_la(du_lieu.dinh_danh_mong_doi)
```

Không bắt đầu ca bằng cách chép một URL `login-actions` hoặc callback cũ từ lần chạy trước. Hãy đi từ yêu cầu đăng nhập hợp lệ của ứng dụng rồi theo liên kết và form của giao dịch hiện tại. Điều này giữ ca gắn với hành trình thật và tránh phụ thuộc dữ liệu ngắn hạn đã hết hiệu lực.

Chờ theo trạng thái có ý nghĩa, chẳng hạn bước MFA xuất hiện hoặc thư của đúng tác vụ đã đến, thay vì ngủ cố định một số giây cho mọi môi trường. Gắn thư với người nhận và ca kiểm thử; không lấy “thư mới nhất” trong một hộp thư dùng chung rồi bấm liên kết bất kỳ.

Không retry mù những hành động tiêu thụ mã, thay mật khẩu hoặc tạo liên kết. Lần thử lại có thể chạy trên trạng thái đã thay đổi và che lỗi ban đầu. Cần biết tác vụ trước đã hoàn tất hay chưa, hoặc chuẩn bị lại dữ liệu của ca.

Một số nội dung vẫn cần kiểm tra thủ công hoặc thiết bị đại diện: trải nghiệm của trình đọc màn hình, hộp thoại WebAuthn thật và cách người dùng hiểu xác nhận liên kết. Tự động hóa nên giảm công việc lặp lại, đồng thời giữ rõ những phần chưa được đánh giá.

## 11. Ghi báo cáo có thể tái hiện và quyết định phát hành

Một lỗi giao diện nên được báo với dữ liệu đủ để người khác đi tới cùng trạng thái:

```yaml
caseId: BRO-03
keycloakVersion: ban-muc-tieu
customThemeRevision: theme-r17
flowRevision: broker-flow-r3
identityFixture: U-COLLISION
browserContext: sach-khong-co-sso
locale: vi
steps:
  - Bat dau tu ung dung kiem thu
  - Chon IdP kiem thu
  - Hoan tat xac thuc danh tinh co du lieu trung
expected: Hien thi va thuc thi buoc xac minh theo chinh sach da duyet
observed: Mo ta ket qua thuc te sau khi chay
```

Mẫu trên là cấu trúc báo cáo minh họa, không phải file cấu hình của Keycloak và chưa ghi nhận một lỗi thực tế. Khi sử dụng, bổ sung kết quả danh tính, trạng thái credential hoặc liên kết được phép quan sát, cùng bằng chứng đã che bí mật.

Với ca không thể chạy, ghi rõ lý do như chưa có thiết bị hoặc IdP thử nghiệm không sẵn sàng. Không đổi trạng thái thành đạt chỉ vì trang đầu hiển thị được. Với lỗi, phân biệt ảnh hưởng: cản trở tác vụ, làm hiểu sai tác động, nhầm danh tính hoặc tạo kết quả trái chính sách cần được xử lý theo mức độ thực tế.

Khi nâng cấp, tài liệu Keycloak yêu cầu xem lại template, message và stylesheet đã tùy biến theo thay đổi của bản mới. Danh sách ca ưu tiên nên bám vào những phần đã ghi đè và các luồng đang dùng. [Keycloak Upgrading Guide: Migrating themes](https://www.keycloak.org/docs/latest/upgrading/#_migrating_themes)

## 12. Bài tập tổng hợp

Một bản theme mới vượt qua ca đăng nhập bằng mật khẩu. Sau phát hành thử nghiệm, nút đổi phương thức MFA bị che trên điện thoại, trang mở từ email hết hạn chỉ có một thông báo tiếng Anh, và nhãn xác nhận broker không nói rõ đang liên kết tài khoản nào.

Hãy xây dựng một bộ ca tối thiểu để phát hiện ba vấn đề đó trước khi phát hành. Mỗi ca cần có dữ liệu, trạng thái phiên, thao tác, tiêu chí sử dụng và kết quả bảo mật. Bổ sung một ca đối chứng với theme của bản máy chủ, một ca kết hợp broker với bước bổ sung và một cách lưu bằng chứng không chứa secret hoặc token.

Người học hoàn thành bài khi có thể biến “kiểm thử giao diện đăng nhập” thành bộ hành trình có kỳ vọng rõ ràng cho MFA, khôi phục và broker. Bộ ca cần chứng minh người dùng thao tác được, luồng hoàn tất đúng và danh tính không bị nhầm, đồng thời chỉ ra những phần chưa được kiểm thử thay vì suy ra từ một màn hình thành công.