# Dùng innerHTML, eval hoặc string-based event handler

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **Anti-pattern**. Phạm vi này thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log, API, shell.

Một anti-pattern phổ biến là biến dữ liệu thành mã hoặc markup rồi yêu cầu browser thực thi/diễn giải nó. Các ví dụ điển hình gồm gán dữ liệu vào `innerHTML`, gọi `eval`, truyền chuỗi cho `setTimeout`/`setInterval` hoặc gắn event handler bằng chuỗi như `onclick="..."`. Những API này làm mờ ranh giới giữa dữ liệu và code. Nếu giá trị có nguồn từ request, database, URL, file, message hoặc dịch vụ bên ngoài, attacker có thể khiến script chạy trong origin của ứng dụng.

Nguyên tắc thay thế là **giữ dữ liệu ở dạng dữ liệu**: hiển thị text bằng `textContent`, tạo DOM bằng API có cấu trúc, đăng ký hành vi bằng function reference qua `addEventListener`, parse JSON bằng `JSON.parse` rồi validate schema. Nếu nghiệp vụ thực sự cần rich HTML, dùng sanitizer HTML chuyên dụng với allowlist và chính sách rõ ràng trước khi đưa vào HTML sink. Không dùng regex, encode thủ công hoặc CSP như lý do để tiếp tục truyền dữ liệu tùy ý vào sink nguy hiểm.

## 1. Ranh giới giữa dữ liệu và mã

Browser diễn giải dữ liệu khác nhau tùy vị trí sử dụng:

- Trong text node, chuỗi được hiển thị như văn bản.
- Trong HTML markup, một số chuỗi có thể tạo element, attribute hoặc cấu trúc mới.
- Trong JavaScript, chuỗi được đưa vào vị trí code có thể trở thành biểu thức hoặc câu lệnh.
- Trong URL, scheme và destination có thể quyết định browser điều hướng hoặc thực hiện hành vi đặc biệt.
- Trong CSS, chuỗi có thể trở thành giá trị hoặc cú pháp CSS.

Một giá trị an toàn trong context này không mặc nhiên an toàn trong context khác. Ví dụ, HTML entity encoding không phải cách encode JavaScript string; URL encoding không biến một chuỗi thành HTML an toàn. Trước khi chọn API, xác định dữ liệu cần được hiển thị, được dùng làm URL, hay thực sự cần tạo markup.

Luồng XSS thường có ba thành phần:

1. **Source:** nơi dữ liệu không tin cậy đi vào, ví dụ query parameter, fragment, form, storage, postMessage, API hoặc database có nội dung do người dùng tạo.
2. **Transformation:** xử lý trung gian như decode, nối chuỗi, template hoặc serialize.
3. **Sink:** API khiến browser parse HTML, thực thi JavaScript hoặc điều hướng, ví dụ `innerHTML`, `eval` hay event-handler attribute.

Stored XSS có thể đi qua database rồi xuất hiện trên trang quản trị; reflected XSS có thể phản chiếu dữ liệu trong response; DOM-based XSS có thể xảy ra hoàn toàn ở client. Việc dữ liệu đã được lưu hoặc đi qua backend không làm nó trở nên đáng tin cậy.

## 2. Vì sao innerHTML là sink nguy hiểm?

`innerHTML` yêu cầu browser parse chuỗi như HTML và thay đổi DOM. Nếu chuỗi chứa markup hoặc thuộc tính có hành vi, browser có thể tạo cấu trúc không mong muốn. Không dùng API này để hiển thị text từ người dùng:

~~~js
// Không an toàn: comment có thể chứa markup hoặc event handler.
const comment = new URLSearchParams(location.search).get("comment");
document.querySelector("#result").innerHTML = comment;
~~~

Khi dữ liệu được đưa vào HTML parser, các ký tự có ý nghĩa cú pháp không còn đơn thuần là text. Attacker có thể tạo element, attribute hoặc URL có hành vi để chạy script hoặc thay đổi giao diện. Việc chỉ kiểm tra một số chuỗi như `<script>` không đủ vì có nhiều đường thực thi và cách diễn giải khác nhau.

Các API có ngữ nghĩa tương tự cần review:

- `outerHTML` và `insertAdjacentHTML`.
- `document.write` và `document.writeln`.
- `Range.createContextualFragment`.
- `DOMParser.parseFromString` khi nội dung được đưa vào document đang hoạt động.
- Các wrapper như jQuery `.html()` hoặc các helper framework nhận raw HTML.

Không phải mọi lần dùng `innerHTML` đều tự động tạo lỗ hổng; chuỗi HTML tĩnh do code kiểm soát có rủi ro khác với chuỗi ghép từ dữ liệu không tin cậy. Tuy vậy, ưu tiên API tạo DOM an toàn để tránh việc một thay đổi sau này đưa input vào cùng sink.

## 3. Dùng textContent để hiển thị văn bản

Nếu mục tiêu là hiển thị nội dung như text, dùng `textContent`:

~~~js
const comment = new URLSearchParams(location.search).get("comment") ?? "";
document.querySelector("#result").textContent = comment;
~~~

Browser tạo text node và không parse chuỗi đó như HTML. Một chuỗi có dấu ngoặc nhọn, tag hoặc event-handler text sẽ hiển thị như văn bản.

Đối với nội dung nhiều dòng, có thể dùng CSS như `white-space: pre-wrap` trên phần tử hiển thị, thay vì chuyển newline thành thẻ HTML rồi gán `innerHTML`.

Phân biệt một số API:

| API | Hành vi | Cách dùng |
|---|---|---|
| `textContent` | Đặt text node, không parse thành HTML | Ưu tiên để hiển thị text |
| `innerText` | Đọc/đặt text theo cách tính layout và hiển thị | Dùng khi cần ngữ nghĩa text hiển thị; không phải HTML sink |
| `innerHTML` | Parse chuỗi thành markup | Tránh với dữ liệu không tin cậy |
| `insertAdjacentHTML` | Parse chuỗi HTML tại vị trí chỉ định | Tránh với dữ liệu không tin cậy |
| `setAttribute` | Đặt giá trị attribute | Chỉ dùng cho attribute đã biết và giá trị được kiểm tra theo context |

`textContent` cũng có thể xóa các node con hiện có khi được gán giá trị mới; hãy chọn đúng phần tử đích và không gán lên vùng chứa các control cần giữ lại.

## 4. Tạo DOM bằng API có cấu trúc

Khi cần tạo element, tạo node rồi gán nội dung và thuộc tính riêng:

~~~js
const item = document.createElement("li");
const label = document.createElement("span");
label.textContent = userSuppliedName;
item.append(label);
document.querySelector("#items").append(item);
~~~

Cách này giữ dữ liệu ở text node, không yêu cầu browser parse chuỗi thành markup. Với attribute, dùng tên cố định do code kiểm soát và giá trị phù hợp với attribute đó:

~~~js
const image = document.createElement("img");
image.alt = "Ảnh hồ sơ";
image.src = validatedImageUrl;
document.querySelector("#profile").append(image);
~~~

`validatedImageUrl` phải được tạo sau khi parse URL và kiểm tra scheme/origin hoặc nguồn ảnh theo chính sách. Việc gán qua property không tự làm một URL như `javascript:...` trở nên an toàn. Tránh cho người dùng điều khiển tên attribute, vì một attribute khác có thể có ngữ nghĩa thực thi hoặc tải tài nguyên.

Không dùng `setAttribute("onclick", userInput)` hoặc tạo attribute bắt đầu bằng `on`. Event handler nên được gắn bằng function reference:

~~~js
button.addEventListener("click", () => {
  submitSelectedItem(itemId);
});
~~~

## 5. eval và các API thực thi chuỗi

`eval` diễn giải chuỗi như JavaScript trong ngữ cảnh hiện tại. Nếu dữ liệu không tin cậy đi vào `eval`, attacker có thể điều khiển code chạy với quyền của trang:

~~~js
// Không an toàn: input được diễn giải như JavaScript.
const expression = new URLSearchParams(location.search).get("expression");
const result = eval(expression);
~~~

Các API hoặc cách viết có rủi ro tương tự:

- `new Function(source)` hoặc `Function(source)`.
- `setTimeout("someCode()", delay)` và `setInterval("someCode()", delay)`.
- `javascript:` URL khi được đặt hoặc điều hướng từ dữ liệu không tin cậy.
- Các thư viện expression/template engine có tính năng compile hoặc evaluate chuỗi.
- Công cụ scripting hoặc plugin nhận code từ người dùng.

Không thay `eval` bằng `Function` rồi xem đó là biện pháp bảo mật. Cả hai đều biến chuỗi thành code. Không dùng sandbox tự chế bằng cách xóa một vài global; JavaScript có nhiều đường truy cập môi trường và sandbox cần được thiết kế như một ranh giới cô lập thực sự.

Nếu cần tính toán hoặc chọn hành động từ input, dùng parser giới hạn theo grammar nghiệp vụ, enum, map hàm cố định hoặc expression language có sandbox được thiết kế chuyên biệt. Không xây một parser biểu thức bằng cách xóa ký tự “nguy hiểm” rồi gọi eval.

## 6. Dùng JSON.parse thay vì eval để đọc JSON

JSON là định dạng dữ liệu, không phải JavaScript source. Không parse JSON bằng cách bọc chuỗi vào ngoặc rồi gọi `eval`:

~~~js
// Không an toàn: nội dung không phải JSON thuần có thể được thực thi.
const object = eval("(" + responseText + ")");
~~~

Dùng parser JSON:

~~~js
const object = JSON.parse(responseText);

if (
  object === null ||
  typeof object !== "object" ||
  Array.isArray(object) ||
  typeof object.displayName !== "string"
) {
  throw new Error("Invalid response shape");
}
~~~

`JSON.parse` chỉ parse cú pháp JSON; nó không chạy JavaScript trong chuỗi và không chứng minh object đáp ứng hợp đồng nghiệp vụ. Sau parse vẫn cần kiểm tra kiểu, trường bắt buộc, kích thước, miền giá trị và quyền. Với object lồng nhau, kiểm tra schema ở mọi tầng cần thiết.

Không đưa object vừa parse vào DOM bằng `innerHTML` hoặc vào một sink thực thi. Parser an toàn không bảo đảm cách sử dụng tiếp theo an toàn.

## 7. String-based event handler là anti-pattern

Không gắn hành vi bằng cách đưa chuỗi JavaScript vào HTML attribute:

~~~js
// Không an toàn: chuỗi được diễn giải như mã handler.
button.setAttribute("onclick", "submitItem('" + itemId + "')");
~~~

Không sinh markup có inline handler:

~~~html
<!-- Không an toàn nếu itemId đến từ input hoặc dữ liệu ngoài -->
<button onclick="submitItem('USER_VALUE')">Gửi</button>
~~~

Thay bằng event listener và closure:

~~~js
button.addEventListener("click", () => {
  submitItem(itemId);
});
~~~

Với danh sách phần tử, tạo từng button qua DOM API, gắn callback có tham chiếu tới ID đã kiểm tra. Không nối ID vào chuỗi code. Closure giữ dữ liệu trong biến JavaScript, nên browser không phải parse dữ liệu như mã.

Phân biệt các cách đặt handler:

| Cách | Đánh giá |
|---|---|
| `element.onclick = function (event) { ... }` | Function reference; an toàn hơn inline string, nhưng có thể ghi đè handler khác |
| `element.addEventListener("click", handler)` | Cách ưu tiên; hỗ trợ nhiều listener và quản lý vòng đời rõ |
| `setAttribute("onclick", "code")` | String-based handler; tránh |
| `onclick="code"` trong HTML | Inline handler; tránh |
| `setTimeout(callback, delay)` | Truyền function reference; phù hợp |
| `setTimeout("code", delay)` | Chuỗi được compile như code; tránh |

## 8. URL và attribute vẫn cần kiểm tra riêng

DOM API giúp tránh HTML parsing nhưng không tự xác thực ngữ nghĩa của URL hoặc attribute. Ví dụ, đặt `href` từ input có thể tạo liên kết dùng scheme không mong muốn. Hãy parse URL và allowlist scheme, host hoặc origin theo yêu cầu:

~~~js
function safeExternalUrl(value) {
  let url;
  try {
    url = new URL(value, window.location.origin);
  } catch {
    throw new Error("Invalid URL");
  }

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new Error("Unsupported URL scheme");
  }

  return url.href;
}

const link = document.createElement("a");
link.textContent = linkLabel;
link.href = safeExternalUrl(userProvidedUrl);
link.rel = "noopener noreferrer";
document.querySelector("#links").append(link);
~~~

Nếu chỉ cho phép link nội bộ, kiểm tra origin khớp chính xác với origin ứng dụng hoặc dùng route identifier được map sang URL cố định. Nếu chỉ cho phép một số domain đối tác, dùng allowlist hostname/origin tường minh. Không dùng kiểm tra chuỗi con như `url.includes("trusted.example")`.

Attribute như `src`, `href`, `action`, `formaction`, `style` và các attribute sự kiện có ngữ nghĩa khác nhau. Không có một phép encode chung cho tất cả. Ưu tiên property/API chuyên dụng và validation theo đúng mục đích; tránh gán attribute tùy ý từ key/value do client cung cấp.

## 9. Khi thực sự cần rich HTML

Một số chức năng cần cho phép người dùng định dạng nội dung như bài viết, mô tả hoặc comment rich text. Trong trường hợp đó, `textContent` không đáp ứng yêu cầu; ứng dụng cần một sanitizer HTML chuyên dụng, được duy trì và cấu hình theo allowlist.

Quy trình:

1. Xác định element cần hỗ trợ, ví dụ đoạn văn, danh sách, liên kết và định dạng chữ.
2. Xác định attribute được phép; mặc định loại bỏ event handler và attribute không cần thiết.
3. Kiểm soát URL trong `href`/`src` theo scheme và host policy.
4. Loại bỏ script, form, embed, object, SVG hoặc các thành phần active nếu không có nhu cầu rõ ràng.
5. Dùng thư viện sanitizer uy tín, cập nhật thường xuyên và cấu hình allowlist nhỏ nhất.
6. Chỉ đưa kết quả sanitizer vào HTML sink được chỉ định.
7. Kiểm thử payload XSS trong browser và sau mọi bước biến đổi.

Ví dụ minh họa với DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

richTextContainer.innerHTML = cleanHtml;
~~~

Đây là trường hợp có chủ đích dùng HTML sink sau sanitizer. Cần quản lý phiên bản DOMPurify, cấu hình URL và hooks; không mở rộng allowlist tùy tiện. Không sửa chuỗi sau khi sanitize bằng thao tác nối thêm HTML hoặc attribute, vì thay đổi đó có thể phá kết quả bảo vệ.

Không viết sanitizer bằng regex hoặc thay thế thủ công các chuỗi như `<script>`. HTML parser có quy tắc phức tạp, markup lỗi định dạng và nhiều context; lọc chuỗi đơn giản không thể bảo đảm loại bỏ mọi hành vi nguy hiểm.

## 10. Template engine và framework không phải lý do để bỏ qua context

Template engine hiện đại thường có auto-escaping khi render text trong HTML. Giữ chế độ này bật và tránh API đánh dấu chuỗi là raw/trusted HTML nếu dữ liệu không đến từ nguồn đã được xử lý.

Các dấu hiệu cần review:

- Helper như `raw`, `safe`, `html` hoặc cú pháp tắt escaping.
- Binding cho phép parse HTML từ chuỗi.
- Component nhận prop như `dangerouslySetInnerHTML`.
- Directive hoặc pipe cho phép bypass sanitizer mặc định.
- Template tạo inline event handler hoặc chèn dữ liệu vào JavaScript block.

Ví dụ React:

~~~jsx
function Comment({ text }) {
  return <p>{text}</p>;
}
~~~

React render string như text trong JSX. Tránh:

~~~jsx
function Comment({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
~~~

Chỉ dùng cơ chế raw HTML nếu nội dung đã qua sanitizer phù hợp và component có hợp đồng rõ. Framework auto-escaping không tự bảo vệ mọi context như URL, CSS, JavaScript, HTML attribute đặc biệt hoặc DOM API được gọi thủ công.

## 11. Trusted Types và Content Security Policy

Trusted Types giúp giảm việc truyền string tùy ý vào một số DOM XSS sink bằng cách yêu cầu giá trị được tạo qua policy được cấu hình. Có thể kết hợp với CSP:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

Policy cần được thiết kế cẩn thận. Nếu policy chỉ trả nguyên input từ `createHTML`, nó trở thành đường bypass có tên gọi “trusted” nhưng không thực hiện sanitization. Chỉ policy được review mới được phép tạo TrustedHTML/TrustedScriptURL theo nhu cầu; tránh tạo policy mặc định quá rộng.

CSP có thể hạn chế inline script, eval và nguồn script được tải. Ví dụ, không cho `'unsafe-eval'` và tránh `'unsafe-inline'` trong script policy khi ứng dụng có thể hoạt động không cần chúng. Tuy nhiên:

- CSP là defense-in-depth, không thay output encoding hoặc safe DOM API.
- Một policy quá rộng có thể vẫn cho phép XSS.
- Report-Only giúp quan sát vi phạm nhưng không chặn hành vi.
- Cần kiểm tra report và dần loại bỏ inline handler/eval trước khi enforce policy nghiêm ngặt.

Không thêm `'unsafe-eval'` chỉ để làm ứng dụng chạy khi có thể thay string evaluation bằng function reference hoặc parser dữ liệu.

## 12. Chuyển đổi anti-pattern thành cách làm an toàn

| Anti-pattern | Thay thế ưu tiên | Lý do |
|---|---|---|
| `element.innerHTML = userText` | `element.textContent = userText` | Hiển thị text, không parse markup |
| Nối chuỗi HTML để tạo danh sách | `createElement`, `textContent`, `append` | Tạo DOM theo cấu trúc |
| `eval(jsonText)` | `JSON.parse(jsonText)` rồi validate | Parse dữ liệu, không thực thi code |
| `new Function(userText)` | Enum/map hàm cố định hoặc parser giới hạn | Không compile input thành JavaScript |
| `setTimeout("doWork()", delay)` | `setTimeout(doWork, delay)` | Truyền function reference |
| `setAttribute("onclick", code)` | `addEventListener("click", handler)` | Không dùng chuỗi làm event handler |
| `href = userUrl` | Parse URL, allowlist scheme/origin, rồi gán | Kiểm soát destination |
| Raw rich HTML | Sanitizer chuyên dụng + allowlist + Trusted Types khi phù hợp | Chỉ giữ markup nghiệp vụ cho phép |
| Raw template helper | Auto-escaping mặc định và component text | Duy trì output encoding theo context |

## 13. Sai lầm thường gặp

| Sai lầm | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Chỉ chặn chuỗi `<script>` | XSS có nhiều element, attribute, URL và parser context | Tránh HTML sink; nếu cần rich HTML, dùng sanitizer |
| Encode HTML rồi đưa vào JavaScript | Encoder sai context có thể phá escape hoặc tạo code | Không tạo code từ dữ liệu; dùng data channel và JSON parser |
| Nghĩ dữ liệu trong database là trusted | Nội dung có thể bắt nguồn từ người dùng hoặc tích hợp | Giữ taint/trust boundary qua mọi tầng |
| Dùng eval để parse JSON | JSON không cần JavaScript execution | Dùng JSON.parse và schema validation |
| Chuyển eval sang Function | Vẫn compile string thành code | Dùng logic tĩnh hoặc parser giới hạn |
| Dùng setTimeout với chuỗi | Browser thực thi chuỗi như code | Truyền callback function |
| Dùng inline onclick vì tiện | Dữ liệu có thể đi vào JavaScript context | addEventListener với closure |
| Sanitizer tự viết bằng regex | Không hiểu đầy đủ cú pháp HTML và browser parsing | Dùng thư viện sanitizer được duy trì |
| Sanitize rồi nối thêm chuỗi HTML | Có thể phá kết quả sanitize | Hoàn tất xử lý trước sanitizer; không mutate sau |
| Dựa vào CSP để bỏ qua safe sink | CSP có thể bị cấu hình rộng hoặc chưa enforce | Safe DOM API, validation, encoding và CSP cùng lớp |

## 14. Kiểm thử DOM XSS và string execution

Kiểm thử phải xác nhận dữ liệu không tin cậy luôn được xử lý như dữ liệu và không trở thành markup hoặc code. Thực hiện trong môi trường test với fixture vô hại; không dùng payload trên người dùng thật.

Ma trận kiểm thử:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Text chứa dấu ngoặc nhọn và chuỗi tag | Hiển thị nguyên dạng text; không tạo element mới |
| Input chứa dấu quote và attribute text | Không tạo attribute hoặc handler mới |
| URL dùng scheme không được phép | Bị từ chối trước khi gán href/src |
| JSON chứa chuỗi giống JavaScript | JSON.parse trả dữ liệu; không thực thi |
| eval/Function/string timer được tìm thấy | Static analysis hoặc code review yêu cầu thay thế |
| String-based onclick | Không có handler sinh từ chuỗi; dùng addEventListener |
| Rich HTML đã sanitize | Chỉ element/attribute trong allowlist được giữ |
| Rich HTML có URL không hợp lệ | URL bị loại bỏ hoặc chuẩn hóa theo policy |
| Template raw helper | Chỉ được dùng tại vị trí đã review và với dữ liệu đã sanitize |
| Trusted Types enforcement | Sink không nhận string tùy ý; policy chỉ tạo nội dung đã kiểm soát |
| CSP không cho unsafe-eval | Ứng dụng không phụ thuộc eval hoặc Function |
| Log/comment từ người dùng trong admin view | Dashboard hiển thị như text; không có stored XSS |

Kết hợp:

- Static search/lint cho `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `Function`, string timer và inline handler.
- Code review theo source-to-sink để tìm luồng dữ liệu thực tế.
- Unit test cho sanitizer, URL policy và schema validation.
- Browser integration test xác nhận DOM tree, navigation và CSP/Trusted Types.
- Regression test cho các component render comment, profile, notification, search result và log.

Static search chỉ tìm được dấu hiệu; nó không chứng minh mọi occurrence có lỗ hổng hoặc mọi luồng nguy hiểm đã được phát hiện. Review ngữ cảnh sử dụng và test trong browser vẫn cần thiết.

## 15. Checklist review

- [ ] Không đưa dữ liệu không tin cậy trực tiếp vào innerHTML, outerHTML hoặc insertAdjacentHTML.
- [ ] Text người dùng được hiển thị bằng textContent hoặc binding text an toàn.
- [ ] DOM được tạo bằng createElement và API có cấu trúc.
- [ ] Không dùng eval, Function hoặc string-based timer với dữ liệu bên ngoài.
- [ ] Không tạo inline event handler hoặc setAttribute cho attribute bắt đầu bằng on.
- [ ] Event được đăng ký bằng addEventListener và function reference.
- [ ] URL được parse và kiểm tra scheme/origin/host theo allowlist trước khi sử dụng.
- [ ] Rich HTML dùng sanitizer chuyên dụng với allowlist nhỏ và được cập nhật.
- [ ] Không sửa hoặc nối HTML sau bước sanitize.
- [ ] Template auto-escaping được bật; raw HTML bypass được review.
- [ ] Trusted Types/CSP được dùng như defense-in-depth, không thay thế validation và safe sink.
- [ ] Không dùng 'unsafe-eval' chỉ để duy trì string evaluation.
- [ ] JSON được parse bằng JSON.parse rồi validate schema.
- [ ] Có test source-to-sink, browser DOM, URL, sanitizer, CSP và log viewer.

## Kết luận

`innerHTML`, `eval` và string-based event handler là anti-pattern vì chúng biến dữ liệu thành markup hoặc code trong browser. Với text, dùng `textContent`; với DOM, dùng API tạo node; với event, dùng `addEventListener` và function reference; với JSON, dùng `JSON.parse` cùng schema validation. Nếu cần rich HTML, sanitizer chuyên dụng với allowlist phải chạy trước sink và không bị thay đổi sau đó. Kiểm tra URL theo scheme/origin, giữ template auto-escaping và dùng CSP/Trusted Types như lớp phòng thủ bổ sung. Quan trọng nhất là lần theo source-to-sink để bảo đảm dữ liệu không tin cậy không bao giờ trở thành code ngoài ý muốn.
