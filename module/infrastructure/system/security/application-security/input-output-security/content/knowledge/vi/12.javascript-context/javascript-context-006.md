# Context encoder phải phù hợp cả script và HTML bao quanh

Khi dữ liệu được chèn vào JavaScript nằm bên trong một tài liệu HTML, dữ liệu đi qua ít nhất hai bộ phân tích cú pháp: HTML parser xử lý tài liệu trước, sau đó JavaScript parser xử lý nội dung của phần tử `script`. Vì vậy, chỉ dùng JavaScript string escaping hoặc `JSON.stringify` chưa đủ để bảo vệ một đoạn script nội tuyến. Dữ liệu phải an toàn với cả context JavaScript bên trong và context HTML bao quanh nó.

Trong thiết kế input/output security, đây là ví dụ điển hình của context lồng nhau. Một chuỗi có thể được escape đúng với cú pháp JavaScript nhưng vẫn chứa chuỗi kết thúc thẻ script khiến HTML parser đóng phần tử sớm. Cách ưu tiên là không nhúng dữ liệu động vào mã JavaScript: tải dữ liệu qua JSON endpoint, dùng DOM API để hiển thị, hoặc dùng cơ chế serialize dành riêng cho việc nhúng JSON trong HTML nếu thật sự cần bootstrap data.

## 1. Hai parser, hai ranh giới khác nhau

Xét một tài liệu HTML có JavaScript nội tuyến:

~~~html
<script>
  const displayName = '...';
  renderProfile(displayName);
</script>
~~~

Trình duyệt không chuyển toàn bộ tài liệu cho JavaScript parser ngay lập tức. HTML parser trước tiên tìm và phân tích phần tử `script`, xác định ranh giới nội dung của nó, rồi mới chuyển phần nội dung script cho JavaScript engine.

Điều này có hệ quả quan trọng: HTML parser không hiểu dấu nháy đơn hoặc dấu nháy kép trong biểu thức JavaScript. Một chuỗi như `</script>` có thể kết thúc phần tử script ngay cả khi nó xuất hiện bên trong một JavaScript string literal. JavaScript parser chưa có cơ hội diễn giải dấu nháy đó.

Ví dụ rủi ro:

~~~html
<script>
  const profile = {
    name: 'USER_VALUE'
  };
</script>
~~~

Nếu `USER_VALUE` chứa chuỗi đóng script rồi thêm markup, HTML parser có thể kết thúc phần tử `script` tại đó. Phần còn lại được phân tích như HTML. JavaScript string encoder có thể đã bảo vệ dấu nháy, nhưng không nhất thiết ngăn được HTML parser nhìn thấy `</script>`.

Vì vậy, khi dữ liệu nằm trong script nội tuyến, phải xem xét hai lớp:

1. **JavaScript context:** dữ liệu có thể làm thay đổi string literal, template literal, expression hoặc cấu trúc mã không?
2. **HTML script context:** chuỗi có chứa dấu hiệu mà HTML parser nhận diện là kết thúc phần tử `script` hoặc thay đổi cách phân tích tài liệu không?

Bảo vệ một lớp không đồng nghĩa bảo vệ lớp còn lại.

## 2. Vì sao HTML escaping và JavaScript escaping không thay thế nhau?

Mỗi encoder phục vụ một grammar cụ thể. HTML text encoder biến ký tự có ý nghĩa markup thành dạng hiển thị trong HTML text. HTML attribute encoder bảo vệ giá trị thuộc tính. JavaScript string encoder bảo vệ một literal theo cú pháp JavaScript. JSON serializer tạo cấu trúc JSON hợp lệ. Chúng không thể dùng thay thế lẫn nhau.

| Vị trí chèn | Parser/context | Kiểm soát phù hợp |
|---|---|---|
| Nội dung text giữa các thẻ HTML | HTML text | `textContent` hoặc HTML text encoding |
| Giá trị thuộc tính HTML có dấu nháy | HTML attribute | Attribute encoding và luôn đặt giá trị trong dấu nháy |
| JavaScript string trong file `.js` | JavaScript string literal | Tránh nối mã; nếu bắt buộc, dùng serializer/encoder cho đúng literal |
| JavaScript inline trong HTML | HTML script data rồi JavaScript | Cần bảo vệ cả ranh giới script của HTML và cú pháp dữ liệu bên trong |
| JSON nhúng trong phần tử `script` | HTML script data rồi JSON parser | JSON serialization an toàn cho HTML script context |
| Event handler như `onclick` | HTML attribute rồi JavaScript handler | Tránh inline handler; dùng `addEventListener` |

Trong phần tử `script`, HTML parser dùng chế độ phân tích script data. HTML character references như `&lt;` không được xử lý như trong HTML text thông thường. Vì vậy, thay `<` bằng `&lt;` không phải cách đáng tin cậy để bảo vệ nội dung script; nó có thể làm thay đổi dữ liệu mà JavaScript nhận được mà vẫn không giải quyết đúng ranh giới.

Tương tự, JavaScript escaping đơn thuần có thể chuyển dấu nháy thành escape sequence nhưng vẫn để nguyên ký tự `<` trong `</script>`. HTML parser có thể nhận diện end tag trước khi JavaScript parser xử lý string literal.

## 3. Lựa chọn tốt nhất: không nhúng dữ liệu vào JavaScript source

Nếu trang cần thông tin hồ sơ, cấu hình hoặc dữ liệu API, hãy tải dữ liệu như dữ liệu. Một cách rõ ràng là dùng endpoint JSON và JavaScript tĩnh trong file riêng:

~~~html
<p id="display-name"></p>
<script src="/assets/profile-page.js" defer></script>
~~~

~~~js
// /assets/profile-page.js
const response = await fetch('/api/profile', {
  credentials: 'same-origin'
});

if (!response.ok) {
  throw new Error('Could not load profile');
}

const profile = await response.json();
document.querySelector('#display-name').textContent = profile.displayName;
~~~

HTML document chứa cấu trúc cố định. File JavaScript cũng là mã tĩnh, không có chuỗi dữ liệu người dùng được nối vào source. JSON parser tạo object dữ liệu, còn `textContent` hiển thị tên như văn bản.

Cách này tách ba trách nhiệm: endpoint trả dữ liệu theo JSON, JavaScript xử lý object, DOM API đặt nội dung. JSON serialization không tự bảo đảm dữ liệu an toàn ở mọi sink; nếu sau đó đưa `profile.displayName` vào `innerHTML`, rủi ro XSS vẫn xuất hiện.

## 4. Truyền dữ liệu qua HTML attribute khi phù hợp

Với dữ liệu nhỏ cần có sẵn khi trang tải, có thể dùng thuộc tính `data-*` và đọc qua `dataset`. Template phải tự động escape đúng HTML attribute context, và thuộc tính luôn được đặt trong dấu nháy:

~~~html
<div id="profile" data-display-name="{{ displayName }}"></div>
<p id="display-name"></p>
~~~

~~~js
const profileElement = document.querySelector('#profile');
const displayName = profileElement.dataset.displayName;
document.querySelector('#display-name').textContent = displayName;
~~~

Cú pháp `{{ displayName }}` chỉ là ký hiệu minh họa; cần xác nhận template engine đang bật auto-escaping cho HTML attribute. Không dùng cú pháp đánh dấu HTML an toàn như `safe`, `raw` hoặc triple braces cho dữ liệu này.

Attribute encoding bảo vệ ranh giới thuộc tính HTML. Khi đọc `dataset`, trình duyệt trả giá trị thuộc tính đã được parse; JavaScript nhận một string bình thường. Sau đó vẫn phải chọn sink phù hợp: dùng `textContent` cho text, kiểm tra URL trước khi gán `href`, và không chuyển dữ liệu sang `innerHTML`.

## 5. Khi cần bootstrap JSON trong tài liệu HTML

Một số ứng dụng cần đưa trạng thái ban đầu vào trang để tránh request bổ sung. Có thể đặt JSON trong phần tử `script` có MIME type dữ liệu, ví dụ `application/json`, rồi đọc bằng `textContent` và `JSON.parse`.

Tuy nhiên, `type="application/json"` không làm HTML parser bỏ qua quy tắc đóng thẻ `script`. Phần tử vẫn được HTML parser phân tích như một script element về ranh giới thẻ. Nếu JSON chứa chuỗi `</script>`, nó vẫn có thể kết thúc phần tử sớm.

Ví dụ không đủ an toàn:

~~~html
<script id="bootstrap" type="application/json">
  {{ JSON.stringify(initialState) }}
</script>
~~~

`JSON.stringify` tạo JSON hợp lệ nhưng không tự escape các ký tự theo yêu cầu của HTML script context. Không giả định JSON hợp lệ đồng nghĩa với an toàn khi nhúng trực tiếp vào HTML.

Nếu cần nhúng JSON, dùng helper hoặc serializer được framework thiết kế riêng cho HTML script context. Serializer đó phải đảm bảo các chuỗi dữ liệu không thể tạo ra end tag `script` khi HTML parser đọc tài liệu. Một cách phổ biến là biểu diễn `<` dưới dạng escape JSON `\u003c`; khi JSON được parse, giá trị gốc được khôi phục.

Ví dụ minh họa cơ chế serialize an toàn cho HTML script context:

~~~js
function serializeJsonForHtmlScript(value) {
  return JSON.stringify(value)
    .replace(/</g, '\\u003c')
    .replace(/>/g, '\\u003e')
    .replace(/&/g, '\\u0026')
    .replace(/\u2028/g, '\\u2028')
    .replace(/\u2029/g, '\\u2029');
}
~~~

Dùng kết quả của serializer trong phần tử dữ liệu:

~~~html
<script id="bootstrap" type="application/json">
  SAFE_JSON_FROM_SERVER
</script>
~~~

~~~js
const element = document.querySelector('#bootstrap');
const initialState = JSON.parse(element.textContent);
~~~

Đoạn mã trên minh họa ý tưởng; trong ứng dụng thực tế, ưu tiên helper chính thức của framework hoặc thư viện đã được kiểm chứng cho việc nhúng JSON vào HTML. Nếu tự triển khai serializer, cần review kỹ escaping, xử lý Unicode line separator, giá trị không phải JSON và hành vi khi nâng cấp runtime. Không thay thế nó bằng `JSON.stringify` đơn thuần hoặc một hàm JavaScript string escape chung.

Sau khi parse, dữ liệu vẫn không tin cậy. Chỉ đọc các field cần thiết, xác thực schema và dùng sink an toàn khi hiển thị.

## 6. Tránh inline event handler và context lồng nhau khó kiểm soát

Một thuộc tính như `onclick` tạo ra context lồng nhau: HTML parser trước tiên xử lý giá trị thuộc tính, sau đó trình duyệt biên dịch nội dung thành JavaScript handler. Nếu dữ liệu được chèn vào chuỗi handler, nó phải thỏa mãn cả quy tắc HTML attribute và JavaScript. Việc tự kết hợp hai encoder rất dễ sai thứ tự hoặc bỏ sót một lớp.

Ví dụ nên tránh:

~~~html
<button onclick="showMessage('USER_VALUE')">Open</button>
~~~

Hãy đăng ký handler trong JavaScript và truyền dữ liệu qua thuộc tính đã được HTML attribute encoder xử lý hoặc qua một cấu trúc dữ liệu an toàn:

~~~html
<button id="open-profile" data-profile-id="{{ profileId }}">Open</button>
~~~

~~~js
const button = document.querySelector('#open-profile');
button.addEventListener('click', () => {
  openProfile(button.dataset.profileId);
});
~~~

Giữ JavaScript source cố định giúp tránh phải encode dữ liệu như một đoạn mã. Nếu `profileId` có định dạng cụ thể, validation theo schema vẫn cần thiết; attribute escaping chỉ bảo vệ cú pháp HTML attribute.

Các vị trí lồng nhau khác cũng cần xem xét theo từng parser: URL trong HTML attribute, CSS trong thuộc tính `style`, JSON trong HTML script, hoặc JavaScript được sinh từ template. Hãy xác định thứ tự parser thực sự xử lý dữ liệu rồi chọn encoder cho từng ranh giới. Cách tốt hơn thường là loại bỏ một lớp context bằng API cấu trúc.

## 7. Template engine và context-aware encoding

Không phải mọi template engine đều tự động chọn encoder chính xác cho mọi vị trí. Một số engine mặc định chỉ HTML-escape; một số hỗ trợ context-aware escaping; một số cho phép tắt escaping bằng cú pháp đặc biệt. Cần biết rõ engine đang dùng và vị trí dữ liệu được chèn.

Các nguyên tắc khi dùng template:

- Bật auto-escaping và giữ template source do ứng dụng kiểm soát.
- Không dùng `safe`, `raw`, triple braces hoặc helper tương đương cho input không tin cậy.
- Không ghép dữ liệu vào nội dung JavaScript inline bằng phép nối chuỗi.
- Dùng helper serialize JSON chuyên dụng khi cần nhúng dữ liệu vào script context.
- Với thuộc tính HTML, đặt giá trị trong dấu nháy và dùng attribute escaping.
- Tránh event handler inline; đăng ký sự kiện bằng JavaScript.
- Nếu template engine không hỗ trợ context cần thiết, thay đổi cách truyền dữ liệu thay vì tự đoán một hàm escape chung.

Tên helper như `escapeJs`, `escapeHtml` hoặc `json` không đủ để kết luận an toàn. Phải biết helper đó xử lý context nào, có xử lý cả HTML parser bao quanh hay không, và framework có đảm bảo thứ tự render đúng hay không.

## 8. Những lỗi phổ biến

| Cách làm sai | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Dùng JS string encoder rồi nhúng vào `<script>` | HTML parser có thể kết thúc script trước khi JS parser chạy | Tránh inline data; nếu cần thì dùng serializer an toàn cho HTML script context |
| Dùng `JSON.stringify` rồi chèn trực tiếp vào script | JSON hợp lệ vẫn có thể chứa `</script>` | Dùng framework helper dành riêng cho HTML script embedding |
| HTML-escape chuỗi trong script | Script data không xử lý HTML character references như HTML text thông thường | Dùng JSON/JS serializer đúng context |
| Nghĩ `type="application/json"` loại bỏ rủi ro end tag | HTML parser vẫn nhận diện `</script>` | Escape `<` theo serializer an toàn cho script element |
| Dùng inline `onclick` với input động | Giá trị đi qua cả HTML attribute và JavaScript handler parser | Dùng `addEventListener` và truyền dữ liệu riêng |
| Dùng template `safe` hoặc raw output | Tắt escaping có thể biến input thành markup/script | Giữ auto-escaping hoặc sanitize HTML khi có nhu cầu rõ ràng |
| Parse JSON xong đưa field vào `innerHTML` | JSON parsing không làm dữ liệu an toàn với HTML sink | Dùng `textContent` hoặc sanitizer nếu cần rich HTML |
| Chỉ kiểm tra trang ban đầu | Dữ liệu có thể đi vào widget, modal hoặc trang quản trị khác | Theo dõi toàn bộ source-to-sink path |

## 9. Kiểm thử các ranh giới HTML và JavaScript

Kiểm thử phải chạy qua trình duyệt hoặc HTML parser thực tế, vì việc chỉ kiểm tra chuỗi sau encode không chứng minh parser sẽ tạo ra DOM đúng.

Các trường hợp nên có:

- Chuỗi chứa `</script>` và biến thể chữ hoa/thường như `</ScRiPt>`.
- Dấu nháy đơn, dấu nháy kép, backtick, dấu gạch chéo ngược và `${...}` khi dữ liệu có thể đi vào JavaScript string hoặc template literal.
- Ký tự `<`, `>`, `&`, HTML entity, newline, U+2028 và U+2029.
- JSON có object/array lồng nhau, chuỗi rỗng, null và giá trị Unicode.
- Dữ liệu đặt trong HTML text, quoted attribute, `data-*`, script inline và script `application/json`.
- Nội dung lưu trữ được hiển thị lại trên trang quản trị, modal, email preview hoặc widget.

Kiểm tra kết quả ở nhiều lớp: script element có bị đóng sớm không, DOM có phát sinh node ngoài dự kiến không, JavaScript có chạy đúng không, JSON có parse lại đúng giá trị ban đầu không và dữ liệu hiển thị có còn là text không. Không chỉ assert rằng response có chứa một chuỗi escape cụ thể; serializer có thể có nhiều dạng biểu diễn tương đương.

Trong code review, tìm `innerHTML`, `document.write`, inline event handler, template raw output, chuỗi `<script>` có interpolation và các helper đánh dấu nội dung là safe. Với từng vị trí, ghi rõ parser nào xử lý trước, parser nào xử lý sau và encoder nào bảo vệ mỗi ranh giới.

## 10. Checklist triển khai

- [ ] Không nhúng dữ liệu động vào JavaScript source nếu có thể truyền qua JSON endpoint hoặc DOM data API.
- [ ] Dùng file JavaScript tĩnh và `textContent` khi chỉ cần hiển thị dữ liệu.
- [ ] Nhớ rằng HTML parser xử lý ranh giới `<script>` trước JavaScript parser; dấu nháy JS không bảo vệ end tag HTML.
- [ ] Không coi JavaScript string escaping, HTML escaping và JSON serialization là các cơ chế thay thế nhau.
- [ ] Nếu dùng `data-*`, bật HTML attribute auto-escaping, đặt giá trị trong dấu nháy và dùng sink an toàn sau khi đọc.
- [ ] Nếu nhúng JSON trong script element, dùng serializer được thiết kế cho HTML script context; không dùng `JSON.stringify` đơn thuần.
- [ ] Xác nhận cả `type="application/json"` vẫn chịu quy tắc kết thúc phần tử `script` của HTML parser.
- [ ] Tránh inline event handler; dùng `addEventListener`.
- [ ] Giữ template source cố định, bật auto-escaping và tránh helper `safe/raw` cho input.
- [ ] Sau khi parse JSON, validate schema và tiếp tục coi field là dữ liệu không tin cậy.
- [ ] Kiểm thử end tag script, dấu nháy, backtick, Unicode separator và các context lồng nhau trong trình duyệt.

Khi dữ liệu nằm trong JavaScript được nhúng trong HTML, phải bảo vệ cả cú pháp JavaScript lẫn ranh giới mà HTML parser nhận diện. Cách giảm lỗi tốt nhất là giữ mã tĩnh, truyền dữ liệu qua API cấu trúc và đặt nó vào DOM bằng text API. Chỉ khi thực sự cần nhúng bootstrap data mới dùng serializer dành riêng cho HTML script context, sau đó vẫn xử lý dữ liệu như input không tin cậy.
