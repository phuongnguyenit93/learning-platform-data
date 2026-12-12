# Dữ liệu không tin cậy có thể đến từ request, database và service khác

Bài học này thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, tập trung vào thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng. Mục tiêu là phân biệt đúng **input validation**, **canonicalization**, **sanitization** và **output encoding** theo ngữ cảnh HTML, JavaScript, URL, JSON, truy vấn cơ sở dữ liệu và shell. Những kiểm soát này giúp ngăn injection, Cross-Site Scripting (XSS), xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log hoặc API.

## 1. Không có nguồn dữ liệu nào tự động trở nên đáng tin

Dữ liệu từ trình duyệt là nguồn không tin cậy dễ nhận ra, nhưng đó không phải nguồn duy nhất. Một ứng dụng thường nhận dữ liệu từ:

- Request: query string, route parameter, header, cookie, form, JSON body, multipart upload và WebSocket message.
- Database: bản ghi do người dùng tạo, dữ liệu nhập từ hệ thống cũ, dữ liệu đã bị sửa, hoặc nội dung được lưu trước khi quy tắc kiểm tra hiện tại tồn tại.
- Service khác: response từ API nội bộ hoặc bên thứ ba, message từ queue, webhook, cache, file import và kết quả từ hệ thống tìm kiếm.
- Môi trường vận hành: tên tệp, biến môi trường, cấu hình do người triển khai cung cấp và dữ liệu được chuyển qua script quản trị.

Dữ liệu trong database vẫn có thể bắt nguồn từ một request độc hại. Service nội bộ đã xác thực cũng có thể gửi dữ liệu sai định dạng, bị lỗi hoặc bị xâm nhập. Vì vậy, **vị trí lưu trữ và danh tính service gửi dữ liệu không thay thế việc kiểm tra dữ liệu tại ranh giới sử dụng**.

Cần xem dữ liệu là không tin cậy cho đến khi ứng dụng đã xác định được cấu trúc, phạm vi và cách sử dụng an toàn của nó. Một giá trị có thể hợp lệ trong một ngữ cảnh nhưng nguy hiểm trong ngữ cảnh khác. Chuỗi tên hiển thị hợp lệ có thể được lưu trong database, nhưng vẫn phải được encode khi đưa vào HTML. Một URL hợp lệ về cú pháp vẫn có thể trỏ tới scheme hoặc host mà ứng dụng không cho phép.

Mô hình cần theo dõi là:

1. **Nguồn (source):** nơi dữ liệu đi vào ứng dụng.
2. **Biến đổi (transformation):** parse, decode, chuẩn hóa, kiểm tra, kết hợp hoặc lưu dữ liệu.
3. **Điểm sử dụng (sink):** nơi dữ liệu được diễn giải như HTML, JavaScript, URL, câu lệnh SQL, lệnh hệ điều hành, tên tệp hoặc nội dung log.

Một lỗi thường xuất hiện khi ứng dụng chỉ kiểm tra source mà bỏ qua sink. Ví dụ, tên hiển thị được kiểm tra khi tạo tài khoản nhưng sau đó lại được lấy từ database và chèn vào trang quản trị bằng một thao tác HTML không an toàn. Đường đi qua database không làm mất khả năng gây XSS của giá trị đó.

## 2. Phân biệt bốn kỹ thuật kiểm soát

Bốn kỹ thuật có mục đích khác nhau và không thể thay thế lẫn nhau.

| Kỹ thuật | Câu hỏi cần trả lời | Cách thực hiện | Không giải quyết được |
|---|---|---|---|
| **Input validation** | Giá trị có đúng kiểu, cấu trúc, độ dài, phạm vi và quy tắc nghiệp vụ không? | Parse theo kiểu mong đợi, allowlist định dạng, giới hạn kích thước và kiểm tra điều kiện nghiệp vụ. | Không làm chuỗi an toàn trong HTML, SQL hoặc shell. |
| **Canonicalization** | Các cách biểu diễn tương đương có được quy về một dạng thống nhất trước khi so sánh hoặc kiểm tra không? | Chuẩn hóa Unicode, giải mã theo đúng giao thức, chuẩn hóa đường dẫn và xử lý chữ hoa/thường theo quy tắc miền dữ liệu. | Không chứng minh dữ liệu hợp lệ và không loại bỏ mọi nội dung nguy hiểm. |
| **Sanitization** | Nếu cần chấp nhận một tập con nội dung, có thể loại bỏ hoặc biến đổi phần nằm ngoài tập con được phép không? | Dùng parser và thư viện sanitizer có allowlist, đặc biệt cho HTML rich text. | Không phải bộ lọc chung cho mọi sink; kết quả an toàn ở HTML không tự động an toàn ở JavaScript hay shell. |
| **Output encoding** | Làm thế nào để dữ liệu được hiểu là dữ liệu trong đúng cú pháp đích, không bị diễn giải thành mã hoặc cấu trúc? | Encode theo đúng ngữ cảnh tại điểm xuất; ưu tiên API hoặc template tự encode. | Không xác thực ý nghĩa nghiệp vụ, không cấp quyền và không thay thế parameterized query. |

### Input validation

Validation kiểm tra dữ liệu có đáp ứng hợp đồng đầu vào hay không. Nên ưu tiên **allowlist**: định nghĩa rõ kiểu, cú pháp và miền giá trị được chấp nhận. Ví dụ:

- Mã quốc gia phải thuộc danh sách mã được hỗ trợ.
- Số lượng phải là số nguyên dương và không vượt giới hạn nghiệp vụ.
- Tên hiển thị phải là chuỗi có độ dài hợp lý và chỉ chứa những ký tự mà sản phẩm cho phép.
- Trường ngày phải parse được thành ngày hợp lệ theo định dạng đã công bố.
- ID phải có đúng kiểu và cấu trúc; sau đó vẫn phải kiểm tra người gọi có quyền truy cập đối tượng đó hay không.

Không nên chỉ tìm một vài chuỗi bị cấm rồi coi phần còn lại là an toàn. Blocklist thường bỏ sót biến thể mã hóa, ký tự Unicode tương tự, cú pháp mới hoặc cách parser diễn giải khác nhau. Validation cũng cần giới hạn kích thước trước khi thực hiện parse tốn tài nguyên.

Kiểm tra kiểu dữ liệu một cách tường minh. Một query parameter có thể xuất hiện nhiều lần và được framework trả về dưới dạng mảng; một trường JSON có thể là object trong khi ứng dụng mong đợi string. Không tự động ép mọi giá trị thành chuỗi rồi tiếp tục xử lý.

### Canonicalization

Canonicalization đưa dữ liệu về dạng chuẩn mà các bước kiểm tra và sử dụng có thể hiểu thống nhất. Nếu các lớp trong hệ thống chuẩn hóa khác nhau, kẻ tấn công có thể lợi dụng sự khác biệt để vượt qua kiểm tra.

Các trường hợp thường gặp:

- **Unicode:** hai chuỗi nhìn giống nhau có thể có cách biểu diễn code point khác nhau. Có thể dùng NFC khi miền dữ liệu cần dạng Unicode thống nhất. NFKC biến đổi mạnh hơn và có thể làm thay đổi ý nghĩa của một số ký tự, vì vậy chỉ dùng khi quy tắc nghiệp vụ cho phép.
- **URL:** framework có thể đã percent-decode path hoặc query trước khi đưa giá trị tới handler. Cần biết rõ lớp nào thực hiện decode và tránh decode lần thứ hai.
- **Đường dẫn tệp:** chuẩn hóa đường dẫn trước khi kiểm tra nó có nằm trong thư mục gốc được phép hay không. Các thành phần như `..`, đường dẫn tuyệt đối, dấu phân cách khác nhau và liên kết tượng trưng cần được xử lý.
- **So sánh định danh:** chỉ chuyển chữ hoa/thường nếu quy tắc của định danh quy định việc so sánh không phân biệt hoa thường. Không tùy tiện biến đổi token, mật khẩu hoặc giá trị opaque.

Nguyên tắc thực tế là xác định rõ dạng chuẩn ở ranh giới giao thức, chuẩn hóa một lần theo quy tắc đã chọn, rồi validation trên dạng chuẩn đó. Tránh chuỗi xử lý trong đó proxy, framework, middleware và ứng dụng decode hoặc normalize cùng một giá trị theo các quy tắc khác nhau. Không normalize mật khẩu, chữ ký, token hay dữ liệu nhị phân trừ khi đặc tả của chúng yêu cầu rõ ràng.

### Sanitization

Sanitization phù hợp khi sản phẩm cần chấp nhận một tập con nội dung có cấu trúc, ví dụ bài viết cho phép một số thẻ HTML định dạng. Hãy dùng thư viện sanitizer dựa trên parser HTML và cấu hình allowlist thẻ, thuộc tính, giao thức URL được phép. Không dùng regex để cố gắng loại bỏ mọi thẻ hoặc chuỗi đáng ngờ: HTML có cú pháp lồng nhau, quy tắc phục hồi lỗi và cách diễn giải riêng của trình duyệt.

Nếu trường chỉ là văn bản thuần, hãy giữ nó là văn bản thuần và dùng output encoding ở nơi hiển thị. Không cần biến đổi nội dung người dùng ngay khi lưu chỉ vì một trang hiện tại sẽ hiển thị nó. Nếu nghiệp vụ thực sự cần rich text, lưu và xử lý nó theo một chính sách sanitizer được xác định rõ; cập nhật thư viện sanitizer và kiểm tra lại khi chính sách thay đổi.

Sanitization chỉ có ý nghĩa trong ngữ cảnh mà thư viện được thiết kế để xử lý. HTML đã sanitize không phải là chuỗi an toàn để nối vào câu lệnh SQL, JavaScript, CSS hoặc shell.

### Output encoding

Output encoding biến dữ liệu thành dạng literal trong cú pháp đích. Phải chọn encoder theo đúng vị trí dữ liệu xuất hiện. Encode HTML text khác encode HTML attribute; encode một URL component khác encode toàn bộ URL. Nếu một giá trị đi qua nhiều ngữ cảnh lồng nhau, cần xử lý từng lớp theo đúng thứ tự hoặc thiết kế lại để tránh lồng ghép.

Ưu tiên template engine có auto-escaping mặc định và API DOM an toàn. Không tự viết hàm escape tổng quát rồi tái sử dụng cho mọi loại output. Cũng không encode nhiều lần một cách mù quáng: double-encoding có thể làm hỏng nội dung, trong khi encode sai lớp vẫn để lại lỗ hổng.

## 3. Quy trình xử lý dữ liệu tại ranh giới ứng dụng

Một luồng xử lý có thể áp dụng cho request, message, file import và response từ service:

1. **Giới hạn tài nguyên sớm:** giới hạn kích thước request/body, số phần tử, độ sâu JSON, kích thước file, thời gian xử lý và số lần thử. Từ chối dữ liệu quá lớn trước khi parse hoặc giải nén tốn tài nguyên.
2. **Parse theo hợp đồng:** dùng parser đúng định dạng, kiểm tra kiểu và từ chối cấu trúc không mong đợi. Không tự diễn giải chuỗi tùy ý thành object hoặc câu lệnh.
3. **Canonicalize khi cần:** chuẩn hóa đúng theo giao thức và miền dữ liệu; tránh decode lặp hoặc chuyển đổi làm thay đổi ý nghĩa.
4. **Validate:** kiểm tra cú pháp, miền giá trị, độ dài, tính nhất quán và quy tắc nghiệp vụ. Trả lỗi đầu vào có cấu trúc, không tiếp tục với giá trị không hợp lệ.
5. **Authorize riêng biệt:** dữ liệu hợp lệ không đồng nghĩa người gọi có quyền thực hiện hành động hoặc truy cập bản ghi. Kiểm tra quyền trên đối tượng và thao tác ở phía server.
6. **Dùng API an toàn tại sink:** parameterized query cho database, API DOM cho trình duyệt, URL builder cho URL và truyền đối số tách biệt cho tiến trình hệ điều hành.
7. **Encode hoặc sanitize đúng ngữ cảnh xuất:** thực hiện gần điểm xuất dữ liệu, nơi đã biết rõ HTML, attribute, JavaScript, URL, JSON hay định dạng khác.
8. **Ghi log có kiểm soát:** chỉ ghi trường cần thiết, dùng logger có cấu trúc, loại bỏ hoặc che dữ liệu bí mật và tránh để dữ liệu đầu vào giả mạo cấu trúc log.

Không phải dữ liệu nào cũng cần tất cả các bước. Ví dụ, một ID nội bộ có thể không cần sanitization HTML; một đoạn rich text có thể cần sanitizer; một giá trị dùng làm tham số SQL cần parameter binding. Chọn kiểm soát theo đường đi thực tế của dữ liệu và điểm sử dụng.

## 4. Chọn biện pháp theo ngữ cảnh output

| Điểm sử dụng | Biện pháp ưu tiên | Lỗi cần tránh |
|---|---|---|
| HTML text node | Template auto-escape hoặc DOM `textContent`. | Gán dữ liệu vào `innerHTML`, `document.write` hoặc template tắt escaping. |
| HTML attribute | Template encoder cho attribute; đặt giá trị trong attribute có dấu nháy và kiểm tra riêng URL nếu là `href`/`src`. | Ghép chuỗi attribute, tạo event handler như `onclick`, đưa dữ liệu vào thuộc tính nguy hiểm. |
| JavaScript | Không nội suy dữ liệu không tin cậy vào mã script; lấy dữ liệu qua JSON endpoint hoặc dùng serializer an toàn cho ngữ cảnh script của HTML. | Chỉ gọi `JSON.stringify` rồi nối trực tiếp vào thẻ `script`; nối chuỗi vào mã hoặc event handler. |
| URL | Dùng URL builder; encode từng path/query component; allowlist scheme và host khi cần. | Encode toàn bộ URL như một component, hoặc chấp nhận `javascript:` và host ngoài chính sách. |
| JSON | Dùng serializer của framework và `Content-Type: application/json`. | Tự nối chuỗi JSON hoặc cho rằng JSON response sẽ an toàn nếu client đưa nó vào HTML bằng `innerHTML`. |
| SQL/NoSQL/LDAP | Prepared statement, query builder hoặc API tham số hóa; allowlist cho tên cột/toán tử động. | Nối dữ liệu vào câu truy vấn hoặc nhận trực tiếp toán tử/field tùy ý từ client. |
| Shell/process | Gọi API thư viện hoặc chạy executable với danh sách đối số tách biệt, không bật shell; allowlist executable và tùy chọn. | Ghép input vào command string hoặc cho rằng tách argv đã ngăn mọi kiểu option injection. |
| CSS/selector | Tránh tạo CSS động từ dữ liệu; nếu cần định danh selector thì dùng API escape dành riêng cho selector. | Dùng HTML encoder hoặc `CSS.escape` như encoder chung cho toàn bộ CSS declaration. |

### HTML và DOM

HTML parser phân biệt text node, attribute, tag, URL attribute và các ngữ cảnh đặc biệt. Khi muốn hiển thị tên, tiêu đề hoặc thông báo do người dùng cung cấp, hãy đặt nó vào text node:

~~~js
nameElement.textContent = profile.displayName;
~~~

Với template engine, giữ auto-escaping bật và không dùng cú pháp “raw HTML” cho dữ liệu thông thường. Tránh các sink như `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` và thuộc tính event handler khi giá trị có thể chịu ảnh hưởng từ người dùng. Nếu cần tạo phần tử, tạo node rồi gán `textContent` và thuộc tính qua API phù hợp.

Nếu chức năng bắt buộc hiển thị rich text, sanitize bằng thư viện HTML chuyên dụng với allowlist hẹp. Ví dụ minh họa với DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href"]
});

richTextContainer.innerHTML = cleanHtml;
~~~

Đây chỉ là cách dùng cho nội dung rich text sau khi đã xác định chính sách. Cần giữ DOMPurify được cập nhật, không tự mở rộng allowlist tùy tiện và kiểm tra chính sách URL của liên kết. Với văn bản thông thường, `textContent` đơn giản và an toàn hơn.

### JavaScript

JavaScript có nhiều vị trí nhúng khác nhau: nội dung script, chuỗi literal, template literal, event handler, thuộc tính DOM và dữ liệu JSON đặt trong HTML. Một chuỗi an toàn ở text node không mặc nhiên an toàn khi đặt vào script.

Thiết kế tốt nhất thường là giữ mã JavaScript tĩnh và lấy dữ liệu bằng API JSON:

~~~js
const response = await fetch("/api/profile");
const profile = await response.json();

nameElement.textContent = profile.displayName;
~~~

Nếu buộc phải nhúng dữ liệu JSON vào HTML, dùng cơ chế serialize chuyên dụng của framework cho ngữ cảnh script. JSON serialization đơn thuần chưa đủ khi kết quả được đặt trong thẻ `script`: chuỗi chứa chuỗi ký tự đóng thẻ như `</script>` vẫn có thể bị HTML parser xử lý trước JavaScript parser. Không tự tạo serializer bằng cách thay thế vài ký tự nếu framework đã có cơ chế được kiểm chứng. Tránh nội suy dữ liệu vào inline script, event handler hoặc `eval`.

### URL

URL có cấu trúc gồm scheme, authority/host, path, query và fragment. Khi đưa dữ liệu vào URL, hãy dùng URL builder thay vì nối chuỗi. Ví dụ:

~~~js
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", searchTerm);
link.href = url.toString();
~~~

`searchParams.set` xử lý encoding cho query component. Nếu dữ liệu cần trở thành một path segment, encode segment đó riêng theo API phù hợp; không encode toàn bộ URL vì sẽ làm hỏng dấu phân cách cấu trúc.

Nếu người dùng được phép cung cấp một URL đích, kiểm tra scheme và host theo chính sách trước khi dùng làm liên kết hoặc redirect:

~~~js
const candidate = new URL(untrustedUrl, trustedBaseUrl);

if (!["https:", "http:"].includes(candidate.protocol)) {
  throw new Error("URL scheme is not allowed");
}

if (!allowedHosts.has(candidate.hostname)) {
  throw new Error("URL host is not allowed");
}
~~~

Chính sách có thể chỉ cho phép HTTPS hoặc một danh sách host cụ thể. Cần cân nhắc redirect nội bộ, hostname dạng IDN, port và quy tắc so sánh host. Không chỉ kiểm tra chuỗi URL bắt đầu bằng `https://`, vì cách kiểm tra chuỗi không tương đương việc parse URL.

### JSON và API response

Khi tạo JSON, dùng serializer của framework:

~~~js
res.status(200).type("application/json").json({
  displayName: profile.displayName
});
~~~

Không ghép chuỗi JSON thủ công. Đặt đúng content type để client hiểu response là JSON. JSON encoding bảo vệ cấu trúc JSON, nhưng không tự bảo vệ khi client lấy một field trong response rồi đưa nó vào `innerHTML`, SQL hoặc shell. Client vẫn phải dùng API phù hợp với sink.

Chỉ trả về những field API cần cung cấp. Dùng response DTO hoặc projection allowlist thay vì serialize nguyên object database. Các field như password hash, reset token, access token, secret nội bộ, ghi chú riêng tư hoặc thông tin vận hành không nên xuất hiện trong response chỉ vì chúng có mặt trong entity. Kiểm tra quyền truy cập trước khi trả dữ liệu và tránh để lỗi API tiết lộ stack trace, câu SQL, đường dẫn máy chủ hoặc cấu hình nội bộ.

### SQL, NoSQL và LDAP

Với SQL, dùng prepared statement hoặc parameterized query để database phân biệt câu lệnh và giá trị:

~~~js
const result = await db.query(
  "SELECT id, display_name FROM users WHERE account_id = ?",
  [accountId]
);
~~~

Cú pháp placeholder tùy driver, nhưng nguyên tắc không đổi: giá trị dữ liệu phải được truyền riêng, không nối vào câu lệnh. Parameter binding thường không áp dụng cho tên bảng, tên cột hoặc từ khóa ORDER BY. Nếu cần lựa chọn động, ánh xạ input vào một allowlist cố định:

~~~js
const sortColumns = {
  createdAt: "created_at",
  displayName: "display_name"
};

const sortColumn = sortColumns[requestedSort] ?? "created_at";
~~~

Chỉ giá trị lấy từ mapping cố định mới được dùng để dựng phần định danh của câu lệnh. Với NoSQL, dùng query API có cấu trúc và không nhận trực tiếp object filter hoặc toán tử do client gửi nếu nghiệp vụ không cho phép. Với LDAP, dùng thư viện escape/filter builder theo đúng cú pháp LDAP thay vì dùng encoder HTML hoặc SQL.

### Shell và tiến trình hệ điều hành

Không ghép dữ liệu người dùng vào một command string rồi chuyển cho shell. Ưu tiên thư viện thực hiện trực tiếp tác vụ. Nếu phải gọi tiến trình, chọn executable cố định và truyền đối số thành từng phần tử:

~~~js
spawn("image-tool", ["--", serverGeneratedPath], {
  shell: false
});
~~~

Tùy chọn `--` chỉ có tác dụng nếu chương trình được gọi hỗ trợ nó. Truyền argv tách biệt giúp tránh shell diễn giải các ký tự như dấu chấm phẩy hoặc pipe, nhưng chưa loại bỏ mọi rủi ro: chương trình đích vẫn có thể hiểu một giá trị bắt đầu bằng dấu gạch ngang là option. Hãy dùng đường dẫn do server tạo, kiểm tra kiểu và phạm vi đối số, allowlist option, và đọc tài liệu của executable. Không cho client lựa chọn tùy ý executable hoặc cờ dòng lệnh.

## 5. Xử lý tệp tải lên và archive

Tên tệp, phần mở rộng, MIME type và nội dung file do client cung cấp đều không đáng tin. Một file có thể khai báo MIME type là ảnh nhưng nội dung không phải ảnh; phần mở rộng có thể bị giả mạo; tên tệp có thể chứa ký tự điều khiển hoặc thành phần đường dẫn.

Một quy trình upload an toàn nên gồm:

1. Giới hạn kích thước request, kích thước file, số file và thời gian xử lý ngay từ đầu.
2. Allowlist loại file mà chức năng thực sự cần hỗ trợ. Kiểm tra phần mở rộng, MIME type và chữ ký nội dung (magic bytes) như các tín hiệu bổ sung; không tin riêng header MIME do client gửi.
3. Parse bằng thư viện phù hợp và được cập nhật. Với ảnh, cân nhắc giải mã rồi mã hóa lại sang định dạng được phép để loại bỏ metadata hoặc cấu trúc bất thường khi nghiệp vụ cho phép.
4. Tạo tên lưu trữ ngẫu nhiên ở server. Giữ tên gốc chỉ như metadata đã được kiểm soát, không dùng trực tiếp làm đường dẫn lưu file.
5. Lưu ngoài web root hoặc trong vùng lưu trữ không thể thực thi. Áp dụng phân quyền truy cập, cách ly/quarantine trước khi xử lý và quét mã độc khi mô hình rủi ro yêu cầu.
6. Khi tải xuống, xác thực quyền, đặt content type phù hợp, ưu tiên `Content-Disposition: attachment` cho loại file không cần hiển thị trực tiếp và bật `X-Content-Type-Options: nosniff` khi phù hợp.

Không ghép tên tệp client gửi vào đường dẫn. Nếu phải làm việc với đường dẫn, resolve nó theo thư mục gốc đã cấu hình rồi kiểm tra đường dẫn kết quả vẫn nằm bên trong thư mục đó. Kiểm tra chuỗi prefix đơn giản có thể sai vì thư mục `/data/uploads-old` cũng bắt đầu bằng `/data/uploads`. Dùng phép tính đường dẫn tương đối và kiểm tra trường hợp đường dẫn tuyệt đối hoặc đi lên thư mục cha. Đồng thời phải xét symlink: kiểm tra lexical path không đủ nếu kẻ tấn công có thể tạo liên kết trỏ ra ngoài thư mục. Có thể dùng tên file do server tạo, thao tác tạo file độc quyền, kiểm tra real path và cô lập quyền ghi để giảm rủi ro này.

Khi giải nén archive, kiểm tra từng entry trước khi ghi. Từ chối đường dẫn tuyệt đối, thành phần đi lên thư mục cha, symlink không được phép và đích nằm ngoài thư mục giải nén. Giới hạn tổng kích thước sau giải nén, số entry, tỷ lệ nén và độ sâu thư mục để chống archive bomb. Không giả định file đã được lưu trong vùng riêng thì nội dung của nó an toàn để parse hoặc hiển thị.

## 6. Log an toàn và chống rò rỉ dữ liệu

Log giúp điều tra sự cố nhưng cũng là một kênh xuất dữ liệu. Một request độc hại có thể chứa ký tự xuống dòng hoặc ký tự điều khiển để làm giả thêm log entry, che giấu dấu vết hoặc phá vỡ công cụ phân tích. Đây là dạng log injection.

Nên dùng structured logger để ghi các field riêng biệt thay vì nối toàn bộ input vào một dòng log tự do. Nếu cần ghi dữ liệu không tin cậy, encode hoặc loại bỏ ký tự điều khiển theo định dạng log và bảo đảm mỗi event vẫn có cấu trúc rõ ràng. Không đưa trực tiếp nội dung request lớn hoặc tùy ý vào thông điệp log.

Tránh ghi các dữ liệu sau trừ khi có yêu cầu vận hành rõ ràng, biện pháp bảo vệ và thời hạn lưu giữ phù hợp:

- Mật khẩu, access token, refresh token, session cookie, API key, private key và header xác thực.
- Dữ liệu thanh toán, thông tin định danh cá nhân hoặc nội dung riêng tư không cần thiết cho điều tra.
- Toàn bộ request/response body có thể chứa bí mật hoặc dữ liệu người dùng.
- Stack trace, câu truy vấn có dữ liệu nhạy cảm, đường dẫn nội bộ hoặc cấu hình secret trong log có thể truy cập rộng.

Dùng request ID hoặc correlation ID để nối các sự kiện mà không phải ghi lại toàn bộ payload. Che hoặc loại bỏ trường nhạy cảm trước khi log; giới hạn quyền đọc log, thời gian lưu và khả năng xuất log sang hệ thống bên ngoài. Redaction cần được thực hiện có chủ đích ở logger hoặc lớp dữ liệu, không chỉ dựa vào việc người phát triển nhớ tránh log.

## 7. Những lỗi thiết kế thường gặp

- **Chỉ validate lúc nhận request:** dữ liệu có thể được import, ghi trực tiếp vào database hoặc gửi từ service khác. Kiểm tra lại hợp đồng ở ranh giới tin cậy và dùng encoder tại sink.
- **Coi dữ liệu trong database là an toàn:** stored XSS thường xảy ra khi nội dung độc hại được lưu trước rồi hiển thị cho người khác. Encode khi render vẫn cần thiết.
- **Dùng một hàm escape cho mọi nơi:** HTML encoding không phải JavaScript encoding, URL encoding, SQL parameterization hay shell escaping.
- **Sanitize bằng regex:** regex không phải parser HTML và khó bao phủ các biến thể cú pháp. Dùng sanitizer chuyên dụng khi cần rich text.
- **Decode hoặc normalize nhiều lần:** các lớp xử lý khác nhau có thể biến một chuỗi tưởng như vô hại thành cấu trúc nguy hiểm sau bước kiểm tra.
- **Nhầm validation với authorization:** ID có định dạng đúng không chứng minh người gọi có quyền đọc hoặc sửa bản ghi mang ID đó.
- **Trả nguyên entity qua API:** response có thể vô tình lộ field nội bộ khi schema database thay đổi. Dùng DTO và allowlist field.
- **Tin tên file hoặc MIME type:** metadata từ client có thể giả mạo; cần kiểm tra nội dung, giới hạn tài nguyên và lưu trữ cách ly.
- **Log nguyên payload để tiện debug:** log có thể trở thành nơi rò rỉ token, dữ liệu cá nhân hoặc nơi chèn dòng giả.
- **Cho rằng tách đối số là đủ cho shell:** chương trình đích vẫn có parser option riêng. Dùng executable cố định, đối số allowlist và thư viện khi có thể.

## 8. Ví dụ ghép các kiểm soát trong một luồng

Giả sử ứng dụng nhận tên hiển thị qua request, lưu vào database và trả về cho trình duyệt. Validation có thể được thực hiện ở đầu vào; parameterized query bảo vệ thao tác database; JSON serializer bảo vệ cấu trúc response; `textContent` giữ tên hiển thị ở dạng văn bản khi render:

~~~js
function parseDisplayName(rawValue) {
  if (typeof rawValue !== "string") {
    throw new Error("displayName must be a string");
  }

  const value = rawValue.normalize("NFC").trim();
  const characterCount = Array.from(value).length;

  if (
    characterCount < 1 ||
    characterCount > 80 ||
    Buffer.byteLength(value, "utf8") > 240
  ) {
    throw new Error("displayName has an invalid length");
  }

  if (!/^[\p{L}\p{M} .'-]+$/u.test(value)) {
    throw new Error("displayName contains unsupported characters");
  }

  return value;
}

const displayName = parseDisplayName(req.body.displayName);

await db.query(
  "UPDATE users SET display_name = ? WHERE id = ?",
  [displayName, authenticatedUser.id]
);

res.status(200).type("application/json").json({
  displayName
});
~~~

Ở client, dù dữ liệu đến từ API nội bộ, vẫn hiển thị như văn bản:

~~~js
const response = await fetch("/api/profile");
const profile = await response.json();

document.querySelector("#display-name").textContent =
  profile.displayName;
~~~

Ví dụ này minh họa các lớp bảo vệ có trách nhiệm riêng. Validation đảm bảo tên phù hợp hợp đồng của trường; NFC tạo dạng Unicode thống nhất theo chính sách; parameter binding tách giá trị khỏi cú pháp SQL; JSON serializer tạo response đúng định dạng; `textContent` ngăn trình duyệt diễn giải tên thành HTML. Nếu cùng tên được dùng trong URL, thuộc tính HTML hoặc log, cần chọn biện pháp tương ứng cho từng ngữ cảnh đó.

## 9. Checklist rà soát khi triển khai

- [ ] Đã liệt kê các nguồn dữ liệu: request, database, service, queue, cache, file và cấu hình.
- [ ] Mỗi trường có hợp đồng kiểu, định dạng, độ dài, phạm vi và quy tắc nghiệp vụ rõ ràng.
- [ ] Giới hạn kích thước và độ phức tạp trước khi parse, giải nén hoặc xử lý tốn tài nguyên.
- [ ] Canonicalization được xác định theo giao thức; không decode hoặc normalize lặp ngoài chủ đích.
- [ ] Validation dùng allowlist phù hợp và không bị nhầm với authorization.
- [ ] SQL/NoSQL/LDAP dùng API tham số hóa hoặc builder; phần định danh động lấy từ allowlist.
- [ ] HTML dùng auto-escaping hoặc DOM API an toàn; rich text đi qua sanitizer chuyên dụng.
- [ ] JavaScript không nội suy trực tiếp dữ liệu không tin cậy vào mã; URL được parse và kiểm tra scheme/host.
- [ ] JSON được serialize bằng framework; API chỉ trả field được phép.
- [ ] Shell không nhận command string ghép từ input; executable và option được kiểm soát.
- [ ] Upload và archive có giới hạn tài nguyên, kiểm tra nội dung, tên lưu trữ do server tạo và vùng lưu trữ an toàn.
- [ ] Log có cấu trúc, chống log injection, loại bỏ secret và giới hạn dữ liệu nhạy cảm.
- [ ] Có kiểm thử cho dữ liệu sai kiểu, vượt giới hạn, Unicode tương đương, dữ liệu mã hóa nhiều lớp, HTML độc hại, URL scheme không được phép, tên file traversal và field nhạy cảm trong API/log.

## 10. Kết luận

An toàn input/output là một chuỗi quyết định tại các ranh giới dữ liệu. Hãy xác định dữ liệu đến từ đâu, parse và canonicalize theo đúng hợp đồng, validate theo allowlist, kiểm tra quyền riêng biệt, dùng API tham số hóa hoặc API cấu trúc tại sink, rồi encode hoặc sanitize theo đúng ngữ cảnh xuất. Dữ liệu đã lưu, dữ liệu từ service nội bộ và dữ liệu đã qua validation vẫn cần được xử lý đúng tại điểm sử dụng. Khi mỗi lớp đảm nhiệm đúng một trách nhiệm, ứng dụng giảm được nguy cơ injection, XSS, xử lý tệp nguy hiểm và rò rỉ thông tin qua log hoặc API.
