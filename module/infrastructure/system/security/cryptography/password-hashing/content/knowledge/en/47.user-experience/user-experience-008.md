# Accessibility của form

Form xác thực là nơi người dùng phải nhập, kiểm tra và gửi những thông tin có mức độ nhạy cảm cao. Nếu nhãn không được gắn với trường nhập, lỗi chỉ được biểu thị bằng màu sắc, focus không di chuyển đúng chỗ hoặc password manager không hoạt động, người dùng có thể không hoàn tất được đăng nhập hay đổi mật khẩu. Những khó khăn này ảnh hưởng đặc biệt đến người dùng bàn phím, trình đọc màn hình, phóng đại giao diện, thiết bị cảm ứng và người có hạn chế về vận động hoặc nhận thức.

Accessibility của form password hashing cần được xem xét xuyên suốt trải nghiệm tạo tài khoản, đăng nhập, đổi mật khẩu và khôi phục. Giao diện phải giúp người dùng nhập bí mật chính xác và sửa lỗi, trong khi server vẫn áp dụng chính sách xác minh và bảo vệ dữ liệu. Mật khẩu được băm ở server bằng KDF phù hợp; khả năng tiếp cận không làm thay đổi yêu cầu đó.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Thiết kế form đăng nhập và đặt mật khẩu có nhãn, cấu trúc và thứ tự focus rõ ràng.
- Hỗ trợ bàn phím, trình đọc màn hình, phóng to giao diện và password manager.
- Hiển thị lỗi theo cách người dùng có thể nhận biết, hiểu và sửa được.
- Làm nút hiện/ẩn mật khẩu và chỉ báo độ mạnh có thể sử dụng bằng nhiều phương thức.
- Hỗ trợ mật khẩu dài, Unicode, paste và autofill mà không làm thay đổi dữ liệu ngoài ý muốn.
- Phân biệt lỗi nhập liệu với lỗi xác minh KDF và thông báo an toàn khi có sự cố.
- Kiểm thử accessibility trên các luồng đăng ký, đăng nhập, đổi và reset mật khẩu.

## Vì sao accessibility quan trọng với xác thực mật khẩu?

Một form khó sử dụng có thể khiến người dùng:

- Nhập sai vì không biết trường nào đang được focus.
- Không nhận ra lỗi vì thông báo chỉ đổi màu hoặc xuất hiện ở vị trí không được đọc.
- Không thể bật nút hiện mật khẩu bằng bàn phím hoặc không biết nút đang ở trạng thái nào.
- Không thể dùng password manager vì trang chặn paste hoặc đặt thuộc tính autocomplete sai.
- Mất nội dung đã nhập khi một trường khác có lỗi.
- Không hoàn thành được CAPTCHA hoặc bước xác minh bổ sung không có phương án thay thế.
- Bị đăng xuất do timeout mà không nhận được thông báo hoặc mất dữ liệu biểu mẫu.

Với xác thực, hậu quả còn có thể ảnh hưởng đến bảo mật. Khi form gây khó khăn, người dùng có xu hướng chọn mật khẩu dễ gõ, ngắn hoặc tái sử dụng. Họ cũng có thể tìm cách lưu mật khẩu ở nơi không an toàn. Một giao diện dễ tiếp cận giúp người dùng dùng mật khẩu dài, độc nhất và password manager.

Accessibility không chỉ là việc thêm thuộc tính ARIA. Cần có cấu trúc HTML ngữ nghĩa, nhãn rõ, thao tác bàn phím, thông báo lỗi có thể được công nghệ hỗ trợ nhận biết và hành vi nhất quán trên các thiết bị.

## Cấu trúc form và nhãn trường nhập

### Dùng label gắn trực tiếp với input

Mỗi trường nhập cần có nhãn nhìn thấy được và được liên kết bằng thuộc tính for/id hoặc cơ chế tương đương của framework. Placeholder chỉ là gợi ý ngắn; không thay thế label vì placeholder có thể biến mất khi người dùng nhập và thường có độ tương phản thấp.

Ví dụ form đăng nhập:

~~~html
<form action="/login" method="post">
  <div>
    <label for="login-email">Email hoặc tên đăng nhập</label>
    <input
      id="login-email"
      name="identifier"
      type="text"
      autocomplete="username"
      required
    >
  </div>

  <div>
    <label for="login-password">Mật khẩu</label>
    <input
      id="login-password"
      name="password"
      type="password"
      autocomplete="current-password"
      required
    >
  </div>

  <button type="submit">Đăng nhập</button>
</form>
~~~

Nếu dùng email làm định danh, có thể dùng type="email" khi phù hợp với quy tắc định danh. Nếu hệ thống hỗ trợ cả email và username, type="text" có thể phù hợp hơn. Không áp đặt validation phía client khiến một định danh hợp lệ theo server bị từ chối.

Label nên mô tả rõ mục đích của trường. Các nhãn như “Thông tin”, “Giá trị” hoặc chỉ có biểu tượng không cung cấp đủ ngữ cảnh. Với biểu tượng có chức năng, cần có tên truy cập được bằng công nghệ hỗ trợ.

### Nhóm các trường có liên quan

Dùng fieldset và legend để nhóm các trường thuộc cùng một câu hỏi hoặc bước xác thực, chẳng hạn chọn phương thức MFA hoặc nhập mã khôi phục. Nhóm phải có tên dễ hiểu và thứ tự đọc hợp lý.

~~~html
<fieldset>
  <legend>Chọn cách xác minh danh tính</legend>

  <label>
    <input type="radio" name="method" value="authenticator">
    Ứng dụng xác thực
  </label>

  <label>
    <input type="radio" name="method" value="recovery">
    Mã khôi phục
  </label>
</fieldset>
~~~

Không nhóm mọi trường trong một fieldset lớn nếu điều đó khiến trình đọc màn hình phải nghe một legend lặp lại quá nhiều. Chỉ nhóm khi có quan hệ ngữ nghĩa thực sự.

### Chỉ dẫn và yêu cầu của trường

Nếu người dùng cần biết định dạng hoặc quy tắc trước khi nhập, đặt hướng dẫn cạnh label hoặc trường và liên kết với input qua aria-describedby. Không để hướng dẫn quan trọng chỉ xuất hiện khi hover.

~~~html
<label for="new-password">Mật khẩu mới</label>
<p id="password-help">
  Dùng mật khẩu dài và độc nhất. Bạn có thể dán mật khẩu từ password manager.
</p>
<input
  id="new-password"
  name="new_password"
  type="password"
  autocomplete="new-password"
  aria-describedby="password-help"
  required
>
~~~

Nếu có nhiều hướng dẫn, nên tách nội dung thành các đoạn ngắn. Người dùng cần nghe được label, trạng thái bắt buộc và hướng dẫn mà không phải đoán ý nghĩa của placeholder.

## Thứ tự bàn phím và focus

### Mọi chức năng phải dùng được bằng bàn phím

Người dùng phải có thể di chuyển qua trường nhập, nút, liên kết và điều khiển bằng Tab, Shift+Tab, Enter và Space theo hành vi chuẩn của trình duyệt. Không tạo điều khiển chỉ hoạt động khi rê chuột. Không dùng tabindex dương để ép thứ tự focus vì điều này thường làm thứ tự tương tác khó dự đoán.

Thứ tự đọc nên đưa tiêu đề và hướng dẫn đến trước các trường. Thứ tự focus bàn phím đi qua các điều khiển có thể tương tác theo trình tự hợp lý:

1. Trường định danh.
2. Trường mật khẩu.
3. Nút hiện/ẩn mật khẩu nếu có.
4. Liên kết khôi phục mật khẩu.
5. Nút gửi form.
6. Liên kết hỗ trợ hoặc phương thức thay thế.

Tiêu đề và hướng dẫn vẫn cần có trong thứ tự đọc của tài liệu, nhưng không cần thêm vào thứ tự Tab nếu chúng không phải điều khiển tương tác. Thứ tự thực tế có thể khác theo thiết kế, nhưng không được làm người dùng phải nhảy qua các phần không liên quan hoặc bỏ sót chức năng.

### Focus phải nhìn thấy rõ

Không xóa outline mặc định nếu chưa cung cấp trạng thái focus thay thế có độ tương phản đủ. Viền focus phải dễ nhận biết trên cả nền sáng và tối. Focus không bị che bởi sticky header, popup, bàn phím ảo hoặc vùng cuộn.

~~~css
input:focus-visible,
button:focus-visible,
a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}
~~~

Đây là ví dụ minh họa; màu thực tế phải được kiểm tra với nền và theme của sản phẩm. Không dựa vào việc chỉ đổi màu nền rất nhẹ để biểu thị focus.

### Di chuyển focus sau khi gửi form có lỗi

Nếu form có nhiều lỗi, có thể hiển thị phần tóm tắt lỗi ở đầu form và đưa focus tới vùng tóm tắt sau khi server trả về lỗi. Tóm tắt cần có tiêu đề rõ, danh sách liên kết đến trường tương ứng và thông báo rằng form chưa được gửi thành công.

Với một lỗi duy nhất ở trường đang được focus, có thể giữ focus tại trường và công bố lỗi bằng aria-describedby hoặc live region. Không di chuyển focus liên tục mỗi khi người dùng gõ hoặc mỗi lần validation chạy.

Ví dụ:

~~~html
<div id="form-errors" tabindex="-1" aria-labelledby="error-title">
  <h2 id="error-title">Không thể gửi biểu mẫu</h2>
  <ul>
    <li><a href="#new-password">Mật khẩu mới chưa đáp ứng yêu cầu.</a></li>
  </ul>
</div>
~~~

Sau khi render phần tóm tắt, ứng dụng có thể đưa focus đến vùng đó bằng cơ chế focus của framework. Chỉ thực hiện sau một hành động gửi form có lỗi; không tự ý giành focus khi người dùng đang đọc hoặc nhập.

## Thiết kế thông báo lỗi có thể tiếp cận

### Kết hợp văn bản, vị trí và trạng thái

Không chỉ dùng màu đỏ hoặc biểu tượng để đánh dấu trường sai. Cần có thông báo bằng chữ, được đặt gần trường và được liên kết với input.

~~~html
<label for="new-password">Mật khẩu mới</label>
<p id="new-password-help">
  Dùng mật khẩu dài và độc nhất.
</p>
<input
  id="new-password"
  name="new_password"
  type="password"
  aria-invalid="true"
  aria-describedby="new-password-help new-password-error"
  autocomplete="new-password"
  required
>
<p id="new-password-error">
  Mật khẩu chưa đạt độ dài tối thiểu. Hãy dùng một cụm từ dài hơn.
</p>
~~~

Chỉ đặt aria-invalid="true" khi trường thực sự có lỗi. Khi người dùng sửa dữ liệu và lỗi đã được giải quyết, cập nhật trạng thái và nội dung liên kết tương ứng.

Thông báo cần nói rõ vấn đề và cách sửa. “Không hợp lệ” không đủ hữu ích. “Mật khẩu mới chưa đạt độ dài tối thiểu. Hãy dùng một cụm từ dài hơn.” giúp người dùng hiểu hành động tiếp theo.

### Công bố lỗi động

Khi lỗi xuất hiện sau khi gửi form mà không tải lại trang, trình đọc màn hình cần được thông báo. Có thể dùng role="alert" cho thông báo lỗi khẩn cấp xuất hiện sau hành động của người dùng hoặc aria-live="polite" cho nội dung cập nhật ít khẩn cấp hơn.

~~~html
<p id="login-error" role="alert">
  Thông tin đăng nhập chưa chính xác. Hãy kiểm tra và thử lại.
</p>
~~~

Không đặt role="alert" trên mọi ký tự thay đổi trong lúc người dùng gõ mật khẩu. Nếu strength meter thông báo quá thường xuyên, trình đọc màn hình có thể bị ngắt lời liên tục. Chỉ công bố thay đổi quan trọng, có chủ đích và có thể hiểu được.

Không dùng một vùng live region rỗng để phát đi hàng loạt thông báo giống nhau. Hãy kiểm tra thực tế với các trình đọc màn hình phổ biến vì cách công bố có thể khác nhau theo trình duyệt và công nghệ hỗ trợ.

### Không rò rỉ trạng thái tài khoản qua thông báo

Accessibility không yêu cầu hiển thị chi tiết tài khoản tồn tại hay không. Khi đăng nhập thất bại, tài khoản không tồn tại và mật khẩu không khớp nên có phản hồi công khai tương đương.

Ví dụ:

> Thông tin đăng nhập chưa chính xác. Hãy kiểm tra email và mật khẩu rồi thử lại.

Cần giữ tính nhất quán ở nội dung, status code, cấu trúc response, redirect và các hành vi có thể quan sát khác. Thông báo dễ hiểu vẫn có thể bảo vệ thông tin tài khoản.

Khi reset mật khẩu, dùng nội dung như:

> Nếu địa chỉ email này có tài khoản, chúng tôi sẽ gửi hướng dẫn đặt lại mật khẩu.

Không hiển thị hoặc đọc to trạng thái nội bộ như tài khoản đã tồn tại, bị khóa, chưa xác minh hay có profile hash nào. Hỗ trợ người dùng qua quy trình đã xác minh danh tính.

## Nút hiện/ẩn mật khẩu

Nút hiện mật khẩu có thể giúp người dùng kiểm tra lỗi gõ, đặc biệt trên thiết bị cảm ứng hoặc khi nhập chuỗi dài. Nút này cần có tên truy cập rõ, thao tác được bằng bàn phím và không gửi form khi được kích hoạt.

~~~html
<label for="login-password">Mật khẩu</label>
<div class="password-field">
  <input
    id="login-password"
    name="password"
    type="password"
    autocomplete="current-password"
  >
  <button
    type="button"
    aria-controls="login-password"
  >
    Hiện mật khẩu
  </button>
</div>
~~~

Khi người dùng kích hoạt, ứng dụng chuyển input type từ password sang text và cập nhật trạng thái/nội dung nút nhất quán. Có hai cách phổ biến:

- Dùng nút toggle với aria-pressed và tên cố định như “Hiện mật khẩu”, trạng thái pressed biểu thị đang hiện.
- Dùng tên hành động thay đổi như “Hiện mật khẩu” và “Ẩn mật khẩu”, đồng thời không dùng aria-pressed nếu không triển khai mô hình toggle button.

Chọn một mô hình và kiểm thử với screen reader. Không vừa đổi tên nút vừa dùng aria-pressed theo cách gây thông tin lặp hoặc mâu thuẫn.

Giữ focus trên nút sau khi chuyển trạng thái để người dùng có thể tiếp tục thao tác. Không làm mất nội dung input khi đổi type. Nếu nút có icon mắt, cần có accessible name; icon trang trí nên được ẩn khỏi cây accessibility.

Trên thiết bị dùng chung, có thể tự ẩn mật khẩu khi người dùng rời khỏi trường hoặc sau một khoảng thời gian hợp lý, nhưng cần tránh làm người dùng bất ngờ khi đang đọc hoặc kiểm tra. Nếu tự động ẩn, không xóa nội dung và không chuyển focus bất ngờ.

## Hỗ trợ password manager, paste và autofill

Password manager giúp người dùng tạo và sử dụng mật khẩu dài, độc nhất. Form nên cho phép paste và autofill. Không chặn thao tác dán bằng JavaScript và không đặt autocomplete="off" cho trường mật khẩu chỉ để buộc người dùng nhớ hoặc tự gõ.

Dùng autocomplete token phù hợp:

| Luồng | Trường | autocomplete |
|---|---|---|
| Đăng nhập | Tên người dùng/email | username |
| Đăng nhập | Mật khẩu hiện tại | current-password |
| Đăng ký | Tên người dùng/email | username |
| Đăng ký | Mật khẩu mới | new-password |
| Đổi mật khẩu | Mật khẩu hiện tại | current-password |
| Đổi mật khẩu | Mật khẩu mới | new-password |
| Reset mật khẩu | Mật khẩu mới | new-password |
| Xác minh OTP | Mã dùng một lần | one-time-code |

Nếu form có hai trường mật khẩu mới và xác nhận mật khẩu, cả hai có thể dùng new-password. Tuy nhiên, chỉ thêm trường xác nhận khi thực sự cần thiết; password manager và nút hiện mật khẩu thường giúp giảm lỗi nhập mà không bắt người dùng gõ hai lần.

Không đặt thuộc tính name hoặc id khó nhận biết như field1/password2 nếu có thể dùng tên mô tả. Cấu trúc và autocomplete rõ ràng giúp trình duyệt cũng như password manager nhận diện đúng trường.

Không biến password manager thành một phần bắt buộc của quy trình. Người dùng vẫn cần có thể nhập thủ công bằng bàn phím hoặc phương thức hỗ trợ khác.

## Chính sách mật khẩu và khả năng tiếp cận

### Giải thích chính sách bằng ngôn ngữ dễ hiểu

Khi người dùng tạo hoặc đổi mật khẩu, giao diện nên nêu yêu cầu cần thiết trước khi họ gửi form. Ví dụ:

- Dùng mật khẩu dài và độc nhất cho tài khoản.
- Có thể dùng cụm từ gồm nhiều từ.
- Password manager được hỗ trợ.
- Không dùng lại mật khẩu của tài khoản khác.
- Nếu mật khẩu bị từ chối vì đã xuất hiện trong danh sách mật khẩu phổ biến hoặc bị lộ, hãy chọn mật khẩu khác.

Tránh các thông báo mơ hồ như “Mật khẩu yếu”. Nếu hệ thống từ chối, giải thích lý do ở mức người dùng có thể hành động mà không tiết lộ dữ liệu nội bộ.

Không ép buộc quy tắc thành phần như phải có một chữ hoa, một chữ số và một ký tự đặc biệt nếu không có yêu cầu phù hợp. Những quy tắc này thường tạo ra mật khẩu có mẫu dễ đoán và gây thêm gánh nặng ghi nhớ.

### Không chỉ dùng màu cho strength meter

Nếu có chỉ báo độ mạnh, phải cung cấp nhãn văn bản, ví dụ “Yếu”, “Trung bình”, “Tốt” hoặc mô tả cụ thể điều người dùng có thể cải thiện. Không dùng màu đỏ/vàng/xanh đơn độc.

Một strength meter không phải bằng chứng bảo mật và không thể thay thế việc kiểm tra mật khẩu phổ biến/bị lộ. Thuật toán đánh giá cần tránh đưa ra độ chính xác giả tạo hoặc khuyến khích người dùng thêm ký tự theo mẫu dễ đoán.

Không công bố mọi thay đổi của meter qua live region ở mỗi phím gõ. Có thể cập nhật phần hiển thị trực quan liên tục, nhưng chỉ công bố trạng thái ở các mốc hợp lý hoặc sau khi người dùng rời trường. Nếu có hướng dẫn cải thiện, dùng câu ngắn và rõ.

### Độ dài, Unicode và ký tự đặc biệt

Mật khẩu có thể chứa dấu tiếng Việt, ký tự ngoài ASCII, emoji và khoảng trắng. Giao diện không nên chặn ký tự hợp lệ hoặc tự động trim, xóa hay thay thế ký tự mà không thông báo.

Độ dài có thể được đo theo ký tự Unicode hoặc byte tùy thiết kế, nhưng phải có quy tắc rõ ràng và nhất quán ở đăng ký, đăng nhập, đổi và reset. Nếu có giới hạn tối đa do thư viện hoặc hệ thống, thông báo trước và không cắt ngắn âm thầm.

Một số triển khai bcrypt có giới hạn đầu vào 72 byte. Với mật khẩu Unicode, số byte có thể lớn hơn số ký tự. Nếu hệ thống đang dùng bcrypt, cần có chính sách tương thích và migration rõ ràng; không để giao diện hứa chấp nhận chuỗi dài hơn giới hạn xử lý thực tế.

Nếu ứng dụng chuẩn hóa Unicode, phải dùng cùng quy tắc khi tạo hash và xác minh. Không thay đổi normalization giữa các phiên bản mà không có kế hoạch tương thích. Không tự ý chuẩn hóa ở frontend theo một cách khác với server.

### Hỗ trợ người dùng có hạn chế vận động hoặc nhận thức

- Nút, liên kết và vùng bấm đủ lớn để thao tác cảm ứng.
- Không yêu cầu kéo thả hoặc thao tác chính xác theo thời gian.
- Không bắt buộc nhập lại thông tin đã có sẵn nếu không cần thiết.
- Hướng dẫn chia thành bước ngắn và dùng ngôn ngữ trực tiếp.
- Không tự động chuyển trang khi người dùng chưa kịp đọc thông báo.
- Cho phép thời gian đủ để hoàn thành xác minh; nếu session hết hạn, thông báo rõ và hướng dẫn bắt đầu lại.
- Nếu cần CAPTCHA hoặc challenge, cung cấp phương án thay thế dễ tiếp cận và không phụ thuộc duy nhất vào khả năng nhìn hoặc nghe.

## Thiết kế cho từng luồng xác thực

### Đăng nhập

Form đăng nhập nên có label cho identifier và mật khẩu, autocomplete username/current-password, nút submit có tên rõ và liên kết khôi phục mật khẩu. Không bắt buộc người dùng nhập email theo một kiểu chữ hoa/thường nếu server xử lý khác.

Khi xác thực thất bại, hiển thị lỗi chung. Khi bị rate limit, giải thích rằng người dùng cần chờ rồi thử lại; nếu có Retry-After thực tế, giao diện có thể trình bày thời gian chờ. Không hiển thị bộ đếm lần thử còn lại nếu chính sách bảo mật không cho phép.

Nếu KDF timeout, worker bận hoặc hệ thống không đọc được verifier, hiển thị lỗi dịch vụ tạm thời. Không nói mật khẩu sai khi chưa hoàn tất xác minh. Request ID có thể giúp đội hỗ trợ tra cứu mà không yêu cầu người dùng gửi mật khẩu.

### Đăng ký

Hiển thị rõ yêu cầu mật khẩu mới, cho phép password manager và paste, và đặt lỗi cạnh trường tương ứng. Nếu identifier đã được sử dụng và sản phẩm cần tránh account enumeration, phản hồi công khai phải nhất quán với trường hợp đủ điều kiện đăng ký.

Khi có xác minh email, hướng dẫn người dùng kiểm tra hộp thư và thư rác, nhưng không hiển thị trạng thái nội bộ của tài khoản cho người chưa được xác thực.

### Đổi mật khẩu

Yêu cầu mật khẩu hiện tại nếu chính sách cần xác minh lại danh tính. Dùng autocomplete current-password và new-password. Nêu rõ trường nào là mật khẩu hiện tại và trường nào là mật khẩu mới.

Sau khi thành công, thông báo phải mô tả kết quả thật: mật khẩu đã cập nhật, các phiên khác có bị revoke hay không và người dùng có cần đăng nhập lại trên thiết bị khác hay không. Không nói rằng các phiên đã bị đăng xuất nếu hệ thống chỉ thay hash mà không thu hồi session.

### Reset mật khẩu

Phản hồi yêu cầu reset cần chung cho địa chỉ có hoặc không có tài khoản. Liên kết reset phải có thời hạn và dùng một lần. Form reset dùng autocomplete new-password, label và thông báo lỗi truy cập được.

Nếu token không hợp lệ hoặc hết hạn, thông báo hướng dẫn yêu cầu liên kết mới. Không đưa token vào URL analytics, log hoặc nội dung thông báo. Sau reset, thông tin về session bị thu hồi phải chính xác với hành vi hệ thống.

### MFA và mã khôi phục

Mã OTP nên có label rõ, hỗ trợ paste và autocomplete="one-time-code" khi phù hợp. Không buộc người dùng nhập từng chữ số vào nhiều ô riêng biệt nếu điều đó cản trở autofill, paste hoặc screen reader. Nếu thiết kế nhiều ô, cần đảm bảo chúng hoạt động như một trường logic thống nhất.

Không chỉ dựa vào đồng hồ đếm ngược để thông báo mã sắp hết hạn. Cung cấp thông tin bằng chữ và cho phép yêu cầu mã mới theo giới hạn. Phương thức khôi phục phải có hướng dẫn rõ, nhưng không tiết lộ phương thức chưa đăng ký của tài khoản chưa xác minh.

## Trạng thái gửi form và phản hồi không làm người dùng mất dữ liệu

Khi form đang gửi, nút có thể hiển thị “Đang xử lý…” và ngăn gửi lặp. Nhưng trạng thái này cần được công bố bằng văn bản hoặc live region và không làm mất focus không cần thiết.

Nếu request thất bại vì lỗi mạng hoặc dịch vụ tạm thời, giữ lại các trường không nhạy cảm như email khi phù hợp. Với mật khẩu, cân nhắc xóa giá trị theo chính sách bảo mật và thời gian giữ trong bộ nhớ; không tự động ghi hoặc khôi phục mật khẩu từ local storage, session storage hay URL.

Không để nút submit bị disabled vô thời hạn nếu request không hoàn tất. Có timeout và trạng thái retry rõ ràng. Tránh gửi lặp thao tác reset hoặc đổi mật khẩu mà không có idempotency/kiểm soát phù hợp.

Nếu session hết hạn khi người dùng đang nhập form, thông báo phải nói rõ cần đăng nhập lại. Không chuyển hướng im lặng làm mất nội dung. Khi có thể, giữ lại dữ liệu không nhạy cảm và cho phép người dùng tiếp tục an toàn sau khi xác thực lại.

## Tương phản, phóng to và bố cục thích ứng

Thông báo lỗi, label, văn bản trợ giúp và viền focus cần đủ tương phản với nền. Không dùng placeholder màu nhạt đến mức khó đọc. Cần kiểm tra ở theme sáng/tối và trạng thái hover, focus, disabled, invalid.

Form nên hoạt động khi phóng to trang tới 200% và ở viewport hẹp mà không yêu cầu cuộn ngang cho nội dung thông thường. Trên mobile, bàn phím ảo không che trường đang nhập hoặc nút submit. Các thông báo lỗi dài cần tự xuống dòng, không bị cắt hoặc che bởi modal.

Không dùng chỉ báo lỗi có kích thước quá nhỏ. Khoảng cách giữa trường và thông báo cần đủ để người dùng hiểu lỗi thuộc về trường nào. Khi có nhiều trường, giữ thứ tự thị giác và thứ tự DOM nhất quán.

Nếu dùng modal đăng nhập, focus phải được giữ trong modal khi nó mở, có tên truy cập được, đóng được bằng bàn phím theo thiết kế và trả focus về điều khiển đã mở modal khi đóng. Không mở modal tự động khi trang tải nếu người dùng chưa yêu cầu.

## Không biến challenge bảo mật thành rào cản không thể vượt qua

CAPTCHA hình ảnh hoặc âm thanh có thể không tiếp cận được với một số người dùng. Nếu hệ thống cần challenge bổ sung do rủi ro đăng nhập, cung cấp lựa chọn khác như xác minh qua thiết bị đã đăng ký, passkey, MFA hoặc quy trình hỗ trợ đã xác minh.

Không dùng câu đố chỉ dựa vào màu sắc, kéo thả, nhận diện âm thanh hoặc giới hạn thời gian quá ngắn làm con đường duy nhất. Challenge cần có hướng dẫn, thông báo lỗi và phương án thử lại có kiểm soát.

Rate limit cũng cần tránh khóa cứng tài khoản dựa trên một nguồn đơn lẻ. Người dùng hợp lệ có thể bị người khác cố tình làm cạn số lần thử. Thông báo nên đưa ra cách tiếp tục an toàn mà không tiết lộ ngưỡng chống tấn công chi tiết.

## Kiểm thử accessibility cho form password

Không nên chỉ dựa vào một công cụ quét tự động. Cần kết hợp kiểm tra mã, kiểm thử bàn phím, trình đọc màn hình, phóng to và thử nghiệm với người dùng khi có điều kiện.

### Ma trận kiểm thử

| Kịch bản | Cách kiểm tra | Kỳ vọng |
|---|---|---|
| Nhãn trường | Dùng trình đọc màn hình đọc từng input | Đọc đúng label, loại trường và trạng thái bắt buộc |
| Hướng dẫn mật khẩu | Focus trường mật khẩu mới | Đọc được hướng dẫn liên kết qua aria-describedby |
| Lỗi validation | Gửi form với dữ liệu không hợp lệ | Lỗi được công bố, gắn đúng trường và có cách sửa |
| Điều hướng bàn phím | Chỉ dùng Tab, Shift+Tab, Enter, Space | Mọi chức năng có thể truy cập và thứ tự hợp lý |
| Focus sau lỗi | Gửi form có nhiều lỗi | Focus đến vùng tóm tắt hoặc trường lỗi theo thiết kế |
| Nút hiện/ẩn | Kích hoạt bằng bàn phím và screen reader | Tên/trạng thái đúng, focus không mất, giá trị không bị xóa |
| Password manager | Autofill username và mật khẩu | Điền đúng trường theo autocomplete |
| Paste | Dán mật khẩu dài | Không bị chặn hoặc biến đổi ngoài ý muốn |
| Unicode | Nhập dấu tiếng Việt, emoji và khoảng trắng | Server tạo và xác minh theo cùng quy tắc |
| Zoom/reflow | Phóng to 200% và kiểm tra viewport hẹp | Không mất nội dung hoặc chức năng |
| Tương phản | Kiểm tra label, lỗi, focus và disabled | Nội dung và trạng thái đủ phân biệt |
| Screen reader live region | Gửi form và nhận lỗi động | Thông báo được đọc một lần, đúng thời điểm |
| Timeout/session expiry | Để phiên hết hạn khi form đang mở | Người dùng nhận thông báo và bước tiếp theo rõ |
| Rate limit | Gửi quá nhiều lần trong môi trường test | Thông báo chờ dễ hiểu, không lộ trạng thái tài khoản |
| KDF internal error | Mô phỏng timeout hoặc verifier lỗi | Không nhầm với mật khẩu sai và không bỏ qua xác minh |

### Kiểm thử thủ công bằng bàn phím

Một quy trình đơn giản:

1. Tải trang và không dùng chuột.
2. Nhấn Tab để di chuyển qua từng điều khiển.
3. Kiểm tra focus indicator ở mọi trường, nút và liên kết.
4. Dùng Shift+Tab để quay lại.
5. Nhập dữ liệu và gửi bằng Enter hoặc Space tùy điều khiển.
6. Gây lỗi validation và kiểm tra focus, thông báo, liên kết tới trường.
7. Bật/tắt hiện mật khẩu bằng bàn phím.
8. Kiểm tra có thể dùng password manager hoặc paste nếu môi trường hỗ trợ.
9. Mở/đóng modal hoặc challenge và xác nhận focus được quản lý đúng.

### Kiểm thử với trình đọc màn hình

Kiểm tra tối thiểu trên các tổ hợp trình duyệt và công nghệ hỗ trợ phù hợp với nền tảng mục tiêu. Ví dụ, NVDA với Firefox/Chrome trên Windows, VoiceOver với Safari trên macOS/iOS và TalkBack với Chrome trên Android.

Cần nghe thử:

- Tên form và heading.
- Label, hướng dẫn và trạng thái bắt buộc.
- Lỗi sau khi submit.
- Trạng thái nút hiện/ẩn mật khẩu.
- Thông báo rate limit hoặc lỗi dịch vụ.
- Trạng thái gửi và kết quả thành công.
- Liên kết tới trường bị lỗi và vị trí focus sau khi kích hoạt.

Kết quả có thể khác nhau giữa các phiên bản. Ghi lại hệ điều hành, trình duyệt, phiên bản screen reader và bước tái hiện để nhóm phát triển sửa đúng nguyên nhân.

## Ví dụ: form đổi mật khẩu có lỗi truy cập được

Ví dụ sau thể hiện một trường mật khẩu mới có label, hướng dẫn, lỗi, autocomplete và nút hiện/ẩn. Phần JavaScript chỉ minh họa cách thay đổi trạng thái hiển thị; validation bảo mật vẫn phải được thực hiện ở server.

~~~html
<form id="change-password" action="/password/change" method="post">
  <div>
    <label for="current-password">Mật khẩu hiện tại</label>
    <input
      id="current-password"
      name="current_password"
      type="password"
      autocomplete="current-password"
      required
    >
  </div>

  <div>
    <label for="new-password">Mật khẩu mới</label>
    <p id="new-password-help">
      Dùng mật khẩu dài và độc nhất. Bạn có thể dán từ password manager.
    </p>
    <input
      id="new-password"
      name="new_password"
      type="password"
      autocomplete="new-password"
      aria-describedby="new-password-help new-password-error"
      required
    >
    <p id="new-password-error" hidden></p>
    <button
      type="button"
      id="toggle-new-password"
      aria-controls="new-password"
    >
      Hiện mật khẩu
    </button>
  </div>

  <button type="submit">Cập nhật mật khẩu</button>
  <p id="form-status" aria-live="polite"></p>
</form>
~~~

Ví dụ JavaScript:

~~~javascript
const passwordInput = document.getElementById("new-password");
const toggleButton = document.getElementById("toggle-new-password");

toggleButton.addEventListener("click", () => {
  const willShow = passwordInput.type === "password";

  passwordInput.type = willShow ? "text" : "password";
  toggleButton.textContent = willShow ? "Ẩn mật khẩu" : "Hiện mật khẩu";
});
~~~

Ví dụ trên dùng tên hành động thay đổi: “Hiện mật khẩu” và “Ẩn mật khẩu”, vì vậy không cần aria-pressed. Nếu chọn mô hình toggle button, có thể giữ tên cố định và cập nhật aria-pressed thay cho việc đổi tên. Không kết hợp hai mô hình một cách mâu thuẫn.

Khi server trả lỗi validation, client có thể đặt nội dung vào new-password-error, bỏ thuộc tính hidden và đặt aria-invalid="true". Nếu lỗi đã được sửa, xóa aria-invalid và nội dung lỗi. Không đưa giá trị mật khẩu vào form-status, log hoặc analytics.

## Những lỗi accessibility thường gặp

| Lỗi | Ảnh hưởng | Cách sửa |
|---|---|---|
| Dùng placeholder thay label | Người dùng khó biết trường khi nhập hoặc khi đọc bằng screen reader | Dùng label liên kết trực tiếp |
| Chặn paste | Cản password manager và người dùng vận động hạn chế | Cho phép paste và autofill |
| autocomplete="off" cho mật khẩu | Làm password manager khó nhận diện trường | Dùng current-password hoặc new-password |
| Lỗi chỉ đổi màu viền | Người mù màu hoặc screen reader không nhận ra | Thêm thông báo văn bản và aria-describedby |
| Nút hiện mật khẩu chỉ có icon | Không có tên truy cập rõ | Thêm accessible name và trạng thái |
| Nút hiện mật khẩu mặc định submit | Nhấn nút có thể gửi form ngoài ý muốn | Đặt type="button" |
| Dùng tabindex dương | Thứ tự focus khó dự đoán | Giữ thứ tự DOM tự nhiên |
| Xóa outline focus | Người dùng bàn phím mất dấu vị trí | Thiết kế focus indicator rõ |
| Lỗi động không được công bố | Người dùng screen reader không biết submit thất bại | Dùng error summary/live region có chủ đích |
| Tự động xóa mật khẩu khi có lỗi bất kỳ | Người dùng phải nhập lại và có thể chọn bí mật yếu hơn | Chỉ xử lý trường nhạy cảm theo chính sách, giữ trường không nhạy cảm phù hợp |
| CAPTCHA không có phương án thay thế | Người dùng không thể hoàn tất xác thực | Cung cấp phương thức xác minh thay thế |
| Chỉ kiểm tra accessibility bằng scanner | Bỏ sót lỗi focus, thông báo và hành vi thực tế | Kết hợp tự động, bàn phím, screen reader và thử nghiệm người dùng |

## Checklist trước khi phát hành

- [ ] Mỗi trường có label nhìn thấy được và liên kết chính xác với input.
- [ ] Hướng dẫn và lỗi được liên kết bằng cơ chế accessibility phù hợp.
- [ ] Có thể hoàn tất mọi luồng chỉ bằng bàn phím.
- [ ] Focus indicator rõ và không bị che.
- [ ] Focus sau lỗi được quản lý có chủ đích.
- [ ] Lỗi được thông báo bằng văn bản, không chỉ bằng màu hoặc icon.
- [ ] Nút hiện/ẩn mật khẩu có tên, trạng thái và hành vi bàn phím đúng.
- [ ] Password manager, paste và autocomplete được hỗ trợ.
- [ ] Mật khẩu dài, Unicode và khoảng trắng được xử lý nhất quán.
- [ ] Thông báo đăng nhập không tiết lộ tài khoản tồn tại hay không.
- [ ] Lỗi KDF được phân biệt với mật khẩu không khớp.
- [ ] Không log hoặc hiển thị password, hash, salt, pepper hay token.
- [ ] Giao diện hoạt động khi phóng to và trên viewport hẹp.
- [ ] Thông báo tương thích với screen reader và bản địa hóa.
- [ ] CAPTCHA/challenge có phương án thay thế dễ tiếp cận.
- [ ] Đã kiểm thử đăng ký, đăng nhập, đổi và reset mật khẩu trên thiết bị mục tiêu.

## Tự kiểm tra

**1. Vì sao placeholder không thay thế được label?**

Placeholder thường biến mất khi nhập, có thể có độ tương phản thấp và không cung cấp nhãn ổn định cho người dùng. Label cần được gắn trực tiếp với trường để người dùng và công nghệ hỗ trợ nhận biết mục đích của input.

**2. Nên dùng autocomplete nào cho mật khẩu đăng nhập và mật khẩu mới?**

Dùng current-password cho mật khẩu đang có và new-password cho mật khẩu được tạo hoặc thay đổi. Với trường định danh, dùng username; với mã OTP, có thể dùng one-time-code.

**3. Khi hiển thị lỗi, vì sao không nên chỉ đổi viền input sang màu đỏ?**

Màu sắc không đủ để truyền đạt lỗi cho mọi người dùng. Cần có nội dung bằng chữ, liên kết với trường và được công bố cho trình đọc màn hình.

**4. Nút hiện mật khẩu cần có những đặc điểm gì?**

Có tên truy cập rõ, thao tác được bằng bàn phím, dùng type="button", cập nhật trạng thái nhất quán và giữ focus. Khi đổi type, nội dung input phải được giữ nguyên.

**5. Vì sao cần cho phép paste và password manager?**

Chúng giúp người dùng sử dụng mật khẩu dài và độc nhất, giảm lỗi gõ và hỗ trợ người có hạn chế vận động. Chặn paste làm tăng gánh nặng mà không cải thiện bảo mật password hashing.

**6. Nếu KDF timeout, thông báo nào phù hợp?**

Thông báo dịch vụ tạm thời không khả dụng hoặc đang bận, kèm hướng dẫn thử lại. Timeout không chứng minh mật khẩu sai và không được dẫn đến việc bỏ qua xác minh.

**7. Có nên đưa thông báo tài khoản không tồn tại cho người dùng screen reader để rõ ràng hơn không?**

Không. Cần bảo vệ thông tin tài khoản cho mọi người dùng. Dùng phản hồi chung cho tài khoản không tồn tại và mật khẩu sai, đồng thời cung cấp bước tiếp theo hữu ích như liên kết khôi phục.


