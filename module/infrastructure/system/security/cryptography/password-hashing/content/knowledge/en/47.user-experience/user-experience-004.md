# Paste mật khẩu

Người dùng nên có thể dán mật khẩu vào trường đăng nhập, đăng ký và đổi mật khẩu. Nhiều người dùng trình quản lý mật khẩu để tạo và lưu chuỗi dài, ngẫu nhiên, riêng biệt cho từng dịch vụ. Chặn thao tác paste khiến việc sử dụng các mật khẩu mạnh trở nên khó khăn, làm tăng khả năng người dùng chọn mật khẩu ngắn, dễ nhớ hoặc tái sử dụng mật khẩu.

Cho phép dán mật khẩu là một quyết định thiết kế hỗ trợ bảo mật. Thao tác paste tự nó không làm mật khẩu yếu đi. Rủi ro phụ thuộc vào nơi mật khẩu được sao chép, thiết bị và clipboard có được bảo vệ hay không, ứng dụng có đọc hoặc ghi lại nội dung clipboard trái phép hay không, và hệ thống xử lý mật khẩu sau khi nhận như thế nào. Giao diện nên tương thích với password manager, giữ nguyên giá trị người dùng nhập và không thu thập nội dung mật khẩu ngoài mục đích xác thực.

## 1. Vì sao cần cho phép paste

Mật khẩu do password manager tạo thường dài và khó gõ bằng tay. Người dùng cũng có thể đăng nhập trên điện thoại, thiết bị có bàn phím khó sử dụng, công nghệ hỗ trợ hoặc môi trường cần nhập liệu nhanh. Nếu ứng dụng chặn paste, người dùng có thể phải gõ lại một chuỗi phức tạp, dễ mắc lỗi và có thể từ bỏ password manager.

Cho phép paste đem lại các lợi ích sau:

- Khuyến khích dùng mật khẩu dài, ngẫu nhiên và khác nhau giữa các dịch vụ.
- Giảm lỗi gõ, đặc biệt với mật khẩu có chữ hoa, chữ thường, số và ký tự đặc biệt.
- Hỗ trợ password manager tự điền hoặc dán mật khẩu đã lưu.
- Hỗ trợ người dùng khuyết tật vận động, người dùng bàn phím ảo và các phương thức nhập liệu thay thế.
- Giảm áp lực phải ghi nhớ hoặc viết mật khẩu ra nơi không an toàn.

Chặn paste không ngăn được mọi hình thức đánh cắp mật khẩu. Phần mềm độc hại, keylogger, tiện ích trình duyệt độc hại hoặc trang giả mạo vẫn có thể thu thập thông tin nhập. Trong khi đó, việc chặn paste có thể làm giảm khả năng dùng mật khẩu mạnh. Vì vậy, không nên xem `onpaste` hoặc sự kiện bàn phím là một ranh giới bảo mật.

## 2. Không chặn thao tác dán

Không gọi `preventDefault()` cho sự kiện `paste` trên trường mật khẩu. Cũng không nên chặn phím tắt `Ctrl+V`, `Cmd+V`, menu ngữ cảnh hoặc thao tác dán trên thiết bị di động. Những cách chặn này thường không đồng nhất giữa trình duyệt, hệ điều hành, bàn phím ảo và công nghệ hỗ trợ.

Ví dụ về cách triển khai không phù hợp:

```javascript
passwordInput.addEventListener("paste", (event) => {
  event.preventDefault();
});
```

Đoạn mã trên làm password manager và người dùng không thể dán vào trường nhập. Hãy bỏ bộ xử lý chặn paste. Nếu cần hướng dẫn người dùng, hiển thị gợi ý cạnh trường nhập thay vì can thiệp vào clipboard.

Không chặn paste chỉ để ép người dùng nhập lại mật khẩu hai lần. Khi cần xác nhận mật khẩu mới, hãy cho phép paste ở cả hai trường và kiểm tra hai giá trị có khớp hay không. Nếu sản phẩm dùng một luồng xác nhận khác, cần giải thích rõ và không tạo ra rào cản khiến password manager không hoạt động.

## 3. Thiết kế trường mật khẩu tương thích

Sử dụng phần tử nhập mật khẩu chuẩn của nền tảng. Trình duyệt và password manager nhận biết các trường có ngữ nghĩa rõ ràng, từ đó đề xuất hoặc tự điền thông tin phù hợp.

Ví dụ cho biểu mẫu đăng nhập:

```html
<form method="post" action="/login">
  <label for="login-password">Mật khẩu</label>
  <input
    id="login-password"
    name="password"
    type="password"
    autocomplete="current-password"
    required
  />
  <button type="submit">Đăng nhập</button>
</form>
```

Ví dụ cho biểu mẫu tạo hoặc đổi mật khẩu:

```html
<form method="post" action="/account/password">
  <label for="new-password">Mật khẩu mới</label>
  <input
    id="new-password"
    name="newPassword"
    type="password"
    autocomplete="new-password"
    required
  />

  <label for="confirm-password">Nhập lại mật khẩu mới</label>
  <input
    id="confirm-password"
    name="confirmPassword"
    type="password"
    autocomplete="new-password"
    required
  />
  <button type="submit">Cập nhật mật khẩu</button>
</form>
```

Các thuộc tính cần chú ý:

| Thuộc tính | Cách dùng |
|---|---|
| `type="password"` | Hiển thị ký tự dưới dạng che và giữ đúng ngữ nghĩa trường mật khẩu |
| `autocomplete="current-password"` | Dùng cho mật khẩu hiện tại ở màn hình đăng nhập hoặc xác minh lại |
| `autocomplete="new-password"` | Dùng cho mật khẩu mới và trường xác nhận mật khẩu mới |
| `name` ổn định, có ý nghĩa | Giúp trình duyệt và password manager nhận diện trường |
| `label` liên kết bằng `for` và `id` | Hỗ trợ trình đọc màn hình và thao tác với trường nhập |

Tránh đặt `autocomplete="off"` cho trường mật khẩu chỉ để ngăn password manager. Trình duyệt có thể bỏ qua chỉ thị này đối với thông tin đăng nhập, và việc cố vô hiệu hóa tự điền sẽ làm giảm khả năng sử dụng mật khẩu mạnh. Cũng không nên dùng `contenteditable`, trường văn bản giả hoặc nhiều lớp JavaScript tự quản lý clipboard khi một input chuẩn đã đáp ứng nhu cầu.

Nếu cần nút hiện/ẩn mật khẩu, triển khai như một nút có tên truy cập rõ ràng, trạng thái có thể nhận biết và không xóa giá trị hiện tại khi đổi kiểu hiển thị. Nút này phải hoạt động bằng bàn phím và công nghệ hỗ trợ. Việc hiện mật khẩu là lựa chọn của người dùng; không tự động hiển thị nội dung vừa paste.

## 4. Giữ nguyên mật khẩu được dán

Ứng dụng phải xác minh đúng chuỗi mà người dùng đã cung cấp. Không tự ý thay đổi mật khẩu bằng cách cắt khoảng trắng, đổi chữ hoa thành chữ thường, bỏ ký tự đặc biệt hoặc thay thế ký tự Unicode.

Những xử lý dễ gây lỗi gồm:

- Gọi `trim()` trước khi gửi hoặc trước khi băm, khiến khoảng trắng ở đầu/cuối bị loại bỏ mà người dùng không biết.
- Chuyển toàn bộ chuỗi thành chữ thường hoặc chữ hoa.
- Xóa dấu câu hoặc ký tự mà giao diện cho rằng “không hợp lệ” dù chính sách cho phép.
- Cắt chuỗi theo số ký tự quá thấp hoặc theo giới hạn byte không được giải thích.
- Chuẩn hóa Unicode ở lúc đăng ký nhưng không áp dụng cùng quy tắc khi đăng nhập, hoặc ngược lại.

Nếu hệ thống có chính sách chuẩn hóa Unicode, phải xác định rõ dạng chuẩn hóa và áp dụng nhất quán trước cả khi tạo hash lẫn khi verify. Không thay đổi chính sách một cách âm thầm đối với tài khoản đã tồn tại, vì cùng một chuỗi hiển thị có thể được xử lý khác nhau giữa các dạng Unicode.

Giới hạn độ dài cần được thiết kế cùng thuật toán KDF và thư viện thực tế. Không đặt giới hạn nhỏ chỉ vì người dùng thường gõ mật khẩu ngắn. Nếu dùng bcrypt, cần đặc biệt xác minh cách thư viện xử lý đầu vào dài hơn giới hạn byte của thuật toán; không được âm thầm cắt mật khẩu theo cách khiến hai chuỗi khác nhau trở thành cùng một đầu vào. Thông báo rõ khi đầu vào vượt giới hạn được hỗ trợ và cung cấp cách chọn mật khẩu khác phù hợp.

Khi paste, một số người dùng có thể vô tình sao chép thêm khoảng trắng hoặc xuống dòng. Không tự động xóa chúng. Có thể cung cấp nút hiện/ẩn mật khẩu hoặc thông báo gợi ý kiểm tra khoảng trắng nếu đăng nhập thất bại nhiều lần, nhưng không được hiển thị mật khẩu trong log hoặc thông báo lỗi. Với chuỗi ngẫu nhiên do password manager tạo, ký tự khoảng trắng cũng có thể là một phần hợp lệ của mật khẩu.

## 5. Bảo vệ clipboard và dữ liệu mật khẩu

Cho phép paste không có nghĩa ứng dụng cần quyền đọc clipboard. Trường password chuẩn nhận dữ liệu do người dùng chủ động dán hoặc do password manager điền; trang web không cần gọi API clipboard để lấy nội dung.

Không tự động gọi `navigator.clipboard.readText()` khi trang tải, khi người dùng focus trường mật khẩu hoặc khi họ bấm nút đăng nhập. Không gửi nội dung clipboard tới máy chủ, analytics, session replay, crash report hoặc công cụ ghi lại thao tác người dùng. Chỉ đọc clipboard trong một luồng có mục đích rõ ràng, có tương tác và quyền phù hợp; với trường mật khẩu thông thường, không có lý do cần đọc clipboard bằng JavaScript.

Các nguyên tắc bảo vệ khác:

- Không ghi giá trị trường mật khẩu vào console, application log, telemetry, URL, query string hoặc dữ liệu phân tích.
- Không lưu mật khẩu trong `localStorage`, `sessionStorage`, IndexedDB hoặc cookie để tự điền về sau.
- Không đưa giá trị mật khẩu vào thuộc tính HTML, thông báo lỗi, nội dung debug hoặc snapshot giao diện.
- Dùng HTTPS để bảo vệ dữ liệu trên đường truyền và xử lý mật khẩu trong bộ nhớ trong thời gian cần thiết.
- Gửi mật khẩu tới endpoint xác thực bằng phương thức phù hợp; không đặt mật khẩu trong URL.
- Ở máy chủ, xác minh mật khẩu bằng password KDF phù hợp như Argon2id, bcrypt, scrypt hoặc PBKDF2 theo chính sách; không lưu mật khẩu rõ hoặc mã hóa có thể đảo ngược thay cho password hashing.
- Sau khi xử lý, tránh giữ bản sao trong state hoặc object lâu hơn cần thiết; không tuyên bố có thể xóa chắc chắn mọi bản sao khỏi bộ nhớ do runtime và trình duyệt quản lý.

Clipboard hệ điều hành có thể có lịch sử, đồng bộ hoặc được ứng dụng khác quản lý. Đây là lý do người dùng nên cẩn trọng khi sao chép mật khẩu trên thiết bị dùng chung hoặc thiết bị không đáng tin cậy. Ứng dụng web không nên tự ý xóa clipboard sau khi paste vì hành động đó có thể xóa nội dung khác mà người dùng vừa sao chép và không đảm bảo xóa mọi bản sao trong lịch sử clipboard.

## 6. Luồng UX cho đăng nhập, đăng ký và đổi mật khẩu

### Đăng nhập

Trường mật khẩu cần cho phép paste và password manager tự điền. Khi người dùng gửi biểu mẫu, hiển thị trạng thái đang xử lý để tránh gửi lặp do họ bấm nhiều lần. Nếu thông tin không hợp lệ, thông báo nên ngắn gọn và không tiết lộ tài khoản có tồn tại hay không. Không xóa trường mật khẩu sau lỗi mạng tạm thời nếu có thể giữ an toàn trong phiên trang hiện tại; tuy nhiên, không lưu nó qua lần tải lại hoặc lưu trữ bền vững.

### Đăng ký và đổi mật khẩu

Cho phép paste mật khẩu mới ở mọi trường liên quan. Nếu có quy tắc độ dài hoặc chính sách mật khẩu, giải thích trước khi gửi và chỉ kiểm tra những quy tắc thực sự được máy chủ áp dụng. Tránh yêu cầu người dùng thêm ký tự đặc biệt theo một khuôn mẫu cứng nếu điều đó làm họ khó sử dụng password manager hoặc tạo mật khẩu dễ đoán.

Nếu hai trường mật khẩu mới không khớp, báo rõ rằng giá trị nhập lại chưa giống nhau. Không tự sửa một trường để khớp trường còn lại. Khi cập nhật thành công, thông báo kết quả và thực hiện các bước session/token theo chính sách bảo mật của hệ thống.

### Khôi phục tài khoản

Liên kết đặt lại mật khẩu phải đưa người dùng tới trang chính thức, dùng token một lần có thời hạn và không chứa mật khẩu mới trong URL. Trường mật khẩu mới vẫn phải cho phép paste và password manager. Sau khi đặt lại, hệ thống có thể thu hồi các session và refresh token cũ theo chính sách; thông báo rõ nếu người dùng cần đăng nhập lại.

## 7. Kiểm thử tương thích với password manager và công nghệ hỗ trợ

Không chỉ kiểm tra thao tác gõ thủ công. Một biểu mẫu tốt cần hoạt động với nhiều cách nhập khác nhau và không làm lộ mật khẩu.

| Tình huống | Kết quả mong đợi |
|---|---|
| Paste mật khẩu từ clipboard vào input | Giá trị được nhập đầy đủ, không bị chặn hoặc biến đổi |
| Dán bằng `Ctrl+V` trên Windows/Linux | Hoạt động như thao tác chuẩn của trình duyệt |
| Dán bằng `Cmd+V` trên macOS | Hoạt động như thao tác chuẩn của trình duyệt |
| Dán trên thiết bị di động | Menu paste hoặc thao tác hệ điều hành nhập đúng giá trị |
| Password manager tự điền thông tin đăng nhập | Trường được nhận diện và điền vào đúng vị trí |
| Password manager đề xuất mật khẩu mới | Trường có `autocomplete="new-password"` được nhận diện phù hợp |
| Mật khẩu chứa ký tự Unicode hoặc khoảng trắng | Giá trị được giữ nhất quán theo chính sách đã công bố |
| Mật khẩu dài trong giới hạn hỗ trợ | Không bị cắt, lỗi giao diện hoặc mất ký tự |
| Hai trường mật khẩu mới khác nhau | Hiển thị lỗi rõ ràng; không tự thay đổi dữ liệu |
| Người dùng dùng trình đọc màn hình | Nhãn, trạng thái lỗi và nút hiện/ẩn có thể nhận biết |
| Người dùng chỉ thao tác bằng bàn phím | Có thể focus, paste, sửa, gửi và đọc trạng thái mà không cần chuột |
| Mạng lỗi sau khi gửi | Thông báo phù hợp; không ghi mật khẩu vào log hoặc URL |

Nên kiểm tra trên các trình duyệt và nền tảng mà sản phẩm hỗ trợ. Password manager có thể hoạt động qua autofill, extension hoặc API riêng của trình duyệt; không nên phụ thuộc vào một sự kiện paste cụ thể để xác định người dùng có dùng password manager hay không.

## 8. Cách xử lý khi paste không hoạt động

Nếu người dùng báo không thể paste, hãy điều tra theo thứ tự:

1. Kiểm tra có handler `paste`, `keydown` hoặc thư viện UI nào gọi `preventDefault()` hay không.
2. Xác minh trường thực tế là `input type="password"`, không bị phủ bởi phần tử khác và không bị vô hiệu hóa khi đang ở trạng thái nhập.
3. Kiểm tra `autocomplete` và `name` có mô tả đúng vai trò của trường không.
4. Kiểm tra component controlled có ghi đè giá trị mới bằng state cũ sau khi paste không.
5. Kiểm tra validation có từ chối hoặc cắt giá trị do giới hạn độ dài, encoding hoặc quy tắc ký tự không rõ ràng không.
6. Thử trên trình duyệt, hệ điều hành, thiết bị di động và password manager được hỗ trợ.
7. Kiểm tra các tiện ích mở rộng hoặc chính sách thiết bị chỉ khi lỗi chỉ xảy ra trong một môi trường cụ thể.

Với framework giao diện, bảo đảm handler `onChange` nhận giá trị mới và cập nhật state đúng. Không viết logic chỉ cho phép ký tự được gõ từ bàn phím, vì cách này thường bỏ qua sự kiện paste, autofill hoặc bàn phím ảo.

## 9. Những anti-pattern cần tránh

- Chặn paste bằng `onpaste`, `onPaste`, `Ctrl+V`, `Cmd+V` hoặc menu chuột phải.
- Hiển thị thông báo “Vì lý do bảo mật, hãy nhập mật khẩu bằng tay” mà không có căn cứ kỹ thuật.
- Tắt password manager hoặc đặt `autocomplete="off"` để ép người dùng tự nhớ mật khẩu.
- Yêu cầu người dùng paste mật khẩu vào một trường văn bản thông thường rồi chuyển nó sang input ẩn.
- Tự động đọc clipboard, gửi nội dung clipboard lên máy chủ hoặc ghi vào analytics.
- Tự động xóa clipboard sau khi nhập và làm mất nội dung khác của người dùng.
- Trim, đổi chữ hoa/thường, loại ký tự hoặc cắt chuỗi mà không thông báo và không áp dụng nhất quán.
- Dùng regex phức tạp chỉ để giới hạn mật khẩu vào một tập ký tự nhỏ, khiến mật khẩu do password manager tạo bị từ chối.
- Dùng CAPTCHA hoặc yêu cầu nhập lại mật khẩu như biện pháp thay thế rate limit, MFA và giám sát xác thực.
- Ghi giá trị trường vào log khi xử lý lỗi frontend hoặc báo cáo crash.

## 10. Checklist triển khai

Trước khi phát hành biểu mẫu mật khẩu, nhóm sản phẩm và kỹ thuật nên xác nhận:

- Trường mật khẩu cho phép paste, autofill và password manager.
- `type`, `name`, `label` và `autocomplete` phản ánh đúng mục đích của trường.
- Không có handler chặn paste hoặc chặn phím tắt/menu ngữ cảnh.
- Giá trị paste được giữ nguyên theo chính sách xử lý mật khẩu đã công bố.
- Giới hạn độ dài phù hợp với KDF và thư viện; không có cắt chuỗi âm thầm.
- Không tự động đọc clipboard hoặc lưu mật khẩu trong bộ nhớ lưu trữ phía client.
- Không có mật khẩu trong URL, log, analytics, telemetry hoặc crash report.
- Truyền dữ liệu qua HTTPS và xác minh ở máy chủ bằng password KDF phù hợp.
- Lỗi xác thực không tiết lộ thông tin tài khoản và có hướng dẫn dễ hiểu.
- Kiểm thử đã bao gồm password manager, thiết bị di động, bàn phím và công nghệ hỗ trợ.

Cho phép paste giúp người dùng tận dụng mật khẩu mạnh do password manager tạo, đồng thời giảm lỗi nhập liệu. Khi giao diện giữ nguyên giá trị, tương thích với autofill và không truy cập clipboard ngoài ý muốn, trải nghiệm đăng nhập có thể thuận tiện mà vẫn hỗ trợ các kiểm soát bảo mật của hệ thống password hashing.
