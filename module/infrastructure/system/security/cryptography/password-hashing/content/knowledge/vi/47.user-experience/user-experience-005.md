# Show và hide password

Chức năng show/hide password cho phép người dùng chuyển đổi giữa hai cách hiển thị nội dung trong ô mật khẩu: che ký tự theo mặc định hoặc hiện ký tự khi người dùng chủ động yêu cầu. Đây là một chi tiết giao diện nhỏ nhưng ảnh hưởng trực tiếp đến khả năng nhập đúng mật khẩu, đặc biệt trên điện thoại, với mật khẩu dài do password manager tạo ra hoặc khi người dùng cần kiểm tra lỗi gõ.

Trạng thái mặc định nên che mật khẩu. Nút hiện/ẩn phải dễ tìm, có thể sử dụng bằng bàn phím và công nghệ hỗ trợ, đồng thời không làm mất nội dung người dùng đã nhập. Khi người dùng chọn hiện, giao diện cần thể hiện rõ trạng thái đang hiển thị và cung cấp thao tác ẩn lại ngay lập tức.

Trong hệ thống password hashing, cần hiểu đúng giới hạn của chức năng này: show/hide chỉ thay đổi cách trình duyệt trình bày giá trị trong trường nhập. Nó không mã hóa mật khẩu, không thay đổi password hash, không tăng chi phí dò đoán ngoại tuyến và không thay thế TLS, kiểm soát phiên hay thuật toán băm mật khẩu ở máy chủ. Mật khẩu vẫn tồn tại dưới dạng văn bản trong bộ nhớ của trình duyệt để có thể gửi đến máy chủ khi người dùng đăng nhập hoặc đăng ký.

Sau bài học, người học có thể:

- Giải thích mục đích và giới hạn bảo mật của show/hide password.
- Thiết kế nút hiện/ẩn dễ hiểu, nhất quán và có thể sử dụng bằng bàn phím.
- Bảo đảm trường mật khẩu hoạt động tốt với screen reader, password manager và autofill.
- Tránh các hành vi giao diện làm mất dữ liệu, lộ mật khẩu ngoài ý muốn hoặc gây nhầm lẫn.
- Kiểm thử chức năng trên desktop, thiết bị cảm ứng và các trình duyệt phổ biến.

## 1. Show/hide password giải quyết vấn đề gì?

Trường mật khẩu thường che ký tự để người đứng gần không dễ đọc được nội dung người dùng nhập. Cách che này hữu ích khi đăng nhập ở nơi công cộng hoặc khi màn hình có thể được người khác nhìn thấy. Tuy nhiên, ký tự bị che cũng khiến người dùng khó phát hiện lỗi nhập liệu.

Các tình huống thường gặp:

- Người dùng nhập mật khẩu dài, có chữ hoa, chữ thường, số và ký tự đặc biệt nên khó xác định ký tự nào đã bị gõ sai.
- Người dùng dùng bàn phím trên điện thoại, nơi bố cục phím và chế độ nhập có thể làm tăng lỗi.
- Password manager điền mật khẩu dài hoặc ngẫu nhiên; người dùng muốn xác nhận đã điền đúng trường.
- Người dùng có nhiều tài khoản hoặc đang nhập mật khẩu vào một biểu mẫu hỗ trợ, thiết bị hoặc môi trường mới.
- Người dùng cần kiểm tra lỗi trước khi gửi biểu mẫu hoặc thử lại sau khi đăng nhập thất bại.

Show/hide giúp người dùng tự kiểm tra nội dung mà không cần xóa và nhập lại. Nó có thể giảm lỗi nhập mật khẩu, giảm thao tác lặp và hỗ trợ người có khó khăn khi nhập liệu. Tuy vậy, việc hiện mật khẩu làm tăng khả năng người khác nhìn thấy nội dung trên màn hình. Vì vậy, người dùng phải là người chủ động quyết định khi nào hiện và khi nào che.

## 2. Phân biệt che ký tự với bảo vệ mật khẩu

Khi trường nhập dùng kiểu password, trình duyệt thay ký tự hiển thị bằng dấu chấm hoặc ký hiệu tương tự. Giá trị thực vẫn nằm trong trường nhập và có thể được ứng dụng đọc để gửi đi. Khi đổi kiểu trường sang text, trình duyệt hiển thị giá trị đó.

| Cơ chế | Bảo vệ hoặc tác dụng | Không giải quyết |
| --- | --- | --- |
| Che bằng trường password | Giảm khả năng người đứng cạnh đọc trực tiếp nội dung trên màn hình | Không mã hóa giá trị trong bộ nhớ, DOM hay khi gửi mạng |
| Nút show/hide | Cho phép người dùng kiểm tra nội dung và che lại theo ý muốn | Không thay đổi chất lượng mật khẩu hoặc password hash |
| HTTPS/TLS | Bảo vệ dữ liệu truyền giữa trình duyệt và máy chủ khỏi bị đọc/sửa trên đường truyền trong điều kiện cấu hình đúng | Không bảo vệ khỏi thiết bị đầu cuối bị xâm nhập hoặc máy chủ xử lý sai |
| Password hashing chuyên dụng | Lưu một giá trị một chiều có chi phí xác minh cao, giúp giảm tốc độ dò đoán ngoại tuyến khi database bị lộ | Không ngăn việc người dùng nhập mật khẩu vào trang giả mạo hoặc mã độc lấy mật khẩu |
| Quản lý phiên và token | Kiểm soát thời hạn, phạm vi và khả năng thu hồi phiên đã xác thực | Không thay thế xác minh mật khẩu hoặc bảo vệ password hash |

Ví dụ, người dùng bấm nút hiện mật khẩu trong biểu mẫu đăng nhập. Ứng dụng chỉ đổi cách hiển thị của trường nhập ở phía trình duyệt. Khi người dùng gửi biểu mẫu, máy chủ vẫn nhận mật khẩu qua kết nối được bảo vệ, xác minh bằng password hashing và tạo phiên nếu thông tin hợp lệ. Việc bấm nút hiện mật khẩu không khiến máy chủ tính một hash khác và cũng không gửi thêm yêu cầu xác thực.

Do đó, không mô tả show/hide là một lớp mã hóa. Hãy gọi đúng chức năng là “hiện mật khẩu” và “ẩn mật khẩu”, giúp người dùng hiểu đây là điều khiển hiển thị.

## 3. Quy tắc thiết kế trải nghiệm

### Che mật khẩu theo mặc định

Khi trang tải lần đầu, trường mật khẩu phải ở trạng thái che. Không tự động hiện mật khẩu khi người dùng nhập, khi password manager autofill hoặc khi trang nhận dữ liệu từ một nguồn khác. Người dùng cần thực hiện một thao tác rõ ràng để hiện nội dung.

### Nút hiện/ẩn phải dễ nhận ra

Đặt nút bên trong hoặc sát cạnh trường mật khẩu, thường ở phía cuối ô nhập. Biểu tượng con mắt và con mắt bị gạch là cách thể hiện phổ biến. Nếu sản phẩm dùng biểu tượng khác, cần kiểm tra người dùng có hiểu được chức năng hay không; không dựa vào biểu tượng khó đoán.

Nút cần có vùng chạm đủ lớn, không bị che bởi bàn phím ảo hoặc phần tử khác. Trên thiết bị cảm ứng, tránh đặt nút quá sát cạnh màn hình hoặc sát nút xóa nội dung khiến người dùng dễ bấm nhầm.

### Thể hiện trạng thái hiện tại

Sau khi bấm, giao diện cần thay đổi biểu tượng hoặc nhãn để người dùng biết trạng thái hiện tại và hành động tiếp theo. Ví dụ:

| Trạng thái trường | Nhãn hành động | Biểu tượng gợi ý |
| --- | --- | --- |
| Mật khẩu đang được che | Hiện mật khẩu | Con mắt |
| Mật khẩu đang hiển thị | Ẩn mật khẩu | Con mắt bị gạch |

Không dùng cùng một biểu tượng cố định nếu nó khiến người dùng không biết thao tác tiếp theo là hiện hay ẩn. Nếu nút chỉ có biểu tượng, cần có accessible name phù hợp và tên này phải cập nhật theo hành động.

### Không làm mất nội dung đã nhập

Khi chuyển đổi, giữ nguyên giá trị trong trường. Không xóa mật khẩu, không tự thêm khoảng trắng, không đổi chữ hoa/thường và không tự chuẩn hóa ký tự. Không gửi biểu mẫu hoặc gọi API chỉ vì người dùng bấm nút show/hide.

Giữ vị trí trường và bố cục ổn định để người dùng không mất điểm tập trung. Tránh thay đổi chiều rộng ô nhập, làm dịch chuyển nút hoặc đẩy các thành phần khác khi đổi trạng thái.

### Không tự động hiện hoặc ẩn ngoài dự đoán

Không hiện mật khẩu chỉ vì người dùng rê chuột qua biểu tượng. Cách tương tác dựa trên hover không phù hợp với màn hình cảm ứng và có thể khiến mật khẩu hiện ngoài ý muốn. Dùng thao tác click/tap hoặc kích hoạt bằng bàn phím.

Không tự ẩn ngay khi trường mất focus. Khi người dùng bấm nút hiện/ẩn, focus thường chuyển từ trường nhập sang chính nút đó; nếu xử lý sự kiện blur để che ngay, người dùng sẽ không thể xem mật khẩu. Hãy để nút điều khiển trạng thái rõ ràng.

Với thiết bị dùng chung hoặc ứng dụng có dữ liệu nhạy cảm cao, có thể cân nhắc che lại khi người dùng rời trang, kết thúc phiên hoặc sau một khoảng không hoạt động đã được thiết kế rõ ràng. Nếu có tự động che theo thời gian, phải tránh làm gián đoạn việc kiểm tra mật khẩu, cho phép người dùng hiện lại dễ dàng và kiểm thử với công nghệ hỗ trợ. Không áp dụng bộ đếm ngắn bất ngờ chỉ để tạo cảm giác an toàn.

## 4. Hành vi trên biểu mẫu đăng nhập và đặt mật khẩu

Nút show/hide có thể xuất hiện ở nhiều loại biểu mẫu, nhưng ngữ cảnh khác nhau cần cách triển khai phù hợp.

| Biểu mẫu | Gợi ý trải nghiệm |
| --- | --- |
| Đăng nhập | Dùng nhãn “Mật khẩu”, mặc định che, bật show/hide và hỗ trợ password manager điền mật khẩu hiện tại |
| Đăng ký | Dùng show/hide để người dùng kiểm tra mật khẩu mới; giải thích yêu cầu mật khẩu gần trường nhập |
| Đổi mật khẩu | Có thể có trường mật khẩu hiện tại và mật khẩu mới; mỗi trường có điều khiển riêng để tránh nhầm lẫn |
| Đặt lại mật khẩu | Dùng show/hide cho mật khẩu mới và xác nhận nếu có; không tự hiện token đặt lại hoặc dữ liệu khác |
| Xác nhận mật khẩu | Giữ nhãn rõ ràng; nếu có nút riêng, người dùng có thể kiểm tra từng giá trị mà không làm thay đổi trường còn lại |

Nếu biểu mẫu có nhiều trường mật khẩu, không dùng một nút duy nhất với hành vi khó đoán như lúc thì hiện tất cả, lúc thì chỉ hiện một trường. Mỗi nút nên điều khiển đúng trường được liên kết. Nếu sản phẩm chọn một nút “Hiện tất cả mật khẩu” cho một nhóm xác nhận, nhãn phải nói rõ phạm vi và trạng thái phải nhất quán.

Đối với trường mật khẩu mới và xác nhận mật khẩu, có thể cho phép hiện từng trường độc lập để người dùng so sánh. Nếu hiển thị cả hai cùng lúc, cân nhắc rủi ro người đứng cạnh nhìn thấy nhiều giá trị nhạy cảm hơn và cung cấp cách che lại nhanh.

Thông báo lỗi cần nói rõ vấn đề ở trường nào nhưng không phản chiếu lại giá trị mật khẩu. Ví dụ, “Mật khẩu xác nhận chưa khớp” hữu ích hơn việc hiển thị nội dung người dùng đã nhập. Khi người dùng sửa lỗi khác trong biểu mẫu, cân nhắc giữ giá trị ở trạng thái che để tránh bắt nhập lại không cần thiết; không gửi mật khẩu trở lại từ máy chủ hoặc lưu nó vào nơi lưu trữ lâu dài của trình duyệt do ứng dụng kiểm soát.

## 5. Trợ năng và điều khiển bằng bàn phím

Show/hide phải dùng được mà không cần chuột. Nút phải là một phần tử button thực sự, có thể nhận focus bằng phím Tab và kích hoạt bằng Enter hoặc Space. Không dùng một thẻ trang trí hoặc phần tử chỉ có sự kiện click mà thiếu ngữ nghĩa nút.

Các yêu cầu quan trọng:

- Trường mật khẩu có nhãn được liên kết rõ ràng; placeholder không thay thế nhãn.
- Nút hiện/ẩn có tên truy cập (accessible name) như “Hiện mật khẩu” hoặc “Ẩn mật khẩu”.
- Biểu tượng trang trí được ẩn khỏi cây trợ năng để screen reader không đọc tên hình ảnh khó hiểu.
- Focus indicator phải nhìn thấy được khi điều hướng bằng bàn phím.
- Kích thước vùng tương tác phù hợp với người dùng có khả năng vận động hạn chế.
- Trạng thái và hành động không chỉ được biểu thị bằng màu sắc.
- Thứ tự Tab hợp lý: trường mật khẩu, nút hiện/ẩn và các điều khiển tiếp theo.

Có hai cách phổ biến để thông báo trạng thái nút:

1. **Tên nút thay đổi theo hành động.** Khi đang che, tên là “Hiện mật khẩu”; sau khi hiện, tên đổi thành “Ẩn mật khẩu”. Đây là cách dễ hiểu khi nút diễn tả hành động tiếp theo.
2. **Tên nút cố định và trạng thái toggle được công bố.** Ví dụ tên luôn là “Hiện mật khẩu”, còn thuộc tính pressed thông báo đang bật hay tắt. Cách này cần được triển khai nhất quán và kiểm thử với screen reader.

Không nên vừa đổi tên nút vừa công bố trạng thái theo cách gây lặp hoặc mâu thuẫn. Chọn một mô hình, kiểm thử trên các screen reader và trình duyệt mục tiêu, sau đó giữ nhất quán trên toàn sản phẩm.

### Ví dụ HTML và JavaScript

Ví dụ dưới đây dùng tên nút thay đổi theo hành động. Biểu tượng chỉ mang tính minh họa; trong giao diện thực tế cần dùng bộ icon nhất quán của sản phẩm.

~~~html
<label for="password">Mật khẩu</label>
<div class="password-field">
  <input
    id="password"
    name="password"
    type="password"
    autocomplete="current-password"
    autocapitalize="none"
    spellcheck="false"
    required
  >
  <button
    id="toggle-password"
    type="button"
    aria-controls="password"
    aria-label="Hiện mật khẩu"
  >
    <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24">
      <!-- Icon con mắt do design system cung cấp -->
    </svg>
  </button>
</div>
~~~

~~~javascript
const passwordInput = document.getElementById("password");
const toggleButton = document.getElementById("toggle-password");

toggleButton.addEventListener("click", () => {
  const shouldShow = passwordInput.type === "password";

  passwordInput.type = shouldShow ? "text" : "password";
  toggleButton.setAttribute(
    "aria-label",
    shouldShow ? "Ẩn mật khẩu" : "Hiện mật khẩu"
  );
});
~~~

Điểm cần lưu ý trong ví dụ:

- Nút có type là button để không vô tình gửi biểu mẫu.
- aria-controls liên kết nút với trường mà nó điều khiển.
- Tên truy cập thay đổi để mô tả hành động kế tiếp.
- Không dùng aria-pressed vì ví dụ đang dùng mô hình tên hành động thay đổi.
- JavaScript chỉ thay đổi thuộc tính hiển thị của trường; không đọc, ghi log, lưu trữ hoặc gửi mật khẩu.

Trong ứng dụng thực tế, cần xử lý trường hợp phần tử không tồn tại, biểu mẫu được render động, có nhiều trường mật khẩu và framework quản lý trạng thái. Không dùng cùng một ID cho nhiều trường; mỗi nút phải trỏ đến đúng input của nó.

## 6. Password manager, autofill và nhập liệu

Show/hide cần hoạt động cùng password manager của trình duyệt và ứng dụng quản lý mật khẩu. Người dùng có thể tạo mật khẩu dài, ngẫu nhiên và không ghi nhớ bằng tay. Nếu giao diện cản trở autofill hoặc paste, họ có thể phải tự nhập mật khẩu phức tạp và dễ mắc lỗi hơn.

Với biểu mẫu đăng nhập, dùng autocomplete phù hợp như current-password. Với đăng ký, đổi hoặc đặt lại mật khẩu mới, dùng new-password cho trường tạo mật khẩu và trường xác nhận nếu có. Đặt tên trường ổn định, có label rõ ràng và dùng cấu trúc form tiêu chuẩn để trình duyệt nhận diện đúng.

Không đặt autocomplete=off chỉ nhằm ngăn password manager. Không chặn paste, không chặn trình quản lý mật khẩu điền tự động và không yêu cầu người dùng gõ lại mật khẩu chỉ để xác nhận một lần nữa nếu không có lý do rõ ràng. Các hành vi này thường làm giảm khả năng sử dụng và thúc đẩy người dùng chọn mật khẩu dễ nhớ hơn.

Khi người dùng bấm show/hide sau autofill, giá trị đã điền phải còn nguyên. Nút không nên làm mất liên kết giữa label và input, thay thế input bằng một phần tử khác hoặc tạo một trường text mới rồi sao chép giá trị mà không cần thiết. Những thay đổi DOM như vậy có thể gây lỗi với password manager, autofill, kiểm tra biểu mẫu và công nghệ hỗ trợ.

Không tự động xóa khoảng trắng ở đầu/cuối, đổi chữ hoa/thường hoặc thay thế ký tự Unicode trong mật khẩu. Một số mật khẩu hợp lệ có thể chứa khoảng trắng hoặc ký tự ngoài ASCII. Việc show/hide chỉ thay đổi cách hiển thị; dữ liệu nhập phải được giữ nguyên theo quy tắc xác minh của hệ thống.

## 7. Rủi ro khi hiện mật khẩu và cách giảm thiểu

Khi mật khẩu được hiện, người đứng cạnh có thể nhìn thấy, camera có thể ghi lại màn hình và nội dung có thể xuất hiện trong ảnh chụp hoặc buổi chia sẻ màn hình. Đây là rủi ro trực tiếp của thao tác hiển thị.

Các biện pháp thiết kế:

- Để trạng thái mặc định là che và chỉ hiện sau thao tác chủ động.
- Dùng biểu tượng và nhãn dễ nhận ra để người dùng có thể che lại ngay.
- Không tự hiện khi focus, hover, autofill hoặc khi trang tải.
- Không hiện mật khẩu trong thông báo lỗi, tooltip, analytics, crash report hoặc log.
- Không gửi giá trị mật khẩu đến hệ thống phân tích chỉ để đo số lần người dùng bấm show/hide.
- Không lưu mật khẩu vào local storage, session storage, cookie hoặc cache do ứng dụng tự quản lý.
- Tránh ghi nội dung trường vào URL, query string, lịch sử điều hướng hoặc telemetry.
- Với màn hình dùng chung, cân nhắc hướng dẫn người dùng che lại trước khi rời thiết bị.

Nút hiện mật khẩu không phải cơ chế chống mã độc. Script độc hại có thể đọc giá trị trường khi nó đang được nhập, và extension có quyền phù hợp có thể quan sát nội dung. Nếu thiết bị bị kiểm soát, việc che ký tự trên màn hình không bảo vệ được mật khẩu khỏi phần mềm độc hại.

### Có nên tự ẩn khi rời trường nhập?

Không nên mặc định tự ẩn khi blur. Khi người dùng chuyển focus từ input sang nút show/hide, sự kiện blur của input có thể xảy ra trước khi nút được kích hoạt. Nếu logic blur che mật khẩu, thao tác hiện sẽ thất bại hoặc tạo cảm giác nút không hoạt động.

Nếu sản phẩm có yêu cầu bảo mật bổ sung cho môi trường dùng chung, có thể tự che khi trang bị ẩn, khi phiên kết thúc hoặc sau một khoảng không hoạt động có thể dự đoán. Cần thông báo rõ hành vi, tránh che trong lúc người dùng đang đọc hoặc kiểm tra và cho phép hiện lại dễ dàng. Mọi chính sách tự động phải được kiểm thử trên thiết bị cảm ứng, bàn phím và screen reader.

## 8. Những lỗi triển khai thường gặp

| Lỗi | Tác động | Cách xử lý |
| --- | --- | --- |
| Dùng icon không có accessible name | Screen reader không biết nút làm gì | Cung cấp nhãn truy cập thay đổi đúng trạng thái |
| Nút mặc định là submit | Bấm hiện mật khẩu vô tình gửi biểu mẫu | Đặt type="button" |
| Chỉ hỗ trợ hover | Không dùng được trên màn hình cảm ứng và bàn phím | Dùng click/tap và kích hoạt bàn phím |
| Che ngay khi input blur | Người dùng không thể chuyển focus sang nút để hiện | Không gắn hành vi tự che vào blur của input |
| Thay input bằng một trường khác | Có thể mất giá trị, focus, autofill hoặc liên kết password manager | Chỉ đổi type của input hiện tại |
| Mỗi lần toggle xóa giá trị | Người dùng phải nhập lại và dễ mắc lỗi | Giữ nguyên giá trị |
| Nút không thể nhận focus | Người dùng bàn phím không thể dùng tính năng | Dùng button chuẩn và giữ focus indicator |
| Chỉ đổi biểu tượng, không đổi nhãn truy cập | Screen reader không biết trạng thái/hành động | Cập nhật accessible name hoặc dùng toggle state nhất quán |
| Ghi lại mật khẩu để phân tích | Tạo thêm nơi rò rỉ credential | Chỉ ghi sự kiện không chứa giá trị, nếu thật sự cần đo lường |
| Chặn paste hoặc autofill | Làm password manager khó hoạt động và tăng lỗi nhập | Hỗ trợ form và autocomplete chuẩn |
| Dùng CSS để che text input thay cho type=password | Có thể tạo cảm giác che nhưng ngữ nghĩa và hành vi trình duyệt không phù hợp | Dùng input type=password khi ở trạng thái che |

Một lỗi tinh vi là gắn sự kiện blur để ẩn mật khẩu. Trên nhiều giao diện, người dùng bấm nút hiện thì input mất focus trước khi click được xử lý. Trình tự sự kiện có thể làm trường chuyển về password ngay lập tức. Hãy kiểm thử thao tác thực tế bằng chuột, chạm và bàn phím, thay vì chỉ kiểm tra hàm đổi thuộc tính riêng lẻ.

## 9. Kiểm thử show/hide trên nhiều thiết bị

Kiểm thử không chỉ xác nhận ký tự có hiện hay không. Cần đánh giá giá trị, focus, trợ năng, password manager, bố cục và rủi ro lộ nội dung.

### Ca kiểm thử chức năng

1. Mở biểu mẫu mới và xác nhận mật khẩu được che theo mặc định.
2. Nhập mật khẩu có chữ hoa, chữ thường, số, ký tự đặc biệt và khoảng trắng; xác nhận giá trị không bị thay đổi.
3. Bấm hiện; xác nhận đúng nội dung được hiển thị và nhãn/biểu tượng cập nhật.
4. Bấm ẩn; xác nhận nội dung được che lại và giá trị vẫn còn nguyên.
5. Chuyển đổi nhiều lần; xác nhận không thêm ký tự, không xóa nội dung và không gửi form.
6. Dùng bàn phím Tab để đến nút; kích hoạt bằng Enter và Space.
7. Dùng screen reader để kiểm tra tên nút và thứ tự đọc.
8. Dùng password manager/autofill để điền; sau đó hiện và ẩn; xác nhận dữ liệu không mất.
9. Kiểm tra biểu mẫu có nhiều trường mật khẩu; xác nhận mỗi nút điều khiển đúng trường.
10. Gửi biểu mẫu; xác nhận máy chủ nhận giá trị đúng qua luồng HTTPS và chức năng xác minh mật khẩu vẫn hoạt động.

### Ca kiểm thử giao diện và thiết bị

| Môi trường | Điều cần kiểm tra |
| --- | --- |
| Desktop với chuột | Nút dễ tìm, click chính xác, không làm thay đổi kích thước trường |
| Desktop chỉ dùng bàn phím | Thứ tự Tab, focus indicator, Enter/Space và không mất focus bất ngờ |
| Điện thoại cảm ứng | Vùng chạm đủ lớn, không bị bàn phím che, không kích hoạt nhầm nút xóa |
| Màn hình nhỏ và zoom | Nhãn, trường và nút không chồng lấn hoặc bị cắt |
| Screen reader | Tên trường, tên nút và trạng thái được đọc rõ, không đọc icon trang trí |
| Password manager | Autofill, lưu thông tin đăng nhập và điền mật khẩu mới vẫn hoạt động |
| Trình duyệt khác nhau | Toggle không làm mất giá trị, caret hoặc khả năng gửi form |

Nên kiểm tra cả các trạng thái lỗi: mật khẩu sai, biểu mẫu có lỗi ở trường khác, mạng chậm, trang nhận autofill muộn và người dùng bấm show/hide trong khi đang nhập. Với trình duyệt có hành vi khác nhau khi đổi type của input, xác minh giá trị và vị trí con trỏ được giữ theo yêu cầu; không giả định mọi nền tảng xử lý giống nhau.

## 10. Chỉ số UX và cách thu thập dữ liệu an toàn

Nếu cần đánh giá tính hữu ích của chức năng, có thể theo dõi các chỉ số tổng hợp:

- Tỷ lệ người dùng bấm show/hide trong biểu mẫu.
- Tỷ lệ lỗi nhập hoặc lỗi xác nhận mật khẩu trước và sau khi cải tiến giao diện.
- Tỷ lệ hoàn thành đăng nhập hoặc đặt mật khẩu.
- Số phản hồi hỗ trợ liên quan đến nhập sai hoặc khó kiểm tra mật khẩu.
- Tỷ lệ lỗi trợ năng được phát hiện trong kiểm thử.
- Tỷ lệ hoàn thành kiểm thử password manager và autofill trên các trình duyệt mục tiêu.

Chỉ thu thập sự kiện giao diện ở mức cần thiết, chẳng hạn số lần bấm nút hoặc loại biểu mẫu. Không thu thập giá trị mật khẩu, hash, token, nội dung clipboard hoặc ảnh chụp màn hình trường nhập. Không gắn mật khẩu vào session replay hoặc công cụ ghi lại thao tác người dùng. Nếu dùng analytics, xác minh trường mật khẩu và khu vực nhạy cảm đã được loại trừ khỏi capture.

Không diễn giải tỷ lệ bấm show cao là dấu hiệu người dùng yếu hoặc hệ thống không an toàn. Nó có thể phản ánh mật khẩu dài, bàn phím di động, autofill hoặc nhu cầu kiểm tra nội dung. Kết hợp số liệu với thử nghiệm khả dụng và phản hồi người dùng để hiểu nguyên nhân.

## 11. Ví dụ tình huống

Một ứng dụng quản lý tài khoản nhận phản hồi rằng người dùng thường nhập sai mật khẩu trên điện thoại. Biểu mẫu hiện có trường password nhưng không có nút hiện/ẩn. Người dùng phải xóa và nhập lại nhiều lần, đặc biệt khi dùng mật khẩu dài do password manager tạo ra. Đội sản phẩm đề xuất thêm biểu tượng con mắt.

Trước khi phát hành, nhóm cần quyết định:

1. Nút nằm ở đâu và trạng thái nào là mặc định?
2. Nhãn truy cập sẽ được đọc như thế nào khi mật khẩu đang hiện hoặc đang che?
3. Thao tác có giữ nguyên giá trị, autofill và khả năng gửi form không?
4. Điều gì xảy ra khi người dùng chuyển focus, dùng screen reader hoặc mở bàn phím ảo?
5. Sự kiện analytics nào cần thiết và dữ liệu nào tuyệt đối không được thu thập?

Một phương án phù hợp là giữ input type=password theo mặc định, thêm button type=button cạnh trường, liên kết bằng aria-controls và cập nhật nhãn hành động. Không dùng sự kiện blur để tự che, không chặn paste và không thay input bằng một phần tử khác. Kiểm thử trên điện thoại, desktop, screen reader và password manager trước khi phát hành. Analytics chỉ ghi nhận sự kiện nút được bấm mà không ghi giá trị trường.

Sau khi phát hành, nhóm so sánh tỷ lệ lỗi nhập, tỷ lệ hoàn thành biểu mẫu và phản hồi hỗ trợ. Nếu tỷ lệ lỗi giảm nhưng người dùng screen reader gặp khó khăn vì nhãn không cập nhật, cần sửa trợ năng trước khi coi thay đổi là hoàn tất. Thành công của tính năng phải bao gồm cả khả năng sử dụng và việc không tạo thêm nơi lưu hoặc truyền mật khẩu ngoài dự kiến.

## 12. Checklist trước khi phát hành

- [ ] Trường mật khẩu được che theo mặc định.
- [ ] Nút hiện/ẩn có vị trí dễ tìm và vùng chạm phù hợp.
- [ ] Nhãn hành động và biểu tượng phản ánh đúng trạng thái.
- [ ] Nút dùng ngữ nghĩa button và không gửi form khi được bấm.
- [ ] Người dùng bàn phím có thể focus và kích hoạt nút.
- [ ] Screen reader đọc được tên trường và tên nút rõ ràng.
- [ ] Thao tác toggle giữ nguyên giá trị và không gọi API xác thực.
- [ ] Không tự hiện mật khẩu khi hover, focus hoặc autofill.
- [ ] Không tự che ngay khi input blur.
- [ ] Password manager, autofill và paste hoạt động.
- [ ] Nhiều trường mật khẩu điều khiển độc lập, đúng trường.
- [ ] Không ghi password, hash, token hoặc clipboard vào log và analytics.
- [ ] Giao diện đã được kiểm thử trên desktop, mobile và trình duyệt mục tiêu.
- [ ] Nội dung trợ giúp không mô tả show/hide như một cơ chế mã hóa.

Show/hide password là một điều khiển hiển thị giúp người dùng nhập và kiểm tra mật khẩu thuận tiện hơn. Khi được thiết kế đúng, nó giữ trạng thái mặc định an toàn, cho phép người dùng chủ động hiện hoặc che, hỗ trợ công nghệ trợ năng và password manager, đồng thời không làm thay đổi giá trị được gửi đến hệ thống xác thực. Việc bảo vệ mật khẩu thực sự vẫn phụ thuộc vào toàn bộ luồng: kết nối an toàn, xử lý bí mật đúng cách, password hashing chuyên dụng và quản lý phiên phù hợp.
