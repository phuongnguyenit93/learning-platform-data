# Duyệt node văn bản với childNodes và các thuộc tính node

> **Trọng tâm:** Duyệt đúng loại node dưới một gốc đã xác định, rồi phân biệt sửa chuỗi với thay đổi cấu trúc cây. Nguyên tắc cốt lõi là kiểm tra lại quyền sở hữu và thời điểm đọc: một tham chiếu còn dùng được không bảo đảm nó vẫn đại diện cho văn bản trong vùng đang sửa.

## Mục tiêu học tập

- Phân loại con trực tiếp của một fixture thành Element, Text và Comment bằng thuộc tính node.
- Viết phép duyệt Text theo thứ tự cây và phân biệt nó với phép ghép Text con trực tiếp.
- Chọn giữa sửa `Text.data` và thay `Element.textContent` theo cấu trúc cần giữ.
- Dự đoán thay đổi tham chiếu và số node sau `splitText()`, `normalize()` hoặc tháo cây con.
- Kiểm chứng giới hạn UTF-16, tham chiếu cũ và trường hợp không còn Text mà không làm mất nội dung ngoài phạm vi.


Một đoạn văn nhìn như một câu liền có thể được tạo bởi nhiều Text node, ngăn cách bằng phần tử nhấn mạnh hoặc comment. Khi cần sửa một nhãn mà vẫn giữ liên kết, listener và cấu trúc bên trong, cách đếm thẻ hoặc lấy `children[0]` không trả lời đúng câu hỏi. Ta phải xác định cây đang xét, loại node cần xử lý và thời điểm lấy danh sách.

Bài này tập trung vào **truy vấn và duyệt văn bản trong DOM của tài liệu trình duyệt**. Mục tiêu không phải xây trình biên tập rich text hay mô phỏng chữ được vẽ. Các ví dụ làm việc trên dữ liệu học tập trong trang, không đọc hoặc gửi dữ liệu ra dịch vụ khác. Việc viết ở cấp Text node cũng là nền tảng để hiểu vì sao thay `textContent` của cả một vùng có thể làm mất những phần tử mà ứng dụng vẫn cần.

## 1. Một cây nhỏ có nhiều loại con trực tiếp

Xét fixture trên đúng một dòng, không thêm khoảng trắng bên trong đoạn văn:

```html
<p id="intro">Học <strong>DOM</strong><!-- mốc --> trong trình duyệt.</p>
```

Lấy phần tử rồi chụp các giá trị primitive để quan sát rõ ràng:

```js
const intro = document.getElementById("intro");
if (!intro) throw new Error("Thiếu #intro");

const rows = Array.from(intro.childNodes, (node, index) => ({
  index,
  type: node.nodeType,
  name: node.nodeName,
  value: node.nodeValue
}));
console.table(rows);
```

Kết quả cần giải thích:

| Chỉ số trong `childNodes` | Loại | `nodeName` | `nodeValue` |
| --- | --- | --- | --- |
| 0 | Text | `#text` | `"Học "` |
| 1 | Element | `STRONG` trong tài liệu HTML này | `null` |
| 2 | Comment | `#comment` | `" mốc "` |
| 3 | Text | `#text` | `" trong trình duyệt."` |

`intro.children.length` bằng 1 vì chỉ đếm phần tử con trực tiếp. `intro.childNodes.length` bằng 4 vì đếm cả Text và Comment. Text `"DOM"` nằm dưới `strong`, nên không thuộc bốn con trực tiếp của `intro`; phải đi xuống một cấp nữa mới đến nó.

Có ba Text node trong toàn cây con của đoạn văn. Ghép dữ liệu ba node theo thứ tự cây cho câu `"Học DOM trong trình duyệt."`. Comment không đóng góp chữ vào kết quả này, nhưng vẫn là một node trong cấu trúc và có dữ liệu riêng. Đây là khác biệt giữa **đếm node**, **lọc Text** và **ghép văn bản**.

Nếu đổi cách định dạng nguồn thành nhiều dòng, parser có thể tạo các Text node chứa dấu xuống dòng và dấu cách. Vì thế, số node ở bảng chỉ áp dụng cho fixture được nêu; nó không phải một định luật rằng mọi đoạn `p` có đúng bốn con. Quy tắc dựng cây HTML được mô tả trong [HTML Standard: Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html).

## 2. Chọn thuộc tính theo loại và nhiệm vụ

`Node` là interface nền. Không phải Node nào cũng có `classList`, `style` hoặc `value`. Khi duyệt `childNodes`, kiểm tra loại trước khi gọi API chỉ dành cho một nhóm cụ thể.

```js
for (const node of intro.childNodes) {
  if (node.nodeType === Node.TEXT_NODE) {
    console.log(JSON.stringify(node.data));
  } else if (node.nodeType === Node.ELEMENT_NODE) {
    console.log("Phần tử:", node.localName);
  } else if (node.nodeType === Node.COMMENT_NODE) {
    console.log("Comment:", node.data);
  }
}
```

Dùng `JSON.stringify()` ở ví dụ quan sát để thấy ranh giới chuỗi, dấu xuống dòng và khoảng trắng cuối. Đây không phải cách mã hóa để hiển thị rich text; nó chỉ giúp người kiểm thử biết chuỗi thật là gì.

| Thuộc tính | Câu hỏi nên dùng | Điều không nên suy |
| --- | --- | --- |
| `nodeType` | Node thuộc nhóm nào? | Một mã loại không cho biết node còn nối với tài liệu hay không. |
| `nodeName` | Tên chẩn đoán của node là gì? | Không xem tên in hoa/thường là một bộ chọn dùng được cho mọi tài liệu. |
| `nodeValue` | Giá trị trực tiếp của loại node này là gì? | Với Element, `null` không có nghĩa phần tử không chứa chữ ở hậu duệ. |
| `textContent` | Văn bản cây con hoặc dữ liệu của node này là gì? | Không phải kết quả bố cục hay văn bản mà người dùng nhìn thấy. |
| `parentNode` | Cha trực tiếp hiện nay là node nào? | Không chứng minh cha cũng là Element. |
| `previousSibling`, `nextSibling` | Node đứng liền trước/sau là gì? | Có thể là Text, Comment hoặc `null`. |
| `isConnected` | Node có nối với một Document hay không? | Không xác nhận node nằm trong đúng vùng mà tính năng sở hữu. |

`firstChild` có thể là Text chỉ chứa xuống dòng. Muốn phần tử đầu tiên, dùng `firstElementChild`; muốn mọi node để phân tích văn bản, `firstChild` và `nextSibling` mới giữ nguyên thông tin cần thấy. Hai nhóm API trả lời hai yêu cầu khác nhau, không nhóm nào thay thế hoàn toàn nhóm kia.

Các thao tác nền tảng và giá trị theo loại được định nghĩa tại [DOM Standard: Node](https://dom.spec.whatwg.org/#interface-node). Khi học trên một tài liệu HTML, có thể dùng các hằng `Node.TEXT_NODE` thay số `3` để ý định của điều kiện dễ đọc hơn.

### Đọc và ghi phải phân biệt cấp sở hữu

Cho `const first = intro.firstChild`, sau khi xác nhận nó là Text:

```js
const first = intro.firstChild;
if (first && first.nodeType === Node.TEXT_NODE) {
  first.data = "Tìm hiểu ";
}
```

Thao tác này đổi chữ trong đúng Text node. `strong`, comment và Text cuối vẫn còn là cùng những đối tượng như trước. Không cần dựng lại toàn đoạn.

Ngược lại:

```js
const rememberedStrong = intro.querySelector("strong");
intro.textContent = "Một câu mới không có phần tử nhấn mạnh";
console.log(rememberedStrong?.parentNode === null);
```

Setter trên Element thay nội dung con bằng văn bản. Một tham chiếu giữ `strong` không làm nó tiếp tục ở trong đoạn văn. Nếu node đó có listener, đối tượng bị tháo có thể vẫn giữ listener; điều bị mất là quan hệ với giao diện đang dùng. Không gọi đây là “trình duyệt quên thẻ”; mã đã yêu cầu thay cây con.

Để giữ cấu trúc, chọn chính Text node hoặc một phần tử nhỏ được thiết kế làm nơi chứa nhãn. Tránh dựa vào chỉ số `childNodes[0]` nếu HTML do nhiều bộ phận thay đổi; phải xác minh loại và hợp đồng cấu trúc trước mỗi lần cần suy luận.

## 3. Duyệt con trực tiếp và duyệt Text ở mọi cấp

### Chỉ cần chữ do chính phần tử chứa trực tiếp

```js
function readDirectText(root, TEXT_NODE) {
  return Array.from(root.childNodes)
    .filter(node => node.nodeType === TEXT_NODE)
    .map(node => node.data)
    .join("");
}
```

Với fixture ban đầu, kết quả là `"Học  trong trình duyệt."`: chữ `DOM` bị loại vì nó thuộc `strong`, còn hai dấu cách quanh phần nhấn mạnh vẫn tồn tại. Nếu yêu cầu là lấy nhãn của toàn đoạn, hàm này không đúng mục tiêu dù chạy không lỗi.

### Cần từng Text node ở mọi cấp, theo thứ tự cây

Có thể duyệt đệ quy, nhưng một stack tường minh giúp nhìn rõ thứ tự và không dùng call stack theo độ sâu cây:

```js
function collectTextNodes(root, TEXT_NODE) {
  const result = [];
  const stack = [root];

  while (stack.length > 0) {
    const node = stack.pop();
    if (node.nodeType === TEXT_NODE) {
      result.push(node);
      continue;
    }

    const children = Array.from(node.childNodes);
    for (let index = children.length - 1; index >= 0; index -= 1) {
      stack.push(children[index]);
    }
  }

  return result;
}
```

Stack lấy phần tử cuối trước, nên phải đẩy con từ phải sang trái để kết quả đi từ trái sang phải. Nếu đẩy con theo thứ tự tăng dần mà vẫn `pop()`, thứ tự Text sẽ bị đảo trong mỗi nhánh.

Khi `root` là một Element, hàm xét cả các node bên dưới nó. Khi `root` chính là Text, hàm trả về một phần tử: root đó. Cần ghi rõ hợp đồng này nếu đem hàm dùng ở một API khác, vì “hậu duệ” thường không bao gồm gốc còn hàm trên chủ ý cho phép gốc là Text.

`Array.from(node.childNodes)` chụp các **tham chiếu con tại bước đọc hiện tại**, không đóng băng mọi cây con. Nó không phải một ảnh chụp bất biến của toàn tài liệu. Trong một hàm đồng bộ chỉ đọc trên fixture ổn định, điều này đủ cho thí nghiệm. Nếu mã tự gọi callback tùy ý có thể sửa cây trong lúc duyệt, phải quyết định lại hợp đồng: xử lý nhóm lúc bắt đầu hay cấu trúc mới ở mỗi bước.

Hàm không tự nhảy từ host vào shadow root, từ `template` vào `template.content`, hay từ iframe vào Document khác. Những cây đó cần một gốc riêng và quyền truy cập phù hợp. Đây cũng không phải bộ trích chữ hiển thị của trang: nội dung của `script`, `style` hoặc vùng bị CSS ẩn vẫn có thể có Text node nếu chúng nằm trong cây được duyệt. Hãy giới hạn gốc vào vùng nội dung mà tính năng sở hữu thay vì quét cả `document` rồi xem mọi chuỗi là nhãn giao diện.


### Luồng chọn và sửa của bàn quan sát

Sơ đồ tách quyết định chọn node khỏi quyết định sửa dữ liệu hay cấu trúc. Sau tách hoặc gộp, danh sách lựa chọn phải được xây từ cây hiện tại; số thứ tự cũ không phải định danh bền vững.

```mermaid
flowchart TD
    Root["Chọn gốc văn bản do tính năng sở hữu"] --> Scan["Duyệt childNodes theo thứ tự cây"]
    Scan --> Type{"Node có phải Text?"}
    Type -->|Không| Descend["Xét các con nếu có"]
    Descend --> Scan
    Type -->|Có| Pick["Giữ tham chiếu và chụp dữ liệu"]
    Pick --> Own{"Text còn dưới đúng gốc?"}
    Own -->|Không| Refresh["Từ chối sửa và làm mới lựa chọn"]
    Own -->|Có| Change{"Đổi dữ liệu hay cấu trúc?"}
    Change -->|Dữ liệu| Data["Ghi data và giữ các node lân cận"]
    Change -->|Cấu trúc| Structure["Kiểm tra offset rồi tách hoặc gộp"]
    Data --> Report["Quét lại và xuất báo cáo mới"]
    Structure --> Report
    Refresh --> Report
```

## 4. Danh sách sống, dữ liệu chuỗi và thay đổi cấu trúc

`childNodes` là một NodeList sống theo gốc. Giữ `const nodes = root.childNodes` không giữ nguyên số phần tử nếu cây bị thay đổi. Tên kiểu NodeList riêng nó không cho biết mọi NodeList đều sống: `querySelectorAll()` là một ví dụ trả danh sách tĩnh. Điều phải đọc là hợp đồng của phương thức tạo danh sách.

Nếu cần sửa dữ liệu của các Text node **đang là con trực tiếp ở lúc bắt đầu**, có thể chụp thành viên trước:

```js
const directAtStart = Array.from(intro.childNodes);
for (const node of directAtStart) {
  if (node.nodeType === Node.TEXT_NODE) {
    node.data = node.data.replaceAll("trình duyệt", "môi trường web");
  }
}
```

Ở đây không có thao tác xóa hoặc chèn node; số con không đổi. Dẫu vậy, mảng vẫn giữ tham chiếu, không phải bản sao Text. Nếu cần lưu bằng chứng **giá trị trước sửa**, phải lưu chuỗi:

```js
const textBefore = collectTextNodes(intro, Node.TEXT_NODE)
  .map(node => node.data);
```

Không dùng một vòng `for (let i = 0; i < root.childNodes.length; i++)` vừa tiến chỉ số vừa xóa con hiện tại rồi mong mọi con đều được xét. Phần tử sau dịch về vị trí cũ trong danh sách sống. Nếu công việc thật là xóa một nhóm xác định, chụp nhóm trước; nếu là xóa mọi con, có những API biểu đạt trực tiếp hơn. Bài học này không cần xóa cả cây để xử lý một câu văn.

### Tách và gộp Text thay đổi định danh nào?

Một Text node có thể được tách bằng `splitText(offset)`. Node gốc giữ phần đầu; phương thức trả node mới chứa phần còn lại, được nối ngay sau node gốc nếu node gốc có cha. Offset là vị trí theo đơn vị mã UTF-16, không phải số “ký tự nhìn thấy”.

```js
const box = document.createElement("p");
const left = document.createTextNode("Học DOM");
box.append(left);
const right = left.splitText(4);

console.log(left.data);       // "Học "
console.log(right.data);      // "DOM"
console.log(left.wholeText);  // "Học DOM"
console.log(box.childNodes.length); // 2
```

`wholeText` đọc nhóm Text liền nhau, không đi xuyên qua Element hay Comment. Nó không tự gộp node. Sau `box.normalize()`, hai Text kề nhau được gộp; node `right` cũ không còn là con của `box`. Chuỗi hiển thị có thể không đổi dù danh sách node và tham chiếu đã đổi. `normalize()` cũng xử lý Text rỗng, nhưng **không xóa một Text chỉ gồm dấu cách vì dấu cách không phải chuỗi rỗng**. Đừng chạy nó như thao tác “làm sạch trang” nếu mã khác đang sở hữu các mốc Text.

Với emoji hoặc chuỗi dùng dấu kết hợp, một offset bất kỳ có thể chia bên trong một ký tự mà người dùng cảm nhận. Ví dụ ứng dụng bên dưới chỉ minh họa offset UTF-16 với dữ liệu ngắn; nó chặn vị trí giữa cặp surrogate nhưng không cung cấp thuật toán chia theo grapheme. Nếu cần biên chỉnh sửa theo chữ nhìn thấy, phải thiết kế bài toán khác thay vì gọi `splitText()` trực tiếp với số đếm từ giao diện.

Các hợp đồng này có thể đối chiếu tại [DOM Standard: Text](https://dom.spec.whatwg.org/#interface-text) và [DOM Standard: normalize](https://dom.spec.whatwg.org/#dom-node-normalize).

## 5. Sản phẩm mẫu: bàn quan sát và sửa đúng Text node

Ta tạo một thí nghiệm hai file trong thư mục riêng, phục vụ bằng máy chủ HTTP tĩnh của môi trường học tập. Đầu vào là đoạn văn mẫu cùng chuỗi thay thế và offset tách do người học nhập. Đầu ra là đoạn văn đã sửa và một báo cáo JSON gồm con trực tiếp, mọi Text theo thứ tự cây, giá trị thô và độ dài UTF-16.

Không tải thư viện, không cần dữ liệu tài khoản và không ghi lưu trữ. Mã không thao tác trên trang sản phẩm. Nó chỉ sửa các Text node dưới `#sample` do thí nghiệm sở hữu.

### File `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát Text node</title>
  <script type="module" src="./app.js"></script>
</head>
<body>
  <h1>Bàn quan sát Text node</h1>
  <p id="sample">Học <strong>DOM</strong><!-- mốc --> trong trình duyệt.</p>

  <p><label>Text cần sửa <select id="text-select"></select></label></p>
  <p><label>Giá trị mới, tối đa 120 đơn vị UTF-16<br>
    <textarea id="edit-text" maxlength="120" rows="3"></textarea>
  </label></p>
  <p>
    <button id="apply-text" type="button">Ghi vào Text đã chọn</button>
    <label>Offset UTF-16
      <input id="split-offset" type="number" min="0" step="1" value="2">
    </label>
    <button id="split-text" type="button">Tách Text đã chọn</button>
  </p>
  <p>
    <button id="normalize-text" type="button">Gộp Text liền nhau</button>
    <button id="reset-sample" type="button">Đặt lại mẫu</button>
  </p>
  <p id="lab-status" role="status"></p>
  <pre id="report"></pre>
</body>
</html>
```

Đoạn `p#sample` cố ý viết trên một dòng để báo cáo ban đầu có mốc ổn định. Những dòng định dạng ở phần điều khiển nằm ngoài gốc được đo nên không làm tăng số con của nó.

### File `app.js`

```js
export function mountTextLab(doc) {
  const view = doc.defaultView;
  if (!view) throw new Error("Cần Document có Window");
  const TEXT = view.Node.TEXT_NODE;
  const ELEMENT = view.Node.ELEMENT_NODE;
  const COMMENT = view.Node.COMMENT_NODE;

  const ids = [
    "sample", "text-select", "edit-text", "apply-text", "split-offset",
    "split-text", "normalize-text", "reset-sample", "lab-status", "report"
  ];
  const elements = Object.fromEntries(ids.map(id => [id, doc.getElementById(id)]));
  const missing = ids.filter(id => !elements[id]);
  if (missing.length) throw new Error(`Thiếu phần tử: ${missing.join(", ")}`);

  const root = elements.sample;
  const select = elements["text-select"];
  const editor = elements["edit-text"];
  const offsetInput = elements["split-offset"];
  const applyButton = elements["apply-text"];
  const splitButton = elements["split-text"];
  const status = elements["lab-status"];
  const report = elements.report;
  const bindings = [];
  let nodesByKey = new Map();
  let disposed = false;

  function scan() {
    const rows = [];
    const stack = [{ node: root, path: "$" }];
    while (stack.length) {
      const { node, path } = stack.pop();
      if (node.nodeType === TEXT) {
        rows.push({ node, path });
        continue;
      }
      const children = Array.from(node.childNodes);
      for (let index = children.length - 1; index >= 0; index -= 1) {
        stack.push({ node: children[index], path: `${path}/${index}` });
      }
    }
    return rows;
  }

  function typeLabel(node) {
    if (node.nodeType === TEXT) return "Text";
    if (node.nodeType === ELEMENT) return "Element";
    if (node.nodeType === COMMENT) return "Comment";
    return `Node(${node.nodeType})`;
  }

  function currentText() {
    const node = nodesByKey.get(select.value);
    if (!node || node.nodeType !== TEXT || !root.contains(node)) return null;
    return node;
  }

  function syncEditor() {
    const node = currentText();
    editor.value = node ? node.data : "";
    editor.disabled = !node;
    applyButton.disabled = !node;
    splitButton.disabled = !node;
  }

  function refresh(message, preferred = null) {
    const rows = scan();
    const fragment = doc.createDocumentFragment();
    nodesByKey = new Map();
    let preferredKey = "";
    rows.forEach(({ node, path }, index) => {
      const key = String(index);
      const option = doc.createElement("option");
      option.value = key;
      option.textContent = `${path}: ${JSON.stringify(node.data)}`;
      fragment.append(option);
      nodesByKey.set(key, node);
      if (node === preferred) preferredKey = key;
    });
    select.replaceChildren(fragment);
    select.value = preferredKey || (rows.length ? "0" : "");
    select.disabled = rows.length === 0;
    syncEditor();

    const direct = Array.from(root.childNodes, (node, index) => ({
      index,
      type: typeLabel(node),
      name: node.nodeName,
      value: node.nodeValue
    }));
    const text = rows.map(({ node, path }) => ({
      path,
      data: node.data,
      units: node.length,
      parent: node.parentNode?.nodeName ?? null,
      inRoot: root.contains(node)
    }));
    report.textContent = JSON.stringify({
      directNodeCount: direct.length,
      directElementCount: root.children.length,
      textNodeCount: text.length,
      textContent: root.textContent,
      direct,
      text
    }, null, 2);
    status.textContent = message;
  }

  function getSelectionOrRefresh() {
    const node = currentText();
    if (node) return node;
    refresh("Text đã chọn không còn thuộc đoạn mẫu; hãy chọn lại.");
    return null;
  }

  function applyText() {
    const node = getSelectionOrRefresh();
    if (!node) return;
    const value = editor.value;
    if (value.length > 120) {
      status.textContent = "Giá trị vượt 120 đơn vị UTF-16; chưa ghi.";
      return;
    }
    node.data = value;
    refresh("Đã đổi dữ liệu của đúng Text node, giữ các node khác.", node);
  }

  function splitText() {
    const node = getSelectionOrRefresh();
    if (!node) return;
    const raw = offsetInput.value.trim();
    const offset = Number(raw);
    if (!/^\d+$/.test(raw) || !Number.isSafeInteger(offset) || offset > node.length) {
      status.textContent = "Offset phải là số nguyên từ 0 đến độ dài Text; chưa tách.";
      return;
    }
    if (scan().length >= 30) {
      status.textContent = "Thí nghiệm giới hạn 30 Text node; hãy gộp hoặc đặt lại.";
      return;
    }
    const before = node.data.charCodeAt(offset - 1);
    const after = node.data.charCodeAt(offset);
    const insideSurrogatePair = before >= 0xD800 && before <= 0xDBFF
      && after >= 0xDC00 && after <= 0xDFFF;
    if (insideSurrogatePair) {
      status.textContent = "Offset nằm giữa cặp surrogate; hãy chọn vị trí khác.";
      return;
    }
    const right = node.splitText(offset);
    refresh("Đã tạo Text bên phải; câu chữ tổng thể không đổi.", right);
  }

  function reset() {
    const strong = doc.createElement("strong");
    strong.textContent = "DOM";
    root.replaceChildren(
      doc.createTextNode("Học "),
      strong,
      doc.createComment(" mốc "),
      doc.createTextNode(" trong trình duyệt.")
    );
    offsetInput.value = "2";
    refresh("Đã đặt lại mẫu: 4 con trực tiếp và 3 Text trong cây con.");
  }

  function bind(target, eventName, handler) {
    target.addEventListener(eventName, handler);
    bindings.push([target, eventName, handler]);
  }

  bind(select, "change", syncEditor);
  bind(applyButton, "click", applyText);
  bind(splitButton, "click", splitText);
  bind(elements["normalize-text"], "click", () => {
    root.normalize();
    refresh("Đã normalize cây mẫu; danh sách tham chiếu được xây lại.");
  });
  bind(elements["reset-sample"], "click", reset);
  refresh("Mẫu sẵn sàng: chọn một Text để quan sát hoặc sửa.");

  return function dispose() {
    if (disposed) return;
    disposed = true;
    for (const [target, eventName, handler] of bindings) {
      target.removeEventListener(eventName, handler);
    }
    nodesByKey.clear();
  };
}

mountTextLab(document);
```

### Các lượt kiểm chứng có đầu ra rõ ràng

1. Tải trang sạch. Báo cáo phải có 4 node trực tiếp, 1 Element trực tiếp, 3 Text trong toàn cây con và câu `"Học DOM trong trình duyệt."`. Trong `direct`, `STRONG` có `value: null`, còn Comment có chuỗi `" mốc "`.
2. Chọn Text ở đường dẫn `$/1/0`, ghi `DOM chuẩn`. Chữ trong `strong` thay đổi nhưng phần tử `strong` và comment vẫn tồn tại. Số Text không đổi. Đường dẫn là nhãn chẩn đoán ở thời điểm hiện tại, không phải khóa bền vững để lưu cho lần chỉnh cấu trúc sau.
3. Đặt lại, chọn Text đầu `"Học "`, tách ở offset 2. Đoạn vẫn cho cùng `textContent`; số Text tăng thành 4, số con trực tiếp tăng thành 5. Text bên phải là `"c "`, đang được chọn để quan sát.
4. Bấm gộp. Hai Text đầu liền nhau trở thành một; số Text quay về 3. Comment không biến mất, `strong` không bị gộp vào Text. Ứng dụng xây lại Map nên không giữ một lựa chọn trỏ vào node đã bị gộp mất.
5. Chọn Text đầu, ghi chuỗi rỗng. Node rỗng vẫn được liệt kê cho tới khi normalize hoặc bị thay cây. Bấm gộp rồi so sánh số node: không được nhầm “chuỗi rỗng” với `" "` chứa một dấu cách.

Giới hạn 120 đơn vị và 30 Text là quy tắc của thí nghiệm để giao diện dễ quan sát, không phải giới hạn DOM. Giá trị mới không bị `trim()` trước khi ghi vì dấu cách đầu/cuối có thể là nội dung có ý nghĩa. `trim()` chỉ được dùng để đọc một con số do UI yêu cầu, không được áp tự động lên câu văn. Cách xử lý chuỗi rỗng và whitespace là hợp đồng ứng dụng, không phải một phép “sửa DOM” mặc định.

### Vì sao thiết kế như vậy?

- **Gốc sở hữu nhỏ:** mọi thao tác giới hạn dưới `#sample`. Việc ghi báo cáo vào `pre` không làm thay đổi cây đang đo.
- **Chọn bằng tham chiếu đã xác minh:** Map nối lựa chọn tạm thời với Text thật. Ngay trước sửa, `root.contains(node)` chặn việc ghi vào một node bị tháo hoặc chuyển sang vùng khác.
- **Phân biệt sửa dữ liệu với sửa cấu trúc:** ghi `.data` không thay `strong`; split và normalize mới làm thay danh sách node. Sau mỗi thao tác, ứng dụng đọc lại giá trị thay vì in một kết quả cố định.
- **Giữ chuỗi là dữ liệu:** textarea được ghi vào `.data`, báo cáo dùng `textContent`; không diễn giải đầu vào như HTML. Một chuỗi trông giống thẻ được thể hiện như văn bản, không cần dựng lại DOM từ nó.
- **Có điểm kết thúc vòng đời:** khi nhúng bàn quan sát trong giao diện mount/unmount, nơi sở hữu gọi hàm `dispose()` trước khi tháo hoặc mount lại. Thí nghiệm độc lập chỉ mount một lần; không tự gọi cleanup ngay sau khởi tạo.

Nhánh cấu trúc nên thử trong bản sao: đổi `id="report"` thành tên không khớp rồi tải lại. Mã phải báo tên phần tử thiếu trước khi đăng ký handler. Đừng chữa id sai bằng timer. Một nhánh dữ liệu khác là gán textarea bằng mã với chuỗi 121 đơn vị rồi bấm ghi: giới hạn HTML không thay cho kiểm tra JavaScript, nên giá trị Text cũ phải được giữ.

## 6. Không đồng nhất chữ trong cây với chữ được trình bày

Đọc `textContent` không cần một bản phân tích bố cục để ghép các Text trong cây. Nó không tự thêm dấu xuống dòng theo bố cục khối và không áp dụng CSS `white-space`. Comment bị loại khỏi phép ghép trên Element, nhưng Text trong một phần tử bị ẩn vẫn là Text trong cây. `innerText` là một API có hợp đồng liên quan đến việc render và còn có nhánh xử lý khi phần tử không được render; đừng mô tả đơn giản là “giống textContent nhưng bỏ mọi node ẩn” trong mọi trường hợp. Nguồn chuẩn cho khác biệt này là [HTML Standard: innerText](https://html.spec.whatwg.org/multipage/dom.html#the-innertext-idl-attribute).

Ví dụ phục vụ riêng bài thử:

```html
<p id="read-test">A<span hidden>B</span>C</p>
```

`document.getElementById("read-test").textContent` cho `"ABC"`. Điều này không chứng minh B đang nhìn thấy hoặc có ngữ nghĩa accessibility nào cụ thể. Nếu yêu cầu sản phẩm là xuất văn bản giống trình bày, hoặc lấy accessible name, phải chọn thuật toán khác cùng các điều kiện kiểm thử khác. Không lấy hàm duyệt Text của bài này rồi đặt tên `getVisibleText()`.

Một Text node có thể chỉ chứa khoảng trắng nhưng vẫn tạo ranh giới giữa hai từ khi ghép. Chẳng hạn `A<span>B</span> C` khác `A<span>B</span>C` ở dấu cách trước C. Xóa mọi Text thỏa `node.data.trim() === ""` trên toàn ứng dụng có thể làm đổi câu, nhất là trong vùng inline hoặc vùng bảo toàn whitespace. Chỉ bỏ qua whitespace khi bài toán đã định nghĩa rõ “bỏ qua để đếm”, và giữ việc bỏ qua trong kết quả quan sát thay vì sửa dữ liệu nguồn một cách ngầm định.

## Lỗi thường gặp và cách sửa

Khi thấy kết quả sai, chốt fixture trước khi đổi mã. Mỗi hàng dưới đây gắn cách làm sai với hậu quả và một phép đối chiếu sau khi sửa; không dùng timer để che lỗi loại node hoặc quyền sở hữu.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Gọi `classList` trên `firstChild` vì tưởng đó luôn là thẻ con đầu. | Xuống dòng có thể tạo Text; API Element không tồn tại trên Text. | Log `nodeType`, `nodeName` và JSON hóa `nodeValue`; dùng `firstElementChild` nếu hợp đồng thực sự cần Element. |
| Chỉ lọc `root.childNodes` rồi kết luận đã lấy đủ chữ của đoạn. | Text trong `strong` hoặc `em` ở cấp sâu hơn bị bỏ qua; phép ghép thiếu chữ dù không có lỗi JavaScript. | Xác định cần con trực tiếp hay toàn cây con; với fixture đầu bài, đối chiếu hai chuỗi và xác nhận phép duyệt sâu có Text `"DOM"`. |
| Vừa tăng chỉ số vừa xóa node trong NodeList sống. | Node kế tiếp dịch về chỉ số vừa xử lý, nên một số thành viên bị bỏ sót. | Chụp nhóm lúc bắt đầu bằng `Array.from()` rồi sửa trên nhóm đó; kiểm tra danh sách node đã xử lý thay vì chỉ nhìn length cuối. |
| Gán `root.textContent` để sửa một nhãn rồi mất phần tử nhấn mạnh. | Setter thay cây con; phần tử và mối nối với giao diện bị tháo dù biến tham chiếu còn tồn tại. | Ghi `.data` của Text được chọn hoặc thiết kế một vùng nhãn nhỏ; kiểm tra định danh `strong` trước và sau vẫn bằng nhau nếu yêu cầu phải giữ nó. |
| Giữ lựa chọn theo chỉ số cũ sau split, normalize hoặc chuyển nhánh. | Cấu trúc hoặc thành viên đã đổi; UI có thể sửa nhầm Text hoặc một node không còn dưới gốc. | Xây lại Map từ lần quét mới và kiểm tra `root.contains(node)` ngay trước ghi; thử tháo nhánh chứa node rồi xác nhận chữ cũ không bị ghi tiếp. |
| Dùng số ký tự nhìn thấy làm offset `splitText()`. | API dùng đơn vị mã UTF-16; một số offset có thể cắt đôi cặp surrogate hoặc cụm chữ có dấu kết hợp. | Với `"A😀B"`, đối chiếu length 4 và từ chối offset 2 trong UI mẫu; không gọi kiểm tra surrogate là thuật toán xử lý mọi grapheme. |
| Xóa mọi Text có `data.trim() === ""` để “dọn cây”. | Whitespace có thể ngăn hai từ dính nhau; chuẩn hóa chuỗi ngầm làm đổi nội dung. | Nếu chỉ cần bỏ qua để đếm, lọc trong báo cáo, không sửa nguồn; đối chiếu `A<span>B</span> C` với biến thể không có dấu cách trước C. |

Nên log bản ghi primitive như `{ type, data, parentName, inRoot }` ở đúng thời điểm. Một đối tượng node mở trong Console sau khi DOM đã đổi có thể khiến người đọc tưởng đó là trạng thái tại lúc log. Giá trị chuỗi đã chụp giúp tái hiện dễ hơn. Không coi snapshot của thí nghiệm là bản sao đầy đủ của DOM, listener, thuộc tính hay trạng thái form.

## Bài thực hành

Làm mỗi bài trên một fixture riêng trong tài liệu HTML thử nghiệm, không nối các lần sửa vào nhau. Ghi dự đoán và kết quả quan sát trước khi mở đáp án; không thao tác trên trang sản phẩm.

1. **Kiểm kê cấu trúc.** Dùng đúng một dòng `<p id="x">A<em>B</em><!--c-->D</p>`. Lập bảng gồm loại và giá trị của từng con trực tiếp; ghi `children.length`, số Text ở mọi cấp, chuỗi Text con trực tiếp và chuỗi toàn cây con. Chỉ rõ nơi chứa B.
2. **Theo dõi định danh sau chuẩn hóa.** Tạo `p` mới bằng DOM rồi append theo thứ tự Text `"A"`, Text rỗng, Comment `"m"`, Text `"B"`, Text `"C"`. Giữ biến cho cả năm node, giữ thêm `live = p.childNodes` và `atStart = Array.from(live)`. Nộp bảng số con trước/sau `p.normalize()`, chuỗi và `parentNode` của các Text cũ, cùng giá trị length của hai danh sách.
3. **Từ chối tham chiếu ngoài vùng.** Tạo hai vùng đang nối với cùng Document: `left` chứa một `span` có Text `"Gốc"`, `right` rỗng. Giữ tham chiếu Text, rồi chuyển `span` sang `right`. Viết hàm chỉ thay `.data` nếu đối số là Text còn thuộc `left`, trả boolean cho biết có ghi hay không. Với yêu cầu ghi `"Mới"`, nộp kết quả và so sánh `isConnected` với phép kiểm tra gốc.
4. **Chọn đúng phạm vi sửa và offset.** Bắt đầu riêng từ `<p id="edit">A<strong>😀</strong>B</p>`, giữ biến `strong` và Text con của nó. Lập bảng cho hai nhánh độc lập: (a) đặt `edit.textContent = "Z"`; (b) đặt Text ấy thành `"A😀B"`, áp dụng kiểm tra offset của sản phẩm mẫu cho 2 rồi 3, thực sự tách ở 3 và normalize. Ghi trạng thái tham chiếu, câu chữ, node còn dưới `strong` và lý do chấp nhận/từ chối offset.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Các con trực tiếp lần lượt là Text `"A"`, Element `EM` với `nodeValue === null`, Comment `"c"` và Text `"D"`. Có 4 Node con, 1 Element con và 3 Text trong toàn cây con. Ghép Text trực tiếp cho `"AD"`; `textContent` trên p cho `"ABD"`. B thuộc Text con của em, nên phép đọc một cấp không tuyển nó.
2. Ban đầu có 5 con và hai danh sách cùng length 5. Sau chuẩn hóa còn 3 con: Text A, Comment m và Text BC. Text rỗng bị tháo, Text B giữ định danh với data `"BC"`, Text C bị tháo; A vẫn thuộc p. C và Text rỗng vẫn là đối tượng có thể đọc được khi giữ biến nhưng `parentNode === null`; C vẫn có data `"C"`. `live.length` thành 3, còn `atStart.length` là 5 vì mảng giữ nhóm tham chiếu lúc chụp, không phải một phép truy vấn lại.
3. Có thể kiểm chứng bằng hàm sau trong fixture đã nêu:

```js
function updateOwnedText(root, node, value) {
  if (!node || node.nodeType !== Node.TEXT_NODE || !root.contains(node)) {
    return false;
  }
  node.data = value;
  return true;
}
```

   Lượt ghi trả false, Text vẫn là `"Gốc"`. `isConnected` vẫn true vì span nằm trong right thuộc cùng Document, còn `left.contains(text)` false. Tính nối với tài liệu không thay cho quyền sở hữu của tính năng.
4. Nhánh (a) làm `edit.textContent` thành Z và truy vấn `edit.querySelector("strong")` trả null. `strong` cũ có `parentNode === null`, Text emoji vẫn thuộc strong cũ nhưng không còn trong edit; biến không tự trỏ sang Z. Ở nhánh (b), `"A😀B".length` bằng 4; offset 2 nằm giữa surrogate cao và thấp nên UI mẫu từ chối, cây không đổi. Offset 3 được chấp nhận: Text gốc giữ `"A😀"`, node mới giữ `"B"` ngay sau nó dưới strong. Toàn p cho `"AA😀BB"` do hai Text A/B bên ngoài vẫn còn. Sau normalize dưới strong còn một Text gốc với data `"A😀B"`; node bên phải cũ bị tháo. Giữ strong rồi sửa dữ liệu bên trong khác hoàn toàn việc thay mọi con của edit.

</details>

## Câu hỏi tự kiểm tra

Trả lời theo loại node và hợp đồng API, không chỉ nêu tên phương thức.

1. Vì sao `nodeValue === null` trên một Element không chứng minh cây con của nó không có chữ?
2. Với stack dùng `pop()`, vì sao phải đẩy các con từ phải sang trái để trả Text theo thứ tự cây?
3. `Array.from(root.childNodes)` có đóng băng `.data` của Text không? Khi cần bằng chứng trước sửa nên giữ dữ liệu nào?
4. Hai Text bị ngăn bởi Comment có thuộc cùng nhóm `wholeText` hoặc bị normalize gộp xuyên qua Comment không?
5. Một Text có data là chuỗi rỗng và một Text có data là một dấu cách khác nhau thế nào khi normalize?
6. Một phép duyệt Text đi qua vùng có `hidden` hoặc `style` có thể được gọi là lấy “chữ hiển thị” không? Cần xác định lại điều gì?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. `nodeValue` của Element là null theo hợp đồng của loại node, không tổng hợp chữ hậu duệ. Muốn đọc chữ cây con của Element, dùng phép ghép thích hợp như `textContent`, hoặc duyệt nếu cần từng Text riêng.
2. Stack lấy phần tử vào cuối ra trước. Đẩy từ phải sang trái đặt con trái ở đỉnh stack, nên nó và nhánh của nó được xét trước; đẩy tăng dần rồi pop sẽ đảo thứ tự quan sát.
3. Không. Mảng giữ tham chiếu của nhóm lúc chụp; Text vẫn có thể đổi data hoặc bị chuyển sang nơi khác. Lưu chuỗi primitive cùng nhãn gốc và thời điểm, chẳng hạn `map(node => node.data)`, nếu cần đối chiếu nội dung trước sửa.
4. Không. Comment là một node ngăn nhóm Text liền nhau, dù nó không đóng góp vào `textContent` của phần tử. Cần phân biệt chữ được ghép với ranh giới cấu trúc.
5. Chuỗi rỗng có length 0 và bị loại trong bước chuẩn hóa; dấu cách có length 1, không bị xóa chỉ vì là whitespace. Text dấu cách vẫn có thể được gộp với Text kề nó, nhưng dữ liệu dấu cách phải được giữ trong kết quả gộp.
6. Không. Phép duyệt mô tả cây và dữ liệu, không mô tả render hoặc accessible name. Xác định yêu cầu cần chữ trong cây, văn bản theo trình bày hay ngữ nghĩa tiếp cận rồi chọn thuật toán cùng điều kiện thử phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Fixture dùng để dự đoán số node giữ nguyên whitespace và cách dựng cây đã nêu.
- [ ] Mỗi phép đếm chỉ rõ con trực tiếp hay mọi cấp, có tính gốc hay không.
- [ ] Đã kiểm tra loại node trước khi dùng API Element hoặc sửa dữ liệu Text.
- [ ] Phép duyệt trả Text theo đúng thứ tự cây trên một fixture có nhánh lồng nhau.
- [ ] Sửa một nhãn không tháo strong, comment hoặc vùng không thuộc quyền sở hữu.
- [ ] Ca chuyển node sang vùng khác bị từ chối ghi dù node còn nối với Document.
- [ ] UI xây lại lựa chọn sau split và normalize; không dùng chỉ số cũ làm khóa bền vững.
- [ ] Đầu vào thử gồm chuỗi rỗng, whitespace, 121 đơn vị và offset giữa cặp surrogate.
- [ ] Khi không còn Text, các nút sửa/tách bị khóa và báo cáo không giữ lựa chọn cũ.
- [ ] Thiếu phần tử bắt buộc và cleanup được thử riêng; không báo phép mock là kiểm thử bố cục trình duyệt.

## Ghi nhớ

Ghi nhớ ba câu hỏi: **đang đọc loại node nào, đang đi dưới gốc nào, và dữ liệu được chụp ở lúc nào?** Khi trả lời được cả ba, `childNodes` trở thành công cụ quan sát cấu trúc chứ không phải một mảng “các thẻ con” dễ gây hiểu nhầm.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Node](https://dom.spec.whatwg.org/#interface-node) — tra `nodeType`, `nodeName`, các quan hệ cây, `childNodes`, `nodeValue` và `textContent`.
- [WHATWG DOM Standard: CharacterData](https://dom.spec.whatwg.org/#interface-characterdata) — tra dữ liệu, độ dài và các phép thao tác chuỗi trên Text hoặc Comment.
- [WHATWG DOM Standard: Text](https://dom.spec.whatwg.org/#interface-text) — tra `splitText`, `wholeText` và biên nhóm Text liền nhau.
- [WHATWG DOM Standard: normalize](https://dom.spec.whatwg.org/#dom-node-normalize) — tra việc loại Text rỗng và gộp các Text kề nhau trong cây con.
- [WHATWG HTML Standard: Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html) — tra cách parser tạo cây thay vì suy node từ số thẻ trong nguồn.
- [WHATWG HTML Standard: innerText](https://html.spec.whatwg.org/multipage/dom.html#the-innertext-idl-attribute) và [ECMAScript: String.prototype.trim](https://tc39.es/ecma262/multipage/text-processing.html#sec-string.prototype.trim) — phân biệt chữ theo render với chuỗi trong cây, và đối chiếu việc bỏ khoảng trắng ở biên chuỗi.
