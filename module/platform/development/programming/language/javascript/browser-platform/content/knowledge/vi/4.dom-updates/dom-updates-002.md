# Chèn phần tử bằng append, prepend, before và after

> **Trọng tâm:** Chọn đúng cha hoặc node mốc để đặt một nhóm bài vào đúng cấp cây và đúng thứ tự. Nguyên tắc cốt lõi là kiểm tra dữ liệu, quyền sở hữu của mốc và định danh node trước khi chèn, rồi đọc lại cây thay vì báo thành công theo ý định.

## Mục tiêu học tập

- Chọn đối tượng nhận lệnh và phương thức tương ứng với bốn vị trí đầu, cuối, trước và sau.
- Dự đoán thứ tự của nhiều đối số trong một lần gọi, rồi phân biệt với chuỗi nhiều lần gọi.
- Kiểm chứng việc chuyển node có sẵn bằng tham chiếu, cha trực tiếp và số hàng, không chỉ bằng nhãn.
- Xử lý riêng dữ liệu không hợp lệ, giới hạn nhóm và node mốc đã rời vùng quản lý.
- Thiết kế phép đối chiếu sau chèn cho cả chuỗi, Element và DocumentFragment mà không suy ra trạng thái render.

Trong một kế hoạch học, “thêm bài” chưa xác định đủ một thao tác DOM. Bài mới có thể là con cuối của danh sách, con đầu của danh sách, hoặc hàng đứng ngay trước hay sau một bài đã chọn. Nếu gọi nhầm đối tượng, cùng một node hợp lệ có thể xuất hiện ở sai cấp cây.

Bài này thuộc chương **Cập nhật DOM** của JavaScript Browser Platform. Ta tập trung vào vị trí chèn, thứ tự đối số, định danh node và cách giữ hợp đồng giữa dữ liệu với giao diện. Các ví dụ chạy trong trang HTML của trình duyệt, không phải trong môi trường Node.js chỉ có JavaScript.

## 1. Chọn đối tượng nhận lệnh theo vị trí mong muốn

Hãy vẽ một cây nhỏ trước khi chọn phương thức:

```text
ol#plan
├── li: DOM
├── li: Sự kiện
└── li: Biểu mẫu
```

Có hai cách đặt câu hỏi:

- **Đã biết cha:** cần thêm vào đầu hay cuối danh sách con của cha ấy.
- **Đã biết node mốc:** cần thêm node ngang cấp, ngay trước hay ngay sau mốc.

| Nhu cầu | Đối tượng nhận lệnh | Cách gọi trong ví dụ |
| --- | --- | --- |
| Con cuối của danh sách | Danh sách cha | `plan.append(newRow)` |
| Con đầu của danh sách | Danh sách cha | `plan.prepend(newRow)` |
| Hàng trước bài đang chọn | Bài làm mốc | `anchor.before(newRow)` |
| Hàng sau bài đang chọn | Bài làm mốc | `anchor.after(newRow)` |

Sơ đồ dưới đây mô tả quyết định của một lượt thao tác. Nhánh kiểm tra mốc thuộc ứng dụng; bản thân `before()` hoặc `after()` không biết danh sách nào là vùng ứng dụng muốn quản lý.

```mermaid
flowchart TD
    Need["Xác định vị trí và nhóm đầu vào"] --> Kind{"Đầu hoặc cuối, hay quanh mốc?"}
    Kind -->|Đầu hoặc cuối| Parent["Xác minh danh sách cha"]
    Kind -->|Trước hoặc sau| Anchor["Đọc node mốc hiện tại"]
    Anchor --> Owned{"Mốc là con của đúng danh sách?"}
    Owned -->|Không| Stop["Báo mất mốc; không chèn"]
    Owned -->|Có| Validate["Kiểm tra cả nhóm và giới hạn"]
    Parent --> Validate
    Validate --> Valid{"Toàn bộ đầu vào hợp lệ?"}
    Valid -->|Không| Stop
    Valid -->|Có| Prepare["Tạo các node mới theo thứ tự"]
    Prepare --> Insert["Gọi phương thức trên đúng receiver"]
    Insert --> Read["Đọc lại cha, thứ tự và định danh"]
    Read --> Report["Cập nhật lựa chọn và báo kết quả"]
```

`append()` không có nghĩa “đặt sau chính phần tử nhận lệnh”. Nó làm việc **bên trong** phần tử đó. `after()` mới diễn đạt quan hệ ngang cấp sau node mốc. Phân biệt tương tự giữa `prepend()` và `before()`. Xem mô tả API của [append](https://developer.mozilla.org/en-US/docs/Web/API/Element/append), [prepend](https://developer.mozilla.org/en-US/docs/Web/API/Element/prepend), [before](https://developer.mozilla.org/en-US/docs/Web/API/Element/before) và [after](https://developer.mozilla.org/en-US/docs/Web/API/Element/after).

Thử trên một cây tách rời để không làm hỏng giao diện đang dùng:

```js
const plan = document.createElement("ol");
const anchor = document.createElement("li");
anchor.textContent = "Sự kiện";
plan.append(anchor);

const first = document.createElement("li");
first.textContent = "DOM";
plan.prepend(first);

const last = document.createElement("li");
last.textContent = "Biểu mẫu";
anchor.after(last);

console.log(Array.from(plan.children, node => node.textContent));
// ["DOM", "Sự kiện", "Biểu mẫu"]

console.log(anchor.parentElement === plan); // true
console.log(anchor.nextElementSibling === last); // true
```

Cây này có thể được kiểm tra dù chưa gắn vào `document.body`. Thành công ở tầng quan hệ cha–con không chứng minh một phần tử đã có mặt trên màn hình.

Một lỗi dễ bỏ qua là viết `anchor.append(newRow)` khi muốn thêm bài ngang cấp. Khi đó `newRow` trở thành con của `anchor`, còn danh sách cấp ngoài không có thêm hàng trực tiếp. Việc CSS vẫn làm chữ hiện ra không sửa được hợp đồng cây bị sai.

## 2. Truyền một nhóm đối số và giữ đúng thứ tự

Bốn phương thức nhận nhiều node hoặc chuỗi. Với `prepend(a, b)`, nhóm mới được đặt đầu nhưng thứ tự **trong nhóm** là a rồi b. Hai lần gọi `prepend(a)`, sau đó `prepend(b)`, lại đặt b trước a. Đối chiếu hợp đồng của [prepend()](https://developer.mozilla.org/en-US/docs/Web/API/Element/prepend).

```js
function makeItem(title) {
  const li = document.createElement("li");
  li.textContent = title;
  return li;
}

const together = document.createElement("ol");
together.append(makeItem("C"));
together.prepend(makeItem("A"), makeItem("B"));

const separate = document.createElement("ol");
separate.append(makeItem("C"));
separate.prepend(makeItem("A"));
separate.prepend(makeItem("B"));

console.log(Array.from(together.children, li => li.textContent));
// ["A", "B", "C"]

console.log(Array.from(separate.children, li => li.textContent));
// ["B", "A", "C"]
```

Một đối số chuỗi trở thành nội dung văn bản; nó không được phân tích thành thẻ HTML. Để tạo một phần tử, hãy tạo node rồi truyền node đó. Cách chuyển chuỗi thành Text được mô tả trong [append()](https://developer.mozilla.org/en-US/docs/Web/API/Element/append).

```js
const host = document.createElement("div");
const strong = document.createElement("strong");
strong.textContent = "Mốc";

host.append("Bắt đầu: ", strong, " — kết thúc");
console.log(host.children.length); // 1
console.log(host.childNodes.length); // 3

const plain = document.createElement("p");
plain.append("<em>Đây là nhãn</em>");
console.log(plain.children.length); // 0
console.log(plain.textContent); // "<em>Đây là nhãn</em>"
```

Trong một danh sách bài học, nên tạo `li` cho mỗi hàng thay vì chèn chuỗi trực tiếp dưới `ol`. Như vậy dữ liệu một bài, phần tử một hàng và phép đếm `children` có cùng hợp đồng. Đừng dùng tổng `childNodes` thay cho tổng bài nếu markup còn Text node khoảng trắng.

Nếu đã có mảng node mới, dùng spread để truyền từng node:

```js
const list = document.createElement("ol");
const incoming = ["A", "B"].map(makeItem);
list.append(...incoming);

console.log(list.children.length); // 2
console.log(incoming[0].parentElement === list); // true
```

Đừng truyền nguyên mảng như thể nó là một DocumentFragment. `append(...incoming)` và `append(incoming)` không biểu đạt cùng một hợp đồng đầu vào. Ở tầng ứng dụng, kiểm tra dữ liệu, tạo mảng node rõ ràng rồi mới chèn; không trông chờ phương thức tự bỏ qua phần tử dữ liệu thiếu.

Các lệnh trong bài trả về `undefined`, không trả node vừa tạo. Nếu cần tham chiếu, giữ biến trước khi gọi. [append()](https://developer.mozilla.org/en-US/docs/Web/API/Element/append) cũng đối chiếu điểm này với `appendChild()`.

```js
const list = document.createElement("ol");
const row = makeItem("Bài mới");
const result = list.append(row);

console.log(result === undefined); // true
console.log(row.parentElement === list); // true
```

Vì vậy, không viết `const row = list.append(makeItem("A"))` rồi tiếp tục gọi phương thức trên `row`. Tên biến không làm giá trị trả về đổi thành Element.

## 3. Chèn node có sẵn là chuyển vị trí, không nhân bản

Khi đưa một node đang có trong cây sang vị trí mới bằng các thao tác chèn, ta vẫn làm việc với cùng đối tượng. Nó không đồng thời trở thành hai bản ở hai vị trí. Điều này có thể kiểm tra bằng phép so sánh định danh, không cần dựa vào hai nhãn trông giống nhau. Xem mô hình di chuyển node ở [Node.insertBefore()](https://developer.mozilla.org/en-US/docs/Web/API/Node/insertBefore).

```js
const list = document.createElement("ol");
const a = makeItem("A");
const b = makeItem("B");
const c = makeItem("C");
list.append(a, b, c);

list.prepend(c);
console.log(Array.from(list.children, li => li.textContent));
// ["C", "A", "B"]

console.log(list.firstElementChild === c); // true
console.log(list.children.length); // 3

a.after(c);
console.log(Array.from(list.children, li => li.textContent));
// ["A", "C", "B"]
console.log(a.nextElementSibling === c); // true
```

Trong ứng dụng, quyết định “tạo bài” khác với “đổi thứ tự bài”. Tạo bài cần khóa mới và dữ kiện mới. Đổi thứ tự giữ khóa cùng định danh node. Đừng tăng bộ đếm bài mỗi khi dùng `prepend()` để đưa bài cũ lên đầu.

Giữ đối tượng không có nghĩa mọi trạng thái tương tác của trình duyệt đều được bảo toàn. Việc tháo/chèn có thể liên quan đến focus hoặc vòng đời của nội dung phức tạp. Với form, iframe hoặc custom element, phải kiểm tra yêu cầu riêng trên trình duyệt mục tiêu; không suy “cùng tham chiếu” thành “mọi trạng thái nền tảng giữ nguyên”. Bài này không dùng chuyển vị trí để hứa bảo toàn focus.

Node mốc cũng phải còn thuộc đúng vùng quản lý. `before()` và `after()` không chèn gì khi mốc không có cha. Nếu mốc đã chuyển sang một danh sách khác, thao tác ngang cấp tác động tại cha hiện tại của nó, không phải cha mà ứng dụng từng nhớ. Đây là lý do cần kiểm tra quyền sở hữu ngay trước thao tác. Tham khảo [before()](https://developer.mozilla.org/en-US/docs/Web/API/Element/before) và [after()](https://developer.mozilla.org/en-US/docs/Web/API/Element/after).

```js
const expectedList = document.createElement("ol");
const anchor = makeItem("Mốc");
const incoming = makeItem("Bài thêm");

if (anchor.parentElement !== expectedList) {
  console.log("Mốc chưa thuộc danh sách; chưa chèn.");
} else {
  anchor.after(incoming);
}
```

`anchor?.after(incoming)` chỉ tránh gọi phương thức trên `null` hoặc `undefined`. Nó không chứng minh mốc đúng danh sách, không tự xử lý một node đã tháo và không xác nhận hợp đồng nghiệp vụ đã thành công. Trường hợp không có mốc phải được thiết kế thành một nhánh có đầu ra rõ ràng.

## 4. Chuẩn bị nhóm mới và hiểu giới hạn của một lệnh DOM

Có thể chuẩn bị nhiều hàng trong một DocumentFragment rồi chèn cả nhóm. Fragment không trở thành phần tử bao trong danh sách; các con của nó được chuyển sang nơi nhận, còn fragment rỗng sau khi chèn. [DocumentFragment](https://developer.mozilla.org/en-US/docs/Web/API/DocumentFragment) giải thích cách dùng này và lưu ý không nên tự mặc định nó luôn nhanh hơn vòng lặp.

```js
const list = document.createElement("ol");
const fragment = document.createDocumentFragment();
const first = makeItem("A");
const second = makeItem("B");

fragment.append(first, second);
list.append(fragment);

console.log(fragment.childNodes.length); // 0
console.log(list.children.length); // 2
console.log(first.parentElement === list); // true
```

Trong bài thử nhỏ, chọn mảng node mới để quan sát rõ các đối số. Với một phần giao diện phải dựng qua nhiều bước, fragment có thể làm mã dễ đọc hơn. Muốn kết luận hiệu năng phải có phép đo cho sản phẩm cụ thể; số lần gọi API không tự bằng số lần layout hoặc số khung hình.

Không phải mọi quan hệ cây đều hợp lệ. Chẳng hạn, không thể chèn tổ tiên vào bên trong hậu duệ của chính nó. Hợp đồng chuẩn có bước kiểm tra và có thể phát sinh `HierarchyRequestError`. Đặc tả [DOM Standard](https://dom.spec.whatwg.org/#concept-node-ensure-pre-insertion-validity) là nguồn chuẩn cho điều kiện chèn, chuyển node và quy tắc riêng của Document.

Ứng dụng không nên coi một lệnh có nhiều đối số là giao dịch cơ sở dữ liệu với khả năng rollback mọi tác động khi gặp lỗi. Chuẩn có bước chuyển đổi nhóm node trước thao tác chèn đích; đặc biệt với node cũ, không xây thiết kế dựa vào giả định lỗi cuối cùng sẽ giữ mọi cây nguồn nguyên trạng. Với bài này, mọi hàng thêm là node mới, dữ liệu được kiểm tra trước và cha đích là `ol` đã xác minh.

Một quy trình dễ kiểm thử:

1. Đọc đầu vào và xác nhận vị trí yêu cầu.
2. Nếu vị trí phụ thuộc mốc, kiểm tra mốc thuộc đúng danh sách.
3. Kiểm tra giới hạn và toàn bộ dữ kiện cho nhóm mới.
4. Tạo node mới khi còn tách rời.
5. Gọi đúng thao tác chèn, rồi đọc lại cây để báo kết quả.

Không đặt thông báo “đã thêm” trước bước 5. Nếu xuất hiện lỗi ngoài dự kiến, ghi nhận lỗi và giữ báo cáo trung thực thay vì tăng số thành công bằng ý định của mã.

## 5. Sản phẩm mẫu: bàn thử bốn vị trí chèn bài học

### Dữ kiện và hành vi

Tạo hai tệp dưới đây trong một thư mục học tập riêng, phục vụ qua máy chủ HTTP tĩnh của môi trường phát triển. Không cần API, thư viện hay tài khoản ngoài. Trang không lưu dữ liệu sau khi tải lại.

Danh sách khởi đầu có DOM, Sự kiện, Biểu mẫu. Người học có thể:

- Thêm một hoặc hai hàng mới ở đầu, cuối, trước hoặc sau mốc.
- Chọn lại mốc từ danh sách.
- Đưa chính node mốc lên đầu hoặc xuống cuối mà không tăng số bài.
- Đánh dấu một bài để kiểm chứng hành vi gắn với node vẫn làm việc sau đổi vị trí.
- Khôi phục fixture ban đầu để bắt đầu lượt thử độc lập.

Giới hạn 8 hàng và tên 1–60 đơn vị UTF-16 là quy tắc của thí nghiệm, không phải giới hạn của DOM. Khi thêm hai bài, hậu tố “1” và “2” được gắn sau tên nhập để quan sát thứ tự; giới hạn tên áp dụng cho phần tên cơ sở trước hậu tố.

### Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn thử vị trí chèn DOM</title>
  <script src="./app.js" defer></script>
</head>
<body>
  <main>
    <h1>Bốn vị trí chèn bài học</h1>
    <form id="insert-form">
      <p>
        <label for="lesson-title">Tên cơ sở của bài mới</label>
        <input id="lesson-title" maxlength="60" value="Bài thử" required>
      </p>
      <p>
        <label for="position">Vị trí chèn</label>
        <select id="position">
          <option value="append">Con cuối: append</option>
          <option value="prepend">Con đầu: prepend</option>
          <option value="before">Trước mốc: before</option>
          <option value="after">Sau mốc: after</option>
        </select>
      </p>
      <p>
        <label for="batch-size">Số hàng mới</label>
        <select id="batch-size">
          <option value="1">Một</option>
          <option value="2">Hai</option>
        </select>
      </p>
      <p>
        <label for="anchor">Bài làm mốc</label>
        <select id="anchor"></select>
      </p>
      <button type="submit">Chèn bài mới</button>
      <button id="move-front" type="button">Đưa mốc lên đầu</button>
      <button id="move-end" type="button">Đưa mốc xuống cuối</button>
      <button id="restore" type="button">Khôi phục danh sách</button>
    </form>
    <p id="status" role="status"></p>
    <ol id="plan"></ol>
    <h2>Ảnh chụp quan hệ sau thao tác</h2>
    <pre id="snapshot"></pre>
  </main>
</body>
</html>
```

### Tệp `app.js`

```js
"use strict";

function mountInsertionLab(doc) {
  const required = [
    "insert-form", "lesson-title", "position", "batch-size",
    "anchor", "move-front", "move-end", "restore",
    "status", "plan", "snapshot"
  ];
  const nodes = Object.fromEntries(
    required.map(id => [id, doc.getElementById(id)])
  );
  const missing = required.filter(id => !nodes[id]);
  if (missing.length) {
    throw new Error("Thiếu phần tử: " + missing.join(", "));
  }

  const form = nodes["insert-form"];
  const titleInput = nodes["lesson-title"];
  const positionInput = nodes.position;
  const sizeInput = nodes["batch-size"];
  const anchorInput = nodes.anchor;
  const list = nodes.plan;
  const status = nodes.status;
  const report = nodes.snapshot;
  const rows = new Map();
  const cleanups = [];
  const allowed = new Set(["append", "prepend", "before", "after"]);
  const labels = new Map([
    ["append", "cuối danh sách"],
    ["prepend", "đầu danh sách"],
    ["before", "trước mốc"],
    ["after", "sau mốc"]
  ]);
  let nextNumber = 1;
  let alive = true;

  function listen(node, type, handler) {
    node.addEventListener(type, handler);
    cleanups.push(() => node.removeEventListener(type, handler));
  }

  function say(message) {
    status.textContent = message;
  }

  function directRows() {
    const current = Array.from(list.children);
    if (current.some(row =>
      row.localName !== "li" ||
      rows.get(row.dataset.key) !== row
    )) {
      throw new Error("Danh sách chứa hàng ngoài hợp đồng.");
    }
    return current;
  }

  function anchorRow() {
    const row = rows.get(anchorInput.value);
    return row && row.parentElement === list ? row : null;
  }

  function snapshot() {
    const current = directRows();
    const stored = rows.get(anchorInput.value);
    return {
      keys: current.map(row => row.dataset.key),
      titles: current.map(row =>
        row.querySelector("[data-title]").textContent
      ),
      count: current.length,
      selectedKey: anchorInput.value || null,
      selectedBelongsHere: Boolean(stored && stored.parentElement === list),
      selectedConnected: Boolean(stored && stored.isConnected)
    };
  }

  function showSnapshot() {
    report.textContent = JSON.stringify(snapshot(), null, 2);
  }

  function refreshChoices(preferredKey) {
    const options = directRows().map(row => {
      const option = doc.createElement("option");
      option.value = row.dataset.key;
      option.textContent =
        row.querySelector("[data-title]").textContent;
      return option;
    });
    anchorInput.replaceChildren(...options);
    const exists = options.some(option => option.value === preferredKey);
    anchorInput.value = exists
      ? preferredKey
      : (options[0] ? options[0].value : "");
    showSnapshot();
  }

  function makeRow(key, title) {
    const row = doc.createElement("li");
    row.dataset.key = key;
    row.dataset.done = "false";

    const titleNode = doc.createElement("span");
    titleNode.dataset.title = "";
    titleNode.textContent = title;

    const toggle = doc.createElement("button");
    toggle.type = "button";
    toggle.textContent = "Đánh dấu " + title;
    toggle.setAttribute("aria-pressed", "false");
    toggle.addEventListener("click", () => {
      if (!alive || rows.get(key) !== row || row.parentElement !== list) {
        return;
      }
      const done = row.dataset.done !== "true";
      row.dataset.done = String(done);
      toggle.setAttribute("aria-pressed", String(done));
      say((done ? "Đã đánh dấu: " : "Đã bỏ dấu: ") + title);
      showSnapshot();
    });

    row.append(titleNode, " ", toggle);
    return row;
  }

  function restore() {
    rows.clear();
    nextNumber = 1;
    const initial = ["DOM", "Sự kiện", "Biểu mẫu"].map((title, index) => {
      const key = "seed-" + (index + 1);
      const row = makeRow(key, title);
      rows.set(key, row);
      return row;
    });
    list.replaceChildren(...initial);
    refreshChoices("seed-1");
    say("Đã khôi phục 3 bài; mốc hiện tại là DOM.");
  }

  function add(event) {
    event.preventDefault();
    if (!alive) return;

    const title = titleInput.value.trim();
    const position = positionInput.value;
    const count = Number(sizeInput.value);

    if (!title || title.length > 60) {
      say("Tên cơ sở phải có 1–60 đơn vị UTF-16 sau trim.");
      return;
    }
    if (!allowed.has(position) || ![1, 2].includes(count)) {
      say("Vị trí hoặc số hàng không thuộc hợp đồng.");
      return;
    }

    const existing = directRows();
    if (existing.length + count > 8) {
      say("Không chèn: giới hạn 8 hàng.");
      return;
    }

    const oldKey = anchorInput.value;
    const anchor = anchorRow();
    if ((position === "before" || position === "after") && !anchor) {
      say("Mốc không còn thuộc danh sách. Hãy khôi phục hoặc chọn lại mốc.");
      showSnapshot();
      return;
    }

    const additions = Array.from({ length: count }, (_, index) => {
      const key = "new-" + (nextNumber + index);
      const label = count === 1 ? title : title + " " + (index + 1);
      return makeRow(key, label);
    });

    switch (position) {
      case "append":
        list.append(...additions);
        break;
      case "prepend":
        list.prepend(...additions);
        break;
      case "before":
        anchor.before(...additions);
        break;
      case "after":
        anchor.after(...additions);
        break;
    }

    if (additions.some(row => row.parentElement !== list)) {
      throw new Error("Chèn không đạt hậu điều kiện cha trực tiếp.");
    }
    additions.forEach(row => rows.set(row.dataset.key, row));
    nextNumber += count;
    refreshChoices(oldKey);
    say("Đã chèn " + count + " hàng ở " + labels.get(position) + ".");
  }

  function moveTo(edge) {
    if (!alive) return;
    directRows();
    const anchor = anchorRow();
    if (!anchor) {
      say("Không di chuyển: mốc không còn thuộc danh sách.");
      showSnapshot();
      return;
    }
    const key = anchor.dataset.key;
    if (edge === "front") list.prepend(anchor);
    else list.append(anchor);
    refreshChoices(key);
    say("Đã chuyển cùng node; tổng hàng không tăng.");
  }

  function onChange() {
    if (alive) showSnapshot();
  }
  function onFront() {
    moveTo("front");
  }
  function onEnd() {
    moveTo("end");
  }
  function onRestore() {
    if (alive) restore();
  }

  restore();
  listen(form, "submit", add);
  listen(anchorInput, "change", onChange);
  listen(nodes["move-front"], "click", onFront);
  listen(nodes["move-end"], "click", onEnd);
  listen(nodes.restore, "click", onRestore);

  return {
    snapshot,
    dispose() {
      if (!alive) return;
      alive = false;
      cleanups.forEach(remove => remove());
      rows.clear();
    }
  };
}

let insertionDemo;
try {
  insertionDemo = mountInsertionLab(document);
} catch (error) {
  console.error("Không khởi tạo được bàn thử:", error);
}
```

Mã giả định markup đúng như bản thử nghiệm và widget chỉ mount một lần. Khi nhúng vào giao diện có mount/unmount, nơi sở hữu phải gọi `insertionDemo.dispose()` trước khi bỏ thành phần hoặc mount lại. Hàm dispose vô hiệu hóa các callback hàng và bỏ listener của điều khiển tĩnh; nó không tự xóa toàn bộ trang.

### Lượt thử có đầu ra xác định

Khôi phục danh sách trước mỗi lượt độc lập:

| Lượt | Thiết lập và thao tác | Kết quả cần đối chiếu |
| --- | --- | --- |
| A | Tên “X”, một hàng, append | DOM, Sự kiện, Biểu mẫu, X |
| B | Tên “X”, hai hàng, prepend | X 1, X 2, DOM, Sự kiện, Biểu mẫu |
| C | Mốc Sự kiện, tên “X”, hai hàng, before | DOM, X 1, X 2, Sự kiện, Biểu mẫu |
| D | Mốc Sự kiện, tên “X”, hai hàng, after | DOM, Sự kiện, X 1, X 2, Biểu mẫu |
| E | Mốc Sự kiện, đưa lên đầu | Sự kiện, DOM, Biểu mẫu; vẫn 3 hàng |
| F | Mốc DOM, đưa xuống cuối | Sự kiện, Biểu mẫu, DOM; vẫn 3 hàng |

Ở lượt E, trước khi di chuyển, dùng Console lưu `const savedRow = document.querySelector("#plan > li[data-key='seed-2']")`. Sau khi di chuyển, đối chiếu `savedRow === document.querySelector("#plan > li")`. Kết quả phải là `true`. Bấm nút đánh dấu của chính hàng ấy; thông báo và `aria-pressed` vẫn đổi, vì ứng dụng chuyển node chứ không tạo một hàng khác cùng tên.

Đừng kiểm tra node bằng cách ghép selector từ tên bài nhập. Khóa `seed-2` là dữ kiện cố định của fixture; trong chương trình, Map gắn khóa với đúng đối tượng. Tên bài là nhãn để hiển thị, không phải định danh DOM duy nhất.

### Vì sao thiết kế như vậy?

1. **Chọn cha hoặc mốc tường minh.** Switch chỉ có bốn vị trí được phép; đầu/cuối luôn gọi trên list, trước/sau luôn gọi trên mốc đã kiểm tra.
2. **Tạo cả nhóm rồi chèn một lượt.** Hai bài dùng các node mới khác nhau và spread theo đúng thứ tự. Mã không tạo một node rồi kỳ vọng nó xuất hiện hai lần.
3. **Tách chuyển vị trí khỏi thêm dữ liệu.** `moveTo()` đưa node cũ vào vị trí khác; không tăng `nextNumber` và không thêm bản ghi mới.
4. **Giữ dữ liệu nhập là văn bản.** Tên đi qua `textContent`; mỗi hàng có cấu trúc cố định. Một tên chứa dấu ngoặc nhọn vẫn là nhãn, không phải yêu cầu phân tích HTML.
5. **Báo cáo là giá trị đọc lại.** JSON lấy thứ tự từ `list.children` sau thao tác, không in ra thứ tự mà mã “dự định” đạt. Select mốc chỉ được dựng lại sau khi một thao tác hợp lệ kết thúc.

**Nhánh biên cần thử:** trên fixture mới, thêm hai hàng hai lần để đạt 7 hàng, rồi yêu cầu thêm hai hàng nữa. Mã phải từ chối toàn bộ nhóm và vẫn có 7 hàng, không thêm riêng một hàng để lấp chỗ cuối. Chuyển về một hàng rồi thêm phải đạt đúng 8. Một lượt nữa tiếp tục bị từ chối.

Thử tên toàn khoảng trắng: dữ liệu sai không tạo hàng mới, không đổi lựa chọn mốc và không tăng khóa. HTML validation không thay cho kiểm tra JavaScript: có thể gán giá trị bằng mã hoặc cấu hình thay đổi, nên hàm add vẫn tự kiểm tra hợp đồng.

Có thể kiểm tra mốc cũ trong một bản sao: chọn Sự kiện, dùng Elements tháo riêng `li[data-key="seed-2"]` khỏi `ol`, giữ giá trị select cũ, chọn before và bấm chèn. Chương trình phải nói mốc không còn thuộc danh sách, không âm thầm đổi thao tác thành append. Bấm khôi phục để tạo lại fixture; đây là phép thử vòng đời tham chiếu, không phải thao tác sửa dữ liệu thật.

## 6. Chẩn đoán vị trí sai bằng cây thực tế

Khi “đã chèn nhưng không thấy”, tách các câu hỏi theo bằng chứng:

| Câu hỏi | Bằng chứng cần đọc | Cách xử lý trong bài thử |
| --- | --- | --- |
| Hàm có được gọi không? | Breakpoint trong add, loại sự kiện submit | Kiểm tra script có tải và form đã có listener |
| Nhận đúng cha hay mốc không? | So sánh trực tiếp với list, kiểm tra parentElement | Không dùng node cùng tên ở khu vực khác |
| Node thành con trực tiếp hay con sâu? | `list.children`, vị trí trong Elements | Đổi receiver nếu dùng append nhầm trên hàng |
| Chèn nhóm có đảo thứ tự không? | Mảng keys sau thao tác | Chọn một lần gọi nhiều đối số thay cho nhiều prepend liên tiếp |
| Đó là node mới hay node đã có? | So sánh tham chiếu và tổng hàng trước/sau | Đổi cách tạo nếu thực sự cần hai đối tượng |
| Cây đúng nhưng giao diện khác? | Styles, layout, hidden và CSS sắp xếp | Không sửa lệnh DOM để che thứ tự trình bày bằng CSS |

Một log giữ NodeList hoặc Element không luôn là ảnh chụp giá trị ở mốc cũ trong giao diện Console. Báo cáo của sản phẩm mẫu đọc lại mảng khóa và chuỗi sau thao tác để tiện đối chiếu từng lượt. Khi báo lỗi, gửi thêm chế độ, số bài thêm, khóa mốc và thứ tự trước/sau; chỉ nói “after không chạy” là chưa đủ để chọn cách sửa.

Lệnh chèn diễn ra đồng bộ ở tầng cây; ngay sau khi gọi có thể đọc lại quan hệ DOM. Điều đó không đặt ra cam kết trình duyệt đã vẽ một khung hình mới. Nếu yêu cầu là vị trí cuộn, focus hoặc cảm nhận chuyển động, hãy có phép kiểm thử giao diện riêng thay vì dùng số hàng thay thế.

## Lỗi thường gặp và cách sửa

Mỗi ca cần một cây ban đầu đã biết. Khi thử lỗi trong sản phẩm mẫu, dùng một bản sao rồi khôi phục trước ca tiếp theo; đừng lấy dữ kiện còn lại từ lượt khác làm kết luận cho API.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Gọi `anchor.append(newRow)` để đặt hàng sau mốc. | Receiver là cha đích của append; hàng mới bị lồng vào mốc thay vì đứng cạnh nó. | Gọi `anchor.after(newRow)` sau kiểm tra `anchor.parentElement === list`; xác nhận `newRow.parentElement === list`. |
| Dùng vòng lặp `prepend()` lần lượt cho X rồi Y và kỳ vọng X đứng trước Y. | Lượt sau lại đặt ở đầu; nhóm bị đảo dù từng node đều hợp lệ. | Tạo nhóm theo thứ tự mong muốn rồi gọi `list.prepend(x, y)` một lần; đối chiếu mảng khóa sau chèn. |
| Truyền nguyên mảng vào `append(incoming)`. | Mảng không được trải thành các đối số node; phép chuyển kiểu có thể tạo Text không mong muốn. | Dùng `append(...incoming)` với mảng node đã xác minh; kiểm tra từng phần tử có cha đích và không xuất hiện chuỗi ngoài hợp đồng. |
| Dùng cùng node hai lần để tạo hai bài hoặc tăng số bài khi chỉ chuyển node. | Một đối tượng không chiếm đồng thời hai vị trí; số liệu ứng dụng không còn khớp cây. | Tạo hai Element riêng cho hai bài, hoặc giữ khóa/số hàng khi di chuyển; kiểm tra cả định danh và `children.length`. |
| Chỉ kiểm tra mốc truthy rồi gọi `before()` hoặc `after()`. | Node có thể không có cha hoặc đã sang danh sách khác; thao tác không đạt vị trí nghiệp vụ mong muốn. | So sánh cha trực tiếp ngay trước chèn; nhánh mất mốc phải báo lỗi rõ và không đổi thành append ngầm. |
| Gán `const row = list.append(newRow)` rồi sửa `row`. | Giá trị trả về là `undefined`, không phải node được chèn; câu lệnh tiếp theo gặp lỗi. | Giữ `newRow` trước khi gọi và dùng chính biến đó để kiểm tra hậu điều kiện. |
| Chèn trước một phần nhóm rồi mới kiểm tra đủ chỗ hoặc cập nhật báo cáo quá sớm. | Khi thiếu chỗ, giao diện đã đổi một phần nhưng thông báo vẫn nhận toàn bộ yêu cầu. | Kiểm tra số hàng và cả dữ liệu trước tạo/chèn; chỉ cập nhật khóa và thông báo sau khi mọi node có cha đích. Thử ca 7 hàng yêu cầu thêm 2 để xác nhận vẫn 7. |

## Bài thực hành

Các ca sau không dùng dữ liệu thật. Mỗi ca bắt đầu từ cây mới hoặc từ nút khôi phục; không cộng kết quả của những lượt khác nhau. Ghi bốn điểm trước khi chạy: receiver, cha đích, thứ tự đối số và loại đầu vào.

1. **So sánh vị trí.** Tạo `ol` có ba `li` mang nhãn A, B, C. Ở bốn cây riêng, chèn một `li` X bằng `list.append(x)`, `list.prepend(x)`, `b.before(x)` và `b.after(x)`. Nộp bốn mảng nhãn của `list.children` và kết quả kiểm tra cha trực tiếp của X.
2. **Phân biệt thứ tự nhóm.** Mỗi cây ban đầu chỉ có `li` C. Dùng các node X và Y mới cho từng cây. So sánh một lần `list.prepend(x, y)` với hai lần `list.prepend(x); list.prepend(y)`. Nộp hai mảng nhãn và một cách viết giữ X trước Y mà không dùng clone.
3. **Chuyển node giữ định danh.** Tạo A, B, C với B chứa button đã có listener tăng một biến số từ 0. Giữ `saved = b`, gọi `list.append(b)` rồi `list.prepend(b)`. Nộp thứ tự sau mỗi lượt, tổng hàng, phép so sánh `saved === list.firstElementChild` cuối lượt và giá trị biến sau một lần bấm button của B.
4. **Không có mốc.** Ở ca A, tạo hai `li` tách rời `anchor` và `incoming`, gọi `anchor.after(incoming)`. Ở ca B mới, nối anchor vào một `ol` rồi gọi `anchor.after(incoming)` với incoming mới. Nộp cha của từng node, thứ tự ca B và điều kiện chặn khi ứng dụng chỉ chấp nhận chèn vào đúng list.
5. **Chèn chuỗi và node.** Ca A có div rỗng nhận `append("<em>Nhãn</em>")`. Ca B có div rỗng khác nhận một Element em có Text `Nhãn`. Nộp `childNodes.length`, `children.length`, `textContent` và loại node con đầu ở mỗi ca. Không gọi parser để tạo em của ca B.
6. **Kiểm tra cả nhóm.** Trên sản phẩm mẫu đã khôi phục, giữ vị trí append, tên X rồi thêm nhóm hai hàng hai lần để có 7 hàng. Gửi thêm nhóm hai, sau đó gửi một hàng. Nộp số hàng sau mỗi lượt, tên và key của hàng đơn cuối; giải thích vì sao lượt bị từ chối không được tiêu thụ key.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Bốn thứ tự lần lượt là `[A, B, C, X]`, `[X, A, B, C]`, `[A, X, B, C]`, `[A, B, X, C]`. Trong cả bốn, `x.parentElement === list` là `true`. Hai lượt đầu nhận cha làm receiver; hai lượt sau nhận B làm mốc ngang cấp.
2. Một lần cho `[X, Y, C]`; hai lần cho `[Y, X, C]` vì Y được đưa vào trước con đầu hiện tại. Giữ X trước Y bằng một lần `prepend(x, y)`, hoặc dùng `list.prepend(x); x.after(y)` khi cả hai là node mới và kiểm tra đúng mốc.
3. Sau append là `[A, C, B]`, sau prepend là `[B, A, C]`; tổng vẫn 3 và phép so sánh cuối là `true`. Biến tăng thành 1 sau một lần bấm: chính node button và listener đã đăng ký vẫn được giữ, không có hàng B thứ hai. Đây không phải cam kết bảo toàn mọi trạng thái focus hay vòng đời của mọi loại nội dung.
4. Ca A: cả `anchor.parentNode` và `incoming.parentNode` đều `null`; không có cha để đặt node ngang cấp. Ca B: cả hai có cha là list và thứ tự là `[anchor, incoming]`. Ứng dụng phải kiểm tra `anchor.parentElement === expectedList` trước gọi; có một tham chiếu không đồng nghĩa mốc còn trong vùng được phép.
5. Ca A: có 1 childNode, 0 Element con, `textContent` bằng nguyên chuỗi `<em>Nhãn</em>`; con đầu là Text (`nodeType === 3`). Ca B: có 1 childNode, 1 Element con, `textContent` là `Nhãn`; con đầu là Element em (`nodeType === 1`). Chuỗi được giữ làm nội dung, còn Element tạo bằng `createElement("em")` và `createTextNode("Nhãn")` mang cấu trúc.
6. Sau hai lượt nhóm, số hàng là 5 rồi 7. Lượt nhóm thứ ba vẫn 7 và không thêm `new-5` hay `new-6`. Chuyển số lượng về 1 rồi gửi thì đạt 8, hàng cuối tên X và key `new-5`: `nextNumber` chỉ tăng sau lượt chèn thành công. Lưu mảng key và lựa chọn trước/sau lượt từ chối để kiểm chứng không có cập nhật một phần.

</details>

## Câu hỏi tự kiểm tra

Trả lời bằng hợp đồng cây và bằng chứng cần đọc, không chỉ nêu tên phương thức.

1. Vì sao `anchor.append(x)` và `anchor.after(x)` không thay thế được nhau khi mã đều chạy không lỗi?
2. Trong `host.append("A", strong, "B")`, strong là một Element mới. Vì sao số Element con không bằng số đối số, và chuỗi được diễn giải thế nào?
3. Khi chèn DocumentFragment chứa X và Y, fragment có trở thành một hàng bao bên ngoài không? Sau đó nên kiểm tra cha của đối tượng nào?
4. Mốc vẫn có `isConnected === true` nhưng đã chuyển sang list khác. Thông tin đó đã đủ để chèn một bài vào list mà ứng dụng đang quản lý chưa?
5. Vì sao không nên dùng giá trị trả về của `append()` làm tham chiếu tới node, hoặc coi một lời gọi nhiều đối số là giao dịch có rollback mọi cây nguồn?
6. Đọc lại thứ tự `children` đúng ngay sau chèn đã chứng minh trình duyệt vẽ xong, giữ focus và giữ toàn bộ trạng thái của iframe hay custom element chưa?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Append làm X thành con của anchor; after làm X thành anh em của anchor trong cha hiện tại. Cùng chữ xuất hiện không đủ chứng minh đúng cấp cây; cần so sánh `parentElement` và thứ tự trong list mong muốn.
2. Chỉ strong là Element; hai chuỗi trở thành hai Text node, nên có 1 Element con và 3 childNodes trong host ban đầu rỗng. Các chuỗi không được phân tích thành markup. Nếu cần một nhãn duy nhất, phải chọn cấu trúc rồi kiểm đếm theo đúng cấu trúc ấy.
3. Không. Các con của fragment chuyển vào đích và fragment rỗng. Kiểm tra X, Y có cha là đích cùng thứ tự mong muốn; đừng chờ fragment xuất hiện như một Element trong `children`.
4. Chưa. Connectivity chỉ nói node được nối trong một document; nó không chỉ đúng chủ sở hữu nghiệp vụ. Cần kiểm tra `anchor.parentElement === expectedList` và hủy thao tác nếu không đạt, thay vì chèn cạnh mốc ở vùng khác.
5. API trả `undefined`, nên phải giữ biến node trước thao tác. Với nhiều đối số, quá trình chuẩn bị nhóm có thể tác động đến node đã có trước khi bước chèn đích phát sinh lỗi; ứng dụng phải tự thiết kế kiểm tra đầu vào và xử lý lỗi, không dựa vào rollback giả định.
6. Chưa. Đó là bằng chứng quan hệ DOM đã đạt tại mốc đọc. Render, focus và vòng đời nội dung có hợp đồng riêng; chúng cần ca kiểm thử giao diện hoặc nền tảng riêng trên môi trường mục tiêu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lệnh ghi rõ receiver là cha hay node mốc, cùng cha đích được mong đợi.
- [ ] Các hàng mới là `li` con trực tiếp của list, không vô tình lồng vào một hàng có sẵn.
- [ ] Nhóm nhiều đối số có thứ tự đã đối chiếu; không bị đảo do nhiều lượt prepend.
- [ ] Mảng node được trải thành các đối số; chuỗi chỉ mang dữ liệu văn bản của ví dụ.
- [ ] Thao tác chuyển node giữ đúng tham chiếu và không tăng tổng hoặc sinh key mới.
- [ ] Lượt before/after kiểm tra cha trực tiếp của mốc ngay trước khi gọi.
- [ ] Tên rỗng, sai số lượng và vượt giới hạn không thay đổi dữ liệu hay key một phần.
- [ ] Hậu điều kiện của cả nhóm được đọc lại trước khi báo thành công.
- [ ] Thử mốc bị tháo hoặc chuyển vùng, thao tác phục hồi và listener của node đã di chuyển.
- [ ] Báo cáo không khẳng định render hay focus từ kết quả đếm node; vòng đời có cleanup khi tái dùng widget.

## Ghi nhớ

`append` và `prepend` chọn vị trí trong danh sách con của receiver; `before` và `after` chọn vị trí ngang cấp quanh một node mốc. Bài thử có thể chuyển cùng node mà không tạo thêm bài, hoặc chèn các node mới đã được kiểm tra theo nhóm. Thao tác đúng cần cả hợp đồng cây, dữ liệu hợp lệ và một hậu điều kiện được đọc lại, không chỉ một tên API đúng.

## Tài liệu tham khảo

- [WHATWG DOM Standard: ParentNode](https://dom.spec.whatwg.org/#interface-parentnode) và [ChildNode](https://dom.spec.whatwg.org/#interface-childnode) — nguồn chuẩn cho các phương thức, bước chuyển nhóm đầu vào và vị trí chèn.
- [MDN: Element.append()](https://developer.mozilla.org/en-US/docs/Web/API/Element/append) — tra đối số node/chuỗi, nhiều đối số, giá trị trả về và khác biệt với appendChild.
- [MDN: Element.prepend()](https://developer.mozilla.org/en-US/docs/Web/API/Element/prepend) — tra vị trí trước con đầu và đối chiếu các ví dụ thứ tự.
- [MDN: Element.before()](https://developer.mozilla.org/en-US/docs/Web/API/Element/before) và [Element.after()](https://developer.mozilla.org/en-US/docs/Web/API/Element/after) — tra receiver là node mốc và nhánh không có cha.
- [MDN: DocumentFragment](https://developer.mozilla.org/en-US/docs/Web/API/DocumentFragment) — tra cách chuẩn bị một nhóm, chuyển các con và giới hạn của lập luận hiệu năng.
- [MDN: Node.insertBefore()](https://developer.mozilla.org/en-US/docs/Web/API/Node/insertBefore) — đối chiếu mô hình chuyển node đã tồn tại và phân biệt với nhân bản.
