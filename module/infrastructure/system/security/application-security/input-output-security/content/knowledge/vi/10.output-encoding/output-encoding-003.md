# Không encode quá sớm rồi lưu dữ liệu đã encode

Output encoding là bước biểu diễn dữ liệu an toàn theo đúng ngữ cảnh nơi ứng dụng sẽ xuất dữ liệu. Một chuỗi có thể cần HTML encoding khi hiển thị trong trang HTML, JSON serialization khi trả về API, URL component encoding khi đưa vào query parameter hoặc cơ chế an toàn khác khi được chuyển tới JavaScript.

Nếu encode quá sớm rồi lưu kết quả đã encode như dữ liệu nghiệp vụ, ứng dụng sẽ gắn dữ liệu với một ngữ cảnh đầu ra chưa chắc đã xảy ra. Khi dữ liệu được dùng ở ngữ cảnh khác, ứng dụng có thể hiển thị sai, encode hai lần, làm hỏng tìm kiếm hoặc vẫn tạo lỗ hổng injection. Cách thiết kế an toàn là giữ dữ liệu ở dạng nghiệp vụ đã được kiểm tra và chuẩn hóa theo yêu cầu của trường; thực hiện encoding tại điểm xuất dữ liệu, ngay trước khi đưa giá trị vào sink cụ thể.

Bài học này giải thích vì sao không nên lưu dữ liệu đã HTML/JavaScript/URL encode, cách phân biệt validation, canonicalization, sanitization và output encoding, cùng quy trình xử lý dữ liệu qua database, API, template, JavaScript và log.

## 1. Phân biệt dữ liệu nghiệp vụ với biểu diễn đầu ra

Giả sử người dùng nhập tên hiển thị:

~~~text
Mia & Sons <Support>
~~~

Đây là dữ liệu văn bản mà ứng dụng cần lưu và xử lý. Khi hiển thị trong HTML text node, các ký tự đặc biệt cần được biểu diễn an toàn để trình duyệt không hiểu chúng là markup. Một template engine có auto-escaping có thể xuất thành:

~~~html
<p>Mia &amp; Sons &lt;Support&gt;</p>
~~~

Giá trị trong database vẫn nên là chuỗi nghiệp vụ ban đầu, sau khi đã qua các kiểm tra và chuẩn hóa phù hợp. Nếu ứng dụng lưu trực tiếp chuỗi HTML-encoded, những nơi khác có thể nhận được dữ liệu chứa các entity như **&amp;** và **&lt;** thay vì ký tự mà người dùng đã nhập.

Cần phân biệt ba lớp:

| Lớp | Mục đích | Ví dụ |
|---|---|---|
| Dữ liệu đầu vào | Giá trị do người dùng hoặc hệ thống bên ngoài gửi | Tên hiển thị, ghi chú, từ khóa tìm kiếm |
| Dữ liệu nghiệp vụ đã kiểm tra | Giá trị được parse, validation và canonicalization theo hợp đồng trường | Tên đã kiểm tra độ dài; mã định danh được chuẩn hóa theo chính sách |
| Biểu diễn đầu ra | Dạng an toàn cho một sink cụ thể | HTML text encoding, URL component encoding, JSON serialization |

Output encoding là thuộc tính của thao tác xuất dữ liệu và ngữ cảnh đích. Nó không phải thuộc tính chung của bản ghi trong database.

Ví dụ, cùng một giá trị tên hiển thị có thể được dùng ở nhiều nơi:

- HTML page: cần encoding phù hợp với HTML text hoặc attribute.
- JSON API: cần JSON serializer.
- URL tìm kiếm: cần encode query component khi tạo URL.
- Log: cần logger có cấu trúc và xử lý ký tự điều khiển theo định dạng log.
- Email text: có thể cần xử lý riêng theo định dạng MIME hoặc HTML email.

Không có một chuỗi đã encode duy nhất có thể an toàn cho tất cả các ngữ cảnh trên.

## 2. Vì sao encode quá sớm gây lỗi?

### Double encoding

Khi dữ liệu đã được encode cho HTML rồi lại đi qua template engine có auto-escaping, dấu ampersand trong entity có thể bị encode lần nữa.

Ví dụ:

| Giai đoạn | Giá trị |
|---|---|
| Người dùng nhập | A & B |
| HTML encoding lần đầu | A &amp; B |
| Lưu chuỗi đã encode | A &amp; B |
| Template engine encode lần nữa | A &amp;amp; B |
| Trình duyệt hiển thị | A &amp; B |

Người dùng nhìn thấy entity thay vì ký tự ampersand ban đầu. Đây là lỗi double encoding. Nếu ứng dụng khắc phục bằng cách decode entity tùy tiện trước khi hiển thị, việc giải mã có thể làm dữ liệu thay đổi ngoài ý muốn và tạo thêm một điểm xử lý không nhất quán.

### Một biểu diễn không phù hợp cho ngữ cảnh khác

HTML encoding không phải JavaScript encoding. Ví dụ, **&quot;** là một HTML character reference, không phải cách escape dấu nháy kép cho mọi vị trí trong JavaScript.

URL encoding cũng không phải HTML attribute encoding. Một chuỗi query component được percent-encode vẫn có thể cần HTML attribute encoding nếu toàn bộ URL được đặt vào thuộc tính href.

JSON serialization không tự động làm chuỗi an toàn cho mọi vị trí trong HTML. Một JSON string có thể hợp lệ theo cú pháp JSON nhưng khi được nhúng trực tiếp trong phần tử script, HTML parser vẫn có quy tắc xử lý riêng đối với thẻ kết thúc script.

### Hỏng tìm kiếm, so sánh và dữ liệu tích hợp

Dữ liệu đã encode có thể làm thay đổi:

- Tìm kiếm toàn văn và phép so sánh chuỗi.
- Quy tắc uniqueness hoặc khóa tra cứu.
- Báo cáo, export và tích hợp API.
- Việc đối chiếu dữ liệu giữa các dịch vụ.
- Quy trình xử lý hoặc hiển thị ở client khác.

Ví dụ, nếu database lưu **Tom &amp; Jerry**, một API khác có thể serialize chuỗi đó thành JSON. Client hiển thị JSON string như văn bản sẽ thấy nguyên entity. Nếu client lại decode entity, mỗi ứng dụng tích hợp phải tự suy đoán dữ liệu đang ở dạng gốc hay dạng đã encode.

### Tạo cảm giác an toàn sai

Encoding chỉ bảo vệ một ngữ cảnh cụ thể. Lưu một chuỗi đã HTML-encode không làm nó an toàn khi dùng trong SQL, shell, URL redirect hoặc JavaScript. Dữ liệu vẫn cần được dùng qua API an toàn tương ứng.

Ví dụ, HTML encoding không thay thế prepared statement. Nó cũng không thay thế kiểm tra scheme và host của URL điều hướng. Không dùng output encoding làm cơ chế validation hoặc authorization.

## 3. Luồng xử lý nên giữ dữ liệu ở dạng nghiệp vụ

Một luồng thông thường:

~~~text
Input không tin cậy
       |
       v
Parse và giới hạn tài nguyên
       |
       v
Canonicalization theo chính sách trường
       |
       v
Validation cú pháp / ngữ nghĩa trên dạng canonical
       |
       v
Lưu dữ liệu nghiệp vụ
       |
       +--------------------+
       |                    |
       v                    v
    HTML view             JSON API
       |                    |
       v                    v
HTML context encoder    JSON serializer
       |                    |
       v                    v
HTML sink              API response
~~~

Điểm quan trọng:

1. Parse, giới hạn tài nguyên và kiểm tra cấu trúc đầu vào.
2. Canonicalization đưa các biểu diễn tương đương về dạng chuẩn khi nghiệp vụ yêu cầu.
3. Validation cú pháp và ngữ nghĩa được áp dụng trên giá trị mà ứng dụng sẽ thực sự sử dụng.
4. Dữ liệu nghiệp vụ được lưu ở dạng phù hợp với domain model.
5. Mỗi lần xuất dữ liệu, ứng dụng chọn serializer hoặc encoder theo sink đích.
6. Không chuyển ngược chuỗi đã encode thành dữ liệu nghiệp vụ bằng cách decode tùy tiện.

Có thể lưu một số dạng biểu diễn dẫn xuất để phục vụ tìm kiếm, indexing hoặc tương thích, nhưng phải đặt tên và quản lý rõ mục đích, nguồn gốc, phiên bản và cách tái tạo. Không dùng trường dẫn xuất đã encode như dữ liệu chuẩn của domain.

## 4. Không nhầm encoding với validation, canonicalization và sanitization

Bốn kỹ thuật có trách nhiệm khác nhau:

| Kỹ thuật | Câu hỏi cần trả lời | Ví dụ | Có thay output encoding không? |
|---|---|---|---|
| Input validation | Giá trị có đúng schema và quy tắc nghiệp vụ không? | Tên không vượt giới hạn; số lượng nằm trong miền cho phép | Không |
| Canonicalization | Có nhiều cách biểu diễn cần đưa về một dạng chuẩn không? | Chuẩn hóa Unicode NFC cho một định danh theo chính sách | Không |
| Sanitization | Nội dung có cấu trúc nào được phép giữ lại? | Làm sạch HTML rich text bằng parser và allowlist | Không thay encoding cho các sink khác |
| Output encoding | Làm sao biểu diễn giá trị an toàn ở nơi sắp xuất? | HTML text encoding hoặc URL component encoding | Đây chính là bước bảo vệ theo ngữ cảnh đầu ra |

Ví dụ, một trường ghi chú có thể chấp nhận văn bản chứa dấu nháy, dấu ngoặc và ký tự Unicode. Không cần xóa các ký tự đó để dữ liệu “trông an toàn”. Hãy validation theo hợp đồng trường, lưu giá trị nghiệp vụ, rồi encode khi hiển thị.

Nếu trường chủ đích chấp nhận HTML rich text, sanitization có thể cần thiết để giới hạn phần tử và thuộc tính được phép. Sanitization phải dùng thư viện HTML parser chuyên dụng, với allowlist phù hợp. Kết quả sanitized HTML chỉ được dùng tại sink HTML đã xác định và theo đúng chính sách sanitizer; nó không trở thành dữ liệu an toàn cho JavaScript, URL, SQL hoặc shell.

## 5. HTML context: encode khi render

### HTML text node

Khi hiển thị dữ liệu như tên, tiêu đề hoặc ghi chú dạng văn bản, dùng template engine có auto-escaping hoặc đặt giá trị qua text sink an toàn.

Ví dụ với DOM:

~~~javascript
const title = untrustedTitle;
document.querySelector("#title").textContent = title;
~~~

textContent tạo nội dung văn bản. Không dùng innerHTML để hiển thị chuỗi không tin cậy:

~~~javascript
// Không an toàn: trình duyệt sẽ parse chuỗi thành HTML.
document.querySelector("#title").innerHTML = untrustedTitle;
~~~

Nếu dùng template engine, giữ auto-escaping mặc định. Các helper kiểu raw HTML hoặc triple-brace có thể tắt escaping; chỉ dùng khi dữ liệu đã được sanitize bằng chính sách chuyên dụng và sink thực sự cần HTML.

### HTML attribute

Dữ liệu đưa vào attribute phải được encode theo quy tắc attribute. Tránh tạo markup bằng cách nối chuỗi. Dùng API DOM để đặt attribute hoặc property phù hợp.

~~~javascript
const input = document.querySelector("#search");
input.setAttribute("title", untrustedTitle);
~~~

Nếu attribute là URL như href hoặc src, cần cả kiểm tra URL và HTML attribute handling. Một URL có scheme nguy hiểm không trở nên an toàn chỉ nhờ HTML escaping.

### URL nằm trong HTML attribute

Giả sử ứng dụng tạo link tìm kiếm từ query do người dùng nhập. Hai bước có trách nhiệm riêng:

1. Dùng URL API để xây dựng URL và encode query component.
2. Khi đặt toàn bộ URL vào HTML attribute, để template engine hoặc DOM API xử lý ngữ cảnh attribute.

~~~javascript
const target = new URL("/search", window.location.origin);
target.searchParams.set("q", untrustedQuery);

const link = document.querySelector("#search-link");
link.href = target.href;
~~~

Nếu URL đích được người dùng cung cấp, phải parse và kiểm tra scheme, host, port và chính sách redirect trước khi điều hướng. encodeURIComponent hoặc URLSearchParams chỉ xử lý cách biểu diễn thành phần; chúng không quyết định đích đến có đáng tin cậy hay không.

## 6. JavaScript context: tránh nội suy dữ liệu vào mã

JavaScript là ngữ cảnh có nhiều vị trí cú pháp khác nhau: string literal, template literal, expression, comment, thuộc tính event handler và code. Một phép escape dùng cho vị trí này có thể không an toàn ở vị trí khác.

Nguyên tắc ưu tiên là **không tạo mã JavaScript bằng cách ghép dữ liệu không tin cậy vào source code**. Truyền dữ liệu bằng DOM API, event binding, request JSON hoặc cấu trúc dữ liệu do framework quản lý.

Ví dụ, thay vì tạo một đoạn script chứa tên người dùng, lấy dữ liệu từ API rồi hiển thị qua textContent:

~~~javascript
const response = await fetch("/api/profile");
const profile = await response.json();

document.querySelector("#profile-name").textContent =
  profile.displayName;
~~~

JSON parser biến response thành dữ liệu JavaScript. Việc render tên vẫn dùng textContent để giữ nó ở dạng văn bản.

### Nếu buộc phải nhúng dữ liệu trong trang

Một số ứng dụng server-render cần gửi trạng thái ban đầu cho client. Cách ưu tiên là dùng cơ chế bootstrap data hoặc serializer chuyên dụng của framework. Nếu JSON được nhúng trong phần tử script, phải nhớ rằng phần tử script được HTML parser xử lý như raw-text content; chuỗi kết thúc script có thể kết thúc phần tử dù JSON vẫn hợp lệ.

Do đó, không chỉ gọi JSON.stringify rồi nối trực tiếp kết quả vào HTML. Hãy dùng serializer an toàn cho HTML script context, có xử lý các ký tự có thể tác động tới parser HTML, đặc biệt dấu nhỏ hơn để vô hiệu hóa chuỗi kết thúc script, cùng các ký tự phân cách JavaScript cần thiết theo nền tảng hỗ trợ. Sau đó parse nội dung bằng JSON.parse, không thực thi nó như mã.

~~~html
<script type="application/json" id="bootstrap-data">
{"displayName":"Mia & Sons \\u003CSupport\\u003E"}
</script>
~~~

~~~javascript
const node = document.getElementById("bootstrap-data");
const initialState = JSON.parse(node.textContent);
~~~

Không đặt dữ liệu không tin cậy vào inline event handler như onclick, thuộc tính style hoặc chuỗi truyền cho eval/new Function. Content Security Policy (CSP) giúp giảm tác động của một số lỗi script injection nhưng không thay thế việc chọn đúng sink và xử lý dữ liệu an toàn.

## 7. JSON context: serialize dữ liệu thay vì encode thủ công

Khi trả dữ liệu qua API JSON, dùng serializer của framework hoặc thư viện JSON chuẩn. Không tự nối dấu ngoặc kép, dấu phẩy hoặc thay ký tự bằng chuỗi thủ công.

Ví dụ:

~~~javascript
app.get("/api/profile", async (request, response) => {
  const profile = await loadProfile(request.user.id);

  response
    .type("application/json")
    .send(JSON.stringify({
      displayName: profile.displayName,
      biography: profile.biography
    }));
});
~~~

Framework có thể cung cấp phương thức như response.json để serialize object. Hãy dùng đúng API được tài liệu hóa của framework. JSON serialization xử lý cú pháp JSON như dấu nháy kép, backslash và control characters.

Tuy nhiên, JSON serialization chỉ tạo JSON hợp lệ. Nó không làm giá trị an toàn nếu client sau đó đưa chuỗi vào innerHTML, event handler hoặc SQL. Client cần tiếp tục sử dụng dữ liệu theo đúng ngữ cảnh của mình.

Không lưu JSON-escaped string thay cho dữ liệu domain chỉ vì một API cần trả JSON. Nếu cùng một dữ liệu được dùng trong database, HTML view và API, hãy lưu dữ liệu nghiệp vụ và serialize mỗi response theo hợp đồng tương ứng.

### JSON được nhúng trong HTML khác với JSON response độc lập

Có hai trường hợp khác nhau:

| Trường hợp | Cơ chế cần dùng |
|---|---|
| HTTP response có Content-Type application/json | JSON serializer chuẩn; client parse JSON |
| JSON nằm bên trong HTML document | JSON serializer an toàn cho HTML script context hoặc cơ chế truyền dữ liệu an toàn của framework |

Đừng áp dụng cùng một giả định cho hai trường hợp. Một JSON response độc lập không bị HTML parser phân tích như nội dung phần tử script. Nhưng khi nhúng JSON trong HTML, parser HTML có thể diễn giải chuỗi kết thúc script trước khi JavaScript gọi JSON.parse.

## 8. URL context: encode từng thành phần khi tạo URL

URL gồm scheme, authority, path, query và fragment. Mỗi phần có quy tắc riêng. Không encode toàn bộ URL như một chuỗi duy nhất, và không lưu query đã percent-encode như giá trị nghiệp vụ.

Ví dụ, với từ khóa tìm kiếm:

~~~javascript
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", untrustedSearchTerm);

const requestUrl = url.toString();
~~~

URLSearchParams xử lý việc encode query parameter. Nếu thêm một path segment động, dùng API encode component phù hợp cho path segment và bảo đảm router/server hiểu thống nhất.

Nếu đưa URL được tạo vào HTML:

- Xác minh scheme và host nếu URL có thể do người dùng chọn.
- Encode các component URL theo đúng vị trí.
- Đưa URL hoàn chỉnh vào href bằng DOM property hoặc HTML attribute encoder.
- Không dùng URL encoding như biện pháp thay thế allowlist scheme hoặc kiểm tra redirect.

Không lưu chuỗi như **hello%20world** làm giá trị từ khóa chuẩn chỉ vì nó sẽ xuất hiện trong URL. Hãy lưu **hello world**; khi tạo URL, URL API sẽ tạo biểu diễn phù hợp.

## 9. Các sink khác: SQL, shell, log và export

Output encoding không phải cơ chế chung cho mọi hệ thống.

**SQL:** Dùng prepared statement hoặc API truy vấn có tham số. Không HTML-encode, URL-encode hay escape chuỗi thủ công trước khi lưu database để “chống SQL injection”. Tham số hóa là cơ chế tách dữ liệu khỏi cú pháp SQL.

~~~javascript
const rows = await db.query(
  "SELECT id, display_name FROM users WHERE display_name = ?",
  [requestedName]
);
~~~

**Shell và process:** Ưu tiên API nhận executable và danh sách đối số riêng. Tránh ghép dữ liệu vào chuỗi lệnh chạy qua shell. Nếu phải gọi một công cụ bên ngoài, kiểm tra schema và miền giá trị của từng argument; escaping shell phụ thuộc shell và nền tảng.

**Log:** Dùng logger có cấu trúc. Ghi trường dữ liệu riêng biệt thay vì nối chuỗi tự do. Xử lý CR/LF và ký tự điều khiển để chống log injection; che token, cookie, mật khẩu và dữ liệu nhạy cảm. Không HTML-encode mọi trường log rồi lưu vào database log.

**CSV/export:** Khi xuất dữ liệu cho spreadsheet, cần xem xét formula injection. Một ô bắt đầu bằng các ký tự có thể được spreadsheet diễn giải như công thức cần được xử lý theo chính sách export. Đây là kiểm soát theo định dạng CSV/spreadsheet, không phải lý do để lưu dữ liệu đã biến đổi vào domain record.

## 10. Caching và nhiều kênh xuất dữ liệu

Nếu cache dữ liệu nghiệp vụ, cache giá trị đã kiểm tra ở dạng chuẩn phù hợp với domain. Mỗi response sẽ áp dụng encoder riêng theo sink.

Không dùng một cache key cho HTML-encoded value rồi tái sử dụng kết quả đó trong JSON API. Tương tự, không chia sẻ chuỗi đã URL-encode giữa hai endpoint có cách tạo URL khác nhau.

Có thể cache response HTML đã render nếu cache key, quyền truy cập, locale và các biến thể response được quản lý chính xác. Đây là cache của representation đầu ra. Khi dữ liệu nguồn thay đổi hoặc chính sách encoding/template thay đổi, cần có cơ chế invalidation hoặc versioning phù hợp.

Với dữ liệu được gửi qua nhiều dịch vụ, hợp đồng API nên quy định đó là dữ liệu nghiệp vụ hay representation đã render. Tránh tên field mơ hồ như encodedName. Nếu thực sự cần một trường chứa markup đã sanitize, hãy đặt tên thể hiện rõ đó là sanitized HTML và ghi nhận policy/version đã dùng; không để client đoán.

## 11. Những trường hợp cần biến đổi trước khi lưu

Không encode sớm không có nghĩa là lưu mọi byte đầu vào vô điều kiện. Ứng dụng vẫn phải bảo vệ dữ liệu và storage trước khi ghi nhận.

Các thao tác có thể cần thực hiện trước khi lưu:

- Giới hạn kích thước, số phần tử và độ sâu dữ liệu.
- Parse theo schema và từ chối encoding hoặc định dạng sai.
- Validation cú pháp và ngữ nghĩa.
- Canonicalization theo quy tắc nghiệp vụ, chẳng hạn chuẩn hóa một định danh Unicode theo profile đã công bố.
- Chuẩn hóa định dạng dữ liệu có chủ đích, ví dụ lưu timestamp theo UTC hoặc mã tiền tệ theo chuẩn.
- Sanitization khi trường được định nghĩa rõ là chấp nhận một tập con HTML hoặc một định dạng rich text.

Những biến đổi này làm dữ liệu phù hợp với domain contract. Chúng khác với output encoding vốn phụ thuộc vào nơi dữ liệu sẽ được xuất ra.

Đối với rich text, có thể lưu nội dung gốc cùng một representation đã sanitize nếu sản phẩm cần biên tập lại hoặc tái tạo theo policy. Cần ghi rõ đâu là nguồn gốc, đâu là bản dẫn xuất, sanitizer/version nào được dùng và khi policy thay đổi phải xử lý lại ra sao. Không đưa bản rich text đã sanitize vào JavaScript, URL hoặc SQL như thể nó an toàn cho mọi nơi.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| HTML-encode trước khi insert database | Double encoding, dữ liệu hiển thị sai và khó tích hợp | Lưu dữ liệu nghiệp vụ; encode khi render HTML |
| Dùng HTML entity để escape JavaScript | Ký tự không được xử lý theo grammar JavaScript | Tránh nội suy; dùng data channel hoặc serializer phù hợp |
| URL-encode rồi lưu query gốc | Tìm kiếm, so sánh và API có thể thấy percent sequence | Lưu giá trị tìm kiếm; encode khi tạo URL |
| Gọi JSON.stringify rồi nhúng thẳng vào script | Có thể gặp khác biệt giữa JSON grammar và HTML script parsing | Dùng script-safe serializer hoặc tránh inline bootstrap |
| Tắt auto-escaping để hiển thị entity đã lưu | Mở lại đường XSS nếu dữ liệu không đúng ngữ cảnh hoặc không được kiểm soát | Giữ auto-escaping; chỉ dùng sanitized HTML ở sink đã xác định |
| Decode entity trước mỗi lần render | Nhiều lớp decode và thay đổi ý nghĩa dữ liệu | Xác định rõ representation; không decode tùy tiện |
| Dùng output encoding để chống SQL/shell injection | Không tách được dữ liệu khỏi cú pháp đích | Prepared statement và process API nhận argument riêng |
| Dùng cùng một representation cho HTML, API và log | Ngữ cảnh không khớp, dữ liệu bị hỏng hoặc lộ thông tin | Serializer/encoder riêng tại từng sink |

Một dấu hiệu thường gặp của lỗi encode sớm là database chứa các chuỗi entity HTML trong những trường văn bản thông thường, hoặc API trả về chuỗi đã percent-encode dù hợp đồng API yêu cầu giá trị chưa encode. Khi phát hiện, không nên chạy thao tác decode hàng loạt ngay lập tức. Trước tiên cần xác định dữ liệu nào là gốc, dữ liệu nào đã encode, encoder nào đã áp dụng và có bản ghi hợp lệ nào vốn chứa chuỗi entity thật hay không. Việc sửa dữ liệu cần có migration có kiểm tra, backup và kế hoạch rollback.

## 13. Quy trình kiểm thử

Một bộ kiểm thử nên xác minh cả dữ liệu được lưu và cách từng sink hiển thị.

| Kiểm thử | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Lưu dữ liệu văn bản | A & B <C> | Database giữ giá trị domain đã validation, không chứa HTML encoding được áp dụng sớm |
| Render HTML text | Cùng giá trị trên | Trình duyệt hiển thị ký tự như văn bản; markup không được thực thi |
| Render attribute | Chuỗi có dấu nháy và ký tự đặc biệt | Attribute không bị phá vỡ; giá trị được đặt qua API hoặc encoder đúng ngữ cảnh |
| JSON API | Chuỗi có quote, backslash và control character | Response parse được bằng JSON parser và giữ đúng giá trị |
| JSON trong HTML script | Chuỗi có chuỗi kết thúc script | HTML parser không thể kết thúc phần tử script sớm; JSON parse được |
| URL query | Từ khóa có dấu cách, dấu &, Unicode | Query được encode đúng component; khi parse lại thu được giá trị ban đầu |
| JavaScript DOM | Chuỗi chứa markup | Được hiển thị qua textContent, không tạo element hoặc event handler |
| SQL query | Chuỗi chứa dấu nháy và cú pháp SQL | Được xử lý như giá trị bind, không thay đổi cấu trúc câu lệnh |
| Log | Chuỗi có CR/LF và token giả | Không tạo dòng log giả; bí mật không bị ghi |
| Double encoding | Dữ liệu đi qua nhiều lần render | Mỗi sink encode một lần theo context; không xuất hiện entity bị encode lặp |

Ngoài unit test cho encoder, cần có integration test qua toàn bộ luồng:

1. Gửi input có ký tự đặc biệt qua API hoặc form.
2. Xác nhận dữ liệu domain được lưu theo hợp đồng, không chứa encoding dành riêng cho một sink.
3. Đọc dữ liệu qua API JSON và parse ở client.
4. Render cùng dữ liệu vào HTML text, attribute và URL.
5. Kiểm tra DOM thực tế để xác nhận không tạo markup hoặc script ngoài dự kiến.
6. Kiểm tra log và export để xác nhận dữ liệu được xử lý theo định dạng đích.

Nên kiểm thử bằng các payload chứa dấu nháy đơn/kép, dấu ampersand, dấu nhỏ hơn/lớn hơn, backslash, CR/LF, Unicode và chuỗi có dạng entity sẵn như **&lt;**. Payload entity sẵn đặc biệt hữu ích để phát hiện việc ứng dụng nhầm dữ liệu người dùng đã nhập với dữ liệu đã được encoder tạo ra.

## 14. Checklist triển khai

- [ ] Database lưu dữ liệu nghiệp vụ đã validation/canonicalization, không lưu HTML/JS/URL-encoded representation chỉ để render.
- [ ] Mỗi sink có encoder hoặc serializer phù hợp với đúng context.
- [ ] HTML template giữ auto-escaping mặc định cho text và attribute.
- [ ] DOM dùng textContent hoặc API an toàn; không đưa dữ liệu không tin cậy thẳng vào innerHTML.
- [ ] URL được xây dựng bằng URL API; query/path component được encode riêng và redirect được kiểm tra đích.
- [ ] JSON response dùng serializer chuẩn; JSON nhúng trong HTML dùng script-safe serialization.
- [ ] Không nội suy dữ liệu không tin cậy vào inline JavaScript, event handler, CSS hoặc eval.
- [ ] SQL dùng prepared statement; process dùng API nhận executable và argument riêng.
- [ ] Log dùng structured logging, xử lý CR/LF và che dữ liệu nhạy cảm.
- [ ] Rich text được sanitize bằng parser và allowlist; representation đã sanitize được quản lý rõ ràng.
- [ ] Cache phân biệt domain data với rendered response và có invalidation phù hợp.
- [ ] Integration test xác nhận dữ liệu lưu không bị encode sớm, từng sink hiển thị đúng và không có double encoding.

Không encode quá sớm rồi lưu dữ liệu đã encode giúp giữ dữ liệu nghiệp vụ nhất quán cho database, API và các kênh tích hợp. Validation và canonicalization xác định dữ liệu nào được chấp nhận và dạng domain chuẩn; sanitization kiểm soát nội dung có cấu trúc khi cần; output encoding chỉ diễn ra tại sink theo đúng ngữ cảnh HTML, JavaScript, URL, JSON hoặc định dạng khác. Cách phân tách này giảm lỗi double encoding, giữ nguyên ý nghĩa dữ liệu và bảo vệ ứng dụng trước injection ở nơi dữ liệu được sử dụng.
