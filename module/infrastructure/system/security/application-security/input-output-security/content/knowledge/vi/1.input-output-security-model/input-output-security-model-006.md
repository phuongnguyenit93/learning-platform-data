# Phòng vệ phải bao phủ toàn bộ luồng dữ liệu

## Mục tiêu

Một ứng dụng an toàn phải kiểm soát dữ liệu từ lúc nhận vào, trong suốt quá trình xử lý, cho đến khi gửi ra ngoài hoặc chuyển cho một thành phần khác. Chỉ kiểm tra dữ liệu ở biểu mẫu đầu vào là chưa đủ: dữ liệu có thể đến từ API, tệp tải lên, cơ sở dữ liệu, hàng đợi, cache, dịch vụ bên thứ ba hoặc một tác vụ nội bộ; sau đó lại được đưa vào truy vấn, trang HTML, JavaScript, URL, log, lệnh hệ điều hành hay phản hồi API.

Bài học này giải thích cách phối hợp bốn kỹ thuật có mục đích khác nhau:

- **Input validation** xác định dữ liệu có đúng cấu trúc và quy tắc nghiệp vụ mà ứng dụng chấp nhận hay không.
- **Canonicalization** đưa dữ liệu về dạng biểu diễn chuẩn khi một giá trị có thể được viết theo nhiều cách tương đương.
- **Sanitization** loại bỏ hoặc biến đổi phần nội dung không được phép trong một định dạng cần giữ lại một tập con chức năng, chẳng hạn HTML giàu định dạng.
- **Output encoding** biểu diễn dữ liệu sao cho ký tự đặc biệt không bị trình thông dịch ở đích hiểu thành cú pháp hoặc mã lệnh.

Các kỹ thuật này bổ trợ cho nhau. Không có một hàm “làm sạch” chung nào có thể thay thế tất cả. Biện pháp đúng phụ thuộc vào nguồn dữ liệu, định dạng, điểm sử dụng và ngữ cảnh mà dữ liệu đi vào.

Sau bài học, người học có thể:

1. Nhận diện các ranh giới tin cậy trong luồng dữ liệu.
2. Chọn đúng kỹ thuật giữa validation, canonicalization, sanitization và output encoding.
3. Ngăn injection tại SQL, shell, HTML, JavaScript, URL và API.
4. Xây dựng quy trình xử lý tệp tải lên an toàn.
5. Giảm nguy cơ giả mạo log, lộ bí mật và rò rỉ thông tin qua phản hồi.
6. Thiết kế kiểm thử để xác nhận dữ liệu vẫn an toàn ở mọi điểm sử dụng.

## 1. Luồng dữ liệu và ranh giới tin cậy

Hãy coi dữ liệu là không tin cậy cho đến khi ứng dụng đã phân tích, kiểm tra và áp dụng các quy tắc phù hợp. “Đến từ hệ thống nội bộ” không đồng nghĩa với “an toàn”: một bản ghi trong cơ sở dữ liệu có thể bắt nguồn từ người dùng, một thông điệp trong hàng đợi có thể được tạo bởi dịch vụ đã bị xâm nhập, và dữ liệu cache có thể đã cũ hoặc sai định dạng.

Các nguồn thường gặp gồm:

- Trình duyệt, ứng dụng di động, webhook và API của đối tác.
- Tệp, hình ảnh, tài liệu, kho lưu trữ nén và dữ liệu nhập hàng loạt.
- Cơ sở dữ liệu, cache, hàng đợi, event bus và cấu hình có thể thay đổi.
- Kết quả từ dịch vụ bên thứ ba, công cụ tìm kiếm hoặc hệ thống định danh.
- Dữ liệu do nhân viên nhập qua công cụ quản trị và dữ liệu được xử lý lại từ log.

Một luồng điển hình có thể được mô tả như sau:

    Nguồn dữ liệu
        |
        v
    Phân tích đúng định dạng và giới hạn kích thước
        |
        v
    Chuẩn hóa biểu diễn khi cần
        |
        v
    Kiểm tra cấu trúc, kiểu, miền giá trị và quy tắc nghiệp vụ
        |
        v
    Kiểm tra quyền trên tài nguyên liên quan
        |
        v
    Xử lý bằng API, truy vấn tham số hóa và thao tác an toàn
        |
        +------> Ghi log có cấu trúc, đã loại bỏ dữ liệu nhạy cảm
        |
        v
    Chọn đúng cách mã hóa cho từng đích xuất dữ liệu
        |
        v
    HTML / JavaScript / URL / JSON / tệp / hệ thống khác

Mỗi mũi tên qua ranh giới là một cơ hội để dữ liệu thay đổi hoặc bị diễn giải theo một ngữ cảnh mới. Một trường tên người dùng có thể được hiển thị trên HTML, đưa vào log và gửi qua API. Cùng một giá trị cần được xử lý khác nhau ở từng đích.

Cần phân biệt ba câu hỏi:

- **Dữ liệu có hợp lệ không?** Đây là câu hỏi của validation.
- **Dữ liệu đang ở dạng biểu diễn nào?** Đây là câu hỏi của canonicalization và parsing.
- **Đích sẽ diễn giải dữ liệu như thế nào?** Đây là câu hỏi của output encoding hoặc API an toàn tương ứng.

Quyền truy cập là một kiểm soát riêng. Một ID có đúng định dạng và tồn tại vẫn không có nghĩa người gọi được phép đọc hoặc sửa tài nguyên mang ID đó.

## 2. Bốn kỹ thuật và vai trò của chúng

### 2.1. Input validation: chấp nhận đúng dữ liệu cần thiết

Validation kiểm tra dữ liệu có đáp ứng hợp đồng đầu vào hay không. Hợp đồng nên xác định rõ:

- Kiểu dữ liệu: chuỗi, số nguyên, số thập phân, boolean, ngày giờ, enum hoặc cấu trúc lồng nhau.
- Độ dài tối thiểu và tối đa; giới hạn số phần tử và độ sâu cấu trúc.
- Miền giá trị, đơn vị, độ chính xác và định dạng.
- Quy tắc nghiệp vụ, chẳng hạn ngày kết thúc không trước ngày bắt đầu.
- Trường bắt buộc, trường tùy chọn và cách xử lý trường không được khai báo.

Ưu tiên **allowlist**: chỉ chấp nhận những giá trị hoặc cấu trúc đã biết là hợp lệ. Ví dụ, nếu trạng thái đơn hàng chỉ có các giá trị **pending**, **paid** và **cancelled**, hãy kiểm tra đúng tập giá trị đó thay vì cố gắng chặn một danh sách từ khóa nguy hiểm.

Kiểm tra kiểu và miền giá trị phải được thực hiện sau khi phân tích dữ liệu bằng parser phù hợp. Không nên dựa vào ép kiểu lỏng lẻo, chẳng hạn chấp nhận chuỗi rỗng thành số 0 hoặc chấp nhận phần đầu của chuỗi số rồi bỏ qua phần còn lại.

Validation không phải là biện pháp chống injection đầy đủ. Một chuỗi có thể hoàn toàn hợp lệ theo nghiệp vụ nhưng vẫn nguy hiểm nếu được ghép trực tiếp vào câu SQL, HTML hoặc lệnh shell. Tên hiển thị như O'Connor là dữ liệu hợp lệ; ứng dụng phải dùng truy vấn tham số hóa và mã hóa đầu ra phù hợp thay vì cấm dấu nháy.

Khi đầu vào không hợp lệ, trả lỗi rõ ràng ở mức người dùng cần biết, nhưng không tiết lộ stack trace, câu truy vấn, đường dẫn nội bộ hay cấu hình. Với API, nên dùng cấu trúc lỗi ổn định, mã lỗi phù hợp và thông báo không chứa dữ liệu nhạy cảm.

### 2.2. Canonicalization: thống nhất cách biểu diễn trước khi quyết định

Một giá trị đôi khi có nhiều biểu diễn tương đương. Ví dụ:

- Đường dẫn có thể chứa thành phần dấu chấm hoặc hai dấu chấm, dấu phân cách khác nhau hoặc liên kết tượng trưng.
- URL có thể chứa ký tự percent-encoding.
- Văn bản Unicode có thể biểu diễn cùng một ký tự theo các dạng tổ hợp khác nhau.
- Tên miền có thể có chữ hoa, chữ thường hoặc biểu diễn quốc tế hóa.
- Dữ liệu có thể được mã hóa nhiều lớp bởi các proxy hoặc thành phần trung gian.

Canonicalization chuyển dữ liệu sang dạng chuẩn được định nghĩa cho miền dữ liệu đó. Khi cần, hãy chuẩn hóa trước khi validation, so sánh, kiểm tra quyền hoặc kiểm tra đường dẫn. Nếu kiểm tra một biểu diễn nhưng sau đó thành phần khác giải mã hoặc chuẩn hóa theo cách khác, ứng dụng có thể kiểm tra một giá trị và sử dụng một giá trị khác.

Quy trình an toàn cần có các nguyên tắc:

1. Xác định chính xác định dạng và quy tắc giải mã của giao thức.
2. Phân tích và chuẩn hóa theo một quy tắc nhất quán tại ranh giới phù hợp.
3. Kiểm tra giá trị sau chuẩn hóa.
4. Truyền dạng chuẩn qua các bước tiếp theo; tránh giải mã hoặc chuẩn hóa lặp lại không có chủ đích.
5. Nếu một thành phần phía sau bắt buộc áp dụng quy tắc chuẩn hóa riêng, phải xác nhận hai bên có cùng cách diễn giải.

Không nên chuẩn hóa mọi chuỗi một cách máy móc. Ví dụ, không tự ý thay đổi mật khẩu, token, chữ ký mật mã hoặc dữ liệu nhị phân; thay đổi dù nhỏ có thể làm sai giá trị hoặc phá vỡ xác thực. Chỉ chuẩn hóa khi hợp đồng của kiểu dữ liệu quy định rõ cách làm.

Ví dụ với đường dẫn tệp: kiểm tra chuỗi thô xem có chứa hai dấu chấm rồi cho phép là chưa đủ. Cần phân giải đường dẫn theo quy tắc của hệ điều hành, xác định đường dẫn thực tế sau khi xử lý thành phần tương đối và liên kết tượng trưng, rồi xác nhận kết quả vẫn nằm trong thư mục gốc được phép. Phép so sánh phải tính đến ranh giới thư mục; kiểm tra tiền tố chuỗi đơn giản có thể nhầm thư mục uploads-old là con của uploads.

### 2.3. Sanitization: giữ lại một tập con được phép

Sanitization phù hợp khi sản phẩm cần chấp nhận nội dung có cấu trúc và giữ lại một số chức năng của nội dung đó. Trường hợp điển hình là trình soạn thảo cho phép người dùng gửi HTML có định dạng như đoạn văn, danh sách và liên kết.

Một bộ sanitization HTML an toàn cần:

- Dùng parser HTML thực thụ, không dùng biểu thức chính quy để cố phân tích HTML.
- Allowlist các thẻ, thuộc tính và giao thức URL được phép.
- Loại bỏ thẻ nguy hiểm, thuộc tính sự kiện như handler nhấp chuột và nội dung có thể thực thi.
- Kiểm tra URL trong thuộc tính liên kết và hình ảnh, bao gồm scheme được phép.
- Xử lý đúng cấu trúc lồng nhau, thuộc tính lỗi định dạng và các trường hợp parser tự sửa HTML.
- Dùng thư viện được duy trì, cấu hình rõ ràng và cập nhật khi có bản vá bảo mật.

Sanitization không đồng nghĩa với output encoding. Nếu ứng dụng chỉ cần hiển thị văn bản, hãy giữ nguyên dữ liệu và encode khi đưa vào HTML. Chỉ dùng sanitizer khi thật sự cần cho phép một tập con markup. Sanitizer cũng không thay thế validation về độ dài, quyền sở hữu hay quy tắc nghiệp vụ.

Không nên sanitizer một chuỗi một lần rồi coi chuỗi đó an toàn trong mọi ngữ cảnh. HTML đã được làm sạch vẫn có thể không an toàn khi đưa vào JavaScript, CSS, URL, SQL hoặc shell. Nếu nội dung được biến đổi sau sanitization, cần đánh giá lại vì bước biến đổi có thể tạo ra cấu trúc mới.

### 2.4. Output encoding: bảo vệ theo đúng ngữ cảnh sử dụng

Output encoding chuyển ký tự đặc biệt thành biểu diễn mà parser ở đích hiểu là dữ liệu. Phải chọn encoder theo **ngữ cảnh chính xác tại điểm chèn dữ liệu**. HTML text, thuộc tính HTML, JavaScript, URL và JSON có quy tắc khác nhau.

Mã hóa quá sớm rồi lưu vào cơ sở dữ liệu thường gây double-encoding, làm hỏng hiển thị và khó tái sử dụng dữ liệu. Hãy lưu dữ liệu ở dạng chuẩn của miền nghiệp vụ và encode ngay trước khi đưa vào đích cụ thể.

## 3. Chọn kiểm soát theo ngữ cảnh đầu ra

| Đích sử dụng | Cách xử lý nên dùng | Lỗi cần tránh |
|---|---|---|
| Nội dung văn bản HTML | Template engine có auto-escaping hoặc API DOM như **textContent** | Ghép chuỗi vào **innerHTML** |
| Thuộc tính HTML | Thuộc tính có dấu nháy, encoder dành cho HTML attribute; kiểm tra giá trị thuộc tính | Đưa dữ liệu vào thuộc tính sự kiện hoặc thuộc tính nguy hiểm |
| JavaScript | Tránh nội suy dữ liệu vào mã; truyền dữ liệu bằng JSON serializer hoặc cơ chế an toàn của framework | Ghép chuỗi rồi dùng **eval** hoặc tạo mã động |
| URL | Encode từng thành phần URL; kiểm tra scheme, host và đích được phép | Coi URL-encoding là kiểm tra đích an toàn |
| JSON | Dùng serializer JSON và Content-Type đúng | Tự ghép JSON bằng nối chuỗi |
| SQL | Truy vấn tham số hóa; allowlist cho tên bảng, cột hoặc hướng sắp xếp động | Escape thủ công rồi nối chuỗi truy vấn |
| Shell / tiến trình hệ điều hành | API gọi tiến trình với executable cố định và mảng đối số; tắt shell nếu có thể | Ghép đầu vào vào chuỗi lệnh shell |
| Log | Logger có cấu trúc, giới hạn trường, loại bỏ hoặc che dữ liệu nhạy cảm | Ghi nguyên văn dữ liệu không tin cậy vào dòng log |

### 3.1. HTML: phân biệt nội dung và thuộc tính

Khi hiển thị một tên hoặc bình luận như văn bản, template engine phải encode ký tự đặc biệt theo ngữ cảnh HTML. Với thao tác DOM, ưu tiên gán **textContent** hoặc tạo node văn bản.

Không đưa dữ liệu không tin cậy vào **innerHTML**, **outerHTML**, **document.write**, thuộc tính sự kiện như **onclick**, hoặc nội dung CSS. Nếu sản phẩm phải hiển thị HTML do người dùng tạo, hãy sanitization bằng thư viện chuyên dụng với allowlist phù hợp.

Ví dụ:

    // An toàn cho nội dung văn bản:
    element.textContent = userComment;

    // Rủi ro XSS nếu userComment là dữ liệu không tin cậy:
    element.innerHTML = userComment;

Trong template, cần biết chế độ escape mặc định của framework. Một số cú pháp “raw HTML” hoặc “safe” tắt cơ chế escape; chỉ dùng khi dữ liệu đã được sanitizer đúng cách và phạm vi sử dụng được kiểm soát.

### 3.2. JavaScript: dữ liệu không được trở thành mã

Tránh nhúng trực tiếp chuỗi do người dùng kiểm soát vào đoạn JavaScript. Cách an toàn hơn là truyền dữ liệu dưới dạng JSON qua cơ chế serialization an toàn của framework, hoặc tải từ endpoint JSON rồi parse bằng parser chuẩn.

Không dùng **eval**, **Function**, bộ xử lý template tự tạo mã hoặc các API thực thi chuỗi để xử lý dữ liệu. Nếu một ứng dụng phải nhúng JSON trong tài liệu HTML, cần dùng cơ chế serialize dành riêng cho việc nhúng trong HTML; JSON hợp lệ tự nó không bảo đảm an toàn khi đặt trong thẻ script, vì parser HTML vẫn có quy tắc riêng. Ưu tiên đặt dữ liệu trong phản hồi JSON riêng hoặc dùng hỗ trợ đã được framework kiểm chứng.

### 3.3. URL: encode thành phần và kiểm tra đích

URL-encoding bảo vệ cú pháp của một thành phần URL, chẳng hạn giá trị query parameter hoặc một path segment. Nó không xác nhận URL có trỏ đến nơi đáng tin cậy hay không.

Nếu người dùng cung cấp URL để chuyển hướng, tải tài nguyên hoặc tạo liên kết, cần kiểm tra scheme và host theo chính sách. Ví dụ, nếu chỉ cho phép liên kết HTTPS đến một tập miền đã biết, hãy parse URL bằng thư viện chuẩn, kiểm tra scheme và hostname sau khi parse, rồi mới sử dụng. Khi hiển thị URL trong thuộc tính HTML, vẫn cần xử lý đúng ngữ cảnh thuộc tính HTML.

Không ghép URL bằng cách nối chuỗi tùy tiện. Dùng URL builder để mã hóa riêng từng thành phần và tránh các trường hợp dấu hỏi, dấu và, dấu thăng, dấu phân cách hoặc ký tự Unicode làm thay đổi cấu trúc.

### 3.4. JSON và API: serialize đúng, tiết lộ vừa đủ

Khi trả JSON, dùng serializer của nền tảng và đặt Content-Type là **application/json** cùng charset phù hợp. Không tự nối chuỗi JSON. Client phải parse JSON bằng parser chuẩn và tiếp tục encode dữ liệu theo ngữ cảnh khi hiển thị nó trên giao diện.

API nên kiểm tra schema ở cả request và response tại những ranh giới cần thiết. Với request, giới hạn kích thước body, độ sâu, số phần tử và kiểu dữ liệu; từ chối trường không được phép nếu hợp đồng yêu cầu. Không bind trực tiếp toàn bộ object từ client vào entity hoặc model nhạy cảm: cách đó có thể cho phép sửa các trường như role, ownerId, trạng thái thanh toán hoặc quyền quản trị. Hãy ánh xạ rõ các trường mà endpoint cho phép.

Với response, chỉ trả các trường mà người gọi cần. Không gửi mật khẩu, token, khóa bí mật, dữ liệu cá nhân không cần thiết, thông tin nội bộ hoặc trường debug. Thông báo lỗi cần đủ để client xử lý nhưng không phơi bày truy vấn, stack trace, đường dẫn máy chủ, tên bảng hay cấu hình.

## 4. Ngăn injection tại nơi dữ liệu được diễn giải

Output encoding theo ngữ cảnh là một phần của phòng vệ. Với những hệ thống có ngôn ngữ truy vấn hoặc cú pháp lệnh riêng, hãy dùng API tách dữ liệu khỏi cú pháp.

### 4.1. SQL và truy vấn dữ liệu

Dùng prepared statement hoặc parameterized query cho mọi giá trị. Ví dụ, truy vấn có điều kiện email phải truyền email qua tham số riêng, không ghép email vào chuỗi SQL.

    // Mẫu khái niệm: giá trị được truyền bằng tham số
    db.query(
      "SELECT id, display_name FROM users WHERE email = ?",
      [email]
    );

Tham số hóa thường không áp dụng trực tiếp cho tên bảng, tên cột hoặc từ khóa sắp xếp. Nếu cần chọn cột hoặc hướng sắp xếp động, ánh xạ đầu vào sang danh sách định danh cố định đã được allowlist. Không dùng escape thủ công làm giải pháp thay cho tham số hóa.

### 4.2. Shell và gọi tiến trình

Tránh tạo một chuỗi lệnh từ dữ liệu đầu vào. Ưu tiên API khởi chạy tiến trình nhận executable cố định và mảng đối số riêng biệt, đồng thời tắt chế độ chạy qua shell. Nếu chương trình đích hỗ trợ dấu kết thúc tùy chọn, dùng nó để ngăn một đối số bị diễn giải thành cờ lệnh; vẫn phải kiểm tra đối số theo hợp đồng của chương trình.

Giới hạn quyền của tiến trình, thư mục làm việc, biến môi trường, thời gian chạy và tài nguyên. Không chạy tiến trình với quyền quản trị chỉ vì thao tác đó thuận tiện. Nếu tác vụ có thể được thực hiện bằng thư viện trong ứng dụng, hãy ưu tiên thư viện thay cho lệnh hệ điều hành.

### 4.3. Template, biểu thức và bộ phân tích khác

Bất kỳ nơi nào có interpreter đều có nguy cơ injection: template engine, bộ lọc tìm kiếm, biểu thức, bộ truy vấn NoSQL, LDAP, XPath, bộ phân tích CSV hoặc ngôn ngữ cấu hình. Tìm API tham số hóa hoặc API xây dựng AST an toàn. Nếu phải tạo cú pháp động, allowlist từng thành phần và giữ dữ liệu tách khỏi phần cú pháp.

## 5. Xử lý tệp tải lên như một luồng dữ liệu không tin cậy

Tên tệp và phần mở rộng do client gửi không chứng minh nội dung thật của tệp. Header Content-Type cũng có thể bị giả mạo. Quy trình tải lên nên kết hợp nhiều lớp:

1. **Giới hạn tiếp nhận:** giới hạn tổng kích thước request, kích thước tệp, số tệp, thời gian xử lý và mức sử dụng tài nguyên.
2. **Kiểm tra tên:** tạo tên lưu trữ mới do máy chủ sinh; không dùng nguyên tên client làm đường dẫn. Nếu cần giữ tên hiển thị, lưu riêng như metadata và encode khi hiển thị.
3. **Kiểm tra loại nội dung:** so sánh phần mở rộng được phép, MIME đã phân tích và chữ ký định dạng (magic bytes). Không dựa vào một dấu hiệu duy nhất.
4. **Phân tích an toàn:** dùng parser cập nhật; áp dụng giới hạn cho số trang, kích thước ảnh, số entry, độ sâu thư mục và tỷ lệ giải nén. Cân nhắc tệp nén có thể gây cạn kiệt CPU hoặc bộ nhớ.
5. **Cách ly và quét:** lưu tạm trong vùng cách ly, quét mã độc hoặc dùng quy trình kiểm tra nội dung phù hợp với rủi ro. Chỉ chuyển sang vùng phục vụ sau khi hoàn tất kiểm tra.
6. **Lưu trữ và phân quyền:** lưu ngoài web root hoặc trong object storage riêng; dùng định danh ngẫu nhiên; áp dụng quyền tối thiểu và kiểm tra quyền tải xuống ở mỗi request.
7. **Phục vụ tệp:** đặt Content-Type đúng theo nội dung đã xác minh, cân nhắc Content-Disposition dạng attachment, và bật **X-Content-Type-Options: nosniff** khi phù hợp. Không để trình duyệt tự đoán loại nội dung không đáng tin.

Với hình ảnh, cân nhắc giải mã rồi mã hóa lại sang định dạng được hỗ trợ để loại bỏ metadata hoặc cấu trúc không cần thiết. Với tài liệu phức tạp, có thể cần chuyển đổi trong môi trường cách ly. Quét mã độc không thay thế giới hạn tài nguyên và kiểm soát quyền truy cập.

Khi xử lý đường dẫn, hãy ánh xạ ID tệp sang vị trí lưu trữ do máy chủ quản lý. Không nối trực tiếp đường dẫn do client gửi vào thư mục gốc. Nếu buộc phải nhận đường dẫn tương đối, canonicalize, xác nhận đường dẫn thực tế nằm trong vùng được phép và xem xét liên kết tượng trưng cùng các thay đổi đồng thời.

## 6. Log an toàn và chống rò rỉ dữ liệu

Log thường chứa dữ liệu do người dùng kiểm soát. Nếu ghi nguyên văn, kẻ tấn công có thể chèn ký tự xuống dòng hoặc dấu phân cách để giả mạo sự kiện, làm hỏng cấu trúc log hoặc gây khó khăn cho điều tra.

Nên:

- Dùng logger có cấu trúc với trường riêng, thay vì ghép thông điệp thành một dòng tự do.
- Chuẩn hóa hoặc loại bỏ ký tự điều khiển, CR/LF và dấu phân cách theo định dạng log trước khi ghi trường không tin cậy.
- Giới hạn độ dài trường để tránh log flooding và chi phí lưu trữ bất thường.
- Che hoặc loại bỏ mật khẩu, access token, refresh token, cookie, khóa API, dữ liệu thanh toán và thông tin cá nhân không cần thiết.
- Ghi mã định danh tương quan và sự kiện cần thiết thay vì toàn bộ request hoặc response.
- Phân quyền đọc log, mã hóa nơi lưu trữ khi phù hợp, đặt thời hạn lưu giữ và theo dõi truy cập.
- Bảo đảm dữ liệu log không được tái sử dụng như HTML hoặc câu lệnh mà không qua xử lý theo ngữ cảnh mới.

Không ghi toàn bộ header, body hoặc đối tượng request theo mặc định. Nếu cần lưu payload để điều tra, hãy xác định trường được phép, mục đích, thời hạn và người có quyền truy cập. Tránh đưa bí mật vào thông báo lỗi hoặc telemetry.

## 7. Thiết kế kiểm soát xuyên suốt vòng đời

Một thiết kế tốt gắn kiểm soát với từng ranh giới và điểm sử dụng.

| Giai đoạn | Câu hỏi cần trả lời | Kiểm soát tiêu biểu |
|---|---|---|
| Tiếp nhận | Request có đúng định dạng và nằm trong giới hạn không? | Parser chuẩn, giới hạn body, timeout, schema |
| Chuẩn hóa | Có nhiều biểu diễn cho cùng một giá trị không? | Canonicalization có quy tắc, tránh giải mã lặp |
| Kiểm tra | Giá trị có đúng hợp đồng và quy tắc nghiệp vụ không? | Allowlist, kiểu, độ dài, miền giá trị |
| Phân quyền | Người gọi có quyền trên đối tượng này không? | Authorization ở phía máy chủ, kiểm tra quyền trên từng tài nguyên |
| Xử lý | Dữ liệu có thể bị hiểu thành cú pháp hoặc lệnh không? | API tham số hóa, builder an toàn, đối số tách biệt |
| Lưu trữ | Dữ liệu có được giữ ở dạng phù hợp không? | Lưu giá trị miền nghiệp vụ, kiểm soát truy cập, phân loại dữ liệu |
| Xuất dữ liệu | Đích sẽ diễn giải giá trị theo ngữ cảnh nào? | HTML/attribute/URL/JavaScript encoding hoặc JSON serializer |
| Ghi log | Có nguy cơ giả mạo log hoặc lộ bí mật không? | Log có cấu trúc, giới hạn, redaction và phân quyền |

Một số nguyên tắc kiến trúc giúp giảm lỗi:

- Định nghĩa schema dùng chung nhưng vẫn kiểm tra ở ranh giới tin cậy của từng dịch vụ; không mặc định mọi caller đều đã validation.
- Dùng thư viện và API chuẩn của framework; tránh tự viết encoder, parser hoặc sanitizer.
- Đặt logic encode tại lớp trình bày hoặc adapter đầu ra, sát nơi dữ liệu đi vào parser đích.
- Lưu dữ liệu ở dạng chuẩn của miền nghiệp vụ, không lưu phiên bản đã HTML-encode để dùng lại ở nhiều nơi.
- Giữ phân loại và nguồn gốc dữ liệu khi cần truy vết; một trường đã đi qua database vẫn có thể là dữ liệu không tin cậy.
- Tách thông tin bí mật khỏi dữ liệu hiển thị và log; cấp quyền tối thiểu cho từng thành phần.
- Theo dõi phiên bản thư viện parser, sanitizer, framework và cập nhật bản vá bảo mật.

## 8. Ví dụ tổng hợp: một bình luận người dùng

Giả sử người dùng gửi bình luận qua API. Bình luận được lưu trong cơ sở dữ liệu, hiển thị trên trang web, trả về qua API và ghi một phần vào log kiểm toán.

Quy trình phù hợp:

1. API parse JSON bằng parser chuẩn, giới hạn body và kiểm tra schema: bình luận phải là chuỗi, có giới hạn độ dài và thuộc đúng đối tượng mà người dùng được phép bình luận.
2. Máy chủ kiểm tra quyền tạo bình luận trên đối tượng. Không tin vào userId hoặc ownerId do client tự gửi; lấy danh tính từ phiên hoặc token đã xác thực.
3. Lưu nội dung ở dạng văn bản gốc đã đáp ứng hợp đồng. Không HTML-encode trước khi lưu.
4. Khi hiển thị trên trang, dùng template engine có auto-escaping hoặc DOM **textContent**. Nếu sản phẩm cho phép HTML định dạng, chạy sanitizer chuyên dụng với allowlist rồi vẫn đánh giá cách chèn kết quả vào trang.
5. Khi trả API, serialize object bằng JSON serializer và chỉ trả các trường cần thiết.
6. Khi ghi log, lưu event ID, actor ID, object ID, thời điểm và kết quả. Không ghi toàn bộ nội dung bình luận nếu không cần; giới hạn và xử lý ký tự điều khiển nếu có trường văn bản.

Một chuỗi có thể hợp lệ ở bước 1 nhưng vẫn cần output encoding ở bước 4. Một bình luận đã lưu trong cơ sở dữ liệu vẫn phải được coi là dữ liệu không tin cậy khi hiển thị. Đây là lý do kiểm soát phải bao phủ toàn bộ luồng.

## 9. Những lỗi thiết kế thường gặp

- **Chỉ validate ở giao diện:** client có thể bị bỏ qua hoặc sửa request. Kiểm tra quan trọng phải nằm ở phía máy chủ.
- **Dùng blacklist từ khóa:** danh sách chặn thường thiếu trường hợp và có thể từ chối dữ liệu hợp lệ. Xác định hợp đồng và allowlist giá trị cần thiết.
- **Cho rằng dữ liệu từ database là an toàn:** dữ liệu có thể bắt nguồn từ nguồn bên ngoài hoặc đã bị thay đổi.
- **Dùng một hàm escape cho mọi nơi:** encoder HTML không thay thế encoder URL, JavaScript hay API tham số hóa.
- **Encode trước khi lưu:** gây double-encoding và làm dữ liệu khó tái sử dụng; encode ở điểm xuất.
- **Dùng regex để làm sạch HTML:** HTML là ngôn ngữ có cấu trúc; dùng parser và sanitizer chuyên dụng.
- **Chỉ kiểm tra phần mở rộng tệp:** phần mở rộng và MIME từ client có thể giả mạo; cần kiểm tra nội dung và giới hạn parser.
- **Nối chuỗi tạo SQL hoặc shell:** dữ liệu có thể bị diễn giải thành cú pháp; dùng tham số hoặc API tách đối số.
- **Ghi nguyên request vào log:** có thể lộ token, cookie, dữ liệu cá nhân và cho phép giả mạo dòng log.
- **Kiểm tra trước khi chuẩn hóa:** các biểu diễn khác nhau có thể vượt qua kiểm tra rồi được diễn giải thành cùng một giá trị nguy hiểm ở bước sau.
- **Dùng lại dữ liệu đã encode trong ngữ cảnh khác:** encoding chỉ có ý nghĩa với parser và vị trí cụ thể.

## 10. Kiểm thử và tiêu chí hoàn thành

Kiểm thử nên bao phủ cả đầu vào hợp lệ, đầu vào sai định dạng và dữ liệu có thể làm thay đổi cách parser đích diễn giải nội dung.

Các nhóm kiểm thử cần có:

- **Schema:** thiếu trường, trường thừa, sai kiểu, chuỗi rỗng, giá trị ngoài miền, số quá lớn, mảng quá dài và cấu trúc lồng quá sâu.
- **Canonicalization:** chữ hoa/thường, Unicode tương đương, percent-encoding, dấu phân cách, đường dẫn tương đối, đường dẫn có liên kết tượng trưng và dữ liệu bị mã hóa nhiều lớp.
- **HTML/XSS:** ký tự đặc biệt trong nội dung và thuộc tính, markup sai định dạng, thuộc tính sự kiện, URL không được phép và nội dung HTML được sanitizer xử lý.
- **Injection:** dấu nháy và ký tự cú pháp trong giá trị SQL, tham số lệnh chứa khoảng trắng hoặc dấu gạch đầu dòng, và dữ liệu trong bộ truy vấn động.
- **Tệp:** phần mở rộng và MIME không khớp, chữ ký định dạng sai, kích thước vượt giới hạn, tệp nén bất thường, tên tệp gây nhầm đường dẫn và tệp không được phép.
- **API:** trường nhạy cảm bị gửi từ client, lỗi không rò rỉ stack trace, response không chứa trường nội bộ và Content-Type đúng.
- **Log:** CR/LF, ký tự điều khiển, trường quá dài, token hoặc cookie trong payload và quyền truy cập log.
- **Luồng dữ liệu:** cùng một giá trị đi qua database, cache, hàng đợi và nhiều điểm xuất khác nhau; xác nhận mỗi đích áp dụng đúng kiểm soát của nó.

Khi kiểm thử bảo mật, dùng dữ liệu thử nghiệm trong môi trường được phép và xác nhận cả kết quả lẫn log, phản hồi, dữ liệu lưu trữ. Không chỉ kiểm tra rằng request bị từ chối; cần xác nhận không có tác dụng phụ như ghi một phần dữ liệu, tạo tệp tạm không được dọn hoặc ghi bí mật vào log.

Một luồng dữ liệu có thể xem là được bảo vệ khi:

- Mọi nguồn đầu vào có parser, giới hạn và schema phù hợp.
- Giá trị được canonicalize đúng nơi và không bị diễn giải khác nhau giữa các thành phần.
- Validation và authorization được thực hiện ở phía máy chủ.
- Mọi thao tác truy vấn hoặc gọi tiến trình đều tách dữ liệu khỏi cú pháp.
- Mỗi điểm xuất dùng serializer hoặc encoder đúng ngữ cảnh.
- Nội dung HTML giàu định dạng được sanitizer bằng thư viện chuyên dụng.
- Tệp được xác minh, cách ly, lưu trữ và phục vụ theo chính sách.
- Log có cấu trúc, không cho phép giả mạo và không chứa bí mật không cần thiết.
- Các đường đi qua API, database, cache, queue và dịch vụ bên thứ ba đều được kiểm thử.

Phòng vệ input/output chỉ hiệu quả khi được xem là trách nhiệm xuyên suốt của kiến trúc ứng dụng. Validation xác định dữ liệu nào được chấp nhận; canonicalization thống nhất cách hiểu; sanitization giới hạn nội dung có cấu trúc được phép; output encoding bảo vệ parser tại điểm sử dụng. Kết hợp đúng các lớp này giúp giảm injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu mà vẫn giữ được dữ liệu hợp lệ của nghiệp vụ.
