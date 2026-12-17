# Document, Element, Text, Comment và DocumentFragment

> **Trọng tâm:** Chọn thao tác theo đúng loại nút và giữ rõ nút nào đang sở hữu cấu trúc, chữ hoặc nhóm con cần chuyển. Nguyên tắc cốt lõi là kiểm tra riêng loại nút, tài liệu sở hữu và trạng thái nối; giữ được tham chiếu không có nghĩa nút ấy còn nằm trong giao diện.

## Mục tiêu học tập

- Phân loại Document, Element, Text, Comment và DocumentFragment bằng vai trò cùng hằng `nodeType` thích hợp.
- Dự đoán riêng `ownerDocument`, `parentNode` và `isConnected` khi một cây con còn tách rời hoặc đã được chèn.
- Chọn giữa sửa `Text.data` và thay `Element.textContent` để không tháo nhầm các phần tử cần giữ.
- Dựng danh sách bằng fragment, chuyển con sang đích và cập nhật qua tham chiếu của kết quả hiện hành.
- Kiểm thử dữ liệu lỗi, danh sách rỗng và nội dung template mà không đánh đồng quan hệ cây với việc nhìn thấy trên màn hình.

Khi giao diện hiển thị một dòng “DOM cơ bản”, JavaScript không thao tác lên những điểm ảnh của dòng chữ đó. Mã đang làm việc với các đối tượng trong một cây: tài liệu, phần tử, nút văn bản và có thể cả những nút không hiển thị như comment. Phân biệt đúng loại nút giúp chọn đúng API, không làm mất cấu trúc khi cập nhật nội dung và biết vì sao một nhóm nút đã biến mất khỏi `DocumentFragment` sau khi chèn.

Bài học thuộc chương **Cấu trúc DOM** của nền tảng JavaScript trong trình duyệt. Ta sẽ xây một danh sách bài học bằng các API tạo nút, kiểm tra dữ liệu trước khi thay giao diện và cập nhật đúng một nút văn bản khi trạng thái thay đổi. Không cần thư viện giao diện, API mạng hay hệ thống lưu trữ.

## 1. Node là nền chung, không có nghĩa mọi nút đều là Element

`Node` cung cấp phần chung để hỏi về loại nút, cha, con, tài liệu sở hữu và quan hệ trong cây. Các đối tượng cụ thể còn có API riêng. Một `Element` có `classList`; một `Text` có `data`; gọi `classList.add()` trên nút văn bản không thể trở thành thao tác hợp lệ chỉ vì nó cũng là `Node`.

Dùng bảng sau để đọc các đối tượng thường gặp trong một trang HTML:

| Đối tượng | `nodeType` | Vai trò khi lập trình giao diện | Một vài thao tác phù hợp |
| --- | ---: | --- | --- |
| `Document` | `9` | Đại diện tài liệu; là điểm tạo và tìm nút của tài liệu đó | `createElement()`, `createTextNode()`, `querySelector()` |
| `Element` | `1` | Phần tử có tên, thuộc tính và có thể có nút con | `setAttribute()`, `classList`, `children` |
| `Text` | `3` | Chứa dữ liệu văn bản trong cây | đọc hoặc gán `data`, `splitText()` |
| `Comment` | `8` | Chứa chú thích trong DOM, không phải chữ thông thường của giao diện | `data`, `remove()` |
| `DocumentFragment` | `11` | Gom một nhóm nút trước khi đưa các nút con đến đích | `append()`, `querySelector()`, `replaceChildren()` |

Ngoài năm loại này còn có những loại khác. Chẳng hạn `document.doctype` thường là một `DocumentType`, không phải một `Element`. Không dùng bảng như khẳng định rằng DOM chỉ có năm loại nút.

Khi cần phân nhánh theo loại, dùng hằng tên rõ ràng thay cho số khó đọc:

```js
const container = document.createElement("section");
const text = document.createTextNode("DOM cơ bản");
container.append(text);

console.assert(container.nodeType === Node.ELEMENT_NODE);
console.assert(text.nodeType === Node.TEXT_NODE);
console.assert(text.parentNode === container);
console.assert(container.firstChild === text);
```

`text` là con của `container`; nó không phải giá trị của một thuộc tính HTML. Nếu sửa `text.data`, cây vẫn giữ nguyên đối tượng `section` và đối tượng `Text` đó. Ngược lại, một API thay toàn bộ nội dung con có thể loại bỏ chính nút ta đang giữ tham chiếu.

Trong mã chạy qua nhiều iframe, `instanceof Element` còn phụ thuộc constructor của môi trường đang dùng. Bài này chủ yếu tạo nút trong cùng tài liệu. Khi chỉ cần phân loại một nút DOM đã nhận hợp lệ, `nodeType` tránh việc so constructor của iframe với constructor của trang cha. Đây không phải phép xác thực nguồn gốc dữ liệu hay quyền truy cập iframe.

## 2. Document không phải phần tử html

Ở trang HTML thông thường:

- `document` là `Document`.
- `document.documentElement` là phần tử gốc `html`.
- `document.body` là phần tử `body` khi nó đã được tạo.
- `document.createElement("p")` tạo một phần tử mới, nhưng chưa tự đặt nó vào `body`.

Một nút có thể thuộc tài liệu này nhưng chưa nối vào tài liệu đang hiển thị:

```js
const paragraph = document.createElement("p");
paragraph.textContent = "Chưa được chèn";

console.assert(document.nodeType === Node.DOCUMENT_NODE);
console.assert(document.documentElement.nodeType === Node.ELEMENT_NODE);
console.assert(document.ownerDocument === null);
console.assert(paragraph.ownerDocument === document);
console.assert(paragraph.parentNode === null);
console.assert(paragraph.isConnected === false);
```

Đọc riêng ba câu hỏi, không gộp thành một:

| Câu hỏi | Thuộc tính dùng để quan sát | Không được suy ra |
| --- | --- | --- |
| Nút này gắn với tài liệu nào? | `ownerDocument` | Có `ownerDocument` không chứng minh nút đang hiện trên trang |
| Cha trực tiếp của nút là ai? | `parentNode` | Có cha không chứng minh cây đang nối với tài liệu |
| Nút có nối tới một tài liệu không? | `isConnected` | `true` không chứng minh phần tử nhìn thấy hoặc có kích thước |

Một phần tử trong cây con tách rời có thể có `parentNode` khác `null` nhưng `isConnected` vẫn là `false`. Phần tử đang bị CSS ẩn có thể `isConnected === true`. Những kiểm tra về cấu trúc không thay cho kiểm tra bố cục hoặc khả năng tương tác.

Khi viết hàm dựng nút cho một vùng giao diện, lấy tài liệu từ chính vùng đó sẽ thể hiện phụ thuộc rõ hơn:

```js
function makeMessage(host, message) {
  const doc = host.ownerDocument;
  const paragraph = doc.createElement("p");
  paragraph.append(doc.createTextNode(message));
  return paragraph;
}

const detachedHost = document.createElement("section");
const message = makeMessage(detachedHost, "Sẵn sàng học DOM");
detachedHost.append(message);
console.assert(message.ownerDocument === detachedHost.ownerDocument);
console.assert(message.parentNode === detachedHost);
console.assert(message.isConnected === false);
```

Hàm không cần đoán một `document` toàn cục có trùng tài liệu của `host` hay không. Nó chỉ dựng và trả kết quả; bên gọi quyết định có chèn vào giao diện hay không.

## 3. Element giữ cấu trúc; Text giữ chữ; khoảng trắng cũng có thể là nút

Xét nội dung `Học `, phần tử `strong` chứa `DOM`, một comment và dấu chấm cuối câu. Ta dựng trực tiếp để không phụ thuộc việc xuống dòng trong HTML nguồn:

```js
const sentence = document.createElement("p");
const firstText = document.createTextNode("Học ");
const emphasis = document.createElement("strong");
emphasis.textContent = "DOM";
const note = document.createComment("nhãn nội bộ của ví dụ");
const lastText = document.createTextNode(".");

sentence.append(firstText, emphasis, note, lastText);

console.assert(sentence.childNodes.length === 4);
console.assert(sentence.children.length === 1);
console.assert(sentence.firstChild === firstText);
console.assert(sentence.firstElementChild === emphasis);
console.assert(sentence.textContent === "Học DOM.");
console.assert(note.nodeType === Node.COMMENT_NODE);
```

`childNodes` xét mọi nút con trực tiếp. `children` chỉ xét các phần tử con trực tiếp. Comment vẫn ở trong `childNodes`, dù không góp chữ vào `sentence.textContent`. Nút văn bản `DOM` nằm trong `strong`, nên không phải con trực tiếp thứ năm của `sentence`.

Sơ đồ của ví dụ:

```mermaid
flowchart TD
    P["Element p"] --> T1["Text: Học và dấu cách"]
    P --> S["Element strong"]
    S --> T2["Text: DOM"]
    P --> C["Comment: nhãn nội bộ"]
    P --> T3["Text: dấu chấm"]
```

Với HTML do parser đọc, dấu xuống dòng và thụt đầu dòng giữa các thẻ có thể tạo nút `Text`. Vì vậy đừng mặc định `panel.firstChild` là nút bấm chỉ vì nút bấm là phần tử đầu tiên nhìn thấy trong trình biên tập. Nếu ý định là phần tử đầu tiên, dùng `firstElementChild`; nếu cần một vai trò cụ thể, truy vấn bằng selector thể hiện vai trò đó rồi kiểm tra kết quả.

Thuộc tính như `id` và `class` không xuất hiện trong `element.childNodes`. Một thuộc tính có thể được biểu diễn bởi đối tượng `Attr`, nhưng nó không phải nút con thông thường của phần tử. Nếu muốn lấy `class`, dùng API thuộc tính hoặc `classList`, không duyệt cây con để tìm nó.

Đừng nhận diện `Text` bằng cách kiểm tra `nodeName` rồi hy vọng mọi loại dữ liệu đều giống HTML. Với mục đích dạy và chẩn đoán, `nodeType` cho biết loại nút; với logic ứng dụng, chọn trực tiếp thao tác phù hợp sẽ dễ đọc hơn việc xây một bộ phân loại tổng quát không cần thiết.

## 4. Text và Comment cùng chứa dữ liệu, nhưng khác vai trò

`Text` và `Comment` có dữ liệu ký tự qua `data`. Một `Text` thường góp vào nội dung văn bản của giao diện; một `Comment` thường là ghi chú hoặc mốc kỹ thuật của công cụ. Không đặt mật khẩu, token hay thông tin riêng tư vào comment với suy nghĩ “người dùng không thấy”: DOM và HTML nguồn vẫn có thể được kiểm tra.

Cập nhật đúng một `Text` bảo toàn các phần tử khác trong cùng vùng:

```js
const badge = document.createElement("span");
const statusText = document.createTextNode("Chưa học");
badge.append(statusText);

const row = document.createElement("li");
const titleText = document.createTextNode("Bài DOM ");
row.append(titleText, badge);

statusText.data = "Đã học";
console.assert(row.lastChild === badge);
console.assert(badge.firstChild === statusText);
console.assert(row.textContent === "Bài DOM Đã học");
```

So sánh với thao tác có ý định khác:

```js
const panel = document.createElement("section");
const button = document.createElement("button");
button.type = "button";
button.textContent = "Mở bài";
panel.append(button);

panel.textContent = "Không còn bài nào";

console.assert(panel.querySelector("button") === null);
console.assert(button.parentNode === null);
console.assert(panel.firstChild.nodeType === Node.TEXT_NODE);
```

Gán `textContent` lên `Element` không phải “sửa mọi chữ bên trong mà giữ nguyên các thẻ”. Nó thay nội dung con bằng nội dung văn bản mới; trường hợp chuỗi rỗng sẽ để phần tử không có nút con. Biến `button` vẫn có thể giữ đối tượng cũ, nhưng đối tượng đó không còn là nút bấm của giao diện trong `panel`.

Đặt hai thao tác cạnh nhau để chọn theo mục đích:

| Muốn làm gì? | Thao tác gợi ý |
| --- | --- |
| Chỉ đổi nhãn trạng thái và giữ nguyên phần tử bao | Giữ tham chiếu `Text`, sửa `data` |
| Thay toàn bộ nội dung một vùng chỉ dành cho thông báo | Gán `textContent` cho chính vùng thông báo |
| Giữ cấu trúc có nhiều phần tử con và cập nhật một phần | Truy vấn hoặc giữ tham chiếu phần cần đổi |
| Đọc chữ của riêng comment trong công cụ chẩn đoán | Đọc `comment.data`, không coi nó là nhãn giao diện |

Nhiều nút `Text` cạnh nhau không tự trở thành một nút chỉ vì nhìn như một chuỗi liên tục. Một đoạn mã có thể `append()` hai nút văn bản riêng; trình biên tập rich text cũng có thể tách một nút. Nếu thật sự cần hợp nhất các nút văn bản liền kề, `normalize()` là thao tác có chủ đích; sau nó, một số tham chiếu nút cũ có thể không còn nằm trong cây. Đừng gọi nó chỉ để làm cho phép truy cập `childNodes[0]` tình cờ đúng.

## 5. DocumentFragment là nhóm để chuyển con, không phải phần tử bao

Ta cần dựng nhiều hàng của danh sách trước khi thay danh sách đang hiển thị. Một `DocumentFragment` giúp giữ chúng trong một cây con riêng. Fragment không tạo thêm thẻ bao quanh nhóm hàng.

```js
const fragment = document.createDocumentFragment();
const firstRow = document.createElement("li");
firstRow.textContent = "DOM";
const secondRow = document.createElement("li");
secondRow.textContent = "Sự kiện";
fragment.append(firstRow, secondRow);

console.assert(fragment.childNodes.length === 2);
console.assert(firstRow.parentNode === fragment);
console.assert(firstRow.isConnected === false);

const list = document.createElement("ul");
list.append(fragment);

console.assert(list.children.length === 2);
console.assert(list.firstElementChild === firstRow);
console.assert(firstRow.parentNode === list);
console.assert(fragment.childNodes.length === 0);
console.assert(fragment.parentNode === null);
```

Khi chèn fragment, các nút con được chuyển sang đích. Biến `fragment` vẫn giữ cùng đối tượng `DocumentFragment`, nhưng nhóm con vừa chèn không còn bên trong nó. Nếu cần cập nhật một hàng về sau, giữ tham chiếu hàng hoặc tìm lại ở đích; đừng tiếp tục `fragment.querySelector()` và kết luận hàng bị mất.

Các nút ở ví dụ vẫn `isConnected === false` sau lần chèn vì `list` cũng là phần tử tách rời. Nếu sau đó chèn `list` vào tài liệu hiện hành, các con của nó sẽ nối theo. Đây là lý do nên phân biệt “đã chuyển đến danh sách” với “đã gắn vào trang”.

Lý do dùng fragment trong bài là **tách dựng kết quả khỏi thay giao diện**. Không có bảo đảm chung rằng mọi ứng dụng dùng fragment đều nhanh hơn cách append từng phần tử. Hiệu năng cần được đo với công việc thật; fragment trước hết làm ý định và quyền sở hữu nhóm nút rõ ràng.

Một `<template>` là `Element`, còn `template.content` là `DocumentFragment` chứa mẫu. Muốn dùng mẫu nhiều lần, cần bản sao nội dung, không chuyển hết con của mẫu gốc mỗi lần:

```js
const template = document.createElement("template");
const label = document.createElement("p");
label.textContent = "Mẫu bài học";
template.content.append(label);

const copy = template.content.cloneNode(true);
const target = document.createElement("section");
target.append(copy);

console.assert(template.content.children.length === 1);
console.assert(copy.childNodes.length === 0);
console.assert(target.firstElementChild.textContent === "Mẫu bài học");
```

`template.content` không phải chính `template`, và phần tử mẫu không phải cha DOM trực tiếp của các nút trong `content`. Đây là một điểm cần kiểm tra khi selector trên `template` không trả nội dung đang mong đợi. Quy tắc này được mô tả tại [HTML Standard: The template element](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element).

## 6. Sản phẩm mẫu: bảng bài học giữ đúng từng loại nút

### Yêu cầu và dữ liệu

Tạo một tệp `index.html` thử nghiệm riêng bằng nội dung sau, rồi mở qua máy chủ HTTP tĩnh của môi trường học tập. Ví dụ chỉ xử lý dữ liệu trong bộ nhớ:

- Nhập một mảng JSON tối đa 20 bài; mỗi bài có `id`, `title` và `done`.
- Tạo các hàng bằng `Element`, nhãn bằng `Text`, thêm một `Comment` làm mốc quan sát.
- Dựng toàn bộ danh sách trong `DocumentFragment`, rồi thay kết quả hiện tại sau khi dữ liệu hợp lệ.
- Nút “Đổi trạng thái bài đầu” sửa đúng nút `Text` đã giữ, không dựng lại cả danh sách.
- Dữ liệu sai phải có thông báo, nhưng không xóa danh sách hợp lệ đang có.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thực hành các loại nút DOM</title>
  <style>
    body { max-width: 58rem; margin: 2rem auto; padding: 0 1rem; font: 1rem/1.5 system-ui; }
    textarea { box-sizing: border-box; width: 100%; min-height: 11rem; }
    button { margin: 0.4rem 0.4rem 0.4rem 0; }
    li { margin-block: 0.5rem; }
    .state { margin-inline-start: 0.75rem; font-weight: 600; }
    pre { padding: 1rem; background: #f2f4f7; white-space: pre-wrap; }
  </style>
</head>
<body>
  <h1>Danh sách bài học</h1>
  <label for="source">Dữ liệu JSON của danh sách</label>
  <textarea id="source" spellcheck="false">[
  {"id":"dom","title":"Cấu trúc DOM","done":false},
  {"id":"events","title":"Sự kiện","done":true},
  {"id":"forms","title":"Biểu mẫu","done":false}
]</textarea>
  <div>
    <button id="render" type="button">Dựng danh sách</button>
    <button id="toggle" type="button" disabled>Đổi trạng thái bài đầu</button>
  </div>
  <p id="message" role="status"></p>
  <ul id="courses"></ul>
  <h2>Quan sát cây</h2>
  <pre id="inspection"></pre>

  <script type="module">
    function readRows(value) {
      if (!Array.isArray(value) || value.length > 20) {
        throw new Error("Cần một mảng có tối đa 20 bài.");
      }
      const seen = new Set();
      return value.map((row, index) => {
        if (row === null || typeof row !== "object" || Array.isArray(row)) {
          throw new Error(`Bài ${index + 1} phải là object.`);
        }
        if (typeof row.id !== "string" || !/^[a-z][a-z0-9-]{0,19}$/.test(row.id)) {
          throw new Error(`ID bài ${index + 1} không hợp lệ.`);
        }
        if (seen.has(row.id)) {
          throw new Error(`ID bị lặp: ${row.id}.`);
        }
        if (typeof row.title !== "string" || row.title.trim() === "" || row.title.length > 80) {
          throw new Error(`Tên bài ${index + 1} phải có nội dung, tối đa 80 đơn vị UTF-16.`);
        }
        if (typeof row.done !== "boolean") {
          throw new Error(`done của bài ${index + 1} phải là boolean.`);
        }
        seen.add(row.id);
        return { id: row.id, title: row.title.trim(), done: row.done };
      });
    }

    function buildRows(doc, rows) {
      const fragment = doc.createDocumentFragment();
      const refs = [];
      for (const row of rows) {
        const item = doc.createElement("li");
        item.dataset.courseId = row.id;
        const titleText = doc.createTextNode(row.title);
        const stateElement = doc.createElement("span");
        stateElement.className = "state";
        const stateText = doc.createTextNode(row.done ? "Đã học" : "Chưa học");
        stateElement.append(stateText);
        const marker = doc.createComment(`course:${row.id}`);
        item.append(titleText, stateElement, marker);
        fragment.append(item);
        refs.push({ item, titleText, stateText, marker, done: row.done });
      }
      return { fragment, refs };
    }

    const source = document.querySelector("#source");
    const renderButton = document.querySelector("#render");
    const toggleButton = document.querySelector("#toggle");
    const list = document.querySelector("#courses");
    const message = document.querySelector("#message");
    const inspection = document.querySelector("#inspection");

    if (!source || !renderButton || !toggleButton || !list || !message || !inspection) {
      throw new Error("Thiếu phần tử bắt buộc của phòng thực hành.");
    }

    let currentRefs = [];
    let lastBuild = null;

    function showInspection() {
      const first = currentRefs[0];
      inspection.textContent = JSON.stringify({
        documentType: document.nodeType,
        listType: list.nodeType,
        firstTitleType: first?.titleText.nodeType ?? null,
        firstMarkerType: first?.marker.nodeType ?? null,
        firstItemDirectNodeCount: first?.item.childNodes.length ?? 0,
        firstItemDirectElementCount: first?.item.children.length ?? 0,
        firstItemConnected: first?.item.isConnected ?? null,
        listElementCount: list.children.length,
        lastBuild
      }, null, 2);
    }

    function render() {
      try {
        const rows = readRows(JSON.parse(source.value));
        const doc = list.ownerDocument;
        const built = buildRows(doc, rows);
        const before = built.fragment.childNodes.length;
        const connectedBefore = built.refs[0]?.item.isConnected ?? null;

        list.replaceChildren(built.fragment);
        currentRefs = built.refs;
        lastBuild = {
          fragmentType: built.fragment.nodeType,
          fragmentChildrenBefore: before,
          fragmentChildrenAfter: built.fragment.childNodes.length,
          firstItemConnectedBefore: connectedBefore
        };
        toggleButton.disabled = currentRefs.length === 0;
        message.textContent = `Đã dựng ${currentRefs.length} bài.`;
        showInspection();
      } catch (error) {
        message.textContent = error instanceof Error ? error.message : "Không dựng được danh sách.";
      }
    }

    renderButton.addEventListener("click", render);
    toggleButton.addEventListener("click", () => {
      const first = currentRefs[0];
      if (!first) return;
      first.done = !first.done;
      first.stateText.data = first.done ? "Đã học" : "Chưa học";
      message.textContent = `Đã đổi trạng thái: ${first.titleText.data}.`;
      showInspection();
    });

    render();
  </script>
</body>
</html>
```

### Đọc kết quả thay vì chỉ nhìn danh sách

Sau lần dựng đầu tiên, bảng quan sát phải cho biết:

| Trường | Kết quả dự kiến | Lý do trong ví dụ |
| --- | --- | --- |
| `documentType` | `9` | Đối tượng tài liệu |
| `listType` | `1` | `ul` là phần tử |
| `firstTitleType` | `3` | Tên bài được tạo bằng `createTextNode()` |
| `firstMarkerType` | `8` | Mốc được tạo bằng `createComment()` |
| `firstItemDirectNodeCount` | `3` | Một Text, một span, một Comment |
| `firstItemDirectElementCount` | `1` | Chỉ span là phần tử con trực tiếp |
| `fragmentType` | `11` | Fragment dùng để gom hàng |
| `fragmentChildrenBefore` và `fragmentChildrenAfter` | `3` và `0` | Ba hàng được chuyển sang `ul` |
| `firstItemConnectedBefore` và `firstItemConnected` | `false` và `true` | Từ cây tách rời đến danh sách trong tài liệu |

Nhấn nút đổi trạng thái hai lần. Tên bài và số phần tử con không thay đổi; nhãn trạng thái trở về ban đầu. Nút `Text` chứa trạng thái vẫn là đối tượng đã tạo cho hàng đầu tiên. Trong Elements, mở một `li` để quan sát comment cuối hàng; comment không được liệt kê như một nhãn nhìn thấy trên trang.

### Vì sao chọn cấu trúc này?

1. **Document được lấy từ đích.** `buildRows()` nhận `doc` tường minh, không tự chọn tài liệu toàn cục trong thân hàm. Hàm dựng nút và thao tác thay giao diện được tách ra.
2. **Dữ liệu được kiểm tra hết trước khi thay danh sách.** Nếu bài thứ ba sai, danh sách cũ vẫn giữ nguyên. Fragment là cây tạm để dựng kết quả, không phải một cơ chế rollback cho mọi loại lỗi có thể xảy ra trong mọi ứng dụng.
3. **Văn bản là văn bản.** `titleText` và `stateText` không được ghép vào chuỗi HTML. Một tên có dấu `<` được hiển thị theo dữ liệu văn bản; mục đích của panel là hiển thị tên chứ không diễn giải markup.
4. **Giữ tham chiếu đúng thứ cần cập nhật.** `currentRefs` giữ nút của kết quả hiện hành, không truy vấn lại fragment đã rỗng. Mỗi lần dựng mới thay luôn tập tham chiếu cũ.
5. **Comment không làm dữ liệu nghiệp vụ.** Mốc `course:id` chỉ giúp quan sát. Mã đổi trạng thái dùng đối tượng đang giữ, không đọc ngược comment hoặc phân tích lại dòng chữ để suy `done`.

### Kiểm tra nhánh biên và lỗi

- Đổi dữ liệu thành `[]`, rồi dựng. Danh sách rỗng là kết quả hợp lệ, nút đổi trạng thái bị vô hiệu hóa, các trường cho bài đầu hiển thị `null` hoặc `0` như mã quy định.
- Dựng lại dữ liệu hợp lệ, sau đó thử hai bài cùng `id`. Phải thấy thông báo ID bị lặp và danh sách hợp lệ trước đó vẫn còn.
- Thay `done: false` bằng chuỗi `"false"`. Chuỗi không được tự coi như boolean; phải báo sai kiểu.
- Thử tên chỉ chứa khoảng trắng hoặc JSON thiếu dấu phẩy. Không cần sửa DOM để “làm cho dữ liệu chạy được”; sửa dữ liệu rồi nhấn dựng lại.
- Bấm dựng nhiều lần với cùng dữ liệu. Số hàng không tăng dồn vì `replaceChildren()` thay kết quả, không append thêm kết quả mới sau kết quả cũ.

Giới hạn 20 bài và 80 đơn vị UTF-16 là quy tắc thử nghiệm của ứng dụng, không phải giới hạn của DOM. Comment có chứa ID công khai của dữ liệu thử, không chứa bí mật. Không dùng ví dụ làm công cụ đo tốc độ dựng hàng nghìn nút hay làm trình chỉnh sửa rich text.

## 7. Chẩn đoán theo loại nút và phạm vi thay đổi

Khi DOM không cho kết quả mong đợi, ghi loại nút và quan hệ trước khi sửa:

```js
function inspectNode(node) {
  if (node === null) return { found: false };
  return {
    found: true,
    type: node.nodeType,
    name: node.nodeName,
    parentType: node.parentNode?.nodeType ?? null,
    connected: node.isConnected,
    ownerIsCurrentDocument: node.ownerDocument === document,
    directNodeCount: node.childNodes.length
  };
}

console.table(inspectNode(document));
console.table(inspectNode(document.querySelector("#courses")));
```

Đây là hàm quan sát trong tài liệu hiện hành, không phải hàm nhận mọi đối tượng JavaScript bất kỳ. Với `Document`, trường `ownerIsCurrentDocument` là `false` vì `ownerDocument` của tài liệu là `null`; không được gọi đó là lỗi sở hữu.

Ba hướng kiểm tra phổ biến:

- **`firstChild` không có `classList`:** xem `nodeType`, kiểm tra xem có phải Text do khoảng trắng hay không. Nếu ý định là phần tử, đổi cách chọn phần tử, không xóa hàng loạt whitespace của cả tài liệu.
- **`fragment.querySelector()` trả `null` sau khi chèn:** kiểm tra các con đã chuyển sang đích chưa. Tìm tại đích hoặc dùng tham chiếu đã giữ.
- **Handler vẫn chạy nhưng giao diện không đổi:** đối tượng mà handler giữ có thể đã bị lần `textContent` hoặc `replaceChildren()` khác tháo khỏi cây. So sánh `isConnected`, `parentNode` và phần tử hiện tại của danh sách.

Việc một nút bị tháo không tự xóa biến JavaScript đang giữ nó. Ngược lại, việc giữ được biến không có nghĩa đó vẫn là nút đang đại diện cho sản phẩm trên màn hình.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Gọi `classList.add()` trên `firstChild` khi HTML có xuống dòng trước nút bấm. | Nút đầu có thể là Text; API của Element không có trên mọi Node nên thao tác thất bại. | Nếu cần phần tử đầu, chọn `firstElementChild`; nếu cần nút theo vai trò, dùng selector và kiểm tra kết quả trước khi đổi lớp. |
| Thấy `ownerDocument === document` rồi báo nút đang hiện trên trang. | Nút mới tạo đã có tài liệu sở hữu nhưng chưa có cha; suy luận sai trạng thái giao diện. | Kiểm tra riêng `isConnected` và cha dự kiến. Nếu yêu cầu nhìn thấy, kiểm tra thêm CSS/bố cục chứ không lấy connectivity làm bằng chứng. |
| Gán `row.textContent` chỉ để đổi một nhãn trong hàng có nút bấm. | Thao tác thay toàn bộ nội dung con; nút bấm cũ bị tháo dù biến và listener của nó có thể vẫn tồn tại. | Giữ Text của nhãn và sửa `data`, hoặc cập nhật đúng vùng chỉ dành cho chữ. Khẳng định nút bấm vẫn là con của hàng sau đổi nhãn. |
| Tìm lại hàng trong `fragment` sau khi chèn rồi kết luận danh sách bị mất. | Con đã chuyển sang đích; fragment không tự giữ bản sao hoặc trở thành thẻ bao. | Tìm tại đích hoặc dùng refs của lần dựng hiện hành; đối chiếu fragment còn 0 con và hàng có cha là danh sách. |
| Chèn trực tiếp `template.content` mỗi lần muốn thêm một bản mẫu. | Lần đầu chuyển các con ra khỏi fragment gốc; lần sau không còn nội dung để chèn. | Tạo `template.content.cloneNode(true)` cho mỗi lần dùng. Sau hai lần chèn, kiểm tra mẫu gốc còn nội dung và mỗi đích có bản sao riêng. |
| Dùng comment để giữ dữ liệu riêng tư vì nó không xuất hiện như chữ. | Comment vẫn là nút trong DOM, có thể đọc qua công cụ hoặc API; không hiển thị không phải là kiểm soát truy cập. | Chỉ ghi mốc kỹ thuật không nhạy cảm; trong ví dụ giữ ID thử nghiệm công khai. Không đưa bí mật vào HTML hoặc comment. |
| Giữ refs của lần dựng cũ rồi đổi trạng thái sau khi thay danh sách. | Tham chiếu cũ vẫn hợp lệ về mặt JavaScript nhưng trỏ vào cây đã tháo; giao diện hiện hành không thay đổi. | Thay tập refs cùng lúc thay kết quả. Kiểm tra `refs[0].item.parentNode === list` và đổi đúng Text trong hàng đang gắn. |

## Bài thực hành

Mỗi bài dùng một cây thử nghiệm riêng. Các tên và quy tắc dưới đây là dữ liệu học tập, không cần mạng hay tài khoản bên ngoài.

1. **Kiểm kê đủ loại nút.** Trong tài liệu hiện hành, tạo `section` tách rời chứa lần lượt Text `"A"`, Comment `"mốc"` và `strong` chứa Text `"B"`. Viết hàm trả về `directNodeTypes`, `directElementCount`, `combinedText`, `ownedByDocument` và `connected`. Nộp object kết quả chính xác và giải thích vì sao Text trong strong không nằm trong danh sách loại con trực tiếp.
2. **Cập nhật đúng nhãn.** Dựng hàng `li` có Text `"DOM "`, `span` chứa Text `"Chưa học"` và một nút `button` mang nhãn `"Mở"`. Viết hàm chuyển trạng thái sang `"Đã học"` mà giữ cùng đối tượng span và button. Nộp ba khẳng định: Text trạng thái giữ danh tính, button vẫn có cha là hàng và `row.textContent` bằng `"DOM Đã họcMở"`.
3. **Chuyển nhóm và kiểm tra biên rỗng.** Có `ul` tách rời và hai tên `["DOM", "Sự kiện"]`. Viết hàm dựng một li cho mỗi tên trong fragment rồi thay danh sách bằng fragment đó. Hàm trả về số con fragment trước/sau, số li ở đích và connectivity của hàng đầu. Nộp kết quả cho hai tên; sau đó gọi lại với `[]` và trả `null` cho connectivity khi không có hàng. Không biến fragment thành một phần tử bao.
4. **Dùng mẫu hai lần, không tiêu hao mẫu gốc.** Tạo template có một `p` chứa Text `"Bài mẫu"` và một Comment `"mốc mẫu"`, rồi hai section tách rời A và B. Chèn bản sao nội dung vào mỗi section. Sau đó đổi Text trong p của A thành `"Bài A"`. Nộp số con trực tiếp của template.content, A và B; văn bản ở ba p; và phép so sánh danh tính chứng minh p của A không phải p của B.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Object phải có `directNodeTypes: [3, 8, 1]`, `directElementCount: 1`, `combinedText: "AB"`, `ownedByDocument: true`, `connected: false`. Có thể dùng `Array.from(section.childNodes, node => node.nodeType)`, `section.children.length`, `section.textContent`, `section.ownerDocument === document` và `section.isConnected`. Ba nút trực tiếp là Text, Comment, strong; Text chứa B có cha là strong nên chỉ góp vào chữ tổng hợp, không góp phần tử thứ tư vào mảng trực tiếp. Comment không góp vào textContent của section.
2. Giữ `const statusText = document.createTextNode("Chưa học")`, chèn nó vào span rồi lưu lại `const originalStatusText = statusText`. Hàm cập nhật chỉ cần `statusText.data = "Đã học"`. Ba điều kiện là `span.firstChild === originalStatusText`, `button.parentNode === row` và `row.textContent === "DOM Đã họcMở"`. Không có khoảng cách tự sinh giữa span và button: kết quả phụ thuộc chính các Text đã dựng. Gán textContent cho cả row không đạt vì nó tháo span và button.
3. Với hai tên, tạo fragment bằng `list.ownerDocument.createDocumentFragment()`, tạo li có textContent tương ứng rồi append vào fragment. Lưu `before = fragment.childNodes.length`, giữ `first = fragment.firstChild`, gọi `list.replaceChildren(fragment)`, sau đó đọc `after`, `list.children.length` và `first?.isConnected ?? null`. Kết quả là `{ before: 2, after: 0, rows: 2, firstConnected: false }`; ul chưa vào tài liệu nên hàng chưa connected. Lượt `[]` cho `{ before: 0, after: 0, rows: 0, firstConnected: null }` và tháo hai hàng cũ. Đó là hành vi thay kết quả chứ không cộng dồn.
4. Dùng `A.append(template.content.cloneNode(true))` và tương tự cho B. Lấy `const aText = A.querySelector("p").firstChild` rồi gán `aText.data = "Bài A"`. Template.content, A và B đều có 2 con trực tiếp: p và Comment; các fragment bản sao đã chuyển con vào section. Văn bản ở p mẫu/A/B lần lượt là `"Bài mẫu"`, `"Bài A"`, `"Bài mẫu"`; `A.querySelector("p") !== B.querySelector("p")` là true. Sao chép sâu tạo nút riêng, còn sửa Text chỉ tác động bản A.

</details>

## Câu hỏi tự kiểm tra

Hãy dự đoán theo cây và đối tượng trước khi mở phần đối chiếu.

1. Một Comment có thuộc tính `data` như Text. Vì sao nó vẫn không đóng góp chữ khi đọc `textContent` của phần tử bao? Có thể dùng comment để che dữ liệu riêng tư không?
2. Sau khi chèn fragment vào một danh sách, `fragment.parentNode` vẫn là `null`. Điều đó có chứng minh các hàng chưa được chèn không? Cần đọc những đối tượng nào để kiểm chứng đúng?
3. Trong hàng có tên và nút bấm, thao tác sửa `titleText.data` khác gán `row.textContent` về cấu trúc như thế nào? Vì sao giữ biến button không ngăn nó bị tháo?
4. Trong sản phẩm mẫu, đổi mảng ba bài thành mảng một bài rồi dựng lại. Có bao nhiêu hàng, và nút đổi trạng thái dùng refs của lần dựng cũ hay mới?
5. Vì sao `document.ownerDocument` bằng `null` nhưng một p tách rời do document tạo vẫn có `ownerDocument === document`? Có thể dùng hai giá trị này để kết luận p đang nhìn thấy không?
6. Hai Text liền kề hiển thị như một chuỗi. Chúng có tự trở thành cùng một đối tượng không? Nếu gọi `normalize()`, tại sao cần kiểm tra lại refs thay vì tiếp tục giả định mọi nút cũ còn trong cây?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cả hai là loại nút có dữ liệu ký tự, nhưng thuật toán lấy textContent của Element tổng hợp Text hậu duệ, không lấy dữ liệu Comment. Comment vẫn có thể được đọc qua DOM hoặc công cụ chẩn đoán; không được dùng nó làm nơi che bí mật.
2. Không. Chèn fragment chuyển các nút con vào đích, không chèn chính fragment. Hãy đọc `list.children`, `row.parentNode` và số con còn lại của fragment; nếu cần biết hàng có nối tới tài liệu hay không thì đọc thêm `row.isConnected`. Fragment không có cha không phủ định việc con đã chuyển thành công.
3. Sửa data của Text giữ các nút khác trong hàng. Gán textContent của row thay nội dung con nên button có thể còn tồn tại qua biến nhưng không còn là con của row. Sự tồn tại của đối tượng trong JavaScript khác với vị trí của nó trong cây.
4. Có 1 hàng. `currentRefs = built.refs` thay tập tham chiếu bằng kết quả hiện hành, nên nút đổi Text trạng thái của hàng mới chứ không tìm lại trong fragment đã rỗng hoặc sửa hàng cũ đã tháo.
5. Document là tài liệu nên getter ownerDocument trả null cho chính nó; p có tài liệu sở hữu là document dù chưa được chèn. Hai giá trị không chứng minh hiển thị; cần phân biệt connectivity, CSS và bố cục theo yêu cầu của tính năng.
6. Không. Hai Text là hai nút cho tới khi có thao tác thay đổi chúng. `normalize()` loại Text rỗng và hợp nhất các Text liền kề trong phạm vi của nó, nên một số đối tượng Text đang giữ có thể bị tháo. Đọc lại cấu trúc hoặc quản lý lại refs sau thao tác có chủ đích ấy.

</details>

## Checklist nghiệm thu

- [ ] Dùng đúng hằng nodeType khi cần phân loại; không gọi API Element trên Text hoặc Comment.
- [ ] Tách tài liệu sở hữu, cha trực tiếp và connectivity thành ba phép kiểm tra khác nhau.
- [ ] Kiểm tra childNodes và children trên cây có cả Text lẫn Comment, không chỉ trên cây toàn phần tử.
- [ ] Đổi nhãn qua đúng Text và khẳng định các phần tử cần giữ không bị tháo.
- [ ] Sau khi chèn fragment, đích nhận đủ hàng và fragment không còn các con vừa chuyển.
- [ ] Dùng bản sao sâu của template.content khi cần nhiều lần chèn, giữ nguyên mẫu gốc.
- [ ] Dữ liệu sai không thay danh sách hợp lệ đang hiển thị; thông báo lỗi vẫn được cập nhật.
- [ ] Mảng rỗng tạo kết quả rỗng hợp lệ và vô hiệu hóa thao tác không còn đối tượng đích.
- [ ] Dựng lại danh sách thay luôn refs để lần cập nhật tiếp theo nhắm vào nút hiện hành.
- [ ] Comment chỉ chứa mốc thử nghiệm công khai, không chứa dữ liệu riêng tư hoặc bí mật.

## Ghi nhớ

Phân loại nút trước khi chọn thao tác. `Document` là tài liệu, `Element` tạo cấu trúc, `Text` giữ chữ, `Comment` là nút chú thích, còn `DocumentFragment` giúp gom và chuyển các nút con. Cây DOM, tài liệu sở hữu và trạng thái nối là những khía cạnh riêng; đọc đúng chúng sẽ giúp cập nhật giao diện mà không phá các phần cần giữ.

## Tài liệu tham khảo

- [WHATWG DOM Standard](https://dom.spec.whatwg.org/) — tra hợp đồng Node, các interface Document, Element, CharacterData, Text, Comment và DocumentFragment, cùng các thuật toán chèn hoặc thay nút.
- [MDN: Node.nodeType](https://developer.mozilla.org/en-US/docs/Web/API/Node/nodeType) — tra các hằng nhận diện loại nút và ví dụ phân biệt Text với Element.
- [MDN: Node.ownerDocument](https://developer.mozilla.org/en-US/docs/Web/API/Node/ownerDocument) — tra tài liệu sở hữu và trường hợp Document trả về `null`.
- [MDN: DocumentFragment](https://developer.mozilla.org/en-US/docs/Web/API/DocumentFragment) — tra API của fragment, hành vi chuyển con và lưu ý không mặc định hóa lợi ích hiệu năng.
- [WHATWG HTML Standard: The template element](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element) — tra quan hệ giữa template và fragment được trả qua thuộc tính `content`.
