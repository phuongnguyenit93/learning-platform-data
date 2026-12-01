# Khả năng truy cập, bàn phím và thông báo lỗi rõ ràng

## 1. Trang đăng nhập phải sử dụng được trong nhiều cách tương tác

Người dùng có thể đăng nhập bằng bàn phím, trình đọc màn hình, trình quản lý mật khẩu, thiết bị cảm ứng hoặc trình duyệt đang phóng to. Một giao diện trông rõ trên màn hình của người thiết kế vẫn có thể không dùng được trong những ngữ cảnh này.

Với Keycloak, yêu cầu không chỉ áp dụng cho form username/password. Nó còn liên quan tới OTP, passkey, khôi phục tài khoản, required action, lựa chọn identity provider, lựa chọn ngôn ngữ và thông báo phiên hết hạn.

Một theme tốt cần giúp người dùng trả lời được:

```text
Tôi đang ở bước nào?
Tôi cần nhập hoặc chọn gì?
Phần tử nào đang có focus?
Có lỗi gì và tôi có thể làm gì tiếp theo?
Khi nào thao tác đang xử lý, hoàn tất hoặc cần làm lại?
```

Khả năng truy cập không thay thế kiểm soát xác thực. Mục tiêu là giúp người dùng hoàn thành đúng policy bằng những cách tương tác phù hợp, không mở đường bỏ qua policy.

## 2. Giữ cấu trúc ngữ nghĩa của form

Ưu tiên phần tử HTML đúng chức năng:

| Nhu cầu | Phần tử hoặc cơ chế phù hợp |
| --- | --- |
| Nhập thông tin | Input có label liên kết |
| Gửi form | Button submit |
| Thực hiện hành động trong trang | Button với type phù hợp |
| Điều hướng | Link có đích rõ ràng |
| Chọn ngôn ngữ hoặc phương án | Control có ngữ nghĩa và cách thao tác chuẩn |
| Tiêu đề bước | Heading theo cấu trúc hợp lý |

Không thay một button bằng `div` có sự kiện click chỉ để dễ thiết kế. Khi làm vậy, nhóm có thể phải tự tái tạo focus, keyboard interaction, trạng thái và tên truy cập vốn đã có trong control gốc.

Ví dụ cấu trúc minh họa:

```html
<label for="username">Email hoặc tên đăng nhập</label>
<input
  id="username"
  name="username"
  type="text"
  autocomplete="username"
  aria-describedby="username-help"
>
<p id="username-help">Dùng thông tin đăng nhập đã được cấp cho bạn.</p>

<button type="submit">Đăng nhập</button>
```

Đây là ví dụ về ngữ nghĩa, không phải template thay thế hoàn chỉnh. Khi áp dụng vào Keycloak, phải giữ form action động, tên field, dữ liệu giao dịch và điều kiện của template đúng phiên bản.

Không sao chép một đoạn HTML độc lập rồi bỏ những trường ẩn hoặc logic mà authentication flow cần.

## 3. Label không được chỉ tồn tại dưới dạng placeholder

Placeholder có thể biến mất khi người dùng nhập và không thay thế một label rõ ràng. Người dùng cần biết field đang chứa dữ liệu gì, kể cả sau khi đã điền.

Label phải được liên kết với đúng control bằng cơ chế phù hợp, chẳng hạn cặp `for` và `id` duy nhất. Tên truy cập cần tương ứng với nội dung nhìn thấy để người dùng trình đọc màn hình hoặc điều khiển bằng giọng nói không nhận hai tên khác nhau cho cùng một field.

Các hướng dẫn dài nên nằm ở phần mô tả, không nhét toàn bộ vào label. Dùng liên kết mô tả như `aria-describedby` khi cần và tránh lặp nội dung giống nhau nhiều lần.

Nếu field bắt buộc, thể hiện rõ ý nghĩa đó bằng cả giao diện và thuộc tính phù hợp với bước hiện tại. Không thêm `required` máy móc cho một field không tồn tại hoặc không cần trong luồng passwordless.

Không dùng chỉ màu sắc, một dấu sao không giải thích hoặc một icon để truyền đạt yêu cầu quan trọng.

## 4. Thứ tự bàn phím phải theo luồng đọc và thao tác

Người dùng cần đi qua trang bằng Tab và Shift+Tab một cách dự đoán được.

Một thứ tự hợp lý có thể gồm:

```text
Lựa chọn ngôn ngữ nếu có
Thông tin đăng nhập
Mật khẩu
Hiện hoặc ẩn mật khẩu nếu có
Các lựa chọn liên quan
Nút đăng nhập
Liên kết khôi phục hoặc lựa chọn khác
```

Thứ tự thực tế cần phù hợp bố cục và nội dung của bước. Không đặt `tabindex` dương ở khắp nơi để ép một thứ tự khác với DOM; điều đó dễ hỏng khi thêm field hoặc thay locale.

Kiểm tra rằng:

- Mọi hành động cần thiết đều thao tác được bằng bàn phím.
- Focus không đi vào phần tử trang trí hoặc vùng đã ẩn.
- Không có bẫy khiến người dùng không thể ra khỏi dropdown, dialog hoặc vùng trợ giúp.
- Enter và Space có hành vi phù hợp với control.
- Việc nhấn Enter trong form không gửi hai request do cả xử lý native và script cùng chạy.

Nếu có dialog, cần quản lý focus khi mở, khi đóng và khi quay lại control đã kích hoạt. Không để focus rơi về đầu trang hoặc một phần tử không còn tồn tại mà không có lý do.

## 5. Focus phải nhìn thấy và không bị che

Không xóa focus indicator chỉ vì đường viền trông không hợp thiết kế. Người dùng bàn phím cần biết đang ở đâu trước khi nhấn Enter hoặc Space.

Ví dụ CSS minh họa:

```css
:focus-visible {
  outline: 0.2rem solid #1d4ed8;
  outline-offset: 0.15rem;
}
```

Màu và độ dày cần được kiểm tra trên nền thật, các chế độ hiển thị được hỗ trợ và những trạng thái lỗi. Ví dụ không phải một bảo đảm độ tương phản cho mọi theme.

Đảm bảo focus không bị cắt bởi `overflow`, che bởi header cố định hoặc đẩy ra ngoài vùng nhìn thấy. Khi phóng to trang hoặc dùng màn hình nhỏ, control đang focus vẫn phải có thể được tìm và sử dụng.

Không chỉ thay màu chữ rất nhẹ để biểu thị focus. Nếu dùng hover cho một hiệu ứng hỗ trợ, kiểm tra người dùng bàn phím cũng nhận được thông tin cần thiết.

Các đoạn script tự động focus cần có mục tiêu rõ. Không liên tục đưa focus về ô đầu tiên khi người dùng đã chủ động di chuyển.

## 6. Password manager, autofill và nút hiện mật khẩu

Một trang đăng nhập nên phối hợp với trình quản lý mật khẩu thay vì cản nó.

Những nguyên tắc cần giữ:

- Tên field và ngữ nghĩa phù hợp với luồng của Keycloak.
- Thuộc tính autocomplete tương ứng, như username và current password ở bước đăng nhập.
- Luồng tạo hoặc đổi mật khẩu dùng ngữ nghĩa phù hợp với mật khẩu mới.
- Không chặn paste chỉ để buộc người dùng gõ tay.
- Không dùng script làm mất giá trị autofill hoặc gửi form trước khi người dùng có thể kiểm tra.

Nếu có nút hiện mật khẩu, dùng button không tự submit form. Nó phải có tên truy cập mô tả hành động, chẳng hạn “Hiện mật khẩu” khi mật khẩu đang được che và “Ẩn mật khẩu” khi đang hiển thị.

Không đọc giá trị mật khẩu trong live region, tooltip, label hoặc log. Chỉ thông báo trạng thái cần thiết.

Nếu chọn mô hình toggle có trạng thái như `aria-pressed`, phải giữ tên và trạng thái nhất quán theo mô hình tương tác đó. Không kết hợp các nhãn và trạng thái mâu thuẫn khiến người dùng không biết nút sẽ làm gì.

Một thay đổi theme không nên phá những thuộc tính mà parent dùng để hỗ trợ autofill hoặc xác thực tích hợp với trình duyệt.

## 7. Phân biệt lỗi nhập liệu với lỗi xác thực

Thông báo cần đủ rõ để người dùng sửa được, nhưng không tiết lộ thông tin mà policy muốn giữ kín.

| Tình huống | Thông điệp khái niệm phù hợp |
| --- | --- |
| Bỏ trống field bắt buộc | “Nhập email hoặc tên đăng nhập.” |
| Địa chỉ không đúng định dạng được yêu cầu | Giải thích định dạng cần nhập |
| Thông tin đăng nhập không hợp lệ | Thông báo chung theo chính sách, không chỉ ra tài khoản tồn tại |
| OTP không được chấp nhận | Nêu mã không hợp lệ hoặc đã hết hạn theo luồng |
| Phiên xác thực đã hết hạn | Giải thích cần bắt đầu lại và cung cấp hành động rõ |
| Hạ tầng tạm lỗi | Nêu chưa thể hoàn tất, không khẳng định sai rằng người dùng nhập sai mật khẩu |

Không đổi một thông báo chung thành “Email có tồn tại nhưng mật khẩu sai” chỉ để câu chữ có vẻ cụ thể hơn. Theme phải giữ nguyên ý nghĩa bảo mật của lỗi.

Với khôi phục tài khoản, có thể cần thông báo không tiết lộ việc một địa chỉ đã đăng ký hay chưa. Cả backend và giao diện phải cùng giữ chính sách đó; chỉ sửa câu chữ không ngăn rò rỉ qua dữ liệu hoặc hành vi khác.

Không đưa stack trace, tên hệ thống nội bộ, token hoặc dữ liệu giao dịch vào thông báo cho người dùng.

## 8. Gắn lỗi với đúng field và có tóm tắt khi cần

Khi một field có lỗi, cần có cả biểu hiện nhìn thấy và liên kết ngữ nghĩa.

Ví dụ minh họa cho lỗi bỏ trống:

```html
<label for="username">Email hoặc tên đăng nhập</label>
<input
  id="username"
  name="username"
  type="text"
  autocomplete="username"
  aria-invalid="true"
  aria-describedby="username-help username-error"
>
<p id="username-help">Dùng thông tin đăng nhập đã được cấp cho bạn.</p>
<p id="username-error">Nhập email hoặc tên đăng nhập.</p>
```

Chỉ đặt trạng thái lỗi khi có căn cứ từ bước kiểm tra; không đánh dấu mọi field là invalid ngay khi trang vừa mở.

Với lỗi nhiều field hoặc lỗi toàn form, có thể có một vùng tóm tắt. Nó nên nêu vấn đề và cách tiếp tục, đồng thời có liên kết hoặc cơ chế đưa người dùng tới field tương ứng khi thích hợp.

Với lỗi credential chung, không gán một diễn giải chưa được phép như “username đúng, password sai”. Có thể giữ lỗi ở cấp form và liên kết tới nhóm thông tin đăng nhập theo cách được kiểm thử.

Sau khi sửa hoặc gửi lại, cập nhật trạng thái lỗi nhất quán. Không để thông báo cũ tiếp tục được đọc như lỗi hiện tại sau khi bước đã thành công.

## 9. Thông báo cho trình đọc màn hình mà không gây lặp hoặc cướp focus

Có nhiều cơ chế: heading, mô tả liên kết với field, focus vào vùng tóm tắt và live region. Không cần áp dụng tất cả cho cùng một thông báo.

Ví dụ:

- Trên một trang lỗi mới, có thể đưa focus hợp lý tới heading hoặc vùng tóm tắt có thể nhận focus.
- Với cập nhật trạng thái không chuyển trang, có thể dùng live region phù hợp.
- Với lỗi field, liên kết mô tả giúp người dùng nghe lại lỗi khi vào field.

`role=alert` hoặc mức thông báo mạnh có thể làm gián đoạn nội dung đang đọc. Không dùng cho mọi hint, mọi lần gõ hoặc mọi thay đổi màu.

Nếu vừa focus vào một vùng lỗi vừa làm cùng nội dung được đọc qua nhiều live region, người dùng có thể nghe lặp lại. Cần thử với trình đọc màn hình thật, không chỉ nhìn thuộc tính ARIA trong DOM.

Một vùng có `tabindex=-1` có thể nhận focus bằng script mà không thêm một điểm vào thứ tự Tab thường. Việc dùng nó cần gắn với một chuyển trạng thái có ý nghĩa, không phải tự động giành focus sau mỗi lần render.

Giữ nội dung lỗi dễ hiểu khi nghe độc lập. Câu “Giá trị này không đúng” thường kém hữu ích hơn một câu nêu field hoặc bước liên quan mà vẫn không tiết lộ thông tin nhạy cảm.

## 10. Loading, submit và ngăn thao tác lặp

Khi form đang xử lý, người dùng cần biết request đã được gửi. Một spinner không có tên hoặc trạng thái chỉ nhìn thấy bằng chuyển động chưa đủ cho mọi cách tương tác.

Có thể dùng một trạng thái như “Đang xử lý đăng nhập” cùng thuộc tính ngữ nghĩa phù hợp. Nếu dùng `aria-busy`, áp dụng đúng vùng đang cập nhật và trả về trạng thái bình thường khi hoàn tất.

Việc tạm ngăn submit lặp phải giữ hành vi focus dễ hiểu. Không xóa nút đang focus khỏi DOM rồi để người dùng mất vị trí. Nếu vô hiệu hóa control, cần kiểm tra cách trạng thái được thông báo và hành động khôi phục khi lỗi.

Không tự retry đăng nhập vô hạn khi server từ chối credential. Nó có thể gây tải, khóa tài khoản hoặc tạo trải nghiệm không có điểm dừng.

Khi request thất bại do mạng hoặc phiên hết hạn, giải thích bước tiếp theo. Không để trang đứng ở trạng thái loading mà không có thông tin hoặc khả năng quay lại phù hợp.

Nếu có chuyển động trang trí, hỗ trợ lựa chọn giảm chuyển động theo khả năng nền tảng. Thông tin tiến trình vẫn cần có cách hiểu khi animation không chạy.

## 11. MFA, thời hạn và bước xác thực bổ sung

Mỗi bước xác thực cần label, hướng dẫn và thông báo riêng theo ngữ cảnh.

Với OTP dạng số, một control văn bản có input mode phù hợp có thể tránh vấn đề của input số như spinner hoặc mất số 0 đầu. Chỉ dùng định dạng số khi phương thức thực tế yêu cầu; không áp dụng cho mọi loại mã khôi phục.

Nếu dùng khả năng autofill mã một lần của nền tảng, giữ đúng thuộc tính và kiểm tra trên thiết bị được hỗ trợ. Không chặn paste vì cho rằng gõ tay làm MFA an toàn hơn.

Với WebAuthn hoặc passkey, giữ những thành phần và luồng trình duyệt mà parent cần. Không thay prompt bảo mật native bằng một hộp thoại trang trí khiến người dùng hiểu sai bước đang thực hiện.

Nếu mã hoặc phiên có thời hạn:

- Nói rõ khi đã hết hạn và cách bắt đầu lại.
- Không dùng màu hoặc đồng hồ chạy làm tín hiệu duy nhất.
- Không đọc lại số giây qua live region liên tục gây nhiễu.
- Chỉ cung cấp khả năng kéo dài hoặc phương án khác khi policy và giao thức cho phép.

Không hứa một hành động giao diện có thể kéo dài hiệu lực OTP hoặc phiên phía server khi hệ thống không hỗ trợ điều đó.

## 12. Ngôn ngữ, kích thước và độ tương phản

Một theme cần khai báo ngôn ngữ trang đúng với locale hiệu lực và giữ cấu trúc văn bản để công cụ hỗ trợ đọc phù hợp.

Với tiếng Việt, kiểm tra dấu, xuống dòng, độ dài nhãn và thông báo. Không cố định chiều cao chỉ vừa câu tiếng Anh rồi cắt phần mô tả dài hơn.

Các điều kiện cần xem xét:

| Ngữ cảnh | Điều cần giữ |
| --- | --- |
| Phóng to trình duyệt | Nội dung không chồng lấn hoặc mất control |
| Màn hình nhỏ | Form và lỗi vẫn đọc, thao tác được |
| Tăng kích thước chữ | Không cắt nhãn hoặc nút |
| Chế độ tương phản hoặc theme tối được hỗ trợ | Text, border và focus vẫn nhận biết |
| Locale có hướng viết khác nếu hỗ trợ | Thứ tự và bố cục còn đúng |
| Nội dung dài | Không ẩn hướng dẫn quan trọng bằng dấu cắt thiếu cơ chế xem |

Màu lỗi cần kết hợp văn bản hoặc biểu tượng có ý nghĩa; không chỉ đổi viền thành đỏ. Kiểm tra độ tương phản bằng công cụ phù hợp với tiêu chí mà sản phẩm áp dụng, trên màu nền và trạng thái thực tế.

Vùng tương tác cần đủ dễ chọn và có khoảng cách phù hợp, đặc biệt trên thiết bị cảm ứng. Không thu nhỏ nút đổi ngôn ngữ hoặc khôi phục tài khoản tới mức người dùng không thể thao tác ổn định.

## 13. Lựa chọn IdP, liên kết và tài nguyên hình ảnh

Một nút đăng nhập qua IdP cần tên dễ hiểu, chẳng hạn “Đăng nhập bằng tài khoản Acme”, thay vì chỉ có một logo không được đặt tên.

Nếu icon chỉ trang trí và đã có text tương đương, xử lý nó để không tạo nội dung đọc lặp. Nếu hình truyền đạt thông tin chưa có ở text, cung cấp cách thay thế phù hợp.

Liên kết trợ giúp, điều khoản hoặc khôi phục cần tên mô tả đích hoặc hành động. Không dùng nhiều liên kết cùng tên “Bấm vào đây” mà không có ngữ cảnh.

Nếu mở cửa sổ hoặc tab mới, thể hiện hành vi đó theo thiết kế để người dùng không mất định hướng. URL phải là đích được kiểm soát và không bị chèn từ dữ liệu không tin cậy.

Dropdown ngôn ngữ hoặc lựa chọn IdP phải dùng được bằng bàn phím. Một menu chỉ mở khi hover sẽ loại trừ nhiều cách tương tác.

## 14. Áp dụng thay đổi trong Keycloak bằng phần ghi đè nhỏ

Ưu tiên giữ semantic markup và cơ chế thông báo của parent khi chúng đáp ứng yêu cầu. Chỉ thay CSS, message hoặc fragment thật sự cần thiết.

Khi sửa template:

1. Dùng đúng nguồn của phiên bản triển khai.
2. Giữ hợp đồng form và dữ liệu giao dịch.
3. Kiểm tra label, ID và liên kết mô tả không bị trùng hoặc mất.
4. Giữ escaping và cơ chế xử lý nội dung an toàn của template.
5. Kiểm tra các màn hình dùng chung fragment đó.
6. Ghi nhận phần thay đổi để đối chiếu khi nâng cấp.

Không thêm ARIA để che một cấu trúc HTML sai mà chưa xem có thể dùng phần tử native đúng hay không. Không ghi đè role của một control thành một vai trò khác chỉ để công cụ tự động ngừng báo lỗi.

Một nâng cấp parent có thể cải thiện trợ năng ở template hoặc script. File đã sao chép toàn bộ sẽ không tự nhận những cải thiện đó; cần so sánh và kiểm thử lại.

## 15. Kiểm thử kết hợp công cụ và thao tác thật

Công cụ tự động có thể phát hiện một số lỗi như thiếu label, cấu trúc không hợp lệ hoặc vấn đề màu sắc. Nó không chứng minh toàn bộ luồng đăng nhập có thể hoàn thành bằng bàn phím hay trình đọc màn hình.

Một kịch bản thủ công cơ bản:

```text
Mở trang không dùng chuột
Đi qua mọi control bằng Tab và Shift+Tab
Gửi form thiếu dữ liệu
Tìm và hiểu thông báo lỗi
Sửa dữ liệu và gửi lại
Hoàn thành MFA hoặc bước tiếp theo
Kiểm tra focus và thông báo khi thành công hoặc hết phiên
```

Lặp lại với trình đọc màn hình phù hợp nền tảng và các locale hỗ trợ. Kiểm tra cả ca đăng nhập bị từ chối, lỗi upstream IdP và khôi phục tài khoản.

Ma trận tiêu biểu:

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Chỉ dùng bàn phím | Hoàn thành những luồng được hỗ trợ, không mắc kẹt |
| Focus qua mọi control | Vị trí rõ và không bị che |
| Trình đọc màn hình vào field | Nghe được tên, hướng dẫn và lỗi đúng ngữ cảnh |
| Credential không hợp lệ | Thông báo rõ nhưng không dò tài khoản trái chính sách |
| Nhiều lỗi input | Có cách xác định và tới field cần sửa |
| Loading rồi lỗi mạng | Trạng thái được thông báo, không chờ vô hạn |
| OTP hết hạn | Hiểu cách tiếp tục mà không cần nhìn đồng hồ |
| Password manager hoặc paste | Không bị cản vô lý |
| Phóng to, màn hình nhỏ hoặc text dài | Nội dung và nút không mất khả năng sử dụng |
| Đổi locale hoặc IdP | Không mất focus, nhãn hoặc ngữ cảnh |
| Nâng cấp parent | Các kiểm tra liên quan được thực hiện lại |

Lưu bằng chứng không chứa mật khẩu, OTP, token hoặc dữ liệu người dùng thật không cần thiết. Khi ghi lỗi, mô tả bước, thiết bị hoặc công cụ hỗ trợ, kết quả thực tế và hành vi mong muốn để nhóm có thể tái hiện.

Một giao diện xác thực có khả năng truy cập giúp người dùng hiểu và hoàn thành đúng bước mà hệ thống yêu cầu. Cấu trúc ngữ nghĩa, focus ổn định và thông báo lỗi đúng ngữ cảnh cần được giữ xuyên suốt các phương thức xác thực, chứ không chỉ ở trang đăng nhập đầu tiên.