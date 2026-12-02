# Lựa chọn tùy chỉnh tối thiểu thay vì sao chép toàn bộ giao diện

## 1. Tùy chỉnh giao diện là tạo một phần chênh lệch có thể bảo trì

Một nhóm muốn trang đăng nhập Keycloak có logo, màu sắc và câu chữ phù hợp thương hiệu. Cách nhanh ban đầu là sao chép toàn bộ theme mặc định rồi sửa trực tiếp. Nhưng từ lúc sao chép, nhóm đã nhận trách nhiệm duy trì cả những template và hành vi mà mình không chủ ý thay đổi.

Khi Keycloak nâng cấp, theme gốc có thể bổ sung thông tin trợ năng, hỗ trợ phương thức xác thực mới hoặc thay đổi cách hiển thị lỗi. Một bản sao cũ không tự nhận các thay đổi đó trong những file đã ghi đè.

Mục tiêu phù hợp hơn là giữ một phần tùy chỉnh nhỏ, có lý do rõ ràng:

```text
Giao diện hiệu lực
    = theme cha được hỗ trợ
    + các thay đổi thương hiệu và nội dung thật sự cần
```

Tùy chỉnh tối thiểu không có nghĩa giao diện phải sơ sài. Nó có nghĩa mỗi file ghi đè đều giải quyết một yêu cầu cụ thể và có chi phí kiểm thử được hiểu rõ.

Bài học tập trung chủ yếu vào login theme. Account Console, Admin Console, email và các loại theme khác có cấu trúc, công nghệ và mức hỗ trợ khác nhau theo phiên bản; không áp dụng máy móc mọi hướng dẫn template login cho chúng.

## 2. Chọn lớp thay đổi thấp nhất đủ đáp ứng yêu cầu

Trước khi tạo template, phân loại yêu cầu:

| Yêu cầu | Lớp nên xem xét trước |
| --- | --- |
| Đổi tên hiển thị của realm | Cấu hình realm được hỗ trợ |
| Đổi câu chữ hoặc bản dịch | Message bundle và cấu hình ngôn ngữ |
| Đổi màu, khoảng cách, kiểu chữ | CSS và khả năng tùy biến của theme cha |
| Thêm hoặc thay tài nguyên thương hiệu | Static resource và điểm hiển thị được hỗ trợ |
| Thay một phần bố cục không biểu diễn được bằng các lớp trên | Một template hoặc điểm mở rộng nhỏ |
| Đổi hành vi xác thực, MFA hoặc quyền | Cấu hình hoặc logic xác thực phù hợp, không chỉ theme |

Ví dụ, thay nhãn “Đăng nhập” không cần sao chép toàn bộ `login.ftl`. Thay một authentication flow cũng không thể được giải quyết bằng cách ẩn nút trên trang.

Thực hiện theo thứ tự này giúp tránh một thay đổi nội dung nhỏ kéo theo trách nhiệm bảo trì cả trang đăng nhập.

## 3. Hiểu cơ chế kế thừa theme

Một theme tùy chỉnh có thể khai báo parent. Những tài nguyên hoặc template không được ghi đè sẽ được phân giải theo cơ chế kế thừa và import của hệ thống theme.

Ví dụ cấu trúc nhỏ:

```text
acme/
  login/
    theme.properties
    resources/
      css/
        brand.css
    messages/
      messages_vi.properties
```

Chưa có file `.ftl` nào trong ví dụ vì yêu cầu ban đầu chỉ là nội dung và hình thức đơn giản.

Theme cha phải tồn tại trong bản Keycloak đang triển khai. Các tên như `keycloak` hoặc `keycloak.v2` cần được chọn theo loại theme, phiên bản và khả năng thực tế; không coi một tên parent là đúng cho mọi môi trường.

Cũng không mặc định parent nằm như một thư mục dễ thấy trong nguồn tùy chỉnh. Nó có thể được cung cấp trong tài nguyên của bản phân phối. Khi cần xem cấu hình hoặc template gốc, dùng đúng artifact của phiên bản triển khai.

Kế thừa giúp các phần không ghi đè tiếp tục lấy từ parent. Nhưng nó không tự merge từng dòng của một template đã bị ghi đè: nếu child cung cấp một file cùng tên theo quy tắc phân giải, child chịu trách nhiệm về nội dung file đó.

## 4. Cẩn thận với thuộc tính dạng danh sách

Một lỗi thường gặp là khai báo CSS riêng rồi làm mất danh sách stylesheet của parent.

Giả sử parent được kiểm tra trên phiên bản cụ thể có:

```properties
styles=css/styles.css
```

Một child cho parent đó có thể cần giữ stylesheet nền và thêm file riêng:

```properties
parent=keycloak.v2
styles=css/styles.css css/brand.css
```

Ví dụ trên chỉ đúng khi parent và danh sách style thực tế khớp điều kiện đã nêu. Không sao chép đường `css/styles.css` sang một parent dùng đường dẫn khác.

Không giả định khai báo:

```properties
styles=css/brand.css
```

sẽ luôn có nghĩa “tự nối thêm vào mọi style của parent”. Thuộc tính có thể thay giá trị kế thừa thay vì cộng dồn như người viết mong đợi.

Tương tự, cần hiểu riêng ý nghĩa của `parent`, `import`, các tài nguyên common và những thuộc tính mà template đọc. Không thêm một import tùy ý chỉ để lỗi đường dẫn biến mất mà chưa biết nó cung cấp gì.

Một theme trông khác hoàn toàn sau khi thêm một file CSS có thể do mất style nền, không phải do thiếu hàng chục quy tắc CSS mới.

## 5. Bắt đầu bằng message bundle cho câu chữ

Ví dụ một file `messages_vi.properties` tối thiểu:

```properties
doLogIn=Đăng nhập
usernameOrEmail=Email hoặc tên đăng nhập
```

Các key phải tồn tại và được sử dụng trong parent của phiên bản đó. Nếu template không đọc key, thêm một key có tên tự đặt không tự tạo nội dung mới trên giao diện.

Chỉ ghi những câu cần thay. Không sao chép toàn bộ message bundle nếu phần lớn bản dịch gốc vẫn phù hợp. Phần không ghi đè có thể tiếp tục dùng cơ chế fallback theo cấu hình.

Khi sửa thông điệp có placeholder, giữ đúng ý nghĩa và số tham số. Không xóa `{0}` hoặc đổi cách định dạng mà chưa kiểm tra kết quả thực tế.

Cấu hình ngôn ngữ của realm và lựa chọn locale cũng cần đúng. Có file tiếng Việt chưa chứng minh người dùng có thể chọn hoặc nhận locale đó theo mong muốn.

Không đổi thông báo lỗi để vô tình tiết lộ tài khoản tồn tại hay không nếu chính sách đăng nhập dùng thông báo chung. Nội dung dịch phải giữ ý nghĩa bảo mật của thông báo, không chỉ giữ hình thức câu chữ.

## 6. CSS nên thay hình thức mà giữ chức năng và khả năng truy cập

Một thay đổi đơn giản có thể là nền và màu liên kết:

```css
body {
  background-color: #f5f7fb;
}

a {
  color: #1d4ed8;
}

a:focus-visible {
  outline: 3px solid #1d4ed8;
  outline-offset: 3px;
}
```

Đây là ví dụ minh họa; cần kiểm tra selector, độ tương phản và tương tác với CSS của parent thật. Không có một bộ selector ổn định tuyệt đối cho mọi thế hệ theme.

Nếu parent hỗ trợ design token hoặc CSS custom property phù hợp, có thể sử dụng chúng thay vì ghi đè nhiều selector chi tiết. Tên token phải được lấy từ phiên bản thật, không tự đoán rồi bù bằng `!important` khắp nơi.

Những thay đổi dễ gây lỗi:

| Thay đổi | Hậu quả có thể xảy ra |
| --- | --- |
| Ẩn mọi phần tử báo lỗi | Người dùng không biết vì sao bước xác thực thất bại |
| Bỏ outline hoặc focus indicator | Người dùng bàn phím khó nhận biết vị trí thao tác |
| Cố định chiều cao nhỏ | Thông báo dài, MFA hoặc required action bị cắt |
| Selector bám quá sâu vào cây DOM | Dễ hỏng khi parent đổi markup |
| Dùng CSS để ẩn bước hoặc lựa chọn xác thực bắt buộc | Có thể khiến luồng không hoàn tất; không thay đổi policy phía server |
| Phủ lớp trang trí lên form | Có thể chặn click, focus hoặc thông tin trợ năng |

Tài nguyên thương hiệu như logo cần có cách hiển thị phù hợp. Nếu hình mang ý nghĩa, cần thông tin thay thế và bố cục đáp ứng; không chỉ đặt mọi thông tin quan trọng vào ảnh nền.

## 7. Chỉ ghi đè template khi yêu cầu thật sự cần

Có thể cần template khi phải thêm cấu trúc mà cấu hình, message và CSS không đáp ứng được, chẳng hạn một vùng trợ giúp riêng hoặc một điều chỉnh bố cục có ý nghĩa.

Thứ tự xem xét:

1. Parent có thuộc tính hoặc điểm mở rộng được hỗ trợ không?
2. Có một fragment nhỏ được parent thực sự sử dụng không?
3. Có thể ghi đè đúng template của màn hình cần đổi không?
4. Nếu phải thay template dùng chung, ảnh hưởng tới những màn hình nào?

Tạo một file fragment mới không tự làm parent gọi nó. Điểm mở rộng phải có trong cơ chế của phiên bản hoặc được nối vào một template thật sự được thực thi.

Một file như template bố cục chung có thể ảnh hưởng nhiều màn hình: đăng nhập, lỗi, OTP, reset password và các bước khác. Số dòng ít không đồng nghĩa phạm vi ảnh hưởng nhỏ.

Khi cần ghi đè `.ftl`, lấy đúng template từ bản parent đang dùng, ghi nhận nguồn và chỉ sửa phần cần thiết. Giữ diff dễ đọc để lần nâng cấp sau biết chính xác thay đổi thương hiệu nằm ở đâu.

Không chép toàn bộ thư mục rồi xóa dần theo cảm giác. Hãy thêm từng file khi có một yêu cầu được chứng minh cần nó.

## 8. Giữ nguyên hợp đồng giao thức của trang xác thực

Template đăng nhập có thể chứa những chi tiết không nổi bật về mặt hình thức nhưng cần cho luồng xác thực:

- URL action do Keycloak tạo cho giao dịch hiện tại.
- Tên field và những giá trị ẩn cần thiết.
- Điều kiện hiển thị theo bước xác thực.
- Thông tin lỗi và trạng thái phiên.
- Dữ liệu hỗ trợ các phương thức như OTP, WebAuthn hoặc passkey theo khả năng triển khai.
- Label, liên kết trợ năng và thứ tự focus.

Không thay form action bằng một URL cố định do người thiết kế đoán. Không tự dựng một trang gửi mật khẩu tới một endpoint khác chỉ để có giao diện đẹp hơn.

Không xóa hidden field hoặc script cần thiết chỉ vì trang vẫn hiển thị được trong ca username/password đơn giản. Một luồng khác có thể phụ thuộc những dữ liệu đó.

Cũng không dùng theme để thực thi phân quyền. Ẩn một lựa chọn trên giao diện không thay thế kiểm tra quyền hoặc authentication policy phía server.

Một theme chỉ được xem là hoạt động khi các luồng được hỗ trợ hoàn tất đúng, không chỉ khi ảnh chụp trang đầu trông đúng thương hiệu.

## 9. Nội dung template vẫn cần được xử lý an toàn

Khi thêm dữ liệu động, giữ quy tắc escaping và các công cụ mà template engine cùng parent cung cấp. Không vô hiệu hóa escaping rộng để hiển thị một đoạn nội dung tùy ý.

Những nguồn cần được xem xét gồm tên hiển thị, message, thuộc tính realm, URL trợ giúp và dữ liệu mà người dùng có thể ảnh hưởng.

Một đoạn HTML hoặc URL được coi là “cấu hình nội bộ” vẫn cần xác định ai có quyền sửa. Không tự cho rằng mọi trường cấu hình đều là nguồn đáng tin để chèn markup hoặc script.

Static resource của theme thường được phân phối cho trình duyệt. Không đặt client secret, token, khóa riêng hoặc dữ liệu nội bộ trong CSS, JavaScript, ảnh hoặc file cấu hình của theme.

Hạn chế phụ thuộc bên ngoài trên trang đăng nhập. Font, script hoặc analytics từ bên thứ ba có thể ảnh hưởng khả dụng, chính sách nội dung và phạm vi dữ liệu bị quan sát. Nếu cần dùng, phải được thiết kế và kiểm thử như một phụ thuộc của luồng xác thực.

Không nới Content Security Policy rộng chỉ để một đoạn script tùy chỉnh chạy được mà chưa đánh giá nhu cầu và nguồn dữ liệu.

## 10. Đừng dùng JavaScript để vá một thiết kế theme quá rộng

Một dấu hiệu cần xem lại là phải dùng nhiều JavaScript để di chuyển node DOM, đổi form action, sửa tên field hoặc can thiệp vào sự kiện submit của parent.

Những đoạn mã đó thường phụ thuộc markup nội bộ và thứ tự thực thi. Khi parent thay đổi, trang có thể hỏng chỉ ở một phương thức xác thực hoặc một thông báo lỗi cụ thể.

Trước khi thêm script, hỏi lại:

```text
Có thể đáp ứng bằng cấu hình hoặc message không?
Có thể dùng CSS hoặc điểm mở rộng rõ ràng không?
Yêu cầu này có thực sự thuộc giao diện hay thuộc authentication flow?
Có kiểm thử được mọi màn hình bị tác động không?
```

Nếu script thật sự cần thiết, giữ phạm vi nhỏ, không truy cập thông tin xác thực ngoài nhu cầu và không tạo side effect ở những trang không liên quan.

Không tải một thư viện giao diện lớn chỉ để đổi màu hoặc thêm một liên kết trợ giúp.

## 11. Quản lý cache và triển khai trên nhiều node

Trong phát triển, có thể cần điều chỉnh cache theme/template theo option của đúng phiên bản để thấy thay đổi. Những cấu hình phục vụ vòng lặp phát triển không nên được giữ nguyên như mặc định vận hành sản xuất.

Trong môi trường thật:

- Đóng gói theme cùng quy trình phát hành có phiên bản.
- Triển khai tài nguyên nhất quán trên các node.
- Giữ chính sách cache phù hợp với cách đánh phiên bản asset.
- Kiểm tra proxy hoặc CDN nếu có.
- Có đường quay lại theme trước khi phát hành lỗi.

Một node có template mới nhưng node khác còn asset cũ có thể tạo lỗi chập chờn. Xóa cache trình duyệt của một người kiểm thử không chứng minh cluster đã nhất quán.

Có thể chuẩn bị theme mới trên các node trước khi chọn nó cho realm, rồi chuyển lựa chọn theo quy trình đã kiểm chứng. Giữ tài nguyên cần thiết cho những trang hoặc phiên đang dùng phiên bản cũ trong thời gian phù hợp.

Không chỉ sửa trực tiếp file trong một container đang chạy rồi xem đó là bản phát hành. Thay đổi cần có nguồn, phiên bản và khả năng tái tạo.

## 12. Kiểm thử nhiều màn hình và ngữ cảnh

Một tập kiểm thử cần vượt qua trang username/password ban đầu:

| Nhóm | Những trường hợp cần xem |
| --- | --- |
| Đăng nhập cơ bản | Thành công, lỗi dữ liệu, thông báo chung |
| Xác thực bổ sung | OTP, WebAuthn, passkey hoặc phương thức đang sử dụng |
| Vòng đời tài khoản | Reset password, verify email, required action theo cấu hình |
| Liên kết IdP | Danh sách lựa chọn, chuyển hướng và lỗi upstream |
| Phiên | Hết phiên, quay lại bước trước, trang lỗi |
| Ngôn ngữ | Tiếng Việt, ngôn ngữ dự phòng và nội dung dài |
| Thiết bị | Màn hình nhỏ, zoom, giao diện thích ứng |
| Trợ năng | Bàn phím, focus, label, thứ tự đọc, tương phản |
| Chế độ hiển thị | Những chế độ sáng/tối hoặc lựa chọn mà parent hỗ trợ |

Với ngôn ngữ RTL nếu được hỗ trợ, kiểm tra bằng locale và bố cục thật thay vì chỉ đổi hướng một vài selector.

Chụp ảnh so sánh giúp phát hiện thay đổi hình thức, nhưng vẫn cần kiểm tra tương tác. Một ảnh đẹp không cho biết nút submit, liên kết khôi phục hay bước OTP có hoạt động hay không.

Dùng dữ liệu kiểm thử cho các trường hợp nhạy cảm, không chụp token, mật khẩu hoặc thông tin cá nhân thật trong artifact giao diện.

## 13. Nâng cấp parent bằng cách xem lại phần chênh lệch

Với theme kế thừa ít file, việc nâng cấp có thể tập trung vào:

1. Parent mới có đổi tên tài nguyên hoặc selector đang dùng không?
2. Message key và placeholder có thay đổi không?
3. Những template đã ghi đè có thay đổi hợp đồng hoặc markup quan trọng không?
4. Có màn hình hoặc phương thức xác thực mới cần kiểm thử không?
5. Cache và đóng gói có còn hoạt động đúng không?

Với mỗi template ghi đè, nên biết:

```text
Template gốc của phiên bản trước
Thay đổi tùy chỉnh đã thực hiện
Template gốc của phiên bản mới
```

So sánh ba phía giúp đưa thay đổi upstream cần thiết vào phần tùy chỉnh mà vẫn giữ yêu cầu thương hiệu. Không chép template mới đè lên mọi thứ rồi sửa lại từ trí nhớ, cũng không giữ mã cũ vô hạn vì trang đầu vẫn mở được.

Có thể ghi nhận parent, phiên bản đã kiểm thử, danh sách file ghi đè và lý do của từng file trong tài liệu bảo trì. Mỗi template không còn cần thiết nên được loại bỏ để trở lại kế thừa.

## 14. Khi nào một bản tùy chỉnh rộng là có cơ sở?

Một thiết kế khác biệt lớn có thể cần nhiều template. Khi đó phải thừa nhận đây là một nhánh giao diện có trách nhiệm bảo trì rộng hơn.

Cần có:

- Yêu cầu không thể đáp ứng hợp lý bằng lớp thay đổi nhỏ hơn.
- Người sở hữu và khả năng theo dõi upstream.
- Bộ kiểm thử cho những luồng được hỗ trợ.
- Kế hoạch cập nhật khi nâng cấp Keycloak.
- Đánh giá trợ năng, nội dung và tương tác bảo mật.
- Cách rollback khi một bước xác thực bị hỏng.

Không chọn một bản sao toàn bộ chỉ vì nó giúp thay một logo nhanh hơn trong lần đầu. Chi phí xuất hiện ở những lần nâng cấp và những luồng ít được nhìn thấy.

Nếu một nhóm không thể duy trì bộ kiểm thử tương ứng, thu hẹp thiết kế tùy chỉnh thường là lựa chọn thực tế hơn.

## 15. Ví dụ lộ trình cho một yêu cầu thương hiệu nhỏ

Yêu cầu: trang đăng nhập có nền sáng, màu liên kết của Acme, nhãn tiếng Việt và logo theo điểm hiển thị được hỗ trợ.

Một lộ trình hợp lý:

```text
Kiểm tra cấu hình realm có sẵn
    -> chọn parent đúng phiên bản
    -> thêm brand.css nhỏ
    -> thêm đúng message key cần đổi
    -> dùng khả năng logo/resource phù hợp
    -> kiểm thử các luồng đăng nhập
    -> chỉ thêm template nếu còn yêu cầu chưa đáp ứng
```

Tiêu chí hoàn thành không phải số file đã tạo. Có thể hoàn thành với vài file nhỏ nếu giao diện đạt yêu cầu và các luồng vẫn hoạt động.

Một bản tùy chỉnh tối thiểu nên chứng minh được rằng style nền vẫn được giữ, message fallback còn đúng, không có bí mật trong asset, các màn hình quan trọng sử dụng được và phần ghi đè có thể đối chiếu với parent khi nâng cấp.

Kế thừa theme hiệu quả giữ trách nhiệm rõ ràng: Keycloak cung cấp hành vi và giao diện nền của phiên bản; theme tùy chỉnh chỉ sở hữu phần thay đổi có chủ đích. Càng ít sao chép không cần thiết, nhóm càng có thể tập trung kiểm thử và bảo trì đúng những gì mình thực sự thay đổi.