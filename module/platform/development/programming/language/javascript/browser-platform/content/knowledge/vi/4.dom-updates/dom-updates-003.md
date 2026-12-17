# Thay thế, di chuyển và xóa node trong cây DOM

> **Trọng tâm:** Chọn rõ giữ đối tượng, tạo bản mới hay tháo tạm trước khi thay đổi cây DOM. Nguyên tắc cốt lõi là xác minh cha trực tiếp và mốc còn hợp lệ tại lúc thực hiện, rồi đối chiếu riêng danh tính, dữ liệu và chính sách hoàn tác.

## Mục tiêu học tập

- Phân biệt di chuyển, thay thế và tháo bằng phép so sánh đối tượng cùng quan hệ cha–con.
- Chọn đúng `insertBefore()`, `replaceChild()`, `replaceWith()` hoặc `removeChild()` theo ý định cập nhật.
- Thiết kế Undo một lần có mốc kế tiếp, mốc trước và nhánh đặt cuối khi các mốc không còn phù hợp.
- Kiểm chứng riêng việc giữ ghi chú, listener, focus và tham chiếu khi node đổi vị trí hoặc bị thay mới.
- Xử lý biên danh sách rỗng, mất quyền sở hữu và nhóm công việc thay đổi mà không sửa nhầm node.

Một bảng bài học có thể cần đưa một hàng lên trên, dựng lại hàng ấy từ dữ liệu mới hoặc tạm lấy nó khỏi danh sách. Ba thao tác đều làm giao diện đổi, nhưng chúng trả lời ba câu hỏi khác nhau: **node nào còn là cùng một đối tượng, node nào thuộc cha nào và trạng thái nào cần được giữ**. Nhầm ba việc này dễ làm mất bản đang nhập, cập nhật nhầm một tham chiếu cũ hoặc hoàn tác về một vị trí không còn hợp lệ.

Bài này thuộc chương **Cập nhật DOM** của nền tảng JavaScript trong trình duyệt. Phạm vi là cây DOM của một tài liệu HTML: sửa thứ tự, thay một node, tháo node và nối lại có kiểm soát. Ví dụ chỉ dùng dữ liệu học tập trong bộ nhớ, không gọi API, không lưu tệp và không thay đổi dữ liệu trên máy chủ.

## 1. Chốt danh tính và quan hệ trước khi chọn phương thức

Hãy tách bốn thông tin khi quan sát một node:

| Thông tin | Câu hỏi cần trả lời | Bằng chứng phù hợp |
| --- | --- | --- |
| Danh tính đối tượng | Có còn đúng đối tượng JavaScript trước đó? | So sánh `before === after` |
| Quan hệ trực tiếp | Node đang là con của vùng nào? | `node.parentNode`, `node.parentElement` |
| Thuộc cây tài liệu đang nối | Node có đang connected không? | `node.isConnected` |
| Dữ liệu nghiệp vụ | Hàng đại diện bài học nào? | Khóa do ứng dụng quản lý, chẳng hạn `data-key` đã kiểm tra |

Một khóa `event` xuất hiện trên hai node ở hai thời điểm không làm hai node thành một. Một biến còn giữ được node cũng không chứng minh node ấy còn nằm trong danh sách. Ngược lại, di chuyển đúng node hiện có không cần tạo đối tượng mới chỉ vì vị trí của nó đổi.

Ví dụ sau tự dựng fixture để không phụ thuộc trang đang mở. Chạy trong Console của một tài liệu HTML thử nghiệm:

```js
const board = document.createElement("ol");
const first = document.createElement("li");
const second = document.createElement("li");
first.textContent = "DOM";
second.textContent = "Sự kiện";
board.append(first, second);
document.body.append(board);

const saved = second;
board.insertBefore(second, first);

console.log(saved === board.firstElementChild); // true
console.log(saved.parentNode === board);        // true
console.log(board.children.length);             // 2

board.remove(); // kết thúc riêng thí nghiệm này
```

Đầu ra không có hai bản “Sự kiện”. `insertBefore()` chuyển node đã có từ vị trí cũ sang vị trí mới; đối số mốc là con trực tiếp của cha đích, hoặc `null` để đặt cuối. Xem [MDN: Node.insertBefore()](https://developer.mozilla.org/en-US/docs/Web/API/Node/insertBefore).

Từ đây có thể dùng một quy tắc chọn thao tác:

- **Đổi chỗ và giữ hàng hiện có:** đưa chính node ấy vào vị trí mới.
- **Bỏ hàng cũ và dựng một hàng mới:** tạo node thay thế rồi thay đúng vị trí.
- **Không hiển thị hàng trong cây hiện tại:** tháo node; quyết định riêng có giữ tham chiếu để hoàn tác hay không.
- **Chỉ đổi chữ hoặc một trạng thái nhỏ:** sửa đúng Text, property hoặc attribute cần thiết; không mặc định phải thay cả hàng.

Đây là quyết định của ứng dụng. DOM không tự biết “cập nhật bài học” nghĩa là giữ hay bỏ bản ghi chú mà người học đang sửa.

Sơ đồ sau tách quyết định của ứng dụng khỏi thao tác DOM cụ thể. Mỗi nhánh vẫn cần kiểm tra quan hệ cây ở thời điểm lệnh chạy; tên bài hoặc ID cũ không thay cho điều kiện ấy.

```mermaid
flowchart TD
    Intent["Xác định trạng thái cần giữ"] --> Kind{"Ý định của lệnh?"}
    Kind -->|Di chuyển| Same["Giữ đúng node đang có"]
    Same --> Parent["Kiểm tra cha đích và mốc chèn"]
    Parent --> Move["Chèn node vào vị trí mới"]
    Kind -->|Thay mới| Build["Dựng node mới từ model đã chọn"]
    Build --> Own["Xác nhận node cũ là con trực tiếp"]
    Own --> Replace["Thay và cập nhật tham chiếu lựa chọn"]
    Kind -->|Tháo tạm| Save["Giữ node cùng mốc kế tiếp và mốc trước"]
    Save --> Remove["Tháo khỏi cha đang sở hữu"]
    Remove --> Undo{"Có yêu cầu Undo hợp lệ?"}
    Undo -->|Có| Restore["Chọn mốc còn thuộc cha hoặc đặt cuối"]
    Restore --> Move
    Move --> Check["Đối chiếu danh tính, ghi chú và đầu ra"]
    Replace --> Check
    Undo -->|Không| Check
```

## 2. Di chuyển là đổi quan hệ của chính node đang có

### Đổi thứ tự trong cùng cha

Với danh sách `A, B, C`, đưa C lên đầu bằng `list.insertBefore(c, a)`. Đưa A xuống cuối bằng `list.append(a)`. Không cần gọi `remove()` trước: một bước tháo thủ công tạo thêm trạng thái trung gian và làm việc giữ mốc khó hơn.

Khi dịch hàng xuống một vị trí, cần suy theo vị trí sau khi chèn, không theo tên biến “next”:

```js
function moveOneStep(list, row, direction) {
  if (row.parentNode !== list) {
    throw new Error("Hàng không còn thuộc danh sách này.");
  }

  if (direction === "up") {
    const previous = row.previousElementSibling;
    if (!previous) return false;
    list.insertBefore(row, previous);
    return true;
  }

  if (direction === "down") {
    const next = row.nextElementSibling;
    if (!next) return false;
    list.insertBefore(row, next.nextSibling);
    return true;
  }

  throw new Error("Hướng di chuyển không hợp lệ.");
}
```

Với `A, B, C`, muốn đưa B xuống sau C thì mốc chèn là node **sau C**, có thể là `null`. `insertBefore(b, c)` vẫn đặt B trước C nên không tạo kết quả mong đợi. Trong một cây có whitespace hoặc comment, `nextElementSibling` chọn hàng Element, còn `next.nextSibling` giữ điểm chèn thực trong dãy Node.

Hàm trên giả định các phần tử anh em của hàng là các hàng được phép đổi thứ tự. Khi một vùng còn có phần tử thông báo hoặc nhóm con, cần bổ sung hợp đồng chọn hàng; đừng vô tình dùng “phần tử kế tiếp” thay cho “bài học kế tiếp”.

### Đưa node sang một cha khác

Đưa một thẻ từ bảng nháp sang bảng đã chọn vẫn là di chuyển nếu truyền cùng đối tượng. Node không được tồn tại đồng thời dưới cả hai cha. Nếu yêu cầu là hiển thị hai bản độc lập, đó là một bài toán dựng hoặc sao chép khác; không thể đạt bằng hai lần append cùng một node.

Một ví dụ tự chứa:

```js
const draft = document.createElement("section");
const chosen = document.createElement("section");
const card = document.createElement("article");
card.textContent = "Bài thực hành DOM";
draft.append(card);

const before = card;
chosen.append(card);

console.log(draft.childElementCount);          // 0
console.log(chosen.firstElementChild === before); // true
console.log(card.parentNode === chosen);       // true
```

Cả hai section trong ví dụ đang tách rời nên `card.isConnected` vẫn là `false`. Thuộc cha `chosen` và connected với tài liệu là hai phép kiểm tra độc lập. Chỉ khi nối một tổ tiên của cây này vào tài liệu thì connectivity mới thay đổi tương ứng.

### Giữ node không có nghĩa giữ mọi trạng thái của trình duyệt

Giá trị đang giữ trong một input vẫn thuộc input ấy khi di chuyển đúng đối tượng. Tuy vậy, không nên hứa rằng cơ chế tháo rồi chèn sẽ giữ mọi trạng thái như focus, animation hoặc ngữ cảnh iframe. `moveBefore()` là API có hợp đồng giữ trạng thái riêng và các điều kiện sử dụng riêng; nếu chọn nó cho sản phẩm, phải kiểm tra hỗ trợ và điều kiện của môi trường đích. Bài mẫu bên dưới dùng `insertBefore()` với các hàng đơn giản, không xem nó là một cách thay thế có cùng mọi bảo đảm. Tra [MDN: Element.moveBefore()](https://developer.mozilla.org/en-US/docs/Web/API/Element/moveBefore).

## 3. Thay thế: cùng khóa dữ liệu chưa chắc cùng đối tượng DOM

### Cách gọi từ cha và cách gọi từ node cũ

| Mục đích | Cách gọi | Giá trị trả về cần nhớ |
| --- | --- | --- |
| Thay một con trực tiếp từ cha đã biết | `parent.replaceChild(newNode, oldNode)` | Chính `oldNode` đã bị thay |
| Thay tại vị trí node đang có cha | `oldElement.replaceWith(newNode)` | `undefined` |
| Thay bằng nhiều node hoặc văn bản | `oldElement.replaceWith(nodeA, " — ", nodeB)` | `undefined` |

Với `replaceChild`, thứ tự đối số là **mới trước, cũ sau**. Cha phải thực sự sở hữu con cũ; không chọn một tổ tiên bất kỳ để gọi. Xem [MDN: Node.replaceChild()](https://developer.mozilla.org/en-US/docs/Web/API/Node/replaceChild).

`replaceWith()` nhận chuỗi như nội dung Text, không như HTML. Nếu node đang không có cha, việc gọi phương thức này không đưa node thay thế vào một cây khác. Vì vậy, “không có exception” chưa đủ để kết luận hàng đang hiển thị đã được thay. Xem [MDN: Element.replaceWith()](https://developer.mozilla.org/en-US/docs/Web/API/Element/replaceWith).

```js
const list = document.createElement("ol");
const oldRow = document.createElement("li");
oldRow.dataset.key = "dom";
oldRow.textContent = "Bản cũ";
list.append(oldRow);

const newRow = document.createElement("li");
newRow.dataset.key = "dom";
newRow.textContent = "Bản mới";

const removed = list.replaceChild(newRow, oldRow);
console.log(removed === oldRow);               // true
console.log(oldRow.parentNode === null);       // true
console.log(list.firstElementChild === newRow); // true
console.log(newRow === oldRow);                // false
```

Các dòng log chỉ nói về hai đối tượng và quan hệ hiện tại. Chúng không khẳng định rằng “bản cũ” đã biến mất khỏi bộ nhớ: biến `oldRow` và `removed` vẫn giữ tham chiếu.

### Chọn rõ cách xử lý trạng thái cũ

Giả sử một hàng có input ghi chú với nội dung chưa lưu. Nếu dựng hàng mới từ dữ liệu khởi tạo, input mới không tự thừa hưởng nội dung đang nhập của input cũ. Ứng dụng cần chọn một trong những hợp đồng:

1. Không thay hàng; chỉ sửa phần dữ liệu đã đổi.
2. Đọc bản đang sửa thành model, xác thực model rồi dựng hàng mới theo model ấy.
3. Chủ động thay bằng bản mới và thông báo rằng bản chưa lưu sẽ bị bỏ.

Bài mẫu chọn phương án 3 cho nút thay thế, thể hiện ngay trên nhãn. Không nên thêm một lời hứa “giữ nguyên dữ liệu” khi mã chỉ giữ `data-key`. Cũng không nên tự sao chép tất cả property hoặc attribute: nhiều trạng thái là kết quả của tương tác, không phải cấu hình cần chép nguyên.

Nếu chỉ đổi nhãn của hàng, thường việc giữ `row` rồi cập nhật riêng `heading.textContent` dễ kiểm soát hơn thay toàn bộ cây con. Thay lớn hơn nhu cầu làm tăng số tham chiếu cần xem lại.

## 4. Tháo node và hoàn tác là hai trách nhiệm riêng

`element.remove()` tháo phần tử khỏi cha hiện tại, trả `undefined` và không làm gì thêm khi phần tử đã không có cha. Trước khi dùng nó để xóa một bài của widget, vẫn nên xác nhận phần tử thuộc widget đó. Xem [MDN: Element.remove()](https://developer.mozilla.org/en-US/docs/Web/API/Element/remove).

`parent.removeChild(child)` yêu cầu quan hệ trực tiếp đúng và trả lại node đã tháo. Node đó có thể nối lại sau; listener gắn với chính nó không tự bị xóa chỉ vì thao tác này. Xem [MDN: Node.removeChild()](https://developer.mozilla.org/en-US/docs/Web/API/Node/removeChild).

Tuy nhiên, “có thể nối lại” chưa phải một thiết kế Undo. Trước khi tháo cần chốt:

- Giữ đúng đối tượng hay chỉ giữ dữ liệu để dựng lại?
- Khôi phục về một chỉ số cũ, trước một node mốc, hay cuối danh sách?
- Nếu node mốc đã đổi cha thì làm gì?
- Có bao nhiêu lượt được hoàn tác và lúc nào bỏ tham chiếu tạm?

Một bản ghi phục hồi theo mốc có thể giữ `{ node, next, previous }` ngay trước khi tháo. Khi khôi phục, ưu tiên mốc kế tiếp còn trực tiếp thuộc danh sách; nếu không, thử mốc trước; cuối cùng mới dùng chính sách đặt cuối. Đó là quy tắc do ứng dụng định nghĩa, không phải DOM tự lưu lịch sử.

Không đồng nhất các hành động sau:

| Hành động | Cây DOM của phần tử | Điều cần quản lý riêng |
| --- | --- | --- |
| Đặt `hidden` | Node vẫn còn trong cây | Cơ chế trình bày và khả năng tương tác phù hợp |
| `remove()` | Node không còn dưới cha cũ | Tham chiếu, vị trí phục hồi và công việc nền |
| Ghi `textContent = ""` lên vùng chứa | Các con của vùng bị thay | Listener/tham chiếu và control bị mất khỏi vùng |
| Xóa bản ghi ở dịch vụ | Là một thay đổi dữ liệu bên ngoài | Yêu cầu mạng, lỗi, xác nhận và khả năng hoàn tác của dịch vụ |

Bài này không thực hiện hành động cuối. Xóa một hàng thử nghiệm trên màn hình không cho phép kết luận một bản ghi đã được xóa khỏi nguồn dữ liệu thật.

## 5. Sản phẩm mẫu: bảng đổi thứ tự, thay hàng và hoàn tác lần tháo cuối

### Dữ kiện và hợp đồng của bản thử nghiệm

Tạo **hai tệp** dưới đây trong một thư mục học tập riêng và phục vụ bằng máy chủ HTTP tĩnh của môi trường phát triển. Ví dụ có ba bài: DOM, Sự kiện, Biểu mẫu. Mỗi hàng có khóa bài, một số instance để quan sát danh tính và input ghi chú.

Các thao tác được tách rõ:

- Chọn hàng rồi dịch lên/xuống: giữ chính node và bản ghi chú đang nhập.
- Thay bằng bản mới: giữ khóa bài nhưng tạo instance mới và lấy ghi chú ban đầu; không có Undo cho thao tác này.
- Tháo hàng: giữ đúng node cùng hai mốc để hoàn tác **duy nhất lần tháo cuối**.
- Khôi phục ban đầu: dựng mới cả ba hàng, xóa lượt Undo và bỏ các bản đang nhập.

Đây là dữ liệu thử nghiệm, không phải màn hình biên tập dữ liệu thật. Việc bỏ trạng thái trong ví dụ là có chủ đích và phải được ghi rõ trong sản phẩm tương tự.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thay, chuyển và tháo node</title>
  <script src="app.js" defer></script>
  <style>
    body { font: 1rem/1.5 system-ui; max-width: 58rem; margin: 2rem auto; padding: 0 1rem; }
    .toolbar { display: flex; flex-wrap: wrap; gap: .5rem; }
    li { border: 1px solid #777; margin: 1rem 0; padding: 1rem; }
    li[aria-current="true"] { border: 3px solid #164da4; }
    label { display: block; }
    input { display: block; max-width: 100%; width: 30rem; }
    pre { overflow: auto; background: #eee; padding: 1rem; }
  </style>
</head>
<body>
  <main>
    <h1>Quan sát danh tính của hàng</h1>
    <p>Ghi chú chỉ ở trang đang mở. Thay bản mới và khôi phục ban đầu sẽ bỏ bản chưa lưu.</p>
    <div class="toolbar" aria-label="Lệnh cho hàng đang chọn">
      <button id="up" type="button">Dịch lên</button>
      <button id="down" type="button">Dịch xuống</button>
      <button id="replace" type="button">Thay bản mới: bỏ ghi chú chưa lưu</button>
      <button id="remove" type="button">Tháo hàng</button>
      <button id="undo" type="button">Hoàn tác lần tháo cuối</button>
      <button id="reset" type="button">Khôi phục ban đầu: bỏ bản chưa lưu</button>
    </div>
    <p id="status" role="status"></p>
    <ol id="lessons" aria-label="Kế hoạch học"></ol>
    <h2>Ảnh chụp trạng thái tại lần thao tác gần nhất</h2>
    <p>Bấm chọn lại một hàng để chụp phần ghi chú vừa nhập.</p>
    <pre id="report"></pre>
  </main>
</body>
</html>
```

File `app.js`:

```js
"use strict";

function mountLessonBoard(doc) {
  const ids = ["lessons", "up", "down", "replace", "remove", "undo", "reset", "status", "report"];
  const ui = Object.fromEntries(ids.map((id) => [id, doc.getElementById(id)]));
  const missing = ids.filter((id) => !ui[id]);
  if (missing.length) {
    throw new Error(`Thiếu phần tử: ${missing.join(", ")}`);
  }
  if (ui.lessons.localName !== "ol") {
    throw new Error("lessons phải là ol.");
  }
  for (const id of ["up", "down", "replace", "remove", "undo", "reset"]) {
    if (ui[id].localName !== "button" || ui[id].type !== "button") {
      throw new Error(`${id} phải là button có type=button.`);
    }
  }

  const list = ui.lessons;
  const seeds = [
    { key: "dom", title: "DOM", note: "Ôn quan hệ cha con" },
    { key: "event", title: "Sự kiện", note: "Ôn listener" },
    { key: "form", title: "Biểu mẫu", note: "Ôn validation" }
  ];
  const seedByKey = new Map(seeds.map((item) => [item.key, item]));
  const controller = new AbortController();
  let nextInstance = 1;
  let selected = null;
  let removed = null;
  let disposed = false;

  function createRow(item) {
    const row = doc.createElement("li");
    const instance = String(nextInstance++);
    row.dataset.key = item.key;
    row.dataset.instance = instance;

    const heading = doc.createElement("h2");
    heading.textContent = item.title;
    const identity = doc.createElement("p");
    identity.textContent = `Khóa ${item.key}; instance ${instance}`;
    const label = doc.createElement("label");
    const input = doc.createElement("input");
    input.id = `note-${instance}`;
    input.type = "text";
    input.maxLength = 120;
    input.value = item.note;
    label.htmlFor = input.id;
    label.textContent = "Ghi chú chưa lưu";

    const choose = doc.createElement("button");
    choose.type = "button";
    choose.dataset.action = "choose";
    choose.textContent = `Chọn ${item.title}`;
    row.append(heading, identity, label, input, choose);
    return row;
  }

  function ownedSelection() {
    if (selected && selected.parentNode !== list) selected = null;
    return selected;
  }

  function snapshot() {
    const current = ownedSelection();
    return {
      rows: Array.from(list.children, (row) => ({
        key: row.dataset.key,
        instance: row.dataset.instance,
        note: row.querySelector("input").value
      })),
      selected: current ? current.dataset.key : null,
      selectedInstance: current ? current.dataset.instance : null,
      undoKey: removed ? removed.node.dataset.key : null
    };
  }

  function render(message) {
    const row = ownedSelection();
    for (const item of list.children) {
      const active = item === row;
      item.setAttribute("aria-current", String(active));
      item.querySelector("button").setAttribute("aria-pressed", String(active));
    }
    ui.up.disabled = !row || !row.previousElementSibling;
    ui.down.disabled = !row || !row.nextElementSibling;
    ui.replace.disabled = !row;
    ui.remove.disabled = !row;
    ui.undo.disabled = !removed;
    ui.status.textContent = message;
    ui.report.textContent = JSON.stringify(snapshot(), null, 2);
  }

  function focusSelection() {
    const row = ownedSelection();
    if (row) row.querySelector("button").focus();
    else if (removed) ui.undo.focus();
    else ui.reset.focus();
  }

  function move(direction) {
    const row = ownedSelection();
    if (!row) return render("Không có hàng hợp lệ để chuyển.");
    const neighbor = direction === "up"
      ? row.previousElementSibling
      : row.nextElementSibling;
    if (!neighbor) return render("Đã ở biên; không đổi cây.");
    const reference = direction === "up" ? neighbor : neighbor.nextSibling;
    list.insertBefore(row, reference);
    render(`Đã chuyển ${row.dataset.key}; giữ instance và ghi chú.`);
  }

  function replaceSelected() {
    const oldRow = ownedSelection();
    if (!oldRow) return render("Không có hàng hợp lệ để thay.");
    const data = seedByKey.get(oldRow.dataset.key);
    if (!data) return render("Khóa bài không thuộc dữ liệu của bảng.");
    const fresh = createRow(data);
    list.replaceChild(fresh, oldRow);
    selected = fresh;
    render(`Đã thay ${data.key}: bản mới dùng ghi chú ban đầu.`);
    focusSelection();
  }

  function removeSelected() {
    const row = ownedSelection();
    if (!row) return render("Không có hàng hợp lệ để tháo.");
    const nextChoice = row.nextElementSibling || row.previousElementSibling;
    const entry = {
      node: row,
      next: row.nextSibling,
      previous: row.previousSibling
    };
    list.removeChild(row);
    removed = entry;
    selected = nextChoice;
    render(`Đã tháo ${row.dataset.key}; chỉ giữ lần tháo này để hoàn tác.`);
    focusSelection();
  }

  function undoRemove() {
    if (!removed) return render("Không có lần tháo để hoàn tác.");
    const entry = removed;
    if (entry.node.parentNode !== null) {
      return render("Node tạm đã có cha; từ chối tự lấy khỏi vùng khác.");
    }
    let reference = null;
    if (entry.next && entry.next.parentNode === list) {
      reference = entry.next;
    } else if (entry.previous && entry.previous.parentNode === list) {
      reference = entry.previous.nextSibling;
    }
    list.insertBefore(entry.node, reference);
    selected = entry.node;
    removed = null;
    render("Đã nối lại đúng node theo mốc còn hợp lệ; không dựng bản sao.");
    focusSelection();
  }

  function reset() {
    const fragment = doc.createDocumentFragment();
    for (const item of seeds) fragment.append(createRow(item));
    list.replaceChildren(fragment);
    selected = list.firstElementChild;
    removed = null;
    render("Đã tạo ba instance mới từ dữ kiện ban đầu.");
  }

  function onChoose(event) {
    const target = event.target;
    if (!target || target.nodeType !== 1) return;
    const button = target.closest("button[data-action='choose']");
    if (!button) return;
    const row = button.closest("li");
    if (!row || row.parentNode !== list || button.parentNode !== row) return;
    selected = row;
    render(`Đang chọn ${row.dataset.key}.`);
  }

  function listen(element, type, handler) {
    element.addEventListener(type, handler, { signal: controller.signal });
  }
  listen(list, "click", onChoose);
  listen(ui.up, "click", () => move("up"));
  listen(ui.down, "click", () => move("down"));
  listen(ui.replace, "click", replaceSelected);
  listen(ui.remove, "click", removeSelected);
  listen(ui.undo, "click", undoRemove);
  listen(ui.reset, "click", () => {
    reset();
    focusSelection();
  });
  reset();

  return {
    snapshot,
    dispose() {
      if (disposed) return;
      controller.abort();
      selected = null;
      removed = null;
      disposed = true;
    }
  };
}

const lessonApp = mountLessonBoard(document);
```

### Lần theo một lượt thao tác có đầu ra xác định

1. Mở trang, kiểm tra thứ tự `dom`, `event`, `form`; hàng DOM được chọn. Số instance đầu là 1, 2, 3 trong một lần tải mới.
2. Gõ `Bản đang nhập` vào ghi chú của Sự kiện, rồi bấm “Chọn Sự kiện”. Ảnh chụp phải có ghi chú vừa gõ, không phải chuỗi ban đầu.
3. Bấm “Dịch lên”. Thứ tự thành `event`, `dom`, `form`. Instance của Sự kiện vẫn là `2`, ghi chú vẫn là `Bản đang nhập`.
4. Bấm “Thay bản mới”. Sự kiện giữ khóa `event` nhưng chuyển sang instance `4`. Ghi chú trở lại `Ôn listener`; bản đang nhập cũ không được giữ bởi hợp đồng thay thế này.
5. Bấm “Tháo hàng”. Thứ tự còn `dom`, `form`, trường `undoKey` là `event` và hàng DOM được chọn.
6. Bấm “Dịch xuống” cho DOM. Thứ tự hiện tại thành `form`, `dom`.
7. Bấm “Hoàn tác lần tháo cuối”. Sự kiện được chèn trước mốc kế tiếp đã ghi là node DOM. Thứ tự thành `form`, `event`, `dom`, **không phải** thứ tự ở bước 4. Instance của Sự kiện vẫn `4` vì khôi phục đúng node, không tạo bản mới.

Điểm cuối chứng minh Undo theo mốc không phải Undo toàn bộ lịch sử. Bản thử nghiệm không đảo bước di chuyển mà người học đã làm sau lần tháo. Nếu yêu cầu sản phẩm là hoàn tác theo thứ tự thời gian cho nhiều loại lệnh, cần một thiết kế lịch sử khác và quản lý dữ liệu tương ứng, không chỉ thêm một biến `removed`.

### Vì sao thiết kế như vậy?

- **Chọn bằng tham chiếu, xác nhận bằng cha.** `selected` giữ đúng hàng; trước lệnh, `ownedSelection()` kiểm tra node còn là con trực tiếp. Một key hoặc `isConnected` riêng lẻ không đủ cấp quyền sửa hàng trong bảng.
- **Tạo hàng mới trước khi thay.** Cây thay thế được dựng từ dữ kiện đã biết rồi mới thay vị trí. Không tháo hàng cũ trước chỉ để bắt đầu dựng hàng mới.
- **Khóa dữ liệu tách instance.** `data-key` nói bài nào; `data-instance` giúp quan sát lần tạo. Số instance không được dùng như dữ liệu lưu trữ lâu dài và không bị tái sử dụng khi reset.
- **Hành vi chọn được quản lý ở danh sách ổn định.** Listener của `ol` vẫn xử lý nút trong hàng mới qua sự kiện nổi bọt. Điều này không có nghĩa listener của hàng cũ được chuyển sang hàng mới.
- **Focus có chính sách tường minh.** Sau thay/tháo/hoàn tác, mã chọn điểm tiếp theo có thể dùng bàn phím. Sau dịch lên/xuống từ toolbar, nó không tự kéo focus về input. Cần kiểm thử Tab, Enter, Space và thứ tự đọc trên trình duyệt mục tiêu.

### Những nhánh biên cần thử riêng

Tháo cả ba hàng liên tiếp: bảng rỗng, các lệnh cho hàng bị khóa, Undo vẫn dùng được cho **hàng tháo gần nhất**. Hoàn tác một lần chỉ trả lại một hàng. Những lần tháo trước không được giữ bởi bản thử nghiệm.

Trong một bản sao, đổi `id="report"` thành tên khác rồi tải lại. Khởi tạo phải báo thiếu report, không đăng ký một phần các handler rồi chờ đến lần bấm mới hỏng. Khôi phục id trước lượt thử tiếp theo.

Để kiểm tra mất quyền sở hữu, ở bản thử nghiệm giữ hàng đang chọn trong Console rồi đưa nó sang một vùng khác bằng mã. Lệnh tiếp theo phải phát hiện nó không còn trực tiếp thuộc `lessons`, không âm thầm kéo nó về. Đây là thử nghiệm về hợp đồng cây của ví dụ, không phải một cơ chế chống mã khác cùng trang cố tình sửa giao diện.

## 6. Vòng đời, sự kiện và công việc nền không đi theo một quy tắc duy nhất

Một listener gắn với một đối tượng được tháo vẫn là listener của đối tượng đó khi có nơi giữ tham chiếu. Ngược lại, tạo một phần tử mới cùng tag, id hoặc key không chuyển listener đăng ký bằng JavaScript từ phần tử cũ sang phần tử mới. Hãy chọn rõ giữa gắn hành vi cho mỗi instance mới và delegation ở một tổ tiên ổn định.

Việc tháo node cũng không phải một lệnh hủy mọi hoạt động của thành phần. Một timer, yêu cầu mạng hoặc subscription do mã khác tạo cần chính nơi sở hữu nó hủy khi hết vòng đời. Không dựa vào việc node biến khỏi màn hình để kết luận callback không thể chạy nữa.

Trong ví dụ:

- Không có timer, Fetch hoặc listener riêng cho từng hàng.
- Undo cố ý giữ một node cùng các mốc trong bộ nhớ; reset hoặc lần tháo mới thay lượt giữ đó.
- `dispose()` hủy nhóm listener do hàm mount đăng ký và bỏ các tham chiếu chọn/Undo trong closure. Nó không xóa DOM của bảng hay hứa giải phóng mọi tham chiếu mà code bên ngoài có thể đang giữ.
- Khi dùng một mẫu tương tự trong ứng dụng mount/unmount, gọi `dispose()` trước khi bỏ instance cũ hoặc mount lại. Không gọi nó ngay sau lần mount nếu người học còn cần thao tác.

Dữ liệu nhập được ghi qua `.value`, nhãn và báo cáo dùng `textContent`. Thay đổi thứ tự cây không tạo nhu cầu diễn giải ghi chú như HTML. ID gắn label dùng số instance tăng dần nên bản mới không trùng ID với bản cũ đang được giữ để Undo.

Với custom elements, iframe hoặc nội dung có trạng thái phức tạp, cần kiểm tra các tác động vòng đời cụ thể. Đừng mở rộng kết luận từ một hàng `li` có input thành bảo đảm cho mọi loại cây con.

## 7. Khi sửa nhiều node, chọn trước nhóm công việc

Một vòng lặp đang tháo từng con có thể vô tình bỏ sót nếu danh sách dùng để duyệt là tập hợp sống và chỉ số tiếp tục tăng. Có hai ý định khác nhau:

- Xử lý đúng nhóm con tại lúc bắt đầu: chụp thành viên rồi xử lý.
- Rút mọi con còn lại: đọc lại con đầu sau mỗi lần tháo.

```js
function removeCurrentRows(list) {
  const rowsAtStart = Array.from(list.children);
  for (const row of rowsAtStart) {
    if (row.parentNode === list) list.removeChild(row);
  }
  return rowsAtStart;
}
```

Hàm giữ lại các node đã có trong nhóm đầu, kể cả khi có node không còn trực tiếp thuộc danh sách ở lúc xử lý. Vì vậy, tên `rowsAtStart` có ý nghĩa hơn việc gọi kết quả là “những node chắc chắn đã bị tháo”. Nếu cần báo số thực tế, đếm ngay sau mỗi thao tác thành công theo hợp đồng.

`DocumentFragment` phù hợp để nhóm các con mới trước khi nối. Khi dùng fragment trong một lần chèn, các con của fragment được chuyển vào cha đích; fragment không trở thành phần tử bao còn trong cây. Trong reset của ví dụ, fragment chỉ chứa những hàng vừa tạo, không chứa hàng đang được người học sửa. Mục đích là chuẩn bị cấu trúc rõ ràng, không phải tuyên bố mọi cập nhật qua fragment luôn nhanh hơn hoặc không thể quan sát được.

Đặc tả chuẩn cho các phép biến đổi nằm ở [DOM Standard: Mutation algorithms](https://dom.spec.whatwg.org/#mutation-algorithms). Khi cây có Document, DocumentType hoặc các quan hệ tổ tiên phức tạp, cần tuân thủ ràng buộc kiểu và cấu trúc; một node không thể được chèn vào chính hậu duệ của nó để tạo chu trình.

## Lỗi thường gặp và cách sửa

Chốt node, cha và mốc của đúng lượt tái hiện trước khi sửa mã. Mỗi hàng dưới đây tách cách làm sai khỏi hệ quả và phép đối chiếu sau sửa; thử trên cây học tập sạch, không trộn nhiều lần thay đổi vào một kết luận.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Đưa B xuống sau C bằng `insertBefore(b, c)`. | Lệnh vẫn đặt B trước C, nên cây có thể không đổi. | Dùng node sau C làm mốc, có thể là `null`; kiểm tra thứ tự `A,C,B` và `saved === b`. |
| Gọi `section.removeChild(li)` chỉ vì section chứa li ở cấp sâu. | `contains()` không chứng minh quan hệ trực tiếp; phương thức có thể ném `NotFoundError`. | Xác nhận `li.parentNode === list` và gọi từ list đúng, hoặc từ chối khi hợp đồng không còn đúng. |
| Giữ `selected` rồi chỉ kiểm tra truthiness hoặc `isConnected` sau khi hàng chuyển sang vùng khác. | Node vẫn tồn tại và có thể vẫn connected nhưng bảng cũ không còn sở hữu nó. | Kiểm tra cha trực tiếp tại lúc lệnh chạy; mất quyền sở hữu thì xóa lựa chọn, không tự kéo node về. |
| Tạo hàng mới cùng key rồi cho rằng input và listener của hàng cũ tự chuyển sang. | Cùng dữ liệu không làm hai đối tượng bằng nhau; bản đang nhập có thể mất và listener cũ vẫn ở node cũ. | Chọn rõ giữ node, dựng từ model hiện hành hoặc bỏ bản chưa lưu; thử so sánh đối tượng, ghi chú và phản hồi của nút mới. |
| Undo dùng chỉ số cũ hoặc mốc không còn thuộc list. | Thứ tự có thể đã đổi; mốc sai cha gây lỗi hoặc khôi phục sai quy tắc đã hứa. | Giữ mốc bằng tham chiếu, kiểm tra cha của mốc; ưu tiên next, rồi previous, sau cùng đặt cuối và kiểm thử đúng hợp đồng này. |
| Tăng chỉ số trong HTMLCollection sống trong khi tháo từng hàng. | Thành viên dồn sang vị trí mới, khiến một số hàng chưa được xử lý. | Nếu xử lý nhóm ban đầu, chụp `Array.from(list.children)` trước vòng lặp; kiểm tra quyền sở hữu từng node và đếm lần tháo thực tế. |
| Tháo node rồi coi thành phần đã hủy mọi callback và đã giải phóng mọi bộ nhớ. | Listener, timer hoặc yêu cầu mạng có chủ sở hữu riêng; biến Undo có thể còn giữ cây con. | Hủy đúng nhóm tài nguyên trong cleanup, bỏ tham chiếu tạm khi không cần; kiểm tra callback sau dispose và không hứa mọi tham chiếu bên ngoài tự biến mất. |

Chụp các giá trị primitive tại thời điểm thao tác thường dễ đối chiếu hơn việc mở rộng một object DOM trong Console sau khi cây đã đổi. Một báo cáo hữu ích có key, instance, cha hiện tại, thứ tự key và message của lệnh. Không cần log dữ liệu riêng tư để xác minh danh tính của một node thử nghiệm.

Nếu có đoạn bất đồng bộ giữa lúc đọc mốc và lúc sửa cây, phải xác minh lại sau khi việc chờ kết thúc. Snapshot vị trí trước `await` không cấp một bảo đảm rằng vị trí đó vẫn đúng sau `await`. Bài mẫu chỉ thực hiện từng lệnh đồng bộ, không cần một thời gian chờ để “đợi DOM cập nhật”.

## Bài thực hành

Mỗi bài dùng một lần tải mới hoặc fixture riêng trong tài liệu HTML thử nghiệm. Ghi dự đoán và kết quả trước khi mở phần gợi ý. Các khóa, số instance và ghi chú dưới đây chỉ là dữ liệu học tập.

1. **Giữ hay thay đối tượng.** Bắt đầu từ sản phẩm mẫu mới tải: `dom,event,form`, instance `1,2,3`. Giữ `saved` trỏ tới hàng event, gõ `Bản đang nhập`, chọn event rồi dịch lên. Sau đó bấm thay bản mới. Nộp bảng hai thời điểm gồm thứ tự key, phép so sánh saved với hàng event hiện hành, instance và ghi chú.
2. **Đúng cha trực tiếp.** Tự tạo cây tách rời `section > ol > li`, trong đó li có chữ DOM. Giữ cả ba tham chiếu. Dự đoán việc gọi `section.removeChild(li)`, rồi viết nhánh tháo đúng từ ol. Nộp tên lỗi của cách sai, phép kiểm tra trước cách đúng, node trả về và cha của li sau thao tác.
3. **Undo theo mốc, không theo lịch sử.** Tải lại sản phẩm mẫu; chưa dịch hay thay hàng nào. Chọn event trong `dom,event,form`, tháo event, **chọn lại dom** rồi dịch dom xuống sau form và Undo. Nộp thứ tự cuối, instance của event và danh tính node được chọn làm mốc. Giải thích vì sao ca này không cho cùng kết quả với lượt bảy bước ở phần sản phẩm mẫu.
4. **Mất quyền sở hữu nhưng vẫn connected.** Trong trang thử nghiệm, tạo section khác và nối nó vào body. Giữ node hàng được chọn của bảng rồi chuyển node đó sang section. Đề xuất điều kiện mà lệnh dịch hàng của bảng phải kiểm tra; nộp kết quả mong đợi cho cha hàng, lựa chọn và cây của section sau khi gọi lệnh. Không dùng key để tìm một node thay thế.
5. **Xử lý nhóm ban đầu.** Tạo list có ba li A, B, C và một Comment ở giữa B, C. Chụp các Element con tại lúc bắt đầu. Trước vòng tháo, chuyển B sang một section khác. Viết hàm nhận list cùng nhóm đã chụp, chỉ tháo các thành viên còn là con trực tiếp và trả về số lần tháo thành công. Nộp số đếm, nội dung còn trong list và vị trí của B.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Sau dịch lên: `event,dom,form`, phép so sánh với saved là `true`, instance event vẫn `2`, ghi chú là `Bản đang nhập`. Sau thay mới: thứ tự giữ nguyên nhưng phép so sánh là `false`, instance event là `4`, ghi chú trở lại `Ôn listener`. Di chuyển giữ đúng node; thay mới dựng input khác từ seed, không tự chép current value.
2. Cách sai ném `NotFoundError` vì li không phải con trực tiếp của section. Với fixture đã tạo, kiểm tra `li.parentNode === ol` rồi gọi `const removed = ol.removeChild(li)`. Kết quả `removed === li` và `li.parentNode === null`; ol vẫn nằm dưới section. Việc cây đang tách rời không làm mất các quan hệ cha–con ấy.
3. Kết quả `event,form,dom`; event vẫn instance `2`. Ngay lúc tháo ở ca này, mốc next là node form. Sau dịch dom xuống, form vẫn thuộc list nên Undo đặt event trước form. Trong lượt mẫu bảy bước, event đã lên đầu trước lần tháo, nên mốc next khi đó là dom và kết quả là `form,event,dom`. Không được lấy mốc của một ca khác để giải ca này.
4. Kiểm tra `row.parentNode === list` ngay trước khi dịch. Điều kiện sai nên bảng bỏ lựa chọn và không thay vị trí hàng; row vẫn là con của section, section không bị lấy mất hàng. `isConnected` vẫn có thể là `true`, chỉ chứng minh node còn nối tài liệu chứ không chứng minh quyền sở hữu của bảng.
5. Hàm dưới đây xử lý đúng nhóm Element ban đầu và không lấy lại B từ vùng khác:

```js
function removeOwnedRows(list, rowsAtStart) {
  let removedCount = 0;
  for (const row of rowsAtStart) {
    if (row.parentNode !== list) continue;
    list.removeChild(row);
    removedCount += 1;
  }
  return removedCount;
}
```

Với dữ kiện bài 5, hàm trả `2`, Comment vẫn là con của list và B vẫn ở section. Nhóm ban đầu chỉ có Element nên không bao gồm Comment. Đếm ngay sau mỗi lần tháo thành công khác với lấy `rowsAtStart.length`, vì B không còn thuộc list lúc xử lý.

</details>

## Câu hỏi tự kiểm tra

1. Hai li có cùng `data-key="event"`. Một node đang trong list, node kia được giữ trong biến Undo. Vì sao key không đủ để xác định node mà lệnh hiện hành được phép sửa?
2. Nếu oldRow đã không có cha, gọi `oldRow.replaceWith(newRow)` mà không thấy exception có chứng minh newRow đang thay hàng hiện hành trên màn hình không?
3. `parent.replaceChild(newNode, oldNode)` trả node nào? Vì sao tên biến nhận kết quả cần phân biệt với node mới đang trong cây?
4. Sau `removeChild()`, listener đăng ký trên node cũ có tự chuyển sang một node mới cùng id hay tự biến mất không? Điều gì xảy ra khi chính node cũ được nối lại?
5. Vì sao giữ cùng đối tượng input sau di chuyển không đủ để hứa focus, iframe hoặc animation luôn giữ nguyên trạng thái?
6. Trong sản phẩm mẫu, gọi dispose rồi vẫn thấy ba hàng trong DOM. Có phải cleanup đã thất bại không, và có thể từ đó kết luận toàn bộ bộ nhớ của instance đã được giải phóng không?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Key mô tả bài học, không mô tả duy nhất một đối tượng và cha hiện tại. Lệnh phải dùng tham chiếu đúng instance cùng điều kiện `row.parentNode === list`. Node đang ở Undo có thể cùng key nhưng không thuộc vùng mà lệnh dịch hàng đang quản lý.
2. Không. Phương thức trên node không có cha không cấp một vị trí trong cây cho newRow. Cần kiểm tra quan hệ của node cũ và đọc lại vị trí node mới; “không ném lỗi” không phải bằng chứng thay đúng hàng.
3. Trả oldNode đã bị thay. NewNode nằm ở vị trí đích còn biến nhận kết quả giữ tham chiếu tới node cũ tách rời; nhầm hai biến có thể làm các cập nhật tiếp theo không xuất hiện trên giao diện.
4. Listener vẫn thuộc đúng đối tượng cũ khi nó còn được giữ; không được chuyển sang node mới vì trùng id. Nếu nối lại chính node cũ, các listener chưa bị hủy vẫn gắn với nó. Đây không phải lời hứa rằng mọi tài nguyên hay trạng thái trình duyệt khác đều được giữ.
5. Input và dữ liệu của nó chỉ là một phần trạng thái cần quan sát. Cơ chế chèn thông thường và các loại node phức tạp có tác động vòng đời riêng; `moveBefore()` có hợp đồng và điều kiện khác. Cần chọn API cùng kiểm thử trên môi trường đích, không suy mọi bảo đảm từ phép `===`.
6. Không: dispose của ví dụ chỉ hủy listener đã đăng ký và bỏ lựa chọn/Undo trong closure, không có hợp đồng xóa DOM. Code bên ngoài vẫn có thể giữ lessonApp, node hoặc tài nguyên khác; quan sát DOM không chứng minh toàn bộ bộ nhớ đã được thu hồi. Khi kết thúc component, nơi sở hữu thực hiện cả cleanup và việc tháo giao diện theo thiết kế.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lệnh xác định rõ giữ đối tượng hay dựng instance mới trước khi chọn API.
- [ ] Cha trực tiếp được kiểm tra tại lúc sửa, không dùng contains hoặc isConnected thay điều kiện sở hữu.
- [ ] Lệnh dịch xuống đặt đúng mốc sau hàng kế tiếp và thử cả đầu/cuối dãy.
- [ ] Phép so sánh đối tượng và ghi chú đang nhập khớp hợp đồng ở cả di chuyển lẫn thay mới.
- [ ] Thay bản mới cập nhật lựa chọn sang node mới và không hứa giữ bản chưa lưu nếu mã dựng từ seed.
- [ ] Undo giữ đúng node, kiểm tra cha của node và xác minh cả nhánh next, previous, đặt cuối.
- [ ] Danh sách rỗng, không có lựa chọn và mất quyền sở hữu không gây sửa nhầm cây khác.
- [ ] Vòng tháo theo nhóm ban đầu không bỏ sót thành viên do collection sống và đếm đúng lần thành công.
- [ ] Listener, Undo và công việc nền có chính sách cleanup riêng, không dựa vào việc node biến khỏi màn hình.
- [ ] Tab, Enter, Space và vị trí focus sau thay/tháo/Undo được kiểm thử trong trình duyệt mục tiêu trước khi dùng mẫu trong sản phẩm.

## Ghi nhớ

Mỗi lệnh cần một hợp đồng về **danh tính, phạm vi và trạng thái**. Di chuyển, thay mới và tháo tạm có thể tạo những màn hình giống nhau nhưng cách giữ dữ liệu, hành vi, focus và Undo khác nhau. Đọc lại đúng điều kiện sau thao tác, thay vì coi thay đổi cây hoặc việc không có exception là một kết quả đã nghiệm thu.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Mutation algorithms](https://dom.spec.whatwg.org/#mutation-algorithms) — nguồn chuẩn cho điều kiện chèn, thay và tháo trong cây node.
- [MDN: Node.insertBefore()](https://developer.mozilla.org/en-US/docs/Web/API/Node/insertBefore) — tra mốc chèn, di chuyển node hiện có và fragment.
- [MDN: Node.replaceChild()](https://developer.mozilla.org/en-US/docs/Web/API/Node/replaceChild) — tra thứ tự đối số, node trả về và lỗi quan hệ cha–con.
- [MDN: Element.replaceWith()](https://developer.mozilla.org/en-US/docs/Web/API/Element/replaceWith) — tra cách thay từ node cũ và xử lý chuỗi như Text.
- [MDN: Element.remove()](https://developer.mozilla.org/en-US/docs/Web/API/Element/remove) và [Node.removeChild()](https://developer.mozilla.org/en-US/docs/Web/API/Node/removeChild) — đối chiếu cách tháo, giá trị trả về và khả năng giữ node để dùng lại.
- [MDN: Element.moveBefore()](https://developer.mozilla.org/en-US/docs/Web/API/Element/moveBefore) — phân biệt hợp đồng giữ trạng thái với cách chèn thông thường và kiểm tra điều kiện của API.
