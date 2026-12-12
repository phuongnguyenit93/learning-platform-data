# Không coi validation là thay thế output encoding

Input validation và output encoding đều cần thiết, nhưng chúng giải quyết hai câu hỏi khác nhau. Validation xác định dữ liệu có đáp ứng hợp đồng và quy tắc nghiệp vụ của ứng dụng hay không. Output encoding bảo đảm dữ liệu được diễn giải như dữ liệu khi đặt vào một ngữ cảnh cú pháp cụ thể, chẳng hạn nội dung HTML, thuộc tính HTML, JavaScript hoặc URL.

Một giá trị hợp lệ vẫn có thể gây XSS hoặc injection nếu ứng dụng đưa nó vào một điểm sử dụng không an toàn. Ngược lại, encoding đúng ngữ cảnh không biến một giá trị sai nghiệp vụ thành hợp lệ. Cần giữ hai lớp kiểm soát này độc lập trong suốt vòng đời dữ liệu.

## Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích vì sao validation ở đầu vào không bảo vệ mọi nơi dữ liệu được hiển thị hoặc thực thi.
- Phân biệt validation, canonicalization, sanitization và output encoding.
- Chọn cách xử lý đúng khi đưa dữ liệu vào HTML text, HTML attribute, JavaScript, URL và JSON.
- Nhận diện các trường hợp dữ liệu đã lưu hoặc đã qua validation vẫn có thể gây XSS, SQL injection, command injection hay log injection.
- Thiết kế luồng xử lý giữ dữ liệu ở dạng phù hợp và bảo vệ tại từng điểm sử dụng.

## 1. Hai câu hỏi bảo mật khác nhau

Hãy xét một endpoint nhận tên hiển thị và mô tả hồ sơ.

Validation hỏi:

- Trường có tồn tại khi bắt buộc không?
- Kiểu dữ liệu có đúng không?
- Độ dài có nằm trong giới hạn không?
- Giá trị có thuộc tập lựa chọn được phép không?
- Các trường có nhất quán với quy tắc nghiệp vụ không?

Output encoding hỏi:

- Giá trị sẽ được đưa vào đâu?
- Trình phân tích cú pháp ở nơi đó hiểu ký tự nào là cú pháp?
- Làm sao để ký tự do người dùng cung cấp vẫn được hiểu là nội dung, không trở thành thẻ, thuộc tính, đoạn mã hoặc cấu trúc điều khiển?

Ví dụ, ứng dụng có thể cho phép tên hiển thị chứa dấu nháy đơn và dấu ampersand để hỗ trợ tên người thật hoặc tên tổ chức như O'Connor & Sons. Đây là dữ liệu hợp lệ theo nghiệp vụ, nhưng khi hiển thị trong HTML, các ký tự vẫn phải được xử lý theo quy tắc HTML. Nếu ứng dụng nhận mô tả văn bản tự do, một chuỗi có dấu ngoặc nhọn hoặc dấu nháy cũng có thể hợp lệ như văn bản; điều đó không cho phép trình duyệt diễn giải chuỗi ấy thành markup hay mã lệnh.

Một bộ kiểm tra chỉ giới hạn độ dài từ 1 đến 500 ký tự không thể quyết định cách trình duyệt diễn giải chuỗi đó. Một regex từ chối vài ký tự đặc biệt cũng không thể bảo vệ tất cả các điểm xuất: cú pháp JavaScript, URL, JSON, SQL và shell khác nhau. Vì thế, validation không phải là bộ lọc XSS tổng quát.

### So sánh vai trò

| Biện pháp | Thời điểm thường áp dụng | Mục đích | Không giải quyết được |
|---|---|---|---|
| Input validation | Khi nhận dữ liệu hoặc trước thao tác nghiệp vụ | Chấp nhận hoặc từ chối theo schema và quy tắc nghiệp vụ | Không làm chuỗi an toàn cho HTML, JavaScript, URL, SQL hay shell |
| Canonicalization | Trước khi so sánh hoặc kiểm tra những giá trị có nhiều cách biểu diễn | Đưa biểu diễn tương đương về dạng chuẩn đã quy định | Không loại bỏ nội dung nguy hiểm và không encode cú pháp |
| Sanitization | Khi sản phẩm cần giữ lại một tập con nội dung có cấu trúc | Loại bỏ cấu trúc không được phép theo allowlist của định dạng | Không bảo vệ mọi ngữ cảnh sử dụng về sau |
| Output encoding | Ngay tại điểm đưa dữ liệu vào một ngữ cảnh cú pháp | Giữ giá trị ở vai trò dữ liệu trong ngữ cảnh đó | Không xác nhận dữ liệu đúng nghiệp vụ hoặc có quyền được sử dụng |

Hãy coi validation là cổng kiểm tra hợp đồng, còn output encoding là biện pháp bảo vệ tại điểm sử dụng. Cả hai đều cần thiết và không thể thay thế cho nhau.

## 2. Vì sao dữ liệu đã validation vẫn nguy hiểm

Có một số lý do khiến giả định “đã kiểm tra đầu vào một lần là an toàn” thất bại.

### Dữ liệu hợp lệ có thể chứa ký tự có ý nghĩa cú pháp

Một trường bình luận, tên hiển thị hoặc nội dung mô tả có thể cho phép nhiều ký tự vì yêu cầu sản phẩm. Việc người dùng nhập ký tự dấu nháy, dấu ngoặc nhọn, dấu ampersand hoặc dấu gạch chéo không nhất thiết vi phạm hợp đồng. Khi chuỗi được đặt vào HTML hoặc JavaScript, những ký tự ấy có ý nghĩa cú pháp riêng.

Validation có thể giới hạn độ dài, loại dữ liệu và quy tắc nghiệp vụ. Nó không thể thay thế việc encode đúng ngữ cảnh tại nơi trình duyệt tiêu thụ chuỗi.

### Dữ liệu có thể được dùng ở nhiều nơi

Một trường mô tả có thể được lưu trong cơ sở dữ liệu, hiển thị trên trang hồ sơ, đưa vào email HTML, xuất thành CSV, ghi vào log hoặc xuất hiện trong trang quản trị. Mỗi nơi có quy tắc cú pháp khác nhau.

Một chuỗi đã được encode cho HTML text không tự động an toàn khi đưa vào JavaScript, URL hoặc CSV. Nếu encode trước khi lưu, ứng dụng có thể hiển thị sai dữ liệu hoặc vô tình encode lần nữa. Nên lưu giá trị theo mô hình dữ liệu của ứng dụng, rồi xử lý phù hợp ở từng điểm xuất.

### Dữ liệu có thể thay đổi sau lần kiểm tra đầu tiên

Dữ liệu nhập từ form có thể được sửa bởi API khác, import, tác vụ nền, tích hợp đối tác hoặc tài khoản có quyền quản trị. Một hệ thống cũng có thể đọc lại dữ liệu cũ được tạo trước khi quy tắc validation hiện tại tồn tại.

Vì vậy, điểm sử dụng vẫn phải bảo vệ theo ngữ cảnh. Không dựa vào nguồn gốc hoặc lịch sử kiểm tra của dữ liệu để bỏ qua output encoding.

### Các tầng có thể diễn giải dữ liệu khác nhau

Proxy, framework, parser và ứng dụng có thể xử lý percent-encoding, Unicode, dấu phân cách hoặc field lặp theo cách khác nhau. Nếu một tầng kiểm tra một dạng nhưng tầng sau giải mã hoặc chuẩn hóa thêm, giá trị thực tế được sử dụng có thể khác giá trị đã kiểm tra.

Hãy thống nhất cách parse và canonicalize trước khi validation, tránh giải mã nhiều lần, và vẫn dùng cơ chế an toàn của điểm sử dụng cuối cùng.

## 3. Quy trình phối hợp validation và output encoding

Một luồng xử lý rõ ràng giúp tránh nhầm lẫn giữa kiểm tra đầu vào và bảo vệ đầu ra:

1. **Parse theo định dạng đã công bố.** Chỉ chấp nhận media type mà endpoint hỗ trợ. Dùng parser chuẩn và giới hạn kích thước, độ sâu, số phần tử và thời gian xử lý.
2. **Canonicalize nếu trường có quy tắc biểu diễn chuẩn.** Chỉ chuẩn hóa những trường cần thiết, theo chính sách được xác định trước. Ví dụ, có thể dùng Unicode NFC cho trường định danh nếu sản phẩm quy định như vậy.
3. **Validate theo schema và nghiệp vụ.** Kiểm tra kiểu, độ dài, miền giá trị, enum, trường bắt buộc và quan hệ giữa các trường. Từ chối dữ liệu không đáp ứng hợp đồng.
4. **Lưu hoặc truyền dữ liệu theo mô hình nội bộ.** Không lưu một bản HTML-escaped rồi tái sử dụng ở mọi nơi. Giữ dữ liệu ở dạng phù hợp với kiểu và quy tắc nghiệp vụ.
5. **Xác định điểm sử dụng và ngữ cảnh cụ thể.** Dữ liệu đi vào HTML text, HTML attribute, URL, JavaScript, JSON, SQL, shell hay log?
6. **Dùng API hoặc encoder đúng ngữ cảnh.** Ưu tiên template có auto-escaping, DOM API, JSON serializer, parameterized query và structured logging.
7. **Kiểm tra quyền và chính sách của điểm sử dụng.** Encoding không thay thế authorization, kiểm tra scheme URL, allowlist lệnh hoặc quyền truy cập tài nguyên.

Validation thường diễn ra khi nhận dữ liệu hoặc trước một thao tác nghiệp vụ. Output encoding nên diễn ra sát điểm xuất nhất có thể, bởi chỉ tại đó ứng dụng mới biết ngữ cảnh đích.

## 4. HTML text và HTML attribute

HTML có nhiều ngữ cảnh con. HTML text node, giá trị thuộc tính, URL trong thuộc tính và nội dung script không có cùng quy tắc. Chỉ gọi một hàm escape chung rồi đưa chuỗi vào bất kỳ vị trí nào là cách làm sai.

### HTML text

Khi chỉ cần hiển thị văn bản, hãy dùng template engine có auto-escaping hoặc API DOM coi giá trị là text. Ví dụ phía trình duyệt:

~~~javascript
nameElement.textContent = profile.displayName;
descriptionElement.textContent = profile.description;
~~~

Trình duyệt hiển thị các ký tự của giá trị như nội dung văn bản. Không dùng innerHTML cho chuỗi không tin cậy:

~~~javascript
// Không an toàn với dữ liệu do người dùng kiểm soát
descriptionElement.innerHTML = profile.description;
~~~

innerHTML yêu cầu trình duyệt phân tích chuỗi như markup. Nếu dữ liệu chứa phần tử, thuộc tính sự kiện hoặc cấu trúc HTML độc hại, ứng dụng có thể tạo ra DOM ngoài ý muốn và dẫn tới XSS.

Nếu framework có template tự encode, hãy giữ chế độ đó. Các cú pháp “raw HTML”, “unsafe HTML” hoặc tắt auto-escape phải được xem là điểm nhạy cảm và chỉ dùng với nội dung đã được sanitizer phù hợp khi sản phẩm thực sự cần HTML do người dùng tạo.

### HTML attribute

Giá trị thuộc tính cũng cần được encode theo quy tắc HTML attribute. Dùng template có auto-escaping và đặt giá trị trong thuộc tính được trích dẫn:

~~~html
<input type="text" value="{{ displayName }}">
~~~

Đoạn template trên chỉ an toàn nếu framework thực sự encode giá trị theo ngữ cảnh thuộc tính và không có bộ lọc raw làm mất bảo vệ. Tránh ghép chuỗi HTML thủ công.

Không đặt dữ liệu không tin cậy vào thuộc tính sự kiện như onclick, onerror hoặc vào các thuộc tính có thể diễn giải thành mã. Cũng cần thận trọng với style, srcdoc và các thuộc tính URL. Việc encode HTML attribute không làm cho một giá trị URL có scheme nguy hiểm trở nên hợp lệ.

### Dùng DOM API

Khi cập nhật giao diện bằng JavaScript, ưu tiên các API tạo phần tử và gán thuộc tính có kiểm soát:

~~~javascript
const item = document.createElement("li");
item.textContent = profile.displayName;
list.appendChild(item);
~~~

Cách này tách dữ liệu khỏi markup. Nếu cần tạo liên kết, hãy kiểm tra URL theo chính sách trước khi gán href; textContent chỉ bảo vệ phần văn bản, không xác nhận đích liên kết là đáng tin cậy.

## 5. JavaScript: tránh biến dữ liệu thành mã

Một lỗi phổ biến là chèn giá trị từ server vào chuỗi JavaScript trong HTML:

~~~javascript
// Không an toàn: dữ liệu được ghép trực tiếp vào mã JavaScript
const displayName = 'SERVER_VALUE';
~~~

Nếu giá trị chứa dấu nháy, ký tự xuống dòng hoặc cấu trúc đặc biệt, nó có thể phá vỡ chuỗi và làm thay đổi mã được thực thi. HTML escaping thông thường cũng không phải JavaScript string encoding.

Giải pháp tốt nhất là không tạo mã từ dữ liệu. Hãy tải dữ liệu qua API JSON rồi gán vào DOM bằng API text:

~~~javascript
const response = await fetch("/api/profile");
const profile = await response.json();

document.querySelector("#name").textContent = profile.displayName;
~~~

Nếu kiến trúc bắt buộc nhúng dữ liệu ban đầu vào trang, dùng cơ chế serialize JSON an toàn cho ngữ cảnh nhúng mà framework cung cấp. Cần xử lý cả chuỗi có thể kết thúc thẻ script, ví dụ chuỗi chứa dấu mở đầu của thẻ đóng script, cùng các ký tự Unicode đặc biệt theo quy tắc của môi trường. Không tự thay thế vài ký tự bằng regex rồi coi đó là serializer an toàn.

Tránh eval, new Function, inline event handler và các API nhận chuỗi rồi diễn giải thành mã. Nếu cần hành vi động, dùng hàm đã định nghĩa trong ứng dụng và truyền dữ liệu như tham số.

## 6. URL: encoding không thay thế kiểm tra đích

URL có nhiều thành phần: scheme, host, port, path, query và fragment. Percent-encoding xử lý cách biểu diễn ký tự trong thành phần URL; nó không quyết định URL đó có được phép sử dụng hay không.

Ví dụ, một URL có thể hợp lệ về cú pháp nhưng sử dụng scheme mà ứng dụng không cho phép. Nếu đặt URL do người dùng cung cấp vào href hoặc dùng làm đích chuyển hướng mà không kiểm tra chính sách, ứng dụng có thể tạo liên kết script hoặc open redirect.

Một quy trình phù hợp gồm:

- Parse URL bằng thư viện URL của nền tảng, không kiểm tra bằng phép nối chuỗi hoặc regex đơn giản.
- Xác định chính sách cho endpoint: chỉ URL tương đối, chỉ HTTPS, hay chỉ các host trong allowlist.
- Kiểm tra scheme, host, port, userinfo và path nếu chính sách yêu cầu.
- Nếu tạo query string, dùng URLSearchParams hoặc API tương đương để encode từng tham số.
- Khi đưa URL đã được chấp nhận vào HTML href, tiếp tục để template/framework encode thuộc tính HTML.

Ví dụ cho trường hợp chỉ cho phép một số host HTTPS:

~~~javascript
const target = new URL(input.returnUrl);

if (
  target.protocol !== "https:" ||
  !allowedHosts.has(target.hostname) ||
  target.username !== "" ||
  target.password !== ""
) {
  throw new Error("Invalid redirect target");
}

link.href = target.href;
link.textContent = "Mở trang được phép";
~~~

Đây là ví dụ chính sách allowlist host. Một ứng dụng có thể cần kiểm soát thêm port, path hoặc cho phép URL tương đối. Nếu chỉ muốn tạo query parameter cho một URL cố định, hãy giữ base URL do server định nghĩa và thêm tham số bằng URLSearchParams thay vì chấp nhận toàn bộ URL từ client.

## 7. JSON: serialize đúng định dạng, rồi bảo vệ nơi tiêu thụ

JSON serializer xử lý dấu nháy, dấu gạch chéo ngược, ký tự điều khiển và cấu trúc JSON. Hãy dùng thư viện chuẩn thay vì nối chuỗi:

~~~javascript
const responseBody = JSON.stringify({
  displayName: profile.displayName,
  description: profile.description
});
~~~

Response API nên khai báo Content-Type phù hợp, thường là application/json; charset=utf-8. Dùng DTO hoặc allowlist field để chỉ trả những thuộc tính được phép công khai. Serializer bảo vệ cấu trúc JSON; nó không tự quyết định người gọi có quyền xem dữ liệu hay không.

Khi client nhận JSON, hãy tiếp tục xử lý từng giá trị theo điểm sử dụng. Đưa displayName vào textContent là phù hợp để hiển thị văn bản. Đưa cùng giá trị vào innerHTML hoặc ghép nó vào mã JavaScript vẫn tạo ra rủi ro.

Đặc biệt, một chuỗi JSON được serialize đúng không mặc nhiên an toàn khi nhúng trực tiếp vào tài liệu HTML trong thẻ script. HTML parser xử lý ranh giới thẻ script trước khi JavaScript parser xử lý nội dung bên trong. Nếu cần nhúng dữ liệu, dùng cơ chế chuyên dụng của framework để serialize an toàn cho ngữ cảnh đó; tốt hơn nữa là tải dữ liệu qua endpoint JSON riêng.

JSON encoding, HTML encoding và JavaScript encoding là các lớp khác nhau. Không dùng tên “JSON escape” như một cách gọi chung cho mọi dạng output encoding.

## 8. SQL, shell và log: mỗi sink cần cơ chế riêng

Không phải mọi điểm sử dụng đều là ngữ cảnh output encoding của trình duyệt. SQL, shell và log có bộ phân tích cú pháp và API riêng. Validation vẫn hữu ích để kiểm tra nghiệp vụ, nhưng cần cơ chế tách dữ liệu khỏi cú pháp tại từng sink.

### SQL

Dữ liệu đã validation vẫn nên được truyền bằng parameterized query hoặc prepared statement:

~~~text
db.execute(
    "SELECT * FROM profiles WHERE profile_id = ?",
    [validatedProfileId]
)
~~~

Tham số giúp database hiểu giá trị là dữ liệu, không phải một phần câu SQL. Không ghép chuỗi request vào câu lệnh. Nếu cần chọn tên cột hoặc chiều sắp xếp, ánh xạ lựa chọn sang danh sách cố định do server định nghĩa vì những định danh này thường không thể bind như value parameter.

### Shell và tiến trình bên ngoài

Tránh gọi shell với command string được ghép từ input. Nếu thực sự cần chạy tiến trình, truyền executable cố định và từng argument riêng qua API của nền tảng, tắt shell, kiểm tra allowlist đối số và giới hạn quyền của tiến trình.

~~~text
run_process(
    executable = FIXED_TOOL_PATH,
    arguments = ["--", validatedObjectKey],
    shell = false
)
~~~

Tắt shell giảm nguy cơ shell command injection nhưng không tự ngăn argument injection. Chương trình đích vẫn có thể hiểu một chuỗi bắt đầu bằng dấu gạch ngang là option. Chỉ dùng dấu phân cách option nếu chương trình hỗ trợ và kiểm tra đối số theo hợp đồng của chính chương trình.

### Log

Dữ liệu request có thể chứa CR/LF, delimiter hoặc chuỗi giả mạo định dạng log. Ghi log có cấu trúc để giá trị được lưu như field dữ liệu thay vì ghép thành một dòng văn bản tự do. Nếu phải ghi chuỗi do người dùng kiểm soát vào log văn bản, biểu diễn an toàn ký tự điều khiển và delimiter.

Đồng thời, không ghi password, token, cookie, authorization header, dữ liệu thanh toán hoặc toàn bộ request body nếu không có nhu cầu được phê duyệt. Che dữ liệu nhạy cảm và giới hạn quyền truy cập, thời hạn lưu log. Validation độ dài không thay thế việc chống log injection hoặc bảo vệ bí mật.

## 9. Dữ liệu tệp và metadata cũng cần bảo vệ ở điểm xuất

Tên file, mô tả file và metadata upload là dữ liệu do client kiểm soát. Validation có thể giới hạn phần mở rộng được hỗ trợ, kích thước, định dạng thực tế và quan hệ với tài nguyên. Những kiểm tra đó không làm tên file an toàn để chèn vào HTML, header HTTP hoặc log.

- Khi hiển thị tên file, dùng HTML text encoding hoặc textContent.
- Khi tạo Content-Disposition, dùng thư viện/framework xử lý header và tên file theo chuẩn; không nối trực tiếp tên client vào header.
- Khi lưu, sinh storage key do server quản lý; không dùng tên file làm đường dẫn hệ thống.
- Khi phân phối file, kiểm tra quyền, dùng Content-Type dựa trên định dạng đã xác minh và cấu hình tải xuống phù hợp.
- Khi ghi log, ghi storage key hoặc mã tài nguyên cần thiết; tránh ghi nội dung file hay tên chưa xử lý nếu không cần.

Một file có thể vượt qua kiểm tra phần mở rộng nhưng nội dung không đúng định dạng; một file đúng định dạng vẫn có thể chứa nội dung chủ động hoặc cấu trúc gây tốn tài nguyên. Kiểm tra file, quét/quarantine và bảo vệ điểm xuất là những kiểm soát bổ sung cho nhau.

## 10. Các cách làm tạo cảm giác an toàn giả

| Cách làm | Vì sao không đủ | Cách xử lý phù hợp |
|---|---|---|
| Chỉ kiểm tra input bằng regex từ chối dấu ngoặc nhọn | Không bao phủ mọi cách biểu diễn, mọi ngữ cảnh hoặc mọi loại injection; có thể từ chối dữ liệu hợp lệ | Validate theo schema/nghiệp vụ và encode tại sink |
| HTML-escape trước khi lưu | Dữ liệu bị gắn với một ngữ cảnh xuất cụ thể và có thể bị encode hai lần hoặc dùng sai ở nơi khác | Lưu giá trị theo mô hình dữ liệu; encode khi xuất |
| Dùng cùng một hàm escape cho HTML, JavaScript và URL | Mỗi parser có quy tắc cú pháp khác nhau | Dùng template/API/encoder đúng ngữ cảnh |
| Serialize JSON rồi ghép vào thẻ script | JSON syntax không xử lý mọi ranh giới của HTML parser | Tránh nhúng; dùng endpoint JSON hoặc serializer chuyên dụng cho HTML |
| Tin rằng dữ liệu từ database đã an toàn | Dữ liệu có thể đến từ API, import, phiên bản cũ hoặc người có quyền ghi | Xem dữ liệu lưu trữ là không tin cậy tại điểm xuất |
| Validate URL chỉ bằng độ dài hoặc regex | Không xác nhận scheme, host, port hoặc chính sách redirect | Parse URL và áp dụng allowlist theo endpoint |
| Sanitize mọi chuỗi bằng cách xóa ký tự đặc biệt | Làm hỏng dữ liệu và không thể bảo vệ tất cả sink | Chỉ sanitize định dạng giàu nội dung khi cần; dùng output encoding cho các trường hợp còn lại |

## 11. Ví dụ review một lỗi XSS lưu trữ

Giả sử người dùng gửi mô tả hồ sơ. Endpoint kiểm tra rằng mô tả là chuỗi và không vượt quá 500 ký tự, sau đó lưu vào database. Trang quản trị đọc mô tả và gán vào innerHTML để hiển thị.

Validation đã xác nhận đúng kiểu và giới hạn độ dài. Tuy nhiên, điểm hiển thị vẫn yêu cầu trình duyệt parse nội dung như HTML. Nếu người dùng lưu một chuỗi được tạo để thay đổi DOM hoặc thực thi mã, payload có thể được kích hoạt khi quản trị viên mở trang. Đây là XSS lưu trữ: dữ liệu được lưu lại và thực thi khi một người khác xem nó.

Cách sửa gồm:

1. Giữ validation để bảo đảm mô tả đúng hợp đồng, ví dụ là chuỗi có độ dài cho phép.
2. Nếu trường chỉ là văn bản, hiển thị bằng textContent hoặc template auto-escape.
3. Nếu sản phẩm thật sự hỗ trợ nội dung HTML giàu định dạng, dùng sanitizer allowlist được duy trì và cấu hình theo đúng tính năng; vẫn kiểm soát các ngữ cảnh xuất khác.
4. Thêm kiểm thử bảo đảm chuỗi chứa ký tự markup được hiển thị như văn bản, không tạo phần tử DOM ngoài ý muốn.
5. Rà soát các trang khác dùng chung trường dữ liệu, gồm trang quản trị, email HTML và bản xem trước.

Không cần loại bỏ mọi ký tự có thể xuất hiện trong markup khỏi một trường văn bản tự do. Cần bảo đảm giao diện hiển thị chúng như dữ liệu. Nếu yêu cầu nghiệp vụ chỉ cho phép một tập ký tự hạn chế thì validation vẫn có thể áp dụng, nhưng không được xem đó là biện pháp thay thế output encoding.

## 12. Checklist cho thiết kế và code review

Khi review một luồng dữ liệu, hãy lần theo giá trị từ request tới từng nơi sử dụng và hỏi:

- [ ] Endpoint có schema, giới hạn kích thước, kiểu, độ dài, miền giá trị và quy tắc nghiệp vụ rõ ràng không?
- [ ] Parser và canonicalization có nhất quán giữa các tầng không? Có giải mã lặp hoặc khác biệt cách diễn giải không?
- [ ] Dữ liệu được lưu theo dạng nghiệp vụ phù hợp, không bị HTML-escape trước khi lưu không?
- [ ] Mọi nơi hiển thị văn bản đều dùng template auto-escape hoặc DOM API như textContent không?
- [ ] Thuộc tính HTML có được encode đúng ngữ cảnh và tránh thuộc tính sự kiện hay ngữ cảnh mã không?
- [ ] URL có được parse và kiểm tra scheme/host/path theo chính sách trước khi dùng không?
- [ ] Dữ liệu JavaScript có được truyền như dữ liệu qua API/JSON thay vì nối vào mã không?
- [ ] JSON được serialize bằng thư viện chuẩn, có Content-Type phù hợp và chỉ chứa field được phép công khai không?
- [ ] SQL dùng parameterized query; shell dùng API truyền argument riêng và allowlist; log dùng structured logging và che bí mật không?
- [ ] Tên file và metadata được xử lý an toàn khi hiển thị, ghi header, lưu trữ và ghi log không?
- [ ] Có kiểm thử ở từng sink, bao gồm dữ liệu hợp lệ chứa ký tự đặc biệt và dữ liệu đến từ nguồn lưu trữ/import không?

Một review tốt không chỉ dừng ở câu hỏi “input đã được validate chưa?”. Hãy hỏi thêm “giá trị này sẽ được parser nào tiêu thụ tiếp theo, và ứng dụng bảo đảm nó vẫn là dữ liệu bằng cách nào?”.

## Kết luận

Validation bảo vệ hợp đồng dữ liệu và quy tắc nghiệp vụ. Output encoding bảo vệ ranh giới giữa dữ liệu và cú pháp tại nơi giá trị được sử dụng. Canonicalization giúp các tầng hiểu cùng một biểu diễn; sanitization chỉ phù hợp khi cần giữ một tập con nội dung có cấu trúc. Hãy kết hợp các biện pháp này theo đúng vai trò, dùng API chuyên dụng tại từng sink và luôn xem dữ liệu lưu trữ là không tin cậy khi xuất ra HTML, JavaScript, URL, JSON, SQL, shell hoặc log.
