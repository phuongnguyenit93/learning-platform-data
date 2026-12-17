# Quản lý lớp CSS bằng classList

> **Trọng tâm:** Cập nhật đúng các token mà thành phần sở hữu và giữ model, nhãn cùng ngữ nghĩa điều khiển nhất quán. Nguyên tắc cốt lõi là diễn đạt trạng thái đích khi render, rồi kiểm chứng token, cascade và hành vi bằng những bằng chứng riêng.

## Mục tiêu học tập

- Phân biệt token class với chuỗi thuộc tính và cú pháp selector khi chọn API kiểm tra hoặc cập nhật.
- Dự đoán đầu ra của add, remove, toggle và replace, kể cả đối số sai và token cũ vắng mặt.
- Thiết kế render tái lập từ model có kiểu, đồng thời duy trì một token trong nhóm trạng thái loại trừ.
- Kiểm chứng việc giữ các lớp ngoài quyền sở hữu qua nhiều thao tác và khi khôi phục.
- Chẩn đoán riêng lỗi token, CSS, listener và vòng đời bằng snapshot có mốc rõ ràng.

Một thẻ bài học thường mang nhiều lớp cùng lúc: lớp cấu trúc, lớp của hệ thống thiết kế, lớp đánh dấu hoàn thành và lớp biểu thị mức ưu tiên. Khi người học bấm “Đánh dấu hoàn thành”, mã chỉ nên thay phần trạng thái mà tính năng ấy sở hữu. Gán lại cả chuỗi class vì muốn thêm một trạng thái có thể làm mất bố cục hoặc dấu hiệu mà tính năng khác đang dùng.

Bài này thuộc chương **Cập nhật DOM** trong nền tảng JavaScript trình duyệt. Mục tiêu thực tế là cập nhật đúng token, giữ một nguồn trạng thái rõ ràng và tách ba câu hỏi: token có trong DOM chưa, CSS có áp dụng chưa và hành vi của thành phần có đúng chưa. Không cần Fetch, lưu trữ hay thư viện để thử các ví dụ.

## 1. Xem class là các token, không phải chuỗi cần nối tùy ý

Trong HTML sau, một phần tử có ba token class:

```html
<article class="lesson-card border-brand is-done">
  <h2>Cập nhật DOM</h2>
</article>
```

`lesson-card` nhận diện cấu trúc, `border-brand` là kiểu dáng nền và `is-done` diễn đạt trạng thái của ví dụ. Việc phân công này do ứng dụng thiết kế, không phải ý nghĩa được trình duyệt tự gán cho các tên ấy. HTML cho phép dùng class để gom nhóm phần tử; nó không định nghĩa sẵn khái niệm “bài đã hoàn thành”. [HTML Standard mô tả class trong các thuộc tính toàn cục](https://html.spec.whatwg.org/multipage/dom.html#classes).

`element.classList` cung cấp một `DOMTokenList` sống liên kết với thuộc tính class. Khi thuộc tính thay đổi, lần đọc qua danh sách phản ánh trạng thái hiện tại. Nếu cần lưu dữ kiện của một mốc, hãy tạo mảng chuỗi thay vì giữ chính danh sách. [Tài liệu classList của MDN](https://developer.mozilla.org/en-US/docs/Web/API/Element/classList).

```js
const card = document.createElement("article");
card.className = "lesson-card border-brand";
const currentTokens = card.classList;
const before = Array.from(currentTokens);

card.classList.add("is-done");
console.log(currentTokens.contains("is-done")); // true
console.log(before.includes("is-done")); // false
```

Ở đây, `before` chụp **các chuỗi token**, không phải bản sao của Element hay toàn bộ giao diện. Biến `currentTokens` vẫn theo phần tử. Cách chụp này hữu ích khi ghi bằng chứng trước và sau một thao tác, tránh mở một đối tượng trong Console quá muộn rồi đọc nhầm trạng thái hiện hành thành trạng thái cũ.

Với tên `is-done` trong ví dụ, không đưa dấu chấm của selector vào đối số. Dấu chấm trong `.is-done` thuộc cú pháp selector CSS, còn `"is-done"` là dữ liệu truyền vào classList; một dấu chấm có thật trong tên token lại là một phần khác của dữ liệu:

```js
card.classList.add("is-done");
console.log(card.classList.contains("is-done")); // true
console.log(card.matches(".is-done")); // true
```

Đừng dùng phép tìm chuỗi con để thay cho kiểm tra token. Nếu chỉ có `not-ready`, `className.includes("ready")` vẫn có thể cho true, trong khi `classList.contains("ready")` là false. [contains() kiểm tra thành viên của danh sách](https://developer.mozilla.org/en-US/docs/Web/API/DOMTokenList/contains), không suy nghĩa theo tiền tố hay hậu tố.

## 2. Chọn thao tác theo ý định và dạng kết quả

Các lệnh dưới đây làm việc trên một phần tử đã được tìm đúng và đã kiểm tra tồn tại. Chúng không tự tìm Element cho bạn.

| Ý định | Lệnh | Điều cần đọc ở kết quả |
| --- | --- | --- |
| Bảo đảm có một hoặc nhiều token | `list.add("is-done", "has-note")` | Lệnh không dùng giá trị trả về để báo thành công nghiệp vụ |
| Bảo đảm bỏ token | `list.remove("is-done", "has-note")` | Bỏ token không có sẵn vẫn là thao tác hợp lệ |
| Hỏi có token chính xác không | `list.contains("is-done")` | Boolean của token, không phải khả năng nhìn thấy |
| Đảo trạng thái token hiện tại | `list.toggle("is-done")` | Boolean cho biết sau lệnh còn token hay không |
| Chiếu trạng thái mong muốn | `list.toggle("is-done", done)` | Token tồn tại khi `done` là true |
| Đổi tên một token có sẵn | `list.replace("priority-low", "priority-high")` | False nếu token cũ không tồn tại; không tự thêm token mới |

[add()](https://developer.mozilla.org/en-US/docs/Web/API/DOMTokenList/add) bỏ qua token đã có, không nhân đôi nó. [remove()](https://developer.mozilla.org/en-US/docs/Web/API/DOMTokenList/remove) chỉ tác động tới các token được yêu cầu. Nhờ vậy một tính năng có thể cập nhật phần của mình mà không xóa các lớp còn lại.

```js
const card = document.createElement("article");
card.className = "lesson-card border-brand";

card.classList.add("is-done", "is-done");
card.classList.remove("has-note");
console.log(Array.from(card.classList));
// ["lesson-card", "border-brand", "is-done"]

card.classList.remove("is-done");
console.log(card.classList.contains("lesson-card")); // true
```

Mỗi đối số là một token riêng. Chuỗi rỗng không hợp lệ đối với các phép sửa token; một đối số chứa khoảng trắng ASCII cũng không hợp lệ. Ví dụ thêm hai lớp bằng `add("a b")` không tương đương `add("a", "b")`. DOM Standard quy định bước kiểm tra các token trước khi cập nhật danh sách. [Quy tắc DOMTokenList](https://dom.spec.whatwg.org/#interface-domtokenlist).

```js
const card = document.createElement("article");
card.className = "lesson-card";

try {
  card.classList.add("is-done", "priority high");
} catch (error) {
  console.log(error.name); // InvalidCharacterError
}
console.log(card.classList.contains("is-done")); // false

card.classList.add("is-done", "priority-high");
```

Đây là một lệnh add có đối số không hợp lệ, không phải giao dịch bao trùm cả một hàm ứng dụng. Nếu mã đã đổi chữ, model hoặc thuộc tính khác trước lệnh lỗi, những thay đổi ấy không vì vậy tự hoàn tác. Tính năng nên xác thực **toàn bộ đầu vào của chính mình** trước điểm công bố trạng thái mới.

Tên token không nhất thiết là một identifier CSS viết thẳng sau dấu chấm. classList nhận token, còn querySelector nhận ngôn ngữ selector. Với một tên có dấu câu, hãy dùng API kiểm tra token trực tiếp nếu chỉ cần biết thành viên; nếu thực sự dựng selector thì cần xử lý đúng ngữ pháp selector, không đổi dữ liệu đã lưu thành chuỗi đã escape.

## 3. Phân biệt đảo trạng thái với kết xuất trạng thái

Đảo trạng thái phù hợp khi yêu cầu đúng là “đảo giá trị đang có”:

```js
const card = document.createElement("article");
const afterFirst = card.classList.toggle("is-done");
const afterSecond = card.classList.toggle("is-done");
console.log(afterFirst, afterSecond); // true false
```

Nhưng một hàm render có thể được gọi nhiều lần với cùng dữ liệu. Nếu render dùng toggle một đối số, lần gọi thứ hai có thể làm ngược giao diện dù model không đổi. Dạng có `force` giúp mô tả **đích đến** thay vì “lật thêm một lần”. [Hợp đồng toggle()](https://developer.mozilla.org/en-US/docs/Web/API/DOMTokenList/toggle).

```js
function renderDone(card, model) {
  card.classList.toggle("is-done", model.done);
}

const card = document.createElement("article");
const model = { done: true };
renderDone(card, model);
renderDone(card, model);
console.log(card.classList.contains("is-done")); // vẫn true
```

Trong ví dụ này, ứng dụng quy định `model.done` phải là boolean. Không truyền trực tiếp chuỗi nhận từ form hoặc từ dataset vào `force`: chuỗi `"false"` không phải boolean false. Hãy parse và xác thực hợp đồng dữ liệu trước, rồi truyền boolean đã biết. Không để conversion ngầm quyết định trạng thái của nút hay thẻ bài học.

Có hai cách sở hữu trạng thái hợp lý, nhưng phải chọn rõ:

- **DOM là trạng thái của tương tác nhỏ:** handler đảo token rồi dùng boolean trả về để đồng bộ nhãn và ARIA. Cách này chỉ hợp lý khi không có model khác đang quản lý cùng cờ.
- **Model là nguồn chuẩn:** handler đổi model; render dùng `toggle(token, boolean)` để phản chiếu ra DOM. Các lượt render lại cho cùng đầu vào phải cho cùng token trạng thái.

Sản phẩm dưới đây dùng cách thứ hai. Nó không suy `done` bằng cách đọc màu nền, cũng không vừa giữ `state.done` vừa cho một handler khác tự đảo class ngoài luồng.

### Luồng cập nhật có một nguồn trạng thái

Sơ đồ mô tả chính sách của sản phẩm mẫu: model quyết định các token sở hữu, còn phép kiểm tra CSS và bàn phím xác minh những tầng khác. Lượt render không phải một sự kiện người dùng mới và không được tự đảo model.

```mermaid
flowchart TD
    Event["Nhận hành động từ đúng instance"] --> Current{"Instance còn sở hữu vùng DOM?"}
    Current -->|Không| Ignore["Bỏ qua callback cũ"]
    Current -->|Có| Validate["Đọc và xác thực lựa chọn"]
    Validate --> Valid{"Đầu vào thuộc hợp đồng?"}
    Valid -->|Không| Keep["Giữ model và báo lỗi"]
    Valid -->|Có| Model["Cập nhật model có kiểu"]
    Model --> Flags["Chiếu cờ bằng toggle có force"]
    Flags --> Priority["Đồng bộ đúng một token ưu tiên"]
    Priority --> Labels["Đồng bộ nhãn và aria-pressed"]
    Labels --> Snapshot["Chụp model và tập token hiện tại"]
    Snapshot --> Verify["Đối chiếu CSS và hành vi thực tế"]
```

## 4. Nhóm trạng thái loại trừ cần một quy tắc riêng

Giả sử một thẻ chỉ được có đúng một ưu tiên trong `priority-low`, `priority-normal`, `priority-high`. classList không tự biết ba token ấy loại trừ nhau. Lệnh `add("priority-high")` không bỏ hai token còn lại.

[replace()](https://developer.mozilla.org/en-US/docs/Web/API/DOMTokenList/replace) giúp diễn đạt việc đổi một token cụ thể, nhưng không phải lệnh “upsert” và không phải bộ máy trạng thái:

```js
const card = document.createElement("article");
card.className = "lesson-card priority-low";

console.log(card.classList.replace("priority-low", "priority-high")); // true
console.log(card.classList.replace("priority-normal", "priority-low")); // false
console.log(card.classList.contains("priority-low")); // false
```

Khi token cũ vắng, bạn cần quyết định theo hợp đồng: đó là lỗi phải báo, hay render có quyền tái đồng bộ từ model? Không mặc định false là “đã chuyển sang token mới”. Một lượt render hoàn chỉnh có thể bảo đảm đúng một thành viên của nhóm đã sở hữu:

```js
function renderPriority(card, priority) {
  const known = ["priority-low", "priority-normal", "priority-high"];
  const target = `priority-${priority}`;
  if (!known.includes(target)) {
    throw new TypeError("Mức ưu tiên không hợp lệ");
  }
  for (const token of known) {
    card.classList.toggle(token, token === target);
  }
}
```

Hàm chỉ quản lý ba token được liệt kê, giữ nguyên lớp cấu trúc và lớp trang trí khác. Nó không nhận một chuỗi class tự do từ người dùng. Một enum nhỏ có giới hạn rõ ràng giúp kiểm thử các chuyển trạng thái và giải thích đầu ra tốt hơn việc cho phép dữ liệu tùy ý sửa mọi token của thành phần.

## 5. Sản phẩm mẫu: thẻ bài học giữ đúng lớp mà từng phần sở hữu

### Dữ kiện và cách chạy

Tạo hai tệp dưới đây trong một thư mục thử nghiệm riêng rồi mở qua máy chủ HTTP tĩnh của môi trường phát triển. Trang không Fetch, không ghi bộ nhớ và không thay đổi dữ liệu tài khoản.

Một thẻ bài học có tên cố định “Quản lý lớp CSS”. Trạng thái ban đầu là chưa hoàn thành, bố cục thường và ưu tiên thường. Có bốn thao tác: đảo hoàn thành, đảo bố cục gọn, áp dụng ưu tiên đã chọn và khôi phục trạng thái ban đầu. Mọi render phải giữ hai token nền `lesson-card`, `border-brand`.

Đầu ra ban đầu trong báo cáo phải có `done: false`, `compact: false`, `priority: "normal"` và chỉ một token ưu tiên. Hai nút bật/tắt có `aria-pressed="false"`. Đổi ưu tiên không được làm mất cờ hoàn thành; khôi phục không được xóa lớp ngoài quyền sở hữu của thành phần.

### Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn thử classList</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 58rem; margin: 2rem auto; padding: 0 1rem; }
    button, select { font: inherit; }
    button { margin: .25rem; padding: .5rem .75rem; }
    .lesson-card { padding: 1.2rem; border: 2px solid; border-radius: .7rem; }
    .border-brand { border-color: #245a80; }
    .lesson-card.is-done { background: #e5f4ea; }
    .lesson-card.is-compact { padding: .5rem; }
    .lesson-card.is-compact p { margin: .3rem 0; }
    .priority-badge { display: inline-block; padding: .2rem .5rem; border-radius: .3rem; }
    .priority-low .priority-badge { background: #e8edf2; color: #1d3445; }
    .priority-normal .priority-badge { background: #e3eef9; color: #173d66; }
    .priority-high .priority-badge { background: #fff0c5; color: #513900; }
    .external-marker { outline: 2px dashed #71439b; outline-offset: 4px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f3f5f7; padding: 1rem; }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main id="class-board">
    <h1>Bàn thử classList</h1>
    <article id="lesson-card" class="lesson-card border-brand priority-normal">
      <h2>Quản lý lớp CSS</h2>
      <p id="completion-label">Chưa hoàn thành</p>
      <p>Mức ưu tiên: <strong id="priority-label" class="priority-badge">Thường</strong></p>
      <p>Đổi từng trạng thái mà không thay toàn bộ thuộc tính class.</p>
    </article>

    <div>
      <button id="done-button" type="button" aria-pressed="false">Đánh dấu hoàn thành</button>
      <button id="compact-button" type="button" aria-pressed="false">Bố cục gọn</button>
    </div>
    <div>
      <label for="priority-input">Ưu tiên muốn áp dụng</label>
      <select id="priority-input">
        <option value="low">Thấp</option>
        <option value="normal" selected>Thường</option>
        <option value="high">Cao</option>
      </select>
      <button id="apply-button" type="button">Áp dụng ưu tiên</button>
      <button id="reset-button" type="button">Khôi phục trạng thái</button>
    </div>
    <p id="notice" role="status"></p>
    <pre id="snapshot" aria-label="Ảnh chụp trạng thái"></pre>
  </main>
</body>
</html>
```

### Tệp `app.js`

```js
function mountClassBoard(doc) {
  const view = doc.defaultView;
  if (!view) throw new Error("Cần Document của một cửa sổ");

  const ids = {
    root: "class-board",
    card: "lesson-card",
    completion: "completion-label",
    priorityLabel: "priority-label",
    doneButton: "done-button",
    compactButton: "compact-button",
    priorityInput: "priority-input",
    applyButton: "apply-button",
    resetButton: "reset-button",
    notice: "notice",
    snapshot: "snapshot"
  };
  const refs = Object.fromEntries(
    Object.entries(ids).map(([key, id]) => [key, doc.getElementById(id)])
  );
  const missing = Object.keys(refs).filter(key => !refs[key]);
  if (missing.length) throw new Error(`Thiếu phần tử: ${missing.join(", ")}`);

  for (const [key, node] of Object.entries(refs)) {
    if (!(node instanceof view.HTMLElement)) {
      throw new Error(`Sai loại phần tử: ${key}`);
    }
    if (key !== "root" && !refs.root.contains(node)) {
      throw new Error(`Phần tử ngoài board: ${key}`);
    }
  }
  const buttonKeys = ["doneButton", "compactButton", "applyButton", "resetButton"];
  if (buttonKeys.some(key => !(refs[key] instanceof view.HTMLButtonElement))) {
    throw new Error("Điều khiển hành động phải là button");
  }
  if (!(refs.priorityInput instanceof view.HTMLSelectElement)) {
    throw new Error("Điều khiển ưu tiên phải là select");
  }
  if (!refs.card.classList.contains("lesson-card") ||
      !refs.card.classList.contains("border-brand")) {
    throw new Error("Thẻ thiếu các lớp nền bắt buộc");
  }

  const priorities = new Map([
    ["low", { token: "priority-low", label: "Thấp" }],
    ["normal", { token: "priority-normal", label: "Thường" }],
    ["high", { token: "priority-high", label: "Cao" }]
  ]);
  const state = { done: false, compact: false, priority: "normal" };
  let active = true;

  function isCurrent() {
    return active && refs.root.isConnected &&
      doc.getElementById(ids.root) === refs.root &&
      Object.values(refs).every(node =>
        node === refs.root || refs.root.contains(node)
      );
  }

  function render() {
    if (!isCurrent()) return false;
    const selected = priorities.get(state.priority);
    refs.card.classList.toggle("is-done", state.done);
    refs.card.classList.toggle("is-compact", state.compact);
    for (const { token } of priorities.values()) {
      refs.card.classList.toggle(token, token === selected.token);
    }

    refs.completion.textContent = state.done ? "Đã hoàn thành" : "Chưa hoàn thành";
    refs.priorityLabel.textContent = selected.label;
    refs.doneButton.setAttribute("aria-pressed", String(state.done));
    refs.compactButton.setAttribute("aria-pressed", String(state.compact));
    refs.priorityInput.value = state.priority;
    refs.snapshot.textContent = JSON.stringify({
      model: { ...state },
      classAttribute: refs.card.getAttribute("class"),
      tokens: Array.from(refs.card.classList),
      doneToken: refs.card.classList.contains("is-done"),
      priorityTokens: Array.from(priorities.values(), item => item.token)
        .filter(token => refs.card.classList.contains(token))
    }, null, 2);
    return true;
  }

  function onDone() {
    if (!isCurrent()) return;
    state.done = !state.done;
    render();
    refs.notice.textContent = state.done ? "Đã đánh dấu hoàn thành." : "Đã bỏ dấu hoàn thành.";
  }

  function onCompact() {
    if (!isCurrent()) return;
    state.compact = !state.compact;
    render();
    refs.notice.textContent = state.compact ? "Đã dùng bố cục gọn." : "Đã dùng bố cục thường.";
  }

  function onApply() {
    if (!isCurrent()) return;
    const next = refs.priorityInput.value;
    if (!priorities.has(next)) {
      refs.notice.textContent = "Mức ưu tiên không hợp lệ; trạng thái cũ được giữ.";
      return;
    }

    const oldToken = priorities.get(state.priority).token;
    const newToken = priorities.get(next).token;
    const replaced = refs.card.classList.replace(oldToken, newToken);
    state.priority = next;
    render();
    refs.notice.textContent = replaced
      ? `Đã áp dụng ưu tiên ${priorities.get(next).label.toLowerCase()}.`
      : "Token cũ đã vắng; đã đồng bộ lại nhóm ưu tiên từ lựa chọn hợp lệ.";
  }

  function onReset() {
    if (!isCurrent()) return;
    state.done = false;
    state.compact = false;
    state.priority = "normal";
    render();
    refs.notice.textContent = "Đã khôi phục các trạng thái do board sở hữu.";
  }

  const bindings = [
    [refs.doneButton, onDone],
    [refs.compactButton, onCompact],
    [refs.applyButton, onApply],
    [refs.resetButton, onReset]
  ];
  for (const [button, handler] of bindings) {
    button.addEventListener("click", handler);
  }
  render();
  refs.notice.textContent = "Sẵn sàng. Chưa có thay đổi được lưu ra ngoài trang.";

  return {
    readState: () => ({ ...state }),
    render,
    dispose() {
      if (!active) return;
      active = false;
      for (const [button, handler] of bindings) {
        button.removeEventListener("click", handler);
      }
    }
  };
}

try {
  mountClassBoard(document);
} catch (error) {
  console.error("Không thể khởi tạo bàn thử classList:", error);
}
```

### Đối chiếu đầu ra qua một chuỗi thao tác

1. Mở trang mới: báo cáo model là false, false, normal. Thẻ có ba token nền/ưu tiên như HTML; không có `is-done` hoặc `is-compact`.
2. Bấm hoàn thành: model.done là true, token `is-done` xuất hiện, nhãn đổi và nút có `aria-pressed="true"`.
3. Bấm bố cục gọn: thêm `is-compact`; cờ hoàn thành vẫn true. Hai trạng thái độc lập không xóa nhau.
4. Chọn Cao rồi áp dụng: chỉ `priority-high` trong nhóm ưu tiên; các token nền và hai cờ vẫn còn.
5. Bấm khôi phục: chỉ các trạng thái sở hữu quay về false, false, normal. Các phần tử vẫn là những đối tượng DOM ban đầu, không dựng lại article hay button.

Thay đổi select **chưa** thay model ưu tiên trước khi bấm áp dụng. Đây là sự phân biệt giữa dữ liệu đang chọn và dữ liệu đã công bố. Nếu gọi render trước khi áp dụng, select được đưa về model; đó là chính sách của bản thử nghiệm, không phải hành vi bắt buộc của classList.

### Vì sao tổ chức theo cách này?

- **Sửa theo quyền sở hữu:** render chỉ ghi hai cờ và ba token ưu tiên. Lớp `border-brand` không bị gán lại sau mỗi click; tính năng không có quyền quét sạch mọi class trên card.
- **Một model có kiểu:** boolean là boolean, ưu tiên là một thành viên Map. Không cần parse ngược chữ hiển thị hoặc dùng màu để quyết định trạng thái tiếp theo.
- **Có render tái lập:** gọi render nhiều lần với model không đổi không làm đảo trạng thái. Nó cũng sửa token ưu tiên dư do một thí nghiệm thủ công tạo ra, nhưng không tự “sửa” các lớp không do board sở hữu.
- **Nhãn và ngữ nghĩa đi cùng trạng thái:** đổi màu là chưa đủ. Hai nút có trạng thái pressed tương ứng, nhãn bài đọc được bằng chữ. Dùng button gốc để có hành vi bàn phím của điều khiển, không chỉ gắn click lên div.
- **Ranh giới vòng đời rõ:** instance giữ đúng root và refs đã kiểm tra. Nếu thay root, callback cũ không tự tìm một root trùng id rồi ghi tiếp. Nơi quản lý phải dispose instance cũ trước khi mount lại.

Các ID của fixture phải duy nhất trong tài liệu. Ví dụ kiểm tra phần tử tìm được, không phải bộ kiểm toán mọi ID trên một ứng dụng lớn. Nó cũng giả định chỉ mount một lần và không có mã ngoài thay các anchor bên trong instance đang sống. Không dùng các điều kiện giả định ấy để cho rằng kiểm tra class đã kiểm chứng toàn bộ DOM.

### Các nhánh biên có thể kiểm chứng

Trong một bản sao thử nghiệm, chạy ở Console:

```js
const card = document.getElementById("lesson-card");
card.classList.add("external-marker");
```

Bấm hoàn thành, đổi ưu tiên, rồi khôi phục. Đường outline của `.external-marker` phải còn. Báo cáo sau render phải vẫn có token ấy. Đây là phép thử phần quyền sở hữu, không phải một token nghiệp vụ mới của board.

Tiếp theo, xóa token ưu tiên hiện hành của bản sao qua Elements, rồi chọn một mức hợp lệ và áp dụng. `replace()` có thể trả false; render vẫn phải tạo đúng một token ưu tiên theo lựa chọn. Thông báo phải nói đã đồng bộ lại, không giả định token cũ luôn có.

Thử thêm một option có `value="urgent"` trong bản sao, chọn nó và bấm áp dụng. Model và các token ưu tiên hợp lệ trước đó không đổi; thông báo dữ liệu không hợp lệ xuất hiện. Không lấy giá trị select rồi nối trực tiếp thành một class chưa nằm trong bảng cho phép.

Ở bản sao khác, đổi `id="snapshot"` trong HTML rồi tải lại. Console phải báo thiếu snapshot và các nút không được gắn một phần handler. Chờ thêm `load` không thể sửa một id viết sai. Khôi phục HTML ban đầu trước lượt thử khác.

## 6. Token đúng chưa chứng minh kiểu dáng hoặc hành vi đúng

Trình duyệt cập nhật class trong DOM trước khi các dòng JavaScript tiếp theo đọc nó. Điều đó không đồng nghĩa một hình ảnh mới đã được vẽ lên màn hình giữa từng lệnh. Khi chẩn đoán, tách bằng chứng:

| Điều cần xác nhận | Bằng chứng phù hợp trong bản thử nghiệm |
| --- | --- |
| Đúng Element | ID, root sở hữu và quan hệ cây |
| Đúng token | `Array.from(card.classList)` và `contains()` |
| Đúng selector CSS | Rule khớp trong Styles của DevTools |
| Đúng giá trị kiểu | Rule thắng và Computed của chính phần tử |
| Đúng trạng thái nút | Nhãn, aria-pressed, thao tác bàn phím |
| Đúng dữ liệu | Snapshot model và kết quả của một chuỗi thao tác |

Class ở sau trong chuỗi thuộc tính không được xem là quy tắc “thắng CSS”. Ví dụ `class="a b"` và `class="b a"` đều có cùng hai class để selector khớp; việc chọn declaration phụ thuộc cascade, không phải thứ tự các token. [Selectors định nghĩa phép khớp class](https://drafts.csswg.org/selectors/#class-html); [CSS Cascade mô tả việc chọn declaration](https://drafts.csswg.org/css-cascade/#cascade-sort).

Nếu `is-done` đã có nhưng không thấy màu nền, hãy mở Styles xem stylesheet có tải không, selector có đang áp vào đúng article không và rule có bị ghi đè không. Đừng gọi `add("is-done")` trong timer nhiều lần để chữa một vấn đề cascade. Ngược lại, màu xanh tình cờ do một rule khác cũng không chứng minh model.done là true.

Tương tự, `is-disabled` chỉ là tên class do ứng dụng đặt. Nó không tự làm button bị vô hiệu hóa. Khi thật sự cần khóa một button, dùng API trạng thái của điều khiển theo yêu cầu sản phẩm; đừng chỉ giảm opacity rồi để hành động vẫn chạy. Bản thử nghiệm này dùng `is-done` trên article, không dùng class để giả lập quyền truy cập hay trạng thái bảo mật.

## 7. Chẩn đoán thay đổi ngoài ý muốn và nhóm công việc đang sống

Một thao tác sửa class thường có ít dòng, nhưng lỗi có thể nằm ở chỗ **ai đã gọi nó** hoặc **nhóm nào đang được duyệt**.

- Nếu class đổi hai lần sau một click, kiểm tra instance có mount lặp và gắn trùng listener không. `toggle()` không tự sinh lần click thứ hai.
- Nếu cờ vừa sửa đã mất, tìm nơi gán `className`, `classList.value` hoặc toàn thuộc tính class. Những đường ghi cả danh sách cần có quyền sở hữu phù hợp.
- Nếu model và token lệch nhau, xác định một nơi được quyền đổi model và một nơi render. Không vá bằng cách đọc lại DOM ngẫu nhiên từ nhiều callback.
- Nếu nhóm phần tử co lại khi đang xử lý, chốt xem công việc cần nhóm ban đầu hay nhóm hiện tại sau mỗi lượt.

Ví dụ sau muốn bỏ `is-done` khỏi **mọi phần tử đang có cờ tại lúc bắt đầu**. Việc chụp thành viên làm ý định rõ ràng:

```js
function clearDoneAtStart(root) {
  const members = Array.from(root.getElementsByClassName("is-done"));
  for (const card of members) {
    card.classList.remove("is-done");
  }
  return members.length;
}
```

Mảng chứa tham chiếu Element; nó không đóng băng node hay giữ nguyên quyền sở hữu mãi. Trong một luồng có await hoặc mã ngoài thay cây, trước khi sửa phải kiểm tra lại ranh giới và phiên làm việc. Hàm trên là một thao tác đồng bộ nhỏ trên cây thử nghiệm do chính mã sở hữu. Nó không được dùng như cách xóa mọi cờ của thành phần khác trong toàn document.

Khi chỉ cần ghi lại tập token trước khi thay, cũng dùng mảng chuỗi. So sánh theo thành viên mong đợi thay vì bắt buộc một chuỗi class có đúng từng dấu cách hoặc đúng một thứ tự do thao tác khác tạo ra. Những phép kiểm tra nghiệp vụ thường quan tâm “có A, không B, giữ C” hơn là cách serialize khoảng trắng trong thuộc tính.

## Lỗi thường gặp và cách sửa

Mỗi hàng cần một fixture sạch. Ghi model trước thao tác, token trước/sau và số lần handler chạy; không lấy việc giao diện chưa đổi màu làm kết luận rằng classList đã thất bại.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Thêm trạng thái bằng cách gán toàn bộ className thành is-done. | Lệnh ghi toàn danh sách làm mất lớp cấu trúc và lớp do tính năng khác sở hữu. | Dùng add hoặc toggle có force cho token thuộc quyền mình; thêm external-marker trước lượt thử và xác nhận nó còn sau reset. |
| Gọi add với một đối số chứa cả hai lớp, chẳng hạn priority high. | Một đối số là một token; khoảng trắng ASCII khiến lệnh ném InvalidCharacterError thay vì thêm hai lớp. | Chọn tên token hợp lệ hoặc truyền hai đối số riêng. Thử đối số sai trong một lần gọi và xác nhận chưa có token hợp lệ cùng lệnh được thêm. |
| Hàm render gọi toggle một đối số dù model không đổi. | Mỗi lượt render đảo token hiện hành, nên gọi lại làm giao diện đi ngược dữ liệu. | Truyền boolean đích bằng toggle(token, boolean); gọi render ba lần và đối chiếu model cùng token sau mỗi lượt. |
| Truyền chuỗi false từ dữ liệu vào force rồi chờ token bị bỏ. | Chuỗi không rỗng được chuyển thành true; nó không phải boolean false. | Parse theo danh sách giá trị được chấp nhận trước khi ghi model. Kiểm thử riêng true, false và dữ kiện bị từ chối. |
| Coi replace trả false là đã thêm token mới. | Token cũ vắng nên không có phép thay; giao diện có thể giữ ưu tiên cũ hoặc không có ưu tiên. | Chọn báo lỗi hoặc render lại nhóm token sở hữu từ model. Kiểm tra đồng thời boolean trả về và tập token, không chỉ nội dung thông báo. |
| Thêm priority-high nhưng vẫn giữ priority-low. | API không biết các class này loại trừ nhau; hai rule có thể cùng khớp. | Giới hạn enum và đồng bộ toàn nhóm đã sở hữu. Đếm token thuộc nhóm sau mỗi chuyển mức; kết quả phải đúng một, kể cả khi ban đầu có token dư. |
| Token đã đúng nhưng màu sai hoặc một click đảo hai lần. | Trường hợp đầu có thể do cascade; trường hợp sau có thể do mount lặp. Gọi add trong timer không xử lý đúng nguyên nhân. | Xem rule thắng trong Styles/Computed cho lỗi CSS; kiểm tra số handler, dispose và quyền sở hữu instance cho lỗi vòng đời. Tái hiện lại một click sau khi sửa. |

## Bài thực hành

Các bài độc lập; tải lại bản gốc hoặc tạo Element mới giữa các ca. Mọi tên và lớp dưới đây là dữ kiện học tập. Với phép so sánh token, so theo thành viên, không bắt một thứ tự serialize không phục vụ yêu cầu.

1. **Thêm không phải đếm.** Tạo article mới có lesson-card và border-brand. Gọi add với is-done hai lần, remove với is-done một lần. Nộp ba tập token sau từng lệnh và giải thích vì sao một lần remove là đủ.
2. **Render không đảo model.** Dùng sản phẩm mẫu ở trạng thái mặc định. Bấm hoàn thành một lần, rồi áp dụng normal ba lần. Nộp model cuối, token thuộc nhóm ưu tiên, trạng thái aria-pressed của nút hoàn thành và một cách kiểm tra rằng các lượt áp dụng không gắn thêm listener.
3. **Token cũ bị thiếu.** Tạo Element mới chỉ có priority-low. Gọi replace từ priority-normal sang priority-high. Nộp boolean, tập token và hàm đồng bộ nhận enum low/normal/high để chọn high mà vẫn giữ token external-marker nếu nó được thêm trước đó. Thử thêm đầu vào urgent và nêu trạng thái cần giữ.
4. **Ranh giới reset.** Trong bản sao của sản phẩm, thêm external-marker, bấm hoàn thành, bật gọn, áp dụng high rồi khôi phục. Nộp tập token sở hữu, các token phải được giữ và giải thích lỗi nếu onReset thay bằng phép gán className chỉ còn lesson-card.
5. **Nhóm công việc đang co lại.** Tạo một section riêng có ba article cùng mang class is-done; giữ một biến tới getElementsByClassName của section và một mảng snapshot của nhóm đó. Chạy clearDoneAtStart(section). Nộp số trả về, length của hai biến sau lệnh, số article còn trong section và số token is-done cuối cùng. Giải thích vì sao một vòng lặp tăng chỉ số trên danh sách sống có thể bỏ sót.

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

1. Sau add đầu là {lesson-card, border-brand, is-done}; sau add thứ hai vẫn cùng tập; sau remove còn {lesson-card, border-brand}. Danh sách token không lưu số lần thêm, nên bỏ một token hiện hữu không cần “cân bằng” hai lần add.
2. Model cuối là done true, compact false, priority normal. Chỉ priority-normal thuộc nhóm ưu tiên, is-done vẫn có, nút hoàn thành có aria-pressed bằng chuỗi true. Điểm gắn listener chỉ nằm trong mount; ở test, theo dõi số lần đăng ký qua mock hoặc bấm hoàn thành thêm đúng một lần và kiểm tra done chuyển về false, không bị đảo hai lần. Không mount lại để mô phỏng render.
3. replace trả false, phần tử vẫn chỉ có priority-low; high chưa được thêm. Hàm dưới đây kiểm tra trước toàn bộ enum, chỉ đồng bộ nhóm của nó và giữ external-marker. Với urgent, hàm ném trước khi ghi nên tập token trước đó được giữ.

```js
function syncPriority(card, next) {
  const known = new Map([
    ["low", "priority-low"],
    ["normal", "priority-normal"],
    ["high", "priority-high"]
  ]);
  if (!known.has(next)) throw new TypeError("Ưu tiên không hợp lệ");
  const target = known.get(next);
  for (const token of known.values()) {
    card.classList.toggle(token, token === target);
  }
}
```

4. Sau reset, is-done và is-compact đều vắng, nhóm ưu tiên chỉ còn priority-normal. lesson-card, border-brand và external-marker vẫn có. Gán lại toàn className chỉ còn lesson-card làm mất hai lớp ngoài nhóm trạng thái và không còn token ưu tiên đích; reset đã vượt quyền và làm DOM lệch model.
5. Hàm trả 3, danh sách sống có length 0, mảng snapshot vẫn có length 3, section vẫn có 3 article và không article nào còn is-done. Mảng giữ tham chiếu node, không giữ việc chúng còn khớp class. Với vòng tăng chỉ số, sau khi bỏ cờ khỏi phần tử đầu, các thành viên còn lại dồn chỉ số; bước tăng có thể nhảy qua phần tử vừa dồn về vị trí trước.

</details>

## Câu hỏi tự kiểm tra

Trả lời bằng hợp đồng API và điều kiện của ví dụ, không chỉ bằng tên một phương thức.

1. Một thẻ chỉ có not-ready. Vì sao kiểm tra className bằng tìm chuỗi con ready không tương đương contains với token ready?
2. toggle trả false có tự chứng minh thao tác thất bại không? Cần đọc boolean này như thế nào?
3. Với token ban đầu vắng, truyền chuỗi false làm force cho toggle có cho cùng kết quả với boolean false không? Nên chuyển dữ liệu ở bước nào?
4. Giữ const tokens bằng card.classList và const before bằng Array.from(tokens), rồi mã khác thêm một class. Hai biến phản ánh những mốc nào; const có làm chúng bất biến không?
5. Một thẻ có cả a và b. Đổi thứ tự hai token có phải cách đáng tin cậy để cho rule của b thắng không? Bằng chứng nào phù hợp để kiểm tra màu cuối?
6. Tạo class is-disabled trên button rồi đổi opacity có tự khóa được thao tác không? Vì sao token và ngữ nghĩa điều khiển phải kiểm tra riêng?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. Tìm chuỗi con thấy ready nằm trong not-ready, trong khi contains hỏi thành viên chính xác và trả false. Cần chọn phép kiểm tra theo token, không theo một phần ký tự của tên lớp khác.
2. Không. Boolean cho biết token có mặt sau lệnh; false có thể chính là đầu ra mong muốn khi bỏ cờ. Thành công nghiệp vụ còn phụ thuộc model, nhãn và điều kiện ứng dụng đã xác định.
3. Không. Chuỗi false không rỗng nên được chuyển thành true; boolean false yêu cầu bỏ hoặc giữ vắng token. Parse và xác thực ở biên nhận dữ liệu trước khi đưa boolean vào model và render.
4. tokens là góc nhìn sống của class trên cùng card, còn before giữ các chuỗi tại lúc tạo mảng. const chỉ ngăn gán lại biến; nó không đóng băng DOMTokenList, Element hoặc chính mảng.
5. Không. Thứ tự các class trong thuộc tính không phải thứ tự ưu tiên declaration. Kiểm tra rule khớp, declaration thắng và giá trị Computed của đúng phần tử, thay vì gọi lại add để sửa một lỗi cascade.
6. Không. Tên lớp chỉ có ý nghĩa mà CSS và ứng dụng đã quy định; opacity không làm button bị disabled. Dùng trạng thái của điều khiển khi sản phẩm yêu cầu khóa và thử lại khả năng kích hoạt, focus cùng thông tin hỗ trợ tiếp cận trong trình duyệt.

</details>

Để kiểm thử ví dụ tự động, có thể truyền Document thử nghiệm vào mountClassBoard, giữ controller trả về và kiểm tra readState cùng DOM sau mỗi hành động. Kiểm tra cả dispose: callback không được thay model nữa và render trả false. Test model hoặc DOM giả lập không thay được việc mở bản HTML trong trình duyệt mục tiêu để xem cascade, focus, bàn phím và thông tin accessibility.

## Checklist nghiệm thu

- [ ] Mỗi token được phân loại rõ là lớp nền, lớp ngoài quyền sở hữu hay trạng thái của board.
- [ ] Không gán lại toàn className để xử lý riêng một cờ hoặc một nhóm ưu tiên.
- [ ] Cùng model qua nhiều lượt render cho cùng tập token sở hữu, không tự đảo trạng thái.
- [ ] Force nhận boolean đã kiểm tra, không nhận trực tiếp chuỗi từ dữ liệu.
- [ ] Mỗi chuyển mức hợp lệ để lại đúng một token ưu tiên và giữ các token ngoài nhóm.
- [ ] Ca token cũ vắng xử lý đúng boolean của replace và đồng bộ lại hoặc báo lỗi rõ ràng.
- [ ] Đối số rỗng hoặc có whitespace ASCII bị kiểm tra; không công bố model mới trước dữ liệu sai.
- [ ] Nhãn và aria-pressed được đối chiếu sau bật, tắt, thay ưu tiên và reset.
- [ ] Dispose hoặc thay root làm callback cũ mất quyền cập nhật; mount không bị lặp trong fixture.
- [ ] Đã thử giữ external-marker, kiểm tra CSS thắng và kích hoạt nút bằng bàn phím trên trình duyệt mục tiêu trước khi xuất bản thực tế.

## Ghi nhớ

classList giúp diễn đạt thay đổi ở mức token thay vì thao tác chuỗi tùy ý. Quyết định quan trọng hơn tên phương thức là ai sở hữu token, model nào quyết định trạng thái và bằng chứng nào xác nhận đầu ra. Dùng toggle có force cho render, xử lý đúng boolean của replace và giữ CSS, ngữ nghĩa điều khiển cùng vòng đời trong những hợp đồng riêng có thể kiểm thử.

## Tài liệu tham khảo

- [WHATWG DOM Standard: DOMTokenList](https://dom.spec.whatwg.org/#interface-domtokenlist) — tra mô hình tập token, validation và thuật toán các phương thức.
- [WHATWG HTML Standard: Classes](https://html.spec.whatwg.org/multipage/dom.html#classes) — tra vai trò thuộc tính class trong tài liệu HTML.
- [MDN: Element.classList](https://developer.mozilla.org/en-US/docs/Web/API/Element/classList) — đối chiếu danh sách sống, truy cập token và các cách sửa toàn danh sách.
- [MDN: DOMTokenList.toggle](https://developer.mozilla.org/en-US/docs/Web/API/DOMTokenList/toggle) và [replace](https://developer.mozilla.org/en-US/docs/Web/API/DOMTokenList/replace) — tra boolean trả về và khác biệt giữa đích đến với đổi tên token có sẵn.
- [MDN: DOMTokenList.add](https://developer.mozilla.org/en-US/docs/Web/API/DOMTokenList/add), [remove](https://developer.mozilla.org/en-US/docs/Web/API/DOMTokenList/remove), [contains](https://developer.mozilla.org/en-US/docs/Web/API/DOMTokenList/contains) — tra đối số, tính thành viên và ngoại lệ liên quan token.
- [Selectors Level 4](https://drafts.csswg.org/selectors/#class-html) và [CSS Cascading and Inheritance](https://drafts.csswg.org/css-cascade/#cascade-sort) — phân biệt điều kiện selector với quy tắc chọn giá trị kiểu dáng.
