# Checklist output context và encoder tương ứng

Dữ liệu đã qua validation vẫn có thể gây lỗi hoặc injection khi được đưa vào một nơi có cú pháp riêng. Một chuỗi hợp lệ trong JSON có thể trở thành HTML khi frontend gán vào innerHTML; một giá trị đã HTML-escape vẫn có thể điều khiển URL nếu scheme không được kiểm tra; và một chuỗi đã được làm sạch cho rich text không thể mặc nhiên dùng làm JavaScript, CSS hoặc shell argument.

Vì vậy, output encoding phải được chọn theo **ngữ cảnh chính xác tại điểm sử dụng**. Cần xác định dữ liệu sẽ được diễn giải như HTML text, HTML attribute, URL component, JavaScript data, JSON, CSS, SQL, shell argument hay log field; sau đó dùng serializer, encoder hoặc API có cấu trúc dành cho đích đó. Không có một hàm escape chung bảo vệ mọi ngữ cảnh.

Bài này cung cấp checklist để rà soát các output sink trong ứng dụng, chọn cơ chế xử lý tương ứng, nhận diện cách dùng sai và kiểm thử regression. Phạm vi bao gồm HTML, JavaScript/DOM, URL, JSON, CSS, SQL, shell, log, file output và API response trong quá trình kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng.

## 1. Bắt đầu bằng việc xác định output context

Trước khi chọn encoder, hãy xác định nơi giá trị được tiêu thụ cuối cùng. Cùng một giá trị có thể đi qua nhiều lớp và đổi ngữ cảnh nhiều lần.

| Context | Ví dụ điểm sử dụng | Cơ chế phù hợp |
|---|---|---|
| HTML text node | Tên, mô tả, comment trong trang | Template auto-escaping hoặc HTML text encoding |
| HTML quoted attribute | title, alt, value, data-* | Attribute encoding và luôn quote attribute |
| URL trong HTML | href, src, action | Parse/validate scheme và đích; encode URL component; sau đó attribute encode |
| JavaScript data | Dữ liệu cần dùng trong script | Tránh inline; truyền qua JSON serializer hoặc DOM API |
| DOM text | Thông báo, tên, dữ liệu API | textContent, createTextNode hoặc API DOM an toàn |
| Rich HTML | Nội dung soạn thảo được phép định dạng | HTML sanitizer theo allowlist; render tại đúng HTML context |
| CSS | Giá trị style động | API/style property có kiểu và allowlist giá trị; tránh nối CSS |
| JSON | API response hoặc cấu hình trao đổi | JSON serializer của nền tảng |
| XML | Document hoặc feed XML | XML serializer và XML escaping đúng vị trí |
| CSV/spreadsheet | File xuất bảng tính | CSV serializer và chính sách chống formula injection |
| SQL | Query database | Prepared statement/parameter binding |
| Shell/process | Gọi chương trình bên ngoài | API tạo process với danh sách argument riêng; tránh shell |
| Log/terminal | Log ứng dụng, audit, console | Structured logging, serializer, giới hạn và xử lý control character |

Một điểm sử dụng có thể lồng nhiều context. Ví dụ, URL nằm trong thuộc tính href của HTML cần kiểm tra URL trước, encode thành phần URL nếu có dữ liệu động, rồi attribute-encode toàn bộ giá trị khi render HTML. Chỉ dùng URL encoding không bảo vệ cú pháp attribute; chỉ HTML-escape không chứng minh URL có scheme hoặc host an toàn.

## 2. Phân biệt validation, canonicalization, sanitization và output encoding

Bốn kỹ thuật này có vai trò khác nhau và không thể thay thế nhau.

| Kỹ thuật | Câu hỏi được trả lời | Thời điểm điển hình |
|---|---|---|
| Input validation | Giá trị có đúng schema, kiểu, miền và quy tắc nghiệp vụ không? | Tại ranh giới nhận dữ liệu |
| Canonicalization | Các biểu diễn tương đương có được đưa về dạng thống nhất theo protocol không? | Trước khi so sánh hoặc validation cần dạng chuẩn |
| Sanitization | Có thể loại bỏ hoặc biến đổi nội dung để cho phép một tập chức năng cụ thể không? | Khi nghiệp vụ chủ ý nhận nội dung như rich text |
| Output encoding | Làm sao biểu diễn giá trị để parser của context đích coi nó là dữ liệu thay vì cú pháp? | Ngay tại điểm xuất/điểm sử dụng |

Ví dụ với trường tên hiển thị:

- Validation giới hạn kiểu string, độ dài và ký tự theo yêu cầu nghiệp vụ.
- Canonicalization có thể chuẩn hóa Unicode hoặc khoảng trắng nếu hợp đồng quy định rõ.
- Sanitization không cần thiết nếu tên chỉ được hiển thị như text; không nên xóa ký tự tùy tiện.
- Khi render trong HTML text, template phải HTML-encode giá trị.

Một chuỗi hợp lệ theo schema vẫn có thể chứa dấu nháy, dấu ngoặc nhọn hoặc ký tự đặc biệt. Validation không làm chuỗi tự an toàn trong HTML. Sanitization cho rich text cũng không thay thế output encoding trong attribute hoặc JavaScript. Hãy giữ dữ liệu ở dạng giá trị gốc đã kiểm tra và encode theo nơi dùng; tránh lưu chuỗi đã HTML-escape vào database vì nó có thể bị encode lần hai hoặc được dùng nhầm trong context khác.

## 3. Checklist HTML text và HTML attribute

### HTML text node

Ví dụ dữ liệu được hiển thị giữa hai thẻ:

~~~html
<p class="profile-name">DỮ_LIỆU_TÊN</p>
~~~

Cần kiểm tra:

- Template engine bật auto-escaping theo mặc định cho HTML.
- Không dùng raw HTML, safe string hoặc cơ chế tắt escaping với dữ liệu người dùng.
- Dữ liệu được render thành text node, không tạo element hoặc attribute mới.
- Template được kiểm tra trên trang danh sách, chi tiết, search result, thông báo lỗi và trang quản trị.
- Nội dung được lấy từ database hoặc message vẫn được xem là không tin cậy nếu nguồn ban đầu là người dùng.

Không dùng một thao tác replace ký tự thủ công để thay thế HTML encoder đã được framework kiểm chứng. Nếu framework có chế độ auto-escape phụ thuộc file extension hoặc template mode, test cần xác minh đúng chế độ đang chạy.

### HTML attribute

Ví dụ:

~~~html
<input value="DỮ_LIỆU_TÊN" title="MÔ_TẢ">
~~~

Cần kiểm tra:

- Attribute luôn được quote bằng dấu nháy.
- Dùng template engine có attribute escaping phù hợp.
- Không ghép dữ liệu vào tên attribute, tên event handler hoặc đoạn HTML hoàn chỉnh.
- Không đặt dữ liệu không tin cậy vào các thuộc tính như onclick, onerror hoặc onload.
- Attribute có chứa URL cần bước kiểm tra URL riêng.
- Không tạo attribute không quote để tiết kiệm ký tự; unquoted attribute có quy tắc parser khác.

HTML encoding không ngăn mọi nguy cơ trong thuộc tính có ngữ nghĩa đặc biệt. Ví dụ, href có thể được encode đúng HTML nhưng vẫn chứa scheme không được phép. Hãy phân loại attribute thành text-like, URL-bearing, event/style hoặc các loại đặc biệt trước khi sử dụng.

## 4. Checklist URL và navigation

URL có cấu trúc gồm scheme, authority, host, port, path, query và fragment. Việc encode một thành phần không xác minh đích đến.

### Khi tạo URL từ dữ liệu động

- Parse URL bằng thư viện chuẩn, không tự tách bằng regex.
- Xác định scheme được phép; chỉ chấp nhận các scheme cần cho chức năng.
- Kiểm tra host/origin theo allowlist nếu đích cần cố định.
- Không chấp nhận userinfo hoặc port tùy ý nếu nghiệp vụ không cần.
- Encode từng URL component tại đúng vị trí; không encode toàn bộ URL một cách mù quáng.
- Tránh decode percent-encoding nhiều lần hoặc normalize không nhất quán.
- Kiểm tra redirect URL, callback URL, image proxy, link trong email và form action.
- Chống open redirect bằng cách chọn route nội bộ hoặc allowlist origin; không dựa vào việc URL bắt đầu bằng dấu slash đơn giản nếu parser có thể diễn giải khác.

Các chuỗi kiểm thử có thể gồm scheme lạ, host ngoài allowlist, URL tương đối, protocol-relative URL, userinfo, port, Unicode host, dấu chấm hoặc slash được percent-encode và chuỗi có khoảng trắng đầu/cuối. Expected result phải dựa trên parser và policy của ứng dụng.

### URL component encoding

Khi đặt dữ liệu vào query parameter hoặc path segment, dùng API tạo URL hoặc encode component tương ứng. Không tự nối query bằng dấu & hoặc = từ input. Kiểm tra rằng giá trị sau parse vẫn nằm trong đúng component và không tạo thêm parameter hoặc segment.

### URL trong HTML

Thứ tự kiểm soát thường là:

1. Parse và validate URL/scheme/host theo policy.
2. Encode component URL nếu đang đưa dữ liệu động vào query hoặc path.
3. Đưa URL hoàn chỉnh vào thuộc tính HTML bằng template có attribute escaping.

Không dùng HTML entity encoding như một biện pháp kiểm tra scheme. Không dùng URL encoding để biến một đích nguy hiểm thành đích được phép.

## 5. Checklist JavaScript và DOM

JavaScript là context có nhiều cách diễn giải. Ưu tiên không nhúng dữ liệu không tin cậy vào mã script.

### Phương án ưu tiên

- Lấy dữ liệu qua API và cập nhật DOM bằng textContent hoặc createTextNode.
- Dùng thuộc tính DOM có kiểu thay vì tạo markup bằng nối chuỗi.
- Nếu phải nhúng dữ liệu vào trang, dùng cơ chế serialize an toàn do framework cung cấp; không tự tạo literal JavaScript.
- Không đưa dữ liệu vào tên hàm, biểu thức, event handler, selector hoặc mã được đánh giá động.
- Tránh eval, Function và setTimeout/setInterval dạng chuỗi.
- Không dùng innerHTML, outerHTML, insertAdjacentHTML hoặc document.write với dữ liệu chưa được sanitizer cho đúng mục đích.
- Kiểm tra cả dữ liệu được tải sau trang và dữ liệu lưu trong browser storage.

Ví dụ DOM text an toàn:

~~~javascript
const label = apiResponse.displayName;
document.querySelector("#display-name").textContent = label;
~~~

Ví dụ nguy hiểm:

~~~javascript
const label = apiResponse.displayName;
document.querySelector("#display-name").innerHTML = label;
~~~

Nếu cần render rich text, hãy tạo một pipeline riêng có sanitizer được cấu hình allowlist và kiểm thử phiên bản. Không chuyển chuỗi đã sanitize cho HTML thành JavaScript string hoặc URL mà không xử lý lại theo context mới.

### Dữ liệu JSON được nhúng vào HTML

Một số template đưa dữ liệu JSON vào trang để JavaScript đọc. Dùng helper/framework có cơ chế chống kết thúc script element và xử lý ký tự đặc biệt theo chuẩn của nó. Đừng tự nối JSON vào thẻ script. Cũng đừng giả định rằng JSON serialize an toàn thì mọi vị trí nhúng đều an toàn: HTML parser xử lý thẻ script trước khi JavaScript parser nhận nội dung.

## 6. Checklist JSON và API response

JSON serializer phải chịu trách nhiệm quote chuỗi, escape dấu ngoặc kép, backslash và control character. Không tự tạo JSON bằng nối chuỗi.

Kiểm tra:

- Response luôn dùng serializer của framework hoặc thư viện đã được kiểm chứng.
- Content-Type và charset đúng với hợp đồng.
- Kiểu dữ liệu, trường bắt buộc và trường mở rộng tuân theo schema.
- Số lớn không bị mất chính xác giữa runtime và client.
- Exception message, stack trace, raw input và secret không được đưa vào error object.
- Unknown field không bị chuyển tiếp ngoài ý muốn.
- Response lỗi có mã công khai ổn định, request ID do server sinh và thông điệp đã duyệt.
- JSON được frontend render như dữ liệu; không đưa chuỗi trong JSON vào innerHTML.

Ví dụ tạo JSON an toàn:

~~~javascript
const responseBody = {
  code: "INVALID_REQUEST",
  errors: [{ field: "email", code: "INVALID_FORMAT" }]
};

res.type("application/json").send(JSON.stringify(responseBody));
~~~

Trong framework web, thường nên dùng helper JSON response của framework để thiết lập content type và serializer đúng cách. Ví dụ chỉ minh họa nguyên tắc; không nối giá trị input vào chuỗi JSON.

## 7. Checklist CSS, SVG và rich text

### CSS

Không ghép input vào style block, selector hoặc CSS string. Nếu cần giá trị động, dùng API style property và allowlist theo kiểu:

- Màu sắc: chỉ nhận token màu hoặc định dạng đã kiểm tra.
- Kích thước: parse số và đơn vị trong tập cho phép.
- Vị trí: dùng enum hoặc giá trị thiết kế có giới hạn.
- URL trong CSS: kiểm tra nguồn và scheme theo policy riêng.

Không coi HTML escaping là CSS escaping. Không cho người dùng điều khiển selector hoặc quy tắc CSS hoàn chỉnh nếu chức năng không yêu cầu.

### SVG

SVG có thể chứa markup, liên kết và các tính năng có rủi ro khi hiển thị. Nếu chấp nhận SVG từ người dùng:

- Dùng sanitizer chuyên dụng với allowlist chặt.
- Loại script, event handler, foreignObject và URL scheme không được phép.
- Kiểm tra reference bên ngoài, resource loading và data URL.
- Cân nhắc rasterize hoặc tải xuống như attachment thay vì render inline.
- Phục vụ file từ origin cô lập nếu mô hình ứng dụng yêu cầu.

### Rich text

Chỉ dùng sanitizer khi sản phẩm chủ ý cho phép người dùng định dạng nội dung. Quy định rõ element, attribute, protocol và CSS được phép. Test output sau sanitize trên browser thực tế, kiểm tra cả DOM và request phụ. Cập nhật sanitizer và regression corpus khi nâng cấp thư viện.

## 8. Checklist SQL và shell/process

### SQL

Không có SQL escaping chung đáng tin cậy cho mọi dialect và mọi vị trí. Dùng prepared statement/parameterized query cho giá trị:

~~~python
cursor.execute(
    "SELECT id, display_name FROM users WHERE email = ?",
    (email,),
)
~~~

Tên bảng, tên cột, sort direction hoặc keyword không phải lúc nào cũng bind được như giá trị. Nếu cần chọn động, ánh xạ input qua allowlist cố định sang identifier đã biết. Không ghép trực tiếp chuỗi người dùng vào SQL dù đã qua regex hoặc HTML encoding.

Kiểm tra:

- Dữ liệu có dấu nháy và comment vẫn được coi là giá trị.
- Các trường sort/filter chỉ chọn từ allowlist.
- Kiểu và miền dữ liệu được xác thực trước query.
- Lỗi database không trả query, schema, connection string hoặc host.
- Test dùng database cô lập và fixture giả.

### Shell/process

Ưu tiên API chạy process với executable cố định và danh sách argument riêng:

~~~python
import subprocess

subprocess.run(
    ["/usr/bin/file-inspector", "--", uploaded_path],
    check=True,
    shell=False,
    timeout=10,
)
~~~

Executable và option phải do ứng dụng kiểm soát; input chỉ được đưa vào đúng argument đã định nghĩa. Tùy nền tảng, cần xác minh cách thư viện xử lý option terminator, path và tên file bắt đầu bằng dấu gạch ngang. Tránh gọi shell và ghép lệnh. Nếu không thể tránh shell, cần thiết kế lại hoặc dùng cơ chế quoting theo shell cụ thể cùng kiểm thử chuyên biệt; quoting không thay thế allowlist và giới hạn quyền.

Không dùng HTML/URL encoder cho SQL hoặc shell. Mỗi interpreter có cú pháp riêng; cách tốt nhất là không để dữ liệu quyết định cấu trúc lệnh.

## 9. Checklist log, terminal và telemetry

Log là output context. Dữ liệu không tin cậy có thể giả dòng log bằng CR/LF, phá terminal bằng escape sequence, tạo metric cardinality lớn hoặc làm lộ bí mật.

- Dùng structured logging thay vì ghép chuỗi tự do.
- Ghi các trường đã biết và có kiểu; không dùng raw input làm tên event hoặc metric label.
- Giới hạn độ dài trường và số lượng thuộc tính.
- Escape hoặc loại control character theo định dạng log.
- Che Authorization, Cookie, password, API key, session ID và dữ liệu cá nhân.
- Không ghi toàn bộ request/response body mặc định.
- Không đưa exception message thô vào log nếu có thể chứa input hoặc secret.
- APM/tracing cần cấu hình loại bỏ header và body nhạy cảm.
- Dashboard log phải render dữ liệu bằng text/auto-escaping; không chèn log vào raw HTML.
- Khi xuất log ra CSV hoặc spreadsheet, áp dụng chính sách chống formula injection.

Ví dụ structured log:

~~~javascript
logger.warn({
  event: "request_rejected",
  requestId: trustedRequestId,
  route: "/api/accounts",
  errorCode: "INVALID_REQUEST",
  field: "email"
});
~~~

Không ghi giá trị email sai định dạng nếu không cần. Nếu có lý do điều tra cần một phần dữ liệu, hãy định nghĩa rõ trường, mask, quyền truy cập và thời gian lưu.

## 10. Context lồng nhau và thứ tự encoder

Một output có thể cần nhiều lớp bảo vệ. Xác định đúng thứ tự theo parser sẽ xử lý.

Ví dụ URL nằm trong HTML attribute:

~~~html
<a href="URL_ĐÃ_KIỂM_TRA_VÀ_ATTRIBUTE_ENCODE">Mở trang</a>
~~~

Quy trình:

1. Parse URL bằng thư viện.
2. Kiểm tra scheme, host, port và đích theo allowlist.
3. Encode dữ liệu động trong query/path bằng URL component encoder.
4. Dùng template engine để attribute-encode URL hoàn chỉnh.
5. Browser test xác minh href cuối cùng đúng đích.

Ví dụ JSON nằm trong HTML script element cần dùng helper nhúng JSON an toàn của framework; JSON serializer đơn thuần không nhất thiết xử lý mọi trường hợp parser HTML có thể kết thúc script element.

Không encode quá sớm rồi lưu bản đã encode vào database. Cách đó khiến cùng dữ liệu khó dùng cho nhiều context và có thể gây double encoding. Lưu giá trị chuẩn đã validate; encode ở điểm xuất cuối cùng. Nếu nội dung là rich HTML đã sanitize, đánh dấu và quản lý riêng loại dữ liệu đó, nhưng vẫn không dùng nó trong context khác.

## 11. Bảng chọn encoder nhanh

| Nơi dùng cuối | Dùng | Không dùng thay thế |
|---|---|---|
| HTML text | Auto-escaping / HTML text encoder | URL encoder, SQL escaping |
| HTML attribute | Attribute encoding, quoted attribute | Chỉ HTML text encode hoặc bỏ quote |
| href/src/action | URL parser + scheme/host policy + URL component encoding + attribute encoding | Chỉ URL encode hoặc chỉ HTML encode |
| JavaScript data | JSON serialization an toàn / tránh inline script | Nối chuỗi JavaScript, HTML encode |
| DOM text | textContent/createTextNode | innerHTML với input |
| Rich HTML | Sanitizer allowlist chuyên dụng | Regex xóa tag hoặc output encoder đơn giản |
| CSS value | API style có kiểu + allowlist | HTML encode hoặc ghép CSS |
| JSON | JSON serializer | Tự nối chuỗi |
| XML | XML serializer/encoder | HTML encoder tùy tiện |
| CSV | CSV writer + spreadsheet formula policy | Chỉ quote field theo CSV |
| SQL value | Prepared statement | HTML/URL encoder, nối chuỗi |
| Shell argument | Process API với argv riêng, shell=false | HTML/SQL escaping, shell concatenation |
| Log | Structured logger + redaction/control handling | In raw input hoặc exception |

## 12. Test case chung cho mỗi output sink

Mỗi sink nên có một bộ test chuẩn hóa, sau đó bổ sung case riêng theo context:

- Chuỗi rỗng, null, chuỗi rất dài và Unicode.
- Dấu nháy đơn, dấu nháy kép, backslash, dấu ngoặc nhọn và dấu phân cách.
- CR, LF, tab, NUL và control character.
- Chuỗi có HTML tag, attribute, event-like text và URL scheme lạ.
- Percent-encoding, encoding lặp và ký tự Unicode tương tự.
- Dữ liệu đến từ request trực tiếp, database cũ, message và dịch vụ bên thứ ba.
- Giá trị chứa secret marker giả để xác minh không rò rỉ qua error/log.
- Giá trị hợp lệ sát biên để bảo đảm encoder không làm hỏng nội dung nghiệp vụ.

Kiểm tra cả source output và kết quả sau parser đích. Với HTML, kiểm tra DOM; với URL, parse giá trị cuối cùng; với JSON, parse response và so sánh kiểu; với SQL, xác minh parameter binding; với shell, kiểm tra argv được truyền vào mock process; với log, parse structured event và kiểm tra ký tự điều khiển.

## 13. Ví dụ test cho nhiều context

~~~python
def test_html_output_is_text(page, user_input):
    response = page.post("/profile", data={"displayName": user_input})
    assert response.status_code == 200

    # Browser test cần xác minh nội dung hiển thị như text,
    # không tạo element ngoài dự kiến.
    rendered = page.locator("#display-name")
    assert rendered.count() == 1
    assert rendered.inner_text() == user_input
    assert rendered.locator("*").count() == 0


def test_url_rejects_unapproved_scheme(client):
    response = client.post(
        "/api/redirect-preview",
        json={"next": "javascript:alert(1)"},
    )
    assert response.status_code == 422
    assert response.json["code"] == "INVALID_URL"


def test_json_serializer_preserves_value(client):
    marker = 'quote " slash \\ newline\n unicode é'
    response = client.post("/api/echo", json={"value": marker})

    assert response.status_code == 200
    assert response.json["value"] == marker


def test_error_does_not_echo_secret(client):
    marker = "FAKE_SECRET_MARKER_2b8d"
    response = client.post("/api/operation", json={"value": marker})

    assert response.status_code >= 400
    assert marker not in response.get_data(as_text=True)
~~~

Đây là các ví dụ khái niệm; fixture, API và browser automation cần được điều chỉnh theo ứng dụng. Test HTML cần chạy qua browser hoặc DOM parser phù hợp, không chỉ tìm chuỗi trong response source. Test URL phải kiểm tra giá trị đích sau parse. Test JSON cần xác minh cả kiểu và giá trị. Test error cần kiểm tra header và log ngoài body.

## 14. Checklist code review theo sink

Khi review thay đổi, tìm các API có thể diễn giải dữ liệu theo cú pháp:

| Nhóm | Sink/API cần rà soát |
|---|---|
| HTML/DOM | innerHTML, outerHTML, insertAdjacentHTML, document.write, raw template, dangerouslySetInnerHTML |
| JavaScript | eval, Function, string timer, inline event handler, script concatenation |
| URL | href, src, action, Location, redirect, callback, fetch target |
| CSS | style string, selector concatenation, dynamic stylesheet |
| SQL | query string concatenation, dynamic identifier, raw query |
| Shell | shell command, command string, process spawn option |
| Log | string interpolation, raw exception, request dump, terminal output |
| File | path join với tên client, archive extraction, content disposition |
| API | raw exception, validation input, debug field, internal object serialization |

Với mỗi sink, review phải trả lời:

1. Nguồn dữ liệu là gì và đã được xác thực ở đâu?
2. Context parser cuối cùng là gì?
3. Encoder/serializer/API được chọn có đúng context không?
4. Có bước parse hoặc decode nào sau encode làm thay đổi cách diễn giải không?
5. Có dữ liệu nhạy cảm hoặc input thô đi vào error/log không?
6. Có test chứng minh kết quả cuối cùng tại sink không?

Nếu không xác định được context cuối, chưa thể chọn encoder. Hãy lần theo luồng dữ liệu tới điểm sử dụng thay vì thêm escape function theo phỏng đoán.

## 15. Regression khi thay đổi framework hoặc encoder

Các thay đổi sau cần chạy lại test context tương ứng:

- Nâng cấp template engine hoặc thay đổi chế độ auto-escaping.
- Thay đổi framework frontend, DOM utility hoặc component render rich text.
- Nâng cấp JSON/XML serializer.
- Thay đổi URL parser, router, reverse proxy hoặc redirect middleware.
- Thay đổi sanitizer, allowlist tag/attribute/protocol.
- Thay đổi database driver, query builder hoặc ORM.
- Thay đổi process API, runtime hoặc cách truyền argument.
- Thay đổi logger, APM, tracing hoặc pipeline xuất log.
- Thay đổi CSP, nonce, asset host hoặc third-party integration.

Giữ regression corpus với marker giả, case đã phát hiện, expected output context và phiên bản sửa. Không xóa case cũ chỉ vì implementation đã đổi. Nếu test thất bại, xác định thay đổi nằm ở parser, encoder, sanitizer, template hay sink; không nới allowlist hoặc bỏ assertion để làm pipeline xanh.

## 16. Checklist trước khi phát hành

### Inventory và thiết kế

- [ ] Đã lập danh sách input source và output sink cho route, job, consumer và giao diện.
- [ ] Mỗi sink có context cụ thể và chủ sở hữu.
- [ ] Validation, canonicalization, sanitization và output encoding được phân biệt rõ.
- [ ] Dữ liệu được lưu ở dạng chuẩn; encoding diễn ra tại điểm xuất.
- [ ] Không có encoder chung được dùng thay cho mọi context.

### HTML, JavaScript và URL

- [ ] HTML text dùng auto-escaping; attribute được quote và encode.
- [ ] Không đưa input vào raw HTML hoặc event handler.
- [ ] URL được parse, kiểm tra scheme/host/port và encode từng component.
- [ ] Redirect/callback chỉ tới đích được phép.
- [ ] DOM dùng textContent hoặc API có kiểu; không dùng innerHTML với dữ liệu không tin cậy.
- [ ] Dữ liệu JavaScript không được tạo bằng nối chuỗi.
- [ ] Rich text/SVG dùng sanitizer allowlist chuyên dụng và có regression test.
- [ ] CSS dynamic value có kiểu và allowlist.

### JSON, SQL, shell và log

- [ ] JSON/XML dùng serializer của nền tảng.
- [ ] Error response không phản chiếu input hoặc exception.
- [ ] SQL dùng prepared statement; identifier động qua allowlist.
- [ ] Process dùng argv riêng và executable do ứng dụng kiểm soát; tránh shell.
- [ ] Log dùng structured logging, giới hạn và redaction.
- [ ] CR/LF và control character không thể giả dòng log.
- [ ] APM/tracing/dashboard không thu hoặc render raw secret.

### Kiểm thử và regression

- [ ] Test có chuỗi đặc biệt, Unicode, control character và input sát biên.
- [ ] Browser test kiểm tra DOM cuối cùng và URL đã resolve.
- [ ] API test parse response và kiểm tra schema/kiểu.
- [ ] SQL/shell test dùng fixture, mock hoặc sandbox.
- [ ] File test có path traversal, MIME mismatch và archive boundary.
- [ ] Error/log test dùng marker giả để phát hiện rò rỉ.
- [ ] Regression corpus chạy sau thay đổi framework, serializer, sanitizer hoặc gateway.
- [ ] CI không in payload nhạy cảm khi test thất bại.

Một output sink chỉ được coi là an toàn khi dữ liệu được xử lý theo đúng ngữ cảnh cuối cùng, test xác minh được kết quả sau parser đích và regression được giữ lại qua các lần thay đổi. Checklist này giúp nhóm chọn đúng encoder cho từng context, tránh nhầm lẫn giữa validation và encoding, và duy trì kiểm soát nhất quán từ input đến HTML, JavaScript, URL, JSON, database, shell và log.
