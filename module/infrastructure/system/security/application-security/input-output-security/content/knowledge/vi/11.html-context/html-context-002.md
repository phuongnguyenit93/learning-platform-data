# Quoted attribute và attribute encoding

HTML attribute là một ngữ cảnh đầu ra riêng. Khi ứng dụng đưa dữ liệu không tin cậy vào giá trị thuộc tính, trình duyệt phân tích chuỗi theo quy tắc của HTML tokenizer. Nếu giá trị không được đặt trong dấu nháy hoặc dấu nháy phân cách không được encode, dữ liệu có thể thoát khỏi attribute hiện tại và tạo thêm attribute hoặc phần tử mới. Đây là một đường dẫn phổ biến dẫn đến HTML injection và cross-site scripting (XSS).

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **HTML context** và giải thích vì sao nên luôn đặt giá trị động trong quoted attribute, cách encode đúng cho attribute được trích dẫn, và giới hạn của biện pháp này. Attribute encoding bảo vệ ranh giới cú pháp HTML; nó không xác nhận một URL an toàn, không làm cho JavaScript event handler trở nên vô hại và không thay thế validation nghiệp vụ.

## 1. HTML attribute được trình duyệt phân tích như thế nào?

Một phần tử HTML có tên thẻ, tên attribute và giá trị attribute. Ví dụ:

~~~html
<input type="text" name="displayName" value="Nguyen Van A">
~~~

Trong ví dụ này, type, name và value là tên attribute do tài liệu định nghĩa; các chuỗi tương ứng là giá trị. Khi giá trị được tạo động từ request, database hoặc dịch vụ ngoài, nó vẫn phải được xem là dữ liệu không tin cậy. Việc dữ liệu đã được lưu trong database không làm nó trở nên an toàn cho HTML.

HTML hỗ trợ ba cách viết giá trị attribute:

~~~html
<input value="giá trị có dấu nháy kép">
<input value='giá trị có dấu nháy đơn'>
<input value=giatri_khong_co_khoang_trang>
~~~

Hai dạng đầu là quoted attribute: giá trị được giới hạn bởi dấu nháy kép hoặc đơn. Dạng cuối là unquoted attribute: giá trị không có dấu nháy và kết thúc khi gặp khoảng trắng hoặc một số ký tự đặc biệt theo cú pháp HTML. Dạng unquoted dễ sai hơn khi dữ liệu có khoảng trắng, dấu nháy, dấu bằng hoặc các ký tự có ý nghĩa cấu trúc.

**Quy tắc thiết kế: luôn dùng quoted attribute cho giá trị động, thường chọn dấu nháy kép, và encode đúng theo dấu nháy đang dùng.** Không dựa vào việc dữ liệu hiện tại “chỉ có chữ và số”; dữ liệu có thể thay đổi nguồn hoặc nội dung theo thời gian.

## 2. Vì sao phải quote giá trị attribute?

Giả sử ứng dụng dựng HTML bằng cách nối một tên người dùng vào attribute:

~~~js
const html = '<input value="' + userDisplayName + '">';
~~~

Nếu giá trị có dấu nháy kép, trình duyệt có thể hiểu dấu nháy đó là điểm kết thúc attribute. Phần còn lại của chuỗi có thể được phân tích như attribute mới hoặc markup khác. Ví dụ giá trị dữ liệu có dạng:

~~~text
An" disabled="disabled
~~~

Khi nối trực tiếp vào template trên, dấu nháy có thể kết thúc value và làm thay đổi cấu trúc phần tử. Nếu ứng dụng dùng attribute event handler hoặc một attribute nguy hiểm khác, hậu quả có thể là thực thi mã trong trình duyệt.

Quoted attribute giúp xác định rõ điểm bắt đầu và kết thúc giá trị, nhưng chỉ quote thôi chưa đủ. Dấu nháy đóng phải được encode để trình duyệt không xem nó là dấu kết thúc attribute. Các ký tự như dấu và (&) và dấu nhỏ hơn (<) cũng cần được xử lý theo quy tắc HTML để tránh diễn giải entity hoặc markup ngoài ý muốn.

### 2.1. Quoted và unquoted attribute

| Cách viết | Rủi ro khi đưa dữ liệu động | Khuyến nghị |
|---|---|---|
| Double-quoted | Dấu nháy kép có thể kết thúc giá trị nếu không encode; ký tự đặc biệt có thể ảnh hưởng parsing. | Dùng thường xuyên và HTML-encode theo double-quoted attribute context. |
| Single-quoted | Dấu nháy đơn có thể kết thúc giá trị nếu không encode. | Có thể dùng nếu encoder khớp delimiter; thống nhất một quy ước trong template. |
| Unquoted | Khoảng trắng, dấu nháy, dấu bằng, dấu nhỏ hơn và các ký tự phân cách có thể kết thúc hoặc làm thay đổi giá trị. | Tránh dùng cho dữ liệu động. |

Không nên cố xây dựng một chuỗi “an toàn cho mọi dạng attribute”. Hãy chọn quoted attribute cố định trong template và để framework/template engine thực hiện auto-escaping. Nếu buộc phải encode thủ công, encoder phải được chọn theo chính delimiter và vị trí cụ thể.

## 3. Attribute encoding là gì?

Attribute encoding chuyển các ký tự có ý nghĩa trong cú pháp HTML thành character reference để chúng được giữ như dữ liệu bên trong giá trị attribute. Với attribute được bao bằng dấu nháy kép, các ký tự thường cần encode gồm:

| Ký tự | Dạng encode ví dụ | Lý do |
|---|---|---|
| & | &amp; | Ngăn chuỗi được hiểu như character reference khác. |
| " | &quot; | Không cho kết thúc double-quoted attribute. |
| < | &lt; | Tránh tạo cú pháp markup ngoài ý muốn. |
| > | &gt; | Giữ biểu diễn nhất quán và tránh phụ thuộc parser/context. |
| ' | &#x27; | Hữu ích khi dùng encoder chung hỗ trợ cả hai kiểu quote. |

Trong quoted attribute, dấu nháy đang dùng làm delimiter là ký tự quan trọng nhất để ngăn breakout. Encoder HTML attribute tốt thường xử lý cả hai loại quote, dấu và và dấu góc nhọn để có thể dùng nhất quán trong các quoted attribute được hỗ trợ. Không tự viết encoder bằng cách chỉ thay dấu nháy mà bỏ qua ampersand; thứ tự thay thế cũng quan trọng vì nếu encode ampersand sau cùng, các entity vừa tạo có thể bị encode lần nữa.

Ví dụ một encoder tối thiểu cho HTML attribute được quote có thể như sau:

~~~js
const htmlAttributeEntities = {
  "&": "&amp;",
  '"': "&quot;",
  "'": "&#x27;",
  "<": "&lt;",
  ">": "&gt;"
};

function encodeHtmlAttribute(value) {
  return String(value).replace(/[&"'<>]/g, (character) => {
    return htmlAttributeEntities[character];
  });
}
~~~

Hàm trên minh họa việc encode năm ký tự trong giá trị attribute. Trong ứng dụng thực tế, ưu tiên encoder đã được kiểm chứng của framework hoặc template engine. Hàm này không phải sanitizer HTML, không validate URL, không encode JavaScript/CSS và không xử lý mọi chính sách về ký tự điều khiển hoặc dữ liệu nghiệp vụ. Chỉ dùng nó cho giá trị của quoted HTML attribute với tên attribute cố định.

## 4. Ưu tiên template auto-escaping

Template engine có khả năng auto-escape thường biết vị trí dữ liệu được chèn và có thể encode theo HTML context. Hãy dùng cú pháp escape mặc định của engine thay vì chế độ xuất raw HTML.

Ví dụ minh họa template:

~~~html
<input
  type="text"
  name="displayName"
  value="{{ displayName }}">
~~~

Giả sử cú pháp {{ ... }} của template engine đang bật HTML auto-escaping cho attribute. Giá trị displayName sẽ được encode trước khi đưa vào quoted attribute. Cú pháp thực tế và phạm vi auto-escape khác nhau giữa các engine; cần xác minh tài liệu framework, không giả định mọi template đều tự escape.

Tránh các cơ chế tắt escaping hoặc đánh dấu dữ liệu là HTML an toàn khi giá trị đến từ người dùng. Một kiểu dữ liệu như SafeHtml, raw, unescaped hoặc dangerouslySetInnerHTML có thể bỏ qua cơ chế bảo vệ mặc định. Chỉ dùng HTML thô khi nội dung đã được xử lý bằng sanitizer chuyên dụng với allowlist rõ ràng và use case thật sự cần rich text.

### 4.1. DOM API thay cho nối chuỗi HTML

Nếu tạo phần tử trong JavaScript, ưu tiên tạo node và đặt giá trị bằng DOM API:

~~~js
const input = document.createElement("input");
input.type = "text";
input.name = "displayName";
input.value = userDisplayName;
container.append(input);
~~~

Cách này giữ userDisplayName ở vai trò giá trị thuộc tính/property thay vì ghép nó vào chuỗi markup để parser phân tích lại. Với một attribute thông thường, setAttribute cũng đặt giá trị attribute thông qua DOM API:

~~~js
const element = document.createElement("div");
element.setAttribute("title", userDescription);
~~~

Tuy nhiên, DOM API không tự xác nhận semantics của mọi attribute. Đặt href vẫn cần kiểm tra URL; đặt onclick có thể tạo event handler; đặt style có thể đưa dữ liệu vào CSS; đặt srcdoc có thể tạo một tài liệu HTML lồng bên trong. Không dùng tên attribute do người dùng kiểm soát và không đưa dữ liệu vào các nhóm attribute có khả năng thực thi hoặc diễn giải cú pháp nếu không có thiết kế chuyên biệt.

## 5. Attribute encoding không thay thế validation theo loại attribute

Không phải mọi attribute đều là nơi chứa văn bản thuần. Cùng một cú pháp quoted attribute có thể mang semantics khác nhau tùy tên attribute. HTML encoding ngăn dữ liệu phá vỡ cú pháp attribute, nhưng không quyết định giá trị có được phép hay không.

| Nhóm attribute | Ví dụ | Kiểm soát bổ sung |
|---|---|---|
| Văn bản thông thường | title, alt, placeholder, value | Encode theo quoted attribute context; giới hạn độ dài và kiểm tra nghiệp vụ. |
| URL | href, src, action, formaction | Parse URL, allowlist scheme/host/path theo nghiệp vụ, sau đó đưa vào attribute đã được escape. |
| Event handler | onclick, onerror, onload | Không chèn dữ liệu vào; không tạo event handler inline từ chuỗi. Dùng addEventListener với hàm đã định nghĩa. |
| CSS | style | Tránh ghép chuỗi CSS; đặt style qua API với thuộc tính và giá trị allowlist. |
| HTML lồng | srcdoc | Tránh đưa dữ liệu không tin cậy vào; nếu cần tài liệu HTML, phải có quy trình sanitizer và sandbox phù hợp. |
| Tên/giá trị thuộc tính điều khiển | type, target, rel, role | Tên attribute cố định; giá trị theo enum/allowlist phù hợp. |

### 5.1. URL attribute cần hai lớp bảo vệ

Ví dụ, một giá trị URL được đặt trong href cần:

1. Parse và kiểm tra URL theo chính sách: scheme được phép, host phù hợp, không chứa thông tin đăng nhập nếu không cần và đáp ứng quy tắc chuyển hướng.
2. Render URL đã được chấp nhận vào quoted HTML attribute bằng template auto-escaping hoặc DOM API.

HTML attribute encoding không biến javascript: thành URL an toàn. Tương tự, URL encoding không ngăn dấu nháy thoát khỏi attribute nếu kết quả được nối vào HTML không escape. Hai bước giải quyết hai ngữ cảnh khác nhau.

~~~js
function createSafeLink(rawUrl, label) {
  const target = new URL(rawUrl);
  const allowedHosts = new Set(["docs.example.com"]);

  if (target.protocol !== "https:" || !allowedHosts.has(target.hostname)) {
    throw new Error("URL không được phép");
  }

  const link = document.createElement("a");
  link.href = target.href;
  link.textContent = label;
  return link;
}
~~~

Ví dụ này chỉ chấp nhận URL tuyệt đối HTTPS đến host đã allowlist. Nếu ứng dụng hỗ trợ URL tương đối hoặc host khác, phải định nghĩa base URL và chính sách tương ứng. Khi render bằng template, URL đã được kiểm tra vẫn phải được HTML-escape trong attribute.

### 5.2. Không đưa dữ liệu vào event handler

Một attribute như onclick có thể chứa mã JavaScript. Dù giá trị được bao bằng dấu nháy và HTML-encode, nội dung vẫn được diễn giải như JavaScript khi sự kiện xảy ra. HTML attribute encoding chỉ bảo vệ lớp cú pháp HTML bên ngoài; nó không phải JavaScript string encoding và không làm cho mã không tin cậy an toàn.

Không làm như sau:

~~~js
element.setAttribute("onclick", userSuppliedCode);
~~~

Hãy gắn một hàm do ứng dụng định nghĩa:

~~~js
element.addEventListener("click", () => {
  handleSelectedRecord(recordId);
});
~~~

Trong ví dụ, recordId vẫn cần được kiểm tra theo hợp đồng và quyền ở phía máy chủ nếu nó được gửi đến API. Việc dùng event listener loại bỏ nhu cầu biến chuỗi đầu vào thành mã JavaScript.

## 6. Attribute encoding khác text-node encoding và URL encoding

Các context HTML có quy tắc khác nhau. Một encoder cho HTML text node không nên được coi là encoder cho mọi attribute hoặc cho URL:

| Context | Cách xử lý phù hợp | Lỗi thường gặp |
|---|---|---|
| HTML text node | Template auto-escape hoặc textContent. | Dùng encoder JavaScript hoặc URL. |
| Double-quoted attribute | Template auto-escape hoặc HTML attribute encoder phù hợp. | Chỉ encode dấu < nhưng bỏ dấu nháy và &. |
| Single-quoted attribute | Encoder phù hợp với delimiter hoặc encoder HTML attribute tổng quát. | Dùng encoder chỉ escape dấu nháy kép. |
| Unquoted attribute | Tránh; nếu bắt buộc phải dùng encoder chuyên dụng và kiểm soát toàn bộ cú pháp. | Chỉ thay dấu nháy mà bỏ qua whitespace và các ký tự phân cách. |
| URL component | URL API/URLSearchParams encode từng thành phần. | Dùng HTML attribute encoder để tạo query string. |
| JavaScript | Tránh nội suy; dùng dữ liệu JSON/API hoặc serializer phù hợp. | Nghĩ rằng HTML attribute encoding cũng bảo vệ JavaScript. |

Một URL trong href là context lồng nhau: URL semantics nằm bên trong HTML attribute. Trước hết kiểm tra URL; sau đó HTML-escape giá trị khi render trong attribute. Nếu dữ liệu nằm trong query parameter, dùng URL builder để encode query component trước khi tạo URL. Không encode toàn bộ HTML bằng URL encoder hoặc URL bằng HTML encoder rồi bỏ qua bước còn lại.

## 7. Double encoding và decode sai tầng

Double encoding xảy ra khi một giá trị đã được encode lại. Ví dụ, dấu và được encode thành &amp;; nếu chuỗi đã encode lại được xử lý như dữ liệu thô và encode thêm lần nữa, người dùng có thể nhìn thấy &amp; thay vì dấu và. Vấn đề này thường xuất hiện khi ứng dụng lưu HTML-encoded value rồi template engine lại auto-escape.

Giải pháp là lưu giá trị nghiệp vụ ở dạng canonical, không lưu sẵn HTML-encoded để tái sử dụng. Mỗi điểm xuất chọn encoder đúng một lần. Nếu một trường được xuất ở nhiều vị trí, hãy encode riêng cho từng context.

Không cố sửa double encoding bằng cách decode entity trên dữ liệu không tin cậy trước khi render. HTML entity decoding có thể biến chuỗi thành ký tự có ý nghĩa cú pháp; nếu sau đó đưa vào sink mà không encode lại, ứng dụng có thể tạo lỗ hổng. Hãy xác định nguồn dữ liệu, số lần biến đổi và điểm xuất, rồi giữ một quy ước rõ ràng: business value chưa encode; encoder chạy ở sink.

## 8. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nối dữ liệu vào attribute không quote | Dữ liệu có thể kết thúc giá trị hoặc tạo attribute mới. | Luôn quote giá trị động và dùng auto-escaping. |
| Quote nhưng không encode delimiter | Dấu nháy có thể đóng attribute. | Encode dấu nháy theo quoted attribute context. |
| Chỉ escape dấu nháy | Dấu và hoặc dấu góc nhọn có thể gây parsing khác dự kiến. | Dùng HTML attribute encoder đã kiểm chứng. |
| Dùng encoder cho sai delimiter | Encoder double-quote không bảo vệ single-quoted value và ngược lại. | Chọn một quy ước quote và encoder phù hợp. |
| Cho người dùng chọn tên attribute | Có thể tạo event handler hoặc attribute nguy hiểm. | Tên attribute là hằng số hoặc allowlist do ứng dụng quản lý. |
| HTML-escape URL nhưng không validate scheme | URL không được phép vẫn có thể được điều hướng. | Validate URL semantics trước, rồi HTML-escape. |
| HTML-escape dữ liệu cho event handler | Nội dung vẫn được phân tích như JavaScript. | Không tạo inline event handler từ dữ liệu. |
| Dùng raw/unescaped template tùy tiện | Bỏ qua output encoding mặc định. | Chỉ xuất HTML thô sau sanitizer chuyên dụng. |
| Encode trước khi lưu rồi encode lại | Double encoding và dữ liệu phụ thuộc sink. | Lưu canonical value, encode tại điểm xuất. |

## 9. Kiểm thử quoted attribute

Kiểm thử phải xác minh kết quả trong DOM sau khi trình duyệt parse HTML, không chỉ so sánh chuỗi HTML được tạo. Với template server-side, cần kiểm tra output và parse nó bằng browser test hoặc HTML parser tương ứng.

| Nhóm kiểm thử | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Quote delimiter | Dấu nháy kép trong double-quoted value; dấu nháy đơn trong single-quoted value. | Giá trị vẫn nằm trong một attribute, không tạo attribute mới. |
| HTML metacharacters | &, <, >, dấu nháy và chuỗi giống character reference. | Hiển thị/đọc lại đúng giá trị dữ liệu, không tạo markup. |
| Whitespace | Space, tab, CR và LF. | Không làm thay đổi cấu trúc attribute; validation áp dụng theo nghiệp vụ. |
| Unquoted attribute | Dữ liệu chứa khoảng trắng, dấu =, quote hoặc backtick. | Template không tạo unquoted dynamic attribute; nếu gặp thì từ chối hoặc xử lý theo encoder chuyên dụng. |
| URL attribute | Scheme không cho phép, hostname gần giống, userinfo, port và URL tương đối. | Chỉ URL đáp ứng allowlist mới được gán. |
| Event handler | Dữ liệu gửi vào các trường on*. | Ứng dụng từ chối hoặc không hỗ trợ; không có event handler được tạo từ input. |
| Template behavior | Auto-escape bật/tắt, raw helper, nested template. | Đường đi mặc định escape; đường raw bị giới hạn và có kiểm soát. |
| Double encoding | Giá trị thô và giá trị chứa entity đã encode. | Không encode hai lần ngoài ý muốn; không decode dữ liệu tùy tiện trước khi render. |
| DOM verification | Parse output và kiểm tra attribute/node thực tế. | Không phát sinh node, attribute hoặc handler ngoài template dự kiến. |

Nên thêm test hồi quy cho từng template có dữ liệu động. Kiểm tra cả đường render lỗi, email HTML, trang quản trị, thông báo và component dùng lại; XSS thường xuất hiện ở một sink ít được chú ý chứ không chỉ ở form chính.

## 10. Checklist review

1. Giá trị động có luôn nằm trong quoted attribute không?
2. Delimiter là dấu nháy kép hay đơn, và encoder có khớp với context đó không?
3. Framework/template engine có auto-escape tại đúng vị trí attribute không?
4. Tên attribute có cố định hoặc được allowlist bởi ứng dụng không?
5. Dữ liệu có bị đưa vào on*, style, srcdoc hoặc attribute có semantics đặc biệt không?
6. Với href, src, action và formaction, URL có được parse và kiểm tra scheme/host trước khi render không?
7. Có dùng DOM API thay cho nối chuỗi HTML khi tạo phần tử động không?
8. Dữ liệu nghiệp vụ có được lưu ở dạng chưa output-encoded và encode đúng một lần tại sink không?
9. Có test với quote, ampersand, dấu góc nhọn, whitespace, entity và URL không được phép không?
10. Test có xác minh DOM thực tế và các template/component phụ không?

Quoted attribute tạo ra ranh giới rõ ràng cho giá trị động, còn attribute encoding bảo đảm các ký tự dữ liệu không thể kết thúc hoặc thay đổi cú pháp của ranh giới đó. Để an toàn, hãy luôn quote giá trị, dùng auto-escaping hoặc encoder đúng context, giữ tên attribute dưới quyền kiểm soát của ứng dụng và kiểm tra semantics riêng cho URL, JavaScript, CSS hoặc HTML lồng nhau.
