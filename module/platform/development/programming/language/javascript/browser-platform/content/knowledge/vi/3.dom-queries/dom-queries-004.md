# Kiểm tra phần tử với matches và tìm tổ tiên với closest

> **Trọng tâm:** Từ một phần tử, tách phép kiểm tra điều kiện khỏi việc tìm chủ sở hữu gần nhất và khỏi quyền quản lý vùng giao diện. Nguyên tắc cốt lõi là xác minh target, control, vùng sở hữu và cấu trúc hàng trước khi thay đổi trạng thái; selector khớp không thay thế các điều kiện ấy.

## Mục tiêu học tập

- Chọn đúng giữa `matches()`, `closest()` và truy vấn xuống cây theo đầu vào cùng dạng kết quả cần dùng.
- Dự đoán ứng viên gần nhất, trường hợp tính cả chính mình và kết quả của selector list mà không suy thứ tự ưu tiên từ dấu phẩy.
- Thiết kế event delegation nhận cả nhãn lồng trong button nhưng không điều khiển bảng con hoặc hàng ngoài vùng quản lý.
- Phân biệt selector sai cú pháp, không khớp, tham chiếu tách rời và trạng thái không cho phép thao tác.
- Kiểm chứng đồng bộ class, nhãn và ARIA của một hàng sau lượt bấm, kèm các nhánh cấu trúc lỗi và giới hạn số bài.


Khi người học bấm vào chữ hoặc biểu tượng bên trong một nút, ứng dụng thường cần trả lời hai câu hỏi khác nhau: “Đây có phải điều khiển mà bảng quản lý không?” và “Điều khiển này thuộc bài học nào?”. Cố giải cả hai bằng một chuỗi `parentElement.parentElement` khiến mã phụ thuộc vào số lớp bọc của giao diện. Ngược lại, truy vấn lại toàn bộ tài liệu có thể chọn một bài khác hoặc một thành phần lồng bên trong.

Bài học thuộc chương **Truy vấn DOM** của nền tảng JavaScript trong trình duyệt. Ta tập trung vào việc kiểm tra một phần tử đã có, lần lên cây để tìm chủ sở hữu, rồi ràng buộc kết quả trong đúng thành phần. Nội dung không yêu cầu thư viện, không gọi API và không gửi dữ liệu ra ngoài trang. Các quy tắc về trạng thái bài học trong ví dụ là hợp đồng của ứng dụng thử nghiệm, không phải quy tắc chung của DOM.

## 1. Tách phép kiểm tra khỏi phép tìm kiếm

Bốn thao tác sau có hướng và kiểu kết quả khác nhau:

| Nhu cầu tại chỗ dùng | Công cụ | Dạng kết quả cần xử lý |
| --- | --- | --- |
| Có sẵn một phần tử, cần kiểm tra nó theo selector | `element.matches(selector)` | `true` hoặc `false` |
| Có sẵn một phần tử, cần chính nó hoặc tổ tiên gần nhất phù hợp | `element.closest(selector)` | Một Element hoặc `null` |
| Có một gốc, cần phần tử con cháu đầu tiên phù hợp | `root.querySelector(selector)` | Một Element hoặc `null` |
| Có một gốc, cần danh sách con cháu phù hợp tại lúc truy vấn | `root.querySelectorAll(selector)` | NodeList tĩnh |

`matches()` không đi xuống tìm phần tử con. `closest()` thử phần tử nhận lời gọi trước, sau đó mới lần lên các cha là Element. Cả hai phân tích selector và có thể ném `SyntaxError` khi cú pháp không hợp lệ. Đây là hợp đồng được định nghĩa ở [DOM Standard: Element](https://dom.spec.whatwg.org/#dom-element-closest).

Dùng fixture nhỏ này trong một trang thử nghiệm:

```html
<section class="course-panel">
  <article id="lesson-dom" class="lesson">
    <h2>Truy vấn DOM</h2>
    <button type="button" class="action" data-action="inspect">
      <span class="button-label">Xem bài</span>
    </button>
  </article>
</section>
```

Trong Console, đọc các phép kiểm tra sau sau khi fixture đã được phân tích:

```js
const row = document.getElementById("lesson-dom");
const button = row.querySelector("button");
const label = button.querySelector("span");

console.log(row.matches(".lesson"));                 // true
console.log(row.matches("button"));                 // false
console.log(button.matches(".lesson .action"));      // true
console.log(label.matches("button"));               // false
console.log(label.closest("button") === button);    // true
console.log(row.closest(".lesson") === row);         // true
console.log(label.closest("aside"));                // null
```

Ở phép kiểm tra `.lesson .action`, **button vẫn là phần tử đang được xét**. Phần `.lesson` mô tả một quan hệ trong cây cần thỏa mãn; nó không biến kết quả thành article. Tương tự, có button bên trong không làm article thỏa selector `button`.

Khi đọc mã, hãy nói thành câu “kiểm tra button có khớp không” hoặc “từ label tìm lên button”, thay vì gọi cả hai thao tác là “query”. Cách gọi rõ ràng giúp phát hiện việc chọn sai API trước khi xem tới lỗi runtime.

## 2. “Gần nhất” là gần trên cây, có tính cả phần tử bắt đầu

Giả sử một vùng `.panel` bọc một `.lesson`, trong lesson có một button. Lời gọi sau trả lesson, bất kể thứ tự hai nhánh trong selector:

```js
const actionButton = document.querySelector("#lesson-dom button");
const nearest = actionButton.closest(".course-panel, .lesson");
console.log(nearest.id); // "lesson-dom"
```

Selector có dấu phẩy diễn tả các lựa chọn được phép khớp. Nó không chỉ định “tìm hết `.course-panel` trước, nếu không có mới thử `.lesson`”. Nếu yêu cầu của ứng dụng có ưu tiên theo loại, hãy viết ưu tiên ấy thành nhánh riêng; đừng suy ra nó từ thứ tự chuỗi selector. Trong ví dụ bảng bài học, yêu cầu là chủ sở hữu gần nhất, nên lần lên cây phù hợp hơn một bảng ưu tiên kiểu thành phần.

Nếu thật sự chỉ được chọn **tổ tiên**, không tính chính phần tử đầu vào, phải bắt đầu từ cha:

```js
const currentLesson = document.getElementById("lesson-dom");
const outerLesson = currentLesson.parentElement?.closest(".lesson") ?? null;
console.log(outerLesson); // null trong fixture ở trên
```

`parentElement` có thể là `null`, chẳng hạn ở một phần tử tách rời không có cha. Kiểm tra đó không phải sự thừa thãi. Một thuật toán tìm lên không yêu cầu phần tử nhất thiết đang hiển thị trên trang: một cây tách rời vẫn có thể có quan hệ cha–con để kiểm tra. Tuy nhiên, tìm được đối tượng trong cây tách rời không chứng minh giao diện đang nhìn thấy đối tượng ấy.

Một ca quan trọng để thử là tháo article khỏi trang rồi gọi lại `button.closest('.lesson')` trên tham chiếu button đã giữ. Khi button vẫn nằm trong article, chủ sở hữu vẫn là article; chỉ quan hệ với tài liệu thay đổi. Nếu tháo button khỏi article, kết quả không còn như cũ. Vì vậy, khi xử lý một công việc bất đồng bộ, đừng dùng kết quả `closest()` cũ để chứng minh quan hệ tại thời điểm hoàn tất công việc.

## 3. Selector mô tả điều kiện, không quyết định ranh giới ứng dụng

### Giới hạn kết quả vào vùng được quản lý

`closest()` không có tham số “dừng ở board”. Nếu tổ tiên phù hợp nằm phía trên board, nó vẫn có thể được trả về. Cách xử lý thông thường là tách hai việc: tìm ứng viên, rồi xác nhận ứng viên nằm trong vùng được phép.

```js
function closestInside(root, start, selector) {
  const view = root.ownerDocument.defaultView;
  if (!view || !(start instanceof view.Element)) return null;
  if (!root.contains(start)) return null;

  const candidate = start.closest(selector);
  return candidate && root.contains(candidate) ? candidate : null;
}
```

Trong helper này, `root` là một Element đã được mã gọi xác minh. Root cũng được phép là kết quả. Nếu nghiệp vụ loại root, cần thêm `candidate !== root`. `contains()` có tính cả chính node nhận lời gọi; nó không đồng nghĩa “hậu duệ nhưng loại chính mình”. Tham khảo định nghĩa [Node.contains trong DOM Standard](https://dom.spec.whatwg.org/#dom-node-contains).

Có hai điều không được đọc quá mức từ helper:

- Nó kiểm tra **ứng viên được trả về** nằm trong root. Một selector phức tạp như `.workspace .lesson` vẫn có thể dựa vào quan hệ với `.workspace` phía ngoài root. Nếu hợp đồng không muốn phụ thuộc bên ngoài, chọn selector cục bộ đơn giản và kiểm tra quan hệ cụ thể bằng mã.
- Root chứa ứng viên chưa chứng minh root **sở hữu** ứng viên. Một board con nằm trong board cha thỏa `parentBoard.contains(childButton)`. Nếu hai board độc lập cùng dùng `data-action`, cần thêm điều kiện chủ sở hữu gần nhất, ví dụ `control.closest('[data-board]') === parentBoard`.

Đây là quyết định thiết kế thành phần, không phải một cơ chế bảo mật. Không suy quyền đọc dữ liệu hoặc quyền thực hiện thao tác trên máy chủ chỉ từ việc một node nằm trong container.

### Đừng đưa ý nghĩa “gốc sự kiện” vào :scope

`:scope` được diễn giải theo ngữ cảnh API. Nó không tự biết board mà listener đang gắn vào. Với một phần tử `el`, các phép kiểm tra ngắn sau minh họa việc nó tự làm mốc:

```js
const el = document.getElementById("lesson-dom");
console.log(el.matches(":scope"));        // true
console.log(el.closest(":scope") === el); // true
```

Nếu mục tiêu là dừng một lượt tìm ở board, hãy kiểm tra board bằng danh tính và quan hệ, thay vì thêm `:scope` vào `closest()` rồi cho rằng đã có giới hạn. Tài liệu [Selectors Level 4 về :scope](https://drafts.csswg.org/selectors/#the-scope-pseudo) là nguồn tra quy tắc selector; hợp đồng của từng DOM API quyết định mốc truyền vào.

### Cú pháp sai khác với không tìm được

```js
const sample = document.getElementById("lesson-dom");

try {
  console.log(sample.matches("[data-action="));
} catch (error) {
  console.log(error.name); // "SyntaxError"
}

console.log(sample.closest(".missing-panel")); // null, selector vẫn hợp lệ
```

Không bọc mọi lỗi bằng một `catch` trả `false`, vì như vậy một lỗi lập trình trở thành “không có phần tử” và khó tìm nguyên nhân. Selector cố định của ứng dụng nên được kiểm tra trong quá trình phát triển. Nếu sản phẩm cho phép người dùng nhập selector để thử trong một công cụ chẩn đoán, công cụ ấy cần phân biệt báo cú pháp sai với báo không khớp.

Khi có một **giá trị ID**, `getElementById(id)` nhận chính giá trị, không đòi ID đã được mã hóa theo cú pháp CSS. Nếu thật sự cần ghép ID vào một selector, chỉ escape phần giá trị bằng `CSS.escape(id)`, không escape cả một selector đã có dấu `#` hoặc tổ hợp quan hệ. [CSSOM định nghĩa CSS.escape](https://drafts.csswg.org/cssom/#the-css.escape()-method) cho mục đích này. Trong sản phẩm phía dưới, selector là hằng, còn ID bài được so sánh như dữ liệu; không có bước ghép selector từ nội dung người dùng.

## 4. Dùng closest trong event delegation mà không chọn nhầm chủ sở hữu

Một listener đặt ở vùng bảng có thể nhận các lần bấm từ nhiều điều khiển bên trong. Bên trong callback:

- `event.currentTarget` là nơi listener đang được gọi, tức board của ví dụ.
- `event.target` là đích được nhìn thấy từ callback. Đích có thể là span bên trong button, không nhất thiết button mang hành động.
- Hành động không nên được tìm bằng `.parentElement` đúng một lần, vì số lớp bọc có thể thay đổi khi thêm biểu tượng hoặc nhãn phụ.

Từ đích nhìn thấy, tìm button gần nhất, kiểm tra vùng và chủ sở hữu, rồi mới đọc hành động. Như vậy, bấm trực tiếp button và bấm span của button đi qua cùng một hợp đồng. Cách dispatch sự kiện và hai thuộc tính đích được mô tả ở [DOM Standard: Event](https://dom.spec.whatwg.org/#interface-event).

Luồng xử lý nên đọc được theo thứ tự:

```mermaid
flowchart TD
    Target["Nhận đích sự kiện trong callback"] --> Element{"Đích là Element được chấp nhận?"}
    Element -->|Không| Ignore["Bỏ qua; không đổi giao diện"]
    Element -->|Có| Control["Tìm button có data-action gần nhất"]
    Control --> Own{"Nút nằm trong đúng board và có cùng chủ sở hữu?"}
    Own -->|Không| Ignore
    Own -->|Có| Permit{"Nút được phép dùng và hành động đã định nghĩa?"}
    Permit -->|Không| Ignore
    Permit -->|Có| Add{"Đúng nút thêm đã đăng ký?"}
    Add -->|Có| Limit{"Còn dưới giới hạn sáu bài?"}
    Limit -->|Có| Create["Tạo hàng mới; listener bảng được dùng lại"]
    Limit -->|Không| Notify["Báo giới hạn; giữ danh sách"]
    Add -->|Không| Row["Tìm lesson gần nhất và kiểm tra cha trực tiếp"]
    Row --> Parts{"Đúng điều khiển và đủ cấu trúc hàng?"}
    Parts -->|Không| Ignore
    Parts -->|Có| Update["Toggle nếu cần; đồng bộ nhãn, ARIA và báo cáo"]
```

Không dùng phép gán `handlers[action]()` trực tiếp từ chuỗi tùy ý nếu chưa có hợp đồng danh sách cho phép. Ví dụ này chỉ chấp nhận ba chuỗi cố định và so sánh danh tính button của từng nhánh. Một node mang attribute giống điều khiển không tự trở thành điều khiển hợp lệ.

Phần kiểm tra `event.target instanceof view.Element` dùng constructor của tài liệu mà board thuộc về. Đây là cách giữ giả định về môi trường rõ ràng khi có nhiều cửa sổ. Ví dụ chủ ý bỏ qua đích không phải Element; một công cụ tổng quát muốn nhận Text node phải có bước chuẩn hóa riêng, không gọi `closest()` ngay trên mọi EventTarget.

## 5. Sản phẩm mẫu: bảng bài học tìm đúng nút và đúng hàng

### Yêu cầu và kết quả mong đợi

Ta tạo một thí nghiệm hai tệp trong một thư mục riêng, mở bằng máy chủ HTTP tĩnh của môi trường học tập. Dữ liệu ban đầu là hai bài “Truy vấn DOM” và “Sự kiện”. Mỗi bài có nút đánh dấu hoàn thành và nút xem bằng chứng.

Khi bấm bất kỳ span nào trong nút hoàn thành, chỉ hàng sở hữu nút ấy thay đổi trạng thái. Nút xem không đổi trạng thái; nó in các thông tin dùng để đối chiếu. Nút thêm tạo tối đa sáu hàng; các hàng mới không cần đăng ký listener riêng. Mọi trạng thái chỉ tồn tại trong trang đang mở, tải lại trang trả về dữ liệu HTML ban đầu.

### Tệp index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử matches và closest</title>
  <style>
    body { max-width: 48rem; margin: 2rem auto; padding: 0 1rem;
           font-family: system-ui, sans-serif; line-height: 1.6; }
    .lesson-list { display: grid; gap: 1rem; }
    .lesson { border: 2px solid #64748b; border-radius: .5rem; padding: 1rem; }
    .lesson.is-complete { border-color: #166534; background: #f0fdf4; }
    .actions { display: flex; flex-wrap: wrap; gap: .5rem; }
    button { font: inherit; padding: .45rem .7rem; }
    button:focus-visible { outline: 3px solid #1d4ed8; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f1f5f9;
          padding: 1rem; }
  </style>
  <script src="app.js" defer></script>
</head>
<body>
  <h1>Bảng bài học</h1>
  <p>Thử bấm vào biểu tượng và nhãn của từng nút, rồi đọc bằng chứng bên dưới.</p>

  <section id="lesson-board" data-board aria-label="Bảng thử nghiệm">
    <div id="lesson-list" class="lesson-list">
      <article class="lesson" data-lesson-id="lesson-1">
        <h2>Truy vấn DOM</h2>
        <p>Trạng thái: <span data-role="state">Chưa hoàn thành</span></p>
        <div class="actions">
          <button type="button" data-action="toggle" aria-pressed="false">
            <span aria-hidden="true">✓</span>
            <span data-role="toggle-label">Đánh dấu hoàn thành</span>
          </button>
          <button type="button" data-action="inspect"><span>Xem bằng chứng</span></button>
        </div>
      </article>
      <article class="lesson is-complete" data-lesson-id="lesson-2">
        <h2>Sự kiện</h2>
        <p>Trạng thái: <span data-role="state">Đã hoàn thành</span></p>
        <div class="actions">
          <button type="button" data-action="toggle" aria-pressed="true">
            <span aria-hidden="true">✓</span>
            <span data-role="toggle-label">Bỏ dấu hoàn thành</span>
          </button>
          <button type="button" data-action="inspect"><span>Xem bằng chứng</span></button>
        </div>
      </article>
    </div>
    <p><button id="add-lesson" type="button" data-action="add">Thêm bài thử</button></p>
    <p id="message" role="status">Đang khởi tạo.</p>
    <pre id="report" aria-label="Bằng chứng truy vấn"></pre>
  </section>
</body>
</html>
```

### Tệp app.js

```js
(() => {
  "use strict";

  const board = document.getElementById("lesson-board");
  const list = document.getElementById("lesson-list");
  const addButton = document.getElementById("add-lesson");
  const message = document.getElementById("message");
  const report = document.getElementById("report");
  const view = document.defaultView;

  if (!board || !list || !addButton || !message || !report || !view) {
    console.error("Thiếu thành phần bắt buộc của bảng bài học.");
    return;
  }
  if (!board.matches("[data-board]") || list.parentElement !== board ||
      !board.contains(addButton) || !board.contains(message) ||
      !board.contains(report)) {
    console.error("Cấu trúc bảng không đúng hợp đồng.");
    return;
  }

  function readRow(row) {
    if (!row.matches("article.lesson[data-lesson-id]") ||
        row.parentElement !== list ||
        row.closest("[data-board]") !== board) {
      throw new Error("Hàng không thuộc danh sách trực tiếp của bảng này.");
    }
    const title = row.querySelector(":scope > h2");
    const state = row.querySelector(":scope > p > [data-role='state']");
    const toggle = row.querySelector(":scope > .actions > button[data-action='toggle']");
    const inspect = row.querySelector(":scope > .actions > button[data-action='inspect']");
    const label = toggle?.querySelector("[data-role='toggle-label']");
    if (!title || !state || !toggle || !inspect || !label ||
        !/^lesson-[1-9]\d*$/.test(row.dataset.lessonId) ||
        !title.textContent.trim()) {
      throw new Error("Thiếu phần bắt buộc hoặc định danh bài không hợp lệ.");
    }
    return { title, state, toggle, inspect, label };
  }

  function syncRow(row, parts) {
    const complete = row.matches(".is-complete");
    parts.state.textContent = complete ? "Đã hoàn thành" : "Chưa hoàn thành";
    parts.label.textContent = complete ? "Bỏ dấu hoàn thành" : "Đánh dấu hoàn thành";
    parts.toggle.setAttribute("aria-pressed", String(complete));
  }

  const initialRows = Array.from(list.children);
  const initialParts = [];
  const ids = new Set();
  try {
    for (const row of initialRows) {
      const parts = readRow(row);
      if (ids.has(row.dataset.lessonId)) throw new Error("Định danh bài bị lặp.");
      ids.add(row.dataset.lessonId);
      initialParts.push(parts);
    }
  } catch (error) {
    console.error("Không khởi tạo bảng:", error.message);
    message.textContent = "Cấu trúc bài học không hợp lệ. Kiểm tra Console.";
    return;
  }
  initialRows.forEach((row, index) => syncRow(row, initialParts[index]));
  let nextId = 1;
  while (ids.has(`lesson-${nextId}`)) nextId += 1;

  function createRow(id) {
    const row = document.createElement("article");
    row.className = "lesson";
    row.dataset.lessonId = id;

    const title = document.createElement("h2");
    title.textContent = `Bài thử ${id.slice("lesson-".length)}`;
    const stateLine = document.createElement("p");
    stateLine.append("Trạng thái: ");
    const state = document.createElement("span");
    state.dataset.role = "state";
    stateLine.append(state);

    const actions = document.createElement("div");
    actions.className = "actions";
    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.dataset.action = "toggle";
    const icon = document.createElement("span");
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = "✓ ";
    const label = document.createElement("span");
    label.dataset.role = "toggle-label";
    toggle.append(icon, label);

    const inspect = document.createElement("button");
    inspect.type = "button";
    inspect.dataset.action = "inspect";
    const inspectLabel = document.createElement("span");
    inspectLabel.textContent = "Xem bằng chứng";
    inspect.append(inspectLabel);
    actions.append(toggle, inspect);
    row.append(title, stateLine, actions);
    return row;
  }

  function addRow() {
    if (list.children.length >= 6) {
      message.textContent = "Bản thử nghiệm chỉ nhận tối đa 6 bài.";
      return;
    }
    while (ids.has(`lesson-${nextId}`)) nextId += 1;
    const id = `lesson-${nextId}`;
    const row = createRow(id);
    list.append(row);
    const parts = readRow(row);
    syncRow(row, parts);
    ids.add(id);
    nextId += 1;
    message.textContent = `Đã thêm ${id}; vẫn dùng listener của bảng.`;
  }

  function onBoardClick(event) {
    const start = event.target;
    if (!(start instanceof view.Element)) return;

    const control = start.closest("button[data-action]");
    if (!control || !board.contains(control) ||
        control.closest("[data-board]") !== board ||
        control.matches(":disabled")) return;

    const action = control.dataset.action;
    if (action === "add") {
      if (control === addButton) addRow();
      return;
    }
    if (action !== "toggle" && action !== "inspect") return;

    const row = control.closest(".lesson[data-lesson-id]");
    if (!row || row.parentElement !== list) return;

    let parts;
    try {
      parts = readRow(row);
    } catch (error) {
      console.error("Bỏ qua thao tác:", error.message);
      message.textContent = "Hàng đang có cấu trúc lỗi; chưa đổi trạng thái.";
      return;
    }
    if ((action === "toggle" && control !== parts.toggle) ||
        (action === "inspect" && control !== parts.inspect)) return;

    if (action === "toggle") {
      row.classList.toggle("is-complete", !row.matches(".is-complete"));
      syncRow(row, parts);
    }

    report.textContent = JSON.stringify({
      action,
      targetTag: start.localName,
      controlTag: control.localName,
      listenerOnBoard: event.currentTarget === board,
      lessonId: row.dataset.lessonId,
      title: parts.title.textContent.trim(),
      complete: row.matches(".is-complete"),
      nearestLessonIsSelf: row.closest(".lesson") === row
    }, null, 2);
    message.textContent = `Đã xử lý ${action} cho ${row.dataset.lessonId}.`;
  }

  board.addEventListener("click", onBoardClick);
  message.textContent = "Sẵn sàng: thử bấm nhãn, biểu tượng hoặc thêm bài mới.";
})();
```

### Đọc bằng chứng và thử nhánh biên

1. Tải mới trang. Bài `lesson-1` chưa hoàn thành; `lesson-2` đã hoàn thành.
2. Bấm span biểu tượng của nút đầu tiên. Hàng `lesson-1` đổi màu, nhãn đổi, `aria-pressed` thành `true`. Báo cáo cho `targetTag` là `span` và `controlTag` là `button`.
3. Bấm “Xem bằng chứng” của bài Sự kiện. Trạng thái không đổi; báo cáo có `action: "inspect"`, đúng `lessonId` và `listenerOnBoard: true`.
4. Bấm thêm bài rồi bấm span của nút ở bài mới. Bài mới hoạt động dù `addRow()` không đăng ký listener nào cho nó.
5. Bấm vùng nền của article. Không có hành động vì không tìm được button theo hợp đồng. Một lần bấm trên tiêu đề không được suy thành yêu cầu hoàn thành.
6. Thêm tới sáu bài rồi bấm thêm một lần nữa. Danh sách giữ sáu hàng và thông báo giới hạn xuất hiện. Giới hạn là quy tắc thí nghiệm, không phải giới hạn của `closest()`.

Nhánh lỗi cấu trúc: trong bản sao, đổi `data-role="toggle-label"` ở hàng đầu thành giá trị khác rồi tải lại. Toàn bộ preflight ban đầu phải dừng trước khi gắn listener. Khôi phục HTML trước khi thử tiếp. Nếu xóa phần label bằng DevTools **sau khi đã khởi tạo**, handler đọc lại cấu trúc và báo bỏ qua hàng; nó không được đổi class rồi mới phát hiện thiếu label.

Nhánh thành phần lồng: chèn một section mang `data-board` bên trong một article trong bản sao thử nghiệm, rồi đặt một `button data-action="toggle"` trong section con. Bấm nút con không được toggle bài ngoài. Điều kiện `control.closest('[data-board]') !== board` loại nó trước khi tìm hàng. Không giải quyết bằng cách xóa marker của thành phần con; marker chính là ranh giới mà thiết kế muốn tôn trọng.

**Vì sao chọn cách viết này?**

- Chọn nút từ target bằng `closest()` nên thêm lớp span không làm hỏng luồng tìm. Không cố định số bước `parentElement` theo bố cục hiện tại.
- Kiểm tra `contains`, board gần nhất và cha trực tiếp của hàng là ba bằng chứng khác nhau. Chỉ một phép kiểm tra không thay thế cả ba.
- Xác minh các phần bắt buộc trước khi toggle class giúp lỗi cấu trúc không tạo trạng thái hoàn thành nửa chừng.
- `matches('.is-complete')` dùng đúng trạng thái mà bản thử nghiệm sở hữu. CSS, nhãn văn bản và `aria-pressed` được đồng bộ từ trạng thái này, không suy ngược từ màu hiển thị.
- Hành động thêm được nhận bằng cả chuỗi `add` lẫn danh tính `addButton`. Không phải mọi button gắn `data-action="add"` trong subtree đều được tạo bài.
- Các giá trị báo cáo được hiển thị qua `textContent`, không dựng thành HTML. Báo cáo giữ snapshot giá trị tại lúc thao tác, thuận tiện hơn việc mở một object DOM đã tiếp tục thay đổi trong Console.

Các nút dùng `type="button"` để thao tác không vô tình trở thành gửi biểu mẫu khi đổi bố cục về sau. Nhãn đầy đủ vẫn hiện bằng chữ, biểu tượng chỉ trang trí; cần thử Tab, Enter và Space trong trình duyệt mục tiêu trước khi dùng một mẫu tương tự trong sản phẩm thật. Ví dụ không thêm handler bàn phím riêng vì dùng button gốc thay cho một div giả nút.

## 6. Vòng đời, ranh giới cây và ý nghĩa của trạng thái khớp

### Kết quả là tại thời điểm đọc

Một phép `matches()` trả boolean tại lúc gọi. Nếu class, attribute hoặc trạng thái control thay đổi sau đó, biến boolean cũ không tự đổi. `closest()` trả tham chiếu đối tượng; nếu mã chuyển đối tượng đi nơi khác, tham chiếu không tự trở thành chủ sở hữu mới của phần tử đầu vào.

Trong một callback chạy muộn, quy tắc của ứng dụng cần quyết định có đọc lại chủ sở hữu hay không. Với bảng bên trên, mọi truy vấn thuộc callback đồng bộ nên có một lượt xác minh rõ ràng trước cập nhật. Nếu thêm Fetch cho hành động về sau, phải thiết kế riêng việc kết quả còn thuộc bài hiện tại, bài chưa bị tháo và lượt yêu cầu chưa cũ; gọi một lần `closest()` lúc bắt đầu không giải quyết các điều kiện ấy.

### Khớp selector không chứng minh khả năng nhìn thấy hoặc quyền thao tác

Một hàng có class `.is-complete` chỉ chứng minh hàng đang mang class theo hợp đồng của bảng. Nó không chứng minh dữ liệu đã được máy chủ lưu. Một button không khớp `:disabled` cũng chưa chứng minh nó nhìn thấy trên màn hình, không bị phần tử khác che hay được phép thực hiện một nghiệp vụ. Phải tách kiểm tra DOM, kiểm thử tương tác và kiểm tra quyền ở nơi chịu trách nhiệm.

Trong ví dụ, việc kiểm tra `:disabled` là một hàng rào cho luồng handler. Khi viết test bằng cách gọi handler hoặc dispatch sự kiện nhân tạo, không nên giả định mọi đường vào đã được trình duyệt loại từ trước. Đồng thời, test sự kiện nhân tạo không thay thế thử kích hoạt button bằng bàn phím thật.

### Không dùng cây sự kiện thay cho cây DOM

Lần tìm `closest()` không nhảy từ tài liệu iframe ra tài liệu cha. Nó cũng không tự bước qua một ShadowRoot để tới host. Cây gán slot và đường truyền sự kiện có thể khác chuỗi cha thông thường mà bài này đang dùng. Khi làm Web Components, thiết kế giao tiếp của component hoặc sự kiện tùy chỉnh rõ nghĩa; đừng “sửa” bằng cách giả định mọi target lộ ra đều là node bên trong cần điều khiển.

Các thành phần ánh xạ lại target hoặc che phần triển khai có thể làm kết quả quan sát khác cây HTML mà người học đang nhìn trong DevTools. Trước khi debug, ghi rõ listener chạy trong tài liệu nào, target nhìn từ callback là gì và `getRootNode()` của phần tử đang xét. Không đi sâu vào phần triển khai đóng của component để ghép một chuỗi `closest()` trái với hợp đồng công khai.

## Lỗi thường gặp và cách sửa

Chẩn đoán theo hướng tìm và điều kiện sở hữu. Mỗi hàng dưới đây ghép cách làm sai với hệ quả và một phép kiểm chứng sau sửa; dùng bản sao sạch để không trộn nguyên nhân.

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Chỉ gọi `event.target.matches('button')`: bấm mép chạy nhưng bấm chữ không chạy. | Target có thể là span; kiểm tra một phần tử không tự tìm button cha. | Dùng `target.closest('button[data-action]')`, rồi kiểm tra vùng và danh tính; thử cả button, nhãn và biểu tượng. |
| Chỉ dùng `board.contains(control)` rồi toggle hàng ngoài khi bấm bảng con. | Bao chứa không phân biệt quyền sở hữu của thành phần lồng. | So sánh `control.closest('[data-board]') === board` và xác minh cha trực tiếp của row; thử nút trong board con phải không đổi bài ngoài. |
| Dùng `row.closest('.lesson')` để tìm bài cha, rồi nhận chính row. | Thuật toán xét phần tử bắt đầu trước, nên đã thỏa điều kiện ngay tại row. | Nếu hợp đồng loại chính mình, bắt đầu từ `row.parentElement?.closest('.lesson') ?? null`; thử cả cây có và không có bài cha. |
| Đặt `.workspace` trước `.lesson` trong selector list để ưu tiên workspace xa hơn. | Dấu phẩy là lựa chọn khớp, không đổi thứ tự duyệt tổ tiên; có thể chọn lesson trước. | Giữ quy tắc gần nhất, hoặc viết hai phép tìm cùng nhánh ưu tiên tường minh; đảo thứ tự selector phải không đổi kết quả của quy tắc gần nhất. |
| Bắt mọi `SyntaxError` rồi trả `null` như khi không tìm được. | Selector sai bị biến thành dữ liệu không có, làm người đọc sửa nhầm cấu trúc HTML. | Kiểm tra selector nguyên văn; phân biệt lỗi phân tích với selector hợp lệ không khớp. Nếu ghép ID, escape riêng giá trị bằng `CSS.escape()`. |
| Giữ một kết quả `closest()` qua công việc bất đồng bộ rồi coi nó còn thuộc board. | Tham chiếu vẫn tồn tại sau khi tháo hoặc chuyển hàng; ghi vào cây cũ không cập nhật vùng mong đợi. | Trước khi ghi, đọc lại quan hệ sở hữu và trạng thái lượt yêu cầu theo hợp đồng; thử tháo hàng trong lúc chờ phải không báo cập nhật thành công cho bảng. |
| Thêm hành động bằng cách gọi hàm tùy ý từ `data-action`, hoặc đổi class trước khi kiểm tra phần bắt buộc. | Attribute không tự trở thành điều khiển hợp lệ; hàng lỗi có thể nhận trạng thái nửa chừng. | Chỉ chấp nhận các nhánh đã định, đúng button và đủ cấu trúc rồi mới cập nhật; thử chuỗi lạ và label bị xóa phải giữ nguyên trạng thái bài. |

Khi báo lỗi, lưu một bản sao fixture tối thiểu, selector nguyên văn, target, control, hàng, board gần nhất và thời điểm đọc. Nếu có lớp điều khiển khác gọi `stopPropagation()`, listener trên board có thể không nhận được lượt bấm; khi ấy `closest()` chưa hề được gọi. Kiểm tra breakpoint hoặc log ở đầu callback trước khi kết luận thuật toán tìm tổ tiên sai.

## Bài thực hành

Làm các ca trong từng bản sao riêng của sản phẩm mẫu. Ghi dự đoán trước khi dùng Console; tải lại bản gốc khi chuyển ca để không cộng dồn thay đổi DOM.

1. **Tính cả phần tử đầu vào.** Với row `lesson-1`, dự đoán `row.closest('.lesson')`, `row.parentElement.closest('.lesson')` và `row.matches('.lesson')`. Phân biệt tham chiếu, `null` và boolean, không chỉ ghi “có tìm được”.
2. **Thứ tự selector không phải thứ tự ưu tiên.** Bọc board trong `.workspace`. Từ span của nút, đối chiếu `closest('.workspace, .lesson')` và `closest('.lesson, .workspace')`. Ghi đối tượng nào được trả và vì sao vùng xa hơn không được ưu tiên.
3. **Biên ngoài board.** Từ một button của bảng, tìm `closest('body')`, rồi kiểm tra `board.contains(kết_quả)`. Giải thích vì sao tìm được body không cấp cho handler quyền ghi body.
4. **Bảng con.** Thêm board con theo hướng dẫn ở phần sản phẩm. Ghi board gần nhất của nút con và so sánh với board ngoài trước khi bấm. Sau khi bấm, trạng thái bài ngoài phải không đổi.
5. **Thời điểm và tham chiếu.** Giữ button và row trong hai biến; tháo row khỏi list. Kiểm tra lại `button.closest('.lesson')`, `board.contains(button)` và `row.isConnected`. Không nhầm việc còn quan hệ với row và việc còn thuộc bảng.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. kết quả lần lượt là chính row, `null` trong cấu trúc gốc, và `true`. Chỉ phép bắt đầu từ cha mới loại row khỏi danh sách ứng viên.
2. cả hai trả lesson gần nhất. Dấu phẩy cho biết hai loại được phép khớp, không tạo thứ tự tìm toàn cây theo từng nhánh.
3. `body` là tổ tiên hợp lệ để tìm lên nhưng không nằm trong board. Handler phải loại ứng viên ngoài vùng được giao.
4. board gần nhất của button con là section con, không phải board ngoài. Điều kiện chủ sở hữu loại sự kiện trước khi nó có thể toggle bài ngoài.
5. khi button vẫn là con cháu của row đã tháo, `closest('.lesson')` vẫn trả row. `board.contains(button)` và `row.isConnected` đều false trong ca này. Ba phép kiểm tra mô tả ba quan hệ khác nhau.

</details>

## Câu hỏi tự kiểm tra

Trả lời theo hợp đồng của từng API, không thay tất cả kết quả bằng từ “query”. Các câu hỏi này tách khỏi các thí nghiệm trên sản phẩm mẫu.

1. Có sẵn một article và muốn biết nó có class `is-complete` không. Vì sao `matches()` phù hợp hơn một truy vấn tìm con button, và kết quả cần xử lý có kiểu gì?
2. Vì sao `el.matches(':scope')` không xác nhận `el` thuộc board nơi listener đang chạy? Khi cần giới hạn vùng phải giữ thêm dữ kiện nào?
3. Một callback không xuất hiện khi bấm nút. Vì sao nên kiểm tra việc nhận sự kiện trước khi sửa selector truyền cho `closest()`?
4. Sau khi `const wasComplete = row.matches('.is-complete')`, ứng dụng xóa class của row. Biến cũ có đổi không, và cần đọc gì khi kết xuất trạng thái mới?
5. Vì sao `control.matches(':disabled') === false` không chứng minh người dùng được phép thực hiện nghiệp vụ hoặc nút đã tương tác được bằng bàn phím?
6. Một button bên trong ShadowRoot phát sự kiện ra host. Vì sao không nên kéo dài chuỗi `closest()` để đoán phần triển khai trong component, và hợp đồng nào nên được thiết kế thay thế?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. `matches('.is-complete')` kiểm tra chính article và trả boolean. Tìm được một button con chỉ nói về quan hệ với con, không chứng minh class của article; hai câu hỏi có đầu vào và kết quả khác nhau.
2. DOM API dùng phần tử đang xét làm mốc cho `:scope` trong ca này, không lấy `event.currentTarget` làm board ngầm. Giữ tham chiếu board cụ thể, kiểm tra bao chứa và nếu có thành phần lồng thì kiểm tra marker chủ sở hữu gần nhất.
3. Nếu listener chưa được gọi, thuật toán tìm control chưa chạy; nguyên nhân có thể ở đăng ký listener, vùng sự kiện hoặc truyền sự kiện bị dừng. Đặt breakpoint hay log primitive ở đầu callback để phân loại trước, không sửa selector của một lần gọi chưa xảy ra.
4. `wasComplete` giữ boolean của thời điểm cũ, không tự bám DOM. Khi kết xuất theo trạng thái hiện tại, đọc lại `row.matches('.is-complete')` tại điểm cần thiết hoặc dùng model trạng thái do ứng dụng đã chọn làm nguồn chuẩn.
5. Đây chỉ là một phép khớp trạng thái DOM tại lúc đọc. Quyền nghiệp vụ phải do nơi có trách nhiệm xác nhận; còn hiển thị, focus và kích hoạt bàn phím cần kiểm thử tương tác. Một điều kiện selector không thay thế các lớp bằng chứng đó.
6. `closest()` đi trên chuỗi cha thông thường của cây đang xét; nó không tự xuyên ShadowRoot. Ngoài component, target còn có thể đã được ánh xạ lại. Dùng API hoặc sự kiện tùy chỉnh công khai với dữ liệu rõ nghĩa của component thay vì phụ thuộc cấu trúc riêng bên trong.

</details>

## Checklist nghiệm thu

- [ ] Mỗi thao tác được gọi đúng tên: kiểm tra chính phần tử, tìm lên hay truy vấn xuống cây.
- [ ] Kết quả boolean, Element, `null` và lỗi selector sai cú pháp được xử lý riêng.
- [ ] Mã chọn control từ span bên trong mà không cố định số lần `parentElement`.
- [ ] Board cụ thể được giữ bằng tham chiếu, không suy từ `:scope` hoặc selector toàn tài liệu.
- [ ] Có phép thử board con; nút của nó không thay trạng thái bài ngoài.
- [ ] Hàng được xác minh thuộc list trực tiếp và dùng đúng button hợp đồng trước cập nhật.
- [ ] Phần bắt buộc bị thiếu làm khởi tạo hoặc lượt thao tác dừng trước khi đổi trạng thái.
- [ ] Hành động ngoài danh sách và control disabled không đổi bài trong các đường test của handler.
- [ ] Sau toggle, class, nhãn bằng chữ và `aria-pressed` khớp; inspect không toggle.
- [ ] Có ca hàng mới, giới hạn sáu hàng và cây bị tháo; thử Tab, Enter, Space ở trình duyệt mục tiêu.

## Ghi nhớ

`matches()` trả lời một điều kiện của phần tử; `closest()` tìm ứng viên gần nhất có tính cả phần tử ấy. Ứng dụng vẫn sở hữu việc xác định đúng board, đúng điều khiển và thời điểm được phép cập nhật. Thực hiện các bước kiểm tra trước khi đổi giao diện giúp lỗi cấu trúc không biến thành trạng thái nửa chừng.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Element.matches và Element.closest](https://dom.spec.whatwg.org/#dom-element-matches) — tra thuật toán khớp selector, tính cả phần tử bắt đầu, kết quả `null` và ngoại lệ cú pháp; phần `closest` nằm ngay trước phương thức `matches`.
- [WHATWG DOM Standard: Node.contains](https://dom.spec.whatwg.org/#dom-node-contains) — phân biệt quan hệ bao chứa có tính chính node với yêu cầu chỉ lấy hậu duệ của ứng dụng.
- [WHATWG DOM Standard: Event](https://dom.spec.whatwg.org/#interface-event) — tra `target`, `currentTarget`, đường truyền sự kiện và các điều kiện cần biết trước khi dùng event delegation.
- [Selectors Level 4](https://drafts.csswg.org/selectors/) — bản dự thảo kỹ thuật của CSS Working Group để tra selector list, combinator và `:scope`; tính tương thích cụ thể vẫn cần kiểm tra trên trình duyệt mục tiêu.
- [CSSOM: CSS.escape](https://drafts.csswg.org/cssom/#the-css.escape()-method) — tra việc serialize một giá trị để dùng như CSS identifier, không nhầm với kiểm tra một selector hoàn chỉnh.
- [WHATWG HTML Standard: The button element](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element) — đối chiếu loại button, disabled và hành vi kích hoạt thay vì dùng phần tử không có ngữ nghĩa nút.
