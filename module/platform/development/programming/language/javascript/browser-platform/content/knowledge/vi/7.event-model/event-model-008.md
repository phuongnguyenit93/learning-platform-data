# Ủy quyền sự kiện cho danh sách và phần tử động

> **Trọng tâm bài học:** Xây dựng bộ ủy quyền nhận sự kiện từ hàng động rồi ánh xạ đúng điều khiển, vùng sở hữu và record đang sống. **Nguyên tắc cốt lõi:** Đường phân phối chỉ đưa tín hiệu tới listener; chính ứng dụng phải kiểm tra trách nhiệm, định danh và vòng đời trước khi đổi dữ liệu.

## Mục tiêu học tập

- Phân biệt `target`, `currentTarget`, điều khiển hành động và record nghiệp vụ trong cùng một lượt click.
- Thiết kế bộ định tuyến dùng `closest()`, kiểm tra phạm vi và chủ sở hữu gần nhất.
- Kiểm chứng hành vi của hàng thêm sau, danh sách lồng và hàng mang ID bị sao chép.
- Phân biệt thay con của root với thay chính object root để chọn cleanup hoặc remount.
- Chọn loại sự kiện và pha phù hợp, không mặc định mọi tín hiệu đều bubble.
- Chụp command trước khi chờ và định nghĩa điều kiện loại bỏ kết quả của phiên đã dừng.

## 1. Một bộ điều khiển cho vùng giao diện thay đổi

Một danh sách bài học có thể được thêm mục sau khi tải dữ liệu, xóa mục đang xem hoặc cập nhật nội dung mà không tải lại trang. Nếu mỗi nút có một listener riêng, mã tạo phần tử cũng phải nhớ gắn listener, còn mã tháo thành phần phải thu hồi các đăng ký tương ứng. Cách đó vẫn hợp lệ, nhưng dễ làm logic dựng giao diện và logic tương tác phụ thuộc lẫn nhau.

**Ủy quyền sự kiện** là một cách tổ chức khác: đặt listener trên một tổ tiên ổn định, nhận sự kiện đi qua đó, rồi xác định điều khiển con có trách nhiệm xử lý. Không có listener nào được tự động sao chép xuống những phần tử mới. Chính sự kiện từ chúng đi tới listener đã có trên tổ tiên.

Ví dụ về ý tưởng:

```text
ul: listener click của danh sách
└── li: bài học A
    └── button: hành động đánh dấu
        └── span: nhãn mà người dùng bấm
```

Với một click phù hợp trong cây DOM thông thường, listener của `ul` có thể nhận sự kiện bắt đầu từ phần tử con. Đây là cơ sở của cách ủy quyền qua bubble. Có thể thiết kế ủy quyền ở capture khi cần, nhưng đổi pha cũng đổi thời điểm mà bộ điều khiển quan sát sự kiện. [MDN: Event bubbling](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Scripting/Event_bubbling)

Trong bài này, ta chọn hợp đồng cụ thể:

- Một danh sách sở hữu các hàng trực tiếp của nó.
- Mỗi hành động là một nút HTML thật, có tên hành động cố định.
- Mục mới dùng chung bộ điều khiển đã gắn ở danh sách.
- Hành động ngoài danh sách hoặc thuộc danh sách lồng bên trong không được xử lý nhầm.
- Kết thúc thành phần phải gỡ listener, không chỉ xóa phần nhìn thấy.

Ví dụ là giao diện học tập chạy hoàn toàn trong bộ nhớ của trang. Không có tài khoản, lời gọi API, lưu trữ lâu dài hay thao tác xóa dữ liệu trên máy chủ. Tải lại trang sẽ trở về dữ kiện ban đầu.

## 2. Tách đích phát, nơi nghe và đối tượng nghiệp vụ

Ba đối tượng thường bị gom nhầm vào một biến:

| Câu hỏi | Dữ liệu nên xem | Ví dụ khi bấm vào chữ trong nút |
| --- | --- | --- |
| Sự kiện được nhìn thấy với đích nào? | `event.target` | `span` nằm trong nút |
| Callback này đang chạy vì đăng ký ở đâu? | `event.currentTarget` | `ul` sở hữu listener |
| Lệnh này thuộc bài học nào? | Nút hợp lệ, hàng chứa nút và khóa trong model | Bài có ID `lesson-1` |

`target` không tự trở thành `ul` chỉ vì listener nằm trên `ul`. Ngược lại, `currentTarget` không phải nút con mà ta đang muốn xử lý. Phải giải quyết bước ánh xạ từ tín hiệu DOM sang lệnh của ứng dụng. [MDN: Event.target](https://developer.mozilla.org/en-US/docs/Web/API/Event/target), [MDN: Event.currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget)

Sai lầm quen thuộc là chỉ kiểm tra `event.target.matches("button")`. Cách đó bỏ lỡ click trên `span`, biểu tượng SVG hoặc một phần tử trang trí bên trong nút. Trong cây DOM thông thường, `closest()` giúp đi từ phần tử phát tới chính nó hoặc tổ tiên gần nhất khớp selector. Kết quả có thể là `null`; selector phải hợp lệ. [MDN: Element.closest()](https://developer.mozilla.org/en-US/docs/Web/API/Element/closest)

Một hàm ánh xạ nhỏ, chưa gắn với nghiệp vụ:

```js
function findOwnedButton(root, target) {
  const start = target instanceof Element
    ? target
    : target instanceof Node
      ? target.parentElement
      : null;

  if (!start) return null;

  const button = start.closest("button[data-action]");
  if (!(button instanceof HTMLButtonElement)) return null;
  if (!root.contains(button)) return null;
  if (button.closest("[data-lesson-list]") !== root) return null;
  if (button.matches(":disabled")) return null;

  return button;
}
```

Giả định của hàm là `root` và các node thuộc cùng một document thông thường. Kiểm tra `instanceof` ở đây không phải bộ chuyển đổi tổng quát giữa mọi iframe hay mọi realm. Nếu thành phần hỗ trợ nhiều document, phải thiết kế rõ constructor và hợp đồng đầu vào tương ứng.

Nhánh `Node` giúp hàm không mặc định mọi `EventTarget` đều là `Element`. Nếu ứng dụng chỉ nhận click UI thông thường, đích thường đã là phần tử. Việc kiểm tra vẫn làm rõ điều kiện trước khi gọi phương thức của `Element`; nó không biến mọi object thành node có thể định tuyến.

### Vì sao có cả contains và chủ sở hữu gần nhất?

`closest()` không biết ranh giới thành phần của ứng dụng. Nó có thể đi lên cao hơn vùng mà callback được phép xử lý. `root.contains(button)` bảo đảm nút còn nằm trong cây con của root tại thời điểm kiểm tra. Phương thức này cũng trả về đúng khi hai node là chính nó, nên nếu hợp đồng chỉ cho phép hậu duệ thì cần quy định thêm. [MDN: Node.contains()](https://developer.mozilla.org/en-US/docs/Web/API/Node/contains)

Kiểm tra thứ hai phục vụ một bài toán khác. Hãy tưởng tượng một hàng chứa một danh sách phụ cũng có các nút `data-action`. Danh sách ngoài chứa các nút ấy về mặt DOM, nhưng không sở hữu hành động của danh sách trong. Điều kiện:

```js
button.closest("[data-lesson-list]") === root
```

đặt ra quy ước rằng vùng được đánh dấu gần nút nhất là chủ sở hữu. Đây là **lựa chọn kiến trúc của ví dụ**, không phải quy tắc trình duyệt tự áp đặt. Nếu dự án dùng ranh giới khác, phải thay điều kiện cùng với hợp đồng của thành phần.

Không nhất thiết phải gọi `stopPropagation()` trong danh sách trong để che nó khỏi danh sách ngoài. Cho phép sự kiện đi tiếp nhưng từ chối hành động không thuộc quyền sở hữu thường dễ phối hợp hơn với các listener độc lập như thống kê tương tác hoặc bộ điều khiển của trang.

### Sơ đồ quyết định của bộ định tuyến

Sơ đồ mô tả chính sách của demo, không phải toàn bộ thuật toán dispatch của trình duyệt. Mọi nhánh từ chối đều kết thúc mà không tăng số lệnh hay sửa model.

```mermaid
flowchart TD
    A["Listener của list nhận tín hiệu"] --> B{"View còn hoạt động?"}
    B -->|Không| X["Bỏ qua, không đổi model"]
    B -->|Có| C["Tìm button từ target hoặc phần tử cha"]
    C --> D{"Nút tồn tại, enabled và thuộc đúng list gần nhất?"}
    D -->|Không| X
    D -->|Có| E["Tìm hàng con trực tiếp và tra Map bằng ID"]
    E --> F{"Record còn tồn tại và giữ đúng node hàng?"}
    F -->|Không| X
    F -->|Có| G{"Hành động có trong Map cho phép?"}
    G -->|Không| X
    G -->|Có| H["Tăng handled và áp dụng lệnh đồng bộ"]
    H --> I["Cập nhật đúng hàng, tổng hợp và thông báo"]
    J["Chủ sở hữu dispose view"] --> K["Đặt disposed, abort listener và kết thúc model"]
    K --> X
```

## 3. Phần tử động dùng chung listener, nhưng root phải còn là root cũ

Giả sử listener đã được gắn vào `list`:

```js
const list = document.querySelector("[data-lesson-list]");

function onListClick(event) {
  const button = findOwnedButton(list, event.target);
  if (!button) return;
  console.log("Hành động:", button.dataset.action);
}

list.addEventListener("click", onListClick);
```

Thêm một hàng bằng `append()` không cần gắn lại `onListClick` lên nút của hàng đó. Bỏ một hàng cũng không làm mất listener ở root. Tuy nhiên, ba thao tác sau không tương đương:

| Thay đổi | Root cũ còn tồn tại trong giao diện? | Điều cần kiểm tra |
| --- | --- | --- |
| Thêm, xóa, thay nội dung các hàng | Có | Bộ định tuyến còn hiểu markup mới không? Model và node có khớp không? |
| Thay toàn bộ con của root bằng `replaceChildren()` | Có | Listener root vẫn còn; các tham chiếu tới hàng cũ phải được cập nhật hoặc bỏ |
| Thay chính root bằng một node khác | Không | Node mới không kế thừa listener; kết thúc bộ cũ và mount bộ mới |

Một `ul` mới có cùng `id` với `ul` cũ vẫn là một object DOM khác. Query lại selector có thể tìm thấy root mới, nhưng đăng ký trước đó vẫn thuộc root cũ. Ủy quyền giải quyết vòng đời **các con của một root**, không tự giải quyết việc thay chủ sở hữu.

Tương tự, danh sách lấy từ `querySelectorAll()` rồi lặp để gắn listener chỉ xử lý những node được chọn trong lượt đó. Nó không trở thành cơ chế theo dõi node mới chỉ vì selector vẫn đúng. Với delegation, mã dựng hàng không cần biết callback click; đổi lại, bộ định tuyến phải hiểu chính xác cấu trúc và giới hạn của hàng.

## 4. Ví dụ hoàn chỉnh: danh sách bài học có thể thêm, đánh dấu và bỏ mục

### Dữ kiện và kết quả mong đợi

Tạo một file HTML với toàn bộ nội dung dưới đây, rồi mở trong trình duyệt hiện đại có `AbortController` và hỗ trợ listener với `signal`. Mã không dùng thư viện, không tải tài nguyên ngoài và không yêu cầu máy chủ cho phần minh họa này.

Ban đầu có hai bài: “DOM cơ bản” và “Sự kiện trong trình duyệt”, đều chưa đánh dấu. Người học có thể:

1. Thêm tên bài hợp lệ, không rỗng sau khi bỏ khoảng trắng ở hai đầu và dài tối đa 100 ký tự theo `String.length`.
2. Bấm nút đánh dấu của một hàng, kể cả bấm vào nhãn con trong nút.
3. Bỏ một hàng khỏi danh sách thử nghiệm đang ở bộ nhớ.
4. Dừng bộ điều khiển và giữ nguyên nội dung nhìn thấy.

Tên bài có thể trùng nhau. Mỗi hàng có ID nội bộ khác nhau; tên hiển thị không được dùng làm khóa. Bộ đếm “lệnh của danh sách” chỉ tăng khi một nút của hàng hợp lệ được xử lý, không tăng khi thêm bài hoặc bấm nền danh sách.

### Hợp đồng nghiệm thu và hai nhánh biên

| Ca độc lập hoặc chuỗi được nêu rõ | Đầu ra hoàn chỉnh cần kiểm tra |
| --- | --- |
| Trang vừa tải | `2 bài; 0 đã đánh dấu. Đã nhận 0 lệnh của danh sách.` |
| Từ trang mới, thêm “Biểu mẫu”, rồi bấm nhãn đánh dấu của hàng mới | `3 bài; 1 đã đánh dấu. Đã nhận 1 lệnh của danh sách.`; hàng mới có `aria-pressed="true"` |
| Từ trang mới, bỏ lần lượt hai hàng | `0 bài; 0 đã đánh dấu. Đã nhận 2 lệnh của danh sách.`; focus trở về ô tên |
| Từ trang mới, đánh dấu bài đầu rồi dừng | Giữ tổng hợp 2 bài, 1 đã đánh dấu, 1 lệnh; mọi điều khiển của demo bị vô hiệu hóa và lượt cũ không được nhận lệnh mới |

**Biên đầu vào:** Nhập chỉ dấu cách không tạo hàng và không tăng `handled`; trình duyệt có thể chặn chuỗi rỗng ngay ở bước kiểm tra form, còn khoảng trắng cần được kiểm tra sau `trim()`. Sửa nội dung phải xóa custom validity để người học thử lại được.

**Biên cấu trúc:** Nút của một danh sách con không được sửa record ngoài, dù callback ngoài vẫn có thể nhận tín hiệu. Hàng sao chép có ID giống hàng thật cũng không được nhận làm record gốc. Hai biên này được thử riêng ở phần 7; chúng kiểm tra tính nhất quán UI, không thay thế phân quyền ở máy chủ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử ủy quyền sự kiện cho danh sách</title>
  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }
    button, input { font: inherit; }
    button { cursor: pointer; }
    button:disabled { cursor: default; }
    :focus-visible { outline: 3px solid #1261a0; outline-offset: 3px; }
    form { display: flex; gap: .6rem; flex-wrap: wrap; align-items: end; }
    label { display: grid; gap: .25rem; flex: 1 1 18rem; }
    input { padding: .35rem; }
    ul { padding: 1rem 1rem 1rem 2.5rem; border: 1px solid #777; }
    li { margin-block: .8rem; }
    .lesson-title { font-weight: 600; }
    .state { display: block; }
    .actions { display: flex; gap: .5rem; flex-wrap: wrap; margin-top: .3rem; }
    li[data-done="true"] .lesson-title { color: #165c32; }
    #notice { min-height: 1.6em; }
  </style>
</head>
<body>
  <main>
    <h1>Danh sách bài học thử nghiệm</h1>
    <p>Chỉ thay đổi dữ liệu của lần mở trang này. Tải lại để bắt đầu lại.</p>

    <section id="lesson-view" aria-labelledby="list-heading">
      <h2 id="list-heading">Bài học của tôi</h2>
      <form id="add-form">
        <label for="lesson-title">
          Tên bài mới
          <input id="lesson-title" name="title" required maxlength="100"
                 autocomplete="off">
        </label>
        <button id="add-button" type="submit">Thêm bài</button>
      </form>

      <p id="summary"></p>
      <ul id="lesson-list" data-lesson-list aria-label="Các bài học"></ul>
      <p id="notice" role="status"></p>
      <button id="stop-button" type="button">Dừng bộ điều khiển</button>
    </section>
  </main>

  <script>
    function findOwnedButton(root, target) {
      const start = target instanceof Element
        ? target
        : target instanceof Node
          ? target.parentElement
          : null;
      if (!start) return null;

      const button = start.closest("button[data-action]");
      if (!(button instanceof HTMLButtonElement)) return null;
      if (!root.contains(button)) return null;
      if (button.closest("[data-lesson-list]") !== root) return null;
      if (button.matches(":disabled")) return null;
      return button;
    }

    function mountLessonList(view) {
      const list = view.querySelector("#lesson-list");
      const form = view.querySelector("#add-form");
      const input = view.querySelector("#lesson-title");
      const addButton = view.querySelector("#add-button");
      const stopButton = view.querySelector("#stop-button");
      const summary = view.querySelector("#summary");
      const notice = view.querySelector("#notice");
      const controller = new AbortController();
      const options = { signal: controller.signal };
      const records = new Map();
      let nextId = 1;
      let handled = 0;
      let disposed = false;

      function renderSummary() {
        const done = [...records.values()].filter(record => record.done).length;
        summary.textContent = `${records.size} bài; ${done} đã đánh dấu. ` +
          `Đã nhận ${handled} lệnh của danh sách.`;
      }

      function updateRow(record) {
        record.row.dataset.done = String(record.done);
        record.row.querySelector(".state").textContent = record.done
          ? "Trạng thái: đã đánh dấu"
          : "Trạng thái: chưa đánh dấu";
        const toggle = record.row.querySelector('button[data-action="toggle"]');
        toggle.setAttribute("aria-pressed", String(record.done));
      }

      function createAction(action, text, icon) {
        const button = document.createElement("button");
        button.type = "button";
        button.dataset.action = action;
        const decoration = document.createElement("span");
        decoration.setAttribute("aria-hidden", "true");
        decoration.textContent = icon + " ";
        const label = document.createElement("span");
        label.className = "action-label";
        label.textContent = text;
        button.append(decoration, label);
        return button;
      }

      function appendLesson(title) {
        const id = `lesson-${nextId++}`;
        const row = document.createElement("li");
        row.dataset.lessonId = id;
        const heading = document.createElement("span");
        heading.className = "lesson-title";
        heading.textContent = title;
        const state = document.createElement("span");
        state.className = "state";
        const actions = document.createElement("div");
        actions.className = "actions";
        const toggle = createAction("toggle", "Đánh dấu", "✓");
        const remove = createAction("remove", "Bỏ khỏi danh sách thử", "−");
        actions.append(toggle, remove);
        row.append(heading, state, actions);

        const record = { id, title, done: false, row };
        records.set(id, record);
        updateRow(record);
        list.append(row);
        renderSummary();
        return record;
      }

      function toggleRecord(record) {
        record.done = !record.done;
        updateRow(record);
        renderSummary();
        notice.textContent = `${record.title}: ` +
          (record.done ? "đã đánh dấu." : "đã bỏ đánh dấu.");
      }

      function removeRecord(record) {
        const neighbor = record.row.nextElementSibling ||
          record.row.previousElementSibling;
        records.delete(record.id);
        record.row.remove();
        renderSummary();
        notice.textContent = `Đã bỏ ${record.title} khỏi danh sách thử.`;
        const nextControl = neighbor?.querySelector("button");
        if (nextControl) nextControl.focus();
        else input.focus();
      }

      const actions = new Map([
        ["toggle", toggleRecord],
        ["remove", removeRecord]
      ]);

      function onListClick(event) {
        if (disposed) return;
        const button = findOwnedButton(list, event.target);
        if (!button) return;

        const row = button.closest("li[data-lesson-id]");
        if (!row || row.parentElement !== list) return;
        const record = records.get(row.dataset.lessonId);
        if (!record || record.row !== row) return;
        const action = actions.get(button.dataset.action);
        if (!action) return;

        handled += 1;
        action(record);
      }

      function onSubmit(event) {
        event.preventDefault();
        if (disposed) return;
        const title = input.value.trim();
        if (title.length === 0 || title.length > 100) {
          input.setCustomValidity("Nhập tên từ 1 đến 100 ký tự sau khi bỏ khoảng trắng ở hai đầu.");
          input.reportValidity();
          return;
        }
        input.setCustomValidity("");
        appendLesson(title);
        input.value = "";
        input.focus();
        notice.textContent = `Đã thêm ${title}.`;
      }

      function dispose() {
        if (disposed) return;
        disposed = true;
        controller.abort();
        for (const button of list.querySelectorAll("button")) {
          button.disabled = true;
        }
        input.disabled = true;
        addButton.disabled = true;
        stopButton.disabled = true;
        records.clear();
        notice.textContent = "Đã dừng bộ điều khiển; nội dung còn lại chỉ để xem. Tải lại để thử tiếp.";
      }

      list.addEventListener("click", onListClick, options);
      form.addEventListener("submit", onSubmit, options);
      input.addEventListener("input", () => input.setCustomValidity(""), options);
      stopButton.addEventListener("click", dispose, options);

      appendLesson("DOM cơ bản");
      appendLesson("Sự kiện trong trình duyệt");
      return dispose;
    }

    const disposeLessonList = mountLessonList(
      document.querySelector("#lesson-view")
    );
    // Chủ sở hữu view có thể gọi disposeLessonList() khi tháo view.
  </script>
</body>
</html>
```

### Đọc một lượt xử lý cụ thể

Bắt đầu bằng lần tải mới. Bấm vào chữ “Đánh dấu” của bài đầu:

1. Đích có thể là `span.action-label`, không phải `button`.
2. Sự kiện đến listener ở `list`; `findOwnedButton()` tìm nút gần đích nhất.
3. Nút nằm trong root và chủ sở hữu gần nhất đúng là root này.
4. Hàng là con trực tiếp của list; ID tìm được một record và record giữ đúng node hàng đó.
5. Map hành động chọn `toggleRecord`, không tìm hàm bằng tên tùy ý trên `window`.
6. `handled` tăng từ 0 lên 1; trạng thái bài đầu chuyển sang đã đánh dấu.
7. Chỉ nội dung trạng thái và thuộc tính liên quan được cập nhật. Nút hiện tại không bị thay thế nên focus không mất do render lại toàn bộ hàng.

Đầu ra tổng hợp là `2 bài; 1 đã đánh dấu. Đã nhận 1 lệnh của danh sách.` Thêm bài thứ ba không làm tăng số lệnh. Bấm nút đánh dấu của bài thứ ba làm số lệnh tăng lên 2 và số đã đánh dấu lên 2. Không có đoạn nào trong `appendLesson()` gắn listener lên nút mới.

### Những lựa chọn thiết kế của bản mẫu

**Root sống lâu hơn hàng.** Việc thêm và bỏ hàng không thay `list`. Nếu một router thay cả section, nó phải gọi hàm dispose của lần mount cũ trước khi lắp thành phần mới. Không mount hai lần trên cùng một view: mỗi lần mount có closure riêng và có thể tạo thêm một bộ listener riêng.

**DOM là đầu vào định tuyến, model là nơi kiểm tra lại.** `data-lesson-id` là một chuỗi để tra Map, không phải toàn bộ dữ liệu bài học. Kiểm tra `record.row === row` làm một hàng sao chép vô tình mang cùng ID không được nhận làm hàng gốc. Điều này giúp tránh nhầm định danh trong chính giao diện; nó không thay thế kiểm tra quyền hoặc xác nhận dữ liệu nếu sau này có máy chủ.

**Dữ liệu văn bản không được diễn dịch thành markup.** Tên bài được gán bằng `textContent`. Chuỗi nhập không được ghép thành selector hoặc tên hàm thực thi. Hành động chỉ có hai giá trị đã chọn trong Map. `dataset` lưu giá trị dưới dạng chuỗi; khi cần boolean, bản mẫu dùng model `record.done`, không dùng `Boolean(row.dataset.done)`, vì chuỗi `"false"` vẫn là giá trị truthy. [MDN: HTMLElement.dataset](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/dataset)

**Ngữ nghĩa điều khiển có sẵn.** Hành động dùng `button`, không biến `li` thành vùng bấm giả. Người dùng bàn phím có thể tới nút và kích hoạt theo cách của nút; callback click dùng chung cho đường kích hoạt đó. `type="button"` tránh việc các nút hàng bị hiểu là submit nếu cấu trúc sau này được đặt trong form. Nút đánh dấu giữ nhãn ổn định và dùng `aria-pressed` mô tả trạng thái. Khi bỏ hàng, mã đưa focus tới nút ở hàng lân cận hoặc ô thêm bài thay vì để nó rơi vào một node vừa bị tháo.

**Không chặn đường sự kiện khi không cần.** Listener của danh sách không gọi `stopPropagation()` và không gọi `preventDefault()` cho mọi click. Các nút hàng không có hành vi điều hướng cần hủy. Riêng form thêm bài dùng `preventDefault()` trong submit để ở lại bản thử đang chạy.

**Cleanup theo cùng một chủ sở hữu.** Bốn đăng ký của view dùng chung một controller, nhưng chỉ có **một listener click ủy quyền trên list**. Abort thu hồi các đăng ký của controller này, không xóa listener do bộ điều khiển khác tạo. Gỡ đăng ký bằng `signal` là một phần hợp đồng của `addEventListener()`. Nếu môi trường mục tiêu không hỗ trợ tùy chọn này, cần một nhánh cleanup lưu callback và gọi `removeEventListener()` đúng thông tin, không âm thầm giả định việc abort đã gỡ được. [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener)

## 5. Chọn sự kiện phù hợp với cách ủy quyền

Ủy quyền không có nghĩa “bất kỳ sự kiện nào cũng nổi lên đến document”. Phải xét đúng loại sự kiện và pha mà listener đăng ký. Thuật toán phân phối của DOM phân biệt đường capture và đường bubble; các cờ ngừng lan truyền cũng có thể làm listener mong đợi không được gọi. [WHATWG DOM: Dispatching events](https://dom.spec.whatwg.org/#concept-event-dispatch)

Một số quyết định thực tế:

| Nhu cầu | Hướng thiết kế | Lưu ý |
| --- | --- | --- |
| Hành động trên các nút trong danh sách | `click` ở root gần danh sách | Ánh xạ từ phần tử con tới nút sở hữu hành động |
| Theo dõi input mới được thêm | `input` ở root biểu mẫu phù hợp | Lọc đúng điều khiển và loại dữ liệu, không đọc nội dung mọi node |
| Quan sát focus đi vào ô động | Nghe `focus` ở capture, hoặc xem xét `focusin` phù hợp môi trường | Không chờ `focus` bubble như click |
| Hiệu ứng khi đi vào từng hàng | CSS nếu chỉ là trình bày; nếu dùng `mouseover`, phân biệt chuyển giữa các con | Không thay `mouseenter` bằng `mouseover` mà bỏ điều kiện biên |
| Thành phần bên trong Shadow DOM muốn báo lệnh ra ngoài | Hợp đồng sự kiện do thành phần công bố | Không suy toàn bộ nội bộ từ target ngoài boundary |

Ví dụ focus, giả sử root đã tồn tại và các ô con có `data-field`. Đây là đoạn tích hợp riêng, không cần thêm vào demo danh sách:

```js
function onFieldFocus(event) {
  const field = event.target;
  if (!(field instanceof HTMLInputElement)) return;
  if (!field.matches("input[data-field]")) return;
  console.log("Ô đang nhận focus:", field.dataset.field);
}

const fields = document.querySelector("#fields");
fields.addEventListener("focus", onFieldFocus, true);
// Khi tháo vùng: fields.removeEventListener("focus", onFieldFocus, true);
```

`focus` không bubble; capture là một cách triển khai delegation cho nhu cầu này. `focusin` là hướng khác cần kiểm tra hỗ trợ và hành vi trong môi trường mục tiêu. [MDN: focus event](https://developer.mozilla.org/en-US/docs/Web/API/Element/focus_event)

Với trỏ chuột, `mouseenter` không bubble. `mouseover` có thể tới root từ các con nhưng cũng xuất hiện khi chuyển giữa các phần bên trong cùng hàng. Nếu mục tiêu là một lần đi vào hàng, phải so hàng được định tuyến với vị trí `relatedTarget`, bỏ lượt mà vị trí cũ vẫn nằm trong hàng đó. Không cần JavaScript cho một đổi màu hover thuần túy. [MDN: mouseenter event](https://developer.mozilla.org/en-US/docs/Web/API/Element/mouseenter_event)

Đặt listener capture thật cao chỉ để “nghe cho chắc” có thể làm mã chạy trước listener ở điều khiển con và nhận quá nhiều tín hiệu không thuộc chức năng. Đặt ở document cũng tạo phạm vi rộng hơn cần thiết. Bắt đầu bằng tổ tiên ổn định gần nhất có đủ thông tin sở hữu; mở rộng chỉ khi có yêu cầu cụ thể.

## 6. Ranh giới DOM, thay đổi giữa lượt và công việc bất đồng bộ

### Danh sách lồng nhau

Trong bản mẫu, `button.closest("[data-lesson-list]")` là bộ lọc trách nhiệm. Một danh sách con có thể dùng listener riêng mà không cần biết danh sách ngoài xử lý thế nào. Nếu click con tiếp tục bubble ra ngoài, listener ngoài có thể được gọi nhưng trả về trước khi chạm model.

Điều này khác với câu “handler ngoài không bao giờ chạy”. Trong thiết kế có bộ lọc, callback vẫn có thể được gọi; chỉ lệnh nghiệp vụ bị từ chối. Khi thử bằng số log, nên tách số lần callback được gọi với số lệnh được chấp nhận. Bộ đếm trong demo là số lệnh được chấp nhận.

### Shadow DOM

`closest()` đi theo quan hệ phần tử của cây mà nó đang ở; nó không phải công cụ tổng quát dò xuyên mọi ranh giới thành phần. Từ bên ngoài Shadow DOM, target có thể được retarget thành host. `composedPath()` cho một góc nhìn về đường sự kiện, nhưng không công bố đầy đủ node trong closed shadow tree cho listener ngoài. [MDN: composedPath()](https://developer.mozilla.org/en-US/docs/Web/API/Event/composedPath)

Nếu một custom element muốn báo “đã chọn bài”, hợp đồng phù hợp thường là để nó tự xử lý nút nội bộ và công bố một sự kiện có tên cùng dữ liệu nghiệp vụ được tài liệu hóa. Thành phần ngoài nghe hợp đồng ấy thay vì phụ thuộc selector của nút riêng bên trong. Không nên sửa root thành document rồi kỳ vọng mọi hành động nội bộ tự trở thành một API ổn định.

### Cấu trúc hiện tại có thể khác lúc sự kiện bắt đầu

Một listener chạy trước listener root có thể đã tháo hoặc di chuyển hàng. Kiểm tra `contains`, chủ sở hữu và quan hệ hàng ở thời điểm callback là chính sách của bản mẫu: chỉ xử lý hàng **vẫn thuộc danh sách này**. Nếu sự kiện vẫn đi qua root theo đường phân phối đã được thiết lập nhưng node không còn thuộc root, bản mẫu bỏ lệnh.

Đây không phải bảo đảm rằng ứng dụng khác sẽ chọn cùng chính sách. Có hệ thống cần ghi nhận lịch sử từ một lệnh đã phát trước khi hàng bị tháo. Khi đó, tốt hơn là đóng gói dữ liệu của lệnh ở tầng chủ sở hữu thay vì lấy DOM đã đổi làm nguồn sự thật duy nhất.

### Không mang Event qua await để dùng currentTarget muộn

Sau khi callback đã kết thúc, `currentTarget` không còn là dữ liệu ổn định của tác vụ. Hãy lấy root, ID và hành động cần thiết ngay trong phần đồng bộ, rồi truyền một command rõ ràng. Giá trị thuộc event mô tả lượt phân phối không phải bản ghi nghiệp vụ lâu dài. [MDN: currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget)

Nếu sau này nút “đánh dấu” gọi Fetch, còn ba bài toán ngoài delegation phải xử lý riêng:

- Người dùng bấm lại trước khi yêu cầu trước hoàn tất: bỏ bấm lặp, xếp hàng hay thay lượt?
- Hàng bị bỏ hoặc view bị dispose trong lúc chờ: ai còn được nhận kết quả?
- Cùng một ID được nạp lại thành một bản model mới: kết quả cũ có thuộc bản hiện tại không?

Một bước chuẩn bị command có thể là:

```js
function createCommand(record, action) {
  return {
    lessonId: record.id,
    action,
    titleAtStart: record.title
  };
}
```

Object này chỉ chụp dữ liệu cần cho công việc. Nó chưa giải quyết hủy request, xác nhận máy chủ hay kiểm soát kết quả đến muộn. Cần thêm quy tắc phiên/generation hoặc tham chiếu record hiện hành, tín hiệu abort nếu API hỗ trợ, và kiểm tra quyền cập nhật trước khi render. Không dùng việc “đã gỡ click listener” để suy ra Promise đã chạy trước đó cũng tự ngừng.

Demo cố ý đồng bộ để làm rõ bộ định tuyến trước. Thêm async khi chưa định nghĩa ba chính sách trên sẽ che lỗi quyền sở hữu bằng một callback dài hơn, không làm delegation đầy đủ hơn.

## 7. Kiểm thử bằng đầu ra và các ca độc lập

Thử mỗi dòng với một lần tải mới, trừ khi dòng đó mô tả rõ một chuỗi thao tác. Không lấy trạng thái từ ca trước làm dữ kiện cho ca sau.

| Ca | Thao tác | Đầu ra phải quan sát được |
| --- | --- | --- |
| Khởi tạo | Mở trang | 2 bài, 0 đã đánh dấu, 0 lệnh |
| Con của nút | Bấm chữ hoặc biểu tượng ở nút đánh dấu đầu tiên | 1 bài đã đánh dấu, 1 lệnh; không cần bấm phần nền trống của button |
| Bấm nền | Bấm vùng trống của ul hoặc tên bài ngoài button | Model và bộ đếm lệnh không đổi |
| Mục thêm sau | Thêm “Biểu mẫu”, rồi đánh dấu mục vừa thêm | 3 bài, 1 đã đánh dấu, 1 lệnh |
| Bỏ mục | Bỏ bài đầu khi cả hai chưa đánh dấu | Còn 1 bài, 0 đã đánh dấu, 1 lệnh; focus vào nút của bài còn lại |
| Danh sách rỗng | Bỏ hai bài liên tiếp | 0 bài, 0 đã đánh dấu, 2 lệnh; focus về ô tên |
| Tên trùng | Thêm “DOM cơ bản”, đánh dấu riêng hàng mới | 3 bài, chỉ hàng mới có trạng thái đã đánh dấu |
| Nhập khoảng trắng | Nhập vài dấu cách rồi thêm | Không thêm hàng; có thông báo kiểm tra đầu vào |
| Dừng | Đánh dấu một bài rồi dừng | Giữ kết quả đang hiển thị; các điều khiển bị vô hiệu hóa; không nhận lệnh mới |
| Bàn phím | Dùng Tab đến nút đánh dấu và kích hoạt | Cùng kết quả nghiệp vụ như kích hoạt nút bằng chuột |

Hai phép thử cấu trúc sau dùng một bản thử riêng, không cần sửa nguồn chính thức của ứng dụng:

**Nút thuộc danh sách lồng:** Tạo một `ul` có `data-lesson-list` bên trong một hàng, đặt trong nó một nút `data-action="toggle"`. Bấm nút ấy không được làm hàng ngoài đổi trạng thái hoặc tăng bộ đếm ngoài. Chỉ `contains()` sẽ không chứng minh được tính chất này; điều kiện chủ sở hữu gần nhất mới tách hai vùng.

**Hàng sao chép:** Sao chép một hàng bằng công cụ Elements để có cùng `data-lesson-id`, đặt nó làm con trực tiếp của list rồi bấm nút ở hàng sao. Bản mẫu bỏ lệnh vì `record.row` không phải node sao. Việc nhìn giống nhau hoặc có cùng thuộc tính không làm hai node có cùng quyền sở hữu record. Đây là phép thử tránh nhầm giao diện, không phải mô hình phân quyền dữ liệu ở máy chủ.

Khi kiểm thử tự động, có thể gọi trực tiếp bộ định tuyến với dữ kiện giả lập để kiểm tra các nhánh guard. Tuy vậy, một mock trả về đúng `closest()` không chứng minh trình duyệt thực đã tính đường sự kiện, focus hay trạng thái disabled đúng như kỳ vọng. Phép thử trình duyệt vẫn cần cho tương tác, ngữ nghĩa bàn phím và cấu trúc DOM thực.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ bấm nền nút mới chạy, bấm nhãn không chạy | So sánh target trực tiếp với button; target có thể là span hoặc SVG con | Đi từ phần tử đích tới `closest("button[data-action]")`, xử lý null rồi kiểm tra phạm vi |
| Bài thêm sau không có tác dụng | Lượt query ban đầu chỉ gắn callback lên các nút cũ, không theo dõi node mới | Dùng listener ở root ổn định hoặc quản lý gắn riêng trong hàm tạo và cleanup tương ứng |
| Danh sách con làm đổi dữ liệu ngoài | `contains()` chỉ kiểm tra cây con, không phân biệt chủ sở hữu nghiệp vụ | Kiểm tra `button.closest("[data-lesson-list]") === list`, rồi hàng và record hiện hành |
| Một lần bấm đổi hai lần | Mount lặp với các closure mới làm nhiều bộ điều khiển cùng nhận click | Chủ sở hữu mount đúng một lần; dispose bộ cũ trước khi remount, không trông chờ chống trùng hai callback khác nhau |
| Sau render toàn bộ thì không nghe được nữa | Chính object root bị thay, nhưng listener vẫn thuộc node cũ | Giữ root khi thay con; nếu phải thay root, dispose bộ cũ và mount bộ mới, dựng lại tham chiếu record |
| Callback root không được gọi | Chọn sự kiện không bubble hoặc đường truyền bị dừng trước listener; sửa selector không giải quyết được | Xác minh loại sự kiện, pha và điểm dừng; với focus, cân nhắc capture thay vì chờ bubble |
| Bản async đọc currentTarget ra null | Đọc Event sau khi lượt dispatch đã kết thúc, thay vì giữ dữ liệu cần dùng | Chụp ID, action và quyền sở hữu trong phần đồng bộ; truyền command riêng và kiểm tra phiên trước render |
| Bỏ hàng làm focus không còn đích hợp lý | Điều khiển đang focus bị tháo mà không có bước chuyển focus | Chọn hàng lân cận trước khi tháo; sau thay đổi, focus vào nút phù hợp hoặc ô thêm nếu danh sách rỗng |
| Nội dung còn hoạt động sau khi view đóng | Chỉ xóa DOM; listener hoặc tác vụ đã tạo vẫn còn chủ sở hữu sống | Abort hoặc remove đúng listener, dừng công việc phụ và chặn kết quả đến muộn; cleanup gọi lặp phải an toàn |

Không tối ưu bằng cách chuyển mọi listener lên document. Với ba nút tĩnh, listener riêng có thể dễ đọc hơn một bộ định tuyến. Delegation thường đáng chọn khi nhiều điều khiển có cùng hợp đồng, số hàng thay đổi và root có vòng đời rõ ràng. Số listener ít hơn không tự bảo đảm thời gian xử lý nhanh hơn: selector, số sự kiện đi qua root và công việc trong handler vẫn cần đo khi có vấn đề thực tế.

## Bài thực hành

### Bài 1. Đổi markup của nút mà giữ hành vi

Dùng một bản HTML mới của demo. Trong `createAction()`, bọc nhãn vào thêm một `span` trang trí. Bấm vào nhãn sâu nhất của nút đánh dấu bài đầu.

Yêu cầu: kết quả vẫn là 2 bài, 1 đã đánh dấu và 1 lệnh. Giải thích vì sao không cần sửa bộ định tuyến khi phần tử con thay đổi nhưng hợp đồng `button[data-action]` vẫn còn. Không dùng cách gắn callback riêng lên span mới.

### Bài 2. Chứng minh ranh giới của danh sách lồng

Dùng một fixture mới có hai danh sách được đánh dấu bằng `data-lesson-list`, trong đó danh sách B nằm trong một hàng của A. Mỗi danh sách có bộ đếm lệnh riêng. Cùng sử dụng quy tắc chủ sở hữu gần nhất.

Yêu cầu: một click hợp lệ của B chỉ tăng bộ đếm nghiệp vụ B, dù callback A cũng có thể được gọi ở bubble. Ghi riêng “callback được gọi” và “lệnh được chấp nhận”, rồi giải thích hai số không nhất thiết bằng nhau. Không giải bằng cách chặn mọi sự kiện ở B.

### Bài 3. Phân biệt thay con với thay root

Tạo một trang thử chỉ có root và nút. Gắn listener ủy quyền đúng một lần. Thực hiện hai ca độc lập: thay các con bên trong root; hoặc thay chính root bằng một node mới cùng ID.

Yêu cầu: mô tả chính xác listener đang thuộc object nào ở mỗi ca và viết kế hoạch cleanup/remount cho ca thay root. Không khẳng định clone hoặc ID giống nhau sẽ mang listener theo. Nếu model giữ tham chiếu tới các hàng, kế hoạch còn phải nói cách cập nhật những tham chiếu ấy.

### Bài 4. Thiết kế lệnh bất đồng bộ trước khi viết request

Dùng một bộ dữ kiện mới: ID `lesson-a`, phiên view số 1, người dùng phát một lệnh đánh dấu; sau đó view bị tháo trước khi Promise mô phỏng hoàn thành. Không dùng dịch vụ thật.

Yêu cầu: vẽ hoặc mô tả đường đi từ giải quyết nút đến command, chụp ID trong phần đồng bộ và định nghĩa điều kiện từ chối kết quả của phiên đã dừng. Nêu rõ vì sao gỡ listener root chỉ chặn lệnh tương lai mà chưa đủ ngăn kết quả của lệnh đã phát. Chưa cần thêm chính sách này vào demo đồng bộ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

Giữ nguyên selector của nút và thêm lớp bọc vào `createAction()` thay cho lệnh append cũ, không thêm cả hai lệnh:

```js
const wrapper = document.createElement("span");
wrapper.append(label);
button.append(decoration, wrapper);
```

`closest()` tìm từ nhãn sâu nhất lên button, nên `findOwnedButton()` vẫn nhận cùng điều khiển. Từ bản mới, record đầu đổi `false` thành `true`, `handled` tăng đúng một; tổng hợp là `2 bài; 1 đã đánh dấu. Đã nhận 1 lệnh của danh sách.` Lớp bọc không cần callback riêng và không tạo thêm một lệnh. Với cây phức tạp hơn vẫn phải giữ các guard sở hữu, không coi closest là tự đủ.

### Đáp án bài 2

Trong fixture DOM thường có A chứa B, hai listener đều bubble, không listener nào dừng truyền và chỉ có một click hợp lệ của B, bảng đếm là:

| Bộ điều khiển | Callback được gọi | Lệnh được chấp nhận |
| --- | ---: | ---: |
| B | 1 | 1 |
| A | 1 | 0 |

Cả hai root có thể nằm trên đường phân phối, nhưng nút có chủ sở hữu gần nhất là B. Tại A, `button.closest("[data-lesson-list]") !== A` làm callback trả về trước khi tăng lệnh. Không cần `stopPropagation()`: bộ điều khiển A vẫn có thể phối hợp với các listener độc lập mà không xử lý nhầm record của B. Các số trên giả định fixture đúng và đường truyền không bị bộ khác can thiệp; không phải số bảo đảm cho mọi trang.

### Đáp án bài 3

- **Thay con:** đăng ký vẫn thuộc object root cũ đang sống. Click bubble từ nút mới có thể tới listener đó, không cần thêm lại listener. Tuy nhiên, phải dựng hoặc cập nhật model cho các hàng mới; trong demo, `record.row` còn trỏ hàng cũ sẽ khiến guard đúng đắn từ chối hàng mới.
- **Thay root:** đăng ký cũ vẫn thuộc node cũ, không đi theo ID. Quy trình là gọi dispose của lần mount cũ, thay root, tìm node mới, tạo model/phần tử mới và mount đúng một lần. Tải hai ca từ hai fixture độc lập; không lấy bộ đếm ca trước làm đầu vào.
- **Điều kiện đạt:** ca thay con chỉ chấp nhận đúng một lệnh sau khi model đồng bộ; ca thay root không có lệnh từ root mới trước remount và có đúng một lệnh sau remount. Kiểm tra thêm root cũ không còn quyền xử lý, thay vì chỉ quan sát root mới đã chạy.

### Đáp án bài 4

Đường lệnh là `target → nút thuộc root → hàng/record hiện hành → command chụp đồng bộ → Promise → kiểm tra quyền phiên/record → cập nhật`. Một fixture độc lập dưới đây tạo lượt chờ nhưng đóng view trước khi cho kết quả về:

```js
(async () => {
  const record = { id: "lesson-a", title: "Bài A", done: false };
  const records = new Map([[record.id, record]]);
  const session = { id: 1, disposed: false };
  let published = 0;
  let complete;
  const pending = new Promise(resolve => { complete = resolve; });

  // Các giá trị này được lấy ngay sau khi bộ định tuyến đã chấp nhận nút.
  const command = { lessonId: record.id, action: "toggle", sessionId: session.id };
  const originalRecord = record;

  async function applyWhenReady() {
    const result = await pending;
    if (session.disposed || command.sessionId !== session.id) return;
    if (records.get(command.lessonId) !== originalRecord) return;
    if (command.action !== "toggle") return;
    originalRecord.done = result.done;
    published += 1;
  }

  const task = applyWhenReady();
  session.disposed = true; // cleanup còn phải gỡ listener/tác vụ mà view sở hữu.
  complete({ done: true });
  await task;
  console.log({ done: record.done, published });
})();
```

Đầu ra là `{ done: false, published: 0 }`: lời hứa có hoàn thành nhưng không được công bố kết quả cho phiên 1 đã dừng. Đây là kiểm thử logic trong bộ nhớ, không phải mô phỏng đủ DOM. Nếu request hỗ trợ hủy, cleanup còn gửi tín hiệu abort; guard vẫn cần vì tác vụ có thể không hợp tác hủy hoặc đã hoàn tất. So sánh `records.get(id)` với record gốc chặn kết quả thuộc model đã bị thay bằng object mới cùng ID. Mỗi lần mount mới cần session và Map riêng, không sửa lại cờ của phiên cũ để tái sử dụng nó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một listener ở ul vẫn có thể xử lý nút được tạo sau khi đăng ký? Có callback nào được sao chép xuống nút không?
2. Tại sao `contains()` và kiểm tra chủ sở hữu gần nhất không thay thế nhau trong danh sách lồng?
3. Nếu click đi qua root theo đường phân phối cũ nhưng một listener trước đó đã chuyển hàng ra ngoài, demo chọn xử lý hay bỏ lệnh? Vì sao?
4. Tên bài trùng nhau và hai node cùng mang data-lesson-id có phải cùng một tình huống định danh không?
5. Vì sao chuyển listener của focus sang root mà không chọn capture có thể không cho kết quả như click?
6. Gỡ listener root có hủy mọi Promise đã khởi động và chứng minh delegation nhanh hơn listener riêng không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Sự kiện phù hợp từ nút mới đi qua tổ tiên theo hợp đồng phân phối; listener vốn đã nằm ở ul. Không có callback nào được sao chép xuống nút. Mã chỉ cần tiếp tục thỏa selector, phạm vi và model.
2. Contains trả lời nút có thuộc cây con hiện tại không; một root ngoài vẫn chứa nút của root trong. Chủ sở hữu gần nhất phân chia trách nhiệm theo quy ước ứng dụng, còn guard chứa và quan hệ hàng kiểm tra tính hợp lệ hiện tại.
3. Bỏ lệnh: chính sách là chỉ sửa hàng hiện vẫn thuộc root và đúng record. Đường phân phối của lượt không tự khẳng định quan hệ cây hiện tại; nhu cầu lịch sử phải có command riêng.
4. Không. Tên là dữ liệu hiển thị, được phép trùng trong khi ID nội bộ vẫn khác. Một node sao có cùng ID nhưng không phải `record.row` sẽ bị từ chối; đồng nhất chuỗi không đồng nhất object hàng.
5. Focus không bubble như click. Listener capture tại tổ tiên có thể quan sát focus của ô con; focusin là lựa chọn khác cần đối chiếu môi trường. Chọn pha theo yêu cầu, không nâng mọi listener lên document.
6. Không cho cả hai. Remove/abort listener chặn đăng ký tương lai của nó nhưng không tự thu hồi mọi công việc đã tạo; cần cleanup và guard riêng. Ít listener hơn cũng không nói đủ chi phí selector, số tín hiệu và công việc xử lý để kết luận nhanh hơn.

</details>

## Checklist trước khi xuất bản

- [ ] Root là object ổn định; chỉ một lần mount đang sở hữu cùng vùng giao diện.
- [ ] Click trên nhãn hoặc biểu tượng con tìm được đúng button, không chỉ click trên nền nút.
- [ ] Các nhánh null, đích không phù hợp và nút disabled kết thúc trước khi đổi model.
- [ ] Danh sách lồng không tăng bộ đếm hoặc đổi record của danh sách ngoài.
- [ ] Chỉ chấp nhận hàng trực tiếp, record còn tồn tại và đúng node mà record giữ.
- [ ] Tên bài trùng vẫn tạo các ID riêng; hàng sao chép cùng ID không được xử lý nhầm.
- [ ] Hàng thêm sau hoạt động mà không gắn listener click riêng hoặc gắn lại root.
- [ ] Thay con đi cùng cập nhật tham chiếu model; thay root có dispose và remount rõ ràng.
- [ ] Loại sự kiện và pha được chọn theo hợp đồng; không dùng stopPropagation để che lỗi sở hữu.
- [ ] Nhập chỉ khoảng trắng không thêm hàng; tên được hiển thị bằng textContent.
- [ ] Bỏ hàng giữ focus có đích hợp lý, kể cả khi danh sách rỗng; nút dùng được bằng bàn phím.
- [ ] Dispose gọi lặp an toàn, gỡ đúng listener; nhánh async riêng chặn kết quả sau dispose hoặc thay record.

## 8. Điều cần giữ lại

Đường đi sự kiện chỉ đưa tín hiệu tới callback. Một bộ ủy quyền tốt còn phải trả lời ba câu hỏi: **điều khiển nào được yêu cầu, nó thuộc vùng nào và model nào còn sở hữu nó**. Mục mới dùng lại listener vì nó nằm dưới root đang sống, không vì nút được gắn một callback vô hình.

Bắt đầu bằng root gần nhất ổn định, nút có ngữ nghĩa và danh sách hành động rõ ràng. Sau đó kiểm tra phần tử con, danh sách lồng, thay root, kết thúc view và đường async nếu có. Khi các ranh giới ấy được viết thành điều kiện có thể thử, delegation trở thành một hợp đồng có thể bảo trì thay vì một selector bắt tất cả click trên trang.

## Tài liệu tham khảo

- [MDN: Event bubbling](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Scripting/Event_bubbling): cơ sở capture/bubble và ý tưởng đặt listener trên tổ tiên.
- [MDN: Event.target](https://developer.mozilla.org/en-US/docs/Web/API/Event/target) và [Event.currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget): phân biệt đích quan sát với nơi đăng ký callback, cùng giới hạn sử dụng currentTarget.
- [MDN: Element.closest()](https://developer.mozilla.org/en-US/docs/Web/API/Element/closest): tìm phần tử khớp gần nhất và xử lý kết quả null.
- [MDN: Node.contains()](https://developer.mozilla.org/en-US/docs/Web/API/Node/contains): kiểm tra quan hệ chứa trong cây tại thời điểm gọi.
- [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener): đăng ký listener, capture và vòng đời với signal.
- [MDN: HTMLElement.dataset](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/dataset): ánh xạ data-* và bản chất chuỗi của dữ liệu thuộc tính.
- [WHATWG DOM: Dispatching events](https://dom.spec.whatwg.org/#concept-event-dispatch): nguồn chuẩn cho đường phân phối và các cờ liên quan.
- [MDN: focus event](https://developer.mozilla.org/en-US/docs/Web/API/Element/focus_event) và [mouseenter event](https://developer.mozilla.org/en-US/docs/Web/API/Element/mouseenter_event): các trường hợp không thể giả định bubble như click.
- [MDN: composedPath()](https://developer.mozilla.org/en-US/docs/Web/API/Event/composedPath): đọc giới hạn quan sát đường sự kiện qua Shadow DOM.
