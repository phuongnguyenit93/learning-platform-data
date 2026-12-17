# Định danh phần tử với id, class và thuộc tính data

> **Trọng tâm:** Chọn riêng điểm định danh DOM, token của nhóm hoặc trạng thái và khóa dữ liệu trước khi viết phép tìm hay cập nhật. Nguyên tắc cốt lõi là kiểm chứng đúng hợp đồng và giữ một nguồn sở hữu trạng thái, không suy tính duy nhất, kiểu dữ liệu hay quyền hạn từ một tên thuộc tính.

## Mục tiêu học tập

- Phân biệt vai trò của `id`, `class` và `data-*` trong một thành phần có nhiều thẻ lặp.
- Chọn API tìm ID trực tiếp hoặc selector có escape đúng phần giá trị và đúng gốc truy vấn.
- Cập nhật một token trạng thái mà không xóa class thuộc trách nhiệm khác.
- Xác thực chuỗi từ dataset thành giá trị Number hoặc Boolean theo hợp đồng tường minh.
- Kiểm chứng sự nhất quán giữa trạng thái ứng dụng, data attribute, nhãn chữ và thuộc tính hỗ trợ tiếp cận.

Một danh sách bài học có thể cần một liên kết nhảy tới đúng thẻ bài, một nhóm thẻ cùng cách trình bày và một mã để tìm bản ghi trong trạng thái ứng dụng. Ba nhu cầu ấy không nên bị ép vào một tên duy nhất. Bài học này dùng `id` cho điểm định danh, `class` cho nhóm và trạng thái trình bày, còn `data-*` cho dữ liệu riêng của trang. Mục tiêu là chọn phần tử ổn định khi giao diện được sửa, không chỉ làm cho một selector tình cờ trả về kết quả.

Phạm vi là DOM HTML thông thường của một tài liệu trình duyệt. Ví dụ không dùng Shadow DOM, không gửi dữ liệu ra mạng và không coi thông tin trong DOM là nguồn xác thực quyền hạn.

## 1. Chọn tên theo hợp đồng, không theo tiện tay

Xét một thẻ bài học:

```html
<li id="lesson-card-dom-01"
    class="lesson-card compact"
    data-lesson-id="dom-01"
    data-minutes="25">
  <h2 id="lesson-title-dom-01">Đọc cây DOM</h2>
</li>
```

Đây là ba câu hỏi khác nhau:

| Câu hỏi của ứng dụng | Cách biểu đạt trong ví dụ | Điều không nên suy ra |
| --- | --- | --- |
| Điểm nào có thể được một liên kết hoặc một thuộc tính tham chiếu tới? | `id="lesson-card-dom-01"` | ID không phải tự động là mã bản ghi phía máy chủ. |
| Những phần tử nào có vai trò trình bày giống nhau? | `class="lesson-card compact"` | Cùng class không có nghĩa cùng một bản ghi. |
| Thẻ này đại diện cho bài nào trong ứng dụng? | `data-lesson-id="dom-01"` | Giá trị này không tự có kiểu số, tính duy nhất hay quyền truy cập. |

Quy ước trên là lựa chọn của bản thử nghiệm, không phải lệnh cấm sử dụng class trong JavaScript. Một nhóm có thể thống nhất `.js-lesson-card` làm hook hành vi. Điều quan trọng là nói rõ ai sở hữu tên, nơi nào được phép đổi tên và khi đổi phải cập nhật những bên nào.

Đặt tên theo ý nghĩa như `lesson-card`, `is-done`, `data-lesson-id` thường dễ giải thích hơn `box7`, `blue2` hay `x`. Tuy vậy, tên ngữ nghĩa vẫn cần đi cùng phép kiểm tra đầu vào; một tên đẹp không ngăn hai thẻ mang cùng mã.

### Từ tên trong HTML đến trạng thái được kiểm chứng

```mermaid
flowchart TD
    Need["Xác định nhu cầu của phần tử"] --> Role{"Đang biểu đạt điều gì?"}
    Role -->|"Điểm để tham chiếu"| Id["Chọn ID và kiểm tra tính duy nhất"]
    Role -->|"Nhóm hoặc trạng thái trình bày"| Class["Chọn các token class có chủ sở hữu"]
    Role -->|"Dữ liệu riêng của thẻ"| Data["Chọn khóa data và đọc chuỗi"]
    Id --> Ref["Giữ tham chiếu đúng gốc và đúng tài liệu"]
    Class --> Ref
    Data --> Validate["Xác thực khóa, kiểu và miền giá trị"]
    Validate --> State["Tạo bản ghi trạng thái có kiểu"]
    Ref --> Bind["Gắn handler sau khi kiểm tra đủ cấu trúc"]
    State --> Bind
    Bind --> Update["Cập nhật trạng thái qua một nơi sở hữu"]
    Update --> Render["Phản chiếu ra DOM, chữ và ARIA"]
    Render --> Check["Đối chiếu đầu ra và nhánh lỗi"]
```

Sơ đồ áp dụng cho bản thử nghiệm có DOM cố định lúc mount. Nếu một sản phẩm thêm hoặc thay thẻ sau đó, cần một hợp đồng cập nhật danh sách và vòng đời riêng; không thể chỉ thay thuộc tính rồi mặc định Map cũ tự nhận thành viên mới.

## 2. ID là một giá trị, selector là một ngôn ngữ khác

Theo [HTML Standard về thuộc tính toàn cục](https://html.spec.whatwg.org/multipage/dom.html#the-id-attribute), ID được khai báo phải không rỗng, không có khoảng trắng ASCII và duy nhất trong cây của phần tử. Với tài liệu light DOM của ví dụ, hãy kiểm tra toàn tài liệu, không chỉ một danh sách. Hai widget độc lập vẫn có thể vô tình tạo cùng `id="summary"`.

Một liên kết `href="#lesson-card-dom-01"` và các thuộc tính như `for` hoặc `aria-labelledby` cũng có thể phụ thuộc vào ID. Vì vậy, đổi ID không chỉ ảnh hưởng mã gọi `getElementById()`; phải tìm cả quan hệ tham chiếu trong HTML.

Khi chỉ có chuỗi ID và cần tìm trong tài liệu, dùng API nhận ID trực tiếp:

```js
const card = document.getElementById("lesson-card-dom-01");
if (!card) {
  throw new Error("Không có thẻ bài học cần quan sát");
}
```

Không viết `getElementById("#lesson-card-dom-01")`: dấu `#` thuộc cú pháp selector, không nằm trong ID này. Một biến JavaScript tên `lessonCard` cũng không phải là bằng chứng phần tử đã tồn tại; hãy lưu rõ kết quả truy vấn và xử lý `null`.

Nếu dùng CSS selector với ID lấy từ dữ liệu, cần mã hóa phần giá trị theo cú pháp identifier CSS:

```js
const rawId = "lesson:2026";
const direct = document.getElementById(rawId);
const selected = document.querySelector(`#${CSS.escape(rawId)}`);
console.assert(direct === selected);
```

Một ID có dấu `:` có thể hợp lệ trong HTML nhưng `#lesson:2026` không biểu đạt cùng một phép tìm ID trong CSS. [CSSOM quy định `CSS.escape()`](https://drafts.csswg.org/cssom/#the-css.escape()-method) để tuần tự hóa một identifier. Nó không làm dữ liệu trở thành HTML an toàn, không thay cho kiểm tra URL và không được áp lên cả chuỗi selector có sẵn.

Nếu không cần selector phức tạp, `getElementById(rawId)` còn loại được lớp cú pháp ấy. Trong cây con, một Element thông thường không có `getElementById()`; có thể dùng selector đã escape trong gốc đã chọn hoặc giữ tham chiếu phần tử từ lúc dựng giao diện. Đừng tự đổi thành truy vấn toàn tài liệu rồi quên kiểm tra phần tử có thuộc widget của mình không. [DOM Standard mô tả phạm vi tìm và kết quả đầu tiên của API này](https://dom.spec.whatwg.org/#dom-nonelementparentnode-getelementbyid).

**Trùng ID không phải cơ chế chọn nhóm.** Dù một API trả được phần tử đầu tiên, điều đó chỉ che sự nhập nhằng của tài liệu. Dùng class hoặc một điều kiện dữ liệu cho nhóm, rồi kiểm tra xem số kết quả có phù hợp hợp đồng hay không.

## 3. Class là tập token; đổi một trạng thái không nên xóa các trạng thái khác

Với `class="lesson-card compact is-done"`, ba token có thể do ba trách nhiệm khác nhau sở hữu: loại thành phần, mật độ trình bày và trạng thái hoàn thành. Dùng `classList` để thao tác token cụ thể:

```js
const card = document.getElementById("lesson-card-dom-01");
if (!card) throw new Error("Thiếu card");

card.classList.add("is-done");
card.classList.toggle("is-selected", true);
card.classList.remove("is-selected");
console.log(card.classList.contains("lesson-card"));
```

Truyền `"is-done compact"` như một token vào `classList.add()` không phải cách thêm hai class. Hãy truyền hai đối số nếu cần hai token. Trong bản thử nghiệm, class trạng thái chỉ là kết quả render, không phải nơi duy nhất lưu trạng thái nghiệp vụ.

```js
card.classList.add("is-done", "compact");
```

So sánh hai cách cập nhật:

```js
card.className = "is-done"; // Thay cả chuỗi class hiện có.
card.classList.toggle("is-done", false); // Chỉ bỏ token do thao tác này sở hữu.
```

Dòng đầu không phải luôn sai. Nó phù hợp nếu hàm có chủ đích sở hữu toàn bộ danh sách class. Nhưng nếu chỉ đánh dấu hoàn thành, nó có thể làm mất `lesson-card`, `compact` hoặc hook mà mã khác đang dùng. [DOM Standard định nghĩa `classList` là DOMTokenList gắn với thuộc tính class](https://dom.spec.whatwg.org/#dom-element-classlist).

Chú ý cú pháp chọn nhóm: `.lesson-card.is-done` chọn một phần tử có cả hai class; `.lesson-card .is-done` chọn phần tử hậu duệ, không phải cùng một quan hệ. Nếu giao diện trả về kết quả lạ, viết ra cây và quan hệ cần tìm trước khi sửa selector. [Selectors Level 4 mô tả class, ID và attribute selectors](https://www.w3.org/TR/selectors-4/).

## 4. Dữ liệu tùy chỉnh cần được đọc như chuỗi có hợp đồng

Một bảng thuộc tính nhỏ thường đủ cho cấu hình ban đầu của thẻ:

```html
<article data-lesson-id="dom-01"
         data-estimated-minutes="25"
         data-done="false"></article>
```

Với phần tử `article` trên, `dataset.lessonId` là `"dom-01"`, `dataset.estimatedMinutes` là `"25"` và `dataset.done` là `"false"`. Tên có gạch nối trước chữ thường được ánh xạ sang dạng camelCase. Khi cần tra tên hoặc xóa thuộc tính qua dataset, đối chiếu quy tắc [DOMStringMap trong HTML Standard](https://html.spec.whatwg.org/multipage/dom.html#domstringmap), đừng suy đoán từ cách đặt property trong object thường.

Cố ý dùng tên ASCII chữ thường và gạch nối đơn giản trong HTML giúp tránh những tên khó đọc bằng dấu chấm. Hai hình thức sau cùng đọc thuộc tính `data-lesson-id`:

```js
const card = document.getElementById("lesson-card-dom-01");
if (!card) throw new Error("Thiếu card");
console.log(card.getAttribute("data-lesson-id"));
console.log(card.dataset.lessonId);
```

Bản đồ này không giữ kiểu Number hay Boolean cho ứng dụng. Ví dụ dưới đây phải được đánh giá theo chuỗi:

```js
const done = card.dataset.done === "true";
console.log(Boolean("false")); // true, nên không dùng để đọc cờ data-done.
```

Một parser nhỏ nên từ chối giá trị ngoài hợp đồng thay vì tự chuyển mọi thứ có vẻ gần đúng:

```js
function readMinutes(raw) {
  if (typeof raw !== "string" || !/^[0-9]+$/.test(raw)) {
    throw new Error("Số phút phải là chuỗi chữ số");
  }
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < 1 || value > 600) {
    throw new Error("Số phút phải từ 1 đến 600");
  }
  return value;
}
```

Giới hạn 600 là quy tắc dữ liệu của bài tập này. Không phải trình duyệt giới hạn `data-minutes` như vậy. `Number("")` cho ra `0`, còn `parseInt("25phut", 10)` cho ra `25`; hai phép chuyển đổi đó có thể che dữ liệu sai nếu yêu cầu là một chuỗi chỉ gồm chữ số.

Gán `dataset.done = String(done)` để phản chiếu cờ ra DOM; dùng `delete card.dataset.done` nếu cần bỏ thuộc tính. Gán `null` không phải cách xóa: giao diện nhận chuỗi sẽ chuyển nó thành nội dung chữ. Với tên khóa lạ, dùng kiểm tra giá trị hoặc kiểm tra own property rõ ràng, không dựa mù quáng vào việc khóa xuất hiện qua chuỗi prototype.

**Không có bí mật trong data attribute.** Dữ liệu trong DOM có thể được người dùng và mã của trang quan sát hoặc thay đổi. Chỉ đặt mã công khai, cấu hình hiển thị hoặc trạng thái không nhạy cảm ở đây. Một `data-is-admin="true"` không cấp quyền thực hiện tác vụ; quyền phải được kiểm tra tại nơi thực thi tác vụ, không lấy từ giao diện.

## 5. Sản phẩm mẫu: bảng bài học có định danh và trạng thái rõ ràng

Ta tạo hai tệp trong một thư mục thử nghiệm riêng, phục vụ qua máy chủ HTTP tĩnh của môi trường phát triển. Đầu vào là ba bài có mã riêng, thời lượng 25, 30 và 20 phút. Bài thứ hai đã hoàn thành. Đầu ra ban đầu phải báo **“3 bài, đã hoàn thành 1 bài / 30 phút; đang hiển thị 3 bài.”** Không dùng API hay lưu trạng thái qua lần tải trang.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Định danh bài học</title>
  <script src="./app.js" defer></script>
  <style>
    body { font: 1rem/1.5 system-ui, sans-serif; max-width: 54rem; margin: 2rem auto; padding: 0 1rem; }
    .lesson-list { list-style: none; padding: 0; }
    .lesson-card { border: 1px solid #7b8790; margin-block: 0.75rem; padding: 1rem; }
    .compact { padding-block: 0.5rem; }
    .is-done { border-inline-start: 0.45rem solid #176543; }
    .lesson-title { margin-block: 0 0.4rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 0.8rem; background: #eef2f5; }
    button, select { font: inherit; }
  </style>
</head>
<body>
  <main id="lesson-board" class="board">
    <h1>Bảng bài học</h1>
    <p><a href="#lesson-card-dom-03">Đến bài Thực hành cây</a></p>
    <label for="lesson-filter">Hiển thị</label>
    <select id="lesson-filter">
      <option value="all">Tất cả</option>
      <option value="done">Đã hoàn thành</option>
    </select>
    <button id="restore-initial" type="button">Khôi phục trạng thái đầu</button>
    <p id="summary" role="status"></p>

    <ul id="lesson-list" class="lesson-list">
      <li id="lesson-card-dom-01" class="lesson-card compact"
          data-lesson-id="dom-01" data-minutes="25" data-done="false"
          aria-labelledby="lesson-title-dom-01">
        <h2 id="lesson-title-dom-01" class="lesson-title">Đọc cây DOM</h2>
        <p data-role="state-label"></p>
        <button type="button" data-role="toggle" aria-pressed="false">
          <span data-role="action-label">Đánh dấu hoàn thành</span>
        </button>
      </li>
      <li id="lesson-card-dom-02" class="lesson-card compact"
          data-lesson-id="dom-02" data-minutes="30" data-done="true"
          aria-labelledby="lesson-title-dom-02">
        <h2 id="lesson-title-dom-02" class="lesson-title">Phân loại node</h2>
        <p data-role="state-label"></p>
        <button type="button" data-role="toggle" aria-pressed="true">
          <span data-role="action-label">Bỏ đánh dấu</span>
        </button>
      </li>
      <li id="lesson-card-dom-03" class="lesson-card compact"
          data-lesson-id="dom-03" data-minutes="20" data-done="false"
          aria-labelledby="lesson-title-dom-03">
        <h2 id="lesson-title-dom-03" class="lesson-title">Thực hành cây</h2>
        <p data-role="state-label"></p>
        <button type="button" data-role="toggle" aria-pressed="false">
          <span data-role="action-label">Đánh dấu hoàn thành</span>
        </button>
      </li>
    </ul>
    <h2>Ảnh chụp định danh</h2>
    <pre id="identity-snapshot"></pre>
  </main>
</body>
</html>
```

File `app.js`:

```js
"use strict";

function assertDocumentIds(doc) {
  const seen = new Set();
  for (const element of doc.querySelectorAll("[id]")) {
    const id = element.id;
    if (!id || /[\t\n\f\r ]/.test(id) || seen.has(id)) {
      throw new Error(`ID rỗng, chứa khoảng trắng hoặc bị lặp: ${id}`);
    }
    seen.add(id);
  }
}

function readMinutes(raw) {
  if (typeof raw !== "string" || !/^[0-9]+$/.test(raw)) {
    throw new Error("Số phút phải là chuỗi chữ số");
  }
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < 1 || value > 600) {
    throw new Error("Số phút phải từ 1 đến 600");
  }
  return value;
}

function mountLessonBoard(root) {
  const doc = root.ownerDocument;
  assertDocumentIds(doc);
  const need = (id) => {
    const element = doc.getElementById(id);
    if (!element || !root.contains(element)) {
      throw new Error(`Thiếu phần tử trong bảng: ${id}`);
    }
    return element;
  };
  const filter = need("lesson-filter");
  const restore = need("restore-initial");
  const list = need("lesson-list");
  const summary = need("summary");
  const snapshot = need("identity-snapshot");
  if (!["all", "done"].includes(filter.value)) {
    throw new Error("Bộ lọc ban đầu không hợp lệ");
  }

  const entries = new Map();
  for (const row of list.querySelectorAll(":scope > .lesson-card")) {
    const key = row.dataset.lessonId;
    if (typeof key !== "string" || !/^[a-z][a-z0-9-]{1,31}$/.test(key)) {
      throw new Error("Mã bài không hợp lệ");
    }
    if (entries.has(key)) throw new Error(`Mã bài bị lặp: ${key}`);
    const minutes = readMinutes(row.dataset.minutes);
    const rawDone = row.dataset.done;
    if (rawDone !== "true" && rawDone !== "false") {
      throw new Error(`Cờ hoàn thành không hợp lệ: ${key}`);
    }
    const toggle = row.querySelector('[data-role="toggle"]');
    const stateLabel = row.querySelector('[data-role="state-label"]');
    const actionLabel = toggle?.querySelector('[data-role="action-label"]');
    if (!toggle || !stateLabel || !actionLabel) {
      throw new Error(`Thiếu cấu trúc của thẻ: ${key}`);
    }
    const done = rawDone === "true";
    entries.set(key, {
      key, row, minutes, done, initialDone: done,
      toggle, stateLabel, actionLabel
    });
  }
  if (entries.size === 0) throw new Error("Bảng chưa có thẻ bài học");

  function render() {
    if (!["all", "done"].includes(filter.value)) {
      summary.textContent = "Bộ lọc không hợp lệ; giữ nguyên hiển thị trước đó.";
      return;
    }
    let doneCount = 0;
    let doneMinutes = 0;
    let visibleCount = 0;
    const inspection = [];
    for (const entry of entries.values()) {
      const { row, done, key, minutes, toggle, stateLabel, actionLabel } = entry;
      row.classList.toggle("is-done", done);
      row.dataset.done = String(done);
      row.hidden = filter.value === "done" && !done;
      toggle.setAttribute("aria-pressed", String(done));
      stateLabel.textContent = done ? "Đã hoàn thành" : "Chưa hoàn thành";
      actionLabel.textContent = done ? "Bỏ đánh dấu" : "Đánh dấu hoàn thành";
      if (done) {
        doneCount += 1;
        doneMinutes += minutes;
      }
      if (!row.hidden) visibleCount += 1;
      inspection.push({
        domId: row.id,
        lessonKey: key,
        dataDone: row.getAttribute("data-done"),
        doneInState: done,
        classes: Array.from(row.classList)
      });
    }
    summary.textContent = `${entries.size} bài, đã hoàn thành ${doneCount} bài / ${doneMinutes} phút; đang hiển thị ${visibleCount} bài.`;
    snapshot.textContent = JSON.stringify(inspection, null, 2);
  }

  const unbind = [];
  for (const entry of entries.values()) {
    const onToggle = () => {
      entry.done = !entry.done;
      render();
    };
    entry.toggle.addEventListener("click", onToggle);
    unbind.push(() => entry.toggle.removeEventListener("click", onToggle));
  }
  const onFilter = () => render();
  const onRestore = () => {
    for (const entry of entries.values()) entry.done = entry.initialDone;
    filter.value = "all";
    render();
  };
  filter.addEventListener("change", onFilter);
  restore.addEventListener("click", onRestore);
  render();

  return () => {
    for (const remove of unbind) remove();
    filter.removeEventListener("change", onFilter);
    restore.removeEventListener("click", onRestore);
  };
}

try {
  const root = document.getElementById("lesson-board");
  if (!root) throw new Error("Không có lesson-board");
  mountLessonBoard(root);
} catch (error) {
  console.error("Không thể khởi tạo bảng bài học", error);
  const message = document.getElementById("summary");
  if (message) message.textContent = "Không thể khởi tạo. Xem Console.";
}
```

### Chạy và đối chiếu kết quả

1. Mở `index.html` qua máy chủ HTTP. Console không có lỗi; ảnh chụp JSON cho biết `lesson-card-dom-02` có `dataDone: "true"` và `doneInState: true`.
2. Bấm đánh dấu ở bài đầu. Kết quả đổi thành 2 bài đã hoàn thành, tổng 55 phút. Hai class `lesson-card`, `compact` vẫn còn; chỉ thêm `is-done`.
3. Chọn bộ lọc “Đã hoàn thành”. Có hai thẻ được hiển thị. Tổng trạng thái vẫn tính cả danh sách, còn số hiển thị tính riêng sau lọc.
4. Bấm bỏ đánh dấu ở một thẻ đang hiển thị. Trong bộ lọc này thẻ ấy sẽ ẩn đi. Đây là kết quả của điều kiện lọc, không phải node bị xóa hay mất ID.
5. Bấm “Khôi phục trạng thái đầu”. Bài thứ hai lại hoàn thành, bộ lọc trở về tất cả và kết quả ban đầu xuất hiện. Tải lại trang cũng đọc lại dữ liệu HTML ban đầu vì bài không lưu trạng thái.

### Vì sao chọn cấu trúc này?

- **ID của DOM khác khóa bài:** `lesson-card-dom-01` phục vụ liên kết của giao diện; `dom-01` phục vụ Map. Tên ID có thể đổi theo bố cục mà không buộc đổi mã bài trong dữ liệu.
- **Kiểm tra toàn bộ trước khi gắn handler:** trùng mã ở thẻ cuối cũng chặn cả lượt mount, thay vì để hai nút đầu hoạt động và một thẻ cuối bị bỏ quên. Bước kiểm tra ID áp dụng cho light DOM hiện tại của bản HTML, không đi xuyên cây shadow.
- **Không ghép khóa vào selector:** vòng lặp đã có phần tử nên giữ `entry.row` và nút của nó. Khi click xảy ra, closure trỏ về bản ghi đã xác thực, không cần tạo một selector mới từ chuỗi dữ liệu.
- **Một nơi sở hữu trạng thái:** Map chứa Boolean và Number sau khi parse. Render phản chiếu cờ ra data attribute, class, nhãn và `aria-pressed`. Thay riêng `data-done` bằng Console không cập nhật Map; lượt render kế tiếp sẽ phản chiếu lại trạng thái ứng dụng. Nếu sản phẩm cần dữ liệu ngoài cập nhật liên tục, phải thiết kế một hàm cập nhật có kiểm tra, không mặc định dataset tự đồng bộ với mọi biến.
- **Class không thay thế thông tin truy cập:** màu viền chỉ hỗ trợ nhìn. Trạng thái còn được thể hiện bằng chữ và `aria-pressed`. Bài không dùng `data-done` như thuộc tính mà công cụ hỗ trợ tiếp cận tự hiểu.

### Nhánh lỗi cần kiểm chứng

Trong một bản sao, đổi `data-lesson-id="dom-03"` thành `dom-01`. Tải lại trang. Phải có lỗi mã bài bị lặp, không có handler click được đăng ký một phần. Sau khi khôi phục mã, đặt `data-minutes="25phut"` ở một thẻ; kết quả cũng phải dừng khởi tạo, không tự coi đó là 25 phút.

Sau đó thử lặp `id="lesson-title-dom-01"` ở một tiêu đề khác nhưng giữ các khóa bài riêng biệt. Kiểm tra ID phải phát hiện lỗi dù Map không có khóa trùng. Hai phép kiểm tra bảo vệ hai hợp đồng khác nhau. Khôi phục HTML sạch trước mỗi lượt để không nhầm nguyên nhân lỗi.

Hàm mount giả định chỉ được gọi một lần cho cùng root trong trang thử nghiệm. Nếu dùng nó như thành phần mount/unmount nhiều lần, nơi quản lý vòng đời phải giữ hàm cleanup, gọi cleanup trước khi mount lại và tránh gắn trùng listener.

## 6. Chẩn đoán một phép tìm không đúng mục tiêu

Khi mã chọn nhầm thẻ, ghi lại **gốc tìm, chuỗi tìm, số kết quả và thời điểm quan sát**. Tên thuộc tính đúng chưa đủ nếu mã đang chạy ở tài liệu iframe khác, cây shadow khác hoặc trước khi thẻ được dựng.

Một thứ tự kiểm tra có thể dùng ngay:

| Bằng chứng | Câu hỏi cần trả lời | Hướng sửa có giới hạn |
| --- | --- | --- |
| `getElementById()` trả `null` | Chuỗi có nhầm dấu `#`, khác hoa/thường, hoặc phần tử còn tách khỏi tài liệu không? | Đối chiếu `.id` trong đúng tài liệu; không lập tức thêm timer. |
| `.lesson-card .is-done` thiếu thẻ mong đợi | Class nằm trên cùng thẻ hay một hậu duệ? | Viết lại quan hệ cần tìm và chọn `.lesson-card.is-done` nếu là cùng thẻ. |
| Có hai thẻ cùng một khóa bài | Đang tìm một bản ghi hay nhóm hiển thị? | Sửa dữ liệu hoặc hợp đồng; không lấy phần tử đầu rồi bỏ qua phần còn lại. |
| Cờ false lại được coi là true | Có dùng `Boolean(rawString)` không? | So sánh rõ các chuỗi cho phép và từ chối giá trị còn lại. |
| Giao diện mất style sau cập nhật | Có gán lại cả `className` chỉ để thêm một trạng thái không? | Dùng classList cho token thuộc quyền sở hữu của thao tác. |

Không gọi `querySelector()` nhiều lần tới khi “may mắn được”. Nếu DOM bị thay thế sau đó, một tham chiếu cũ vẫn trỏ đến node cũ; hãy xác minh `isConnected` và vòng đời của thành phần trước khi kết luận ID không hoạt động.

## Lỗi thường gặp và cách sửa

Mỗi hàng tách biểu hiện khỏi nguyên nhân để tránh sửa selector khi lỗi nằm ở dữ liệu hoặc vòng đời. Thử mỗi ca trong một bản sao sạch của ví dụ.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Hai tiêu đề cùng một ID nhưng khóa bài khác nhau; ứng dụng vẫn lấy được một tiêu đề. | Tìm kết quả đầu tiên không làm tài liệu hết nhập nhằng; liên kết và quan hệ đặt tên có thể trỏ sai. | Kiểm tra ID trong đúng cây trước khi mount; sửa ID thứ hai cùng mọi `for`, fragment hoặc `aria-labelledby` tham chiếu đến nó. |
| Gọi `getElementById("#lesson-card-dom-01")` rồi nhận `null`. | API nhận giá trị ID nguyên văn, không nhận selector có dấu `#`. | Truyền `"lesson-card-dom-01"`; nếu cần selector từ ID động thì ghép `"#" + CSS.escape(rawId)`. |
| Tìm một thẻ bằng `.lesson-card .is-done` khi cả hai class nằm trên chính thẻ đó. | Dấu cách mô tả quan hệ hậu duệ, không phải hai token trên cùng phần tử. | Dùng `.lesson-card.is-done`; xác nhận phần tử kết quả và số lượng trên fixture cụ thể. |
| Gán `className = "is-done"` chỉ để đổi cờ hoàn thành. | Toàn bộ danh sách token bị thay, làm mất style cơ sở hoặc hook mà phần khác dùng. | Dùng `classList.toggle("is-done", done)`; kiểm tra cả `lesson-card`, `compact` và trạng thái sau hai lượt bật/tắt. |
| `data-done="false"` lại được tính là hoàn thành, hoặc `25phut` được tính như 25. | Boolean của chuỗi không rỗng là true; parser số quá rộng che dữ liệu không đúng hợp đồng. | Chỉ chấp nhận đúng `"true"`/`"false"`; kiểm tra chuỗi chữ số và miền 1–600 trước khi tạo Number. |
| Đổi `dataset.done` trong Console nhưng lượt render sau trả lại giá trị cũ. | Map là nguồn trạng thái của ví dụ; thuộc tính chỉ là phần phản chiếu sau render. | Thêm một đường cập nhật có xác thực tới Map rồi gọi render; không duy trì hai nguồn có thể ghi độc lập mà thiếu quy tắc đồng bộ. |
| Chỉ đổi class màu viền hoặc `data-done` và coi trạng thái đã được mọi người nhận biết. | Class và dữ liệu riêng không tự tạo tên hoặc trạng thái truy cập; chữ và thuộc tính nút có thể còn cũ. | Trong cùng lượt render, cập nhật nhãn chữ và `aria-pressed` đúng Boolean, rồi kiểm thử cả giao diện và nút bằng bàn phím. |

## Bài thực hành

Mỗi bài có dữ kiện riêng và dùng một bản sao hoặc fixture tách biệt. Ghi dự đoán trước khi chạy; không đổi dữ liệu sản phẩm.

1. **Tìm một ID có dấu câu.** Tài liệu thử nghiệm có đúng một `article` với `id="lesson:bonus"` và class `lesson-card`. Viết hai phép tìm trả cùng phần tử: một dùng API ID trực tiếp, một dùng selector. Nộp hai biểu thức, giải thích có escape phần nào và xử lý trường hợp không có phần tử. Không áp escape lên cả selector.
2. **Tách hai loại trùng.** Một danh sách có hai thẻ mang `data-lesson-id="dom-01"` và `"dom-02"`; tiêu đề của cả hai lại cùng `id="lesson-title-dom-01"`. Mỗi thẻ có `aria-labelledby` trỏ tới tiêu đề của nó. Lập bảng kết quả kiểm tra ID và kiểm tra khóa Map trước sửa; đổi đúng ID cùng tham chiếu để cả hai hợp đồng đạt. Giải thích vì sao không thể chữa bằng lấy phần tử đầu tiên.
3. **Đọc cờ và thời lượng.** Với parser `readMinutes()` trong bài, lập bảng cho `"025"`, `"600"`, `"601"`, `"25phut"`, `""` và `undefined`. Ghi Number hoặc lỗi ở từng dòng. Tiếp đó phân loại `data-done` là `"false"`, `"False"` hoặc bị bỏ: ca nào mount được, Boolean nào được tạo? Đầu ra còn phải nêu việc có được đăng ký một phần handler khi dữ liệu cuối danh sách sai hay không.
4. **Đổi một trạng thái, giữ các token khác.** Một `li` bắt đầu có `class="lesson-card compact"`. Viết hàm `setDoneClass(row, done)` chỉ chấp nhận Boolean và chỉ sở hữu token `is-done`. Sau lời gọi với true, false rồi true, nộp tập class và kết quả của `matches(".lesson-card.is-done")` ở mỗi bước. Thêm một lần gọi với chuỗi `"false"`: phải từ chối, không sửa class. Giải thích khác biệt với selector có dấu cách.
5. **Cập nhật đúng nguồn.** Dùng trạng thái ban đầu của sản phẩm mẫu: bài 01 chưa xong, bài 02 xong 30 phút, bài 03 chưa xong 20 phút. Chỉ sửa DOM của bài 01 thành `data-done="true"`, rồi bấm đánh dấu bài 03. Dự đoán summary và cờ DOM của bài 01 sau render. Đề xuất `updateLessonDone(key, done)` đặt bên trong mount: khóa không có hoặc done không phải Boolean thì trả false và không đổi gì; hợp lệ thì sửa Map, render và trả true. Nộp mã cùng kết quả khi đặt bài 01 thành true sau lượt bấm trên.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Dùng `document.getElementById("lesson:bonus")` và `document.querySelector("#" + CSS.escape("lesson:bonus"))`. Cả hai phải trả cùng article trong fixture; cả hai trả `null` nếu không tìm được thì nhánh gọi không được tiếp tục thao tác DOM. Chỉ escape giá trị ID, vì dấu `#` là cú pháp selector do người viết mã cung cấp.
2. Kiểm tra ID thất bại vì tiêu đề bị lặp; khóa Map đạt vì `dom-01` khác `dom-02`. Đổi ID tiêu đề thứ hai thành `lesson-title-dom-02` và `aria-labelledby` của thẻ thứ hai thành đúng chuỗi ấy. Kiểm tra lại toàn bộ ID trong cây; tìm được một phần tử không xác nhận mọi tham chiếu đang trỏ đúng tiêu đề.
3. Kết quả thời lượng lần lượt là 25, 600, lỗi ngoài miền, lỗi không chỉ gồm chữ số, lỗi chuỗi rỗng và lỗi không phải chuỗi. `"025"` được chấp nhận vì hợp đồng hiện tại cho phép chữ số đầu bằng 0; không tự thêm lệnh cấm mới. Cờ `"false"` mount được và thành false; `"False"` hoặc thiếu thuộc tính đều lỗi. Mount phải kiểm tra đủ thẻ trước khi gắn handler, nên một ca cuối sai cũng không để lại hai nút đầu hoạt động.
4. Một cách cài đặt là:
   ```js
   function setDoneClass(row, done) {
     if (typeof done !== "boolean") {
       throw new TypeError("done phải là Boolean");
     }
     row.classList.toggle("is-done", done);
   }
   ```
   Ba tập kết quả là `{lesson-card, compact, is-done}`, `{lesson-card, compact}`, rồi `{lesson-card, compact, is-done}`; `matches(".lesson-card.is-done")` cho true, false, true. Lời gọi với chuỗi ném lỗi trước khi sửa, nên tập cuối giữ nguyên. Dấu cách trong `.lesson-card .is-done` yêu cầu tổ tiên–hậu duệ; không diễn đạt chính thẻ đang kiểm tra có cả hai class.
5. Sau khi bấm bài 03, summary báo 2 bài hoàn thành / 50 phút, hiển thị 3 bài; bài 01 trở về `data-done="false"`. Map vẫn giữ false cho bài 01. Đặt hàm sau bên trong mount để dùng cùng `entries` và `render`:
   ```js
   function updateLessonDone(key, done) {
     if (typeof key !== "string" || typeof done !== "boolean") return false;
     const entry = entries.get(key);
     if (!entry) return false;
     entry.done = done;
     render();
     return true;
   }
   ```
   Khi gọi hợp lệ cho bài 01 với true, tổng thành 3 bài / 75 phút, DOM của bài 01 và `aria-pressed` cùng phản chiếu true. Khóa lạ hoặc chuỗi `"true"` phải giữ nguyên snapshot. Hàm cần được công bố qua giao diện thành phần nếu nơi khác phải gọi; không giả định một hàm trong closure tự trở thành hàm toàn cục.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một DOM ID duy nhất không thay thế được yêu cầu mã bài duy nhất của Map, và một mã Map duy nhất cũng không xác nhận ID?
2. Dùng class như hook JavaScript có luôn sai không? Hợp đồng nào cần rõ khi style và hành vi cùng dùng một token?
3. `CSS.escape(rawId)` giải quyết lớp cú pháp nào, và vì sao nó không phải phép xác thực dữ liệu hoặc làm sạch HTML?
4. `dataset.note = null` và `delete dataset.note` có tạo cùng trạng thái thuộc tính không? Đọc lại bằng `getAttribute()` phân biệt ra sao?
5. Thay `className` có tự gỡ listener đã gắn trên node không? Vì sao hành vi cũ có thể còn chạy dù style hay một phép tìm mới đã hỏng?
6. `getElementById()` trả `null` có đủ chứng minh phải thêm timer không? Nêu ít nhất ba dữ kiện cần kiểm tra trước khi đổi thời điểm khởi tạo.

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. ID phục vụ tham chiếu trong cây DOM, còn mã bài là khóa do ứng dụng quy định. Hai thẻ có thể có ID khác mà cùng mã bài; hai mã khác cũng có thể đi cùng tiêu đề trùng ID. Cần kiểm tra riêng để biết hợp đồng nào thất bại.
2. Không. Có thể quy định một class là hook hành vi; phải nói rõ ai sở hữu token, nơi nào được đổi và bên nào cần cập nhật cùng lúc. Tên có ngữ nghĩa không thay thế quy ước sở hữu và kiểm thử.
3. Nó tuần tự hóa một identifier cho ngữ cảnh CSS. Nó không kiểm tra mã bài có tồn tại, không bảo vệ đường dẫn mạng và không biến chuỗi thành HTML an toàn. Chọn API theo ngữ cảnh sử dụng thay vì đem một phép escape dùng cho mọi chỗ.
4. Không. Setter nhận giá trị chuỗi sẽ làm thuộc tính mang nội dung `"null"`; phép delete bỏ thuộc tính. Sau đó `getAttribute("data-note")` lần lượt cho chuỗi `"null"` hoặc giá trị JavaScript `null`, không phải hai chuỗi giống nhau.
5. Không; listener gắn với đối tượng node không được gỡ chỉ vì đổi class. Nhưng selector dựa vào token đã mất không còn khớp và CSS có thể đổi. Kiểm tra định danh node, token và listener như những hợp đồng khác nhau.
6. Không. Trước hết kiểm tra giá trị ID có nhầm dấu `#` hoặc hoa/thường không, đang tìm trong đúng document hay không, node đã nối vào cây đó chưa và có mã thay thế DOM sau lần tìm không. Chỉ đổi thời điểm khi bằng chứng cho thấy phần tử chưa được tạo ở thời điểm truy vấn.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ID trong light DOM của fixture không rỗng, không có khoảng trắng ASCII và không bị lặp.
- [ ] Fragment, label và thuộc tính tham chiếu ID được cập nhật cùng phần tử đích khi đổi ID.
- [ ] API tìm nhận đúng loại đầu vào; ID có dấu câu được thử bằng ID trực tiếp và selector escape.
- [ ] Gốc truy vấn thuộc đúng widget hoặc tài liệu, không lấy nhầm phần tử ở vùng khác.
- [ ] Bật/tắt trạng thái không làm mất token class do phần khác sở hữu.
- [ ] Chuỗi dataset rỗng, bị thiếu, sai kiểu cờ và ngoài miền thời lượng có đầu ra lỗi rõ ràng.
- [ ] Kiểm tra cấu trúc và khóa hoàn tất trước khi đăng ký bất kỳ handler nào của danh sách.
- [ ] Mọi đường cập nhật đi qua nguồn trạng thái được chọn; DOM không bị coi là một nguồn ghi thứ hai ngầm.
- [ ] Sau render, chữ trạng thái, data attribute, class và `aria-pressed` cùng phản ánh một Boolean.
- [ ] Tháo và mount lại thành phần không giữ listener cũ; các ca thử dùng fixture sạch và không chứa dữ liệu nhạy cảm.

## Ghi nhớ

Một điểm định danh, một nhóm token và một khóa dữ liệu có thể cùng xuất hiện trên một phần tử nhưng không đại diện cho cùng một hợp đồng. Tìm đúng gốc, xử lý rõ chuỗi và kiểu, giữ nguyên những class mà mình không sở hữu và kiểm chứng tính duy nhất tại lớp cần nó. Khi giao diện có nhiều phần lặp lại, những kiểm tra nhỏ lúc khởi tạo thường cho thông báo dễ sửa hơn một chuỗi lỗi click về sau.

## Tài liệu tham khảo

- [WHATWG HTML Standard: Global attributes](https://html.spec.whatwg.org/multipage/dom.html#global-attributes) — tra ý nghĩa và ràng buộc của `id`, `class` cùng dữ liệu riêng `data-*` trên phần tử HTML.
- [WHATWG HTML Standard: DOMStringMap](https://html.spec.whatwg.org/multipage/dom.html#domstringmap) — tra quy tắc ánh xạ tên, đọc, ghi và xóa các mục trong `dataset`.
- [WHATWG DOM Standard: Element](https://dom.spec.whatwg.org/#interface-element) — đối chiếu classList, attribute API, quan hệ phần tử và phạm vi truy vấn DOM.
- [WHATWG DOM Standard: NonElementParentNode](https://dom.spec.whatwg.org/#dom-nonelementparentnode-getelementbyid) — tra hợp đồng `getElementById()` và các interface chứa nó.
- [W3C Selectors Level 4](https://www.w3.org/TR/selectors-4/) — tra ID, class, attribute selector và cách biểu đạt quan hệ giữa các phần tử.
- [CSSOM: CSS.escape()](https://drafts.csswg.org/cssom/#the-css.escape()-method) — tra cách tạo identifier CSS từ một giá trị để dùng trong selector phù hợp.
