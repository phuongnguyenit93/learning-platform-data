# Kiểm thử quote, newline, slash và closing tag

Khi dữ liệu được đưa vào JavaScript, các ký tự có ý nghĩa với JavaScript parser có thể làm thay đổi cấu trúc chương trình. Dấu nháy có thể kết thúc string literal; backslash có thể thay đổi cách diễn giải ký tự kế tiếp; newline có thể kết thúc một dòng hoặc làm thay đổi comment; dấu slash có thể tham gia cú pháp comment, regular expression hoặc thẻ đóng HTML. Đặc biệt, khi JavaScript nằm trong phần tử script của HTML, chuỗi có dạng closing tag có thể bị HTML parser xử lý trước khi JavaScript parser nhìn thấy dữ liệu.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **JavaScript context** và tập trung vào cách kiểm thử các ranh giới này. Mục tiêu là xác minh dữ liệu không thể thoát khỏi string hoặc script context, không tạo cú pháp thực thi ngoài ý muốn và vẫn giữ nguyên giá trị sau khi serialize/parse. Các kiểm thử cần chạy qua đúng HTML parser và JavaScript runtime được triển khai; chỉ kiểm tra chuỗi đầu ra bằng mắt hoặc regex là chưa đủ.

## 1. JavaScript trong HTML có hai lớp parser

Khi tài liệu chứa JavaScript inline, trình duyệt xử lý HTML trước để nhận diện phần tử script và nội dung của nó. Sau đó JavaScript engine mới phân tích phần nội dung như mã JavaScript. Vì vậy, dữ liệu được chèn vào script inline phải phù hợp với cả hai lớp:

1. **HTML script-data context:** HTML parser xác định nơi phần tử script kết thúc. Một chuỗi có dạng closing tag script có thể kết thúc phần tử ngay cả khi nó nằm trong dấu nháy JavaScript.
2. **JavaScript context:** JavaScript parser hiểu string literal, dấu nháy, backslash, newline, comment, regular expression, template literal và biểu thức.

Ví dụ dưới đây có vẻ như đang đặt dữ liệu trong string:

~~~html
<script>
  const displayName = "giá trị động";
</script>
~~~

Nếu ứng dụng nối dữ liệu không tin cậy vào vị trí string đó, việc thêm dấu nháy có thể làm hỏng JavaScript. Ngay cả khi ứng dụng escape đúng theo cú pháp JavaScript, HTML parser vẫn có thể nhận diện chuỗi closing tag trước khi JavaScript parser xử lý escape. Escape theo một lớp không tự bảo vệ lớp còn lại.

**Ưu tiên không nhúng dữ liệu không tin cậy trực tiếp vào mã JavaScript.** Hãy lấy dữ liệu qua endpoint JSON và xử lý bằng API DOM an toàn. Nếu kiến trúc bắt buộc nhúng dữ liệu trong HTML, cần dùng serializer được thiết kế cho JavaScript/JSON nằm trong HTML script-data context và kiểm thử bằng trình duyệt.

## 2. Các ký tự cần kiểm thử

| Nhóm | Dữ liệu thử | Rủi ro cần phát hiện |
|---|---|---|
| Quote | Dấu nháy đơn và kép | Kết thúc string literal hoặc làm thay đổi cấu trúc dữ liệu. |
| Backslash | Một hoặc nhiều dấu gạch chéo ngược liên tiếp | Thay đổi escape sequence, làm mất hoặc thêm ký tự khi parse. |
| Newline | LF, CR, CRLF | Làm kết thúc string, thay đổi line comment hoặc phá vỡ cú pháp. |
| Slash | Dấu slash đơn, cặp slash và dấu phân cách comment | Thay đổi comment hoặc regular expression nếu dữ liệu bị ghép vào source code. |
| Closing tag | Chuỗi dạng thẻ đóng script, gồm cả biến thể chữ hoa/thường | HTML parser kết thúc phần tử script trước khi JavaScript parser chạy. |
| Unicode separator | U+2028 và U+2029 | Khác biệt xử lý line separator giữa serializer và JavaScript runtime. |
| Kết hợp ký tự | Quote cạnh backslash, newline cạnh comment, slash trong closing tag | Phát hiện lỗi chỉ xuất hiện khi nhiều lớp cú pháp tương tác. |

Một bộ test tốt cần cả từng ký tự riêng lẻ và tổ hợp. Ví dụ, dấu nháy sau backslash có thể được hiểu khác dấu nháy đứng độc lập; newline sau line comment có thể kết thúc comment; closing tag có thể xuất hiện sau nhiều ký tự khác trong một giá trị.

## 3. Quote và backslash trong string literal

JavaScript hỗ trợ string literal dùng dấu nháy đơn hoặc kép. Dấu nháy cùng loại với delimiter phải được escape nếu xuất hiện trong giá trị source; backslash cũng cần được biểu diễn đúng. Nếu tự nối chuỗi, ứng dụng dễ bỏ sót trường hợp dấu nháy nằm sau một hoặc nhiều backslash.

~~~js
// Ví dụ các giá trị cần đưa qua serializer, không nối vào source.
const testValues = [
  "dấu nháy kép: \"",
  "dấu nháy đơn: '",
  "backslash: \\",
  "quote sau backslash: \\\"",
  "nhiều backslash: \\\\\\\\"
];
~~~

Các chuỗi trên là dữ liệu JavaScript đã được tạo trong runtime. Khi serialize để nhúng vào một tài liệu, hãy để thư viện xử lý việc escape; không tự thay dấu nháy bằng một chuỗi backslash theo suy đoán. Một lỗi phổ biến là escape dấu nháy trước rồi escape backslash sau, khiến backslash vừa thêm cũng bị escape và kết quả cuối không còn như mong muốn.

JSON string syntax tương thích phần lớn với string literal JavaScript, nhưng JSON serialization đơn thuần chưa đủ cho HTML script context. JSON serializer bảo vệ cấu trúc JSON; HTML parser vẫn có thể nhận diện ký tự mở đầu closing tag trong nội dung script. Vì vậy, khi JSON được nhúng trực tiếp vào HTML, cần một serializer an toàn cho ngữ cảnh HTML script-data hoặc tránh nhúng và dùng endpoint JSON riêng.

## 4. Newline và line terminator

Trong string literal JavaScript dùng dấu nháy đơn hoặc kép, line terminator không thể xuất hiện trực tiếp như một dòng mới thông thường. Dữ liệu có thể chứa các ký tự newline LF (U+000A), CR (U+000D) hoặc cặp CRLF. Nếu ứng dụng nối chúng vào source, mã có thể trở thành không hợp lệ hoặc phần còn lại bị phân tích theo cấu trúc khác.

~~~js
const newlineValues = [
  "LF:\nnext line",
  "CR:\rnext line",
  "CRLF:\r\nnext line"
];
~~~

Serializer đúng sẽ biểu diễn newline dưới dạng escape trong source, rồi khi parse trả lại giá trị newline ban đầu. Kiểm thử cần so sánh giá trị sau parse với input ban đầu, không chỉ kiểm tra rằng source không có ký tự xuống dòng.

Newline cũng ảnh hưởng đến comment:

- Line comment bắt đầu bằng hai dấu slash kết thúc tại line terminator. Một newline được chèn có thể khiến phần sau trở thành mã JavaScript.
- Block comment kết thúc ở dấu slash sau dấu sao. Nếu dữ liệu có thể thay đổi source code, dấu phân cách comment có thể làm thay đổi vùng được phân tích.
- CRLF có thể được xử lý như một cặp line ending; test chỉ có LF sẽ không bao phủ mọi trường hợp.

Không ghép input vào comment, string, expression hoặc source code để “đặt nó ở nơi an toàn”. Dùng data channel thay cho code generation.

## 5. Slash, comment và regular expression

Dấu slash có nhiều vai trò trong JavaScript:

- Một slash trong string literal là dữ liệu thông thường, nhưng vẫn phải được bảo vệ khỏi các delimiter và quy tắc của context bao quanh.
- Hai slash có thể bắt đầu line comment.
- Slash và dấu sao có thể bắt đầu hoặc kết thúc block comment.
- Slash có thể mở hoặc đóng regular expression literal; nội dung regex có bộ quy tắc escape riêng.
- Trong HTML script context, chuỗi bắt đầu bằng dấu nhỏ hơn rồi đến slash và tên script có thể được hiểu là closing tag bởi HTML parser.

Vì vậy, test slash không chỉ là kiểm tra một ký tự /. Hãy kiểm tra slash đứng cạnh dấu nhỏ hơn, dấu sao, slash khác, newline và chuỗi tên thẻ. Nếu ứng dụng cần tìm kiếm theo regex, không ghép input thành regex source mà không escape regex metacharacters; cân nhắc giới hạn độ phức tạp pattern để tránh Regular Expression Denial of Service (ReDoS).

## 6. Closing script tag: ranh giới đặc biệt của HTML

HTML parser nhận diện closing tag script trong nội dung phần tử script trước khi JavaScript parser phân tích string literal. Do đó, cách viết một chuỗi có dạng closing tag trong dấu nháy JavaScript không đảm bảo rằng phần tử script sẽ còn nguyên.

Ví dụ dữ liệu cần có trong bộ kiểm thử:

~~~js
const closingTagCases = [
  "</script>",
  "</SCRIPT>",
  "</ScRiPt>",
  "</script >",
  "text trước </script> text sau"
];
~~~

Các biến thể chữ hoa/thường cần được kiểm thử vì tên tag trong HTML không phân biệt hoa thường. Dấu cách sau tên tag cũng là một trường hợp cần kiểm tra theo quy tắc HTML end-tag parsing. Không dựa vào JavaScript quote để ngăn HTML parser nhận diện chuỗi này.

### 6.1. Vì sao escape JavaScript đơn thuần không đủ?

Giả sử serializer tạo một string literal JavaScript có chứa chuỗi closing tag. JavaScript parser có thể hiểu literal đó đúng nếu nó nhận được toàn bộ source. Nhưng HTML parser xử lý tài liệu trước và có thể kết thúc phần tử script tại closing tag. JavaScript parser sau đó chỉ nhận phần source đứng trước ranh giới đó, dẫn đến lỗi cú pháp hoặc tạo ra một phần tử HTML mới.

Một số serializer dành riêng cho việc nhúng JSON vào HTML biểu diễn ký tự nhỏ hơn dưới dạng Unicode escape, chẳng hạn thay ký tự < bằng chuỗi source \u003C. HTML parser khi đó không nhìn thấy ký tự mở đầu của closing tag trong source; JSON/JavaScript parser sau đó khôi phục giá trị ký tự khi parse. Cách làm này phải được thực hiện bởi serializer được kiểm chứng cho script-data context, không phải một phép thay chuỗi tùy tiện rải rác trong ứng dụng.

Escaping slash thành \/ trong một JavaScript string có thể làm source không còn chứa chuỗi ký tự liền nhau của closing tag và JavaScript vẫn khôi phục dấu slash khi parse. Tuy nhiên, đây là một chi tiết biểu diễn phụ thuộc context; không nên tự xây dựng chính sách an toàn chỉ bằng cách thay slash. Ưu tiên serializer HTML-safe đã được duy trì và test theo framework đang dùng.

### 6.2. Script data type application/json vẫn có ranh giới HTML

Một phần tử script dùng type application/json thường được dùng như một khối dữ liệu không thực thi:

~~~html
<script id="page-data" type="application/json">
  {"title":"Dữ liệu trang"}
</script>
~~~

Nội dung bên trong không được thực thi như JavaScript, nhưng HTML parser vẫn dùng quy tắc của phần tử script để xác định closing tag. Vì vậy, dữ liệu JSON nhúng vẫn phải được serialize an toàn cho HTML script-data context. Đặt type là application/json không tự ngăn một chuỗi closing tag kết thúc phần tử.

Sau khi lấy nội dung JSON, dùng JSON.parse rồi đưa giá trị vào DOM bằng textContent hoặc API phù hợp. Không lấy dữ liệu đã parse rồi gán thẳng vào innerHTML.

## 7. Cách truyền dữ liệu an toàn được ưu tiên

### 7.1. Lấy dữ liệu qua JSON endpoint

Phương án thường dễ kiểm soát nhất là tách mã JavaScript tĩnh khỏi dữ liệu động:

~~~js
const response = await fetch("/api/page-data", {
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Không tải được dữ liệu trang");
}

const pageData = await response.json();
document.querySelector("#page-title").textContent = pageData.title;
~~~

Máy chủ trả JSON bằng serializer chuẩn và content type application/json. Client giữ dữ liệu ở dạng object và dùng DOM API phù hợp. Nếu một trường URL được đưa vào href, vẫn phải parse/validate URL theo allowlist; JSON parse không thay thế validation hoặc output handling.

### 7.2. Nếu buộc phải nhúng JSON vào HTML

Chỉ dùng serializer có chủ đích cho JSON trong HTML script-data context. Serializer cần:

- Serialize bằng JSON library chuẩn, không tự nối dấu ngoặc, quote và dấu phẩy.
- Biểu diễn các ký tự có thể làm HTML parser nhận diện markup hoặc closing tag theo dạng an toàn, tối thiểu phải xử lý ký tự < theo hợp đồng của serializer.
- Xử lý U+2028 và U+2029 theo khả năng tương thích của runtime mục tiêu.
- Giữ đúng kiểu dữ liệu và round-trip sau parse.
- Có test hồi quy trên trình duyệt và framework thực tế.

Không dùng JSON.stringify đơn lẻ làm bằng chứng rằng dữ liệu an toàn để chèn vào HTML. JSON.stringify có thể tạo JSON hợp lệ nhưng không nhất thiết tạo HTML-safe script data. Không dùng chuỗi đã encode HTML rồi gọi JSON.parse; hai định dạng có quy tắc khác nhau.

## 8. Thiết kế bộ kiểm thử quote, newline, slash và closing tag

Một bộ kiểm thử nên có ba lớp:

1. **Unit test cho serializer:** xác minh source được tạo có escaping đúng và parse lại trả đúng dữ liệu.
2. **Integration test cho template/rendering:** xác minh template không chèn raw input và cấu trúc HTML không bị thay đổi.
3. **Browser test:** chạy tài liệu trong trình duyệt thật để xác minh HTML parser và JavaScript engine xử lý cùng cách với môi trường triển khai.

### 8.1. Bộ test vector

Tạo dữ liệu thử có chủ đích:

~~~js
const vectors = [
  "single quote: '",
  "double quote: \"",
  "backslash: \\",
  "LF:\n",
  "CR:\r",
  "CRLF:\r\n",
  "slash: /",
  "line comment marker: //",
  "block comment markers: /* */",
  "</script>",
  "</SCRIPT>",
  "</ScRiPt>",
  "</script >",
  "separator:\u2028\u2029",
  "combined: quote \" then newline\n then </script>"
];
~~~

Đây là dữ liệu kiểm thử, không phải source code được phép nối vào script. Với từng vector, kiểm tra serializer tạo ra biểu diễn hợp lệ, parse lại thu được đúng chuỗi gốc và không làm thay đổi cấu trúc tài liệu HTML.

### 8.2. Unit test round-trip

Nếu có serializer dành riêng cho script-data context, kiểm tra hợp đồng round-trip của nó:

~~~js
for (const value of vectors) {
  const serialized = serializeJsonForHtmlScript({ value });
  const parsed = JSON.parse(serialized);

  if (parsed.value !== value) {
    throw new Error("Round-trip không giữ nguyên dữ liệu");
  }
}
~~~

Tên serializeJsonForHtmlScript ở đây đại diện cho hàm của framework hoặc thư viện đã được chọn. Không thay bằng JSON.stringify nếu serializer đó chưa xử lý HTML script-data context. Unit test này kiểm tra JSON round-trip; nó chưa chứng minh HTML parser sẽ giữ nguyên phần tử script.

### 8.3. Browser integration test

Tạo một trang fixture chứa khối dữ liệu theo đúng cách ứng dụng render. Sau đó mở fixture bằng browser automation và kiểm tra:

- Phần tử script chứa dữ liệu vẫn tồn tại đầy đủ.
- Một phần tử hoặc script sentinel đặt sau khối dữ liệu vẫn được parse và chạy đúng.
- Nội dung JSON parse thành đúng giá trị gốc, bao gồm quote, backslash và newline.
- Không có node, attribute hoặc event handler ngoài template dự kiến.
- Không có probe side effect nào được kích hoạt từ dữ liệu.
- Console không có lỗi cú pháp do dữ liệu làm cắt script.

Kiểm tra source HTML một mình không đủ vì HTML parser có thể sửa DOM theo quy tắc riêng. Ngược lại, chỉ kiểm tra DOM cuối cũng có thể bỏ qua một số sai khác nếu fixture không có sentinel. Kết hợp source, DOM, giá trị parse và sentinel giúp xác minh cả ranh giới.

### 8.4. Ma trận kiểm thử

| Trường hợp | Cách đưa vào test | Điều cần xác minh |
|---|---|---|
| Single/double quote | Mỗi loại đứng riêng và đứng cạnh backslash. | Không kết thúc string hoặc thay đổi giá trị. |
| Backslash | Một, hai và nhiều backslash liên tiếp trước quote. | Escape sequence được parse đúng; không mất hoặc thêm ký tự. |
| Newline | LF, CR, CRLF trong đầu vào. | Source vẫn hợp lệ; round-trip giữ đúng line ending theo hợp đồng. |
| Slash/comment | /, //, /*, */ và newline sau //. | Không biến dữ liệu thành comment hoặc cú pháp ngoài ý muốn. |
| Regular expression | Slash và regex metacharacter trong dữ liệu tìm kiếm. | Dữ liệu không được ghép trực tiếp vào regex source; pattern có giới hạn. |
| Closing tag | Chuỗi đóng script chữ thường, chữ hoa, trộn hoa thường và có khoảng trắng hợp lệ. | HTML parser không kết thúc script-data block sớm. |
| Unicode separator | U+2028 và U+2029. | Serializer và runtime mục tiêu parse ổn định. |
| Tổ hợp | Quote + backslash + newline + closing tag trong cùng một giá trị. | Không có lỗi chỉ xuất hiện khi nhiều ký tự tương tác. |
| Round-trip | Serialize, parse và so sánh với input. | Giá trị không bị biến đổi ngoài hợp đồng. |
| DOM/sentinel | Đặt node kiểm chứng sau khối dữ liệu. | Cấu trúc tài liệu còn nguyên và sentinel hoạt động đúng. |

## 9. Những lỗi kiểm thử thường gặp

| Cách kiểm thử chưa đủ | Vì sao bỏ sót lỗi | Bổ sung cần thiết |
|---|---|---|
| Chỉ test dấu nháy đơn và kép | Không kiểm tra newline, backslash hoặc HTML parser. | Thêm CR/LF, slash, closing tag và tổ hợp. |
| Chỉ dùng JSON.parse | Không chạy HTML parser; closing tag có thể đã cắt script trước đó. | Test tài liệu trong browser. |
| Chỉ dùng regex tìm chuỗi nguy hiểm | Có thể bỏ qua cách parser diễn giải và các biến thể encoding. | Kiểm tra DOM, script boundary và round-trip. |
| Chỉ test closing tag chữ thường | HTML tag name không phân biệt hoa thường. | Test chữ hoa và trộn hoa thường. |
| Chỉ test LF | CR và CRLF có thể có hành vi khác trong các tầng xử lý. | Test cả LF, CR và CRLF. |
| Chỉ kiểm tra source compile được | Dữ liệu có thể làm thay đổi DOM hoặc tạo side effect mà source vẫn parse. | Kiểm tra sentinel, node và side effect. |
| Dùng payload cố định một lần | Không phát hiện lỗi khi ký tự kết hợp hoặc nằm ở vị trí biên. | Test vector độc lập và vector tổ hợp, ở đầu/giữa/cuối chuỗi. |

## 10. Logging và xử lý lỗi khi test thất bại

Khi serializer hoặc browser test thất bại, ghi nhận loại vector, loại context, phiên bản runtime/template engine và kết quả parse. Không ghi token, cookie, mật khẩu hoặc toàn bộ dữ liệu nhạy cảm vào log. Nếu cần lưu test vector, dùng dữ liệu giả không chứa bí mật thật.

Lỗi serialize hoặc parse phải làm thao tác thất bại rõ ràng. Không tiếp tục render với raw input như một fallback. Không tự loại bỏ closing tag hoặc xóa dấu nháy bằng regex rồi cho rằng đã khắc phục; điều đó có thể thay đổi dữ liệu và bỏ sót biến thể khác. Hãy sửa tại ranh giới serializer/context, thêm regression test và triển khai theo quy trình phát hành bình thường.

Content Security Policy (CSP), đặc biệt chính sách hạn chế inline script, có thể giảm tác động của một số lỗi XSS. Tuy nhiên, CSP là lớp phòng thủ bổ sung; nó không làm cho việc ghép dữ liệu không tin cậy vào JavaScript an toàn và không thay thế serializer đúng context.

## 11. Checklist review

1. Dữ liệu có thực sự cần nhúng vào JavaScript inline không; có thể lấy qua JSON endpoint không?
2. Nếu nhúng, serializer có dành riêng cho HTML script-data context không?
3. Quote đơn, quote kép và backslash có được test round-trip không?
4. LF, CR và CRLF có được kiểm tra riêng không?
5. Slash trong comment, regular expression và chuỗi closing tag có được bao phủ không?
6. Closing tag có test chữ thường, chữ hoa, mixed case và dạng có whitespace hợp lệ không?
7. U+2028 và U+2029 có được xử lý theo runtime mục tiêu không?
8. Có kiểm tra script-data block trong browser, gồm DOM và sentinel phía sau không?
9. Dữ liệu sau parse có giữ nguyên giá trị mà không tạo node hoặc side effect không?
10. Có fallback nào render raw input khi serialize thất bại không?
11. CSP có được dùng như defense-in-depth mà không thay thế encoding không?

Kiểm thử JavaScript context phải xác minh cả JavaScript parser lẫn HTML parser khi mã nằm trong tài liệu HTML. Quote, newline, slash và closing tag là các ranh giới quan trọng vì chúng có thể thay đổi cấu trúc source hoặc kết thúc script-data block. Hãy ưu tiên tách dữ liệu khỏi mã; nếu phải nhúng, dùng serializer phù hợp và chứng minh bằng round-trip cùng browser integration test rằng dữ liệu được giữ nguyên, cấu trúc tài liệu không đổi và không phát sinh thực thi ngoài ý muốn.
