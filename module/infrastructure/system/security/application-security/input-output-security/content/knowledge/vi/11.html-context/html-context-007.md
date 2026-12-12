# Kiểm thử ký tự quote, angle bracket và ampersand

Trong HTML, dấu nháy đơn và nháy kép có thể kết thúc giá trị thuộc tính; dấu nhỏ hơn và dấu lớn hơn tham gia cấu trúc thẻ; dấu ampersand có thể bắt đầu một character reference. Nếu dữ liệu không tin cậy được chèn vào HTML mà không được xử lý theo đúng ngữ cảnh, các ký tự bình thường trong tên, ghi chú hoặc nội dung tìm kiếm có thể làm thay đổi cấu trúc tài liệu và dẫn đến HTML injection hoặc cross-site scripting (XSS).

Kiểm thử các ký tự này giúp xác nhận output encoding hoạt động tại đúng HTML sink. Bài học tập trung vào HTML text node và thuộc tính có nháy đơn hoặc nháy kép; cách tạo dữ liệu thử, cách kiểm tra kết quả trong trình duyệt, cách phát hiện double encoding và cách đưa các kiểm thử vào pipeline bảo mật. Các ví dụ dùng nội dung vô hại để phát hiện việc phá vỡ cấu trúc mà không cần chạy mã nguy hiểm.

## 1. Vì sao phải kiểm thử từng nhóm ký tự?

HTML là ngôn ngữ đánh dấu. Trình duyệt phân tích chuỗi HTML theo quy tắc tokenizer và tree builder. Một ký tự có thể mang ý nghĩa cú pháp tùy vị trí xuất hiện.

| Nhóm ký tự | Vai trò trong HTML | Rủi ro khi dữ liệu không được encode đúng |
|---|---|---|
| Dấu nháy kép (") | Bao quanh giá trị attribute dùng nháy kép | Có thể kết thúc attribute value sớm và làm phần còn lại được hiểu là thuộc tính khác |
| Dấu nháy đơn (') | Bao quanh giá trị attribute dùng nháy đơn | Có thể kết thúc attribute value dùng nháy đơn |
| Dấu nhỏ hơn (<) | Bắt đầu markup trong nhiều trạng thái phân tích HTML | Có thể mở đầu thẻ hoặc cấu trúc markup |
| Dấu lớn hơn (>) | Kết thúc tag trong cú pháp thẻ | Có thể hoàn tất một tag sau khi cấu trúc đã bị phá vỡ |
| Dấu ampersand (&) | Bắt đầu named hoặc numeric character reference | Có thể làm chuỗi được giải mã thành ký tự khác khi trình duyệt parse |

Không nên xem năm ký tự này là một bộ lọc dùng chung cho mọi nơi. Vai trò của chúng phụ thuộc vào HTML text, attribute, URL, JavaScript, CSS hoặc các ngữ cảnh lồng nhau. Bài này tập trung vào HTML text và HTML attribute. Khi giá trị được đặt trong URL attribute như href, ngoài HTML attribute encoding còn cần kiểm tra URL đích.

## 2. Phân biệt HTML text node và attribute value

Cùng một dữ liệu có thể được xuất ở hai vị trí HTML khác nhau:

~~~html
<p class="profile-name">Giá trị hiển thị ở đây</p>
<input value="Giá trị thuộc tính ở đây">
~~~

Trong HTML text node, trình duyệt xem nội dung là văn bản cho đến khi gặp cấu trúc markup phù hợp. Dấu nhỏ hơn có ý nghĩa đặc biệt vì có thể bắt đầu tag. Dấu ampersand có thể bắt đầu character reference. Dấu nháy đơn và nháy kép thường là ký tự văn bản trong text node, không phải dấu phân cách attribute.

Trong attribute value, dấu phân cách phụ thuộc cách viết attribute:

- Với attribute dùng nháy kép, dấu nháy kép kết thúc giá trị.
- Với attribute dùng nháy đơn, dấu nháy đơn kết thúc giá trị.
- Với attribute không có dấu nháy, khoảng trắng và một số ký tự có thể kết thúc hoặc thay đổi cách phân tích giá trị.

Vì vậy, luôn viết attribute có nháy đơn hoặc nháy kép và để template engine hoặc encoder HTML phù hợp xử lý giá trị. Tránh tạo attribute không có nháy bằng cách nối chuỗi. Việc encode cho text node không tự động thay thế kiểm soát cho attribute, và ngược lại.

Ví dụ với một tên hiển thị:

~~~text
Mia "M" O'Neil <Support> & Partners
~~~

Đây là dữ liệu văn bản. Nếu đặt chuỗi này trong text node, trình duyệt phải hiển thị nó như văn bản. Nếu đặt trong attribute, dấu nháy dùng để bao quanh attribute value phải được encode để không thể kết thúc giá trị sớm. Dấu ampersand cũng phải được xử lý để chuỗi giống character reference không bị diễn giải ngoài ý muốn.

## 3. HTML character references và vai trò của ampersand

HTML hỗ trợ named character references như **&amp;amp;**, **&amp;lt;**, **&amp;gt;**, **&amp;quot;** và numeric character references như **&amp;#39;** hoặc **&amp;#x27;**. Trình duyệt chuyển các tham chiếu hợp lệ thành ký tự tương ứng khi phân tích HTML.

Đối với dữ liệu không tin cậy, dấu ampersand cần được encode trong HTML context để phần còn lại của chuỗi không bị diễn giải như một character reference ngoài ý muốn. Ví dụ:

| Dữ liệu đầu vào | Biểu diễn HTML thường gặp | Giá trị văn bản sau khi parse |
|---|---|---|
| A & B | A &amp;amp; B | A & B |
| &lt;admin&gt; | &amp;lt;admin&amp;gt; | &lt;admin&gt; |
| Tom &amp;lt; Jerry | Tom &amp;amp;lt; Jerry | Tom &amp;lt; Jerry |
| &amp;#x3C;tag&amp;#x3E; | &amp;amp;#x3C;tag&amp;amp;#x3E; | &amp;#x3C;tag&amp;#x3E; |

Dòng thứ ba và thứ tư rất quan trọng khi kiểm thử. Nếu người dùng nhập nguyên văn chuỗi **&amp;lt;** hoặc **&amp;#x3C;**, ứng dụng phải bảo toàn nội dung đó như văn bản. Nếu ứng dụng decode entity trước khi render, chuỗi có thể biến thành dấu nhỏ hơn và được hiểu là markup ở lần parse HTML tiếp theo.

Không nên tự viết một hàm thay thế chuỗi đơn giản nếu chưa hiểu thứ tự biến đổi. Ví dụ, nếu encode dấu nhỏ hơn thành **&amp;lt;** rồi sau đó thay mọi ampersand thành **&amp;amp;**, kết quả sẽ thành **&amp;amp;lt;** và trình duyệt hiển thị entity thay vì dấu nhỏ hơn. Đây là double encoding do thứ tự thay thế sai. Hãy dùng encoder HTML đã được kiểm chứng, áp dụng đúng một lần tại sink.

Một số character reference có quy tắc xử lý khác nhau trong text và attribute, bao gồm cách nhận diện dấu chấm phẩy ở một số tên tham chiếu. Không nên dựa vào một danh sách blocklist hoặc regex để mô phỏng parser HTML. Kiểm thử bằng trình duyệt hoặc HTML parser theo chuẩn sẽ phản ánh hành vi thực tế chính xác hơn.

## 4. Encoding cần có trong HTML text và attribute

Một HTML encoder phổ biến sẽ chuyển các ký tự đặc biệt thành character references. Dạng cụ thể có thể là named hoặc numeric reference tùy thư viện.

| Ký tự | Ví dụ biểu diễn an toàn | Ý nghĩa |
|---|---|---|
| & | &amp;amp; | Ngăn dữ liệu bắt đầu một character reference |
| < | &amp;lt; | Ngăn dữ liệu mở đầu tag |
| > | &amp;gt; | Thường được encode cùng < để biểu diễn nhất quán |
| " | &amp;quot; | Cần thiết trong attribute dùng nháy kép |
| ' | &amp;#39; hoặc &amp;#x27; | Cần thiết trong attribute dùng nháy đơn |

Trong text node, dấu nháy thường không cần encode để bảo vệ cấu trúc HTML. Tuy nhiên, một encoder HTML tổng quát có thể encode cả hai loại dấu nháy để dùng an toàn hơn trong nhiều vị trí HTML thông thường. Điều này không có nghĩa cùng encoder đó an toàn cho JavaScript, CSS, URL hoặc mọi loại attribute.

Một quy tắc thực hành dễ kiểm tra:

- Dùng auto-escaping của template engine cho HTML text và attribute thông thường.
- Giữ attribute có dấu nháy.
- Không tắt escaping bằng raw HTML helper chỉ để tránh entity xuất hiện trong source.
- Không decode entity trước khi đưa dữ liệu vào template.
- Với rich text, dùng HTML sanitizer chuyên dụng; sanitizer và encoder có nhiệm vụ khác nhau.

Khi dùng DOM API, đặt văn bản qua **textContent** và đặt giá trị attribute qua API phù hợp thay vì nối chuỗi HTML. Với URL attribute, parse và kiểm tra scheme/host trước khi gán.

## 5. Xây dựng bộ dữ liệu kiểm thử có chủ đích

Bộ test cần có cả từng ký tự riêng lẻ, tổ hợp ký tự và chuỗi trông giống HTML entity. Dùng giá trị vô hại nhưng có khả năng phát hiện cấu trúc bị phá vỡ.

| Mã test | Dữ liệu thử | Mục đích |
|---|---|---|
| Q-DQ | He said "hello" | Kiểm tra dấu nháy kép trong text và attribute |
| Q-SQ | O'Neil | Kiểm tra dấu nháy đơn |
| A-LT | &lt;member&gt; | Kiểm tra dấu nhỏ hơn và lớn hơn trong text |
| A-MARKUP | &lt;span data-probe="x"&gt;sample&lt;/span&gt; | Xác nhận markup đầu vào hiển thị như văn bản, không tạo phần tử |
| AMP-PLAIN | A & B | Kiểm tra ampersand thông thường |
| AMP-NAMED | Tom &amp;lt; Jerry | Kiểm tra chuỗi giống named character reference |
| AMP-NUMERIC | Value &amp;#x3C;tag&amp;#x3E; | Kiểm tra chuỗi giống numeric character reference |
| MIX-ATTR-DQ | safe" data-probe="injected | Phát hiện khả năng thoát khỏi attribute nháy kép |
| MIX-ATTR-SQ | safe' data-probe='injected | Phát hiện khả năng thoát khỏi attribute nháy đơn |
| MIX-ALL | A & "B" 'C' &lt;D&gt; | Kiểm tra tổ hợp năm ký tự |

Các ca kiểm thử attribute dùng chuỗi có dấu nháy và tên thuộc tính giả định để phát hiện việc phá vỡ cấu trúc. Giá trị kiểm thử không cần có event handler hoặc mã thực thi. Chỉ cần kiểm tra xem một thuộc tính ngoài dự kiến có xuất hiện trong DOM hay không.

Nên bổ sung dữ liệu có dấu ampersand ở cuối chuỗi, nhiều ampersand liên tiếp, dấu nhỏ hơn đứng cạnh dấu nháy, và văn bản chứa entity hợp lệ hoặc không hoàn chỉnh. Ví dụ **A &**, **&&**, **&amp;amp;**, **&amp;lt**, **&amp;#**, **&amp;#x** và **&amp;not-a-reference**. Những chuỗi này giúp phát hiện encoder hoặc parser xử lý không nhất quán.

## 6. Kiểm thử trong HTML text node

Đối với text node, mục tiêu là chứng minh toàn bộ input xuất hiện như văn bản và không tạo cấu trúc HTML mới.

Ví dụ template:

~~~html
<p id="display-name">{{ displayName }}</p>
~~~

Cú pháp placeholder chỉ mang tính minh họa; phải dùng cơ chế auto-escaping thực tế của template engine đang triển khai.

Với mỗi payload, kiểm tra:

1. **textContent** của phần tử đích bằng đúng chuỗi đầu vào theo hợp đồng dữ liệu.
2. Phần tử đích không có child element phát sinh từ input.
3. Số lượng phần tử trong vùng render không tăng ngoài dự kiến.
4. Không có attribute hoặc node mới do nội dung đầu vào tạo ra.
5. Chuỗi chứa **&amp;lt;** vẫn hiển thị nguyên văn **&amp;lt;**, không biến thành dấu nhỏ hơn rồi thành tag.

Ví dụ kiểm thử phía trình duyệt:

~~~javascript
const inputValue = 'A & "B" <C> &lt;D&gt;';
renderDisplayName(inputValue);

const target = document.querySelector("#display-name");

assert.equal(target.textContent, inputValue);
assert.equal(target.children.length, 0);
~~~

Đây là kiểm tra ngữ nghĩa của DOM, không phụ thuộc encoder chọn **&amp;lt;**, **&amp;#60;** hay cách biểu diễn tương đương. Không nên chỉ so sánh HTML source với một chuỗi entity cố định vì nhiều encoder hợp lệ có thể tạo các dạng tham chiếu khác nhau.

Nếu test dùng chuỗi **&lt;span data-probe="x"&gt;sample&lt;/span&gt;**, kết quả mong đợi là toàn bộ chuỗi xuất hiện trong **textContent**; không có phần tử **span[data-probe]** nào được tạo từ input.

## 7. Kiểm thử attribute dùng nháy kép và nháy đơn

### Attribute dùng nháy kép

Ví dụ template:

~~~html
<input id="display" value="{{ displayName }}">
~~~

Dùng payload:

~~~text
safe" data-probe="injected
~~~

Nếu dấu nháy kép không được xử lý đúng, phần còn lại có thể thoát khỏi value và tạo attribute **data-probe**. Kết quả mong đợi là:

- **getAttribute("value")** bằng đúng payload.
- Attribute **data-probe** không tồn tại.
- Số lượng attribute đúng như template định nghĩa.
- DOM vẫn chỉ có phần tử input dự kiến.

Ví dụ:

~~~javascript
const payload = 'safe" data-probe="injected';
renderInput(payload);

const input = document.querySelector("#display");

assert.equal(input.getAttribute("value"), payload);
assert.equal(input.hasAttribute("data-probe"), false);
assert.deepEqual(
  Array.from(input.attributes).map((item) => item.name).sort(),
  ["id", "value"]
);
~~~

### Attribute dùng nháy đơn

Ví dụ template:

~~~html
<input id="display" value='{{ displayName }}'>
~~~

Dùng payload:

~~~text
safe' data-probe='injected
~~~

Kết quả mong đợi tương tự: giá trị attribute giữ nguyên chuỗi đầu vào và không có attribute bổ sung. Kiểm thử này rất cần thiết nếu ứng dụng có template hoặc helper tự tạo attribute dùng nháy đơn.

Không nên chỉ kiểm thử một kiểu dấu nháy vì một encoder hoặc helper tùy chỉnh có thể xử lý nháy kép đúng nhưng bỏ sót nháy đơn, hoặc ngược lại. Cũng không nên dùng attribute không có dấu nháy để đơn giản hóa template.

### Đặt giá trị bằng DOM API

Khi cập nhật DOM phía client, cách đặt property hoặc attribute qua API tránh phải tự nối chuỗi HTML:

~~~javascript
const input = document.querySelector("#display");
input.setAttribute("value", untrustedValue);
~~~

Sau khi gán, kiểm tra **getAttribute("value")** hoặc property tương ứng theo mục đích. API DOM không làm mọi giá trị trở nên an toàn ở mọi thuộc tính: **href**, **src**, **srcdoc**, **style** và event handler có quy tắc riêng. Với URL, cần kiểm tra scheme và host; không gán một URL tùy ý chỉ vì dùng **setAttribute**.

## 8. Kiểm thử ampersand và character references

Ampersand cần được kiểm tra theo hai chiều:

- Dữ liệu có ampersand thật, như **A & B**, phải được giữ nguyên sau khi browser parse.
- Dữ liệu chứa chuỗi giống entity, như **&amp;lt;**, phải vẫn là chuỗi ký tự **&amp;lt;** nếu đó là nội dung người dùng nhập.

Ví dụ:

~~~javascript
const cases = [
  "A & B",
  "Tom &lt; Jerry",
  "Value &#x3C;tag&#x3E;",
  "Literal &amp; text",
  "Trailing &"
];

for (const value of cases) {
  renderDisplayName(value);

  const target = document.querySelector("#display-name");
  assert.equal(target.textContent, value);
  assert.equal(target.children.length, 0);
}
~~~

Đừng giải mã HTML entity đầu vào trước khi render chỉ để “làm sạch” chuỗi. Nếu người dùng thật sự nhập các ký tự ampersand, l, t và dấu chấm phẩy, đó là dữ liệu văn bản của họ. Khi encoder HTML xử lý ampersand, browser parse entity do encoder tạo ra và khôi phục chính xác chuỗi ban đầu.

Kiểm thử nên phát hiện double encoding bằng cách so sánh DOM text với input, không chỉ xem source HTML. Ví dụ, nếu đầu vào **A & B** bị lưu dưới dạng **A &amp;amp; B** rồi template engine encode thêm lần nữa, DOM text có thể trở thành **A &amp;amp; B** thay vì **A & B**. Assertion trên **textContent** sẽ phát hiện lỗi.

## 9. Kiểm thử góc cạnh và chuỗi kết hợp

Các ký tự cần được kiểm tra không chỉ khi đứng riêng lẻ. Một số chuỗi có thể làm lộ lỗi thứ tự encode hoặc lỗi khi nhiều context nối tiếp.

| Nhóm | Ví dụ | Điều cần xác minh |
|---|---|---|
| Ký tự lặp | <<>>, &&&&, """", '''' | Encoder không bỏ sót ký tự khi lặp |
| Trộn quote | "'<> & | Cả nháy đơn và nháy kép được xử lý đúng |
| Quote sát angle bracket | ">&lt;span&gt; và '&lt;span&gt; | Không thể kết thúc attribute rồi mở markup |
| Entity có sẵn | &amp;amp;, &amp;lt;, &amp;#39; | Không decode đầu vào ngoài ý muốn |
| Entity chưa hoàn chỉnh | &, &amp;lt, &#x | Không làm parser hoặc giao diện diễn giải sai |
| Whitespace và xuống dòng | Chuỗi có tab, CR/LF cùng quote | Attribute và text vẫn giữ đúng hợp đồng; log riêng được xử lý an toàn |

Với HTML text và attribute thông thường, test nên xác nhận giá trị DOM sau khi parse bằng browser. Nếu dữ liệu có ký tự xuống dòng hoặc khoảng trắng, cần lưu ý HTML parser có thể chuẩn hóa một số dạng whitespace trong một số ngữ cảnh. Khi hợp đồng yêu cầu round-trip chính xác, chọn sink và API phù hợp, đồng thời định nghĩa rõ quy tắc whitespace.

Không dùng snapshot source HTML duy nhất làm tiêu chuẩn bảo mật. Snapshot có thể thay đổi khi thư viện chuyển từ named entity sang numeric reference mà hành vi DOM vẫn đúng. Ngược lại, source trông có vẻ đã encode chưa chứng minh trình duyệt cuối cùng không tạo thêm node hoặc attribute.

## 10. Kiểm thử ở những context không phải HTML text/attribute

Một số vị trí có vẻ nằm trong HTML nhưng không dùng cùng quy tắc:

- **href** và **src**: HTML attribute encoding cần thiết nhưng chưa đủ; phải kiểm tra URL scheme, host và chính sách đích.
- **style**: giá trị CSS cần kiểm soát theo grammar CSS; không chèn dữ liệu tùy ý vào style string.
- Event handler như **onclick**: nội dung là JavaScript, không phải text attribute thông thường. Không nội suy dữ liệu vào đây.
- **script**: nội dung được xử lý theo quy tắc script; HTML text encoder không phải JavaScript encoder.
- **textarea** và **title**: parser xử lý theo trạng thái HTML phù hợp với phần tử; dùng template auto-escaping và kiểm thử DOM thực tế.
- **srcdoc**: giá trị là một tài liệu HTML lồng nhau; cần chính sách riêng, không coi là attribute văn bản bình thường.

Nếu một template tạo URL trong attribute, đó là ngữ cảnh lồng nhau. Quy trình phải xử lý URL component trước, kiểm tra đích URL, rồi đưa URL hoàn chỉnh vào HTML attribute qua cơ chế auto-escaping. Không thay toàn bộ quy trình này bằng một lần HTML escape.

## 11. Ví dụ kiểm thử tích hợp cho template

Một kiểm thử tích hợp có thể dùng cùng payload để kiểm tra text node và cả hai dạng attribute. Pseudocode:

~~~javascript
const payload = ["A & ", String.fromCharCode(34), "B", String.fromCharCode(34), " O'Neil <C> &lt;D&gt;"].join("");

const response = await renderPage({
  displayName: payload,
  doubleQuotedValue: payload,
  singleQuotedValue: payload
});

const document = parseHtml(response.body);

const text = document.querySelector("#display-name");
const doubleQuoted = document.querySelector("#double-quoted");
const singleQuoted = document.querySelector("#single-quoted");

assert.equal(text.textContent, payload);
assert.equal(text.children.length, 0);

assert.equal(doubleQuoted.getAttribute("value"), payload);
assert.equal(doubleQuoted.hasAttribute("data-probe"), false);

assert.equal(singleQuoted.getAttribute("value"), payload);
assert.equal(singleQuoted.hasAttribute("data-probe"), false);
~~~

Ví dụ dùng String.fromCharCode để thêm dấu nháy kép vào payload mà không phụ thuộc vào cách escape chuỗi. Trong test thực tế, có thể dùng chuỗi nháy kép hoặc escape dấu nháy phù hợp. Parser dùng trong test phải phù hợp với HTML mà ứng dụng thực sự phục vụ; với kiểm thử bảo mật ở browser, nên có ít nhất một nhóm browser integration test.

Một bộ kiểm thử tốt cũng xác nhận:

- Không xuất hiện phần tử hoặc attribute không được template định nghĩa.
- Không có handler hoặc node script phát sinh từ dữ liệu.
- Input chứa entity literal vẫn round-trip đúng.
- Dữ liệu không bị encode hai lần.
- Các trang render phía server và cập nhật DOM phía client áp dụng cùng hợp đồng hiển thị.

## 12. Chọn công cụ và đặt kiểm thử ở đúng tầng

| Tầng kiểm thử | Công cụ/cách làm | Điều kiểm chứng |
|---|---|---|
| Unit | Test encoder hoặc wrapper HTML context | Bộ ký tự đặc biệt được chuyển đổi theo đúng thư viện và context |
| Template integration | Render template với payload đặc biệt | Auto-escaping được bật, không có raw interpolation ngoài ý muốn |
| DOM parser | Parse HTML response rồi kiểm tra node/attribute | Cấu trúc tài liệu và giá trị sau parse |
| Browser integration | Chạy trang trong browser automation | Hành vi parser thực tế, DOM cuối cùng và cập nhật client-side |
| Regression | Giữ bộ payload quote/angle bracket/ampersand trong CI | Lỗi cũ không quay lại khi thay template/helper/dependency |
| Cross-browser | Chạy các ca quan trọng trên browser engine được hỗ trợ | Không có khác biệt diễn giải làm thay đổi kết quả bảo mật |

Unit test cho encoder là cần thiết nhưng không đủ. Một template có thể dùng sai helper hoặc tắt auto-escaping dù thư viện encoder hoạt động đúng. Browser test có thể phát hiện cách HTML parser diễn giải response cuối cùng, nhưng cần kết hợp với kiểm thử server/template để định vị nguyên nhân khi lỗi xảy ra.

Nếu framework có cơ chế auto-escaping, hãy kiểm tra cấu hình thực tế và hành vi của helper. Không mặc định mọi template engine, mọi cú pháp interpolation hoặc mọi chế độ render đều tự động escape.

## 13. Các lỗi kiểm thử thường gặp

| Lỗi trong test | Vì sao không đủ | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra source có chứa &amp;lt; | Source có thể đã escape nhưng dữ liệu khác vẫn phá cấu trúc ở context khác | Parse HTML và kiểm tra DOM |
| Chỉ test dấu nháy kép | Attribute có thể dùng nháy đơn hoặc helper khác | Test cả hai dạng attribute |
| Chỉ test &lt;script&gt; | Bỏ sót attribute breakout, ampersand entity và markup khác | Dùng payload vô hại cho từng nhóm ký tự |
| Chỉ kiểm tra HTTP 200 | Response có thể trả thành công nhưng DOM sai | Kiểm tra textContent, attribute và cấu trúc |
| So sánh chính xác entity spelling | Encoder có thể dùng named hoặc numeric references | So sánh giá trị DOM sau parse |
| Decode input trước khi assert | Che giấu lỗi double encoding hoặc thay đổi dữ liệu | So sánh trực tiếp với chuỗi input ban đầu |
| Chỉ test unit encoder | Template có thể tắt auto-escaping | Bổ sung integration test qua template và browser |
| Dùng payload thực thi mã trong môi trường production | Tạo rủi ro không cần thiết | Dùng marker inert và kiểm tra DOM, không thực thi payload |

Một test không nên pass chỉ vì không thấy alert hoặc không có lỗi JavaScript. XSS và HTML injection có thể làm thay đổi DOM, tạo link, sửa thuộc tính hoặc làm sai giao diện mà không cần hộp thoại. Hãy kiểm tra cấu trúc và giá trị DOM một cách trực tiếp.

## 14. Quy trình kiểm thử và checklist triển khai

Quy trình đề xuất:

1. Xác định nơi dữ liệu được xuất: HTML text node, attribute nháy kép, attribute nháy đơn hay context lồng nhau.
2. Tạo bộ payload cho quote, angle bracket và ampersand, bao gồm chuỗi entity literal và các tổ hợp.
3. Render bằng template engine hoặc DOM API thật của ứng dụng với auto-escaping được bật.
4. Parse response bằng browser hoặc HTML parser tương thích.
5. So sánh **textContent** hoặc **getAttribute()** với input ban đầu; kiểm tra không phát sinh node/attribute ngoài dự kiến.
6. Chạy các test double encoding, entity decoding và giá trị lặp.
7. Chạy regression test khi thay template, helper, encoder hoặc framework.
8. Theo dõi lỗi render và XSS report bằng telemetry đã giảm thiểu dữ liệu nhạy cảm.

Checklist:

- [ ] Test riêng HTML text node và attribute value.
- [ ] Attribute test bao gồm cả nháy kép và nháy đơn.
- [ ] Bộ payload có dấu nhỏ hơn, dấu lớn hơn và dấu ampersand riêng lẻ lẫn kết hợp.
- [ ] Có test chuỗi literal **&amp;lt;**, **&amp;amp;**, **&amp;#39;** và numeric references.
- [ ] Dữ liệu trong DOM round-trip về đúng input theo hợp đồng.
- [ ] Nội dung markup đầu vào không tạo child element ngoài dự kiến.
- [ ] Payload attribute không tạo attribute bổ sung hoặc kết thúc value sớm.
- [ ] Không có double encoding hoặc decode entity ngoài ý muốn.
- [ ] Template auto-escaping được bật và raw HTML helper được kiểm soát.
- [ ] URL attribute có kiểm tra scheme/host riêng; script, style và event handler có chính sách riêng.
- [ ] Test bao gồm template integration và browser/DOM integration, không chỉ unit encoder.
- [ ] Regression suite chạy khi thay đổi template engine, helper hoặc dependency.

Kiểm thử quote, angle bracket và ampersand phải chứng minh giá trị không tin cậy được giữ như dữ liệu văn bản và không thể thay đổi cấu trúc HTML. Hãy kiểm tra riêng text node, attribute nháy kép và nháy đơn; xác nhận giá trị qua DOM sau khi browser parse; và giữ các ca ampersand/entity để phát hiện decode hoặc encode lặp. Kết quả đó cung cấp bằng chứng thực tế rằng output encoding được áp dụng đúng nơi và đúng ngữ cảnh.
