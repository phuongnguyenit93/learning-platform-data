# Cập nhật danh sách có khóa và giữ trạng thái phần tử

> **Trọng tâm:** Đối chiếu thực thể bằng khóa ổn định, giữ bộ node còn được sở hữu và chỉ patch những trường thuộc model. Nguyên tắc cốt lõi là kiểm chứng riêng danh tính, bản nháp và tương tác trình duyệt; tên bài hiển thị đúng chưa chứng minh trạng thái của người học đã được giữ.

## Mục tiêu học tập

- Phân biệt khóa miền dữ liệu, tham chiếu DOM và vị trí hàng khi một snapshot đổi thứ tự.
- Thiết kế sổ view theo khóa và từ chối toàn bộ snapshot không hợp lệ trước khi sửa cây.
- Giới hạn vùng patch để cập nhật tên, thời lượng mà không chiếm quyền ghi chú đang sửa.
- Kiểm chứng vòng đời thêm, giữ, di chuyển, bỏ và tạo lại khóa bằng instance cùng listener.
- Lập phép thử riêng cho focus, selection và cleanup mà không dùng kết quả mock thay bằng chứng trình duyệt.

Một bảng bài học đang hiển thị ba hàng. Người học đã gõ ghi chú vào hàng Sự kiện, mở phần giải thích và bấm một nút thử hai lần. Dữ liệu mới chỉ đổi thứ tự các bài, nhưng chương trình lại dựng toàn bộ HTML từ đầu. Các tên vẫn đúng và danh sách trông gần như cũ; ghi chú, phần đang mở hoặc bộ đếm lại biến mất.

Vấn đề nằm ở **danh tính phần tử**, không chỉ ở chuỗi đầu ra. Hai `li` có cùng chữ và cùng `data-key` vẫn có thể là hai đối tượng DOM khác nhau. Khi một bản ghi còn tồn tại, ứng dụng cần một quy tắc để tìm lại bộ node đã đại diện cho chính bản ghi ấy, cập nhật phần do model sở hữu và chỉ đổi vị trí khi cần.

Bài này thuộc chương **Cập nhật DOM** của nền tảng JavaScript trong trình duyệt. Ta xây một bộ cập nhật danh sách có khóa bằng DOM gốc, không dùng thư viện. Ví dụ phân biệt dữ liệu bài học với ghi chú đang sửa, giữ bộ node theo khóa và kiểm chứng trạng thái bằng một số instance có thể quan sát. Không có Fetch, tài khoản, lưu trữ bền vững hoặc dữ liệu bên ngoài.

## 1. Giữ đúng thực thể trước khi nghĩ tới thứ tự

Giả sử dữ liệu lần đầu là:

```js
const first = [
  { id: "dom", title: "Cây DOM", minutes: 20 },
  { id: "events", title: "Sự kiện", minutes: 30 },
  { id: "forms", title: "Biểu mẫu", minutes: 25 }
];
```

Lượt sau chỉ đảo lại thành `forms`, `events`, `dom`. Yêu cầu không phải tạo ba bài mới, mà là hiển thị ba bài cũ ở vị trí mới. Một ánh xạ theo khóa có thể giữ:

```text
"dom"    → bộ node của bài Cây DOM
"events" → bộ node của bài Sự kiện
"forms"  → bộ node của bài Biểu mẫu
```

Nếu bộ node của `events` vẫn là bộ cũ sau cập nhật, textarea ghi chú và listener gắn vào nút của nó có cơ hội giữ đúng ngữ cảnh. Nếu chương trình lấy hàng thứ hai rồi thay dữ liệu lên nó, vị trí tạm thời đang bị dùng làm danh tính. Chèn một bài ở đầu có thể làm bản nháp của Sự kiện xuất hiện cạnh tên một bài khác.

Hãy tách ba loại nhận diện:

| Loại | Ví dụ | Dùng để quyết định điều gì? |
| --- | --- | --- |
| Khóa của model | `id: "events"` | Bản ghi nào còn là cùng thực thể giữa hai lượt? |
| Tham chiếu DOM | `view.row` | Có phải đúng đối tượng đã tạo trước đó không? |
| Vị trí trong danh sách | Chỉ số `1` | Node nào cần đứng trước hoặc sau node khác ở lượt hiện tại? |

Khóa không tự nối model với DOM. `data-key="events"` chỉ là một chuỗi trên phần tử, không bật một chế độ đối chiếu của trình duyệt. Chương trình phải xây và quản lý ánh xạ. Trong ví dụ, Map là sổ theo dõi chuẩn; dataset chỉ giúp người học quan sát, không được đọc ngược để quyết định quyền cập nhật.

Tên bài không phù hợp làm khóa nếu tên có thể sửa hoặc trùng. Chỉ số cũng không phù hợp với danh sách được thêm, xóa hoặc sắp lại. Khóa nên ổn định trong vòng đời thực thể và duy nhất trong **một danh sách đang được quản lý**. Hai danh sách độc lập có thể dùng cùng chuỗi khóa nếu mỗi danh sách có Map riêng. Khóa đó không phải DOM ID toàn tài liệu và không phải một quyền truy cập dữ liệu.

## 2. Chia quyền sở hữu giữa model, bản nháp và trình duyệt

Ngay cả khi giữ được cùng một `li`, một hàm patch vẫn có thể phá trạng thái nếu nó gán lại mọi property ở mỗi lượt. Dòng `note.value = ""` xóa ghi chú mà không cần thay node. Dòng `row.textContent = record.title` còn xóa cả các phần tử con đang chứa control.

Một hợp đồng nhỏ giúp tránh ghi nhầm:

| Phần dữ liệu hoặc trạng thái | Chủ sở hữu trong ví dụ | Quy tắc khi cùng khóa xuất hiện lại |
| --- | --- | --- |
| `id`, tên bài, thời lượng | Snapshot model | Patch đúng vùng tên và thời lượng. |
| Ghi chú chưa lưu trong textarea | Người học trên bộ node còn sống | Không gán lại `.value` trong patch. |
| Mở hoặc đóng phần giải thích | Phần tử `details` của hàng | Không gán lại `.open` trong patch. |
| Bộ đếm bấm thử | View của hàng | Giữ bộ đếm và listener đã có. |
| Vị trí hàng | Thứ tự snapshot mới | Di chuyển đúng `li`, không tạo bản sao. |
| Focus và vùng chọn | Trạng thái tương tác cần chính sách riêng | Chụp khi cần, chỉ khôi phục về control còn được sở hữu. |

Giữ bản nháp theo node là lựa chọn có chủ đích cho thí nghiệm. Nếu sản phẩm yêu cầu ghi chú sống qua lần xóa, lọc ra khỏi DOM hoặc tải lại trang, cần đưa bản nháp vào một kho trạng thái theo khóa với quy tắc lưu và hủy rõ ràng. Một Map chứa view không thay cho kho dữ liệu đó.

Trong ví dụ, “Bỏ bài” thực sự loại khóa khỏi snapshot. View của nó bị hủy, bản nháp bị bỏ. Nếu nạp lại bộ ban đầu và khóa ấy xuất hiện trở lại, chương trình tạo instance mới với ghi chú rỗng. Ngược lại, khóa vẫn có trong snapshot giữ view cũ, kể cả khi tên bài được cập nhật. Hai tình huống này phải có kỳ vọng khác nhau khi kiểm thử.

[HTML Standard về giá trị control](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-control-infrastructure) là nơi tra cứu giá trị hiện hành và quan hệ với mặc định. Ở đây, tránh ghi vào textarea khi patch là chính sách của ứng dụng; không phải mọi component đều nên dùng chính sách giữ draft trong DOM.

## 3. Lập lượt đối chiếu rồi mới sửa cây

Một lượt cập nhật có thể đọc theo chuỗi trách nhiệm:

```text
Snapshot đề nghị
  → kiểm tra toàn bộ dữ liệu và khóa trùng
  → xác minh Map còn sở hữu đúng các hàng hiện hành
  → lập Map kế tiếp: dùng view cũ hoặc tạo view mới tách rời
  → đặt các hàng theo thứ tự mong muốn
  → patch các vùng thuộc model
  → tháo và dọn view có khóa không còn
  → công bố snapshot mới và báo cáo
```

Có bốn quyết định cho một khóa:

1. **Khóa cũ vẫn có:** dùng lại view, không đăng ký listener lần nữa.
2. **Khóa mới xuất hiện:** tạo một bộ node riêng, khởi tạo draft đúng một lần.
3. **Khóa cũ đổi vị trí:** chuyển node hiện có tới vị trí mới.
4. **Khóa cũ không còn:** tháo node, bỏ khỏi Map và dọn tài nguyên mà view sở hữu.

Dữ liệu phải được kiểm tra trước khi bắt đầu các quyết định ghi. Hai bản ghi cùng `id` không được âm thầm dùng chung một hàng hoặc để bản sau đè bản trước trong Map. Bản thử nghiệm từ chối toàn bộ snapshot trùng khóa, giữ giao diện hợp lệ trước đó.

Tương tự, nếu có mã ngoài tự tháo một hàng hoặc chèn một phần tử khác vào list, Map không còn khớp cấu trúc. Ví dụ báo lỗi sở hữu thay vì kéo node từ vùng khác về. Đây là cách phát hiện hợp đồng bị phá trong một ứng dụng hợp tác, không phải một hàng rào an ninh chống mã cùng trang.

Lập kế hoạch trước giúp tránh sửa nửa danh sách vì dữ liệu sai. Nó **không biến một chuỗi lệnh DOM thành giao dịch nguyên tử**. Lỗi bất ngờ trong lúc commit hoặc phản ứng của thành phần phức tạp vẫn cần chiến lược phục hồi riêng. Mẫu dưới đây chỉ dùng phần tử HTML gốc do chính nó tạo và giả định không có mã khác sửa subtree trong một lượt đồng bộ.

```mermaid
flowchart TD
    Snapshot["Nhận snapshot đề nghị"] --> Validate["Kiểm tra dạng, miền giá trị và khóa duy nhất"]
    Validate --> Valid{"Toàn bộ dữ liệu hợp lệ?"}
    Valid -->|Không| Reject["Báo lỗi; giữ cây hợp lệ cũ"]
    Valid -->|Có| Own["Đối chiếu gốc và sổ view đang sở hữu"]
    Own --> Plan["Dùng lại view cũ; dựng view mới tách rời"]
    Plan --> Place["Đặt hàng theo thứ tự; tránh chuyển node đã đúng chỗ"]
    Place --> Patch["Patch trường model; không gán lại draft"]
    Patch --> Remove["Tháo và dọn khóa không còn"]
    Remove --> Publish["Công bố Map và model mới"]
    Publish --> Focus["Khôi phục tương tác theo chính sách nhỏ đã chọn"]
    Focus --> Observe["Chụp instance, draft, listener và đầu ra"]
```

## 4. Đổi vị trí ít hơn và không hứa giữ mọi trạng thái

Một cách dễ đọc là dùng một con trỏ ở hàng đầu. Duyệt các view theo thứ tự mới:

- Nếu hàng cần đặt đã là node tại con trỏ, bỏ qua việc di chuyển.
- Nếu khác, chèn hàng đó trước con trỏ.
- Đọc node ngay sau hàng vừa đặt làm con trỏ tiếp theo.
- Sau khi hoàn tất thứ tự, loại những hàng không còn khóa.

Đây là một chiến lược đúng cho danh sách nhỏ, không phải thuật toán bảo đảm số lần di chuyển tối thiểu. Map cũng không làm toàn bộ thao tác DOM trở thành O(n): chi phí tìm, di chuyển, style và layout còn phụ thuộc môi trường. Giới hạn tám hàng của demo là quy tắc học tập, không phải giới hạn của API.

`insertBefore()` có thể dùng lại node có sẵn thay vì nhân bản nó. Tuy nhiên, đường chèn thông thường có các bước tháo/chèn; việc giữ đối tượng JavaScript không đồng nghĩa mọi trạng thái của trình duyệt đều được bảo toàn. Focus, selection, nội dung nhúng, animation và lifecycle của custom element cần được xét riêng. Không nên chuyển toàn bộ hàng cũ qua DocumentFragment chỉ để “gom một lần”, vì việc tháo cây cũng làm rộng vùng bị tác động.

DOM Standard có `moveBefore()` cho việc di chuyển giữ trạng thái với điều kiện hợp lệ của nó. Có thể xem [hợp đồng ParentNode và các thuật toán thay đổi cây](https://dom.spec.whatwg.org/#interface-parentnode), rồi kiểm tra hỗ trợ cùng ràng buộc trên trình duyệt mục tiêu. Ví dụ dùng `insertBefore()` để minh họa bộ đối chiếu, không tự giả định API mới luôn có hoặc coi một fallback là tương đương hoàn toàn.

Trong mẫu, phần khôi phục focus chỉ xử lý control còn tồn tại trong đúng list. Với textarea, nó giữ thêm offset selection. Nó không khôi phục phiên composition của IME, selection tùy ý trên trang, lịch sử undo của một editor hoặc trạng thái iframe. Nếu danh sách cập nhật trực tiếp khi người dùng đang nhập bằng IME, cần thiết kế thêm việc hoãn thay đổi cấu trúc hoặc quản lý trạng thái soạn thảo; không chỉ thêm một lệnh `focus()`.

## 5. Sản phẩm mẫu: bảng bài học giữ ghi chú theo khóa

### Dữ kiện và các phép quan sát

Tạo hai file dưới đây trong một thư mục học tập riêng. Phục vụ chúng bằng máy chủ HTTP tĩnh của môi trường phát triển; không mở bằng `file://`. Danh sách đầu có ba bài, khóa lần lượt `dom`, `events`, `forms`. Mỗi hàng có:

- Tên và thời lượng do snapshot model cung cấp.
- Số instance, chỉ tăng khi tạo view mới.
- Một textarea ghi chú không được patch gán lại.
- Một phần giải thích mở/đóng độc lập.
- Một nút đếm lượt bấm để kiểm chứng listener không bị gắn chồng.
- Một nút bỏ chính khóa ấy khỏi danh sách.

Các nút bên ngoài giúp đảo thứ tự, thay tên của khóa `dom`, thêm bài, nạp bộ dữ liệu đầu và thử một snapshot trùng khóa. Nút đảo sau ba giây tạo thời gian để đưa focus vào textarea trước lúc thay đổi; ba giây là dữ kiện của thí nghiệm, không phải cách đợi DOM sẵn sàng.

### `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Danh sách giữ view theo khóa</title>
  <style>
    body { font: 1rem/1.5 system-ui; max-width: 60rem; margin: 2rem auto; padding: 0 1rem; }
    .toolbar { display: flex; flex-wrap: wrap; gap: .5rem; }
    #lessons { padding-left: 1.5rem; }
    #lessons > li { margin: 1rem 0; padding: 1rem; border: 1px solid #777; }
    label { display: block; margin-top: .5rem; }
    textarea { display: block; box-sizing: border-box; width: 100%; max-width: 35rem; }
    button { margin: .2rem; }
    :focus-visible { outline: 3px solid #165dcc; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f2f2f2; padding: 1rem; }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main id="app">
    <h1>Bài học và bản ghi chú đang sửa</h1>
    <p>Gõ ghi chú, mở phần giải thích và bấm thử trước khi đổi thứ tự.</p>
    <div class="toolbar" aria-label="Cập nhật danh sách">
      <button id="reverse" type="button">Đảo thứ tự</button>
      <button id="rename" type="button">Cập nhật tên bài DOM</button>
      <button id="add" type="button">Thêm bài</button>
      <button id="reload" type="button">Nạp bộ dữ liệu đầu</button>
      <button id="duplicate" type="button">Thử khóa trùng</button>
      <button id="later" type="button">Đảo thứ tự sau 3 giây</button>
    </div>
    <p id="status" role="status"></p>
    <ul id="lessons"></ul>
    <h2>Bản chụp ở lượt thao tác gần nhất</h2>
    <p>Ghi chú thay đổi chỉ xuất hiện trong báo cáo khi có thao tác chụp tiếp theo.</p>
    <pre id="report"></pre>
  </main>
</body>
</html>
```

### `app.js`

```js
"use strict";

function mountBoard(doc) {
  const root = doc.getElementById("app");
  if (!root || root.localName !== "main") {
    throw new Error("Thiếu main#app.");
  }

  function need(id, tag) {
    const found = doc.querySelectorAll(`#${id}`);
    if (found.length !== 1 || !root.contains(found[0]) || found[0].localName !== tag) {
      throw new Error(`Cần đúng một ${tag}#${id} trong app.`);
    }
    return found[0];
  }

  const list = need("lessons", "ul");
  const status = need("status", "p");
  const report = need("report", "pre");
  const controls = Object.fromEntries(
    ["reverse", "rename", "add", "reload", "duplicate", "later"].map(
      (id) => [id, need(id, "button")]
    )
  );
  if (list.childNodes.length !== 0) throw new Error("List phải trống khi mount.");

  const initial = [
    { id: "dom", title: "Cây DOM", minutes: 20 },
    { id: "events", title: "Sự kiện", minutes: 30 },
    { id: "forms", title: "Biểu mẫu", minutes: 25 }
  ];
  const owner = new AbortController();
  let views = new Map();
  let model = [];
  let instanceSequence = 0;
  let nextId = 1;
  let renameVersion = 1;
  let timer = null;
  let disposed = false;
  let committing = false;

  function normalize(input) {
    if (!Array.isArray(input) || input.length > 8) {
      throw new Error("Snapshot phải là mảng tối đa tám bài.");
    }
    const seen = new Set();
    return input.map((item) => {
      if (!item || typeof item !== "object" || Array.isArray(item)) {
        throw new Error("Bản ghi không hợp lệ.");
      }
      const { id, title, minutes } = item;
      if (typeof id !== "string" || !/^[a-z][a-z0-9-]{0,23}$/.test(id)) {
        throw new Error("Khóa phải đúng định dạng đã quy định.");
      }
      if (seen.has(id)) throw new Error(`Khóa bị trùng: ${id}`);
      seen.add(id);
      if (typeof title !== "string" || title.trim().length < 1 || title.trim().length > 60) {
        throw new Error("Tên cần 1–60 đơn vị UTF-16 sau khi trim.");
      }
      if (!Number.isInteger(minutes) || minutes < 1 || minutes > 180) {
        throw new Error("Thời lượng cần là số nguyên 1–180 phút.");
      }
      return { id, title: title.trim(), minutes };
    });
  }

  function assertOwned() {
    if (!root.isConnected || doc.getElementById("app") !== root || list.parentNode !== root) {
      throw new Error("Instance không còn sở hữu gốc và list hiện hành.");
    }
    if (list.childNodes.length !== views.size) {
      throw new Error("List có node ngoài sổ view.");
    }
    for (const [id, view] of views) {
      if (view.row.parentNode !== list || view.id !== id) {
        throw new Error("Một hàng đã mất quyền sở hữu.");
      }
    }
  }

  function snapshotFocus() {
    const element = doc.activeElement;
    if (!element || !list.contains(element)) return null;
    const snapshot = { element, selection: null };
    if (element.localName === "textarea") {
      snapshot.selection = [
        element.selectionStart,
        element.selectionEnd,
        element.selectionDirection
      ];
    }
    return snapshot;
  }

  function restoreFocus(snapshot) {
    if (!snapshot || doc.visibilityState !== "visible") return;
    const { element, selection } = snapshot;
    if (element.isConnected && list.contains(element)) {
      if (doc.activeElement !== element) element.focus({ preventScroll: true });
      if (selection) element.setSelectionRange(...selection);
    } else {
      controls.reverse.focus({ preventScroll: true });
    }
  }

  function showReport(label, changes) {
    report.textContent = JSON.stringify({
      action: label,
      changes,
      rows: model.map((record) => {
        const view = views.get(record.id);
        return {
          key: record.id,
          instance: view.instance,
          title: record.title,
          note: view.note.value,
          explanationOpen: view.details.open,
          listenerClicks: view.clicks
        };
      })
    }, null, 2);
  }

  function makeView(record) {
    const row = doc.createElement("li");
    row.dataset.key = record.id;
    const heading = doc.createElement("h3");
    const meta = doc.createElement("p");
    const label = doc.createElement("label");
    label.append(doc.createTextNode("Ghi chú đang sửa, chưa lưu:"));
    const note = doc.createElement("textarea");
    note.rows = 2;
    note.maxLength = 200;
    label.append(note);
    const details = doc.createElement("details");
    const summary = doc.createElement("summary");
    summary.textContent = "Giải thích cách giữ trạng thái";
    const explanation = doc.createElement("p");
    explanation.textContent = "Cùng khóa còn trong snapshot thì dùng lại bộ node này.";
    details.append(summary, explanation);
    const test = doc.createElement("button");
    test.type = "button";
    test.textContent = "Bấm thử listener";
    const count = doc.createElement("span");
    count.textContent = " Số lượt: 0";
    const remove = doc.createElement("button");
    remove.type = "button";
    remove.textContent = "Bỏ bài";
    row.append(heading, meta, label, details, test, count, remove);

    const listeners = new AbortController();
    const view = {
      id: record.id, row, heading, meta, note, details,
      instance: ++instanceSequence, clicks: 0,
      dispose() { listeners.abort(); }
    };
    test.addEventListener("click", () => {
      if (disposed || views.get(record.id) !== view || row.parentNode !== list) return;
      view.clicks += 1;
      count.textContent = ` Số lượt: ${view.clicks}`;
      showReport("Bấm listener của một view", null);
    }, { signal: listeners.signal });
    remove.addEventListener("click", () => {
      if (views.get(record.id) !== view || row.parentNode !== list) return;
      run("Bỏ một khóa và bỏ bản nháp của nó", () => {
        commit(model.filter((item) => item.id !== record.id), "Bỏ bài");
      });
    }, { signal: listeners.signal });
    return view;
  }

  function patch(view, record) {
    if (view.heading.textContent !== record.title) {
      view.heading.textContent = record.title;
    }
    const text = `${record.minutes} phút — instance ${view.instance}`;
    if (view.meta.textContent !== text) view.meta.textContent = text;
    // Không gán note.value, details.open hay view.clicks ở đây.
  }

  function commit(input, label) {
    if (disposed) throw new Error("Instance đã được dọn.");
    if (committing) throw new Error("Không nhận commit lồng nhau.");
    const next = normalize(input);
    assertOwned();
    const nextViews = new Map();
    const created = [];
    try {
      for (const record of next) {
        let view = views.get(record.id);
        if (!view) {
          view = makeView(record);
          created.push(view);
        }
        nextViews.set(record.id, view);
      }
    } catch (error) {
      for (const view of created) view.dispose();
      throw error;
    }

    const focus = snapshotFocus();
    const changes = { created: created.length, reused: next.length - created.length, moved: 0, removed: 0 };
    committing = true;
    try {
      let cursor = list.firstChild;
      for (const record of next) {
        const view = nextViews.get(record.id);
        if (view.row !== cursor) {
          if (view.row.parentNode === list) changes.moved += 1;
          list.insertBefore(view.row, cursor);
        }
        patch(view, record);
        cursor = view.row.nextSibling;
      }
      for (const [id, view] of views) {
        if (!nextViews.has(id)) {
          list.removeChild(view.row);
          view.dispose();
          changes.removed += 1;
        }
      }
      views = nextViews;
      model = next;
      assertOwned();
      restoreFocus(focus);
      status.textContent = `${label}: ${model.length} bài. Bản nháp chỉ giữ cho khóa còn tồn tại.`;
      showReport(label, changes);
    } finally {
      committing = false;
    }
  }

  function run(label, action) {
    if (disposed) return;
    try {
      action();
    } catch (error) {
      status.textContent = `${label} không thành công: ${error.message}`;
      console.error(error);
    }
  }

  function bind(id, action) {
    controls[id].addEventListener("click", () => run(id, action), { signal: owner.signal });
  }

  bind("reverse", () => commit([...model].reverse(), "Đảo thứ tự"));
  bind("rename", () => {
    if (!model.some((item) => item.id === "dom")) throw new Error("Hiện không có khóa dom.");
    const title = `Cây DOM — phiên bản ${renameVersion}`;
    commit(model.map((item) => item.id === "dom" ? { ...item, title } : item), "Cập nhật tên cùng khóa");
    renameVersion += 1;
  });
  bind("add", () => {
    const record = { id: `new-${nextId}`, title: `Bài thêm ${nextId}`, minutes: 15 };
    commit([...model, record], "Thêm khóa mới");
    nextId += 1;
  });
  bind("reload", () => commit(initial, "Nạp dữ liệu đầu; không xóa draft của khóa còn sống"));
  bind("duplicate", () => {
    if (model.length === 0) throw new Error("Cần ít nhất một bài để tạo dữ kiện trùng.");
    commit([...model, { ...model[0] }], "Thử trùng khóa");
  });
  bind("later", () => {
    if (timer !== null) return;
    controls.later.disabled = true;
    status.textContent = "Sẽ đảo sau 3 giây. Hãy đặt con trỏ vào một ghi chú.";
    timer = setTimeout(() => {
      timer = null;
      controls.later.disabled = false;
      run("Đảo có hẹn", () => commit([...model].reverse(), "Đảo có hẹn"));
    }, 3000);
  });

  commit(initial, "Khởi tạo");
  return {
    dispose() {
      if (disposed) return;
      disposed = true;
      if (timer !== null) clearTimeout(timer);
      timer = null;
      owner.abort();
      for (const view of views.values()) view.dispose();
      views.clear();
      model = [];
    }
  };
}

mountBoard(document);
```

### Đọc kết quả theo khóa, không theo hàng số mấy

Sau khởi tạo, báo cáo có ba instance. Với đúng thứ tự dữ liệu đã cho, `dom`, `events`, `forms` nhận lần lượt `1`, `2`, `3`. Trong hàng Sự kiện, gõ “Ôn event delegation”, mở phần giải thích và bấm listener hai lần. Bấm “Đảo thứ tự”. Kết quả cần đọc:

- Thứ tự khóa thành `forms`, `events`, `dom`.
- `events` vẫn là instance `2`, không phải một instance mới mang số khác.
- Ghi chú vẫn có chữ vừa nhập, phần giải thích vẫn mở, số lượt vẫn là `2`.
- Bấm listener ở hàng ấy một lần nữa cho `3`, không cho `4` hay `5`.

Nút cập nhật tên đổi nội dung của hàng `dom`, không thay khóa. Viết một ghi chú ở hàng này rồi cập nhật tên: tên được model patch, ghi chú không bị ghi đè. Đây không phải “DOM được ưu tiên hơn dữ liệu” một cách chung chung; hai trường có chủ sở hữu khác nhau theo hợp đồng đã nêu.

Để thử focus, bấm nút đảo sau ba giây, sau đó đưa focus vào textarea của một hàng và chọn một đoạn chữ. Khi timer chạy, chương trình đọc **model hiện hành** để đảo, không giữ một snapshot dữ liệu đã lỗi thời từ lúc bấm. Sau cập nhật, control còn tồn tại được chọn lại theo tham chiếu đã chụp. Cần quan sát thực tế trong trình duyệt về con trỏ, cuộn và bàn phím; một test DOM giả không chứng minh đầy đủ tương tác này.

### Những quyết định thiết kế cần giữ rõ

1. **Khóa đến từ model đã kiểm tra.** ID không suy từ tên bài, chỉ số hoặc text đang hiện. Bản ghi được sao chép khi normalize để trạng thái đang dùng không phụ thuộc một object ngoài bị sửa tiếp.
2. **View mới tạo một lần cho một vòng đời khóa.** Listener gắn trong `makeView()`, không gắn ở mỗi patch. Điều kiện `views.get(id) === view` chặn một handler cũ nhận nhầm quyền khi cùng chuỗi khóa đã có instance khác.
3. **Patch chỉ ghi vùng thuộc model.** Textarea, trạng thái details và bộ đếm không nằm trong đường patch. Nếu yêu cầu sản phẩm đổi thành “model điều khiển ghi chú”, phải thay hợp đồng và xử lý xung đột draft, không chỉ gán `.value` vô điều kiện.
4. **Thứ tự mới và sổ view là hai phần riêng.** Cursor đặt đúng hàng, Map tìm đúng thực thể. Việc Map có thứ tự lặp không tự di chuyển node trong tài liệu.
5. **Xóa có dọn ownership.** Node được tháo, listener riêng của hàng bị abort và Map bỏ tham chiếu. `dispose()` dọn cả timer, các nút ngoài và view còn lại khi nơi tích hợp tháo toàn widget; HTML độc lập mount một lần và không gọi dispose ngay sau khởi tạo.

### Nhánh biên và giới hạn của bản thử nghiệm

Bấm thử khóa trùng khi còn ba bài. Snapshot phải bị từ chối trước commit, không có hàng mới và ghi chú cũ vẫn còn. Lỗi không được biến thành một “bài cuối thắng” trong Map. Nếu danh sách đã đủ tám bài, nút thử trùng có thể báo giới hạn dung lượng trước khi gặp khóa trùng; thử fixture ba bài khi cần chẩn đoán đúng quy tắc trùng.

Bỏ hàng Sự kiện rồi nạp lại bộ đầu. Khóa `events` quay lại với instance mới, ghi chú rỗng và bộ đếm `0`. Các khóa chưa bị bỏ vẫn giữ instance của chúng. “Nạp bộ đầu” là nạp model, không phải lệnh khôi phục toàn bộ trạng thái giao diện về lúc tải trang. Muốn một lần bắt đầu sạch hoàn toàn cho thí nghiệm, tải lại trang.

Thử bỏ mọi hàng: list rỗng là snapshot hợp lệ. Thêm bài sau đó phải tạo hàng mới; thao tác đảo trên mảng rỗng vẫn hợp lệ. Không gọi phương thức trên `null` chỉ vì list không có hàng đầu.

Trong một bản sao, dùng Elements chuyển một `li` của list sang một vùng khác, rồi bấm đảo. Lượt commit phải báo mất quyền sở hữu, không âm thầm kéo hàng về. Khôi phục bằng cách tải lại bản gốc trước khi thử tiếp. Tương tự, nếu đổi `id="report"` trong HTML, mount phải báo lỗi cấu trúc trước khi gắn các handler.

Mẫu không xử lý rich editor, custom element, iframe, virtual scrolling hoặc xung đột từ một backend. Không nên áp nó cho các trường hợp ấy bằng cách chỉ tăng giới hạn số hàng. Ngoài ra, một commit lỗi bất ngờ sau khi đã bắt đầu sửa cây không có rollback toàn phần; ứng dụng thật phải coi đó là lỗi instance và có đường phục hồi, không tiếp tục báo mọi snapshot là thành công.

## 6. Từ ví dụ nhỏ tới những chính sách thường bị nhầm

### Lọc ra khỏi model khác với chỉ ẩn bằng trình bày

Nếu `next` chỉ chứa các bài hợp bộ lọc, những bài bị lọc mất khóa ở lượt ấy, nên view bị tháo và draft bị bỏ theo chính sách demo. Nếu mong muốn đổi bộ lọc rồi vẫn thấy draft, có hai hướng thiết kế khác:

- Giữ toàn bộ view theo model và chỉ đổi khả năng hiển thị; cần kiểm tra focus không nằm trong phần bị ẩn.
- Giữ draft theo khóa ở model riêng; view có thể được tạo lại khi trở về.

Không được gọi cả hai cách là “lọc” rồi kỳ vọng cùng kết quả. Việc có khóa chỉ giải quyết cách đối chiếu **những thực thể được đưa vào một lượt**, không tự quyết định dữ liệu nào phải được giữ ngoài DOM.

### Cùng khóa nhưng đổi loại hàng cần một quy tắc khác

Một số danh sách cho phép cùng ID đổi từ hàng đơn giản sang hàng có form hoặc media. Nếu cấu trúc mới không tương thích với view cũ, chỉ so ID là chưa đủ. Có thể định nghĩa danh tính view bằng cặp loại và ID, hoặc có migration chủ động giữ những phần trạng thái được duyệt. Mẫu không có thay loại, nên mọi khóa đều dùng cùng cấu trúc HTML.

### Đừng “bảo toàn” bằng cách lưu mọi object mãi mãi

Giữ view của khóa đã xóa trong một cache vô hạn làm draft và listener tiếp tục có vòng đời không rõ ràng. Nếu sản phẩm có Undo, cache cần giới hạn, thời điểm hết hạn và quyền phục hồi. Nếu không, xóa khỏi Map và dọn tài nguyên là điều đúng. Không dùng một bộ nhớ phình dần để che việc thiếu quyết định về trải nghiệm người dùng.

### Di chuyển và accessibility phải được kiểm tra đầu-cuối

Một hàng giữ ID nhưng nhãn hoặc vùng live báo cáo có thể vẫn gây trải nghiệm khó hiểu khi thứ tự thay đổi. Dùng control HTML gốc, nhãn rõ và không loại focus outline. Kiểm thử Tab, Shift+Tab, Enter, Space và thứ tự đọc trong môi trường mục tiêu. Focus fallback trong mẫu chỉ là một quy tắc nhỏ: nếu control trong hàng bị bỏ không còn, đưa điểm tương tác về nút đảo ở toolbar.

[HTML Standard về focus](https://html.spec.whatwg.org/multipage/interaction.html#focus) và [API selection của text control](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#textFieldSelection) là tài liệu cho các thao tác được dùng. Chúng không thay cho việc kiểm thử widget bằng bàn phím và công nghệ hỗ trợ thực tế.

## 7. Chẩn đoán bằng bằng chứng của danh tính và lượt ghi

Khi người học báo “ghi chú bị chạy sang bài khác”, hãy ghi các dữ kiện của cùng một lượt:

- Snapshot trước và sau, đặc biệt là danh sách khóa theo thứ tự.
- Cách tạo khóa: khóa miền dữ liệu hay vị trí trong mảng.
- View đang ánh xạ tới node nào; so `oldRow === currentRow`, không chỉ so chữ.
- Vùng nào patch đã ghi: tên, toàn hàng hay property của control.
- Bản ghi có bị loại khỏi snapshot trong một lượt trung gian không.
- Có handler, timer hoặc cache nào còn giữ view đã bị dọn không.

Một quy trình sửa theo tầng sẽ ngắn hơn thay mọi phương thức DOM cùng lúc:

| Bằng chứng | Câu hỏi tiếp theo | Hướng xử lý |
| --- | --- | --- |
| Key đổi khi chỉ sửa tên | Danh tính có đang phụ thuộc dữ liệu có thể sửa? | Chọn ID ổn định và rà migration. |
| Cùng key, node mới | Đường render có tạo lại hàng cho mọi bản ghi? | Tra view trước, chỉ tạo khi thiếu. |
| Cùng node, note rỗng | Patch có gán `.value` hoặc ghi lên tổ tiên? | Thu hẹp vùng ghi và chốt chủ sở hữu draft. |
| Một bấm tăng nhiều lần | Listener có được gắn trong patch? | Chỉ gắn ở tạo view; dọn khi hủy. |
| Note giữ nhưng focus mất | Node có bị tháo/chèn hoặc cập nhật control? | Giảm thao tác và thiết kế focus riêng. |
| Trở về bộ lọc thì draft mất | Có lượt khóa bị loại khỏi model hiển thị? | Quy định kho draft hoặc cơ chế ẩn, không đổ lỗi cho Map. |

Báo cáo demo chụp các giá trị nguyên thủy ở lúc thao tác. Nó không theo dõi trực tiếp từng lần gõ hoặc toggle details. Đọc báo cáo cũ không chứng minh trạng thái textarea hiện hành chưa đổi. Khi điều tra, phân biệt bản chụp ở lượt trước với lần đọc node đang sống.

## Lỗi thường gặp và cách sửa

Mỗi ca bắt đầu từ một fixture sạch. Ghi snapshot, khóa, instance và vùng mà patch đã ghi trước khi đổi phương thức DOM.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Dùng chỉ số mảng làm khóa khi thêm một bài ở đầu. | Vị trí đổi nhưng thực thể không đổi; draft của hàng cũ bị gắn với dữ liệu bài khác. | Dùng ID ổn định của model; gõ hai ghi chú khác nhau rồi thêm hoặc đảo và đối chiếu từng ID với đúng ghi chú. |
| Cho phép hai bản ghi cùng ID và gọi `Map.set()` cho cả hai. | Bản sau đè ánh xạ; một node không thể đại diện độc lập cho hai hàng. | Kiểm tra toàn bộ khóa bằng Set trước khi tạo view hoặc sửa cây; snapshot trùng phải giữ số node và draft cũ. |
| Đã giữ `li` nhưng patch gán `row.textContent` hoặc `note.value` mỗi lượt. | Cây con có thể bị thay hoặc giá trị hiện hành bị ghi đè, nên cùng node hàng chưa giữ được bản nháp. | Patch đúng heading và meta; giữ tham chiếu textarea rồi đổi tên cùng khóa, xác nhận cả đối tượng và `.value` không đổi. |
| Gắn listener trong vòng patch. | Mỗi snapshot thêm một callback, nên một lần bấm tăng nhiều lượt hoặc giữ closure cũ. | Gắn một lần trong `makeView()` và abort khi hủy; sau nhiều lần đảo, một lần bấm phải chỉ tăng đúng một. |
| Chỉ kiểm tra `isConnected` rồi kéo hàng từ một list khác về. | Nối trong tài liệu không chứng minh quyền sở hữu; cập nhật có thể chiếm node của instance khác. | Kiểm tra đúng gốc, cha trực tiếp và Map hiện hành trước commit; ca chuyển hàng ra ngoài phải báo lỗi, không kéo lại. |
| Lọc một khóa khỏi snapshot nhưng vẫn kỳ vọng bản nháp trở lại. | Theo hợp đồng demo, khóa vắng bị dispose; thêm lại cùng chuỗi là vòng đời mới. | Chọn rõ giữ draft trong model riêng hoặc chỉ ẩn view nếu sản phẩm cần phục hồi; nếu thật sự xóa thì kiểm tra instance mới và draft rỗng. |
| Tuyên bố giữ cùng node là đủ giữ focus, selection và mọi trạng thái nhúng. | Tháo/chèn có thể ảnh hưởng trạng thái do trình duyệt sở hữu; mock không chứng minh tương tác thực tế. | Giảm thao tác không cần thiết, thiết kế chính sách focus riêng và thử bàn phím/selection trên trình duyệt mục tiêu; không hứa fallback `insertBefore()` tương đương `moveBefore()`. |

## Bài thực hành

Mỗi bài dùng lần tải mới hoặc fixture riêng của sản phẩm mẫu. Các ghi chú, khóa và khoảng chờ là dữ kiện thử nghiệm, không phải dữ liệu đã lưu; không cộng dồn instance giữa các bài.

1. **Đổi thứ tự mà giữ thực thể.** Trên ba bài ban đầu, gõ “Bản A” ở `events`, mở details và bấm listener hai lần. Đảo hai lần. Nộp bảng trước/sau gồm thứ tự khóa, instance, ghi chú, trạng thái mở và bộ đếm của `events`; bấm listener thêm một lần để đối chiếu số tăng.
2. **Phân chia vùng ghi.** Gõ “Chưa chốt” vào ghi chú của `dom`, rồi bấm cập nhật tên bài DOM một lần. Nộp heading và ghi chú sau thao tác, tên hàm ghi heading và điều kiện mà bản nháp được phép giữ. Giải thích vì sao không dùng tên bài mới ghi đè lên textarea.
3. **Bỏ và thêm lại là vòng đời mới.** Bấm listener một lần ở `forms`, giữ tham chiếu hàng này trong Console của bản thử nghiệm, bấm bỏ nó rồi nạp dữ liệu đầu. Nộp khóa/thứ tự cuối, instance trước/sau của forms, kết quả so đối tượng, bộ đếm và instance của một hàng không bị bỏ.
4. **Từ chối trước khi công bố.** Trên ba bài ban đầu, gõ một ghi chú rồi bấm thử khóa trùng. Nộp ảnh chụp số hàng, thứ tự, instance và ghi chú trước/sau; chỉ ra bước phát hiện lỗi và giải thích vì sao chưa có hàng hay listener mới cho khóa trùng.
5. **Kiểm chứng tương tác và kết thúc vòng đời.** Trong trình duyệt mục tiêu, bấm đảo sau ba giây rồi chọn đoạn chữ trong textarea `events` trước khi timer chạy. Ghi control đang focus, selection và details trước/sau. Thử một lượt riêng khi focus vẫn ở toolbar. Cuối cùng, trong một bản sao tích hợp, giữ đối tượng trả về của `mountBoard()` từ lần mount duy nhất, hẹn đảo rồi gọi `dispose()` trước khi hết hạn; nộp bằng chứng timer không còn cập nhật. Không gọi mount lần thứ hai trên list đã có hàng.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Thứ tự cuối trở lại `dom`, `events`, `forms`. `events` vẫn là instance `2`, giữ “Bản A”, details mở và số lượt `2`; lần bấm tiếp theo cho `3`. Map dùng lại view theo khóa, patch không ghi draft và không gắn lại listener. Nếu chữ đúng nhưng instance đổi hoặc một bấm tăng hơn một, phép giữ thực thể chưa đạt.
2. Heading thành “Cây DOM — phiên bản 1”; ghi chú vẫn là “Chưa chốt”. `patch()` ghi heading/meta theo model, còn textarea do người học sở hữu trên view còn sống. Snapshot vẫn có khóa `dom` nên không cần một view mới. Nếu sản phẩm muốn model điều khiển ghi chú, phải đổi hợp đồng và xử lý xung đột draft rõ ràng.
3. Thứ tự cuối là `dom`, `events`, `forms`; forms từ instance `3` thành `4` trong lượt thử sạch. Tham chiếu cũ khác hàng mới, hàng cũ không còn nối và bộ đếm của hàng mới là `0`. `dom` và `events` vẫn giữ instance `1`, `2`. View forms cũ đã dispose; cùng chuỗi khóa xuất hiện lại không phục hồi draft hoặc closure cũ.
4. Vẫn ba hàng, cùng thứ tự, cùng instance và ghi chú. `normalize()` phát hiện ID trùng trước khi lập Map kế tiếp và trước vòng đặt node. Vì thế không có commit một phần cho lỗi dữ liệu này. Điều đó không chứng minh mọi lỗi bất ngờ sau lúc sửa cây đều tự rollback; bài đã nêu giới hạn ấy riêng.
5. Theo thiết kế, control textarea còn thuộc list được focus lại khi cần và được đặt lại offset selection đã chụp; details vẫn là phần tử cũ. Lượt focus toolbar không có snapshot trong list nên không tự chuyển vào textarea. Các kết quả focus/cuộn/IME phải được ghi từ trình duyệt, không suy từ mock. `dispose()` xóa timer, abort listener toolbar và từng view rồi bỏ tham chiếu; vì timer bị hủy nên không có lượt đảo hẹn sau dispose. Trong bản sao, thay lời gọi mount cuối bằng một biến nhận kết quả ngay từ lần mount đầu để gọi dispose, không gọi lại hàm mount lên cây đã khởi tạo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng `data-key` và cùng tên bài chưa đủ chứng minh một textarea là đúng đối tượng cũ?
2. Nếu Map giữ đúng thứ tự snapshot mới, vì sao chương trình vẫn cần bước đặt node trong DOM?
3. Một snapshot đã qua kiểm tra dữ liệu có chứng minh cả commit là giao dịch nguyên tử không? Khi nào cần phục hồi instance?
4. Vì sao listener cũ còn giữ chuỗi ID chưa đủ có quyền cập nhật một khóa được tạo lại? Điều kiện `views.get(id) === view` kiểm chứng gì?
5. Nạp lại bộ model ban đầu có đồng nghĩa xóa mọi draft của những khóa còn sống không? Quy tắc nào trong demo quyết định đáp án?
6. Khi tối ưu bằng `moveBefore()`, vì sao vẫn cần kiểm tra điều kiện API và thử tương tác, thay vì tuyên bố mọi fallback giữ trạng thái giống nhau?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Attribute và chữ là dữ liệu có thể giống nhau trên hai đối tượng khác. Cần so tham chiếu và kiểm tra quyền sở hữu, vòng đời; `oldNote === currentNote` là bằng chứng về đối tượng, còn `.value`, focus và selection là những phép kiểm tra trạng thái riêng.
2. Map là ánh xạ trong JavaScript, không tự thực hiện mutation trên cây tài liệu. Cursor và lệnh chèn đặt đúng hàng theo snapshot; Map chỉ giúp tra view của thực thể cần đặt.
3. Không. Kiểm tra trước giúp chặn lỗi đầu vào mà không sửa cây, nhưng một lỗi bất ngờ giữa nhiều mutation không có rollback toàn phần trong mẫu. Khi commit đã sửa một phần rồi thất bại, ứng dụng thật cần coi instance có thể không nhất quán và đi qua đường phục hồi được thiết kế.
4. Chuỗi ID có thể được tái sử dụng ở một vòng đời khác. So view trong Map với chính closure hiện tại xác nhận handler còn thuộc instance đang quản lý, kết hợp với cha trực tiếp và trạng thái disposed. Abort khi hủy còn giúp giải phóng quyền nhận sự kiện của view cũ.
5. Không. Demo patch chỉ trường model và giữ view của khóa vẫn tồn tại; vì vậy draft ở khóa còn sống được giữ. Khóa từng bị bỏ tạo lại view mới nên draft rỗng. Nạp lại trang mới là một lần bắt đầu sạch của toàn bộ thí nghiệm.
6. Giữ định danh đối tượng khác giữ mọi trạng thái nội bộ của trình duyệt. Đường move giữ trạng thái có hợp đồng và điều kiện riêng; đường tháo/chèn thông thường không đương nhiên tương đương. Cần kiểm tra hỗ trợ, node/document hợp lệ và hành vi mục tiêu, đặc biệt focus, composition, nội dung nhúng hoặc custom element ngoài phạm vi demo.

</details>

## Checklist nghiệm thu

- [ ] Khóa miền dữ liệu ổn định qua đổi tên/thứ tự và duy nhất trong mỗi snapshot của đúng danh sách.
- [ ] Snapshot lỗi dạng, giới hạn hoặc trùng khóa bị từ chối trước khi tạo view hay sửa cây.
- [ ] Map và cha trực tiếp khớp đúng bộ node hiện hành; node bị chuyển ra ngoài không bị kéo về ngầm.
- [ ] Cùng khóa còn sống giữ cùng row, textarea, instance và listener qua nhiều lần đổi thứ tự.
- [ ] Patch chỉ ghi trường model đã nhận quyền, không ghi đè draft, details hoặc bộ đếm.
- [ ] Khóa bị bỏ được tháo, abort listener và bỏ tham chiếu; thêm lại tạo vòng đời mới đúng chính sách.
- [ ] Lượt không đổi thứ tự không di chuyển hàng chỉ để tạo lại cùng đầu ra; báo cáo phân biệt tạo, dùng lại và di chuyển.
- [ ] List rỗng, mốc/ID thiếu và giới hạn tám hàng có kết quả hoặc lỗi rõ, không công bố thành công giả.
- [ ] Focus, selection, bàn phím và IME được kiểm tra riêng trên trình duyệt mục tiêu; mock chỉ xác nhận logic mà nó mô hình hóa.
- [ ] Dispose hủy timer và listener do widget sở hữu; đường phục hồi lỗi giữa commit không dựa vào giả định có rollback tự động.

## Ghi nhớ

Danh sách có khóa cần một hợp đồng về thực thể, vùng ghi và vòng đời. Map giúp tìm bộ node theo khóa; thuật toán đặt node giúp đổi thứ tự; patch quyết định giá trị nào được model cập nhật. Ba phần ấy cùng đúng mới tránh ghi chú bị xóa hoặc gắn sang bài khác.

Giữ đối tượng DOM là bằng chứng quan trọng nhưng chưa đủ cho mọi tương tác trình duyệt. Hãy kiểm chứng riêng draft, listener, focus, selection và dữ liệu bị loại khỏi snapshot. Trước khi tối ưu số lần di chuyển, làm cho các quyết định ấy đo được và đúng theo yêu cầu của danh sách.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Node và mutation algorithms](https://dom.spec.whatwg.org/#interface-node) — đối chiếu tham chiếu node, `insertBefore`, các điều kiện thay đổi cây và sự khác biệt giữa dùng lại node với nhân bản.
- [WHATWG DOM Standard: ParentNode](https://dom.spec.whatwg.org/#interface-parentnode) — tra `moveBefore`, `replaceChildren` và hợp đồng thao tác trên cây con; kiểm tra riêng hỗ trợ và điều kiện khi chọn đường giữ trạng thái.
- [ECMAScript Language Specification: Map Objects](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects) — tra ánh xạ khóa–giá trị; thứ tự Map không tự quyết định thứ tự DOM.
- [WHATWG HTML Standard: Form control infrastructure](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html) — tra giá trị hiện hành, mặc định và selection của control văn bản.
- [WHATWG HTML Standard: Focus](https://html.spec.whatwg.org/multipage/interaction.html#focus) — tra `activeElement`, xử lý focus và tùy chọn `preventScroll`.
- [WHATWG HTML Standard: The details element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-details-element) — tra trạng thái mở của phần giải thích; ví dụ giữ nguyên phần tử thay vì dựng lại nó khi model đổi thứ tự.
- [WHATWG HTML Standard: Preserving custom element state when moved](https://html.spec.whatwg.org/multipage/custom-elements.html#preserving-custom-element-state-when-moved) — tra bối cảnh mở rộng khi một hàng chứa custom element; không mặc định demo với phần tử gốc đã bao phủ lifecycle này.
