# Cây DOM, loại node và quan hệ cha con

> **Trọng tâm:** Đọc cây DOM theo loại node và quan hệ cha–con thực tế, không theo số thẻ hay vị trí nhìn thấy. **Nguyên tắc cốt lõi:** xác định gốc quan sát, phân biệt con trực tiếp với hậu duệ và kiểm tra định danh node trước khi kết luận một thao tác đã tạo, di chuyển hay tháo nội dung.

## Mục tiêu học tập

- Vẽ cây con từ một fixture HTML cụ thể và phân loại Element, Text, Comment.
- Chọn `childNodes` hoặc `children` theo việc cần mọi node hay chỉ phần tử con trực tiếp.
- Giải thích kết quả khác nhau của `parentNode`, `parentElement` và `isConnected`.
- Kiểm chứng rằng di chuyển node đổi quan hệ cha nhưng giữ định danh đối tượng.
- Thiết kế phép kiểm tra cây có xét khoảng trắng, tập sống và node đã rời tài liệu.

Một thẻ HTML trên màn hình không đại diện cho toàn bộ cây mà JavaScript đang làm việc. Giữa hai phần tử có thể có node văn bản chứa dấu xuống dòng; một chú thích không được vẽ nhưng vẫn có vị trí trong cây. Một biến giữ phần tử đã tháo khỏi trang vẫn trỏ đến một đối tượng hợp lệ, chỉ là đối tượng ấy không còn nối với tài liệu đang hiển thị.

Trong module JavaScript Browser Platform, mô hình cây giúp chọn đúng phần tử, cập nhật giao diện mà không làm mất cấu trúc và giải thích kết quả kiểm thử. Bài này tập trung vào quan hệ cấu trúc: node nào là cha trực tiếp, node nào là hậu duệ, loại dữ liệu nào đang được đọc và điều gì thay đổi khi một node được di chuyển. Các đoạn HTML và dữ liệu bên dưới là ví dụ học tập, không phải nội dung của một hệ thống thật.

## 1. Đọc DOM như một cây đối tượng có thứ tự

Hãy bắt đầu với đoạn HTML nhỏ:

```html
<section id="lesson"><h2>DOM</h2><p>Học <strong>quan hệ</strong> trong cây.</p><!-- ghi chú --></section>
```

Cách biểu diễn hữu ích khi phân tích là:

```mermaid
flowchart TD
    S["Element: section#lesson"] --> H["Element: h2"]
    S --> P["Element: p"]
    S --> C["Comment: ghi chú"]
    H --> TH["Text: DOM"]
    P --> TL["Text: Học"]
    P --> E["Element: strong"]
    P --> TR["Text: trong cây."]
    E --> TE["Text: quan hệ"]
```

Đây là bản vẽ cho đúng đoạn nguồn gọn ở trên. Nếu thêm dấu xuống dòng và khoảng trắng giữa các phần tử, cây có thể có thêm Text node. Vì vậy, khi kiểm chứng một con số về node, phải dùng cùng đầu vào, không lấy con số của bản HTML một dòng áp vào bản đã định dạng lại.

Với cây mẫu:

- `section` là cha trực tiếp của `h2`, `p` và comment.
- `strong` là con trực tiếp của `p`, đồng thời là hậu duệ của `section`.
- `h2` và `p` là hai anh em vì có cùng cha trực tiếp.
- Text `"quan hệ"` là con của `strong`, không phải con trực tiếp của `p`.
- Khi duyệt trước node cha rồi lần lượt các cây con từ trái sang phải, ta đi theo thứ tự cây, không theo vị trí CSS trên màn hình.

DOM Standard định nghĩa cây bằng quan hệ cha, tập con có thứ tự và các quan hệ tổ tiên, hậu duệ, anh em. Dùng các khái niệm ấy để phân biệt *trực tiếp* với *nằm đâu đó bên trong*, thay vì gọi chung tất cả là “con”. [DOM Standard: Trees](https://dom.spec.whatwg.org/#trees).

Một node trong cây có tối đa một cha trực tiếp. Không thể đặt cùng một đối tượng node ở hai nhánh cùng lúc; cũng không thể nối một tổ tiên vào bên dưới chính hậu duệ của nó để tạo vòng. Cây DOM vì thế không phải một đồ thị tùy ý mà mọi đối tượng có thể liên kết làm con lẫn nhau.

## 2. Node rộng hơn Element

`Node` là giao diện nền cho nhiều loại đối tượng DOM. `Element` là loại thường tương ứng với phần tử như `p`, `button` hay `svg`. Không phải mọi Node đều có `tagName`, `classList` hay thuộc tính `style` của phần tử.

| Loại thường gặp | `nodeType` | Ý nghĩa trong bài thử |
| --- | ---: | --- |
| Element | `Node.ELEMENT_NODE` = 1 | Phần tử `section`, `h2`, `p`, `strong` |
| Text | `Node.TEXT_NODE` = 3 | Chữ và cả khoảng trắng trong cây |
| Comment | `Node.COMMENT_NODE` = 8 | Nội dung nằm trong `<!-- -->` |
| Document | `Node.DOCUMENT_NODE` = 9 | Tài liệu mà `document` đại diện |
| DocumentType | `Node.DOCUMENT_TYPE_NODE` = 10 | Khai báo doctype của tài liệu |
| DocumentFragment | `Node.DOCUMENT_FRAGMENT_NODE` = 11 | Một gốc chứa node, có thể chưa gắn vào tài liệu |

Bảng chỉ chọn các loại cần cho bài học, không phải toàn bộ các giá trị của DOM. `nodeType` nhận diện loại node; `nodeName` cung cấp tên phụ thuộc loại, chẳng hạn `#text` hoặc `#comment`. Không dùng việc văn bản có rỗng hay không để đoán loại node. [MDN: Node.nodeType](https://developer.mozilla.org/en-US/docs/Web/API/Node/nodeType).

Một đoạn kiểm tra không giả định đầu vào luôn là Element:

```js
function brief(node) {
  if (node === null) return "null";
  if (node.nodeType === Node.ELEMENT_NODE) {
    return `<${node.localName}>`;
  }
  if (node.nodeType === Node.TEXT_NODE) {
    return `Text ${JSON.stringify(node.data)}`;
  }
  if (node.nodeType === Node.COMMENT_NODE) {
    return `Comment ${JSON.stringify(node.data)}`;
  }
  return `${node.nodeName}, type=${node.nodeType}`;
}
```

`JSON.stringify()` làm lộ ký tự xuống dòng và dấu cách ở đầu/cuối để người học quan sát dữ liệu. Nó không biến node thành HTML và không được dùng để xác định loại node.

Thuộc tính HTML không phải node con trong `childNodes`. `id="lesson"` gắn với Element; không có một nhánh con `id` nằm giữa `h2` và `p`. Đối tượng Attr tồn tại trong DOM API nhưng không tham gia cây node như một con của phần tử. Khi vẽ cây bài này, ghi id trong nhãn phần tử là đủ, không cộng thuộc tính vào tổng số node của cây con.

## 3. Document không đồng nhất với phần tử html

Trong tài liệu HTML thông thường, `document` là đối tượng Document; `document.documentElement` là phần tử gốc `html`. Chúng là hai node khác nhau. `document.body` là phần tử `body`, nằm bên dưới `html`, chứ không phải chính Document.

Trong Console của một trang HTML đã tải, có thể kiểm tra:

```js
console.log(document.nodeType === Node.DOCUMENT_NODE);
console.log(document.documentElement.nodeType === Node.ELEMENT_NODE);
console.log(document.documentElement.parentNode === document);
console.log(document.documentElement.parentElement === null);
console.log(document.parentNode === null);
```

Dòng thứ tư không mâu thuẫn với dòng thứ ba: cha của `html` là Document, nhưng Document không phải Element. `parentNode` trả node cha nói chung, còn `parentElement` chỉ trả cha nếu đó là Element; nếu không, kết quả là `null`. Document và DocumentFragment không có cha trong cây node. [MDN: Node.parentNode](https://developer.mozilla.org/en-US/docs/Web/API/Node/parentNode).

Khi kiểm thử một hàm nhận “gốc”, hãy nói rõ hàm nhận Document, Element hay DocumentFragment. Một hàm dùng `root.style` sẽ không phù hợp với mọi gốc dù mọi gốc ấy đều có thể là Node. Ngược lại, một hàm chỉ cần duyệt `childNodes` không nhất thiết phải buộc đầu vào là `body`.

Cũng đừng suy cây đang hoạt động từ chuỗi nguồn theo cách đếm thẻ. Bộ phân tích HTML áp dụng quy tắc dựng cây; có thể tạo các phần tử ngầm định, chẳng hạn `tbody` trong một bảng thích hợp. DevTools Elements cho thấy cây hiện tại sau parse và sau sửa đổi của mã; View Source cho biết đầu vào của lần tải, không phải một ảnh chụp đồng bộ với mọi thay đổi về sau. [HTML Standard: Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html).

## 4. Chọn tập node trực tiếp hay chỉ các phần tử

Hai câu hỏi sau khác nhau:

1. Node nào là con trực tiếp của đoạn văn?
2. Phần tử nào là con trực tiếp của đoạn văn?

Với `p` trong mẫu một dòng, câu thứ nhất có ba câu trả lời: Text, `strong`, Text. Câu thứ hai chỉ có `strong`.

| Cần quan sát | API phù hợp | Lưu ý |
| --- | --- | --- |
| Mọi node con trực tiếp | `childNodes` | Có thể có Text và Comment |
| Các phần tử con trực tiếp | `children` | Bỏ Text và Comment |
| Node con đầu | `firstChild` | Có thể là khoảng trắng |
| Phần tử con đầu | `firstElementChild` | Không tính node văn bản |
| Node anh em tiếp theo | `nextSibling` | Có thể là Text hoặc Comment |
| Phần tử anh em tiếp theo | `nextElementSibling` | Chỉ xét Element |

`childNodes` trả NodeList sống của các con trực tiếp. Định dạng khoảng trắng trong HTML có thể làm `firstChild` là một Text node, nên đừng gọi API của Element trên nó khi chưa kiểm tra loại. [MDN: Node.childNodes](https://developer.mozilla.org/en-US/docs/Web/API/Node/childNodes).

`children` là HTMLCollection sống chỉ chứa Element con trực tiếp. Nó không tự trở thành danh sách mọi phần tử ở mọi độ sâu. Nếu muốn tìm mọi phần tử phù hợp bên trong, đó là bài toán truy vấn hậu duệ khác với việc đọc `children`. [MDN: Element.children](https://developer.mozilla.org/en-US/docs/Web/API/Element/children).

Ví dụ đọc một ảnh chụp các con của `p` để in bảng:

```js
const paragraph = document.querySelector("#lesson > p");
if (paragraph === null) {
  console.error("Không tìm thấy đoạn văn trong khối bài học.");
} else {
  console.table(Array.from(paragraph.childNodes, (node, index) => ({
    index,
    type: node.nodeType,
    name: node.nodeName,
    data: node.nodeType === Node.TEXT_NODE ? node.data : ""
  })));
  console.log("Element con trực tiếp:", paragraph.children.length);
}
```

Ở đây `Array.from()` chốt thành viên của mảng tại thời điểm chạy, nhưng không sao chép các node. Nếu một node trong mảng được di chuyển sau đó, mảng vẫn giữ tham chiếu đến chính đối tượng đã di chuyển. “Mảng tĩnh” không có nghĩa “bản sao cây bất biến”.

Vì các tập sống có thể thay đổi khi sửa cây, một vòng lặp vừa tăng chỉ số vừa xóa phần tử có nguy cơ bỏ sót thành viên dồn về trước. Trong bài thử cần xử lý đúng tập ban đầu, hãy chụp mảng trước; trong bài cần xử lý cho tới khi cha không còn con, hãy viết điều kiện vòng lặp theo chính mục tiêu ấy. Không chọn mẹo vòng lặp trước rồi mới đoán mục tiêu dữ liệu.

## 5. Di chuyển, tháo và nối lại là thay đổi quan hệ

Giả sử `strong` đang nằm trong `p`, còn `aside` là vùng đặt tạm. Khi gọi `aside.appendChild(strong)`, trình duyệt di chuyển cùng node đó sang cha mới. Không cần tháo nó trước. Node không bị nhân đôi và biến `strong` vẫn trỏ đến cùng đối tượng. [MDN: Node.appendChild()](https://developer.mozilla.org/en-US/docs/Web/API/Node/appendChild).

Từ mô hình này có thể xây phép kiểm thử rõ ràng:

```js
const before = strong;
aside.appendChild(strong);
console.assert(strong === before, "Vẫn phải là cùng đối tượng");
console.assert(strong.parentNode === aside, "Cha trực tiếp đã đổi");
console.assert(!paragraph.contains(strong), "Không còn nằm trong đoạn văn");
console.assert(strong.isConnected, "Vẫn nối với tài liệu nếu aside đang trong trang");
```

Đây là đoạn minh họa dùng các biến Element đã được xác minh, không phải mã có thể dán độc lập vào mọi trang.

Nếu dùng `strong.remove()`, quan hệ với cha bị cắt. Biến `strong` không tự biến thành `null`. Nó có thể vẫn giữ Text node con và có thể được chèn lại. `isConnected` cho biết node đang nối trực tiếp hoặc gián tiếp với Document; nó không cho biết phần tử có đang nhìn thấy, có kích thước hay có đang nằm trong viewport. [MDN: Node.isConnected](https://developer.mozilla.org/en-US/docs/Web/API/Node/isConnected).

Điều này quan trọng khi ứng dụng thay toàn bộ khối giao diện: biến cũ có thể hợp lệ về mặt đối tượng nhưng không còn là phần tử đang xuất hiện. Trước khi cập nhật một tham chiếu giữ lâu, hãy kiểm tra nó vẫn thuộc đúng vùng quản lý, không chỉ kiểm tra `if (node)`.

## 6. Ví dụ hoàn chỉnh: bảng quan sát cây và chuyển node

Tạo hai file dưới đây trong cùng một thư mục thử nghiệm, phục vụ bằng máy chủ HTTP tĩnh của môi trường phát triển. Ví dụ không gọi API, không cần thư viện và không gửi dữ liệu ra ngoài. Dùng đúng nội dung ban đầu để đối chiếu số node; sau đó mới thử thay định dạng HTML.

`index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát cây DOM</title>
  <script src="app.js" defer></script>
</head>
<body>
  <h1>Quan sát cây DOM</h1>
  <section id="demo"><h2>Cây bài học</h2><p id="sentence">Học <strong id="term">quan hệ</strong> cùng DOM.</p><!-- ghi chú học tập --><aside id="parking">Vùng đặt tạm: </aside></section>
  <p>
    <button id="move" type="button">Chuyển từ khóa</button>
    <button id="restore" type="button">Trả về đoạn văn</button>
    <button id="refresh" type="button">Đọc lại cây</button>
  </p>
  <p id="status" role="status"></p>
  <h2>Bản đọc cây</h2>
  <pre id="tree"></pre>
</body>
</html>
```

`app.js`:

```js
(() => {
  "use strict";

  const ids = ["demo", "sentence", "term", "parking", "move", "restore", "refresh", "status", "tree"];
  const refs = Object.fromEntries(ids.map((id) => [id, document.getElementById(id)]));
  const missing = ids.filter((id) => refs[id] === null);
  if (missing.length > 0) {
    console.error(`Thiếu phần tử bắt buộc: ${missing.join(", ")}`);
    return;
  }

  const { demo, sentence, term, parking, move, restore, refresh, status, tree } = refs;
  if (sentence.parentNode !== demo || term.parentNode !== sentence || parking.parentNode !== demo) {
    console.error("Cấu trúc mẫu không đúng: kiểm tra quan hệ cha trực tiếp.");
    status.textContent = "Không thể khởi tạo vì cấu trúc mẫu đã thay đổi.";
    return;
  }

  const originalNext = term.nextSibling;

  function describe(node) {
    switch (node.nodeType) {
      case Node.ELEMENT_NODE:
        return `<${node.localName}${node.id ? `#${node.id}` : ""}>`;
      case Node.TEXT_NODE:
        return `Text ${JSON.stringify(node.data)}`;
      case Node.COMMENT_NODE:
        return `Comment ${JSON.stringify(node.data)}`;
      default:
        return `${node.nodeName} type=${node.nodeType}`;
    }
  }

  function readTree(root) {
    const lines = [];
    const counts = { element: 0, text: 0, comment: 0, other: 0 };
    const stack = [{ node: root, depth: 0 }];

    while (stack.length > 0) {
      const { node, depth } = stack.pop();
      const key = node.nodeType === Node.ELEMENT_NODE ? "element"
        : node.nodeType === Node.TEXT_NODE ? "text"
        : node.nodeType === Node.COMMENT_NODE ? "comment" : "other";
      counts[key] += 1;
      lines.push(`${"  ".repeat(depth)}${describe(node)}`);

      const children = Array.from(node.childNodes);
      for (let index = children.length - 1; index >= 0; index -= 1) {
        stack.push({ node: children[index], depth: depth + 1 });
      }
    }
    return { lines, counts };
  }

  function render(message) {
    const report = readTree(demo);
    const relations = {
      parentOfTerm: describe(term.parentNode),
      sentenceHasTerm: sentence.contains(term),
      demoHasTerm: demo.contains(term),
      connected: term.isConnected,
      sentenceChildNodes: sentence.childNodes.length,
      sentenceElementChildren: sentence.children.length,
      countsIncludingDemo: report.counts
    };
    tree.textContent = `${report.lines.join("\n")}\n\n${JSON.stringify(relations, null, 2)}`;
    status.textContent = message;
  }

  move.addEventListener("click", () => {
    parking.appendChild(term);
    render("Đã chuyển cùng node strong sang vùng đặt tạm.");
  });

  restore.addEventListener("click", () => {
    if (originalNext !== null && originalNext.parentNode === sentence) {
      sentence.insertBefore(term, originalNext);
      render("Đã trả node strong về trước node kế tiếp ban đầu.");
    } else {
      sentence.appendChild(term);
      render("Mốc cũ không còn; đã đặt node strong ở cuối đoạn văn.");
    }
  });

  refresh.addEventListener("click", () => render("Đã đọc lại cấu trúc hiện tại."));
  render("Sẵn sàng: hãy so sánh quan hệ trước và sau khi chuyển.");
})();
```

### Cách chạy và kết quả cần đối chiếu

Mở `index.html` qua HTTP, mở Console và xem vùng “Bản đọc cây”. Với đúng dòng `section` ở mẫu, các tổng bao gồm chính `section#demo` là **5 Element, 5 Text, 1 Comment, 0 loại khác**. Kiểm tra bằng cách đếm trên bản đọc, không dựa vào số dòng hiển thị của trang.

Ở trạng thái đầu:

- `parentOfTerm` là `<p#sentence>`.
- `sentenceHasTerm`, `demoHasTerm`, `connected` đều là `true`.
- `sentenceChildNodes` là 3; `sentenceElementChildren` là 1.

Bấm “Chuyển từ khóa”. Từ `quan hệ` rời đoạn văn và xuất hiện ở vùng đặt tạm. Cha trực tiếp là `<aside#parking>`, `sentenceHasTerm` thành `false`; hai giá trị `demoHasTerm` và `connected` vẫn `true`. Đoạn văn còn hai Text node riêng, nên `sentenceChildNodes` là 2 và `sentenceElementChildren` là 0. Không có thao tác chuẩn hóa gộp Text node trong chương trình.

Tổng loại node của cây con vẫn giữ nguyên vì thao tác chỉ đổi cạnh cha–con, không thêm hoặc xóa node. Bấm “Trả về đoạn văn”, `strong` được đặt trước Text node `" cùng DOM."`; câu trở lại đúng thứ tự. Bấm chuyển hoặc trả nhiều lần không tạo nhiều bản `strong` vì mã luôn dùng cùng một tham chiếu.

### Vì sao tổ chức chương trình theo cách này?

1. **Giới hạn gốc quan sát.** Chỉ duyệt `demo`, không duyệt `document` rồi đồng thời ghi báo cáo vào một node trong chính cây đang duyệt. Vùng báo cáo nằm ngoài `demo`, nên đọc và hiển thị không làm thay đổi tổng của cây mẫu.
2. **Giữ loại node trong kết quả.** Không loại Text rỗng hoặc comment cho bảng “đẹp hơn”. Mục tiêu là giải thích cấu trúc thật; `JSON.stringify(node.data)` giúp người học nhìn được khoảng trắng.
3. **Duyệt theo thứ tự tường minh.** Stack là LIFO, nên thêm các con theo thứ tự ngược để khi lấy ra vẫn đi từ con đầu tới con cuối. Bộ đếm bao gồm node gốc; nhãn `countsIncludingDemo` nói rõ quy ước.
4. **Lưu node mốc thay vì lưu chỉ số.** `originalNext` chỉ đến Text node nằm sau `strong`. Chỉ số có thể thay đổi khi chuyển node; tham chiếu mốc cho biết vị trí muốn khôi phục. Nếu mốc không còn thuộc đoạn văn, mã không truyền một node lạ vào `insertBefore`.
5. **Chỉ ghi văn bản vào báo cáo.** `textContent` hiển thị nhãn `<p#sentence>` như chữ, không biến nhãn thành phần tử mới. Vì vậy báo cáo không cần ghép HTML.

### Thử các trường hợp biên có kiểm soát

Trong một bản sao, đổi `id="term"` thành `id="word"` mà không sửa JavaScript. Sau khi tải lại, Console phải chỉ rõ thiếu `term`, không có các handler được đăng ký một phần. Đây là lỗi hợp đồng giữa HTML và mã, không phải một vấn đề thời gian cần sửa bằng timer.

Với bản đúng, bấm “Chuyển từ khóa”, rồi ở Console tháo đúng node mốc của bản mẫu:

```js
const sentenceForTest = document.getElementById("sentence");
const trailingText = sentenceForTest.lastChild;
if (trailingText && trailingText.nodeType === Node.TEXT_NODE) {
  trailingText.remove();
}
```

Bấm “Trả về đoạn văn”. Chương trình báo dùng nhánh đặt cuối đoạn, không ném `NotFoundError`. Kết quả không còn giống câu ban đầu vì người kiểm thử chủ động xóa dữ liệu; tải lại trang để phục hồi fixture trước lượt thử khác. Khả năng không ném lỗi không đồng nghĩa đã khôi phục được dữ liệu không còn tồn tại.

Cuối cùng, chỉ thêm dấu xuống dòng bên trong `section`, không sửa logic. Số Element không đổi nhưng số hoặc nội dung Text node có thể đổi. Đây là lý do kiểm thử giao diện thường cần khẳng định quan hệ quan trọng thay vì áp một tổng Text node cho mọi cách định dạng nguồn.

## Lỗi thường gặp và cách sửa

Đừng bắt đầu bằng việc đổi selector ngẫu nhiên. Ghi lại năm dữ kiện: URL trang, thời điểm đọc, node gốc, API dùng để đọc và việc có mã sửa cây giữa hai lần quan sát hay không.

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Gọi `firstChild.classList.add()` rồi gặp lỗi dù có phần tử con. | `firstChild` có thể là Text chứa khoảng trắng; API của Element không dùng được cho mọi Node. | Nếu mục tiêu là phần tử, dùng `firstElementChild` và kiểm tra `null`; nếu cần mọi node, rẽ nhánh theo `nodeType`. |
| Dùng `children.length` để báo tổng mọi node con. | Tập này bỏ Text và Comment, nên báo cáo thiếu thành viên. | Dùng `childNodes.length` cho mọi con trực tiếp; in cả hai tổng để chứng minh khác biệt trên cùng fixture. |
| Tìm một phần tử nhìn thấy trong `parent.children` rồi kết luận DOM bị mất nó. | Nó có thể là hậu duệ sâu hơn chứ không có cùng cha trực tiếp. | So sánh `target.parentNode === parent` riêng với `parent.contains(target)`; vẽ nhánh trung gian nếu hai kết quả khác nhau. |
| Dùng `appendChild(existingNode)` rồi chờ cả hai vùng giữ một bản. | API di chuyển cùng đối tượng; cha cũ không còn chứa node đó. | Chọn rõ di chuyển hay tạo bản độc lập; với di chuyển, kiểm tra `===`, cha mới và vùng cũ. Không dùng văn bản giống nhau để chứng minh định danh. |
| Chỉ kiểm tra `if (node)` trước khi sửa vùng giao diện đang hiển thị. | Biến có thể giữ node đã tháo hoặc node thuộc vùng khác; sửa đối tượng không cập nhật vùng mong muốn. | Kiểm tra node thuộc gốc quản lý và trạng thái nối với Document tại thời điểm dùng; truy vấn lại khi ứng dụng đã thay vùng đó. |
| Xóa phần tử theo chỉ số tăng dần trong một `children` sống. | Khi thành viên đầu bị xóa, thành viên sau dồn chỉ số; vòng lặp có thể bỏ qua nó. | Chụp `Array.from(parent.children)` nếu muốn xử lý tập ban đầu, hoặc lặp `while (parent.firstElementChild)` nếu mục tiêu là xóa tới khi hết phần tử con. |
| Cố định số Text node từ bản HTML gọn rồi áp vào bản đã thụt dòng. | Parser có thể giữ khoảng trắng thành Text node; tổng hoặc dữ liệu không còn khớp fixture. | Ghi rõ nguồn thử; xem `nodeType` và `JSON.stringify(node.data)`. Khi whitespace không phải hợp đồng, kiểm tra quan hệ quan trọng thay vì tổng Text tuyệt đối. |

DevTools có thể giữ đối tượng để mở xem về sau, lúc cây đã thay đổi. Khi cần bằng chứng tại thời điểm thao tác, in các giá trị nguyên thủy hoặc chuỗi báo cáo như chương trình mẫu thay vì chỉ `console.log(element)` rồi giả định nội dung mở ra muộn là ảnh chụp ban đầu.

Một cây DOM cũng không phải cây bố cục hoặc cây truy cập trợ năng. CSS có thể làm một phần tử không hiển thị mà không tháo node; bố trí lưới có thể đổi vị trí nhìn thấy mà không đổi `parentNode`. Khi cần kiểm thử “có trong DOM”, “đang hiển thị” và “đọc được bởi công nghệ hỗ trợ”, viết ba điều kiện riêng.

Phạm vi duyệt ở bài này là các cạnh `childNodes`. Nó không tự đi vào tài liệu của iframe, nội dung `template.content` hay shadow root của một Web Component. Những cấu trúc ấy cần lựa chọn gốc riêng; đừng coi việc không thấy chúng trong kết quả là bằng chứng chúng không tồn tại.

## Bài thực hành

Làm mỗi bài trên một fixture hoặc bản sao riêng. Các chuỗi HTML dưới đây được viết trên một dòng, không thêm khoảng trắng bên trong trước khi dự đoán.

1. **Lập bảng cây.** Với `<p id="a">A<em>B</em>C</p>`, vẽ cây con gồm mọi Node; ghi `p.childNodes.length`, `p.children.length`, cha của Text `"B"` và tổng Element/Text tính cả gốc `p`.
2. **Thêm node không hiển thị.** Đổi fixture thành `<p id="a">A<em>B</em><!-- note -->C</p>`. Nộp hai số con trực tiếp, loại của `em.nextSibling`, tổng Comment trong cây con và giải thích tại sao chữ nhìn thấy không cần đổi.
3. **Cây rời và định danh.** Tạo `div` A, `div` B và `span` T, đặt văn bản của T là `"DOM"`. Gắn T vào A nhưng chưa chèn A hoặc B vào Document. Giữ `saved = T`, chuyển T sang B, rồi nối B vào `document.body` của trang thử đã sẵn sàng. Nộp bảng trước chuyển, sau chuyển, sau nối: cha T, `A.contains(T)`, `T === saved`, `T.isConnected`.
4. **Thiết kế phép xóa đúng tập.** Trong một khối riêng có `<ul id="tasks"><li>A</li><li>B</li><li>C</li></ul>`, cần xóa cả ba `li` ban đầu. Chỉ ra vì sao vòng `for` tăng chỉ số trên `tasks.children` có thể để sót B; đưa hai cách sửa, một cách chốt tập ban đầu và một cách dựa vào điều kiện hết phần tử con. Với mỗi cách, nêu phép kiểm tra kết quả và giới hạn nếu có mã khác chèn thêm node giữa lượt xử lý.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Cây có gốc `p`, ba con theo thứ tự Text `"A"`, Element `em`, Text `"C"`; `em` chứa Text `"B"`. Vì vậy hai số con trực tiếp là **3** và **1**; cha Text `"B"` là `em`. Tính cả gốc có **2 Element, 3 Text**. Text trong `em` là hậu duệ của `p`, không được cộng vào số con trực tiếp của `p`.
2. `childNodes.length` là **4**, `children.length` là **1**; `em.nextSibling.nodeType` là **8**, tức Comment. Có **1 Comment**. Chú thích không đóng góp chữ hiển thị thông thường nhưng vẫn là thành viên của cây; Text `"C"` vẫn tồn tại phía sau nó.
3. Trước chuyển: cha là A, A chứa T, định danh giữ nguyên, chưa nối Document. Sau chuyển: cha là B, A không chứa T, định danh vẫn giữ nguyên, chưa nối Document. Sau nối B: cha vẫn B, A vẫn không chứa T, định danh giữ nguyên, `isConnected` thành `true`. Append không nhân bản T; nối một tổ tiên với Document làm T được nối gián tiếp.
4. Sau khi xóa A ở chỉ số 0, tập sống trở thành `[B, C]`; tăng lên chỉ số 1 sẽ xử lý C và để lại B. Cách thứ nhất là `Array.from(tasks.children).forEach((item) => item.remove())`: nó xử lý ba đối tượng đã chốt. Cách thứ hai là `while (tasks.firstElementChild) tasks.firstElementChild.remove()`: nó xét lại phần tử đầu cho tới khi hết. Với fixture không bị sửa bởi mã khác, `tasks.children.length === 0` là kiểm tra kết quả; có thể kiểm tra thêm cả ba tham chiếu cũ không còn thuộc `tasks`. Nếu mã khác chèn node giữa lượt xử lý, cách chụp mảng không hứa xóa node mới; cách `while` cũng lấy node mới và cần bảo đảm việc chèn không diễn ra vô hạn. Hợp đồng “tập ban đầu” và “mọi phần tử tới khi rỗng” phải được chọn rõ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `document.documentElement.parentNode === document` có thể đúng trong khi `parentElement === null` cũng đúng?
2. Một biến giữ Text node có dữ liệu là dấu xuống dòng. Dữ liệu “không thấy chữ” có làm nó không còn là Node không? Thuộc tính nào xác định loại của nó?
3. Sau `other.appendChild(item)`, `item === saved` là `true`. Điều đó chứng minh gì và chưa chứng minh gì về việc `item` đang nối tới Document?
4. `Array.from(box.childNodes)` có đóng băng dữ liệu và vị trí của các node đã chụp không? Điều gì xảy ra với mảng khi một node được di chuyển?
5. Một phần tử có `isConnected === true` nhưng bị CSS che đi. Có mâu thuẫn không; cần tách những điều kiện kiểm thử nào?
6. Hàm chỉ đi theo `childNodes` không thấy nội dung iframe hoặc `template.content`. Có thể kết luận chúng không tồn tại không, và cần thay đổi gì trong mô hình gốc quan sát?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Cha trực tiếp là một Document, không phải Element. `parentNode` trả mọi loại node cha hợp lệ, còn `parentElement` lọc riêng loại Element nên trả `null`.
2. Không. Khoảng trắng vẫn là dữ liệu của Text node. Dùng `nodeType === Node.TEXT_NODE` để phân loại, rồi dùng chuỗi dữ liệu để quan sát ký tự; không phân loại bằng việc chữ có nhìn thấy hay không.
3. Nó chứng minh tham chiếu vẫn là cùng đối tượng trước và sau thao tác. Nếu `other` nằm trong cây rời thì `item` vẫn chưa nối Document; cần kiểm tra trạng thái của cây đích hoặc đọc `isConnected`.
4. Không. Mảng chốt danh sách tham chiếu và thứ tự thành viên tại lúc tạo, không tạo bản sao node. Node di chuyển vẫn là đối tượng ấy trong mảng; thuộc tính cha và dữ liệu có thể thay đổi.
5. Không mâu thuẫn: nối tới tài liệu khác với được vẽ hoặc nằm trong viewport. Tách kiểm tra cấu trúc DOM, điều kiện hiển thị và điều kiện truy cập trợ năng theo yêu cầu của tính năng.
6. Không. Tài liệu iframe, fragment của template và shadow root là những gốc cần lựa chọn riêng, không tự trở thành nhánh đi qua của phép duyệt `childNodes` trên phần tử chứa chúng. Xác định những gốc nào thuộc phạm vi kiểm tra rồi duyệt từng gốc theo hợp đồng.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ node gốc được duyệt và tổng có bao gồm chính gốc hay không.
- [ ] Dùng cùng fixture HTML khi đối chiếu các tổng Text và Comment.
- [ ] Phân biệt số con trực tiếp với tổng hậu duệ ở mọi nhãn báo cáo.
- [ ] Chỉ gọi API của Element sau khi đã xác định đầu vào là Element thích hợp.
- [ ] Đối chiếu `parentNode` và `parentElement` khi cha không phải Element.
- [ ] Chọn rõ tập sống hay mảng chụp trước khi vừa duyệt vừa sửa cây.
- [ ] Kiểm tra định danh và cha cũ/cha mới sau thao tác di chuyển node.
- [ ] Thử nhánh thiếu phần tử bắt buộc và xác nhận không đăng ký handler dở dang.
- [ ] Thử trường hợp node mốc đã bị tháo, đối chiếu thông báo và vị trí trả về.
- [ ] Tách điều kiện còn nối Document khỏi điều kiện nhìn thấy hoặc nằm trong viewport.

## Ghi nhớ

Trước khi sửa DOM trong một tính năng thực tế, hãy tự nói thành câu: “Mình sẽ sửa loại node nào, có cha trực tiếp nào, nằm dưới gốc quản lý nào và muốn giữ lại quan hệ gì?”. Một câu trả lời cụ thể thường chỉ ra phép khẳng định cần viết trong kiểm thử tốt hơn việc đếm tất cả các thẻ.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Trees](https://dom.spec.whatwg.org/#trees) — định nghĩa thứ tự cây, cha, con, tổ tiên, hậu duệ và anh em.
- [WHATWG HTML Standard: Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html) — tra cách parser dựng cây và xử lý cấu trúc HTML, thay vì suy DOM bằng cách đếm thẻ nguồn.
- [MDN: Node.nodeType](https://developer.mozilla.org/en-US/docs/Web/API/Node/nodeType) — tra mã loại node và các hằng đặt tên.
- [MDN: Node.childNodes](https://developer.mozilla.org/en-US/docs/Web/API/Node/childNodes) và [Element.children](https://developer.mozilla.org/en-US/docs/Web/API/Element/children) — đối chiếu mọi node con với chỉ Element con và tính sống của tập kết quả.
- [MDN: Node.parentNode](https://developer.mozilla.org/en-US/docs/Web/API/Node/parentNode) — phân biệt cha là Node với cha là Element và các trường hợp `null`.
- [MDN: Node.appendChild()](https://developer.mozilla.org/en-US/docs/Web/API/Node/appendChild) và [Node.isConnected](https://developer.mozilla.org/en-US/docs/Web/API/Node/isConnected) — kiểm chứng di chuyển cùng node và trạng thái nối với tài liệu.
