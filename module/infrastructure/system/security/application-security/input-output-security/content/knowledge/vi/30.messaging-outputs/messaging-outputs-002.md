# Canonicalization giữa producer và consumer

Trong một hệ thống có nhiều dịch vụ, dữ liệu thường đi qua nhiều producer (thành phần tạo hoặc gửi dữ liệu) và consumer (thành phần nhận, phân tích hoặc sử dụng dữ liệu). Cùng một giá trị có thể được biểu diễn theo nhiều cách: ký tự Unicode dựng sẵn hoặc ký tự kết hợp, dấu phân cách được mã hóa phần trăm trong URL, đường dẫn có dấu chấm lùi, chuỗi JSON có escape, hay tên tệp được truyền qua multipart. Nếu producer, proxy, gateway và consumer diễn giải các biểu diễn đó khác nhau, kiểm tra bảo mật có thể áp dụng lên một giá trị trong khi thao tác thực tế lại dùng một giá trị khác.

Canonicalization là quá trình chuyển một biểu diễn về dạng chuẩn đã được quy ước để các thành phần so sánh và xử lý cùng một ý nghĩa. Trong bảo mật đầu vào và đầu ra, mục tiêu là bảo đảm producer và consumer thống nhất cách hiểu dữ liệu, xác thực đúng giá trị sẽ được sử dụng, rồi mã hóa đầu ra theo đúng ngữ cảnh đích. Canonicalization hỗ trợ phòng chống injection, XSS, path traversal và lỗi phân quyền do khác biệt cách phân tích; bản thân nó không thay thế validation, sanitization, kiểm soát quyền hay output encoding.

## 1. Vì sao producer và consumer phải thống nhất dạng chuẩn?

Giả sử một gateway kiểm tra chuỗi đường dẫn trước khi chuyển tiếp, còn dịch vụ phía sau giải mã URL thêm một lần. Gateway có thể thấy một chuỗi không chứa đoạn hai dấu chấm, trong khi consumer cuối cùng lại nhận được đường dẫn có đoạn lùi. Tương tự, một dịch vụ có thể kiểm tra tên tài khoản ở dạng Unicode NFC nhưng dịch vụ khác so sánh ở dạng chưa chuẩn hóa. Kẻ tấn công khai thác khoảng cách giữa hai cách diễn giải để vượt qua bộ lọc, truy cập nhầm tài nguyên hoặc làm sai lệch dữ liệu.

Những khác biệt thường xuất hiện ở các ranh giới sau:

- **Mã hóa truyền tải:** URL percent-encoding, HTML entities, JSON escapes, Base64, multipart và các lớp mã hóa của giao thức.
- **Bảng ký tự:** UTF-8 so với charset khác, chuỗi Unicode dựng sẵn so với chuỗi có dấu kết hợp, ký tự không hợp lệ hoặc thay thế.
- **Cấu trúc dữ liệu:** JSON có khóa trùng, kiểu dữ liệu không thống nhất, khoảng trắng, số lớn hoặc giá trị null.
- **Đường dẫn và tên tài nguyên:** dấu gạch chéo xuôi/ngược, đoạn dấu chấm đơn hoặc dấu chấm lùi, ký tự phân cách đã mã hóa, liên kết tượng trưng và khác biệt hệ điều hành.
- **Quy tắc của parser:** proxy, WAF, gateway và ứng dụng có thể xử lý header, dấu phân cách hoặc dữ liệu lỗi theo cách khác nhau.

Một nguyên tắc quan trọng là mọi thành phần xử lý cùng một dữ liệu phải có hợp đồng rõ ràng về encoding, charset, parser, quy tắc chuẩn hóa và dạng giá trị được kiểm tra. Không được mặc định dữ liệu đã an toàn chỉ vì nó đến từ một dịch vụ nội bộ hoặc đã qua gateway.

## 2. Phân biệt canonicalization, validation, sanitization và output encoding

Bốn thao tác này có mục tiêu khác nhau và thường phải phối hợp:

| Thao tác | Mục tiêu | Ví dụ | Không giải quyết được |
|---|---|---|---|
| **Canonicalization** | Đưa các biểu diễn tương đương về một dạng chuẩn theo quy tắc đã định. | Chuẩn hóa Unicode NFC cho mã định danh; phân tích URL bằng parser chuẩn; giải quyết đường dẫn sau khi giải mã đúng giao thức. | Không tự chứng minh dữ liệu hợp lệ hoặc vô hại. |
| **Validation** | Kiểm tra giá trị có đúng cấu trúc, kiểu, miền giá trị và quy tắc nghiệp vụ được phép hay không. | Chỉ chấp nhận mã đơn hàng theo mẫu đã công bố; giới hạn kích thước tệp; kiểm tra scheme URL trong allowlist. | Không tự chuyển dữ liệu sang dạng chuẩn; kiểm tra trước canonicalization có thể bỏ sót biểu diễn tương đương. |
| **Sanitization** | Loại bỏ hoặc biến đổi nội dung để chỉ giữ lại tập nội dung được phép trong một mục đích cụ thể. | Dùng HTML sanitizer có allowlist tag, attribute và URL scheme khi cho phép người dùng gửi nội dung HTML định dạng. | Không thay thế validation hoặc encoding; quy tắc tự viết bằng cách xóa vài chuỗi nguy hiểm thường không đủ. |
| **Output encoding** | Mã hóa dữ liệu tại điểm xuất để dữ liệu được hiểu là dữ liệu trong đúng ngữ cảnh, không bị diễn giải thành cú pháp thực thi. | HTML-escape văn bản; dùng serializer JSON; truyền tham số qua API tiến trình thay vì ghép chuỗi shell. | Không sửa được dữ liệu sai nghiệp vụ hoặc quyết định phân quyền sai. |

Thứ tự thường dùng là giải mã theo giao thức, phân tích, canonicalize, validate trên giá trị chuẩn, kiểm tra quyền và xử lý nghiệp vụ. Khi xuất dữ liệu, dùng serializer hoặc output encoding phù hợp với ngữ cảnh đích. Sanitization chỉ được thêm vào khi sản phẩm thực sự cần chấp nhận một loại nội dung có thể hoạt động, chẳng hạn HTML định dạng.

Không nên “làm sạch” mọi dữ liệu ngay khi nhận bằng cách xóa dấu nháy, dấu ngoặc, dấu gạch chéo hoặc từ khóa như script, select, ../. Cách làm này có thể phá dữ liệu hợp lệ, tạo ra một giá trị khác với giá trị người dùng gửi và vẫn bỏ sót các cách biểu diễn khác. Hãy chuẩn hóa theo hợp đồng, xác thực theo allowlist, rồi bảo vệ điểm sử dụng bằng API tham số hóa hoặc encoding theo ngữ cảnh.

## 3. Hợp đồng dữ liệu tại ranh giới producer–consumer

Producer và consumer nên thống nhất tối thiểu các nội dung sau:

1. **Định dạng và phiên bản:** loại nội dung, schema, phiên bản schema và cách xử lý trường không nhận biết.
2. **Encoding và charset:** ví dụ JSON UTF-8; quy định cách xử lý byte hoặc chuỗi không hợp lệ. Không tự đoán charset khi giao thức đã quy định.
3. **Quy tắc giải mã:** lớp nào chịu trách nhiệm giải mã, giải mã thành phần nào và số lần giải mã. Mỗi lớp mã hóa của giao thức được xử lý đúng một lần.
4. **Dạng chuẩn:** trường nào cần Unicode normalization, quy tắc viết hoa/thường, chuẩn hóa URL hoặc đường dẫn, và trường nào phải giữ nguyên byte gốc.
5. **Validation:** kiểu, độ dài, miền giá trị, allowlist, ràng buộc quan hệ và hành vi khi dữ liệu không hợp lệ.
6. **Ngữ nghĩa bảo mật:** danh tính, tenant, chủ sở hữu và quyền truy cập được lấy từ nguồn tin cậy nào; không tin các trường do client tự khai để quyết định quyền.
7. **Lỗi và giới hạn:** từ chối dữ liệu lỗi hoặc mơ hồ, giới hạn kích thước, độ sâu lồng nhau, số phần tử và thời gian phân tích.

Luồng tham chiếu:

~~~mermaid
flowchart TD
    A[Producer tạo dữ liệu có kiểu] --> B[Kiểm tra schema và quy tắc nghiệp vụ]
    B --> C[Chuẩn hóa theo hợp đồng nếu cần]
    C --> D[Serializer và encoding của giao thức]
    D --> E[Transport / gateway]
    E --> F[Consumer kiểm tra giới hạn và Content-Type]
    F --> G[Giải mã đúng một lần và parse]
    G --> H[Canonicalize giá trị theo hợp đồng]
    H --> I[Validate giá trị chuẩn]
    I --> J[Kiểm tra quyền và xử lý nghiệp vụ]
    J --> K[Serializer / output encoding tại sink]
~~~

Producer nên gửi dữ liệu có kiểu bằng serializer đáng tin cậy thay vì tự nối chuỗi JSON, URL hoặc thông điệp. Producer có thể xác thực dữ liệu theo schema để phát hiện lỗi sớm, nhưng consumer vẫn phải kiểm tra độc lập vì dữ liệu qua hàng đợi, cache, tích hợp đối tác hoặc tài khoản dịch vụ có thể bị sửa đổi hay được tạo bởi phiên bản khác.

Consumer cần xác định rõ dữ liệu thô và dữ liệu đã parse. Không truyền cùng một biến qua nhiều lớp với giả định không rõ ràng rằng nó đã được giải mã hoặc chuẩn hóa. Có thể dùng kiểu dữ liệu hoặc tên biến thể hiện trạng thái, chẳng hạn raw_payload, parsed_request và canonical_resource_id, để giảm nguy cơ giải mã hai lần hoặc bỏ qua validation.

Nếu có chữ ký số, MAC, hash hoặc kiểm tra tính toàn vẹn, hai phía phải thống nhất chính xác byte hoặc biểu diễn được ký. Không tự ý chuẩn hóa sau khi xác minh chữ ký rồi coi kết quả vẫn là nội dung đã được ký. Nếu giao thức quy định ký trên dạng canonical, phải dùng cùng thuật toán canonicalization, phiên bản và thứ tự trường ở cả hai phía; nếu giao thức ký trên byte gốc, phải giữ byte gốc cho bước xác minh.

## 4. Quy tắc canonicalization an toàn

### 4.1 Giải mã đúng lớp, đúng một lần

Giải mã phải bám theo định dạng của giao thức và parser được chỉ định. Ví dụ, URL percent-encoding được xử lý bởi URL parser; JSON escapes được xử lý bởi JSON parser; multipart được xử lý bởi parser multipart. Không áp dụng một chuỗi thao tác decode chung cho mọi đầu vào.

- Từ chối chuỗi escape lỗi, byte UTF-8 không hợp lệ hoặc charset không được hỗ trợ nếu ứng dụng không có quy tắc xử lý rõ ràng.
- Không giải mã lặp cho đến khi chuỗi “trông có vẻ đã sạch”. Một lớp percent-encoding có thể trở thành dấu phần trăm sau một lần giải mã; nếu một lớp sau tiếp tục giải mã, ý nghĩa có thể thay đổi.
- Không vừa decode thủ công vừa đưa dữ liệu vào parser vốn đã tự decode cùng lớp.
- Ghi rõ thành phần nào sở hữu trách nhiệm decode. Nếu proxy và ứng dụng cùng decode một trường, kiểm tra cấu hình và hành vi thực tế của cả hai.

### 4.2 Chuẩn hóa trước khi so sánh và xác thực

Khi nhiều biểu diễn có cùng ý nghĩa trong miền dữ liệu, hãy đưa chúng về dạng chuẩn trước khi so sánh, tra cứu hoặc kiểm tra allowlist. Việc chọn quy tắc phải theo ngữ nghĩa của trường:

- Với mã định danh Unicode, có thể quy định NFC để các chuỗi tương đương về mặt chuẩn tắc có cùng biểu diễn. Phải áp dụng cùng quy tắc khi tạo, lưu, tra cứu và so sánh mã định danh.
- Với tên miền, dùng thư viện xử lý IDN và quy tắc DNS phù hợp thay vì tự chuyển từng ký tự.
- Với giá trị enum hoặc mã kỹ thuật, thường nên dùng tập ký tự ASCII và quy tắc chữ hoa/thường rõ ràng.
- Với mật khẩu, khóa mật mã, chữ ký, token opaque hoặc dữ liệu nhị phân, không tự ý trim, đổi chữ hoa/thường hay Unicode-normalize. Những biến đổi này có thể thay đổi chính giá trị bí mật hoặc byte được xác thực.
- Unicode normalization không loại bỏ ký tự đồng hình (homoglyph) và không giải quyết mọi rủi ro giả mạo tên. Nếu tên hiển thị có nguy cơ gây nhầm lẫn, cần chính sách riêng cho việc đăng ký, hiển thị và cảnh báo.

Không nên dùng phép so sánh tiền tố chuỗi đơn giản để kiểm tra hai đường dẫn có cùng thư mục gốc. Ví dụ, C:\data-private có cùng tiền tố văn bản với C:\data, nhưng không phải thư mục con của nó. Hãy dùng API đường dẫn của nền tảng, giải quyết đường dẫn theo đúng quy tắc filesystem rồi kiểm tra quan hệ thư mục.

### 4.3 URL và đường dẫn

URL có nhiều thành phần với quy tắc khác nhau: scheme, host, port, path, query và fragment. Dùng URL parser chuẩn để tách thành phần, sau đó kiểm tra từng thành phần theo mục đích. Không kiểm tra URL bằng vài phép tìm chuỗi như “có bắt đầu bằng https:// hay không”.

- Chỉ cho phép scheme cần thiết, thường là https; từ chối scheme thực thi hoặc không được hỗ trợ như javascript: trong liên kết do người dùng cung cấp.
- So sánh hostname sau khi parser đã xử lý chữ hoa/thường, dấu chấm và IDN theo quy tắc đã chọn. Kiểm tra host chính xác hoặc allowlist, không dùng so khớp hậu tố thiếu ranh giới tên miền.
- Quy định rõ có chấp nhận URL tương đối, user-info, port tùy ý, địa chỉ IP riêng hoặc redirect hay không.
- Không tự giải mã các ký tự phân cách đã percent-encode rồi ghép lại URL bằng nối chuỗi. Ký tự /, ?, # và %2F có thể làm thay đổi cấu trúc nếu các lớp xử lý không thống nhất.
- Với đường dẫn filesystem nhận từ người dùng hoặc archive, parse và giải mã theo định dạng nguồn, loại bỏ đường dẫn tuyệt đối nếu không được phép, resolve đường dẫn dưới thư mục gốc dự kiến, rồi xác nhận kết quả vẫn nằm bên trong thư mục đó.
- Tính đến dấu gạch chéo ngược trên Windows, dấu phân cách của hệ điều hành, ký tự null, liên kết tượng trưng và khác biệt giữa đường dẫn tồn tại với đường dẫn chưa được tạo.

Ví dụ, khi giải nén ZIP, không ghi trực tiếp từng tên entry vào thư mục đích. Với mỗi entry, resolve đường dẫn đích dựa trên thư mục giải nén đã cố định; từ chối entry nếu đường dẫn đã resolve nằm ngoài thư mục đó. Đồng thời giới hạn tổng kích thước sau giải nén, số entry, tỷ lệ nén và độ sâu thư mục để giảm rủi ro archive bomb.

### 4.4 JSON và dữ liệu có cấu trúc

JSON parser phải được cấu hình và dùng nhất quán ở các dịch vụ. Cần từ chối hoặc xử lý theo hợp đồng các trường hợp mơ hồ như khóa trùng, số vượt miền hỗ trợ, độ sâu lồng nhau quá lớn, payload quá lớn và kiểu dữ liệu không đúng schema. Một parser có thể giữ giá trị cuối cùng của khóa trùng trong khi parser khác giữ giá trị đầu tiên; sự khác biệt này có thể ảnh hưởng đến kiểm tra quyền hoặc chữ ký.

Sau khi parse, validate schema và kiểu dữ liệu. Không coi JSON hợp lệ về cú pháp là dữ liệu hợp lệ về nghiệp vụ. Ví dụ, trường role có thể là chuỗi hợp lệ về JSON nhưng consumer không được dùng giá trị do client gửi để tự cấp quyền. Quyền phải được suy ra từ phiên đăng nhập, policy và nguồn dữ liệu tin cậy.

Khi tạo JSON đầu ra, dùng serializer của nền tảng và đặt Content-Type phù hợp, thường là application/json với charset theo hợp đồng. Không tự nối chuỗi JSON hoặc tự thay dấu nháy bằng các chuỗi escape thủ công. Nếu phải nhúng JSON vào tài liệu HTML, cần xử lý riêng ngữ cảnh HTML script-data; serializer JSON đơn thuần không có nghĩa là chuỗi đã an toàn để chèn vào mọi vị trí HTML.

### 4.5 Charset và dữ liệu văn bản

Chốt UTF-8 hoặc charset cụ thể trong hợp đồng API. Kiểm tra Content-Type và charset trước khi parse; không đoán encoding theo nội dung nếu giao thức đã chỉ định. Từ chối byte sequence lỗi khi ứng dụng không có cách diễn giải thống nhất. Tránh tình huống gateway thay ký tự lỗi bằng ký tự thay thế còn consumer lại từ chối hoặc diễn giải khác.

Chuẩn hóa newline hoặc khoảng trắng chỉ khi ngữ nghĩa trường cho phép. Không trim dữ liệu một cách tổng quát: khoảng trắng đầu/cuối có thể có ý nghĩa trong mật khẩu, chữ ký, khóa hoặc nội dung văn bản. Nếu một trường mã định danh được quy định không có khoảng trắng, validation nên từ chối thay vì âm thầm sửa thành một định danh khác.

## 5. Output encoding theo ngữ cảnh sau canonicalization

Canonicalization tạo ra giá trị thống nhất để kiểm tra và xử lý. Khi giá trị đi ra một sink, phải bảo vệ theo cú pháp của sink đó. Một chuỗi đã được canonicalize không mặc nhiên an toàn khi đưa vào HTML, JavaScript, URL, JSON, SQL, shell hoặc log.

| Ngữ cảnh đầu ra | Cách xử lý phù hợp | Cần tránh |
|---|---|---|
| HTML text | Dùng template engine có auto-escape hoặc API đặt text như textContent. | Ghép chuỗi vào innerHTML; tự thay vài ký tự rồi cho rằng đã chống XSS. |
| HTML attribute | Dùng template engine encode attribute; giới hạn tên attribute và giá trị theo thiết kế. | Đặt dữ liệu vào event handler như onclick, onerror hoặc attribute nguy hiểm. |
| URL trong HTML | Parse URL, kiểm tra scheme/host theo allowlist, sau đó encode giá trị khi đặt vào attribute HTML. | Chỉ HTML-escape URL mà không kiểm tra scheme; URL javascript: vẫn là URL có thể nguy hiểm. |
| JavaScript | Tránh nội suy dữ liệu không tin cậy vào mã nguồn. Truyền dữ liệu qua JSON hoặc DOM API; nếu buộc phải nhúng, dùng cơ chế serialize dành riêng cho vị trí nhúng. | Nối chuỗi vào script, event handler hoặc biểu thức JavaScript. |
| JSON response | Dùng JSON serializer và Content-Type chính xác. | Tự dựng JSON bằng nối chuỗi hoặc trả object nội bộ chứa trường bí mật. |
| SQL | Dùng prepared statement hoặc query parameter cho giá trị; allowlist riêng cho tên bảng/cột nếu phải chọn động. | Ghép chuỗi SQL từ input; nghĩ rằng canonicalization có thể thay thế parameterization. |
| Shell / process | Gọi tiến trình bằng API truyền mảng đối số, shell=false hoặc cơ chế tương đương; kiểm soát executable và option. | Ghép input vào command string hoặc gọi shell với dữ liệu không tin cậy. |
| Log | Dùng structured logging, encode trường theo định dạng log và che dữ liệu bí mật. | Ghi trực tiếp CR/LF từ input, token, mật khẩu, cookie hoặc thông tin nhạy cảm. |

Với XSS, cần xác định chính xác dữ liệu được đưa vào HTML text, attribute, URL, JavaScript hay CSS. Mỗi ngữ cảnh có quy tắc encoding riêng; encoding HTML không bảo vệ tự động cho JavaScript hoặc CSS. Nếu sản phẩm cần cho phép HTML do người dùng tạo, hãy dùng sanitizer được duy trì tốt với allowlist tag, attribute và scheme; sau đó vẫn xuất nội dung trong đúng ngữ cảnh. Không tự viết sanitizer bằng regex.

Với shell injection, cách bảo vệ chính là không tạo lệnh bằng cách nối chuỗi. Truyền executable và từng argument riêng qua API tiến trình, giới hạn executable có thể gọi, kiểm tra giá trị theo miền nghiệp vụ và dùng dấu kết thúc option như -- khi chương trình hỗ trợ. Việc quote chuỗi thủ công thường phụ thuộc shell và nền tảng, dễ sai khi đổi môi trường.

Với API, output encoding đúng cú pháp JSON vẫn chưa đủ để ngăn rò rỉ dữ liệu. Hãy tạo response DTO chỉ chứa trường được phép công khai; không serialize trực tiếp entity nội bộ có token, secret, thông tin tenant khác hoặc thuộc tính quản trị. Lỗi trả về client nên có mã lỗi và thông điệp an toàn; stack trace, câu truy vấn và cấu hình nội bộ chỉ đi vào hệ thống quan sát có kiểm soát.

Với log, dùng logger có hỗ trợ trường cấu trúc thay vì ghép dòng log thủ công. Loại bỏ hoặc escape CR/LF theo định dạng log để tránh log injection; che access token, refresh token, cookie, mật khẩu, khóa API và dữ liệu cá nhân theo chính sách. Chỉ log định danh tương quan cần thiết, tránh ghi toàn bộ request body hoặc header nhạy cảm.

## 6. Ví dụ về sai lệch giữa các lớp xử lý

### 6.1 Giải mã URL hai lần

Một đường dẫn được mã hóa phần trăm nhiều lớp có thể thay đổi ý nghĩa qua mỗi lần decode. Nếu gateway decode một lần để kiểm tra nhưng consumer hoặc thư viện phía sau decode thêm lần nữa, allowlist ở gateway không còn đại diện cho giá trị consumer sử dụng.

Biện pháp:

1. Xác định URL parser nào chịu trách nhiệm decode path và ở lớp nào.
2. Không decode path thủ công trước khi đưa vào router hoặc framework đã tự parse.
3. Canonicalize đường dẫn theo cùng quy tắc với thành phần thực hiện truy cập tài nguyên.
4. Kiểm tra quyền trên resource identifier đã chuẩn hóa và dùng chính identifier đó cho thao tác tiếp theo.
5. Từ chối escape lỗi, encoding kép bị cấm hoặc dạng mơ hồ theo hợp đồng.

### 6.2 Unicode có nhiều biểu diễn

Hai chuỗi hiển thị giống nhau có thể khác chuỗi code point. Nếu producer đăng ký tên ở NFC nhưng consumer tìm kiếm bằng chuỗi chưa chuẩn hóa, người dùng có thể gặp hai tài khoản nhìn giống nhau hoặc policy kiểm tra tên không khớp với dữ liệu được lưu.

Biện pháp:

- Chọn normalization form cho đúng loại định danh và ghi trong hợp đồng.
- Áp dụng cùng quy tắc tại thời điểm tạo, cập nhật, lưu trữ và tra cứu.
- Kiểm tra uniqueness trên giá trị chuẩn trong cơ sở dữ liệu, có ràng buộc phù hợp để tránh race condition.
- Không áp dụng quy tắc đó lên mật khẩu hoặc dữ liệu opaque nếu giao thức không quy định.
- Xem xét chính sách chống tên gây nhầm lẫn do ký tự đồng hình ở lớp đăng ký và hiển thị.

### 6.3 Khóa JSON trùng

Một payload có hai trường cùng tên, chẳng hạn hai giá trị tenantId, có thể được các parser xử lý khác nhau. Gateway có thể kiểm tra một giá trị trong khi ứng dụng sử dụng giá trị còn lại.

Biện pháp: dùng parser có khả năng phát hiện duplicate key và từ chối payload mơ hồ; validate schema sau parse; lấy tenant từ danh tính đã xác thực hoặc context tin cậy thay vì tin trường do client cung cấp.

### 6.4 Đường dẫn archive vượt thư mục đích

Tên entry trong archive có thể chứa đường dẫn tuyệt đối, dấu phân cách khác nền tảng hoặc đoạn lùi thư mục. Nếu chỉ nối tên entry vào thư mục đích, thao tác giải nén có thể ghi ra ngoài vùng dự kiến.

Biện pháp: chuẩn hóa theo quy tắc filesystem của máy chạy, resolve đích, kiểm tra quan hệ thư mục bằng API path, từ chối đường dẫn thoát khỏi root, kiểm tra symlink và giới hạn tài nguyên giải nén. Với tệp tải lên thông thường, tạo tên lưu trữ ngẫu nhiên ở phía server và lưu ngoài web root; tên gốc chỉ nên được giữ như metadata đã kiểm soát.

## 7. Xử lý tệp và nội dung không tin cậy

Canonicalization của tên tệp chỉ là một phần của kiểm soát upload. Tên, extension và Content-Type do client gửi đều có thể giả mạo. Consumer nên:

- Giới hạn kích thước request, số tệp, kích thước sau giải nén và thời gian xử lý.
- Tạo tên lưu trữ do server quản lý; không dùng đường dẫn do client cung cấp làm vị trí ghi trực tiếp.
- Kiểm tra extension theo allowlist, kiểm tra MIME và chữ ký nội dung bằng thư viện phù hợp; không dựa vào một tín hiệu duy nhất.
- Parse định dạng bằng thư viện được cập nhật, cô lập xử lý tệp phức tạp và quét malware khi mô hình rủi ro yêu cầu.
- Lưu tệp ngoài web root hoặc vùng không thể thực thi; phục vụ tải xuống qua handler có kiểm soát quyền và Content-Disposition phù hợp.
- Với archive, chặn path traversal, symlink không an toàn, archive bomb và số lượng entry bất thường.
- Không render nội dung tệp tải lên trực tiếp như HTML hoặc SVG hoạt động trong origin tin cậy nếu chưa có chính sách cô lập thích hợp.

Nếu tệp được chuyển qua nhiều dịch vụ, thống nhất checksum trên byte gốc, metadata đã xác thực và trạng thái quét. Không để một dịch vụ kiểm tra một phiên bản tệp trong khi dịch vụ khác xử lý phiên bản đã bị thay thế. Có thể dùng định danh nội dung bất biến hoặc lưu trữ theo content hash, đồng thời kiểm tra quyền truy cập độc lập.

## 8. Các lỗi thiết kế thường gặp

- **Tin producer nội bộ:** bỏ validation ở consumer vì dữ liệu “đã được service khác kiểm tra”. Producer có thể có bug, bị xâm nhập hoặc gửi phiên bản schema cũ.
- **Validate trước khi canonicalize:** kiểm tra một dạng biểu diễn nhưng sử dụng dạng khác sau decode hoặc parse.
- **Decode nhiều lần:** mỗi lớp tự giải mã vì không rõ trách nhiệm, tạo ra khác biệt giữa WAF, gateway và ứng dụng.
- **Chuẩn hóa quá mức:** trim, lowercase hoặc Unicode-normalize mọi trường, làm thay đổi mật khẩu, chữ ký, token hoặc dữ liệu có ý nghĩa chính xác.
- **Dùng regex thay parser:** phân tích URL, HTML, JSON hoặc đường dẫn bằng biểu thức tự viết không tái hiện đầy đủ quy tắc của định dạng.
- **Dùng một encoder cho mọi nơi:** HTML escaping không thay thế JavaScript string encoding, URL validation, JSON serialization hay shell argument handling.
- **Tin Content-Type hoặc extension:** metadata do client khai không chứng minh loại tệp thực tế.
- **Kiểm tra quyền trên giá trị khác giá trị được dùng:** canonicalize sau authorization hoặc dựng lại resource path theo quy tắc khác.
- **Lộ dữ liệu qua lỗi và log:** trả stack trace, ghi secret hoặc ghi input có CR/LF khiến thông tin bị giả mạo hay phát tán.

## 9. Quy trình triển khai và kiểm thử

Khi thiết kế một luồng producer–consumer mới hoặc sửa một luồng hiện có, có thể dùng quy trình sau:

1. **Vẽ đường đi dữ liệu:** liệt kê producer, queue/API, proxy, gateway, parser, consumer và sink cuối cùng.
2. **Đánh dấu ranh giới tin cậy:** xác định nơi dữ liệu có thể bị sửa, nơi danh tính được xác thực và nơi quyền được quyết định.
3. **Viết hợp đồng biểu diễn:** định dạng, charset, parser, schema, quy tắc canonicalization, giới hạn và cách xử lý dữ liệu lỗi.
4. **Chỉ định chủ sở hữu decode:** mỗi lớp encoding được decode một lần tại thành phần đã chọn; tránh xử lý trùng lặp.
5. **Canonicalize rồi validate:** kiểm tra đúng giá trị mà nghiệp vụ và authorization sẽ sử dụng.
6. **Giữ nguyên dữ liệu cần tính toàn vẹn:** xác định byte gốc hoặc canonical representation nào được ký, hash hoặc lưu làm bằng chứng.
7. **Bảo vệ sink:** dùng parameterized query, process API, serializer và output encoding theo ngữ cảnh.
8. **Kiểm tra lỗi và quan sát:** từ chối input mơ hồ, giới hạn tài nguyên, trả lỗi an toàn và log có cấu trúc đã che dữ liệu nhạy cảm.

Bộ kiểm thử nên có cả trường hợp bình thường và trường hợp đối kháng:

- Các biểu diễn percent-encoding đơn, kép, escape lỗi và ký tự phân cách đã mã hóa.
- Unicode NFC/NFD, ký tự kết hợp, ký tự đồng hình, byte UTF-8 lỗi và ký tự null.
- Dấu gạch chéo xuôi/ngược, đường dẫn tuyệt đối, dấu chấm đơn/lùi, symlink và tên tệp có ký tự đặc biệt.
- JSON có khóa trùng, kiểu sai, số ngoài miền, payload quá lớn và nesting quá sâu.
- URL với scheme lạ, hostname đánh lừa, user-info, port, redirect và URL tương đối.
- HTML chứa markup, attribute, event handler, URL nguy hiểm và chuỗi đóng thẻ script khi dữ liệu được nhúng.
- Input có CR/LF, token giả, dữ liệu cá nhân hoặc chuỗi giống lệnh shell.
- Dữ liệu đi qua nhiều phiên bản producer, gateway và consumer để phát hiện khác biệt parser.

Nên có kiểm thử tương thích để cùng một bộ dữ liệu được đưa qua parser và canonicalizer của các thành phần liên quan. Với trường cần chuẩn hóa, kiểm tra tính ổn định của phép chuẩn hóa theo hợp đồng; với trường không được biến đổi, kiểm tra byte hoặc giá trị được giữ nguyên. Đặc biệt, kiểm tra authorization và thao tác cuối cùng dùng cùng một resource identifier đã chuẩn hóa.

## 10. Checklist khi review

- [ ] Producer và consumer thống nhất schema, phiên bản, charset và parser.
- [ ] Trách nhiệm decode của từng lớp được ghi rõ; không decode lặp.
- [ ] Dữ liệu lỗi hoặc mơ hồ bị từ chối theo chính sách nhất quán.
- [ ] Canonicalization chỉ áp dụng cho trường có quy tắc nghiệp vụ rõ ràng.
- [ ] Validation chạy trên giá trị chuẩn và trước khi dùng giá trị đó.
- [ ] Authorization và thao tác tài nguyên dùng cùng một giá trị đã kiểm tra.
- [ ] Chữ ký, hash, token và dữ liệu opaque không bị biến đổi ngoài giao thức.
- [ ] HTML, JavaScript, URL, JSON, SQL và shell được bảo vệ theo đúng ngữ cảnh.
- [ ] Upload và archive có kiểm soát đường dẫn, loại tệp, kích thước và nội dung.
- [ ] API response chỉ chứa trường được phép; log đã che secret và chống log injection.
- [ ] Có test cho encoding kép, Unicode, parser differential và dữ liệu lỗi.

Canonicalization hiệu quả khi nó là một phần được định nghĩa rõ trong hợp đồng dữ liệu từ producer đến consumer. Khi mọi lớp parse cùng một ý nghĩa, xác thực cùng một giá trị và bảo vệ đúng điểm sử dụng, hệ thống giảm được các lỗi injection, XSS, path traversal và rò rỉ dữ liệu phát sinh từ khác biệt biểu diễn.
