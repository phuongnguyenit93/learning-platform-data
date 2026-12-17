# Duyệt cây có bộ lọc bằng TreeWalker và NodeIterator

> **Trọng tâm:** Chọn gốc, loại node và quy tắc loại nhánh trước khi điều khiển con trỏ duyệt. Nguyên tắc cốt lõi là tách việc chấp nhận một node khỏi việc đi vào con của nó, rồi kiểm chứng đầu ra bằng dữ kiện của cây thay vì suy từ tên API hay trạng thái hiển thị.

## Mục tiêu học tập

- Lập hợp đồng duyệt gồm gốc, loại node, thứ tự và phạm vi loại trừ cho một vùng tài liệu cụ thể.
- Dự đoán khác biệt giữa `FILTER_SKIP` và `FILTER_REJECT` với từng API mà không nhầm mask với callback.
- Kiểm chứng sự khác nhau giữa `currentNode` của TreeWalker và vị trí trước hoặc sau node tham chiếu của NodeIterator.
- Thiết kế bộ quét Text node có đầu ra nguyên thủy, nhánh lỗi rõ ràng và không làm thay đổi cây trong filter.
- Tách kết quả quét DOM khỏi khả năng nhìn thấy, văn bản xuất bản và ngữ nghĩa accessibility của giao diện.

Một bộ tìm kiếm nội dung có thể cần đọc từng Text node trong vùng bài học, bỏ cả nhánh ghi chú và giữ đúng thứ tự xuất hiện trong cây. Một selector chỉ cho biết phần tử nào khớp; nó không trực tiếp diễn đạt việc đi qua từng loại node hay cách bỏ cả một cây con. `TreeWalker` và `NodeIterator` hữu ích khi công việc có hợp đồng duyệt rõ ràng như vậy.

Bài này tập trung vào truy vấn DOM của ứng dụng JavaScript trong trình duyệt: chọn gốc, lọc node, đọc dữ liệu và kiểm thử kết quả. Ví dụ chỉ xử lý một vùng tài liệu thử nghiệm trong bộ nhớ, không gửi nội dung ra mạng, không sửa mã sản phẩm và không cố mô phỏng văn bản mà công nghệ hỗ trợ hoặc người dùng thực sự nhìn thấy.

## 1. Chốt cây, loại node và thứ tự trước khi chọn công cụ

Hãy viết yêu cầu dưới dạng có thể đối chiếu:

> Trong `article#source`, lấy dữ liệu của Text node có nội dung không phải toàn khoảng trắng. Không lấy node nằm trong nhánh có `data-scan-exclude`. Kết quả là các đoạn chữ theo thứ tự cây, không phải một chuỗi được suy từ bố cục màn hình.

Có bốn quyết định độc lập trong câu ấy:

| Quyết định | Hợp đồng của ví dụ | Điều không được suy thêm |
| --- | --- | --- |
| Gốc | Một Element đã xác minh trong tài liệu hiện tại | Không tự quét `document.body` nếu gốc thiếu |
| Loại | Text node có chữ hoặc dấu câu | Một Element có `textContent` không phải chính Text node đó |
| Loại trừ | Thuộc tính riêng `data-scan-exclude` trên nhánh | `hidden`, `display` hay ARIA không tự trở thành quy tắc loại trừ |
| Thứ tự | Trước–sau theo cấu trúc cây | Không phải thứ tự tọa độ sau khi CSS sắp lại giao diện |

Xét fixture được viết trên một dòng để không thêm Text node xuống dòng:

```html
<section id="sample"><h2>A</h2><aside data-scan-exclude><p>B</p></aside><div><span>C</span></div></section>
```

Với yêu cầu trên, kết quả là `A`, `C`. Việc bỏ `aside` phải ngăn chữ `B` đi vào đầu ra, nhưng vẫn giữ chữ `C` ở nhánh tiếp theo. Ta có thể tự vẽ thứ tự trước khi chạy mã:

```mermaid
flowchart TD
    Root["Element section#sample"] --> Heading["Element h2"]
    Heading --> A["Text A: được nhận"]
    Root --> Aside["Element aside có cờ loại trừ"]
    Aside --> Paragraph["Element p trong nhánh bị loại"]
    Paragraph --> B["Text B: không đưa vào đầu ra"]
    Root --> Container["Element div"]
    Container --> Span["Element span"]
    Span --> C["Text C: được nhận"]
```

Với cây nhỏ này, đếm đủ loại node là bước dự đoán hữu ích hơn việc gọi API rồi tin ngay kết quả. Nếu thay `section` bằng chính Text node làm gốc, hoặc thêm một ShadowRoot, phải mô tả lại phạm vi trước khi áp cùng kết luận.

## 2. Phân biệt whatToShow với quyết định của bộ lọc

Hai phương thức tạo traverser nhận gốc, bitmask `whatToShow` và bộ lọc tùy chọn. `whatToShow` chọn loại node được đưa tới bộ lọc; bộ lọc quyết định chấp nhận node, bỏ node hoặc, với TreeWalker, cắt nhánh. Dùng các hằng `NodeFilter`, không dùng số `nodeType` như bitmask.

```js
const mask = NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT;

const filter = {
  acceptNode(node) {
    if (node.nodeType === Node.ELEMENT_NODE) {
      return node.hasAttribute("data-scan-exclude")
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_SKIP;
    }

    return node.data.trim() === ""
      ? NodeFilter.FILTER_SKIP
      : NodeFilter.FILTER_ACCEPT;
  }
};
```

Đoạn này chỉ phù hợp khi mask thật sự giới hạn ứng viên vào Element và Text. Nếu đổi mask thành `SHOW_ALL`, phải xử lý riêng các loại khác trước khi truy cập `.data` hoặc gọi phương thức của Element. Bộ lọc phải trả về hằng có nghĩa, không trả `true`, `false` hay bỏ quên `return` rồi chờ trình duyệt đoán ý.

Sự khác nhau giữa hai tầng dẫn tới một lỗi thiết kế quan trọng: nếu dùng `SHOW_TEXT`, callback không nhận các Element tổ tiên để trả `FILTER_REJECT` cho một `aside`. Muốn TreeWalker cắt nhánh tại Element, phải cho Element qua mask, rồi `SKIP` những Element chỉ làm vỏ cấu trúc. Nếu chỉ cần duyệt Text, có thể dùng mask Text và tự kiểm tra tổ tiên của từng Text node, nhưng đó là một chiến lược khác.

Trong [thuật toán filtering của DOM Standard](https://dom.spec.whatwg.org/#traversal), mask được xét trước callback. Đây cũng là lý do một log trong callback không nhất thiết ghi mọi node mà việc duyệt đã đi qua. Đừng lấy số lần callback được gọi làm tổng kích thước cây hay phép đo hiệu năng độc lập.

## 3. TreeWalker: bỏ một node khác với bỏ một cây con

Với hướng duyệt tới bằng `nextNode()`, ba kết quả có thể hình dung như sau:

| Kết quả | Trả chính node cho bên gọi? | Có tiếp tục xét con của nó? |
| --- | --- | --- |
| `FILTER_ACCEPT` | Có | Có, khi đi tiếp |
| `FILTER_SKIP` | Không | Có |
| `FILTER_REJECT` | Không | Không đi vào cây con của node bị từ chối |

Như vậy, `SKIP` một `div` có thể vẫn trả Text bên trong; `REJECT` một `aside` ngăn toàn bộ nhánh ấy tham gia lượt đi tới. Hãy đặt quy tắc này theo nghiệp vụ, không dùng `REJECT` cho mọi Element không phải Text: làm thế sẽ loại cả các đoạn chữ cần đọc nằm sâu hơn.

```js
const root = document.getElementById("sample");
if (!root) throw new Error("Thiếu #sample");

const walker = document.createTreeWalker(
  root,
  NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT,
  filter
);

const pieces = [];
let node;
while ((node = walker.nextNode()) !== null) {
  pieces.push(node.data.trim());
}

console.log(pieces); // ["A", "C"] với fixture ở mục 1
```

`currentNode` ban đầu là gốc. Lần gọi `nextNode()` đầu tiên tìm node tiếp theo, không tự trả lại gốc. Vì thế, đừng chỉ đặt quy tắc “nếu gốc bị đánh dấu thì reject” trong callback rồi kết luận cả lượt duyệt sẽ rỗng: gốc ban đầu không đi qua đường lọc đó khi bắt đầu đi xuống. Sản phẩm mẫu bên dưới kiểm tra cờ của gốc ngay trước khi tạo walker.

TreeWalker còn có các phương thức đi cha, con và anh em. Chúng di chuyển trong góc nhìn đã lọc; `walker.firstChild()` không đồng nghĩa `walker.currentNode.firstChild` của DOM vật lý. Khi một lớp vỏ bị `SKIP`, node được trả về có thể nằm sâu hơn con trực tiếp trong cây thật. Nếu cần cha trực tiếp để sửa cấu trúc, đọc `node.parentNode`; nếu cần điều hướng giữa các node được chấp nhận, mới dùng phương thức của walker. [Tài liệu TreeWalker](https://developer.mozilla.org/en-US/docs/Web/API/TreeWalker) phân biệt rõ tính “được thấy” trong bộ lọc với việc được vẽ trên màn hình.

Đừng gán `currentNode` tùy tiện tới một node ngoài gốc hoặc trong một nhánh đã cắt rồi dùng nó làm phép kiểm chứng cho lượt đi từ đầu. Với công cụ quét tuần tự, tạo walker mới cho mỗi lần quét thường đơn giản hơn quản lý một con trỏ tồn tại lâu.

## 4. NodeIterator: đọc một chuỗi node, không dùng REJECT để cắt nhánh

NodeIterator hợp với công việc đi tới hoặc lùi trong chuỗi node được chọn. Nó giữ một node tham chiếu cùng vị trí trước hoặc sau node ấy. Gốc có thể là kết quả của lần `nextNode()` đầu tiên nếu gốc khớp mask và filter. Khác với TreeWalker, `FILTER_REJECT` và `FILTER_SKIP` không tạo hai cách cắt nhánh khác nhau trong NodeIterator.

Nếu muốn loại chữ dưới một nhánh, xét tổ tiên của **mỗi** Text node. Ta giới hạn việc kiểm tra ở gốc của lượt quét:

```js
function hasExcludedAncestor(textNode, root) {
  let element = textNode.parentElement;

  while (element !== null) {
    if (element.hasAttribute("data-scan-exclude")) return true;
    if (element === root) return false;
    element = element.parentElement;
  }

  throw new Error("Text node không còn thuộc gốc dự kiến");
}
```

Ví dụ một `body` bên ngoài `#sample` cũng có thuộc tính cùng tên: helper vẫn dừng ở `#sample`, không để cấu hình bên ngoài tự thay phạm vi hợp đồng. Với gốc là Element, Text node do iterator của gốc trả về phải nằm dưới nó khi cây được giữ ổn định trong lượt đọc.

```js
const root = document.getElementById("sample");
if (!root) throw new Error("Thiếu #sample");

const iterator = document.createNodeIterator(
  root,
  NodeFilter.SHOW_TEXT,
  {
    acceptNode(node) {
      if (node.data.trim() === "" || hasExcludedAncestor(node, root)) {
        return NodeFilter.FILTER_SKIP;
      }
      return NodeFilter.FILTER_ACCEPT;
    }
  }
);

const pieces = [];
let node;
while ((node = iterator.nextNode()) !== null) {
  pieces.push(node.data.trim());
}
console.log(pieces); // ["A", "C"]
```

Ở đây `SHOW_TEXT` tự bỏ Element khỏi kết quả. Bộ lọc xét nhánh thông qua quan hệ tổ tiên, chứ không chờ NodeIterator hiểu `REJECT` như TreeWalker. [Tài liệu createNodeIterator](https://developer.mozilla.org/en-US/docs/Web/API/Document/createNodeIterator) mô tả hai kết quả từ chối là tương đương cho API này.

Một phép thử nhỏ giúp tránh nhầm con trỏ với chỉ số mảng:

```js
const root = document.getElementById("sample");
if (!root) throw new Error("Thiếu #sample");

const iterator = document.createNodeIterator(root, NodeFilter.SHOW_ELEMENT);
const a = iterator.nextNode();
const b = iterator.previousNode();
console.log(a === root, b === root); // true, true trên cây chưa đổi
```

Sau bước tiến đầu, con trỏ nằm phía sau gốc; bước lùi trả lại gốc khi vượt qua nó theo chiều ngược. Không có gì chứng minh một iterator vừa đi tới rồi lùi sẽ tự bỏ qua node vừa trả. Khi cần quét lại từ đầu, tạo iterator mới; `detach()` không phải thao tác reset và hiện không có tác dụng giải phóng chủ động theo hợp đồng cũ. Xem [thuộc tính và phương thức NodeIterator](https://developer.mozilla.org/en-US/docs/Web/API/NodeIterator).

## 5. Sản phẩm mẫu: đối chiếu hai cách lấy các đoạn chữ

Ta tạo hai file thử nghiệm cùng thư mục và phục vụ bằng máy chủ HTTP tĩnh của môi trường phát triển. Không cần thư viện, dữ liệu tài khoản, Fetch hay quyền thiết bị. Trang báo cáo Text node theo quy tắc đã nêu, không dùng kết quả này để khẳng định nội dung có hiển thị hoặc có accessible name đúng.

Đầu vào có nhánh ghi chú bị loại và một đoạn `hidden`. Ban đầu cả hai thuật toán phải cho **8 đoạn chữ**, theo cùng thứ tự. Bỏ cờ loại trừ ghi chú thì thành **9 đoạn**. Bật hoặc tắt `hidden` của đoạn cuối không đổi số đoạn vì hợp đồng này chỉ lọc theo `data-scan-exclude`.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử bộ lọc duyệt cây</title>
  <script src="app.js" defer></script>
</head>
<body>
  <h1>Đối chiếu TreeWalker và NodeIterator</h1>
  <p>Đây là trang thử nghiệm; kết quả là các đoạn Text node, không phải ảnh chụp bố cục.</p>

  <article id="source">
    <h2>Học DOM</h2>
    <p>Đi từng nút <strong>đúng phạm vi</strong>.</p>
    <aside id="note" data-scan-exclude>
      <p>Ghi chú không đưa vào báo cáo.</p>
    </aside>
    <div><p>Đọc <em>có bộ lọc</em>.</p></div>
    <p id="optional" hidden>Đoạn ẩn vẫn thuộc cây DOM.</p>
  </article>

  <div>
    <button id="scan" type="button">Quét lại</button>
    <button id="toggle-note" type="button">Đổi cờ loại trừ ghi chú</button>
    <button id="toggle-hidden" type="button">Đổi trạng thái hidden</button>
  </div>
  <p id="status" role="status"></p>
  <pre id="report"></pre>
</body>
</html>
```

File `app.js`:

```js
"use strict";

function mountTraversalLab(doc, view) {
  const ids = [
    "source", "note", "optional", "scan",
    "toggle-note", "toggle-hidden", "status", "report"
  ];
  const elements = Object.fromEntries(ids.map(id => [id, doc.getElementById(id)]));
  const missing = ids.filter(id => elements[id] === null);
  if (missing.length > 0) {
    throw new Error(`Thiếu phần tử: ${missing.join(", ")}`);
  }

  const source = elements.source;
  const note = elements.note;
  const optional = elements.optional;
  const report = elements.report;
  const status = elements.status;
  const NF = view.NodeFilter;
  const NT = view.Node;
  if (!NF || !NT || typeof doc.createTreeWalker !== "function" ||
      typeof doc.createNodeIterator !== "function") {
    throw new Error("Môi trường thiếu API duyệt DOM cần dùng");
  }
  if (source.nodeType !== NT.ELEMENT_NODE ||
      !source.contains(note) || !source.contains(optional) ||
      [report, status, elements.scan, elements["toggle-note"],
        elements["toggle-hidden"]].some(node => source.contains(node))) {
    throw new Error("Sai cấu trúc vùng nguồn và điều khiển");
  }

  const MAX_SEGMENTS = 100;
  let disposed = false;

  function pushText(result, node) {
    if (result.length >= MAX_SEGMENTS) {
      throw new RangeError(`Vượt giới hạn ${MAX_SEGMENTS} đoạn của bản thử nghiệm`);
    }
    result.push(node.data.trim());
  }

  function excludedByAncestors(node) {
    let element = node.parentElement;
    while (element !== null) {
      if (element.hasAttribute("data-scan-exclude")) return true;
      if (element === source) return false;
      element = element.parentElement;
    }
    throw new Error("Node đã ra ngoài vùng nguồn");
  }

  function collectWithWalker() {
    if (source.hasAttribute("data-scan-exclude")) return [];
    const walker = doc.createTreeWalker(
      source,
      NF.SHOW_ELEMENT | NF.SHOW_TEXT,
      {
        acceptNode(node) {
          if (node.nodeType === NT.ELEMENT_NODE) {
            return node.hasAttribute("data-scan-exclude")
              ? NF.FILTER_REJECT
              : NF.FILTER_SKIP;
          }
          return node.data.trim() === "" ? NF.FILTER_SKIP : NF.FILTER_ACCEPT;
        }
      }
    );
    const result = [];
    let node;
    while ((node = walker.nextNode()) !== null) pushText(result, node);
    return result;
  }

  function collectWithIterator() {
    if (source.hasAttribute("data-scan-exclude")) return [];
    const iterator = doc.createNodeIterator(
      source,
      NF.SHOW_TEXT,
      {
        acceptNode(node) {
          if (node.data.trim() === "" || excludedByAncestors(node)) {
            return NF.FILTER_SKIP;
          }
          return NF.FILTER_ACCEPT;
        }
      }
    );
    const result = [];
    let node;
    while ((node = iterator.nextNode()) !== null) pushText(result, node);
    return result;
  }

  function scan() {
    if (disposed) return;
    try {
      if (!source.isConnected) throw new Error("Vùng nguồn đã bị tháo khỏi trang");
      const walker = collectWithWalker();
      const iterator = collectWithIterator();
      const same = walker.length === iterator.length &&
        walker.every((text, index) => text === iterator[index]);
      const snapshot = {
        noteExcluded: note.hasAttribute("data-scan-exclude"),
        optionalHidden: optional.hidden,
        same,
        walker,
        iterator,
        segments: walker.length,
        utf16UnitsInTrimmedSegments: walker.reduce((sum, text) => sum + text.length, 0)
      };
      report.textContent = JSON.stringify(snapshot, null, 2);
      status.textContent = same
        ? `Hai cách khớp: ${walker.length} đoạn chữ.`
        : "Hai cách không khớp; kiểm tra lại dữ kiện và bộ lọc.";
    } catch (error) {
      report.textContent = "";
      status.textContent = `Không hoàn tất lượt quét: ${error.message}`;
    }
  }

  function toggleNote() {
    note.toggleAttribute("data-scan-exclude");
    scan();
  }

  function toggleHidden() {
    optional.hidden = !optional.hidden;
    scan();
  }

  elements.scan.addEventListener("click", scan);
  elements["toggle-note"].addEventListener("click", toggleNote);
  elements["toggle-hidden"].addEventListener("click", toggleHidden);
  scan();

  return function dispose() {
    if (disposed) return;
    disposed = true;
    elements.scan.removeEventListener("click", scan);
    elements["toggle-note"].removeEventListener("click", toggleNote);
    elements["toggle-hidden"].removeEventListener("click", toggleHidden);
  };
}

mountTraversalLab(document, window);
```

### Đọc kết quả bằng dữ kiện của fixture

Ban đầu `same` phải là `true`, `noteExcluded` là `true`, `optionalHidden` là `true` và hai mảng đều chứa:

```json
[
  "Học DOM",
  "Đi từng nút",
  "đúng phạm vi",
  ".",
  "Đọc",
  "có bộ lọc",
  ".",
  "Đoạn ẩn vẫn thuộc cây DOM."
]
```

Chữ được chia theo Text node, không theo câu hay từ. Dấu chấm sau `strong` là một Text node riêng và được tính thành một đoạn. Việc `.trim()` từng đoạn loại khoảng trắng biên trong **báo cáo**, không sửa dữ liệu nguồn và không giữ đủ thông tin để tái tạo chính xác khoảng cách của câu. Không lấy `walker.join("")` làm chức năng xuất văn bản hoàn chỉnh.

Nhấn “Đổi cờ loại trừ ghi chú”. Báo cáo phải có thêm `Ghi chú không đưa vào báo cáo.` tại vị trí sau dấu chấm của đoạn đầu và trước `Đọc`, thành 9 đoạn. Nhấn lại để trở về 8. Nhấn “Đổi trạng thái hidden” chỉ đổi cờ `optionalHidden`; kết quả vẫn chứa đoạn cuối. Đây là phép đối chứng tách chính sách quét khỏi trình bày, không phải lỗi bộ lọc.

### Vì sao thiết kế như vậy?

- **Cùng dữ liệu, khác cơ chế.** Walker cắt nhánh tại Element; iterator kiểm tra tổ tiên của từng Text node. So sánh hai mảng là một phép kiểm tra cho hợp đồng của ví dụ, không biến hai API thành tương đương trong mọi chương trình.
- **Gốc và phần xuất tách biệt.** `report` và `status` ở ngoài `source`, nên việc ghi báo cáo không tự sinh thêm nội dung cho lượt quét tiếp theo. Mã kiểm tra ranh giới này trước khi gắn handler.
- **Mỗi lần đọc có con trỏ mới.** Nút thay đổi cây xong mới gọi `scan()`. Không giữ walker cũ rồi hy vọng vị trí trước đó có cùng ý nghĩa sau mọi thao tác.
- **Chỉ trả primitive vào snapshot.** Hai mảng giữ chuỗi đã đọc, không giữ Text node. Đổi chữ nguồn về sau không âm thầm thay dữ liệu của báo cáo cũ; lần quét mới sẽ tạo báo cáo mới.
- **Không diễn giải dữ liệu thành HTML.** Kết quả JSON được ghi qua `textContent`. Mục tiêu là quan sát dữ liệu chứ không tạo markup từ chữ thu thập.

Giới hạn 100 đoạn là quy tắc của bản thử nghiệm, không phải giới hạn của DOM. Nó chặn báo cáo vượt ý định của ví dụ; nó không bảo đảm thời gian xử lý tối đa vì cây có thể có nhiều node bị bỏ qua. Với tài liệu lớn cần chính sách dung lượng, hủy công việc và lịch xử lý riêng, không chỉ tăng số này.

### Các nhánh biên để kiểm thử

Trong một bản sao, thêm `data-scan-exclude` lên chính `article#source`, rồi bấm “Quét lại”. Kết quả phải là hai mảng rỗng và `same: true`; phép kiểm tra gốc rõ ràng làm hai cách thống nhất. Bỏ thuộc tính ấy để trở lại fixture chuẩn.

Sau đó, chỉ trong bản sao, đổi `id="report"` thành tên khác rồi tải lại. Console phải báo thiếu phần tử và không gắn một phần các nút. Không mở rộng gốc sang `body` để “tìm thấy lại báo cáo”; sửa đúng hợp đồng HTML và JavaScript.

Có thể thêm 101 Text node không rỗng trực tiếp dưới nguồn sau khi đã xóa nội dung cũ trong bản sao. Khi quét, trạng thái báo vượt giới hạn và báo cáo cũ bị xóa, không hiển thị một snapshot thành công cắt dở. Khôi phục fixture ban đầu trước phép đối chứng tiếp theo.

## 6. Cây thay đổi trong lúc duyệt: chốt ý định trước khi sửa

Traverser không phải bản chụp bất biến của tài liệu. Xóa, chèn hay chuyển node trong callback khiến suy luận khó kiểm chứng; filter tốt nên chỉ đọc dữ kiện và trả quyết định. Đặc biệt, không gọi lại phương thức duyệt của **chính** traverser từ bên trong filter của nó: DOM có cơ chế chặn việc lọc đệ quy và có thể ném `InvalidStateError`.

Nếu công việc cần thay một nhóm node đã chọn lúc bắt đầu, tách hai lượt: đọc danh sách tham chiếu trước, sau đó sửa. Ví dụ dưới đây chỉ thay Text node được chọn từ `#sample`, không giữ filter vừa quyết định vừa đụng cấu trúc:

```js
const root = document.getElementById("sample");
if (!root) throw new Error("Thiếu #sample");

const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
  acceptNode(node) {
    return node.data.trim() === ""
      ? NodeFilter.FILTER_SKIP
      : NodeFilter.FILTER_ACCEPT;
  }
});

const selected = [];
let node;
while ((node = walker.nextNode()) !== null) selected.push(node);

for (const text of selected) {
  if (root.contains(text)) text.data = text.data.toUpperCase();
}
```

Đoạn này không có chính sách loại `data-scan-exclude`; đừng lấy nó thay nguyên bộ lọc ở sản phẩm mẫu. Mỗi ví dụ phải giữ đúng điều kiện của nó. `selected` chụp **thành viên tham chiếu**, không đóng băng dữ liệu của Text node. Nếu cần lưu chữ trước khi đổi, chụp thêm `{ node, before: node.data }`.

NodeIterator có quy tắc điều chỉnh vị trí khi node bị tháo; TreeWalker không tự bảo đảm biến `currentNode` luôn còn trong gốc ban đầu nếu ứng dụng thay cây. Không diễn giải việc có API xử lý mutation thành lời hứa rằng mọi vòng lặp sửa cây đều sẽ đúng nghiệp vụ. Khi dữ liệu được thay bởi tương tác riêng, như sản phẩm mẫu, tạo traverser mới và đối chiếu đầu ra sẽ dễ kiểm soát hơn.

Nếu lượt đọc bị chia qua các tác vụ bất đồng bộ, phải coi việc cây đổi giữa hai lượt là một trường hợp thiết kế thực sự. Có thể hủy kết quả cũ bằng phiên bản dữ liệu hoặc quét lại từ fixture mới. Bài này dùng lượt đọc đồng bộ trên cây nhỏ; nó không triển khai bộ quét nền cho toàn bộ ứng dụng.

## 7. Giữ ranh giới tài liệu và tách truy vấn khỏi khả năng nhìn thấy

Một lượt TreeWalker hoặc NodeIterator trên Element không tự vào tài liệu của iframe, ShadowRoot của một host hay phần `template.content` tách riêng. Nếu ứng dụng có quyền và cần quét các gốc ấy, phải chọn từng root rõ ràng và nêu quy tắc gộp kết quả. Đừng gọi một báo cáo của light DOM là “toàn bộ chữ của giao diện”.

Tương tự, Text node dưới `display: none`, dưới `hidden` hoặc trong một nhánh không xuất hiện theo cách người đọc mong muốn vẫn có thể được truy vấn. Để xuất nội dung cho người dùng, cần đặc tả riêng về xuống dòng, khoảng trắng, control, nội dung thay thế và ngữ nghĩa. Lọc `node.data.trim()` chỉ trả lời câu hỏi rất nhỏ: chuỗi của Text node có thứ gì ngoài khoảng trắng theo phép kiểm tra đó hay không.

Nếu vấn đề chỉ là tìm vài Element theo một selector ổn định, `querySelectorAll()` có thể dễ đọc hơn. Chọn traverser khi quy tắc cần loại node, thứ tự bước, hoặc cắt nhánh; không dùng chúng chỉ để làm một truy vấn CSS trông phức tạp hơn. Chỉ so hiệu năng sau khi hai cách thực sự làm cùng công việc trên cùng dữ liệu; không suy “TreeWalker luôn nhanh” từ việc ít dòng được đưa vào báo cáo.

## Lỗi thường gặp và cách sửa

Mỗi lượt chẩn đoán cần ghi gốc, mask, quy tắc filter và thao tác điều hướng. Thử một thay đổi trên fixture sạch, không dùng số dòng log trong callback thay cho đầu ra của bộ quét.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Dùng `SHOW_TEXT` nhưng chờ callback gặp `aside` để cắt nhánh. | Mask bỏ Element trước callback, nên nhánh có chữ B vẫn được duyệt. | Dùng `SHOW_ELEMENT \| SHOW_TEXT` rồi `REJECT` Element bị loại, hoặc kiểm tra tổ tiên của từng Text node; fixture mục 1 phải còn A và C. |
| Trả `FILTER_REJECT` cho `aside` của NodeIterator rồi kết luận con bị bỏ. | Với iterator, REJECT không cắt nhánh; Text bên dưới vẫn có thể được nhận. | Dùng điều kiện tổ tiên giới hạn tới gốc trên Text node; so cả mảng và thứ tự, không chỉ kiểm tra node `aside` vắng. |
| Đặt cờ trên gốc nhưng chỉ kiểm tra cờ trong filter của walker. | Lần đi xuống từ `currentNode` ban đầu không tự lọc gốc; lượt quét có thể vẫn trả hậu duệ. | Kiểm tra chính sách của gốc trước khi tạo traverser; sản phẩm mẫu phải trả hai mảng rỗng khi gốc có cờ. |
| Bấm quét lại nhưng giữ một walker đã đi tới cuối. | Con trỏ không tự quay về mốc đầu; danh sách rỗng bị báo nhầm là nguồn không có nội dung. | Tạo traverser mới trong mỗi lượt quét độc lập; hai lượt không sửa nguồn phải cho mảng bằng nhau. |
| Xóa node, ghi báo cáo hoặc gọi lại traverser ngay trong `acceptNode()`. | Bộ lọc vừa chọn vừa đổi cây làm sai hợp đồng đọc; lời gọi lọc đệ quy còn có thể ném `InvalidStateError`. | Cho filter chỉ đọc và trả hằng; thu node trước rồi sửa ở lượt sau, hoặc sửa nguồn xong mới quét mới. |
| Đặt `report` vào `source` để nhìn tất cả trong cùng một vùng. | Báo cáo vừa ghi trở thành dữ liệu của lần quét tiếp; đầu ra tự phình hoặc thay đổi không do nội dung bài. | Giữ vùng nguồn và đầu ra tách biệt, kiểm tra containment trước mount; bấm quét hai lần phải không tự tăng số đoạn. |
| Giữ mảng Text node rồi dùng nó làm bằng chứng chữ cũ bất biến. | Mảng giữ tham chiếu tới đối tượng vẫn sửa được; dữ liệu đọc lại thay đổi dù thành viên không đổi. | Chụp chuỗi hoặc record primitive tại mốc cần lưu; đối chiếu riêng thành viên node và giá trị `.data` trước/sau. |

## Bài thực hành

Dùng một bản sao mới hoặc tải lại trước mỗi bài. Fixture một dòng dưới đây áp dụng cho bài 1–3; không thêm khoảng trắng vào trong nó trước khi dự đoán. Mọi thao tác chỉ dành cho tài liệu học tập riêng.

```html
<section id="sample"><h2>A</h2><aside data-scan-exclude><p>B</p></aside><div><span>C</span></div></section>
```

1. **Đối chiếu SKIP và REJECT.** Dùng TreeWalker với mask `SHOW_ELEMENT | SHOW_TEXT`: Text không rỗng được nhận, Element thường bị SKIP. Lượt A trả REJECT cho `aside`; lượt B trả SKIP cho `aside`. Nộp hai mảng chuỗi theo thứ tự cùng một giải thích về nhánh chứa B.
2. **Sửa hợp đồng mask.** Đổi walker của bài 1 sang `SHOW_TEXT` nhưng giữ nguyên callback. Nộp mảng thu được, chỉ ra nhánh callback không chạy và viết một hàm kiểm tra tổ tiên cho chiến lược Text-only để đầu ra lại là A, C. Hợp đồng chỉ xét từ Text node lên tới chính `section#sample`, không xét `body`.
3. **Mô tả con trỏ hai chiều.** Tạo NodeIterator mới với gốc `section#sample`, mask `SHOW_ELEMENT`, không có filter. Gọi lần lượt `nextNode()`, `previousNode()`, `nextNode()`, `nextNode()` trên cùng iterator, không đổi cây. Nộp bốn tên node và vị trí trước/sau node tham chiếu sau từng lần, không dùng kết quả của iterator đã chạy ở bài khác.
4. **Kiểm chứng phạm vi cấu hình.** Dùng sản phẩm mẫu nguyên vẹn, ghi số đoạn khi mới mount. Lượt A thêm cờ `data-scan-exclude` lên `body` rồi quét lại; lượt B bỏ cờ ngoài và thêm cờ lên chính `article#source`. Nộp bảng `same`, `segments` và mảng kỳ vọng cho mỗi lượt; giải thích vì sao điều kiện ngoài gốc không tự chi phối lượt A.
5. **Thiết kế ảnh chụp giá trị.** Trong sản phẩm mẫu mới, duyệt đúng nhóm Text đã được chấp nhận, giữ một mảng node và đồng thời một mảng `.data` dạng chuỗi. Đổi Text node trong `h2` từ `Học DOM` thành `DOM nâng cao`. Nộp giá trị đầu tiên khi đọc lại mảng node, giá trị đầu tiên của mảng chuỗi cũ, và kết quả của một lần quét mới; không thay thành viên hay cấu trúc cây.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Lượt A cho `["A", "C"]`; lượt B cho `["A", "B", "C"]`. REJECT cắt nhánh `aside` của lượt đi tới, còn SKIP chỉ không trả chính Element ấy nhưng vẫn xét hậu duệ. Text B vì thế vẫn có đường đi vào kết quả của lượt B.
2. Text-only với callback cũ cho `["A", "B", "C"]`: nhánh `nodeType === ELEMENT_NODE` không được gọi cho Element. Một helper có phạm vi rõ ràng có thể viết như dưới đây, rồi dùng kết quả `true` để SKIP Text node. Nó dừng tại gốc, nên một cờ ở body không ảnh hưởng. Có thể quay về mask hỗn hợp và cắt nhánh thay cho helper, nhưng không trộn hai giải thích mà không nêu mask.

   ```js
   function excludedWithin(textNode, root) {
     let parent = textNode.parentElement;
     while (parent !== null) {
       if (parent.hasAttribute("data-scan-exclude")) return true;
       if (parent === root) return false;
       parent = parent.parentElement;
     }
     throw new Error("Text node không thuộc gốc đã chọn");
   }
   ```

3. Kết quả là `section`, `section`, `section`, `h2`. Sau lần đầu, con trỏ ở phía sau section; lần lùi đặt nó trước section; lần tiến kế lại vượt qua section; lần cuối vượt qua h2 và ở sau h2. Vị trí trước/sau thuộc mô hình iterator, không phải việc thêm hay xóa node trong DOM.
4. Mới mount và lượt A đều có `same: true`, `segments: 8` và đúng mảng tám chuỗi ở mục 5. Walker chỉ đi trong gốc; helper của iterator dừng tại source trước khi xét body. Lượt B có `same: true`, `segments: 0`, hai mảng `[]` vì cả hai đường đều kiểm tra cờ của chính gốc trước khi duyệt. Đây là kết quả rỗng hợp lệ, không phải một lượt lỗi bị cắt dở.
5. Mảng node đọc lại cho `.data` đầu là `DOM nâng cao`; mảng chuỗi cũ vẫn có `Học DOM`. Lần quét mới vẫn có 8 đoạn, nhưng chuỗi đầu là `DOM nâng cao`; các đoạn còn lại giữ nguyên. Mảng node không chụp bản sao node, còn chuỗi primitive đã lấy ra không tự được viết lại khi node nguồn đổi dữ liệu. Nếu mục tiêu là giữ chữ nguyên vẹn thì chụp `.data`, không `.trim()`, và ghi rõ hợp đồng này khác báo cáo đã trim của sản phẩm mẫu.

</details>

## Câu hỏi tự kiểm tra

Trả lời bằng một điều kiện hoặc kết quả quan sát được, không chỉ nhớ tên API.

1. Vì sao không nên truyền `Node.TEXT_NODE` vào vị trí `whatToShow` dù tên hằng có chữ TEXT? Cần dùng hằng nào để chọn chỉ Text node?
2. Nếu một `div` bị filter SKIP, `walker.firstChild()` có bắt buộc bằng `walker.currentNode.firstChild` đã đọc trước khi di chuyển không? Vì sao cần phân biệt góc nhìn đã lọc với cây vật lý?
3. Điều gì có thể xảy ra khi `acceptNode()` gọi một bước duyệt khác của chính traverser, và vì sao ghi nhận thêm log không sửa được thiết kế ấy?
4. Trong sản phẩm mẫu, bỏ `hidden` của đoạn cuối mà số đoạn không thay đổi có phải lỗi không? Đầu ra này chứng minh và không chứng minh điều gì?
5. Vì sao giới hạn 100 đoạn được nhận không phải giới hạn thời gian chạy của bộ quét? Nêu một dạng cây vẫn có thể đòi hỏi xét nhiều node.
6. Vì sao nối tất cả đoạn đã trim bằng chuỗi rỗng không phải một thuật toán xuất văn bản hay xác nhận accessibility của trang?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `nodeType` là mã loại, còn `whatToShow` là tập bit lựa chọn. Dùng `NodeFilter.SHOW_TEXT`; dùng phép OR giữa các `SHOW_*` nếu có nhiều loại. Việc hai hằng tình cờ cùng là số nguyên không tạo ra cùng hợp đồng.
2. Không. TreeWalker có thể đi qua lớp vỏ SKIP để trả một node sâu hơn được chấp nhận; thuộc tính `firstChild` trên node DOM chỉ trả con trực tiếp vật lý. Khi cần sửa quan hệ cha–con, hãy đọc lại `parentNode`/`childNodes` của đúng node, không giả định một bước điều hướng lọc là một cạnh DOM.
3. Nếu lời gọi bước duyệt đi vào quá trình lọc lại khi filter còn hoạt động, DOM có thể ném `InvalidStateError`. Log chỉ ghi triệu chứng, không tách được hai lượt điều khiển con trỏ. Giữ callback thuần đọc, để vòng lặp ngoài sở hữu việc tiến, lùi và xử lý node.
4. Không. Quy tắc này nhận Text node theo cây và cờ loại trừ riêng, nên thay hidden không đổi thành viên. Kết quả chứng minh dữ liệu của node vẫn được bộ quét chọn, không chứng minh người dùng nhìn thấy chữ hoặc công nghệ hỗ trợ trình bày nó.
5. Giới hạn đếm đầu ra chứ không đếm mọi node đã đi qua hay thời gian callback. Một cây rất nhiều Element bị SKIP, Text toàn khoảng trắng hoặc nhánh mà iterator phải kiểm tra tổ tiên vẫn tốn công dù cuối cùng nhận ít đoạn. Tài liệu lớn cần ràng buộc và cơ chế hủy riêng theo yêu cầu thực tế.
6. Trim loại khoảng trắng biên của từng Text node; nối rỗng có thể ghép hai từ hoặc làm mất dấu xuống dòng có ý nghĩa. Văn bản trình bày còn phụ thuộc cấu trúc, CSS, control và nội dung thay thế; ngữ nghĩa accessibility có quy tắc riêng. Bộ quét này chỉ báo những đoạn dữ liệu theo hợp đồng nhỏ đã nêu.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ gốc thuộc tài liệu nào, có gồm chính gốc hay chỉ hậu duệ và quét trong một lượt cây ổn định.
- [ ] Mask dùng các hằng `SHOW_*`, có Element khi cần cắt nhánh tại Element và không đọc API sai loại node.
- [ ] Bộ lọc trả đúng hằng ACCEPT, SKIP hoặc REJECT theo API, không dựa vào truthiness.
- [ ] Có ca kiểm thử SKIP và REJECT trên cùng cây con để xác nhận khác biệt giữa hai traverser.
- [ ] Chính sách loại gốc được kiểm tra rõ ràng; trường hợp gốc bị loại cho đầu ra rỗng nhất quán.
- [ ] Callback không đổi cấu trúc, không ghi báo cáo và không gọi lọc đệ quy qua chính traverser.
- [ ] Vùng đầu ra nằm ngoài nguồn; quét lại hai lần khi nguồn không đổi không tự tăng số đoạn.
- [ ] Mỗi lượt đọc độc lập tạo con trỏ mới, và phân biệt mảng node với snapshot chuỗi đã đọc.
- [ ] Ca thiếu phần tử, nguồn bị tháo hoặc quá 100 đoạn không công bố snapshot thành công cắt dở.
- [ ] Báo cáo không gắn nhãn “văn bản nhìn thấy” hay “accessible” chỉ dựa vào việc Text node được nhận.

## Ghi nhớ

Thiết kế bộ duyệt bắt đầu từ hợp đồng: gốc nào, loại node nào, điều kiện nào loại cả nhánh và kết quả có gồm gốc hay không. Sau đó mới chọn TreeWalker hoặc NodeIterator. Giữ bộ lọc không gây tác dụng phụ, tách việc đọc khỏi thay đổi cấu trúc và kiểm chứng thứ tự bằng một fixture đủ nhỏ để dự đoán được.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Traversal](https://dom.spec.whatwg.org/#traversal) — nguồn chuẩn để tra filtering, bitmask, con trỏ và thuật toán điều hướng.
- [WHATWG DOM Standard: TreeWalker](https://dom.spec.whatwg.org/#interface-treewalker) — tra `currentNode`, `nextNode` và các phép đi trong cây đã lọc.
- [WHATWG DOM Standard: NodeIterator](https://dom.spec.whatwg.org/#interface-nodeiterator) — tra con trỏ tham chiếu và quy tắc khi node bị tháo.
- [MDN: Document.createTreeWalker()](https://developer.mozilla.org/en-US/docs/Web/API/Document/createTreeWalker) — đối chiếu chữ ký API và ý nghĩa ba giá trị lọc.
- [MDN: Document.createNodeIterator()](https://developer.mozilla.org/en-US/docs/Web/API/Document/createNodeIterator) — đối chiếu mask, callback và khác biệt của REJECT/SKIP so với TreeWalker.
- [MDN: TreeWalker](https://developer.mozilla.org/en-US/docs/Web/API/TreeWalker) và [MDN: NodeIterator](https://developer.mozilla.org/en-US/docs/Web/API/NodeIterator) — tra thuộc tính, phương thức, trạng thái con trỏ và ý nghĩa hiện tại của `detach()`.
