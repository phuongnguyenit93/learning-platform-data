# textContent an toàn: hiển thị dữ liệu không tin cậy mà không phân tích thành HTML

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích chính xác `Node.textContent` làm gì khi **đọc** và khi **ghi** vào một DOM node.
2. Hiểu vì sao gán dữ liệu vào `textContent` của một **phần tử hiển thị văn bản** thường ngăn DOM-based XSS do dữ liệu bị phân tích thành HTML, trong khi `innerHTML` có ranh giới bảo mật khác.
3. Phân biệt `textContent`, `innerText`, `innerHTML`, `createTextNode`, `insertAdjacentText`, `value` và các cách thêm node bằng DOM APIs.
4. Xây giao diện an toàn với text thuần, danh sách, bình luận, bảng, thông báo và kết quả tìm kiếm bằng JavaScript, không tự nối HTML từ dữ liệu người dùng.
5. Nhận diện giới hạn quan trọng: `textContent` **không phải sanitizer tổng quát**; ghi vào `script`, `style` hay dùng chuỗi đó ở các sink khác vẫn có thể nguy hiểm.
6. Chọn biện pháp theo ngữ cảnh đối với URL, HTML attributes, CSS, rich HTML, Markdown, framework escape bypass và nội dung được lưu trữ.
7. Viết unit/integration tests kiểm tra **DOM structure thực tế**, không chỉ dựa vào việc một chuỗi kiểm thử có thực thi hay không.

Bài thuộc chương **JavaScript và DOM** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu các lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Đề bài trực tiếp ở đây là **textContent an toàn**: làm sao bảo toàn ranh giới giữa chuỗi dữ liệu và cấu trúc DOM khi hiển thị nội dung từ những nguồn không đáng tin.

## 1. Quy tắc cốt lõi: dữ liệu phải đi vào text node

Giả sử một dịch vụ nhận tên hiển thị từ người dùng:

~~~json
{
  "displayName": "O'Neil <developer>"
}
~~~

Tên có dấu nháy, dấu `<` và `>` vẫn có thể là **dữ liệu hợp lệ**. Mục tiêu giao diện là hiển thị nguyên văn:

~~~text
O'Neil <developer>
~~~

Đường triển khai nên dùng:

~~~javascript
const target = document.getElementById("display-name");
const displayName = profile.displayName;

target.textContent = displayName;
~~~

Gán `textContent` vào một phần tử HTML thông thường như `div`, `span` hoặc `p` sẽ thay nội dung con của phần tử bằng **một text node chứa chuỗi dữ liệu** (hoặc xóa nội dung khi gán chuỗi rỗng). Browser không dùng HTML parser để biến dấu `<` trong chuỗi thành một element mới.

**Điểm an toàn nằm ở DOM sink**, không nằm ở việc tên người dùng không chứa một vài ký tự đặc biệt. Ký tự có cú pháp HTML được giữ như văn bản.

So sánh với cách sai:

~~~javascript
// SAI: giá trị chưa đáng tin được xử lý như HTML markup.
target.innerHTML = displayName;
~~~

Với `innerHTML`, trình duyệt phân tích chuỗi như một HTML fragment. Thẻ, thuộc tính, liên kết hoặc event handler trong dữ liệu có thể tạo DOM khác ý định. Không phải mọi chuỗi đưa vào `innerHTML` đều thực thi JavaScript, nhưng **đã mở một ranh giới diễn giải HTML** không cần thiết cho nhu cầu hiển thị tên.

## 2. textContent thuộc API nào?

`textContent` là property của **DOM Node**, được triển khai trên nhiều loại node như `Element` và `Text`. Chức năng cụ thể tùy node:

| Loại node | Đọc `textContent` | Ghi `textContent` |
|---|---|---|
| `Element` thông thường | Nối nội dung của các text node hậu duệ (không dựa vào layout) | Thay các node con bằng nội dung text mới |
| `Text` | Nội dung ký tự của text node | Thay dữ liệu ký tự trong text node |
| `DocumentFragment` | Lấy nội dung text từ các node bên trong | Thay children bằng text mới |
| `Document` hoặc `DocumentType` | Theo DOM API, giá trị thường là `null` | Không phải cách cập nhật nội dung document |

Đối với **phần tử HTML hiển thị nội dung văn bản**, cách ghi `element.textContent = data` là sink an toàn cho mục đích render text. Đây là phạm vi mà câu “`textContent` an toàn” có ý nghĩa thực tế.

Không nên diễn giải câu đó thành “bất kỳ `textContent` nào ở bất kỳ đâu đều không thể dẫn đến thực thi mã”. Chẳng hạn phần tử `script` và `style` có **ngữ nghĩa riêng** khi được browser sử dụng; bài sẽ phân tích ở mục sau.

### Có cần HTML-escape trước khi gán textContent không?

Không. Nếu chuỗi đã được HTML-encode như `&lt;developer&gt;` rồi đưa vào `textContent`, browser sẽ hiển thị chính các ký tự `&lt;` và `&gt;`, không tự decode chúng thành dấu `<` và `>` trong cách gán này.

~~~javascript
const box = document.createElement("div");

box.textContent = "<b>Xin chào</b>";
// Trên màn hình hiển thị: <b>Xin chào</b>
// Không tạo một element <b> bên trong box.

box.textContent = "&lt;b&gt;Xin chào&lt;/b&gt;";
// Trên màn hình hiển thị: &lt;b&gt;Xin chào&lt;/b&gt;
// Đã làm dữ liệu bị double-encode ở mức trải nghiệm hiển thị.
~~~

**Nguyên tắc:** hãy truyền **giá trị văn bản gốc** tới DOM text APIs; dùng output encoding khi *tự xây một HTML string* cho ngữ cảnh HTML thích hợp.

## 3. Luồng dữ liệu và điểm vượt ranh giới tin cậy

~~~mermaid
flowchart LR
    A["Nguồn không tin cậy: input / API / DB / URL / webhook"] --> B["Parse dữ liệu và validate schema"]
    B --> C["Chuỗi dữ liệu"]
    C --> D{"DOM sink"}
    D -->|textContent hoặc createTextNode| E["Text node: hiển thị nguyên văn"]
    D -->|innerHTML hoặc HTML parser| F["HTML element/attribute tree"]
    F --> G["Nguy cơ XSS/HTML injection nếu không kiểm soát"]
    E --> H["UI hiển thị"]
    G --> H
~~~

Nguồn dữ liệu chưa đáng tin không chỉ có request hiện tại. Có thể là:

- Dữ liệu nhập từ form, query parameter, URL fragment, `postMessage` hoặc storage phía client.
- JSON API, GraphQL response, database record, cache, search index, log.
- Nội dung từ diễn đàn, chat, bình luận, hồ sơ, email và tài liệu bên ngoài.
- Dữ liệu import CSV/XML, filename, metadata hoặc phản hồi của một dịch vụ tích hợp.
- Nội dung sinh bởi AI/agent, kể cả khi được một backend nội bộ trả về.

Khi nguồn đã được lưu, một chỗ render sai vẫn có thể tạo **Stored XSS**. Khi lỗi nằm ở JavaScript thao tác DOM, nó cũng có thể được mô tả là **DOM-based XSS**. “Stored” nói về vòng đời dữ liệu; “DOM-based” nói về nơi ranh giới bị phá vỡ. Hai khái niệm có thể cùng xuất hiện.

### Quy tắc bất biến

~~~text
source không tin cậy
  -> parse/validate
  -> giá trị thuộc một kiểu dữ liệu
  -> textContent trên phần tử hiển thị
  -> browser chỉ có text node, không có markup từ giá trị đó
~~~

Nếu dữ liệu được chuyển tiếp sang URL, CSS, JavaScript source hoặc một HTML parser ở bước khác thì cần đánh giá **một ranh giới mới**, không dựa vào việc nó đã từng đi qua `textContent`.

## 4. Ví dụ trực quan: cùng một chuỗi, hai DOM khác nhau

Chuẩn bị:

~~~html
<section>
  <div id="safe-target"></div>
  <div id="unsafe-target"></div>
</section>
~~~

JavaScript minh họa:

~~~javascript
const sample =
  '<img src="missing-example.png" onerror="console.log(1)">';

const safe = document.getElementById("safe-target");
const unsafe = document.getElementById("unsafe-target");

safe.textContent = sample;
unsafe.innerHTML = sample; // Chỉ minh họa lỗi, không dùng cho input thật.

console.log(safe.querySelector("img"));   // null
console.log(unsafe.querySelector("img")); // HTMLImageElement
console.log(safe.textContent === sample); // true
~~~

Điểm khác nằm ở **cấu trúc DOM**:

| Kiểm tra | Gán `textContent` | Gán `innerHTML` |
|---|---|---|
| Chuỗi `<img ...>` có hiện ra dưới dạng chữ? | Có | Không, được parse thành element |
| Có `img` node được tạo từ dữ liệu? | Không | Có |
| Có event-handler attribute được tạo từ dữ liệu? | Không | Có thể có |
| Có cần rich HTML sanitization? | Không, vì không parse HTML cho text | Có nếu nguồn HTML không tin cậy và thật sự cần markup |
| Có thể làm mất descendants hiện có? | Có, setter thay children | Có, setter cũng thay descendants |

Trong môi trường thử nghiệm, không cần dựa vào việc event handler thực thi để kết luận về injection. Một CSP có thể chặn handler nhưng **DOM vẫn bị biến đổi không mong muốn**. Test tốt nên assert `querySelector("img") === null` ở đường render văn bản thuần.

## 5. textContent, innerHTML và innerText khác nhau thế nào?

| API | Có parse chuỗi thành HTML? | Giá trị thường dùng | Ghi chú |
|---|---|---|---|
| `element.textContent = data` | **Không** đối với HTML element thông thường | Hiển thị văn bản thuần | Ưu tiên cho text do user cung cấp |
| `element.innerHTML = data` | **Có** | Render HTML fragments | Cần HTML tin cậy/sanitized đúng policy |
| `element.outerHTML = data` | **Có** | Thay chính element bằng HTML | Có thể biến dữ liệu thành cấu trúc mới |
| `element.innerText = data` | Không diễn giải chuỗi thành raw HTML | Hiển thị text theo ngữ nghĩa rendered text | Phụ thuộc layout/CSS hơn, setter có thể tạo line breaks |
| `document.createTextNode(data)` | Không | Tạo text node độc lập | Tốt khi xây DOM có cấu trúc |
| `element.insertAdjacentText(..., data)` | Không | Chèn text tại vị trí xác định | Không đồng nghĩa với `insertAdjacentHTML` |
| `element.append(data)` | Với argument là string: tạo text node | Thêm text sau children hiện có | Chú ý `Node` argument là node thật |
| `element.replaceChildren(data)` | Với argument là string: tạo text node | Thay children bằng text | Cũng nhận node objects, cần kiểm nguồn |

`innerText` không phải một “phiên bản bảo mật hơn” của `textContent`. Nó phản ánh **rendered text** và có thể gây tính toán layout/reflow khi đọc. `textContent` làm việc với nội dung text trong DOM, không yêu cầu đọc layout. Với nhu cầu hiển thị dữ liệu thuần, `textContent` thường đơn giản và dễ dự đoán hơn.

### Đọc textContent không tương đương đọc những gì người dùng thấy

~~~html
<div id="box">
  <span>Hiển thị</span>
  <span hidden>Nội dung bị ẩn</span>
</div>
~~~

~~~javascript
const box = document.getElementById("box");
console.log(box.textContent);
// Bao gồm text ở các descendants, kể cả phần tử hidden;
// có thể kèm whitespace/newlines do HTML source tạo ra.
~~~

Đừng dùng `textContent` làm căn cứ xác định một dữ liệu có được phép hiển thị hoặc export hay không. Nó là **DOM property**, không phải bộ kiểm quyền, bộ lọc PII hay “chỉ đọc text đang thấy trên màn hình”.

## 6. Cập nhật nhiều lần mà không sinh HTML injection

Một vùng thông báo có thể thay đổi khi request hoàn thành:

~~~html
<p id="status-message" role="status" aria-live="polite"></p>
~~~

~~~javascript
const statusMessage = document.getElementById("status-message");

function setStatus(message) {
  if (typeof message !== "string" || message.length > 500) {
    throw new TypeError("Invalid status message");
  }
  statusMessage.textContent = message;
}

setStatus("Đã lưu: O'Neil <manager>");
~~~

Khi chạy lại `setStatus`, nội dung văn bản cũ được thay, không tích lũy một chuỗi HTML được parser xử lý. Cách này phù hợp cho toast, error message, tên tài liệu, nhãn trạng thái, kết quả tìm kiếm và preview text.

Tuy nhiên:

- Gán `textContent` cho parent có thể xóa **toàn bộ child elements** và event listeners gắn trực tiếp vào những children đã bị xóa.
- Nếu parent có controls, icons hoặc rich structure, hãy gán text vào **phần tử con dành riêng cho text**, không ghi đè root của widget.
- Đừng chèn raw server error message có secret/stack trace: `textContent` ngăn HTML injection nhưng không ngăn **rò rỉ dữ liệu nội bộ**.
- Nội dung quá dài vẫn gây ảnh hưởng UX/bộ nhớ/layout; validate length theo hợp đồng.

## 7. Xây DOM có cấu trúc: createElement + textContent

Nếu giao diện cần icon, thẻ, danh sách hoặc liên kết, **không phải** lúc nào cũng phải dùng `innerHTML`. Có thể tạo những element cố định bằng DOM APIs, rồi đặt dữ liệu vào các text node.

Ví dụ render một bình luận:

~~~javascript
function renderComment(comment) {
  if (
    !comment ||
    typeof comment.author !== "string" ||
    typeof comment.body !== "string"
  ) {
    throw new TypeError("Invalid comment");
  }

  const article = document.createElement("article");
  article.className = "comment";

  const author = document.createElement("strong");
  author.className = "comment-author";
  author.textContent = comment.author;

  const body = document.createElement("p");
  body.className = "comment-body";
  body.textContent = comment.body;

  article.append(author, body);
  return article;
}

const root = document.getElementById("comment-list");
const comment = {
  author: 'Người dùng <trưởng nhóm>',
  body: '<img src=x onerror="console.log(1)">'
};

root.appendChild(renderComment(comment));
~~~

Trong ví dụ:

1. Các tên tag `article`, `strong` và `p` được **mã nguồn quyết định**.
2. Dữ liệu của client đi vào `textContent`, không quyết định tag, event handler hoặc attribute names.
3. `className` có giá trị hằng do code định nghĩa, không được suy ra từ raw `comment.body`.
4. DOM structure được tạo rõ ràng, dễ test bằng `querySelector`.
5. Dù comment đã được lấy từ database, nó vẫn phải được coi là dữ liệu không tin cậy ở sink.

Về phân quyền, caller tạo bình luận cần quyền ghi; người xem cần quyền đọc. `textContent` xử lý **rendering**, không tự kiểm tra người dùng có được phép thấy comment này không.

## 8. Danh sách và bảng: tránh nối HTML trong vòng lặp

Pattern dễ gặp:

~~~javascript
// SAI: biến cả mảng tên thành một HTML string chưa được encode.
list.innerHTML = names
  .map((name) => "<li>" + name + "</li>")
  .join("");
~~~

Hướng an toàn:

~~~javascript
function renderNameList(list, names) {
  if (!Array.isArray(names) ||
      !names.every((name) => typeof name === "string")) {
    throw new TypeError("Expected array of names");
  }

  const fragment = document.createDocumentFragment();

  for (const name of names) {
    const li = document.createElement("li");
    li.textContent = name;
    fragment.appendChild(li);
  }

  list.replaceChildren(fragment);
}
~~~

`DocumentFragment` giúp gom những nodes mới trước khi đưa vào DOM. Nó không phải sanitizer, nhưng phối hợp tốt với `createElement` và `textContent` để tránh tạo HTML string.

### Bảng dữ liệu

~~~javascript
function addTableRow(tbody, row) {
  const tr = document.createElement("tr");
  for (const value of [row.name, row.email, row.status]) {
    const td = document.createElement("td");
    td.textContent = String(value ?? "");
    tr.appendChild(td);
  }
  tbody.appendChild(tr);
}
~~~

Đây là mẫu render **text**. Với dữ liệu nghiệp vụ, cần schema validation trước khi làm `String(value)`; đừng để object tùy ý từ client được ép chuỗi rồi dùng như một ID hoặc nội dung hiển thị đáng tin. `textContent` không làm một object sai kiểu trở thành dữ liệu đúng.

## 9. append, replaceChildren và insertAdjacentText

Ba cách sau có thể dùng khi muốn tránh HTML parsing:

~~~javascript
const box = document.createElement("div");

box.append("Xin chào ", user.displayName);
// Với những arguments là string, tạo text nodes.

box.replaceChildren("Tên mới: ", user.displayName);
// Thay toàn bộ children bằng text nodes mới.

box.insertAdjacentText("beforeend", " | Trạng thái: " + user.status);
// Chèn text ở vị trí xác định mà không parse HTML.
~~~

Phân biệt rõ với:

~~~javascript
// CẦN kiểm soát HTML source/sanitization:
box.insertAdjacentHTML("beforeend", user.displayName);
~~~

`append` và `replaceChildren` cũng chấp nhận **Node objects**. Nếu một thư viện bên ngoài đã parse HTML string thành nodes trước khi truyền chúng, hàm thêm node không thể tự “hoàn tác” markup và các attributes có thể nguy hiểm. Vì vậy hãy kiểm tra **nguồn của Node**, không chỉ tên API đang append.

## 10. Ký tự đặc biệt và Unicode: giữ nguyên dữ liệu

Với phần tử văn bản thông thường, các chuỗi sau không nên bị cấm chỉ để chống XSS:

~~~text
<b>Không phải chữ đậm</b>
O'Neil "QA"
1 < 2 && 3 > 1
&lt;demo&gt;
Tên có dấu: Nguyễn Ánh
Emoji: 🧩
Đường dẫn ví dụ: C:\Users\Public
~~~

Khi gán nguyên văn vào `textContent`, chúng được hiển thị như text, không parse HTML entities hoặc thẻ theo cách `innerHTML` làm. Chúng vẫn có thể cần **validation nghiệp vụ** như giới hạn độ dài, Unicode normalization, loại bỏ ký tự điều khiển không hợp đồng hoặc chính sách hiển thị.

### Không decode nhiều lần để “hiển thị đẹp”

Đừng tự gọi một hàm HTML-decode rồi chuyển sang `innerHTML` để hiển thị các dấu đặc biệt. Hành động decode không làm chuỗi an toàn hơn, và việc đưa nó qua HTML parser sau đó có thể phá ranh giới dữ liệu.

Nếu API trả chuỗi đúng dạng JSON, hãy dùng JSON parser chuẩn, validate kiểu string rồi gán `textContent`. Không cần biến dữ liệu thành HTML string để hiển thị Unicode hoặc dòng mới.

## 11. Ngoại lệ quan trọng: textContent trên script và style

Một lời khuyên được rút gọn quá mức là “`textContent` **luôn** an toàn”. Điều đó không chính xác nếu **đích đến** là một phần tử mà browser xử lý text như một **ngôn ngữ thực thi hoặc có ngữ nghĩa riêng**.

### Không viết mã JavaScript chưa tin cậy vào script.textContent

~~~javascript
// SAI: untrustedCode trở thành source của một inline script mới.
const script = document.createElement("script");
script.textContent = untrustedCode;
document.head.appendChild(script);
~~~

`textContent` ở đây vẫn tạo **nội dung text**, nhưng browser sẽ xử lý text của một **script element được gắn vào document** như JavaScript, theo quy tắc của script type/CSP/browser. Một script được tạo động có thể thực thi khi được append; không dựa vào hành vi của một script node đã kết nối sẵn để suy ra script mới an toàn.

Lỗi không nằm ở chỗ text node bị HTML parser đổi thành `<script>`; lỗi nằm ở **đích là vùng mã JavaScript**. Đây là ranh giới thứ hai sau DOM API.

### Không đưa CSS tùy ý vào style.textContent

~~~javascript
// SAI nếu rawCss do nguồn không tin cậy quyết định.
const style = document.createElement("style");
style.textContent = rawCss;
document.head.appendChild(style);
~~~

Browser sẽ diễn giải text đó như CSS. Đây không tự động đồng nghĩa arbitrary JavaScript execution trong các browser hiện đại, nhưng có thể dẫn tới **CSS injection, UI manipulation, network requests qua các tính năng CSS được cho phép** hoặc vi phạm chính sách giao diện. Hãy dùng những CSS classes và style properties đã allowlist thay vì cho phép raw CSS source.

### Ranh giới theo vị trí

| Vị trí ghi `textContent` | Kết quả |
|---|---|
| `p`, `span`, `div`, `li` để hiển thị text | Dữ liệu trở thành text node, không parse HTML |
| `script` mới được đưa vào document | Text có thể trở thành **JavaScript source** |
| `style` mới được đưa vào document | Text trở thành **CSS source** |
| `textarea` | Thay text children/default content; với giá trị form đang hoạt động nên dùng `.value` |
| `template` hoặc `noscript` | Cần hiểu ngữ nghĩa của element và bước sử dụng tiếp theo, không xem như chỗ render text thông thường |

Do đó nên nói chính xác: **Ghi dữ liệu vào `textContent` của các phần tử hiển thị văn bản thông thường là cách an toàn để không biến chuỗi thành HTML markup tại sink đó.**

## 12. input, textarea và form controls: thường dùng value

Đối với input và textarea, thứ người dùng đang chỉnh sửa thường là **giá trị form control**, không phải text node con.

~~~javascript
const input = document.querySelector("#display-name-input");
input.value = profile.displayName;

const textarea = document.querySelector("#notes");
textarea.value = profile.notes;
~~~

`input.value` và `textarea.value` là APIs dành cho dữ liệu trong control. Chúng không parse chuỗi thành HTML markup chỉ vì giá trị có ký tự `<` hoặc `>`.

Nhưng:

- Việc đặt `.value` không chứng minh người dùng có quyền xem/sửa nội dung.
- Không sử dụng `input.value` như một bằng chứng giá trị đã được validate cho backend; client có thể gửi request tùy ý.
- Nếu sau đó đưa `.value` vào `innerHTML`, rủi ro DOM XSS quay lại.
- Khi tạo `<option>`, đặt `.textContent` cho nhãn và `.value` cho giá trị định danh riêng, có mapping/validation phù hợp.
- Khi cần đặt placeholder, `input.placeholder = text` là đặt một attribute/property dữ liệu có tên cố định; không phải HTML parsing.

Ví dụ select:

~~~javascript
function addChoice(select, code, label) {
  if (typeof code !== "string" || typeof label !== "string") {
    throw new TypeError("Invalid choice");
  }
  const option = document.createElement("option");
  option.value = code;        // ID/code cho form.
  option.textContent = label; // Nhãn text, không parse markup.
  select.appendChild(option);
}
~~~

Không dùng `select.innerHTML += "<option>..." + label + "</option>"` với nhãn không tin cậy.

## 13. textContent không bảo vệ các sink URL

Giả sử UI cần hiển thị một liên kết:

~~~javascript
const link = document.createElement("a");
link.textContent = userProvidedLabel; // Nhãn text an toàn.
link.href = userProvidedUrl;          // Vẫn cần URL policy.
~~~

Ở đây `link.textContent` chỉ bảo vệ **nhãn liên kết**, không xử lý **destination URL**. Một URL có scheme không phù hợp hoặc trỏ tới trang giả có thể gây rủi ro độc lập.

Ví dụ thiết kế chỉ cho phép link HTTPS tới host được duyệt:

~~~javascript
const ALLOWED_HOSTS = new Set([
  "docs.example.com",
  "help.example.com"
]);

function normalizeApprovedUrl(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new TypeError("Invalid URL");
  }

  if (
    url.protocol !== "https:" ||
    url.username !== "" ||
    url.password !== "" ||
    !ALLOWED_HOSTS.has(url.hostname)
  ) {
    throw new Error("URL is not allowed");
  }

  return url.href;
}

function makeResourceLink(rawLabel, rawUrl) {
  const a = document.createElement("a");
  a.textContent = rawLabel;
  a.href = normalizeApprovedUrl(rawUrl);
  a.rel = "noopener noreferrer";
  return a;
}
~~~

Các domain `example.com` chỉ là ví dụ, phải thay bằng host thật được sản phẩm phê duyệt. Nếu sản phẩm cho phép mọi HTTPS URL, quy tắc có thể khác nhưng vẫn cần xem xét phishing/navigation và policy.

**Quan trọng:** URL validation ở trình duyệt không thay thế backend SSRF protection nếu server sẽ tự tải URL. Với server-side fetch cần kiểm thêm IP/DNS/redirect/port/protocol, vì chương trình backend có quyền truy cập mạng khác browser.

## 14. Attributes: setAttribute không đồng nghĩa mọi attribute đều an toàn

Một element có thể chứa nhiều thuộc tính:

~~~javascript
const image = document.createElement("img");
image.alt = userProvidedCaption;
image.title = userProvidedCaption;
~~~

`alt` và `title` là nơi phù hợp để đặt text ngắn theo hợp đồng. Nhưng đừng tổng quát thành:

~~~javascript
// SAI: client chọn cả tên lẫn giá trị attribute.
element.setAttribute(req.attributeName, req.attributeValue);
~~~

Một số thuộc tính liên quan trực tiếp tới mã và ngữ nghĩa thực thi:

- `onclick`, `onerror` và những **event handler attributes**.
- `href`, `src`, `action`, `formaction` hoặc các URL-bearing properties.
- `srcdoc` của iframe, nơi chuỗi có thể trở thành **HTML document**.
- `style`, một vùng có cú pháp CSS.
- `id` và `name` trong một số cấu trúc có thể tạo **DOM clobbering** hoặc xung đột selectors khi ứng dụng dựa vào tên DOM.

Cần cố định **tên attribute** ở mã nguồn, kiểm tra riêng kiểu/ngữ nghĩa giá trị và tránh event-handler/HTML/script sinks. Với nhãn, văn bản hoặc tiêu đề, dùng những DOM properties phù hợp; với link, kiểm URL như mục trước.

### DOM clobbering là vấn đề khác

Một đoạn HTML được parse có thể tạo các elements với `id` hoặc `name` trùng tên mà ứng dụng JavaScript dựa vào, dẫn tới hành vi lạ. **`textContent` không tạo HTML elements từ dữ liệu**, nên tránh được con đường này khi chỉ hiển thị text.

Tuy nhiên nếu hệ thống vẫn nhận raw HTML ở một nơi khác, cần xử lý vấn đề ID/name collisions, namespace và DOM references trong HTML sanitization policy. Không coi textContent ở một màn hình là bằng chứng các màn hình khác đã an toàn.

## 15. Khi nào textContent không đủ vì cần rich text?

Nếu sản phẩm thật sự cho phép:

- In đậm, in nghiêng, headings và danh sách.
- Liên kết, bảng, trích dẫn.
- Một số kiểu nội dung soạn bằng Markdown/WYSIWYG.

thì `textContent` sẽ hiển thị các thẻ HTML như ký tự, **không giữ định dạng**. Có ba cách tiếp cận chính:

| Nhu cầu | Cách phù hợp |
|---|---|
| Không cần HTML, chỉ có text và xuống dòng | `textContent` + CSS `white-space: pre-wrap` |
| Cần một số thành phần UI biết trước | `createElement`, `classList`, `textContent` trong một renderer cố định |
| Cần nhận HTML fragment từ rich editor | **HTML sanitization** bằng thư viện và allowlist đã review, rồi chỉ đưa output đã kiểm soát vào HTML sink |

### Không dùng regex để lọc HTML

HTML có nhiều trường hợp parser error recovery, entities, attributes, SVG/MathML, lồng tag, cách quote và DOM mutation. Một hàm tự viết chỉ tìm/xóa `<script>` hoặc chữ `onerror` không thể bảo vệ tất cả trường hợp.

Ví dụ dùng DOMPurify khi thực sự cần rich HTML:

~~~javascript
import DOMPurify from "dompurify";

function showRichFragment(target, rawHtml) {
  if (typeof rawHtml !== "string") {
    throw new TypeError("Expected HTML string");
  }
  const sanitized = DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: [
      "p", "br", "strong", "em", "ul", "ol", "li", "a"
    ],
    ALLOWED_ATTR: ["href", "title"]
  });

  // Chỉ dùng HTML sink sau khi qua sanitizer/policy đã kiểm tra.
  target.innerHTML = sanitized;
}
~~~

Ví dụ mang tính kiến trúc: phải kiểm tra URL schemes, host/destination nếu sản phẩm yêu cầu, phiên bản sanitizer và DOM adapter khi dùng trên server. Đừng chỉnh sửa/ghép thêm raw HTML **sau** sanitization. Nếu dữ liệu không cần rich formatting, đừng chuyển sang `innerHTML` chỉ để tiện tạo giao diện.

### Dạng Markdown có thể dẫn đến HTML

Khi render Markdown, một số thư viện cho phép raw HTML hoặc extension sinh HTML. Nếu người dùng gửi Markdown, output là HTML fragment và được đưa vào DOM, phải kiểm tra:

1. Markdown renderer có bật raw HTML không?
2. Link/image URLs có được kiểm scheme không?
3. Syntax highlighter, linkify hoặc plugins có tạo thêm markup **sau** sanitize không?
4. HTML kết quả có qua sanitizer phù hợp trước khi gán vào HTML sink không?
5. Preview, server-render và email renderer có cùng chính sách không?

## 16. Framework interpolation và những API bỏ escaping mặc định

Nhiều framework đã cung cấp cách render text tương tự về **ý nghĩa** với `textContent`, dù triển khai bên trong không nhất thiết gọi cùng DOM setter.

| Framework | Hướng render text thông thường | Lối render HTML cần review |
|---|---|---|
| React | JSX `{user.name}` trong text position | `dangerouslySetInnerHTML` |
| Vue | `{{ user.name }}` hoặc `v-text` | `v-html` |
| Angular | `{{ user.name }}` và bindings theo ngữ cảnh | Raw DOM APIs, `bypassSecurityTrustHtml` |
| Svelte | Text interpolation | `{@html ...}` |
| Thymeleaf | `th:text` | `th:utext` |
| Handlebars | `{{value}}` | `{{{value}}}` |

### React

~~~jsx
function ProfileName({ user }) {
  return <span className="profile-name">{user.displayName}</span>;
}
~~~

React render text expression theo cơ chế escaping của nó, không coi `displayName` là source HTML trong text position. Không thay bằng:

~~~jsx
// CẦN HTML từ nguồn tin cậy/sanitized, không dùng cho displayName.
<span dangerouslySetInnerHTML={{ __html: user.displayName }} />
~~~

### Vue

~~~html
<span>{{ user.displayName }}</span>
<span v-text="user.displayName"></span>
~~~

`v-text` đặt nội dung văn bản thay vì HTML fragment. Ngược lại, `v-html` là raw HTML rendering path, cần policy HTML phù hợp.

### Angular

Angular template interpolation thường được framework xử lý an toàn cho text. Các binding vào HTML/URL/style có **security contexts khác nhau**, nên không dùng “framework có escaping” làm bằng chứng mọi binding an toàn. Việc gọi `DomSanitizer.bypassSecurityTrustHtml` bỏ qua bảo vệ tại HTML context tương ứng; không áp dụng với dữ liệu chưa tin cậy.

### Can thiệp DOM ngoài framework

Một component React/Vue/Angular an toàn ở template vẫn có thể bị DOM XSS nếu code thư viện bên ngoài tự gọi:

~~~javascript
// SAI: component đi vòng qua escaping mặc định.
document.querySelector("#external-preview").innerHTML =
  apiResult.description;
~~~

Đánh giá bảo mật phải theo **đường đi thật tới DOM sink**, kể cả thư viện UI, chart, tooltip, editor, Markdown preview và custom directives.

## 17. Cẩn trọng với template literal và string interpolation

Template literal JavaScript **không tự gây injection**. Điều quan trọng là chuỗi kết quả được **sử dụng ở đâu**.

~~~javascript
const message = "Xin chào " + userName + "!";

// ĐÚNG: message được đưa vào DOM text node.
greeting.textContent = message;

// SAI: message được đưa vào HTML parser.
greeting.innerHTML = "<strong>" + message + "</strong>";
~~~

Nếu cần thẻ `strong`:

~~~javascript
const strong = document.createElement("strong");
strong.textContent = "Xin chào " + userName + "!";
greeting.replaceChildren(strong);
~~~

Đây là kỹ thuật rất quan trọng: **cấu trúc HTML do ứng dụng tạo**, **nội dung text do dữ liệu cung cấp**. Không cần tự nghĩ ra cú pháp escape phức tạp hoặc lọc mọi dấu đặc biệt từ tên người dùng.

### Template an toàn không có nghĩa mọi ngữ cảnh là text

Nếu chuỗi được dùng để tạo URL, CSS selector, SQL, shell command, regex pattern, JSON trong inline script hoặc một DSL, nó sẽ đi vào **một bộ diễn giải khác**. Khi ấy phải dùng cơ chế bảo vệ của ngữ cảnh mới, không dựa vào tên biến `message` hay việc nó từng được gán vào text node.

## 18. JSON response, localStorage và postMessage vẫn chưa là trusted data

Dữ liệu đã đi qua JSON serialization vẫn có thể chứa chuỗi giống markup:

~~~json
{
  "message": "<img src=x onerror=console.log(1)>"
}
~~~

Parse JSON:

~~~javascript
const response = await fetch("/api/notifications");
if (!response.ok) throw new Error("Cannot load notifications");

const data = await response.json();
if (typeof data.message !== "string") {
  throw new TypeError("Unexpected API response");
}

document.getElementById("notice").textContent = data.message;
~~~

**JSON là định dạng dữ liệu**, không phải sanitizer và không xác định sink an toàn cho frontend. Gán `data.message` vào `textContent` là điều bảo vệ ranh giới HTML trong ví dụ này.

Tương tự, `localStorage`, `sessionStorage`, `URLSearchParams`, `location.hash` và `postMessage` có thể mang nội dung do bên không tin cậy kiểm soát. Khi nhận `postMessage`, kiểm tra origin/source và schema theo thiết kế; sử dụng `textContent` chỉ xử lý **render text**, không thay kiểm soát nguồn thông điệp hoặc hành động được phép.

### Không decode và parse HTML để “khôi phục” dữ liệu

Nếu hệ thống lưu chuỗi `&lt;b&gt;hello&lt;/b&gt;` trong một field text vì migration cũ, đừng dùng:

~~~javascript
// SAI: chuyển text-looking encoded data thành HTML parser input.
preview.innerHTML = decodeHtmlEntities(apiValue);
~~~

Hãy xác định schema dữ liệu: **plain text** hay **HTML fragment**. Nếu plain text, render như text; nếu rich HTML, cần pipeline sanitize đúng chính sách. Không dùng `innerHTML` như một bộ chuyển đổi text tiện lợi.

## 19. textContent không thay thế authorization và validation

Ví dụ tên hồ sơ được hiển thị an toàn:

~~~javascript
document.getElementById("profile-title").textContent =
  profile.displayName;
~~~

Điều này chỉ bảo đảm tên không trở thành HTML markup tại **phần tử đích này**. Nó không trả lời:

- Người đang xem có quyền truy cập hồ sơ đó không?
- Dữ liệu có thuộc đúng tenant/owner không?
- Field có chứa thông tin cá nhân mà API không được phép trả không?
- Tên có quá dài, gây lỗi layout hoặc tiêu tốn tài nguyên không?
- API có chấp nhận object/array thay vì string không?
- Có đường render thứ hai của cùng field dùng `innerHTML` không?

Schema validation có thể kiểm tra `displayName` là string không rỗng, giới hạn chiều dài và Unicode policy. **Không cần cấm dấu nháy, dấu `<` hay dấu `&` chỉ vì lo HTML injection** khi render bằng text API.

Các kiểm soát độc lập:

~~~text
Backend authorization: Ai được đọc dữ liệu?
API schema: Dữ liệu có đúng loại/phạm vi?
Frontend DOM sink: Text hay HTML markup?
Browser/security policy: Có CSP, Trusted Types, isolation?
Output handling: Dữ liệu có đi vào sink khác sau đó không?
~~~

Không có bước nào tự thay thế toàn bộ bước khác.

## 20. CSP và Trusted Types giúp gì khi đã dùng textContent?

**Content Security Policy (CSP)** và **Trusted Types** là các cơ chế phòng vệ chiều sâu giúp giới hạn khả năng thực thi mã hoặc đưa chuỗi vào một số injection sinks.

Với nội dung text:

~~~javascript
notice.textContent = untrustedNotice;
~~~

bạn **không cần biến chuỗi thành TrustedHTML** để hiển thị. Thực tế, việc cố dùng Trusted Types policy trả về raw HTML chỉ để tránh cảnh báo của `innerHTML` là một dấu hiệu thiết kế cần sửa.

Một CSP chặt có thể làm giảm tác động của một số payload khi HTML sink còn lỗi, nhưng:

- Không biến `innerHTML = rawText` thành thiết kế nên dùng cho text.
- Có thể không ngăn được UI spoofing hoặc thay đổi DOM không mong muốn.
- Không thay kiểm quyền tài nguyên, text validation hay sanitization rich HTML.
- Cần được kiểm thử trên browser thực tế và theo deployment policy.

**Trusted Types** giúp hạn chế những DOM sinks được browser hỗ trợ khi enforcement được bật; nó không phải một bộ tự động phân loại HTML nào là “đúng nghiệp vụ”. Với text-only UI, sử dụng `textContent` trực tiếp vẫn là tuyến phòng vệ gọn và rõ nhất.

## 21. Giao diện chat: case study ngắn theo từng bước

Một ứng dụng chat hiển thị tin nhắn mới nhận qua WebSocket hoặc API. Nguồn dữ liệu có thể do người dùng khác kiểm soát; nội dung có thể được lưu để người dùng đọc lại sau.

### Phương án không an toàn

~~~javascript
socket.addEventListener("message", (event) => {
  const item = JSON.parse(event.data);
  messages.innerHTML +=
    "<p class='message'>" + item.text + "</p>";
});
~~~

Các lỗi:

- `item.text` được dùng làm **HTML source**, không còn chỉ là text.
- `innerHTML +=` đọc markup hiện tại, nối chuỗi rồi parse lại toàn bộ, gây rủi ro về an toàn, hiệu năng và làm mất trạng thái DOM/event listeners.
- Không validate schema hoặc nguồn message.
- Không kiểm tra quyền người xem/channel; điều này là lỗi quyền độc lập với XSS.

### Phương án sử dụng DOM text node

~~~javascript
const messages = document.getElementById("messages");

function appendChatMessage(payload) {
  if (
    payload === null ||
    typeof payload !== "object" ||
    typeof payload.text !== "string" ||
    payload.text.length > 5000
  ) {
    throw new TypeError("Invalid chat message");
  }

  const paragraph = document.createElement("p");
  paragraph.className = "message";
  paragraph.textContent = payload.text;
  messages.appendChild(paragraph);
}

socket.addEventListener("message", (event) => {
  let data;
  try {
    data = JSON.parse(event.data);
  } catch {
    return; // Thông điệp không đúng JSON.
  }

  try {
    appendChatMessage(data);
  } catch {
    // Báo lỗi ở kênh quan sát có kiểm soát; không log secret.
  }
});
~~~

Mã minh họa mới chỉ giải quyết **shape và sink** của tin nhắn. Một ứng dụng thật còn phải xác thực kết nối/kênh, kiểm tra message IDs, rate limits, quyền xem conversation, message ordering, duplicate handling và origin/scheme của WebSocket.

Điểm quan trọng là không có chỗ nào biến `payload.text` thành source HTML. Với dữ liệu cũ lấy từ database, hãy sử dụng **cùng renderer text** để tránh một nhánh “history” render khác nhánh tin nhắn realtime.

## 22. Search result highlighting mà không nối HTML

Một nhu cầu phổ biến là tô nổi bật từ khóa mà người dùng tìm. Cách không an toàn:

~~~javascript
// SAI: raw result và raw term bị nối vào HTML string.
result.innerHTML =
  rawText.replace(rawTerm, "<mark>" + rawTerm + "</mark>");
~~~

Vấn đề không chỉ là việc `rawTerm` có cú pháp HTML. Cả **phần text trước/sau từ khóa** cũng có thể chứa ký tự HTML. Nếu dùng regex từ input, còn có thêm rủi ro **regex interpretation** và hiệu năng nếu không validate/escape.

Hướng an toàn có thể dùng phép tìm **substring literal**:

~~~javascript
function highlightFirstMatch(rawText, rawTerm) {
  if (
    typeof rawText !== "string" ||
    typeof rawTerm !== "string" ||
    rawText.length > 10000 ||
    rawTerm.length > 100
  ) {
    throw new TypeError("Invalid text or term");
  }

  const container = document.createElement("span");

  if (rawTerm.length === 0) {
    container.textContent = rawText;
    return container;
  }

  const start = rawText.indexOf(rawTerm);
  if (start === -1) {
    container.textContent = rawText;
    return container;
  }

  const before = rawText.slice(0, start);
  const match = rawText.slice(start, start + rawTerm.length);
  const after = rawText.slice(start + rawTerm.length);

  container.append(document.createTextNode(before));

  const mark = document.createElement("mark");
  mark.textContent = match;
  container.append(mark, document.createTextNode(after));

  return container;
}
~~~

Trong ví dụ:

1. `mark` là element **cố định do code tạo**, không đến từ dữ liệu.
2. Các phần text được tạo bằng text nodes.
3. `indexOf` tìm substring nguyên văn, không biên dịch `rawTerm` thành regex.
4. Không có `innerHTML`, `insertAdjacentHTML` hoặc eval.
5. Code chỉ tô nổi bật **lần xuất hiện đầu tiên**; nếu cần nhiều match, phải thiết kế thêm cơ chế lặp và giới hạn số nodes để tránh DOM quá lớn.

Kiểm thử có thể dùng `rawText = "A <b>dog</b> named dog"` và `rawTerm = "dog"`: DOM sau khi render chỉ có element `mark` do code tạo, không có element `b` từ dữ liệu.

## 23. Dữ liệu được lưu trữ: đừng tin database là sanitizer

Stored XSS thường xảy ra khi dữ liệu được ghi vào database an toàn nhưng được render qua một HTML sink không an toàn.

~~~text
Client gửi nội dung chứa <img ...>
  -> Backend lưu bằng prepared statement
  -> Database lưu đúng chuỗi
  -> API GET trả JSON đúng schema
  -> Frontend:
      A. textContent   => văn bản, không tạo img
      B. innerHTML     => HTML parser, có thể tạo img
~~~

Trường hợp A giúp bảo vệ XSS tại DOM text sink. Tuy nhiên cần rà soát **tất cả đường hiển thị**:

- Trang người dùng.
- Trang quản trị, quản lý log, hỗ trợ khách hàng.
- Search results và autocomplete.
- Toast, tooltip, modal, notification.
- Email preview và rich editor preview.
- Mobile WebView, bản in và bản export HTML.

Một bản ghi có thể được hiển thị an toàn ở trang A nhưng gây lỗi ở trang B. Hãy thống nhất component dành cho **plain-text rendering** thay vì tự viết code render mỗi nơi.

### Không cần HTML-encode khi lưu plain text

Với trường kiểu plain text, thường nên lưu văn bản gốc có schema/độ dài phù hợp; **encode tại ngữ cảnh output**. Nếu luôn HTML-encode lúc lưu, dữ liệu sẽ bị biến dạng trong JSON, PDF, tìm kiếm và những giao diện dùng `textContent`. Ngoài ra, lập trình viên có thể decode lại ở đường khác và vô tình mở ranh giới HTML.

Nếu sản phẩm thật sự lưu rich HTML fragments, đó là **schema khác** và cần quy trình sanitization có chính sách riêng. Không dùng một field mơ hồ khi thì text, khi thì HTML mà không phân biệt dữ liệu và nơi sử dụng.

## 24. Một số lỗi tưởng là “textContent an toàn” nhưng chưa đủ

| Cách làm | Vì sao vẫn có vấn đề? | Hướng sửa |
|---|---|---|
| Gán textContent vào `p`, rồi đọc và dùng `innerHTML` ở trang khác | Sink sau lại parse HTML | Tiếp tục dùng text API ở mọi nơi cần text |
| Gán source tùy ý vào `script.textContent` | Text trở thành JavaScript source khi script được thực thi | Không tạo script từ dữ liệu |
| Gán raw CSS vào `style.textContent` | Browser diễn giải CSS | Dùng class/style allowlist |
| Gán nhãn link bằng textContent nhưng URL từ client chưa validate | URL vẫn có ngữ nghĩa riêng | URL policy |
| Gán textContent vào element cha của widget | Xóa children, state/listeners | Dùng text container riêng |
| Gọi `textContent` cho nội dung kiểu rich HTML | Hiển thị markup dưới dạng text, không phải lỗi bảo mật nhưng sai yêu cầu | Renderer an toàn có cấu trúc hoặc sanitizer |
| Encode HTML entities rồi gán textContent | Hiển thị `&lt;` thay vì `<` | Gán raw text đã validate |
| Dùng textContent nhưng lộ secret/PII trong string | Không phải XSS nhưng vẫn lộ dữ liệu | Backend projection và authorization |
| Gán vào textContent rồi dùng text làm CSS selector/query | Có parser khác ở bước tiếp | Validate/allowlist theo parser đó |
| Dùng `setAttribute` với tên từ client | Có thể chọn event/URL/HTML attributes | Chỉ set thuộc tính được code phê duyệt |
| Tin third-party rich text nodes rồi `append` | Node đã chứa markup hoạt động | Kiểm nguồn và HTML policy của node |
| Gán textContent cho một node không tồn tại | Runtime exception, không xử lý dữ liệu | Kiểm element tồn tại, fail rõ ràng |

### Phân biệt lỗi chức năng và lỗ hổng

Nếu bạn muốn hiển thị text có xuống dòng mà gán `textContent` khiến màn hình trông như một dòng, đó là vấn đề **CSS/rendering**, không phải lý do chuyển sang `innerHTML`. Có thể dùng:

~~~css
.message-body {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
~~~

Nếu bạn cần gắn biểu tượng hoặc link, hãy xây **elements cố định** bằng DOM APIs rồi gán những phần dữ liệu vào text nodes. Chỉ chọn raw HTML khi có yêu cầu rich HTML thật sự và policy chặt.

## 25. Kiểm thử đơn vị: chứng minh string không thành HTML node

Ví dụ test chạy trong môi trường có `document` (browser hoặc test DOM được cấu hình):

~~~javascript
function renderPlainText(container, value) {
  if (!(container instanceof Element)) {
    throw new TypeError("Expected DOM element");
  }
  if (typeof value !== "string") {
    throw new TypeError("Expected string");
  }
  container.textContent = value;
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function testPlainTextRender() {
  const container = document.createElement("div");
  const samples = [
    "Alice",
    "O'Neil <developer>",
    '<b>not bold</b>',
    '<img src=x onerror="console.log(1)">',
    '<script>console.log(1)</script>',
    "&lt;tag&gt;",
    "Xin chào 🧩"
  ];

  for (const sample of samples) {
    renderPlainText(container, sample);

    assert(
      container.textContent === sample,
      "The original string must be preserved"
    );
    assert(
      container.childNodes.length === 1 &&
      container.firstChild.nodeType === Node.TEXT_NODE,
      "A text node was expected"
    );
    assert(
      container.querySelector("*") === null,
      "No HTML elements may be created from data"
    );
  }
}
~~~

**Lưu ý:** mã test này không đòi chạy payload trên trang có dữ liệu thật. Nó kiểm tra trực tiếp cấu trúc DOM, điều quan trọng hơn việc xem một đoạn `onerror` có được browser thực thi trong môi trường test hay không.

### Test chuỗi rỗng và các lần gán liên tiếp

~~~javascript
function testReplacesOldChildren() {
  const container = document.createElement("div");
  const oldButton = document.createElement("button");
  container.appendChild(oldButton);

  container.textContent = "<p>new</p>";

  assert(
    container.querySelector("button") === null,
    "Old child elements should be replaced"
  );
  assert(
    container.textContent === "<p>new</p>",
    "Text should be preserved"
  );
  assert(
    container.querySelector("p") === null,
    "Markup must not become elements"
  );

  container.textContent = "";
  assert(container.childNodes.length === 0, "Empty clears children");
}
~~~

Một test chỉ khẳng định `container.textContent === sample` chưa đủ nếu renderer có thể giữ thêm HTML nodes; kiểm cả **child node types** và descendants.

## 26. Kiểm thử tích hợp: API → DOM → browser

Trong ứng dụng thực, một field có thể đi qua nhiều bước:

~~~text
Người dùng lưu bình luận
  -> backend validate + authorize
  -> database lưu nguyên chuỗi
  -> API trả JSON
  -> frontend gọi renderComment()
  -> DOM text node
  -> người khác mở trang
~~~

Unit test của hàm render ở mục trước chưa bảo đảm **mọi route** đều sử dụng nó. Ví dụ đường “bình luận mới” dùng `textContent` nhưng đường “tải lịch sử” lại dùng `innerHTML`. Vì vậy cần test end-to-end theo đường lưu → tải lại → hiển thị.

Ví dụ bằng **Playwright** cho một ứng dụng giả định có endpoint tạo tin nhắn và một vùng `data-message-id` trong UI:

~~~javascript
import { test, expect } from "@playwright/test";

test("stored message renders as text after reload", async ({ page }) => {
  // Cần fixture đăng nhập và dữ liệu thử nghiệm trong dự án thật.
  const payload =
    '<img src="missing.png" ' +
    'onerror="window.__domXssProbe = true">';

  const response = await page.request.post(
    "/api/conversations/test-room/messages",
    { data: { body: payload } }
  );
  expect(response.ok()).toBeTruthy();
  const saved = await response.json();

  await page.addInitScript(() => {
    window.__domXssProbe = false;
  });
  await page.goto("/conversations/test-room");

  // data-message-id do ứng dụng/fixture xác định, không tin một ID raw.
  const message = page.locator(
    '[data-message-id="' + saved.id + '"]'
  );

  await expect(message).toHaveText(payload);
  await expect(message.locator("img")).toHaveCount(0);
  await expect(message.locator("[onerror]")).toHaveCount(0);
  await expect.poll(
    () => page.evaluate(() => window.__domXssProbe)
  ).toBe(false);
});
~~~

Đây là **template kiểm thử**, không phải mã tự chạy trên mọi dự án: cần setup tài khoản test, fixture database, response shape, selectors và chính sách cleanup. Trong code production, không nên xây CSS selector bằng cách nối raw ID chưa được kiểm tra; có thể dùng `CSS.escape` hoặc locator theo API kiểm soát khi ID đến từ nguồn không tin cậy. Điều này là **ranh giới của CSS selector parser**, khác với HTML XSS.

### Vì sao assert DOM quan trọng hơn chỉ assert callback không chạy?

Một CSP có thể chặn inline `onerror` dù code đã gọi `innerHTML` và tạo `img` element. Nếu test chỉ assert `window.__domXssProbe === false`, bạn có thể kết luận sai rằng đường render an toàn.

Với **text-only contract**, kiểm tra mạnh hơn là:

1. Giá trị `textContent` hoặc rendered text bằng đúng chuỗi gốc.
2. Không có tag `img`, `script`, `svg` hay bất kỳ element do nội dung user tạo trong vùng text.
3. Không có event handler attributes được tạo từ nội dung.
4. Không có side effect khi trang hiển thị.
5. Đường render sau reload, route admin và kết quả tìm kiếm có cùng bất biến nếu sử dụng cùng field.

### Nếu có rich text thật sự

Khi contract cho phép HTML đã sanitize, không thể assert “không có descendant elements”. Thay vào đó, assert chỉ có **elements và attributes được phép**, link đúng scheme, không có event handler, không có markup có khả năng thực thi, và DOM không biến đổi nguy hiểm sau các plugin.

## 27. Ma trận kiểm thử theo source và sink

| Trường hợp | Dữ liệu hoặc hành vi | Bất biến cần xác nhận |
|---|---|---|
| Plain text | `"Xin chào"` | Hiển thị nguyên văn |
| Tên có nháy | `"O'Neil"` | Không biến thành HTML/JS syntax |
| HTML tag nhìn như text | `"<b>hello</b>"` | Không tạo `b` element |
| Image/event handler | `"<img ... onerror=...>"` | Không tạo `img` node |
| Script-looking string | `"<script>...</script>"` | Chỉ là text |
| HTML entities | `"&lt;b&gt;"` | Không tự decode thành markup |
| Dấu `&`, `<`, `>` | Chuỗi hợp lệ | Bảo toàn dữ liệu |
| Unicode/emoji | Tên có dấu và emoji | Không lỗi encoding hoặc mất ký tự |
| Newlines | Nội dung nhiều dòng | Hiển thị qua CSS/DOM text đúng yêu cầu |
| Rỗng | `""` | Clear text container theo contract |
| Sai kiểu | Object/array/null ở string field | Schema từ chối hoặc xử lý minh bạch |
| Input rất dài | Vượt ngưỡng UI/API | Có giới hạn, không treo giao diện |
| Gán liên tục | Cập nhật status nhiều lần | Không còn HTML node từ dữ liệu cũ |
| Gán trên parent widget | Container chứa icon/button | Không xóa nhầm cấu trúc UI |
| createTextNode | Chuỗi chứa HTML syntax | Node type luôn là `TEXT_NODE` |
| append string | String có markup | Không tự tạo element |
| append Node object | Node do thư viện ngoài tạo | Chỉ chấp nhận node đã có policy phù hợp |
| insertAdjacentText | Chuỗi có thẻ HTML | Chỉ thêm text, không parse |
| innerHTML | Chuỗi từ user | Lộ sink cần sửa hoặc sanitize |
| script.textContent | Chuỗi source không tin cậy | Không được dùng làm executable script |
| style.textContent | Chuỗi CSS từ user | Không được tự quyết định CSS source |
| Input value | Chuỗi có HTML | Hiển thị trong control, không dùng innerHTML |
| Link label | `textContent = label` | Nhãn an toàn như text |
| Link destination | URL ngoài chính sách | Bị URL validation từ chối |
| Attribute name | Client gửi `onclick` | Không thể chọn event handler name |
| Raw HTML preview | Markdown/rich content | Chính sách sanitizer đúng |
| Stored message | Dữ liệu lưu từ lần trước | Route đọc lại vẫn dùng safe text sink |
| Search highlight | Từ khóa có dấu `<` | Chỉ element `mark` do code tạo |
| Framework template | JSX/Vue interpolation | Không có raw HTML escape bypass |
| CSS selector from ID | ID chứa dấu quote/dấu `]` | Selector được dựng đúng/escape theo API |
| Tenant khác | Nội dung của user ngoài quyền | Backend không trả dữ liệu |
| Admin dashboard | Nội dung user hiện trên màn hình admin | Cùng contract text-only |
| CSP chặn event | Payload không chạy | Vẫn assert DOM không tạo markup |

Những phép thử nên chạy trên browser và framework version mà sản phẩm hỗ trợ. Một test trong DOM giả lập có thể khác browser thật ở một số parsing behaviors; unit và browser integration tests bổ sung cho nhau.

## 28. Debugging: nhìn đúng DOM, không chỉ nhìn chuỗi HTML

Khi nghi ngờ một vùng UI bị DOM injection, trình duyệt Developer Tools có thể giúp phân biệt:

~~~javascript
const node = document.getElementById("preview");

console.log(node.textContent);
console.log(node.innerHTML);
console.log(node.childNodes);
console.log([...node.children].map((x) => x.tagName));
~~~

Nếu `textContent` được gán một chuỗi `"<b>hello</b>"`, thì `innerHTML` **khi đọc** có thể hiển thị dạng encoded serialization như:

~~~text
&lt;b&gt;hello&lt;/b&gt;
~~~

Điều này bình thường: **đọc `innerHTML`** biến DOM hiện tại thành HTML serialization; nó không chứng minh ứng dụng đã từng gọi `innerHTML` setter. Ngược lại, thấy một element `b` trong `node.children` nghĩa là có HTML element thật, cần truy nguồn tạo element (có thể do code cố định hoặc do raw HTML).

### Những câu hỏi điều tra

1. Node con là `Text` hay `Element`? Có attributes hoạt động không?
2. Giá trị được lấy từ `fetch`, database, `location.hash`, `postMessage` hay thư viện nào?
3. Có `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, DOMParser hoặc template render raw HTML không?
4. Framework có escape bypass hay third-party widget dùng HTML string không?
5. Có code đọc lại `node.textContent` rồi đưa sang script, style, SQL, URL hoặc một parser khác không?
6. Có DOM mutation do plugin xảy ra **sau** renderer an toàn ban đầu không?
7. Dữ liệu có nằm trong nhiều routes, portal, iframe hoặc shadow root không?

Khi debug, tránh dùng payload nguy hiểm trên trang thực chứa tài khoản hoặc dữ liệu nhạy cảm. Sử dụng fixture và nội dung kiểm thử vô hại trong môi trường được phép.

## 29. Hiệu năng, khả năng truy cập và trải nghiệm người dùng

`textContent` thường là lựa chọn tốt cho văn bản thuần nhưng vẫn phải được sử dụng đúng kiến trúc UI.

### Hiệu năng

- **Đừng nối `innerHTML +=` trong vòng lặp** để cập nhật danh sách, vì mỗi lần có thể parse lại nhiều markup.
- Khi tạo nhiều mục, cân nhắc **`DocumentFragment` và `replaceChildren`** như ở mục 8.
- Với danh sách rất lớn, dùng pagination/virtualization để giới hạn số DOM nodes; `textContent` không tự giải quyết DOM size.
- `innerText` phụ thuộc rendered layout, nên việc đọc có thể tốn chi phí hơn `textContent` trong một số tình huống.
- Đừng cập nhật `textContent` của một root lớn liên tục nếu nó xóa các descendants và bắt buộc tái tạo toàn UI.

### Accessibility

- Sử dụng các element đúng ngữ nghĩa: `p`, `label`, `li`, `button`, `span`.
- Khi thông báo thay đổi, cân nhắc vùng `role="status"` hoặc `aria-live` phù hợp, tránh thông báo quá dày.
- Đừng dùng raw HTML chỉ để tạo xuống dòng; CSS `white-space: pre-wrap` giữ nội dung text và giảm lỗi parser.
- Nếu gán text cho một button, cần bảo đảm icon/accessible name không bị xóa ngoài ý định.
- Với link, đặt `textContent` cho nhãn có nghĩa và `href` qua URL policy; đừng dùng nhãn an toàn làm bằng chứng destination an toàn.

### Tính đúng đắn của dữ liệu

Đừng tự HTML-escape trước khi gán text; nếu dữ liệu đến từ một hệ thống cũ đã encode HTML entities, phải có **migration/hợp đồng dữ liệu** rõ ràng. Không sửa bằng cách đổi sang `innerHTML`, bởi cách đó chuyển vấn đề dữ liệu sang vấn đề injection.

## 30. Checklist code review: textContent an toàn

Hãy dùng checklist này khi review một tính năng có dữ liệu được hiển thị trên web.

1. **Đối tượng dữ liệu:** field đang hiển thị là plain text, rich HTML, URL, CSS hay JavaScript? Schema có phân biệt rõ không?
2. **Nguồn:** có thể đến từ HTTP, query string, database, cache, log, webhook, localStorage, `postMessage` hoặc AI-generated content không?
3. **DOM sink:** nội dung plain text có đi vào `textContent`, `createTextNode`, `insertAdjacentText` hoặc framework text interpolation không?
4. **Các HTML sinks:** có `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `DOMParser`, `Range.createContextualFragment` hoặc framework raw HTML APIs không?
5. **Element đích:** `textContent` được ghi vào `div/span/p/li` hay vô tình ghi vào `script`/`style` hoặc một ngữ cảnh có parser khác?
6. **Cấu trúc DOM:** tag names và attribute names có được code quyết định thay vì user điều khiển không?
7. **URL:** các `href`, `src`, `action`, `formaction` có được kiểm scheme/destination theo policy không?
8. **Attributes:** có event handler attribute, `srcdoc` hoặc `style` lấy từ user không?
9. **HTML encoding:** có ai HTML-encode từ trước rồi gán textContent, khiến dữ liệu hiển thị sai hoặc bị decode lại về sau không?
10. **Chuỗi với markup:** test `<b>`, `<img>`, `<script>` có xác nhận không tạo HTML nodes khi contract là text không?
11. **Framework bypass:** có `dangerouslySetInnerHTML`, `v-html`, `{@html}`, `th:utext` hoặc tương đương không?
12. **Rich text:** nếu cần HTML, có sanitizer chuyên dụng, tag/attribute/URL allowlist và kiểm bước transform sau sanitize không?
13. **Stored data:** cùng field có được render trên admin, search, notification, email preview hoặc WebView theo cách khác không?
14. **Tái sử dụng dữ liệu:** chuỗi đã là text có bị dùng lại làm HTML, SQL, shell, CSS selector, regex hoặc script source không?
15. **Typing:** API và frontend validate string vs object/array/null, length và enum theo nghiệp vụ chưa?
16. **Authorization:** backend có kiểm user, tenant, owner và resource scope trước khi trả dữ liệu không?
17. **DOM updates:** gán textContent có xóa children/state/handlers không mong đợi không? Có element con dành riêng cho nội dung không?
18. **UI chất lượng:** có xử lý xuống dòng, overflow, accessibility và văn bản quá dài bằng CSS/layout thay vì raw HTML không?
19. **Defense in depth:** CSP và Trusted Types có được cấu hình phù hợp, không bị bypass bằng policy cho qua raw HTML không?
20. **Kiểm thử end-to-end:** có assert lưu/đọc/render, text node types, absence of active attributes và behavior trong browser thật không?

Một cuộc review tốt phải chỉ ra được **dòng dữ liệu nào đi qua sink nào**, không dừng ở kết luận “đã dùng `textContent` nên toàn bộ tính năng an toàn”.

## 31. Bài tập tình huống: hệ thống bình luận và thông báo theo thời gian thực

Một hệ thống đặt lịch có tính năng:

- Người dùng gửi bình luận dưới mỗi giao dịch.
- Một bảng điều khiển hiển thị bình luận mới bằng WebSocket.
- Trang lịch sử tải bình luận cũ từ database.
- Trang quản trị tìm kiếm trong bình luận và tô nổi bật từ khóa.
- Người dùng có thể thêm một liên kết hỗ trợ với nhãn tùy ý.
- Một trường ghi chú nội bộ có hỗ trợ rich text được chỉ định rõ.

API nhận một bình luận:

~~~json
{
  "transactionId": "tx-2048",
  "authorName": "O'Neil <support>",
  "body": "<b>Không có định dạng HTML</b>",
  "helpLink": "https://help.example.com/article"
}
~~~

### Ràng buộc

1. `authorName` và `body` là **plain text**, có thể chứa dấu nháy và chuỗi giống markup nhưng phải xuất hiện nguyên văn.
2. `helpLink` là URL. Nó phải được validate theo scheme/destination mà sản phẩm cho phép; nhãn liên kết là text node.
3. `transactionId` phải được backend kiểm quyền theo user/tenant/owner; không dùng ID hợp lệ về format làm bằng chứng quyền.
4. Tin nhắn mới qua WebSocket và lịch sử qua HTTP phải dùng **cùng một component render text**.
5. Trang quản trị tô nổi bật từ khóa bằng cách tạo `mark` element do code quyết định, không dùng `innerHTML` từ một phép replace chuỗi.
6. Ghi chú rich text có schema và HTML sanitizer riêng, không biến trường bình luận thuần text thành HTML vì cần một vài thẻ.
7. Không cho phép dữ liệu người dùng quyết định tên tag, tên attribute hoặc JavaScript/CSS source.
8. Mọi trang render field phải được kiểm thử bằng ít nhất một chuỗi giống HTML element và một chuỗi có dấu nháy.

### Bước thực hành

**Bước 1 — Viết một renderer duy nhất:**

~~~javascript
function makeCommentCard(comment, rawHelpUrl) {
  if (
    !comment ||
    typeof comment.authorName !== "string" ||
    typeof comment.body !== "string"
  ) {
    throw new TypeError("Invalid comment");
  }

  const card = document.createElement("article");
  card.className = "comment-card";

  const heading = document.createElement("h3");
  heading.textContent = comment.authorName;

  const body = document.createElement("p");
  body.className = "comment-body";
  body.textContent = comment.body;

  const help = document.createElement("a");
  help.textContent = "Xem hướng dẫn";
  help.href = normalizeApprovedUrl(rawHelpUrl);

  card.append(heading, body, help);
  return card;
}
~~~

`normalizeApprovedUrl` ở mục 13 minh họa một URL policy. Trong sản phẩm thật cần thay danh mục host và hình thức validation theo hợp đồng.

**Bước 2 — Test:** dùng các giá trị `"O'Neil <support>"`, `"<img src=x onerror=...>"` và `"Tôi chỉ muốn tìm <b>bold</b>"`. Assert:

- `heading.textContent` và `body.textContent` đúng chuỗi gốc.
- `heading.querySelector("*")` và `body.querySelector("*")` đều `null`.
- `help.href` thuộc scheme/destination cho phép.
- Một request với `transactionId` ngoài tenant bị từ chối trước khi xuất bình luận.

**Bước 3 — Tích hợp:** tạo một comment trong môi trường test, đọc lại qua trang lịch sử và bảng realtime. Kiểm tra cả hai đường không có HTML elements được sinh từ nội dung.

**Bước 4 — Mở rộng:** thêm search highlighting và rich note. Viết rõ sự khác nhau giữa **DOM element do ứng dụng chủ động tạo**, **HTML fragment được sanitize**, và **raw HTML do user cung cấp**.

### Câu hỏi mở rộng

Một developer cho rằng mọi nơi dùng `textContent` đều an toàn, nên đề xuất:

~~~javascript
const script = document.createElement("script");
script.textContent = ruleFromDatabase;
document.head.append(script);
~~~

Hãy phản biện. Trong thiết kế này, `ruleFromDatabase` là **JavaScript source do script element đánh giá**, bất kể nó có được lưu trong database hay không. Giải pháp không phải HTML-escape `ruleFromDatabase`; cần **không dùng dữ liệu làm code**, hoặc thay bằng một API/DSL hạn chế và policy thực thi phù hợp nếu ứng dụng thực sự cần cơ chế rule engine.

## 32. Câu hỏi tự kiểm tra

1. `Node.textContent` làm gì khi được gán một chuỗi trên `div` thông thường?
2. Vì sao `"<img ...>"` đi qua `textContent` không tạo `img` element?
3. Đọc `element.innerHTML` có đồng nghĩa ứng dụng từng gán `innerHTML` không?
4. `textContent` khác `innerText` ở những điểm nào liên quan đến DOM và layout?
5. Có cần HTML-encode `<` trước khi gán vào `textContent` không? Vì sao?
6. `createTextNode`, `insertAdjacentText` và `append` khi nhận string có gì giống `textContent`?
7. Vì sao `append` với một Node object do thư viện ngoài tạo cần kiểm nguồn?
8. Vì sao `innerHTML +=` vừa gây rủi ro injection vừa có thể gây lỗi cập nhật DOM?
9. `textContent` trên `script` mới được đưa vào document có an toàn cho raw user code không?
10. `style.textContent` có thể dẫn tới loại rủi ro nào?
11. Vì sao `textarea.value` phù hợp hơn việc gán `textarea.textContent` cho nội dung người đang chỉnh sửa?
12. Nếu nhãn link được đặt bằng `textContent`, `href` có cần kiểm soát nữa không?
13. Có thể gán `setAttribute(rawName, rawValue)` với rawName từ client mà coi là an toàn không?
14. Khi muốn tô nổi bật từ khóa, có thể dùng `mark.textContent` và các text nodes như thế nào?
15. Một API trả JSON có tự chống DOM XSS không? Sink nào quyết định?
16. Vì sao dữ liệu trong database vẫn có thể tạo Stored XSS ở trang admin?
17. Trong React/Vue, raw HTML escape bypass khác text interpolation thế nào?
18. Khi chỉ cần xuống dòng, có thể dùng `white-space: pre-wrap` thay `innerHTML` như thế nào?
19. Với rich HTML, vì sao cần sanitizer chuyên dụng và không tự xóa vài tag bằng regex?
20. Vì sao CSP chặn một event handler không chứng minh đường render đã an toàn?
21. Trusted Types giúp giải quyết vấn đề gì và có cần dùng để gán textContent không?
22. Unit test nào chứng minh không có element được tạo từ chuỗi giống HTML?
23. Vì sao integration test cần đi từ lưu dữ liệu đến tải lại trang hoặc nhận WebSocket message?
24. Một ứng dụng gọi `textContent` an toàn ở một trang có thể còn lỗ hổng ở trang khác không?
25. Sau khi một chuỗi được hiển thị bằng textContent, nếu lại đưa nó vào CSS selector, SQL hay shell thì cần làm gì?

## Kết luận

**`textContent` là một trong những DOM APIs quan trọng nhất để hiển thị dữ liệu không tin cậy như văn bản thuần.** Khi gán chuỗi vào `textContent` của một phần tử hiển thị text thông thường, trình duyệt tạo nội dung text thay vì phân tích chuỗi thành HTML; dấu nháy, ký tự `<`, `>` và chuỗi trông như thẻ vẫn được giữ là dữ liệu. Kết hợp `createElement`, `createTextNode`, `append` hoặc `replaceChildren` để tạo giao diện có cấu trúc mà không nối HTML string. Tuy nhiên, `textContent` **không phải sanitizer tổng quát**: ghi vào `script`/`style`, dùng giá trị ở URL/attribute khác, hoặc chuyển dữ liệu sang HTML parser/SQL/shell sau đó đều cần bảo vệ riêng. Với rich HTML, dùng sanitizer có policy được duyệt; với text thuần, **không cần raw HTML**. Hãy kiểm chứng bằng các test assert DOM structure, đường lưu–đọc–render, phân quyền backend và mọi consumer của cùng dữ liệu. Giữ dữ liệu đúng vai trò ở từng sink mới là cách phòng tránh DOM/XSS injection bền vững.
