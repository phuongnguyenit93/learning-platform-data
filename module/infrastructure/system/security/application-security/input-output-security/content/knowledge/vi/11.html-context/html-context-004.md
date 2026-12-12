# Safe DOM APIs thay cho innerHTML

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **HTML context**. Nội dung tập trung vào việc thay các thao tác chèn chuỗi HTML bằng API DOM có cấu trúc để dữ liệu không tin cậy được giữ ở dạng văn bản hoặc giá trị thuộc tính. Mục tiêu là giảm nguy cơ DOM-based XSS và stored/reflected XSS trong mã phía client, đồng thời xác định những trường hợp cần rich HTML và các sink vẫn phải kiểm soát riêng.

`innerHTML` là một DOM injection sink: browser parse chuỗi được gán thành markup và tạo DOM mới. Nếu chuỗi chứa dữ liệu do người dùng hoặc service khác kiểm soát, dữ liệu có thể thay đổi cấu trúc tài liệu hoặc tạo phần tử/thuộc tính có hành vi nguy hiểm. Các API như `textContent`, `createElement`, `createTextNode`, `append` và `replaceChildren` cho phép xây dựng DOM theo từng node, giúp dữ liệu văn bản không bị parse thành HTML.

## 1. Vì sao cần thay innerHTML?

Một ứng dụng có thể lấy nội dung từ query string, URL fragment, form, API response, database, local storage, message hoặc file import. Mã client thường dùng nội dung đó để cập nhật giao diện. Nếu cập nhật bằng cách nối chuỗi rồi gán vào `innerHTML`, browser trở thành bộ thông dịch cho nội dung mà ứng dụng không kiểm soát.

Ví dụ không an toàn:

~~~js
const params = new URLSearchParams(location.search);
const name = params.get("name") || "";

document.querySelector("#greeting").innerHTML =
  "Xin chào, " + name;
~~~

Ở đây, giá trị `name` được đưa vào chuỗi HTML. Browser parse kết quả như markup. Một input được tạo có chủ đích có thể tạo phần tử ngoài dự kiến, kích hoạt event handler hoặc đưa URL nguy hiểm vào thuộc tính. Việc giá trị đến từ query string, API nội bộ hoặc database không làm sink này an toàn.

Nếu mục tiêu chỉ là hiển thị lời chào, dùng text node:

~~~js
const params = new URLSearchParams(location.search);
const name = params.get("name") || "";

document.querySelector("#greeting").textContent =
  "Xin chào, " + name;
~~~

Browser hiển thị chuỗi như văn bản. Các ký tự có ý nghĩa trong HTML không được parse thành thẻ hoặc thuộc tính.

Rủi ro không chỉ xuất hiện ở `innerHTML`. Những sink cần rà soát gồm `outerHTML`, `insertAdjacentHTML`, `document.write`, `Range.createContextualFragment`, các API compile template từ chuỗi và các thư viện có chức năng parse HTML. Đổi tên hàm hoặc chuyển dữ liệu qua một biến khác không loại bỏ rủi ro nếu cuối cùng chuỗi vẫn được đưa vào parser.

## 2. Phân biệt nguồn dữ liệu và DOM sink

Khi review mã client, lần theo luồng từ source tới sink. Source là nơi dữ liệu không tin cậy đi vào; sink là API hoặc thuộc tính mà browser diễn giải theo một ngữ cảnh cụ thể.

| Nguồn (source) | Ví dụ | Sink cần chú ý |
|---|---|---|
| URL | Query string, path, fragment, redirect parameter. | `innerHTML`, URL navigation, `href`, `src`. |
| Browser storage | localStorage, sessionStorage, IndexedDB. | DOM HTML sink, template compiler, thuộc tính URL. |
| Message | `postMessage`, BroadcastChannel, WebSocket. | DOM update, event dispatch, template render. |
| API response | JSON field, GraphQL result, service response. | `innerHTML`, raw HTML component, URL/style property. |
| Dữ liệu đã lưu | Bình luận, tên hiển thị, mô tả, nội dung CMS. | Server-rendered HTML, widget, trang quản trị, email preview. |
| File/import | CSV, Markdown, HTML export hoặc metadata tệp. | Markdown renderer, rich-text editor, DOM parser. |

Một source có thể đi qua nhiều transformation: decode, parse JSON, normalize Unicode, ghép chuỗi, render Markdown, cache và hydrate state. Cần xác định bước nào biến dữ liệu thành markup hoặc chương trình. Validation có thể xác nhận giá trị đúng kiểu và độ dài, nhưng không làm cho chuỗi an toàn để parse thành HTML.

Mô hình kiểm tra:

1. Xác định ai có thể kiểm soát dữ liệu.
2. Theo dõi dữ liệu qua các lớp biến đổi.
3. Phân loại sink theo ngữ cảnh: text, HTML, attribute, URL, JavaScript hoặc CSS.
4. Chọn API DOM phù hợp với mục tiêu hiển thị.
5. Kiểm tra quyền và chính sách nghiệp vụ riêng.
6. Kiểm thử DOM kết quả trong browser.

## 3. API DOM an toàn cho văn bản

### textContent

`textContent` đọc hoặc đặt nội dung text của một node và các node con. Khi đặt giá trị, browser thay nội dung con bằng text, không parse chuỗi đó thành HTML.

~~~js
const status = document.querySelector("#status");
status.textContent = apiResult.message;
~~~

Đây là lựa chọn mặc định khi hiển thị nội dung thuần như tên, tiêu đề, thông báo, mô tả hoặc nội dung người dùng. Không cần tự thay thế dấu nhỏ hơn, dấu lớn hơn, dấu nháy hay dấu và trước khi gán vào `textContent`. Tự escape trước có thể khiến người dùng nhìn thấy chuỗi escape không mong muốn.

`textContent` cũng có thể dùng để xóa nội dung cũ:

~~~js
container.textContent = "";
~~~

Tuy nhiên, cần nhớ rằng `textContent` là cách đặt văn bản, không phải bộ lọc nội dung cho mọi loại phần tử. Không đưa dữ liệu không tin cậy vào nội dung của phần tử `script` hoặc `style` rồi cho rằng đã an toàn; những phần tử này có ngữ nghĩa riêng khi được đưa vào tài liệu. Hãy giữ mã script và CSS là nội dung tĩnh do ứng dụng kiểm soát.

### createTextNode

`document.createTextNode` tạo một text node tường minh. API này hữu ích khi cần ghép nhiều phần văn bản với các node đã tạo:

~~~js
const message = document.querySelector("#message");
const label = document.createElement("strong");

label.textContent = "Tài khoản:";
message.replaceChildren(
  label,
  document.createTextNode(" " + profile.displayName)
);
~~~

Tên hiển thị được đưa vào text node. Browser không diễn giải nó thành markup.

### append và replaceChildren

`append` nhận node hoặc chuỗi. Chuỗi được thêm vào như text node; node được thêm như node DOM. `replaceChildren` thay các node con hiện tại bằng các node hoặc chuỗi được cung cấp. Đây là lựa chọn phù hợp khi muốn render lại danh sách hoặc vùng giao diện:

~~~js
const list = document.querySelector("#results");
const fragment = document.createDocumentFragment();

for (const item of results) {
  const row = document.createElement("li");
  row.textContent = item.title;
  fragment.append(row);
}

list.replaceChildren(fragment);
~~~

Mỗi tiêu đề trở thành text trong một phần tử `li`. Không cần tạo một chuỗi HTML lớn rồi parse lại.

`append` và `replaceChildren` không tự làm mọi node an toàn. Nếu ứng dụng tạo một node có thuộc tính nguy hiểm, gán URL không được kiểm tra hoặc chèn phần tử có ngữ nghĩa thực thi, hành vi vẫn có thể nguy hiểm. An toàn đến từ việc chọn đúng loại node, thuộc tính cố định và dữ liệu được xử lý theo đúng ngữ cảnh.

## 4. Tạo cấu trúc bằng createElement

Khi cần markup có cấu trúc, tạo từng phần tử bằng `document.createElement` với tên thẻ cố định do ứng dụng quyết định:

~~~js
function renderProfile(profile, target) {
  const card = document.createElement("article");
  const heading = document.createElement("h2");
  const description = document.createElement("p");

  card.classList.add("profile-card");
  heading.textContent = profile.displayName;
  description.textContent = profile.description;

  card.append(heading, description);
  target.replaceChildren(card);
}
~~~

Trong ví dụ này, tên thẻ và class được xác định trong mã. Dữ liệu profile chỉ được đặt vào text node. Không lấy tên thẻ hoặc tên thuộc tính trực tiếp từ input:

~~~js
// Không an toàn: input quyết định cấu trúc phần tử.
const element = document.createElement(userProvidedTag);
~~~

Nếu sản phẩm cần cho phép người dùng chọn một loại component, ánh xạ lựa chọn vào danh sách cố định:

~~~js
const allowedTags = {
  paragraph: "p",
  heading: "h2",
  quote: "blockquote"
};

const tagName = allowedTags[item.kind] || "p";
const node = document.createElement(tagName);
node.textContent = item.text;
~~~

Dữ liệu quyết định một lựa chọn trong allowlist; nó không trở thành cú pháp HTML tùy ý.

### DocumentFragment

`document.createDocumentFragment` tạo một vùng chứa DOM tạm để xây dựng nhiều node trước khi gắn vào tài liệu. Dùng fragment giúp mã rõ ràng và có thể giảm số lần cập nhật DOM:

~~~js
const fragment = document.createDocumentFragment();

for (const notification of notifications) {
  const item = document.createElement("li");
  item.textContent = notification.message;
  fragment.append(item);
}

document.querySelector("#notifications").replaceChildren(fragment);
~~~

Fragment không phải sanitizer. Nó chỉ là cách tổ chức node; nếu node con có thuộc tính URL hoặc phần tử nguy hiểm, những thuộc tính đó vẫn cần chính sách riêng.

## 5. Điền dữ liệu vào template DOM tĩnh

Có thể giữ cấu trúc HTML tĩnh trong phần tử `template` do ứng dụng sở hữu, sau đó clone node và điền dữ liệu bằng API DOM. Cách này phù hợp khi giao diện có cấu trúc phức tạp nhưng dữ liệu thay đổi.

HTML tĩnh:

~~~html
<template id="profile-template">
  <article class="profile-card">
    <h2 data-field="name"></h2>
    <p data-field="description"></p>
  </article>
</template>
~~~

JavaScript:

~~~js
function makeProfileCard(profile) {
  const template = document.querySelector("#profile-template");
  const fragment = template.content.cloneNode(true);

  fragment.querySelector('[data-field="name"]').textContent =
    profile.displayName;

  fragment.querySelector('[data-field="description"]').textContent =
    profile.description;

  return fragment;
}

profileList.replaceChildren(
  ...profiles.map(makeProfileCard)
);
~~~

Template source phải là HTML tĩnh do ứng dụng kiểm soát. Không thay nội dung template bằng chuỗi do người dùng cung cấp, không compile template từ input và không dùng raw HTML placeholder cho field thông thường. Nếu template chứa thuộc tính URL, style hoặc event handler, cần kiểm tra riêng cách điền các giá trị đó.

Khi dùng selector để tìm node trong template, selector cũng nên là hằng số do ứng dụng định nghĩa. Không nối dữ liệu không tin cậy vào CSS selector. Nếu bắt buộc tạo selector từ một ID đã được kiểm soát, dùng API escape dành riêng cho selector và vẫn xác minh node nằm trong phạm vi template mong muốn.

## 6. Thuộc tính HTML: setAttribute không phải lúc nào cũng an toàn

`element.setAttribute(name, value)` cập nhật một thuộc tính DOM mà không parse toàn bộ chuỗi thành markup. Điều đó có ích, nhưng mức an toàn phụ thuộc vào **tên thuộc tính và ngữ nghĩa của giá trị**.

Những thuộc tính văn bản thông thường như `title`, `aria-label` hoặc `data-*` thường có thể được gán bằng API DOM với tên thuộc tính cố định:

~~~js
const button = document.createElement("button");
button.setAttribute("type", "button");
button.setAttribute("aria-label", profile.displayName);
button.textContent = "Mở hồ sơ";
~~~

Không cho input quyết định tên thuộc tính. Tránh tạo event handler attributes như `onclick`, `onerror` hoặc các thuộc tính thực thi tương tự. Không đặt dữ liệu vào `srcdoc`. Không dùng `setAttribute("style", userInput)` để nhận CSS tùy ý.

| Loại thuộc tính | Ví dụ | Kiểm soát |
|---|---|---|
| Văn bản/ARIA | `title`, `aria-label` | Tên thuộc tính cố định; gán giá trị qua DOM API. |
| Data attribute | `data-id`, `data-state` | Chỉ lưu dữ liệu; validate kiểu/độ dài và không coi giá trị là mã. |
| URL | `href`, `src`, `action`, `formaction` | Parse URL, kiểm tra scheme/host/đích theo chính sách trước khi gán. |
| Event handler | `onclick`, `onload`, `onerror` | Không gán chuỗi mã; dùng `addEventListener` với handler tĩnh. |
| Nội dung HTML lồng | `srcdoc` | Tránh với dữ liệu không tin cậy; đây là một tài liệu HTML khác. |
| CSS | `style` | Không nhận declaration tùy ý; dùng class allowlist hoặc giá trị đã kiểm tra cho từng property. |

Ví dụ, `setAttribute("href", rawValue)` không bảo đảm URL an toàn. Một URL có scheme không được phép vẫn có thể được gán vào thuộc tính. API DOM ngăn chuỗi được parse như một đoạn HTML mới, nhưng URL handler vẫn diễn giải giá trị theo quy tắc URL.

## 7. URL attributes phải được parse và kiểm tra

Các thuộc tính như `href`, `src` và `action` là URL sink. Hãy dùng URL parser để phân tích cấu trúc, kiểm tra scheme và host theo chính sách, rồi mới gán kết quả vào node.

Ví dụ chỉ chấp nhận URL HTTPS thuộc danh sách host được phê duyệt:

~~~js
const allowedHosts = new Set([
  "docs.example.test",
  "support.example.test"
]);

function approvedExternalUrl(rawValue) {
  let url;

  try {
    url = new URL(rawValue);
  } catch {
    return null;
  }

  if (url.protocol !== "https:") return null;
  if (!allowedHosts.has(url.hostname)) return null;
  if (url.username || url.password) return null;

  return url;
}

function renderLink(label, rawUrl) {
  const link = document.createElement("a");
  const safeUrl = approvedExternalUrl(rawUrl);

  link.textContent = label;

  if (safeUrl) {
    link.href = safeUrl.href;
    link.rel = "noopener noreferrer";
    link.target = "_blank";
  } else {
    link.removeAttribute("href");
    link.setAttribute("aria-disabled", "true");
  }

  return link;
}
~~~

Danh sách host trong ví dụ chỉ mang tính minh họa; hệ thống cần danh sách do sản phẩm phê duyệt. Nếu chức năng chỉ cần liên kết nội bộ, ưu tiên kiểm tra origin và route nội bộ. Nếu chấp nhận URL tuyệt đối, phải cân nhắc redirect, hostname IDN, port, credential trong URL và quy tắc so sánh hostname.

Không dùng kiểm tra chuỗi kiểu bắt đầu bằng `https://` thay cho URL parser. Không cho phép scheme như `javascript:` hoặc các scheme ngoài chính sách. Cũng không giả định URL an toàn ở một ngữ cảnh sẽ an toàn ở mọi ngữ cảnh: URL trong liên kết, ảnh, form action và server-side fetch có rủi ro khác nhau. Nếu backend truy cập URL do người dùng gửi, cần kiểm soát SSRF riêng.

## 8. Event handling: dùng addEventListener

Không gán chuỗi mã vào thuộc tính event như `onclick`. Hãy đăng ký callback cố định bằng `addEventListener`:

~~~js
const button = document.createElement("button");
button.type = "button";
button.textContent = "Xem chi tiết";

button.addEventListener("click", () => {
  openProfile(profile.id);
});
~~~

Handler nên gọi logic ứng dụng với dữ liệu đã được kiểm tra và authorization thực hiện ở server. Không dùng `eval` hoặc `Function` để biến dữ liệu thành callback. Không lấy tên hàm từ input rồi gọi động mà không có allowlist.

Với danh sách lớn, event delegation có thể giảm số listener:

~~~js
list.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-action]");

  if (!button || !list.contains(button)) return;

  const action = button.dataset.action;
  const itemId = button.dataset.itemId;

  if (action === "open") {
    openItem(itemId);
  }
});
~~~

Các giá trị trong dataset vẫn là dữ liệu. Kiểm tra action bằng allowlist, validate ID và kiểm tra quyền trên server khi thực hiện thao tác. `data-action` không phải cơ chế phân quyền.

## 9. CSS và style: dùng class hoặc giá trị có giới hạn

Không nối chuỗi input vào thuộc tính `style` hoặc tạo CSS rule động. Nếu người dùng chọn trạng thái, màu hoặc kiểu hiển thị, ánh xạ lựa chọn sang class cố định:

~~~js
const stateClasses = {
  success: "status-success",
  warning: "status-warning",
  error: "status-error"
};

function setStatusClass(node, requestedState) {
  node.classList.remove(
    "status-success",
    "status-warning",
    "status-error"
  );

  const className = stateClasses[requestedState];

  if (className) node.classList.add(className);
}
~~~

Nếu cần gán một giá trị style đơn giản, chọn property cố định và parse giá trị theo miền hợp lệ. Ví dụ, chiều rộng có thể được chuyển thành số và giới hạn trong khoảng cho phép trước khi gán `style.width` theo đơn vị cố định. Không nhận nguyên chuỗi CSS hoặc URL từ người dùng.

`CSS.escape` chỉ phục vụ escape một giá trị trong CSS selector. Nó không phải CSS sanitizer, không kiểm tra giá trị declaration và không thay thế allowlist.

## 10. Những API trông giống DOM API an toàn nhưng vẫn parse markup

Không phải API nào thuộc DOM cũng giữ chuỗi ở dạng text. Một số API được thiết kế để parse HTML:

| API | Hành vi | Cách xử lý |
|---|---|---|
| `innerHTML` | Parse chuỗi thành HTML và thay node con. | Dùng API tạo node; nếu rich HTML bắt buộc, sanitize theo chính sách. |
| `outerHTML` | Parse chuỗi để thay chính phần tử và cấu trúc của nó. | Tránh với dữ liệu không tin cậy. |
| `insertAdjacentHTML` | Parse chuỗi thành HTML tại vị trí được chỉ định. | Dùng `insertAdjacentElement` hoặc `insertAdjacentText` khi phù hợp. |
| `document.write` | Ghi chuỗi vào luồng tài liệu và để parser xử lý. | Loại bỏ khỏi luồng render dữ liệu động. |
| `Range.createContextualFragment` | Parse chuỗi theo ngữ cảnh HTML thành fragment. | Không coi fragment là đã sanitize. |
| `DOMParser.parseFromString(..., "text/html")` | Parse chuỗi thành một tài liệu HTML. | Parser không phải sanitizer; không đưa kết quả vào DOM sống nếu chưa kiểm soát. |

Cần đặc biệt thận trọng với thư viện tiện ích có hàm tên như `renderHtml`, `html`, `unsafeHTML` hoặc helper đánh dấu chuỗi là safe. Tên API không đủ để xác định hành vi. Hãy kiểm tra tài liệu và xác định liệu thư viện có parse HTML, tạo event handler, gán URL hay bỏ qua auto-escaping hay không.

## 11. Nếu bắt buộc hiển thị rich HTML

Một số sản phẩm cần rich text: trình soạn thảo, mô tả có định dạng, nội dung CMS hoặc bình luận cho phép danh sách và liên kết. Trong trường hợp này, text node đơn thuần không đáp ứng yêu cầu. Cần một pipeline riêng:

1. Xác định chính xác tập markup mà sản phẩm cho phép.
2. Dùng parser và thư viện sanitizer HTML chuyên dụng, được cập nhật.
3. Cấu hình allowlist thẻ, thuộc tính và URL scheme; tắt raw HTML hoặc plugin không cần thiết.
4. Không tự viết sanitizer bằng regex.
5. Chỉ đưa kết quả sanitizer vào một sink rich HTML đã được kiểm soát.
6. Không sửa chuỗi sau sanitize theo cách có thể đưa markup nguy hiểm trở lại.
7. Kiểm thử mọi đường render, bao gồm widget, trang quản trị và preview.

Ví dụ minh họa với DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href"]
});

richTextContainer.innerHTML = cleanHtml;
~~~

Đây là ngoại lệ có chủ đích cho chức năng rich text. Danh sách cho phép cần được xem xét theo yêu cầu sản phẩm; liên kết vẫn cần chính sách URL phù hợp. Việc đặt tên biến là `cleanHtml` không tự chứng minh chuỗi an toàn. Chỉ sử dụng giá trị sau khi sanitizer đáng tin thực sự đã xử lý đúng cấu hình.

Nếu có thể, dùng API trả về node hoặc TrustedHTML theo hợp đồng của thư viện và tích hợp Trusted Types. Trusted Types giúp kiểm soát luồng dữ liệu vào các injection sink, nhưng policy tạo TrustedHTML phải dùng sanitizer thật. Một policy chỉ bọc mọi chuỗi tùy ý sẽ không cung cấp bảo vệ có ý nghĩa.

## 12. DOM clobbering, ID và tên thuộc tính

Khi markup không tin cậy được đưa vào DOM, phần tử có `id` hoặc `name` đặc biệt có thể làm thay đổi cách một số mã cũ truy cập thuộc tính trên `window` hoặc form. Hiện tượng này thường được gọi là DOM clobbering. Dùng DOM API để tạo node có cấu trúc cố định giúp giảm bề mặt tấn công, nhưng vẫn cần tránh dựa vào truy cập global theo tên phần tử.

Các nguyên tắc nên áp dụng:

- Lấy node bằng `getElementById`, `querySelector` với selector cố định hoặc tham chiếu đã lưu; không dựa vào `window.someName` do phần tử có thể chiếm tên.
- Không dùng `name` hoặc `id` do người dùng cung cấp làm định danh global.
- Nếu cần lưu ID người dùng trong DOM, dùng `data-*` sau khi validate và vẫn truy xuất qua node cụ thể.
- Không dùng tên field do client cung cấp để ghi vào object đặc biệt hoặc API có nguy cơ prototype pollution.
- Với form, tham chiếu rõ ràng tới element cần đọc thay vì dựa vào thuộc tính động theo tên field.

DOM API an toàn xử lý cách tạo node; nó không thay thế validation, kiểm soát tên định danh hoặc authorization.

## 13. Ví dụ tổng hợp: render danh sách bình luận

Giả sử API trả về danh sách bình luận có tên người viết, nội dung và URL hồ sơ. Mục tiêu là hiển thị chúng thành danh sách, không cần rich HTML.

~~~js
function approvedProfileUrl(rawUrl) {
  try {
    const url = new URL(rawUrl, window.location.origin);

    if (url.origin !== window.location.origin) return null;
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;

    return url;
  } catch {
    return null;
  }
}

function renderComments(comments, target) {
  const fragment = document.createDocumentFragment();

  for (const comment of comments) {
    const item = document.createElement("li");
    const author = document.createElement("a");
    const body = document.createElement("p");

    author.textContent = comment.authorName;

    const profileUrl = approvedProfileUrl(comment.profileUrl);
    if (profileUrl) {
      author.href = profileUrl.href;
    } else {
      author.removeAttribute("href");
      author.setAttribute("aria-disabled", "true");
    }

    body.textContent = comment.body;

    item.append(author, body);
    fragment.append(item);
  }

  target.replaceChildren(fragment);
}
~~~

Các field từ API được coi là dữ liệu không tin cậy. Tên người viết và nội dung bình luận được gán vào text node. URL hồ sơ được parse và giới hạn ở cùng origin trước khi gán vào thuộc tính href. Cấu trúc phần tử và tên thuộc tính do ứng dụng quyết định.

Nếu bình luận hỗ trợ HTML rich text, không thay `body.textContent` bằng `body.innerHTML = comment.body`. Hãy thiết kế một pipeline rich-text riêng với sanitizer, allowlist và kiểm thử theo mục rich HTML ở trên.

## 14. Kiểm thử và rà soát DOM sink

Kiểm thử nên xác minh DOM cuối cùng và hành vi browser, không chỉ kiểm tra chuỗi trước khi render.

### Test cho text node

- Đưa vào chuỗi chứa dấu nhỏ hơn/lớn hơn, dấu nháy, dấu và và ký tự Unicode.
- Xác minh nội dung hiển thị nguyên văn theo chính sách.
- Xác minh không xuất hiện phần tử hoặc thuộc tính ngoài dự kiến.
- Xác minh `textContent` của node chứa giá trị mong đợi.

### Test cho thuộc tính và URL

- Dùng URL có scheme ngoài allowlist, hostname không được phép hoặc credential trong URL.
- Kiểm tra thuộc tính `href`, `src` và `action` chỉ được gán sau khi URL qua chính sách.
- Kiểm tra tên thuộc tính không thể bị input điều khiển.
- Xác minh không có event handler attribute được tạo từ dữ liệu.

### Test cho event và template

- Xác minh handler được đăng ký bằng callback tĩnh.
- Kiểm tra dữ liệu không được compile thành template source.
- Rà soát helper raw HTML và component cho phép bỏ escaping.
- Kiểm tra template DOM là markup tĩnh do ứng dụng sở hữu.

### Test cho rich text

- Xác minh thẻ, thuộc tính và scheme ngoài allowlist bị sanitizer loại bỏ.
- Kiểm thử nội dung đã lưu trước đây và nội dung mới.
- Kiểm tra mọi nơi hiển thị cùng một nội dung: trang người dùng, quản trị, preview và widget.
- Xác minh không có transformation sau sanitize làm markup nguy hiểm quay lại.

### Rà soát mã

Tìm các API và thuộc tính có thể là sink:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`.
- `Range.createContextualFragment` và `DOMParser.parseFromString`.
- `eval`, `Function` và các template compiler nhận chuỗi.
- `dangerouslySetInnerHTML`, `v-html`, `{@html}` hoặc API tương đương của framework.
- Thuộc tính URL như `href`, `src`, `action` và thuộc tính có ngữ nghĩa đặc biệt như `srcdoc`.
- Event handler attributes và các thao tác gán style/CSS động.

Kết quả tìm kiếm chỉ là danh sách điểm cần xem xét. Một sink có thể an toàn nếu dữ liệu là hằng số đáng tin hoặc đã qua sanitizer được kiểm chứng; ngược lại, một wrapper tùy chỉnh có thể che giấu sink HTML. Lần ngược từ từng sink về source và kiểm tra toàn bộ transformation.

## 15. Phòng vệ bổ sung

Safe DOM APIs là kiểm soát chính cho việc tạo giao diện, nhưng nên kết hợp các lớp phòng vệ phù hợp:

- **Output encoding:** template server phải auto-escape theo ngữ cảnh; dữ liệu từ API khi render trên client phải đi vào text node hoặc thuộc tính đã kiểm soát.
- **Content Security Policy:** dùng nonce/hash cho script hợp lệ, hạn chế inline script và nguồn script; CSP hỗ trợ giảm tác động khi còn lỗi XSS.
- **Trusted Types:** có thể yêu cầu giá trị đi vào các DOM injection sink phải qua policy được định nghĩa.
- **Sanitizer cập nhật:** chỉ dùng cho rich HTML mà sản phẩm thực sự cần.
- **Content type và origin:** phục vụ nội dung do người dùng tải lên từ origin riêng hoặc dưới dạng download khi phù hợp.
- **Authorization phía server:** một giao diện render an toàn vẫn có thể tiết lộ dữ liệu nếu API trả field không được phép.

CSP và Trusted Types không biến `innerHTML` thành API mặc định an toàn. Hãy giảm số sink HTML, kiểm soát những sink còn lại và giữ chính sách nhất quán giữa server và client.

## 16. Checklist triển khai

- [ ] Dữ liệu không tin cậy được hiển thị bằng `textContent`, `createTextNode` hoặc API DOM tương đương.
- [ ] Cấu trúc phần tử được tạo bằng `createElement` với tên thẻ do ứng dụng quyết định.
- [ ] Danh sách được render bằng `DocumentFragment`, `append` hoặc `replaceChildren` khi phù hợp.
- [ ] Template được giữ tĩnh; dữ liệu chỉ được điền qua node và thuộc tính đã kiểm soát.
- [ ] Không có input điều khiển tên thẻ, tên thuộc tính hoặc event handler.
- [ ] Các thuộc tính URL được parse và kiểm tra scheme/host/đích trước khi gán.
- [ ] CSS class đến từ allowlist; không nhận nguyên CSS declaration từ người dùng.
- [ ] Event được đăng ký bằng `addEventListener` với callback tĩnh.
- [ ] Các sink parse HTML được loại bỏ hoặc giới hạn trong pipeline rich text đã sanitize.
- [ ] `DOMParser` và `createContextualFragment` không bị nhầm là sanitizer.
- [ ] ID/name không được dùng để tạo global reference; đã xem xét DOM clobbering.
- [ ] Có kiểm thử DOM kết quả cho text, URL, attributes, events và rich HTML.
- [ ] Đã rà soát sink trong framework, widget và thư viện bên thứ ba.
- [ ] CSP, Trusted Types, output encoding và authorization được áp dụng như các lớp bổ sung.

## 17. Kết luận

Khi mục tiêu là hiển thị văn bản hoặc xây dựng giao diện có cấu trúc, hãy dùng Safe DOM APIs thay cho việc nối chuỗi HTML rồi gán vào `innerHTML`. `textContent`, `createTextNode`, `createElement`, `append`, `replaceChildren` và `DocumentFragment` giữ dữ liệu ở dạng text hoặc node có cấu trúc. Thuộc tính URL, CSS, event handler và template source vẫn cần chính sách riêng. Nếu sản phẩm bắt buộc hỗ trợ rich HTML, dùng sanitizer chuyên dụng với allowlist và kiểm soát sink rõ ràng. Kết hợp các cách này với kiểm thử source-to-sink, CSP, Trusted Types và authorization giúp giảm nguy cơ XSS trong toàn bộ luồng render phía client.
