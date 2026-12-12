# Dữ liệu người dùng đã lưu trong database

## Mục tiêu

Dữ liệu được ghi vào database vẫn là dữ liệu không tin cậy. Một giá trị có thể đã qua kiểm tra khi tạo bản ghi, nhưng sau đó được đọc ở màn hình khác, dùng trong câu truy vấn mới, đưa vào URL, xuất thành tệp, ghi vào log hoặc chuyển cho một tiến trình hệ điều hành. Mỗi nơi sử dụng có ngữ cảnh và quy tắc an toàn riêng.

Sau bài học này, bạn có thể:

- Giải thích vì sao không thể coi dữ liệu lấy từ database là an toàn chỉ vì nó đã được lưu.
- Phân biệt validation, canonicalization, sanitization và output encoding.
- Chọn biện pháp phù hợp khi hiển thị dữ liệu, tạo API response, xử lý tệp, ghi log hoặc gọi lệnh hệ thống.
- Nhận diện stored XSS, second-order injection và nguy cơ rò rỉ dữ liệu phát sinh sau thời điểm nhập liệu.

## 1. Database không phải ranh giới tin cậy

Database có nhiệm vụ lưu trữ và truy xuất dữ liệu. Nó không tự xác nhận rằng nội dung trong mỗi cột phù hợp để đưa vào HTML, JavaScript, URL, câu lệnh SQL, log hay lệnh shell.

Một bản ghi có thể đến từ nhiều nguồn: biểu mẫu của người dùng, API bên ngoài, ứng dụng di động, tệp nhập hàng loạt, hệ thống đồng bộ, công cụ quản trị, phiên bản ứng dụng cũ hoặc một tài khoản đã bị chiếm quyền. Dữ liệu cũng có thể được tạo trước khi hệ thống áp dụng quy tắc kiểm tra hiện tại. Vì vậy, kể cả khi ứng dụng đã kiểm tra dữ liệu ở thời điểm ghi, các thành phần đọc dữ liệu vẫn phải xem đó là đầu vào không tin cậy.

Ví dụ, một người dùng lưu tên hiển thị là chuỗi chứa thẻ HTML. Khi trang hồ sơ hiển thị tên bằng cơ chế tự escape của template, chuỗi được trình bày như văn bản. Nếu trang quản trị sau này đưa cùng giá trị vào một vùng HTML thô, nội dung đó có thể trở thành mã thực thi trong trình duyệt. Bản ghi và giá trị không đổi; ngữ cảnh sử dụng đã đổi.

Các tình huống thường gặp:

| Nguồn hoặc cách sử dụng | Rủi ro có thể xuất hiện |
| --- | --- |
| Nội dung bình luận được lưu rồi hiển thị ở trang khác | Stored cross-site scripting (stored XSS) |
| Giá trị đã lưu được ghép vào câu SQL động trong báo cáo | Second-order SQL injection |
| Tên tệp hoặc đường dẫn lấy từ bản ghi được dùng khi mở tệp | Path traversal hoặc truy cập nhầm tệp |
| Nội dung người dùng được đưa vào log | Log injection, giả mạo dòng log hoặc lộ dữ liệu nhạy cảm |
| Dữ liệu được chuyển thành lệnh shell | Command injection |
| API trả toàn bộ bản ghi thay vì các trường được phép | Lộ thông tin cá nhân, bí mật hoặc dữ liệu nội bộ |

**Nguyên tắc:** hãy đánh giá dữ liệu theo nguồn gốc, quyền truy cập và nơi sử dụng hiện tại. Việc dữ liệu nằm trong database không làm thay đổi mức độ tin cậy của nó.

## 2. Bảo vệ dữ liệu trong toàn bộ vòng đời

Một luồng xử lý an toàn thường có các bước sau:

1. **Tiếp nhận:** xác thực danh tính và quyền thực hiện thao tác; kiểm tra kiểu, định dạng, độ dài, miền giá trị và quy tắc nghiệp vụ.
2. **Chuẩn hóa:** đưa dữ liệu về dạng biểu diễn thống nhất trước khi so sánh hoặc kiểm tra những quy tắc phụ thuộc vào biểu diễn.
3. **Lưu trữ:** dùng truy vấn có tham số, ràng buộc database và quyền truy cập tối thiểu.
4. **Đọc lại:** coi dữ liệu lấy từ database là đầu vào không tin cậy, kể cả dữ liệu do hệ thống cũ hoặc tác nhân nội bộ tạo ra.
5. **Sử dụng:** áp dụng biện pháp phù hợp với đích đến, chẳng hạn output encoding khi hiển thị HTML, tuần tự hóa khi tạo JSON, hoặc danh sách cho phép khi chọn tên cột SQL.
6. **Quan sát và xuất dữ liệu:** giới hạn dữ liệu trong log, báo cáo và tệp xuất; kiểm soát quyền đọc và tránh để nội dung không tin cậy thay đổi cấu trúc đầu ra.

Không có một bước kiểm tra duy nhất thay thế được tất cả các bước còn lại. Validation không thay output encoding; output encoding không thay kiểm soát quyền; sanitization HTML không làm cho chuỗi trở nên an toàn khi đưa vào SQL hoặc shell.

## 3. Phân biệt bốn kỹ thuật quan trọng

### 3.1. Input validation — xác thực dữ liệu đầu vào

Validation xác định dữ liệu có đáp ứng hợp đồng mà ứng dụng chấp nhận hay không. Hãy ưu tiên **allowlist**: định nghĩa rõ kiểu, định dạng, miền giá trị và giới hạn hợp lệ, thay vì cố liệt kê mọi chuỗi nguy hiểm.

Ví dụ:

- `quantity` phải là số nguyên trong khoảng nghiệp vụ cho phép.
- `email` phải phù hợp định dạng được hỗ trợ và giới hạn độ dài của hệ thống.
- `sort` chỉ được nhận một trong các giá trị `created_at`, `name` hoặc `price`.
- Nội dung bình luận có giới hạn độ dài và không được chứa trường điều khiển mà API không hỗ trợ.

Kiểm tra phải được thực hiện ở phía máy chủ. Kiểm tra trên trình duyệt hữu ích cho trải nghiệm người dùng nhưng có thể bị bỏ qua. Kiểm tra kiểu và độ dài cũng cần được lặp lại ở các ranh giới phù hợp, bởi dữ liệu cũ, tác vụ nền hoặc API khác có thể không đi qua cùng biểu mẫu.

Validation không có nghĩa là loại bỏ mọi ký tự đặc biệt. Dấu nháy, dấu ngoặc hoặc ký tự `<` có thể là nội dung hợp lệ trong tên, bài viết hay đoạn mã được người dùng chia sẻ. Hãy quyết định nội dung nào hợp lệ theo nghiệp vụ, rồi bảo vệ đúng ngữ cảnh khi sử dụng.

### 3.2. Canonicalization — chuẩn hóa biểu diễn

Canonicalization chuyển các cách biểu diễn tương đương về một dạng thống nhất để việc so sánh, kiểm tra và áp dụng chính sách không bị đánh lừa bởi khác biệt biểu diễn.

Ví dụ:

- Chuẩn hóa Unicode về dạng thống nhất, như NFC, khi quy tắc nghiệp vụ yêu cầu so sánh văn bản theo cách nhất quán.
- Giải mã URL đúng một lần tại ranh giới giao thức được xác định, trước khi kiểm tra giá trị đã giải mã.
- Chuẩn hóa đường dẫn bằng thư viện xử lý đường dẫn của nền tảng trước khi xác nhận nó nằm trong thư mục được phép.
- Chuẩn hóa chữ hoa/chữ thường nếu định danh được quy định là không phân biệt hoa thường.

Thứ tự rất quan trọng: xác định dạng chuẩn cần dùng, chuẩn hóa, rồi validation trên dạng chuẩn đó. Tránh giải mã lặp lại ở nhiều tầng. Một giá trị như `%252e%252e%252f` có thể trở thành `%2e%2e%2f` sau một lần giải mã và `../` sau lần tiếp theo. Nếu các tầng giải mã không thống nhất, kiểm tra ở tầng trước có thể bỏ sót giá trị mà tầng sau diễn giải khác đi.

Canonicalization không tự làm cho dữ liệu an toàn. Nó chỉ giúp các bước kiểm tra và áp dụng chính sách nhìn thấy cùng một biểu diễn.

### 3.3. Sanitization — làm sạch nội dung theo chính sách

Sanitization loại bỏ hoặc biến đổi phần nội dung không được phép trong một định dạng mà ứng dụng chủ động hỗ trợ. Kỹ thuật này phù hợp khi sản phẩm cần chấp nhận một tập con nội dung có cấu trúc, chẳng hạn văn bản giàu định dạng cho phép một số thẻ HTML.

Nếu cho phép HTML, hãy dùng thư viện sanitizer đã được duy trì, có bộ phân tích HTML thực thụ và cấu hình allowlist cụ thể cho thẻ, thuộc tính và giao thức URL. Ví dụ, sản phẩm có thể cho phép đoạn văn, danh sách và liên kết, nhưng loại bỏ script, thuộc tính sự kiện như `onerror`, nội dung nhúng và URL có giao thức nguy hiểm. Không dùng biểu thức chính quy đơn giản để cố lọc HTML.

Sanitization phải phù hợp với đúng định dạng. Bộ lọc HTML không phải bộ lọc SQL, JavaScript hay shell. Khi chính sách sanitizer thay đổi, cần xem xét xử lý lại nội dung đã lưu hoặc áp dụng sanitizer mới khi đọc. Nếu lưu HTML đã làm sạch, hãy ghi nhận rõ đây là nội dung theo chính sách nào và vẫn chỉ đưa nó vào vị trí HTML được thiết kế để nhận nội dung đó.

### 3.4. Output encoding — mã hóa đầu ra theo ngữ cảnh

Output encoding biến các ký tự có ý nghĩa cú pháp thành dạng dữ liệu thông thường đối với một ngữ cảnh cụ thể. Mục đích là để trình thông dịch hoặc trình duyệt không hiểu nội dung người dùng là cú pháp điều khiển.

Encoding phải được chọn tại **điểm xuất dữ liệu**, dựa trên ngữ cảnh chính xác. Mã hóa HTML không dùng thay cho mã hóa JavaScript, URL hoặc JSON. Cũng không nên lưu sẵn chuỗi đã HTML-escape vào database để dùng ở mọi nơi: cùng một dữ liệu có thể được hiển thị trong HTML, trả qua API hoặc đưa vào email, và mỗi đích cần cách xử lý khác nhau.

| Kỹ thuật | Câu hỏi cần trả lời | Ví dụ phù hợp |
| --- | --- | --- |
| Validation | Giá trị có hợp lệ theo hợp đồng nghiệp vụ không? | Chỉ chấp nhận `sort` thuộc danh sách cho phép |
| Canonicalization | Các cách biểu diễn tương đương đã được đưa về cùng dạng chưa? | Chuẩn hóa Unicode hoặc đường dẫn trước khi kiểm tra |
| Sanitization | Nội dung có cấu trúc có thể được giới hạn về tập con an toàn nào? | Sanitizer HTML với allowlist thẻ và thuộc tính |
| Output encoding | Làm sao để dữ liệu được hiểu là dữ liệu trong ngữ cảnh đích? | HTML-escape văn bản trước khi hiển thị trong HTML |

## 4. Các lỗi đặc thù khi đọc dữ liệu từ database

### 4.1. Stored XSS

Stored XSS xảy ra khi nội dung không tin cậy được lưu lại rồi trình duyệt diễn giải thành mã hoặc cấu trúc có thể thực thi khi một người dùng khác xem nội dung. Điểm nguy hiểm là nạn nhân có thể là quản trị viên hoặc nhân viên hỗ trợ, dù họ không trực tiếp nhập dữ liệu độc hại.

Các vị trí dễ bị bỏ sót gồm trang quản trị, bảng dữ liệu, trang tìm kiếm, thông báo, nội dung xem trước, email HTML và màn hình kiểm duyệt. Hãy dùng cơ chế template tự escape theo mặc định và tránh API chèn HTML thô như `innerHTML` nếu không có yêu cầu rõ ràng. Khi chỉ cần hiển thị văn bản trong DOM, dùng `textContent` hoặc cơ chế tương đương của framework.

Ví dụ một bình luận lưu chuỗi `Xin chào <img src=x onerror=alert(1)>`. Khi hiển thị như văn bản, thẻ được escape và người xem chỉ thấy nội dung. Khi chèn chuỗi trực tiếp vào HTML, trình duyệt có thể phân tích nó thành phần tử và xử lý thuộc tính sự kiện. Cùng một giá trị cần được xử lý theo cách khác nhau tùy vị trí hiển thị.

### 4.2. Second-order SQL injection

Second-order SQL injection xuất hiện khi dữ liệu do người dùng kiểm soát được lưu an toàn, nhưng một luồng xử lý khác đọc lại và ghép dữ liệu đó vào câu SQL động. Việc câu lệnh `INSERT` ban đầu dùng tham số không bảo vệ những câu lệnh được tạo về sau.

Hãy dùng prepared statement hoặc API truy vấn có tham số cho mọi giá trị:

```sql
SELECT id, display_name
FROM users
WHERE account_id = ?;
```

Tên bảng, tên cột và từ khóa sắp xếp thường không thể truyền như một giá trị bind. Nếu cần lựa chọn động, ánh xạ đầu vào sang một danh sách định danh cố định do ứng dụng định nghĩa:

```text
allowedSortColumns = {
  "created": "created_at",
  "name": "display_name"
}

column = allowedSortColumns.get(request.sort)
if column is missing:
    reject request

query = "SELECT id, display_name FROM users ORDER BY " + column
execute query with bound values for all user-supplied data
```

Trong ví dụ này, phần được ghép vào SQL chỉ có thể là một định danh cố định từ allowlist. Không ghép trực tiếp chuỗi lấy từ database vào câu lệnh, kể cả khi chuỗi đó đã tồn tại từ lâu.

### 4.3. Dữ liệu sai quyền hoặc vượt phạm vi API

Một truy vấn an toàn khỏi SQL injection vẫn có thể trả dữ liệu sai người hoặc quá nhiều trường. Khi đọc bản ghi theo ID, hãy kiểm tra quyền truy cập đối với chính đối tượng đó. Đừng giả định rằng người dùng được đăng nhập thì có quyền xem mọi bản ghi.

Tạo DTO hoặc response schema chỉ chứa các trường API được phép công khai. Tránh serialize nguyên đối tượng ORM nếu nó có thể chứa email riêng tư, token, thông tin nội bộ, cờ quản trị hoặc dữ liệu nhạy cảm khác. Quyền đọc và danh sách trường được phép cần được kiểm tra ở mỗi endpoint và mỗi loại người dùng.

## 5. Chọn cách xử lý theo ngữ cảnh đầu ra

Một chuỗi được bảo vệ đúng ở ngữ cảnh này vẫn có thể nguy hiểm ở ngữ cảnh khác. Hãy xác định nơi dữ liệu sẽ được diễn giải trước khi chọn kỹ thuật.

| Ngữ cảnh | Cách xử lý nên dùng | Điều cần tránh |
| --- | --- | --- |
| Nội dung văn bản HTML | Dùng template auto-escape hoặc HTML-escape theo ngữ cảnh văn bản | Ghép chuỗi vào HTML thô |
| Thuộc tính HTML | Đặt giá trị trong thuộc tính có dấu nháy và dùng attribute encoding; kiểm tra riêng URL nếu thuộc tính là `href` hoặc `src` | Đưa dữ liệu vào thuộc tính sự kiện như `onclick` hoặc thuộc tính không được kiểm soát |
| JavaScript | Tránh nhúng dữ liệu không tin cậy vào mã script; truyền dữ liệu qua API hoặc dùng serializer an toàn cho ngữ cảnh script | Nối chuỗi vào mã JavaScript, dùng `eval` hoặc tạo mã từ dữ liệu |
| URL | Phân tích URL bằng thư viện, kiểm tra scheme/host theo chính sách, rồi encode từng thành phần URL khi tạo URL | Coi URL encoding là kiểm tra giao thức; chấp nhận tùy ý `javascript:` hoặc host ngoài danh sách |
| JSON API | Dùng JSON serializer của framework và đặt `Content-Type: application/json` | Tự nối chuỗi JSON hoặc dùng HTML escaping thay cho JSON serialization |
| SQL | Dùng prepared statement cho giá trị; allowlist cho định danh động | Ghép dữ liệu lưu trong database vào SQL |
| Shell | Tránh gọi shell; dùng API tiến trình nhận mảng đối số riêng biệt | Ghép chuỗi dữ liệu vào lệnh shell |
| Log | Dùng logging có cấu trúc, giới hạn độ dài, xử lý ký tự điều khiển và che dữ liệu nhạy cảm | Ghi trực tiếp nội dung tùy ý hoặc bí mật vào log |

### HTML và thuộc tính HTML

Trong HTML, văn bản và thuộc tính có quy tắc phân tích khác nhau. Dùng template engine có auto-escape theo ngữ cảnh. Với liên kết, ngoài việc escape thuộc tính, hãy phân tích URL và chỉ chấp nhận giao thức/đích đến mà sản phẩm cho phép. Escape HTML không biến một URL độc hại thành URL an toàn.

### JavaScript

Không đưa dữ liệu lấy từ database vào đoạn mã JavaScript bằng cách nối chuỗi. Cách dễ kiểm soát hơn là tải dữ liệu từ endpoint JSON rồi gán vào phần tử bằng API chỉ đặt văn bản. Nếu bắt buộc nhúng dữ liệu vào tài liệu HTML, hãy dùng serializer được thiết kế riêng cho vị trí script và tuân theo quy tắc của framework; JSON serialization thông thường không mặc nhiên an toàn khi đặt trực tiếp vào thẻ `<script>`.

### URL

Phân biệt việc kiểm tra URL và việc encode thành phần URL. Nếu người dùng được phép cung cấp URL đích, hãy phân tích URL, giới hạn giao thức như `https`, và kiểm tra host theo chính sách sản phẩm. Khi tạo query string, encode riêng từng giá trị bằng thư viện URL. Sau đó, nếu URL được đặt trong thuộc tính HTML, vẫn cần cơ chế escape thuộc tính HTML.

### JSON

Khi trả dữ liệu qua API, dùng serializer JSON chuẩn để xử lý dấu nháy, dấu gạch chéo và ký tự điều khiển. Gửi đúng content type. Client phải tiếp tục coi các trường JSON là dữ liệu không tin cậy khi đưa chúng vào DOM, URL, SQL hoặc lệnh khác. Một response JSON hợp lệ không tự làm an toàn cho cách client sử dụng nội dung.

## 6. Tệp và nội dung được lưu trữ

Tên tệp, phần mở rộng, MIME type, đường dẫn và metadata lưu trong database đều có thể do người dùng kiểm soát. Không dựa riêng vào tên tệp hoặc `Content-Type` do client gửi để kết luận loại tệp.

Khi tiếp nhận tệp:

- Giới hạn kích thước, số lượng, thời gian xử lý và kích thước sau giải nén.
- Kiểm tra phần mở rộng theo allowlist và xác minh loại nội dung bằng thư viện hoặc chữ ký tệp phù hợp với định dạng được hỗ trợ.
- Tạo tên lưu trữ ngẫu nhiên hoặc định danh do máy chủ quản lý; không dùng nguyên tên do người dùng gửi làm đường dẫn vật lý.
- Chuẩn hóa và kiểm tra đường dẫn sau khi giải quyết đầy đủ; bảo đảm đường dẫn cuối cùng vẫn nằm trong vùng lưu trữ được phép.
- Lưu tệp ở vùng không thể thực thi trực tiếp từ web server; quét mã độc khi phù hợp với loại hệ thống và rủi ro.

Khi tải tệp về, xác thực quyền truy cập đối với bản ghi và đối tượng tệp. Chọn `Content-Type` phù hợp, cân nhắc `Content-Disposition: attachment` cho nội dung không cần hiển thị trong trình duyệt và bật `X-Content-Type-Options: nosniff`. Nếu cần xem trước HTML hoặc định dạng phức tạp, hãy dùng vùng cách ly hoặc origin riêng có chính sách bảo mật phù hợp.

## 7. Log, báo cáo và dữ liệu xuất

Log thường được đọc bởi người vận hành, công cụ cảnh báo và hệ thống phân tích. Nội dung không tin cậy có thể chứa ký tự xuống dòng hoặc ký tự điều khiển để giả mạo mục log, làm hỏng định dạng hoặc gây hiểu nhầm khi điều tra. Hãy dùng logging có cấu trúc, ghi giá trị dưới dạng trường dữ liệu, giới hạn độ dài và loại bỏ hoặc biểu diễn an toàn các ký tự điều khiển.

Không ghi mật khẩu, token truy cập, session ID, khóa bí mật hoặc toàn bộ dữ liệu cá nhân nếu không có nhu cầu rõ ràng. Che hoặc giảm độ chi tiết của trường nhạy cảm; giới hạn quyền đọc log và thời gian lưu giữ. Khi cần truy vết, ưu tiên mã định danh tương quan thay vì sao chép toàn bộ nội dung yêu cầu.

Khi xuất CSV để mở trong bảng tính, kiểm tra nguy cơ formula injection. Một ô bắt đầu bằng các ký tự như `=`, `+`, `-` hoặc `@` có thể bị một số ứng dụng bảng tính diễn giải thành công thức. Dùng quy tắc xuất an toàn phù hợp với ứng dụng đích, đồng thời giữ đúng định dạng CSV và không giả định rằng CSV quoting đơn thuần ngăn được việc thực thi công thức.

## 8. Ví dụ một luồng xử lý an toàn

Giả sử ứng dụng lưu bình luận của người dùng. Khi ghi, máy chủ kiểm tra quyền tạo bình luận, giới hạn độ dài, chuẩn hóa dữ liệu theo quy tắc văn bản của sản phẩm và dùng truy vấn có tham số:

```text
body = normalizeText(request.body)
validateLength(body, minimum = 1, maximum = 2000)

execute(
  "INSERT INTO comments (author_id, body) VALUES (?, ?)",
  [currentUser.id, body]
)
```

Khi đọc bình luận để hiển thị, ứng dụng vẫn coi `body` là dữ liệu không tin cậy. Nếu chỉ hiển thị văn bản, dùng cơ chế escape mặc định của template hoặc API DOM đặt text. Nếu sản phẩm cho phép định dạng HTML, áp dụng một sanitizer HTML có allowlist đã được xác định, rồi hiển thị kết quả trong đúng vùng nội dung được thiết kế cho HTML đã làm sạch.

Nếu cùng bình luận được trả qua API, dùng JSON serializer. Nếu nội dung được đưa vào log, ghi nó như một trường có cấu trúc, giới hạn độ dài và che thông tin nhạy cảm. Nếu nội dung được đưa vào câu lệnh SQL cho báo cáo, bind nó như một giá trị. Mỗi đường đi cần biện pháp tương ứng với đích đến.

## 9. Kiểm tra và rà soát

Khi rà soát một luồng dữ liệu lấy từ database, hãy lần theo giá trị từ nơi ghi đến mọi nơi đọc và xuất. Đừng chỉ kiểm tra biểu mẫu ban đầu.

- Tìm các màn hình người dùng, trang quản trị, email, thông báo và bản xem trước cùng hiển thị một trường dữ liệu.
- Kiểm tra dữ liệu cũ được tạo bởi phiên bản trước, dữ liệu nhập từ tệp và dữ liệu đồng bộ từ hệ thống ngoài.
- Tìm truy vấn SQL động, bộ lọc, báo cáo, câu lệnh tìm kiếm và tên cột được chọn từ dữ liệu đã lưu.
- Xác nhận API kiểm tra quyền đối với từng đối tượng và chỉ trả các trường được phép.
- Thử nội dung có dấu nháy, dấu ngoặc nhọn, thẻ HTML, ký tự Unicode tương đương và chuỗi URL đã mã hóa nhiều lần.
- Kiểm tra log với ký tự xuống dòng, ký tự điều khiển và dữ liệu nhạy cảm.
- Kiểm tra tệp có phần mở rộng và nội dung không khớp, tên chứa đường dẫn, kích thước lớn hoặc nội dung nén bất thường.
- Kiểm tra CSV trong ứng dụng bảng tính mục tiêu để xác nhận nội dung không bị diễn giải thành công thức.

Các câu hỏi rà soát quan trọng:

1. Giá trị này đến từ ai, được tạo theo phiên bản quy tắc nào và ai có quyền sửa nó?
2. Sau khi đọc từ database, giá trị được đưa vào trình thông dịch hoặc định dạng nào?
3. Có thư viện hoặc API chuyên dụng cho ngữ cảnh đó không?
4. Có bước kiểm tra quyền truy cập đối tượng và giới hạn trường dữ liệu trả về không?
5. Dữ liệu cũ có thể đi qua một đường xử lý khác với dữ liệu mới không?

Hãy ghi nhận các điểm xuất dữ liệu trong thiết kế và kiểm thử chúng như các ranh giới bảo mật độc lập. Việc kiểm tra lúc nhập là lớp bảo vệ hữu ích; an toàn ở thời điểm sử dụng mới quyết định dữ liệu có thể gây hại trong ngữ cảnh cụ thể hay không.
