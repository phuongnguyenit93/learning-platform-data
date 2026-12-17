# Kéo thả bằng Drag and Drop API và DataTransfer

> **Trọng tâm bài học:** Xây dựng đường kéo thả truyền một mã bài đã biết, rồi xác nhận đúng một lệnh đổi cột ở đích. **Nguyên tắc cốt lõi:** DataTransfer chỉ có cửa sổ truy cập theo lượt sự kiện; hiệu ứng kéo không thay thế model, kiểm tra payload hay quyền sở hữu của phiên.

## Mục tiêu học tập

- Phân biệt kho DataTransfer, phản hồi dropEffect và trạng thái đã xác nhận trong model.
- Chọn thời điểm ghi chuỗi tại dragstart, kiểm tra type khi đi qua đích và đọc payload đồng bộ tại drop.
- Thiết kế điều kiện nhận từ đúng nguồn, vùng đích, revision và schema của bài mẫu.
- Kiểm chứng một drop hợp lệ chỉ tăng bộ đếm một lần, còn hủy hoặc no-op không làm đổi cột.
- Dọn phiên, viền và listener đúng vòng đời mà không xóa thẻ đã chuyển thành công.
- Cung cấp select/button gọi cùng lệnh chuyển, sử dụng được bằng click/chạm không kéo và bằng bàn phím.

## Bối cảnh và kiến thức nền

Một bảng kế hoạch học tập có thể cho phép kéo một thẻ từ “Cần học” sang “Đang học”. Điều đáng học không phải là làm thẻ chạy theo con trỏ: trình duyệt đã có phản hồi kéo riêng. Phần ứng dụng phải quyết định dữ liệu nào được mang theo, vùng nào được nhận, lúc nào một thay đổi thực sự được xác nhận và phải dọn gì khi người dùng bỏ cuộc.

Trong bài này, ta xây dựng đúng một bảng cục bộ có ba bài cố định. Kéo thả và bộ chọn đích kèm nút bấm cùng gọi một lệnh đổi cột. Không có máy chủ, tệp tải lên, lưu trữ lâu dài hay dữ liệu riêng tư. Mã bài trong payload chỉ là dữ kiện học tập, không phải mã quyền truy cập.

Kiến thức nền cần có: sự kiện DOM, `preventDefault()`, `target/currentTarget`, `Map`, JSON và cleanup listener. Không cần thư viện.

## 1. Chọn đúng mô hình: kéo dữ liệu khác với tự điều khiển vị trí

HTML Drag and Drop là cơ chế sự kiện có nguồn kéo, đích thả và một kho dữ liệu đi kèm lượt thao tác. Nguồn và đích có thể không cùng là một phần tử. Ứng dụng nhận dữ liệu rồi tự thực hiện thay đổi phù hợp. Đây không phải một thuật toán sắp xếp danh sách được trình duyệt viết sẵn. [HTML Standard: Drag and drop](https://html.spec.whatwg.org/multipage/dnd.html#dnd)

Phân biệt hai bài toán:

| Nhu cầu | Mô hình nên cân nhắc |
| --- | --- |
| Kéo một thẻ để gửi ý định “chuyển bài này sang cột kia” | HTML Drag and Drop, có payload và drop target |
| Điều chỉnh một giá trị theo tọa độ liên tục trên một mặt phẳng | Một widget native thích hợp, hoặc Pointer Events với vòng đời riêng |
| Chỉ cần chọn bài và chọn cột đích | Select và button có thể đủ; không bắt buộc thêm kéo |
| Sắp xếp theo từng vị trí chèn | Cần thêm mô hình thứ tự, điểm chèn và phương án không kéo |

Bảng trong bài chọn thao tác **đổi cột và nối thẻ vào cuối cột đích**. Nó không suy vị trí chèn từ tọa độ, không triển khai kéo tự do và không hỗ trợ kéo giữa hai cửa sổ. Phạm vi nhỏ giúp kiểm tra chính xác một lần commit.

Một nguyên tắc thiết kế hữu ích: viết lệnh nghiệp vụ trước, sau đó để các kiểu đầu vào gọi lệnh đó. Nếu chỉ nút bấm hoạt động, việc đổi cột đã phải đúng; kéo thả chỉ bổ sung một đường gọi khác.

## 2. Đọc vòng đời theo trách nhiệm của từng phía

Luồng thường gặp bắt đầu bằng `dragstart` ở nguồn, đi qua các tín hiệu vào/ra/ở trên đích, có thể đến `drop`, rồi kết thúc tại nguồn bằng `dragend`. Một lượt bị hủy không bắt buộc có `drop`. Không dùng số lượng `dragover` để đếm số thao tác người dùng. [MDN: Drag operations](https://developer.mozilla.org/en-US/docs/Web/API/HTML_Drag_and_Drop_API/Drag_operations)

| Tín hiệu | Việc bảng mẫu làm |
| --- | --- |
| `dragstart` | Kiểm tra đúng tay nắm; ghi payload; giữ phiên nguồn |
| `dragenter` | Đánh dấu một vùng có thể nhận trong phiên hiện tại |
| `dragover` | Xác nhận lại điều kiện nhận và yêu cầu hiệu ứng move |
| `dragleave` | Giảm độ sâu đi vào vùng; chỉ dọn phản hồi trình bày |
| `drop` | Đọc payload ngay trong callback, xác minh và gọi lệnh đổi cột |
| `dragend` | Thu hồi phiên và phản hồi còn lại; không commit thêm |

`dragstart` có thể bị hủy để từ chối bắt đầu một thao tác không thuộc hợp đồng. Trong bảng này, chỉ khu vực tiêu đề được khai báo làm tay nắm; kéo một đoạn chữ chọn ở chỗ khác trong bảng không được dùng để khởi tạo phiên của bảng. [MDN: dragstart](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/dragstart_event)

`dragleave` không có nghĩa người dùng đã bỏ thao tác. Khi đi giữa các phần tử con, đích trực tiếp của sự kiện có thể đổi mà vẫn ở trong cùng một cột. Bởi vậy, nó không được xóa bài hay đổi trạng thái nghiệp vụ. [MDN: dragleave](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/dragleave_event)

Đặt tên biến cũng nên phản ánh hai lớp khác nhau:

- `active`: một phiên đầu vào còn được bảng công nhận.
- `record.column`: vị trí đã được ứng dụng xác nhận.
- `ready`: lớp CSS chỉ là phản hồi dự kiến.

Ba thứ này không được dùng thay nhau. Một cột đang nổi viền chưa phải nơi bài đã được chuyển đến.

## 3. DataTransfer là kho theo lượt, không phải chỗ giữ model

### Ghi và đọc đúng thời điểm

`DragEvent.dataTransfer` cung cấp ngữ cảnh dữ liệu của thao tác. Kho có các item và type; nội dung chuỗi thường đi cùng một nhãn kiểu dữ liệu. Một nhãn kiểu không tự xác minh giá trị của chuỗi. [MDN: Working with the drag data store](https://developer.mozilla.org/en-US/docs/Web/API/HTML_Drag_and_Drop_API/Drag_data_store)

Ở đường kéo của người dùng:

| Thời điểm | Cách dùng trong bài |
| --- | --- |
| `dragstart` | Ghi một chuỗi JSON bằng `setData()` |
| `dragenter/dragover` | Xem danh sách type; không cố đọc JSON |
| `drop` | Gọi `getData()` và kiểm tra chuỗi ngay trong handler |
| Sau callback | Dùng dữ kiện đã giải mã, không giữ Event để đọc lại kho |

`setData(type, value)` nhận chuỗi. Ghi lại cùng type thay nội dung của mục chuỗi đó; nó không tạo thêm một bản model mới. Trong một lượt native, bước sửa kho được thực hiện tại `dragstart`, không phải sau một `await`. [MDN: setData()](https://developer.mozilla.org/en-US/docs/Web/API/DataTransfer/setData)

`getData()` trả chuỗi rỗng khi không lấy được dữ liệu tương ứng. Với các drag event ở chế độ bảo vệ như `dragover`, nội dung không sẵn cho cách đọc này; danh sách type vẫn có thể được xem. Vì vậy, chuỗi rỗng ở `dragover` không chứng minh nguồn đã ghi hỏng. [MDN: getData()](https://developer.mozilla.org/en-US/docs/Web/API/DataTransfer/getData)

Bảng sử dụng type `application/x-learning-card+json` và một payload nhỏ:

```json
{"v":1,"id":"dom"}
```

Ý nghĩa của schema do bài mẫu quy định:

- `v` là phiên bản hợp đồng, hiện chỉ nhận số `1`.
- `id` là một trong ba ID đã có trong `Map`.
- Không có tiêu đề HTML, tham chiếu DOM, mật khẩu, đường dẫn tệp hay toàn bộ object bài học.
- Cột đích do vùng thả hiện tại quyết định, không lấy từ chuỗi nguồn.
- Ngoài hai field đó, decoder không nhận field phụ trong phiên bản này.

Đây là lựa chọn của ví dụ, không phải cấu trúc do nền tảng áp đặt. Dùng ID giúp một nơi giữ model, một nơi kiểm tra lệnh và một nơi render. Đừng lấy chuỗi nhận được làm selector để tìm một node tùy ý trên cả tài liệu.

### Không giữ DataTransfer qua thời gian chờ

Nếu sau này cần gọi API, hãy đọc, kiểm tra và chụp dữ kiện đồng bộ tại `drop`, rồi chuyển một command riêng cho tầng bất đồng bộ. Không viết handler bắt đầu bằng `await` rồi mới lấy `event.dataTransfer.getData(...)`. Quyền đọc kho không phải một tài nguyên được hứa tồn tại theo tuổi thọ Promise. [MDN: Reading the drag data store](https://developer.mozilla.org/en-US/docs/Web/API/HTML_Drag_and_Drop_API/Drag_data_store#reading_the_drag_data_store)

Trong bài hiện tại không có công việc bất đồng bộ. “Đã chuyển” luôn chỉ nói về model cục bộ; không có ý nghĩa máy chủ đã lưu.

## 4. Cho phép thả và chọn hiệu ứng là hai quyết định có điều kiện

Một drop target thường cần hủy `dragover` để nhận thao tác thả. Chỉ thêm listener `drop` không đủ để biến mọi khu vực thành nơi nhận. `dragover` lặp lại trong khi kéo, vì vậy kiểm tra phải rẻ và không commit model. [MDN: dragover](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/dragover_event)

Nguồn đặt `effectAllowed = "move"` trong `dragstart` để nêu thao tác được phép. Ngoài ra có các lựa chọn như copy hoặc các tổ hợp; không nên coi việc gán thuộc tính này ở một event bất kỳ là thay đổi chính sách nguồn. [MDN: effectAllowed](https://developer.mozilla.org/en-US/docs/Web/API/DataTransfer/effectAllowed)

Đích đặt `dropEffect` để phản hồi loại thao tác đang được đề nghị. Giá trị cuối còn liên quan chính sách được phép và lựa chọn của môi trường. Một biểu tượng con trỏ không tự sửa danh sách. Đặt `"move"` không có nghĩa trình duyệt đã đổi `record.column` giúp ta. [MDN: dropEffect](https://developer.mozilla.org/en-US/docs/Web/API/DataTransfer/dropEffect)

Ví dụ chỉ chấp nhận các trường hợp đồng thời thỏa mãn:

1. Bảng chưa bị gỡ.
2. Có phiên nguồn do chính instance này tạo.
3. Nguồn vẫn là node và record đã giữ khi bắt đầu.
4. Revision và cột nguồn chưa đổi.
5. Type của kho chứa nhãn đã chọn, không mang dấu hiệu kéo tệp.
6. Vùng đích là cột khác và thuộc đúng bảng.
7. Handler có thể thực hiện hủy mặc định.

Các bước này làm hợp đồng ứng dụng rõ hơn. Chúng **không** biến MIME type, biến trong JavaScript hay một drag event thành bằng chứng về quyền truy cập. Trong một ứng dụng có máy chủ, xác thực và kiểm tra quyền của lệnh vẫn là trách nhiệm riêng.

Đoạn mẫu cũng hủy `dragenter` khi đủ điều kiện. Chuẩn và triển khai có khác biệt ở một số chi tiết drag-and-drop; điều quan trọng trong ca chạy này là luôn xác nhận lại `dragover`, rồi xác minh lần cuối ở `drop`, thay vì phụ thuộc một tín hiệu vào vùng duy nhất. [MDN: Conditional drop targets](https://developer.mozilla.org/en-US/docs/Web/API/HTML_Drag_and_Drop_API/Drag_operations#conditional_drop_targets)

### Sơ đồ quyền sửa model trong bảng mẫu

```mermaid
flowchart TD
    A["Dragstart đúng tay nắm"] --> B["Ghi payload v1 và giữ nguồn cùng revision"]
    B --> C["Dragenter hoặc dragover tại vùng đích"]
    C --> D{"Phiên, type, vùng và khả năng hủy còn hợp lệ?"}
    D -->|Không| X["Không chấp nhận hoặc không commit"]
    D -->|Có| E["Hủy mặc định và phản hồi move, chưa đổi model"]
    E --> F["Drop: đọc chuỗi ngay trong callback"]
    F --> G{"Schema và ID khớp phiên hiện hành?"}
    G -->|Không| H["Thu hồi phiên và báo từ chối"]
    G -->|Có| I["Gọi moveCard của chủ sở hữu"]
    J["Select và nút Chuyển"] --> I
    I --> K{"Đích hợp lệ và khác cột hiện tại?"}
    K -->|Không| X
    K -->|Có| L["Đổi cột, revision, bộ đếm rồi render"]
    L --> M["Dragend chỉ dọn phản hồi, không chuyển lần hai"]
    N["Ẩn trang hoặc pagehide"] --> H
    O["Dispose cả bảng"] --> P["Thu hồi phiên, abort listener và khóa control"]
```

Sơ đồ mô tả quyết định của ứng dụng, không hứa trình duyệt luôn phát một chuỗi native giống hệt. Đường không đủ điều kiện không được nhảy thẳng vào bước đổi model; đường nút bấm không cần tạo DragEvent để dùng lại nghiệp vụ.

## 5. Ví dụ hoàn chỉnh: chuyển bài giữa hai cột

Tạo một file `lesson-dnd.html` bằng toàn bộ mã sau, mở trong trình duyệt hiện đại có JavaScript và AbortController. Có thể phục vụ qua máy chủ phát triển bạn đang dùng. Không cần cài gói hay tạo endpoint.

Dữ kiện ban đầu của **mỗi lần tải mới**:

- DOM và Sự kiện ở “Cần học”.
- Biểu mẫu ở “Đang học”.
- Số lần chuyển thành công bằng `0`.
- Khi chuyển sang một cột, thẻ được nối cuối danh sách ấy.
- Chọn lại cột đang ở không làm tăng số lần chuyển.
- Nút Chuyển là đường sử dụng đầy đủ, kể cả khi thiết bị không bắt đầu được native drag.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kế hoạch học tập: kéo hoặc chọn đích</title>
<style>
  body {
    margin: 2rem auto;
    padding: 0 1rem;
    max-width: 66rem;
    font: 1rem/1.55 system-ui, sans-serif;
    color: #192634;
    background: #f6f8fb;
  }
  button, select { font: inherit; min-height: 2.75rem; }
  button { padding: .4rem .8rem; }
  button:focus-visible, select:focus-visible {
    outline: 3px solid #1765ac;
    outline-offset: 3px;
  }
  .columns { display: grid; grid-template-columns: repeat(2, 1fr); gap: 1rem; }
  .zone { padding: 1rem; border: 2px solid #8092a4; border-radius: .5rem; background: white; }
  .zone.ready { border: 2px dashed #155e38; background: #eaf7ee; }
  .zone h2 { margin-top: 0; }
  ul { min-height: 10rem; padding: 0; list-style: none; }
  li { border: 1px solid #9caebb; border-radius: .4rem; padding: .75rem; margin-block: .75rem; }
  .handle { font-weight: 700; background: #eef2f7; padding: .6rem; cursor: grab; }
  .handle.dragging { opacity: .55; }
  .where { margin-block: .4rem; }
  .controls { display: flex; flex-wrap: wrap; gap: .5rem; align-items: end; }
  label { display: grid; gap: .25rem; }
  #summary, #status { padding: .6rem; background: #e9eef5; }
  @media (max-width: 42rem) { .columns { grid-template-columns: 1fr; } }
</style>

<main>
  <h1>Chọn cột cho bài học</h1>
  <section id="board" data-board aria-labelledby="board-title">
    <h2 id="board-title">Kế hoạch thử</h2>
    <p id="help">
      Kéo khu vực tiêu đề thẻ sang cột khác, hoặc chọn Đích rồi bấm Chuyển.
      Chỉ các bài có sẵn trong bảng này được nhận. Tải lại trang để bắt đầu lại.
    </p>
    <p id="summary"></p>
    <div class="columns">
      <section class="zone" data-dropzone="todo" aria-labelledby="todo-title">
        <h2 id="todo-title">Cần học</h2>
        <p>Thả bài vào vùng cột này; bài sẽ được nối cuối danh sách.</p>
        <ul id="todo-list" aria-labelledby="todo-title"></ul>
      </section>
      <section class="zone" data-dropzone="learning" aria-labelledby="learning-title">
        <h2 id="learning-title">Đang học</h2>
        <p>Thả bài vào vùng cột này; bài sẽ được nối cuối danh sách.</p>
        <ul id="learning-list" aria-labelledby="learning-title"></ul>
      </section>
    </div>
    <p id="status" role="status">Chưa có lần chuyển nào.</p>
    <button type="button" id="dispose">Gỡ hành vi của bảng</button>
  </section>
</main>

<script>
{
  "use strict";
  const root = document.getElementById("board");
  const summary = root.querySelector("#summary");
  const status = root.querySelector("#status");
  const disposeButton = root.querySelector("#dispose");
  const TYPE = "application/x-learning-card+json";
  const controller = new AbortController();

  const zones = new Map([
    ["todo", {
      label: "Cần học",
      zone: root.querySelector('[data-dropzone="todo"]'),
      list: root.querySelector("#todo-list"),
      depth: 0
    }],
    ["learning", {
      label: "Đang học",
      zone: root.querySelector('[data-dropzone="learning"]'),
      list: root.querySelector("#learning-list"),
      depth: 0
    }]
  ]);
  const records = new Map();
  const byHandle = new Map();
  let active = null;
  let disposed = false;
  let moves = 0;

  function listen(target, type, callback) {
    target.addEventListener(type, callback, { signal: controller.signal });
  }

  function say(message) {
    status.textContent = message;
  }

  function clearHighlights() {
    for (const entry of zones.values()) {
      entry.depth = 0;
      entry.zone.classList.remove("ready");
    }
  }

  function clearDrag() {
    const old = active;
    active = null;
    if (old) old.handle.classList.remove("dragging");
    clearHighlights();
  }

  function renderRecord(record) {
    record.where.textContent = "Hiện ở: " + zones.get(record.column).label;
    record.select.value = record.column === "todo" ? "learning" : "todo";
  }

  function renderSummary() {
    const counts = { todo: 0, learning: 0 };
    for (const record of records.values()) counts[record.column] += 1;
    summary.textContent = "Cần học: " + counts.todo +
      "; Đang học: " + counts.learning +
      "; Lần chuyển thành công: " + moves + ".";
  }

  function moveCard(id, to) {
    if (disposed || !zones.has(to)) return false;
    const record = records.get(id);
    if (!record || record.column === to) return false;

    clearDrag();
    record.column = to;
    record.revision += 1;
    moves += 1;
    zones.get(to).list.append(record.li);
    renderRecord(record);
    renderSummary();
    say("Đã chuyển " + record.title + " sang " + zones.get(to).label + ".");
    return true;
  }

  function addCard(id, title, column) {
    const li = document.createElement("li");
    const handle = document.createElement("div");
    handle.className = "handle";
    handle.draggable = true;
    handle.title = "Kéo bài " + title + " sang cột khác";
    handle.textContent = title;

    const where = document.createElement("p");
    where.className = "where";
    const controls = document.createElement("div");
    controls.className = "controls";
    const label = document.createElement("label");
    label.textContent = "Đích của " + title;
    const select = document.createElement("select");
    for (const [key, entry] of zones) {
      const option = document.createElement("option");
      option.value = key;
      option.textContent = entry.label;
      select.append(option);
    }
    label.append(select);
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.moveId = id;
    button.textContent = "Chuyển " + title;
    controls.append(label, button);
    li.append(handle, where, controls);

    const record = {
      id, title, column, revision: 0, li, handle, where, select, button
    };
    records.set(id, record);
    byHandle.set(handle, record);
    zones.get(column).list.append(li);
    renderRecord(record);
  }

  function currentSource(session) {
    if (!session || disposed) return null;
    const record = records.get(session.id);
    if (!record ||
        record.handle !== session.handle ||
        record.revision !== session.revision ||
        record.column !== session.from ||
        record.li.parentElement !== zones.get(session.from).list ||
        !root.contains(record.handle)) return null;
    return record;
  }

  function ownsZoneEvent(event, key) {
    const entry = zones.get(key);
    const target = event.target;
    return entry &&
      event.currentTarget === entry.zone &&
      target instanceof Element &&
      target.closest("[data-dropzone]") === entry.zone &&
      entry.zone.closest("[data-board]") === root;
  }

  function canReceive(event, key) {
    const dt = event.dataTransfer;
    const record = currentSource(active);
    if (!dt || !record || !ownsZoneEvent(event, key) ||
        key === record.column || !event.cancelable) return false;
    const types = Array.from(dt.types);
    return types.includes(TYPE) && !types.includes("Files") &&
      dt.effectAllowed === "move";
  }

  function acceptOver(event, key) {
    if (!canReceive(event, key)) return false;
    event.preventDefault();
    if (!event.defaultPrevented) return false;
    event.dataTransfer.dropEffect = "move";
    zones.get(key).zone.classList.add("ready");
    return true;
  }

  function decodePayload(raw) {
    if (typeof raw !== "string" || raw.length === 0 || raw.length > 128) {
      return null;
    }
    try {
      const value = JSON.parse(raw);
      if (value === null || typeof value !== "object" || Array.isArray(value)) {
        return null;
      }
      const keys = Object.keys(value);
      if (keys.length !== 2 || !keys.includes("v") || !keys.includes("id") ||
          value.v !== 1 || typeof value.id !== "string" ||
          !records.has(value.id)) return null;
      return value.id;
    } catch {
      return null;
    }
  }

  function onDragStart(event) {
    const record = byHandle.get(event.target);
    const dt = event.dataTransfer;
    clearDrag();
    if (disposed || !record || !dt ||
        record.li.parentElement !== zones.get(record.column).list) {
      event.preventDefault();
      return;
    }

    try {
      dt.clearData();
      dt.setData(TYPE, JSON.stringify({ v: 1, id: record.id }));
      dt.effectAllowed = "move";
    } catch {
      event.preventDefault();
      say("Không chuẩn bị được lượt kéo; hãy dùng Đích và nút Chuyển.");
      return;
    }

    active = {
      id: record.id,
      from: record.column,
      revision: record.revision,
      handle: record.handle
    };
    record.handle.classList.add("dragging");
    say("Đang kéo " + record.title + ". Chỉ thả vào cột khác trong bảng.");
  }

  function onDrop(event, key) {
    const session = active;
    if (!canReceive(event, key)) {
      clearDrag();
      return;
    }

    event.preventDefault();
    if (!event.defaultPrevented) {
      clearDrag();
      return;
    }

    const dt = event.dataTransfer;
    dt.dropEffect = "none";
    let id = null;
    try {
      id = decodePayload(dt.getData(TYPE));
    } catch {
      id = null;
    }

    if (active !== session || !currentSource(session) || id !== session.id) {
      clearDrag();
      say("Không nhận dữ liệu thả; vị trí bài không đổi.");
      return;
    }

    const moved = moveCard(id, key);
    dt.dropEffect = moved ? "move" : "none";
    if (!moved) {
      clearDrag();
      say("Không có thay đổi cột để xác nhận.");
    }
  }

  function onDragEnd(event) {
    if (active && active.handle === event.target) {
      clearDrag();
      say("Lượt kéo kết thúc mà không đổi cột.");
    } else {
      clearHighlights();
    }
  }

  function onClick(event) {
    const target = event.target;
    if (!(target instanceof Element)) return;
    const button = target.closest("button[data-move-id]");
    if (!button || button.closest("[data-board]") !== root) return;
    const record = records.get(button.dataset.moveId);
    if (!record || record.button !== button || button.disabled) return;

    const moved = moveCard(record.id, record.select.value);
    if (!moved) say("Bài vẫn ở cột hiện tại; không tăng số lần chuyển.");
    if (moved) record.button.focus({ preventScroll: true });
  }

  function cancelSession(message) {
    if (!active) return;
    clearDrag();
    say(message);
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    clearDrag();
    controller.abort();
    for (const record of records.values()) {
      record.handle.draggable = false;
      record.select.disabled = true;
      record.button.disabled = true;
    }
    disposeButton.disabled = true;
    say("Đã gỡ hành vi. Giữ lại vị trí hiện tại; tải lại để dùng bảng mới.");
  }

  addCard("dom", "DOM", "todo");
  addCard("events", "Sự kiện", "todo");
  addCard("forms", "Biểu mẫu", "learning");
  renderSummary();

  listen(root, "dragstart", onDragStart);
  listen(root, "dragend", onDragEnd);
  listen(root, "click", onClick);
  for (const [key, entry] of zones) {
    listen(entry.zone, "dragenter", (event) => {
      if (acceptOver(event, key)) entry.depth += 1;
    });
    listen(entry.zone, "dragover", (event) => {
      if (!acceptOver(event, key)) entry.zone.classList.remove("ready");
    });
    listen(entry.zone, "dragleave", (event) => {
      if (!ownsZoneEvent(event, key)) return;
      entry.depth = Math.max(0, entry.depth - 1);
      if (entry.depth === 0) entry.zone.classList.remove("ready");
    });
    listen(entry.zone, "drop", (event) => onDrop(event, key));
  }
  listen(disposeButton, "click", dispose);
  listen(window, "pagehide", () => {
    cancelSession("Trang rời đi; lượt kéo cũ không còn được nhận.");
  });
  listen(document, "visibilitychange", () => {
    if (document.visibilityState === "hidden") {
      cancelSession("Trang bị ẩn; lượt kéo cũ không còn được nhận.");
    }
  });
}
</script>
</html>
```

### Hợp đồng nghiệm thu của ca mẫu

Chỉ dùng ba mã `dom`, `events`, `forms` trong instance hiện tại. Với mỗi hàng dưới, tải trang mới trừ hàng có chuỗi thao tác được nêu rõ. Tổng số record luôn bằng ba; “thành công” trong bảng chỉ là kết quả cục bộ, không có xác nhận máy chủ.

| Đầu vào hoặc chuỗi thao tác | Đầu ra kiểm chứng được |
| --- | --- |
| Chưa thao tác | DOM, Sự kiện ở Cần học; Biểu mẫu ở Đang học; số lượt bằng 0 |
| Kéo DOM sang Đang học rồi nhận dragend | DOM ở cuối cột phải; hai cột có 1 và 2 bài; số lượt bằng 1 và không đổi khi dragend tới |
| Chọn Đang học rồi bấm Chuyển DOM | Cùng kết quả model như trên; nút của DOM được focus có chủ đích |
| Chọn lại Cần học cho DOM rồi bấm Chuyển | Hai cột vẫn 2 và 1 bài; số lượt bằng 0 |
| Phiên DOM nhận chuỗi hợp lệ nhưng id là events trong fixture | Từ chối ở đối chiếu phiên; cả DOM lẫn Sự kiện không chuyển |
| Phiên bị thu hồi trước drop | Không còn quyền commit từ lượt cũ; hiện lại trang không tự tái tạo active |
| Bấm Gỡ sau khi đã chuyển DOM một lần | Giữ vị trí và số lượt 1; control bị khóa, listener thuộc instance được gỡ |

Hai nhánh lệch ID và thu hồi phiên phải được kiểm tra riêng: một bên có dữ liệu đúng schema nhưng sai chủ thể, bên kia đã mất quyền xử lý dù chuỗi vẫn đúng. Không dùng riêng phản hồi con trỏ hoặc màu viền làm tiêu chí đạt.

### Đầu ra cần đối chiếu

Ở trang mới, summary là `Cần học: 2; Đang học: 1; Lần chuyển thành công: 0.`

Kéo DOM từ cột trái sang cột phải: DOM nằm sau Biểu mẫu; summary thành `Cần học: 1; Đang học: 2; Lần chuyển thành công: 1.` Sự kiện `dragend` tiếp theo không làm DOM biến mất và không tăng bộ đếm lên 2.

Không kéo: ở trang mới, bộ chọn của DOM mặc định trỏ “Đang học”. Bấm “Chuyển DOM” tạo cùng kết quả cột và bộ đếm. Tiêu điểm được đưa lại nút của thẻ vừa di chuyển, thay vì tự nhảy sang một điều khiển không liên quan. Đổi bộ chọn về đúng cột đang ở rồi bấm Chuyển phải không tăng bộ đếm.

Một lượt chỉ đi vào đích rồi quay ra, hoặc kết thúc bằng hủy, không được thay `record.column`. Viền dự kiến và trạng thái đang kéo phải được dọn ở đường kết thúc.

## 6. Vì sao bảng không dùng dragend làm nơi xóa nguồn?

Một mô hình sao chép giữa các ứng dụng độc lập có thể phải đối chiếu hiệu ứng hoàn tất ở nguồn. Nhưng bảng này là **một chủ sở hữu model**: `moveCard()` thay cột và chuyển chính node hiện có sang danh sách khác. Nó không sao chép node rồi chờ nguồn tự xóa bản cũ.

Vì thế, `onDragEnd()` không xóa `li`, không sửa `records` và không cộng lượt. Nếu tiếp tục xóa nguồn ở đó chỉ vì thấy hiệu ứng move, ta có thể xóa chính thẻ đã được chuyển đúng. Tách cleanup khỏi commit giúp tránh lỗi “thả thành công rồi thẻ mất hẳn”.

`dragend` là điểm dọn phản hồi sau khi lượt kéo kết thúc, kể cả khi người dùng không thả thành công. Không dùng riêng sự xuất hiện của nó làm bằng chứng rằng đích đã nhận. [MDN: dragend](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/dragend_event)

Trong code, có bốn quyết định đáng chú ý:

1. **Model đi trước cách nhìn:** `record.column` là trạng thái ứng dụng, summary được tính lại từ model. Không đếm bằng số `dragenter`.
2. **Nguồn có danh tính và revision:** `currentSource()` đối chiếu node, cột và revision. Một thay đổi khác trong lúc kéo khiến phiên không còn đủ điều kiện nhận.
3. **Payload phải khớp phiên:** ID có trong Map vẫn chưa đủ; nó phải chính là ID của phiên đang kéo, không phải một bài khác.
4. **Commit dùng chung:** nút Chuyển và `drop` gọi cùng `moveCard()`. Không có hai cách hiểu khác nhau về cột hợp lệ hoặc bộ đếm.

`clearDrag()` thu hồi `active` trước khi dọn CSS. Sau một drop thành công, `active` đã rỗng; callback kết thúc đến sau chỉ dọn phản hồi và không ghi đè câu “Đã chuyển…”.

### Hai nhánh biên để quan sát riêng

**Đích hiện tại:** Bắt đầu kéo DOM rồi đưa lại cột Cần học ở một trang mới. Bảng không chấp nhận một lệnh đổi sang chính cột ấy. Dù trình duyệt vẫn có phản hồi kéo của nó, model và số lượt không đổi.

**Phiên bị thu hồi:** Một phiên đang kéo bị bảng hủy khi trang chuyển hidden hoặc pagehide. Tài liệu còn sống có thể hiện lại, nhưng `active` cũ không được tự phục hồi. Muốn đổi cột bằng kéo phải bắt đầu một lượt mới. Các listener nhỏ theo tuổi thọ bảng vẫn được giữ; chỉ nút Gỡ mới kết thúc cả instance.

Nếu gọi dispose từ chủ sở hữu một view thay cho nút, phải gọi trước khi tháo DOM. Ẩn một phần tử bằng CSS hoặc bỏ node khỏi trang không tự chứng minh toàn bộ callback của instance đã bị gỡ.

## 7. Vùng thả, phần tử con và kiểm tra dữ liệu có hai lớp

### Vì sao không chỉ dùng event.target?

Người dùng có thể thả trên đoạn hướng dẫn, tiêu đề, một thẻ con hoặc nền cột. `target` phản ánh phần tử trực tiếp; vùng nghiệp vụ là `event.currentTarget` đang sở hữu handler. `ownsZoneEvent()` còn đối chiếu vùng `data-dropzone` gần nhất để không vô tình nhận thao tác của một dropzone lồng khác nếu thiết kế được mở rộng.

Counter `depth` chỉ giảm nhấp nháy khi đi qua phần tử con. Nó được đặt lại ở mỗi lần kết thúc. Kể cả có tín hiệu vào/ra không như dự đoán, điều kiện commit vẫn do `canReceive()`, decoder và phiên nguồn quyết định, không do `depth > 0`.

Không cập nhật `role="status"` theo từng `dragover`. Bảng chỉ thông báo lúc bắt đầu, kết thúc hoặc có kết quả lệnh, để số lần đi qua một phần tử không trở thành một luồng đọc liên tục.

### Chấp nhận sơ bộ không phải chấp nhận payload

`dragover` chỉ nhìn metadata và tình trạng phiên. Đến `drop`, `getData()` mới được dùng để lấy nội dung và `decodePayload()` mới quyết định ID hợp lệ. Thả hợp lệ là cơ hội xử lý của ứng dụng, không phải sự đảm bảo chuỗi bên trong có schema đúng. [MDN: drop](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/drop_event)

Decoder không “sửa cho giống hợp lệ”: `"1"` không được đổi thành số 1, ID lạ không được thêm tự động vào Map và JSON lỗi không được coi là một ID thô. Chính sách chặt này phù hợp ca thử chỉ có ba bài đã biết.

Bài mẫu không đọc `files`, nội dung tệp, `text/html` hoặc URL; không tải bất cứ dữ liệu được kéo nào lên dịch vụ. Nó cũng không thiết lập bộ chặn drop toàn trang. Đừng thử tính “an toàn của mọi nơi trên trang” bằng cách kéo tệp thật vào một demo không có hợp đồng đó. Các ca chuỗi lạ có thể kiểm tra bằng fixture trong bộ kiểm thử.

Không dùng MIME riêng như một lớp bảo vệ. Một app khác cũng có thể đặt chuỗi type giống vậy. Biến phiên và kiểm tra schema chỉ ràng buộc hành vi của bảng mẫu; không xác nhận nguồn tin cậy hay quyền của người dùng.

## 8. Kéo thả là tùy chọn, không phải điều kiện để hoàn thành việc

Thuộc tính `draggable` của HTML là thuộc tính liệt kê, không phải Boolean rút gọn như `disabled`. Khi viết markup trực tiếp, dùng `draggable="true"` hoặc `draggable="false"`; code mẫu dùng property `handle.draggable = true`. Các phần tử như ảnh, liên kết và vùng chọn còn có hành vi kéo mặc định riêng. [MDN: draggable](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/draggable)

Việc một trình duyệt có API không đủ để hứa mọi tổ hợp cảm ứng, bút, bàn phím và công nghệ hỗ trợ đều bắt đầu cùng một thao tác kéo. Đánh giá trên thiết bị đích, giữ các điều khiển không kéo như đường chính có thể dùng được và không tự bù thiếu bằng cách bắt mọi pointer event.

Ở đây, mỗi thẻ có select được gắn nhãn và button native. Người dùng chạm/click chọn đích rồi bấm Chuyển; không cần giữ và di chuyển tiếp xúc. Bàn phím có thể đến cùng các control qua Tab và kích hoạt theo hành vi native, không cần một giao thức kéo bằng phím tự chế.

WCAG 2.2 tách yêu cầu thao tác không kéo bằng con trỏ đơn khỏi yêu cầu truy cập bàn phím. Chỉ thêm tổ hợp phím chưa tự cung cấp cách click/chạm không kéo. Select và button trong mẫu là một phương án cụ thể cho chức năng đổi cột; vẫn cần kiểm tra toàn bộ trải nghiệm thực tế. [W3C WAI: Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html)

Không xóa outline để làm tay nắm “đẹp” hơn, không giấu nút Chuyển chỉ khi phát hiện một loại thiết bị và không thông báo thành công chỉ bằng đổi màu. Hướng dẫn, nhãn cột, dòng “Hiện ở…” và status cùng mô tả kết quả bằng văn bản.

## 9. Kiểm thử theo kết quả, không theo số dragover

Các ca sau **độc lập**: tải lại trang trước mỗi ca, trừ khi ca có chuỗi thao tác được nêu rõ. Tất cả ID và tiêu đề đều là dữ liệu mẫu. Không dùng tệp thật hay tài nguyên bên ngoài để thử.

| Ca | Thao tác / fixture | Điều phải quan sát |
| --- | --- | --- |
| Khởi tạo | Mở trang mới | 2 bài trái, 1 bài phải, tổng ba record, 0 lần chuyển |
| Drop thành công | Kéo DOM sang Đang học | 1 trái, 2 phải, DOM ở cuối cột phải, đúng 1 lần chuyển |
| Không có thay đổi | Kéo DOM rồi kết thúc ở chính cột nguồn | Ba bài giữ cột, bộ đếm 0 |
| Hủy trước drop | Bắt đầu kéo rồi hủy bằng cách trình duyệt hỗ trợ | Không commit; CSS đang kéo và viền dự kiến được dọn |
| Qua phần tử con | Kéo trên tiêu đề, đoạn hướng dẫn và thẻ của cột đích | Chỉ phản hồi dự kiến đổi; chưa có commit trước drop |
| Đường không kéo | Chọn Đang học rồi bấm Chuyển DOM | Kết quả model như một drop thành công; nút vẫn nhận focus phù hợp |
| Lệnh no-op | Ở trang mới, chọn Cần học cho DOM rồi bấm Chuyển | Cột không đổi, bộ đếm vẫn 0 |
| Payload sai | Fixture gọi decoder với JSON lỗi, v sai, ID lạ hoặc field phụ | Kết quả giải mã null; không có quyền gọi commit từ chuỗi ấy |
| ID lệch phiên | Phiên thuộc DOM nhưng fixture có payload hợp lệ của Sự kiện | Drop bị từ chối, không chuyển bài khác |
| Gỡ instance | Bấm Gỡ, rồi thử các control/handler cũ trong harness | Không còn cập nhật model, không còn drag source của bảng |
| Hai lần dọn | Chủ sở hữu gọi dispose hai lần trong fixture | Không lỗi, không cộng lượt, trạng thái giữ nguyên |
| Kết thúc đến muộn | Harness gọi dragend sau drop đã thành công | Không mất thẻ, không commit lần hai, không ghi đè kết quả thành công |

Một bộ giả lập object Event/DataTransfer kiểm chứng được nhánh lệnh, schema và cleanup của JavaScript. Nó không chứng minh trình duyệt đã bắt đầu native drag, kho đang thật sự ở chế độ bảo vệ, con trỏ hiện đúng hiệu ứng hay một thiết bị cảm ứng phát cùng chuỗi sự kiện.

Ngược lại, quay video thấy thẻ đổi cột chưa chứng minh nhánh JSON lỗi được xử lý. Hai tầng kiểm thử trả lời hai câu hỏi khác nhau; báo rõ phần nào đã thử bằng trình duyệt thật.

Khi viết harness, cho `getData()` của fixture dragover trả chuỗi rỗng đúng như chế độ bảo vệ để phát hiện code đọc sai thời điểm. Với drop, kiểm tra rằng nó chỉ được đọc ngay trong callback. Đừng tạo fixture “mọi event đều đọc được” rồi coi đó là mô hình trình duyệt.

## Lỗi thường gặp và cách sửa

Bảng chuyển dấu hiệu quan sát thành phép đối chiếu có hướng sửa. Mỗi hàng là một lỗi khác nhau; không chữa bằng cách mở rộng vùng nhận ra toàn document.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Thẻ đổi hai lần hoặc biến mất sau drop | Cả drop lẫn dragend cùng sửa/xóa model, hoặc mount trùng root; nguồn có thể xóa chính node đã được chuyển | Giữ một lần mount cho mỗi root; chỉ moveCard commit, onDragEnd chỉ dọn phiên và phản hồi |
| Có listener drop nhưng không nhận thả | Thiếu hủy dragover đúng vùng, type không khớp hoặc phiên đã không hợp lệ | Đối chiếu canReceive tại dragover và drop, hủy đồng bộ khi hợp lệ; giữ decoder |
| Thấy getData rỗng trong dragover rồi thêm timer đọc lại | Đọc payload ở chế độ bảo vệ; callback trễ không được cấp quyền nhờ đã giữ Event | Chỉ xem types ở dragover; đọc và giải mã ngay trong drop, chụp command trước await |
| Thả DOM nhưng chuyển một bài khác | Lấy lựa chọn hiện tại hoặc ID đã giải mã mà không đối chiếu nguồn/revision | Giữ phiên nguồn, gọi currentSource và yêu cầu id bằng session.id trước commit |
| Viền chớp hoặc bộ đếm tăng khi qua nhãn con | Coi dragleave của con là kết thúc nghiệp vụ, hoặc dùng số dragenter làm số lượt | Depth chỉ điều khiển CSS; reset khi kết thúc; bộ đếm chỉ tăng trong moveCard |
| Quay lại trang thì nút còn nhưng toàn bộ hành vi mất | Gọi dispose khi chỉ cần hủy phiên; khôi phục tài liệu không tự mount lại | Pagehide/hidden chỉ cancelSession; chỉ abort cả instance ở điểm tháo thật sự |
| Bấm Chuyển rồi mất vị trí bàn phím | Chuyển node thay đổi ngữ cảnh focus; chỉ nhìn kết quả bằng chuột | Sau lệnh không kéo thành công, focus control của chính thẻ; thử lại Tab và đường hỗ trợ |
| Kéo dùng được nhưng chạm/click không kéo không làm cùng việc | Chỉ triển khai native drag hoặc chỉ thêm phím tắt; thiếu phương án con trỏ đơn | Luôn giữ select/button native gọi cùng moveCard; kiểm tra riêng keyboard và click/chạm |

## Bài thực hành

### Bài 1. Chứng minh hiệu ứng không tự chuyển model

Dùng một trang mới. Giữ nguyên effectAllowed và dropEffect, nhưng trong **bản thử riêng** thay lời gọi moveCard ở onDrop bằng một nhánh chỉ ghi thông báo và clearDrag, không sửa model.

Yêu cầu: ghi lại cột và bộ đếm sau một drop; giải thích vì sao phản hồi kéo có thể xuất hiện dù model không đổi. Sau đó trả lại bản gốc. Không dùng bản đã sửa để thực hiện các bài sau.

### Bài 2. Kiểm tra decoder mà không cần một lượt native

Dùng fixture Map gồm đúng `dom`, `events`, `forms`. Đối chiếu riêng các chuỗi: payload v1/id dom, v là chuỗi, ID không có, v1/id dom kèm một field khác, mảng và JSON không hoàn chỉnh.

Yêu cầu: bảng kết quả giải mã theo hợp đồng, không làm biến đổi Map. Thêm ca payload có đúng ID khác với phiên nguồn; chỉ ra bước nào phải từ chối nó dù decoder có thể giải mã được.

### Bài 3. Thêm một cột mà không mở rộng quyền của payload

Dùng bản mới với một cột “Đã ôn” do chính bạn khai báo trong zones. Không thay schema để cho payload tự quyết định target.

Yêu cầu: cả select/button và drop phải chuyển được giữa ba cột; renderSummary phải được sửa tương ứng, không phát sinh NaN; tổng record vẫn là ba. Ghi tối thiểu một ca no-op và một ca drop thành công. Đây là thay đổi bài tập, không phải tính năng đã có trong code gốc.

### Bài 4. Hai bảng độc lập và hủy một bảng

Tách code thành hàm mount nhận root, trả về dispose. Các selector trong mỗi root không được đi tìm control của root kia; controller, active và records thuộc từng lần mount.

Yêu cầu: đổi một bài trong bảng A không sửa bảng B; kết thúc A không làm B ngừng hoạt động; payload từ một lượt không có active hợp lệ tại B phải bị từ chối. Không nới kiểm tra chỉ vì hai bảng cùng có ID dom.

### Bài 5. Mô tả một lần chuyển có xác nhận từ máy chủ

Không cần gọi mạng thật. Trên giấy hoặc bằng fixture Promise, mô tả đầu vào `{id, from, to, revision}`, trạng thái đang chờ, kết quả thành công và thất bại.

Yêu cầu: có một chủ sở hữu commit, không dùng dragend để tự xóa nguồn; nhận biết kết quả đến sau dispose; phân biệt “đã đổi cục bộ” với “máy chủ đã xác nhận”. Payload phải được chụp tại drop, không đọc DataTransfer sau khi await.

Các bài này tập trung vào ranh giới trách nhiệm. Mục tiêu không phải thêm nhiều event hơn, mà là có ít đường sửa model hơn và mỗi đường đều kiểm chứng được.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1. Hiệu ứng không phải commit

Trong bản thử, thay nguyên đoạn từ khai báo `const moved = moveCard(id, key);` đến hết nhánh `if (!moved)` của onDrop bằng nhánh chỉ `clearDrag();` và `say("Đã nhận phép thử, không chuyển model.");`. Không để phần sau tiếp tục tham chiếu biến moved đã bị bỏ. Giữ nguyên các bước kiểm tra trước đó và không thêm lệnh sửa model ở dragend.

Sau thao tác nhận DOM tại cột phải, DOM vẫn ở Cần học, summary vẫn 2/1/0. Đường dragover có thể đã đề nghị biểu tượng move, nhưng nhánh drop này không gọi chủ sở hữu commit; trong bản gốc, dropEffect được đặt none trước bước giải mã và chỉ thành move nếu moveCard thành công. Không đòi mọi biểu tượng hệ điều hành giống nhau. Trả lại toàn bộ onDrop gốc trước bài khác.

### Bài 2. Giải mã và đối chiếu phiên là hai cổng

Với records chỉ có ba ID đã cho, bảng kết quả là:

| Chuỗi trong fixture độc lập | Kết quả decodePayload |
| --- | --- |
| `{"v":1,"id":"dom"}` | `"dom"` |
| `{"v":"1","id":"dom"}` | null vì sai kiểu phiên bản |
| `{"v":1,"id":"missing"}` | null vì ID không thuộc records |
| `{"v":1,"id":"dom","extra":true}` | null vì có field phụ |
| `[]` | null vì không nhận mảng |
| `{"v":1` | null vì JSON không hoàn chỉnh |

Map không được thêm/xóa record bởi decoder. Chuỗi `{"v":1,"id":"events"}` có thể giải mã thành events nhưng vẫn bị onDrop từ chối khi session.id là dom. Dữ liệu đúng dạng không đủ chứng minh đúng lượt: điều kiện phiên/revision và `id !== session.id` phải được kiểm tra trước moveCard. Khi thêm fixture về chuỗi quá dài, dùng dữ liệu giả và xác nhận null thay vì thử chuyển file thật.

### Bài 3. Ba cột cần sửa cả chỗ giả định có hai cột

Thêm zone có key, label, list và depth cho “Đã ôn”; khai báo vùng HTML tương ứng trong cùng bảng. Vòng tạo option và đăng ký handler đã duyệt zones, nên nhận thêm cột mà không thêm target vào payload. Nhưng bản gốc còn **hai giả định phải thay**:

1. renderRecord không được dùng nhánh nhị phân todo/learning để chọn sẵn đích. Chọn một key trong zones khác record.column, hoặc giữ lựa chọn hợp lệ cũ theo chính sách được nêu rõ.
2. renderSummary phải khởi tạo bộ đếm cho mọi key trong zones và dựng nhãn từ zones, thay vì chỉ có todo/learning. Mỗi record chỉ đóng góp một lần ở key tồn tại.

Ca riêng A: trang mới, chọn lại todo cho DOM rồi bấm Chuyển: số lượt 0, tổng ba bài. Ca riêng B: trang mới, kéo DOM sang Đã ôn: số bài lần lượt todo=1, learning=1, reviewed=1, số lượt 1; DOM ở cuối list mới. Thao tác nút trên bản tải mới với cùng đích phải cho cùng kết quả. Decoder vẫn chỉ nhận v/id: cột của drop lấy từ key handler, cột của nút lấy từ lựa chọn có trong zones và được moveCard kiểm tra.

### Bài 4. Độc lập theo instance, không chỉ theo chuỗi ID

Mỗi lần mount(root) tạo mới controller, zones, records, byHandle, active, disposed và moves. Mọi truy vấn nội bộ bắt đầu từ root; HTML dùng ID khác nhau giữa hai bảng hoặc chuyển các mốc nội bộ sang data-attribute để không tạo ID trùng toàn tài liệu. Kiểm tra board gần nhất phải đối chiếu đúng root của instance.

Trên bản mới, bấm Chuyển DOM tại A: chỉ A thành 1/2/1, B vẫn 2/1/0. Dispose A rồi bấm Chuyển DOM tại B: B vẫn chuyển bình thường; abort controller A không được gỡ listener B. Một fixture drop vào B không có active nguồn của B bị canReceive loại trước đọc/commit, dù raw id là dom và B cũng có record đó. Cùng ID nghiệp vụ không nối hai phiên thành một phiên chung.

Dispose gọi lặp không lỗi; chủ sở hữu gỡ view phải gọi dispose và không tiếp tục dùng callback cũ. Đừng cố cho hai bảng nhận chéo bằng cách bỏ điều kiện active để làm ca thử “qua”.

### Bài 5. Xác nhận chậm phải có một hợp đồng khác với native drag

Một phương án rõ là **chờ xác nhận rồi mới commit**. Fixture đã chụp command `{id:"dom", from:"todo", to:"learning", revision:0}` đồng bộ trong drop; thêm token lượt chờ thuộc instance. Không giữ DataTransfer cho tầng Promise. Lượt native kết thúc vẫn chỉ dọn phản hồi kéo; trạng thái pending nằm riêng, không bị diễn giải như một drag session còn sống.

| Nhánh của fixture độc lập | Quyền và đầu ra mong đợi |
| --- | --- |
| Bắt đầu | Đánh dấu pending cho record; giữ cột todo và số lượt 0; báo đang chờ |
| Kết quả hợp lệ đến, instance còn sống, token và revision vẫn khớp | Một chủ sở hữu áp dụng learning, tăng revision/lượt một lần, xóa pending và báo đã xác nhận |
| Kết quả thất bại | Giữ todo/lượt 0, xóa pending, báo lỗi có thể thử lại; không xóa nguồn |
| Kết quả tới sau dispose, token đã thay hoặc record đã đổi | Không cập nhật model/UI từ lượt cũ; không ghi đè trạng thái của lượt mới |
| Dragend đến trước hoặc sau kết quả | Không commit, không xóa thẻ, không tự coi một bên là máy chủ xác nhận |

Trong thiết kế có xác nhận, tầng commit cần kiểm tra lại command và token; không chỉ gọi moveCard gốc với hai chuỗi rồi tin revision đã được xử lý. Nếu chọn cập nhật lạc quan, phải bổ sung chính sách rollback/xung đột riêng và nhãn “tạm thời”; đó là phương án khác, không trộn vào bảng chờ xác nhận này. Không cần gọi mạng thật để chứng minh các nhánh Promise trong bài.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao DataTransfer không nên là nơi giữ model hoặc object DOM, dù chỉ kéo trong một trang?
2. Ở dragover, việc không đọc được JSON có đồng nghĩa type không tồn tại không? Cần xem gì ở thời điểm ấy?
3. Hai thuộc tính effectAllowed và dropEffect trả lời hai câu hỏi nào? Thuộc tính nào tự chuyển record sang cột mới?
4. Vì sao một payload đúng schema vẫn có thể bị từ chối? Một MIME type riêng có xác minh quyền không?
5. Trong bảng một chủ sở hữu này, vì sao onDragEnd không được xóa nguồn? Hủy phiên tạm thời khác dispose như thế nào?
6. Vì sao một phím tắt thay cho kéo chưa tự đáp ứng cách thao tác không kéo bằng con trỏ đơn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kho có thời điểm đọc/ghi theo lượt sự kiện và chỉ mang dữ liệu trao đổi; nó không quản lý trạng thái lâu dài, danh tính node hay kết quả nghiệp vụ. ID nhỏ giúp tra model do instance sở hữu và kiểm tra lệnh tại một nơi.
2. Không. Ở chế độ bảo vệ, có thể liệt kê type nhưng getData trả rỗng; dùng metadata để nhận sơ bộ, còn đọc và giải mã nội dung ngay tại drop. Không dùng timer để mở rộng cửa sổ truy cập.
3. effectAllowed nêu chính sách của nguồn, được thiết lập ở dragstart; dropEffect đề nghị/phản ánh loại thao tác tại đích theo ngữ cảnh. Không thuộc tính nào tự sửa records của bảng: moveCard mới làm việc đó.
4. ID có thể không khớp phiên, revision/cột nguồn đã đổi hoặc nguồn không còn thuộc instance. Nhãn MIME có thể được nơi khác đặt nên không xác minh quyền; schema chỉ là một cổng của hợp đồng ứng dụng.
5. Drop đã chuyển chính node hiện có và sửa model; xóa ở dragend có thể xóa mất kết quả đúng hoặc commit hai lần. CancelSession chỉ thu hồi active/phản hồi; dispose còn abort nhóm listener và khóa control của cả instance.
6. Một người chạm màn hình có thể không dùng bàn phím. Phải có đường click/chạm không giữ-di chuyển, như select và nút Chuyển; đồng thời vẫn kiểm tra keyboard, focus và công nghệ hỗ trợ theo yêu cầu riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Phạm vi chỉ là các ID mẫu trong một bảng; nội dung không hứa hỗ trợ file hoặc cửa sổ khác.
- [ ] Nguồn ghi type và chuỗi đồng bộ trong dragstart, không ghi sau await.
- [ ] Dragover chỉ xem metadata, không đọc payload, không tăng bộ đếm nghiệp vụ.
- [ ] Vùng đích kiểm tra đúng currentTarget, board gần nhất, cột khác và khả năng hủy trước khi nhận.
- [ ] Drop chụp/giải mã chuỗi ngay trong callback; không truyền DataTransfer sang công việc chậm.
- [ ] Decoder từ chối phiên bản sai kiểu, ID lạ, field phụ, chuỗi rỗng/quá dài và JSON lỗi trong fixture.
- [ ] Payload đúng dạng nhưng lệch ID phiên hoặc revision cũ không chuyển bất kỳ record nào.
- [ ] Một drop thành công chỉ đổi cột và tăng lượt một lần; dragend tới sau không xóa thẻ hoặc ghi đè kết quả.
- [ ] Hủy, cùng cột, pagehide và hidden không commit; dispose gọi lặp an toàn và gỡ đúng nhóm listener.
- [ ] Select/button luôn tồn tại, cho cùng kết quả chuyển bằng click/chạm không kéo và giữ focus phù hợp.
- [ ] Không dùng payload làm HTML/selector tùy ý, không đọc file, không gửi dữ liệu hoặc chặn drop toàn trang.
- [ ] Báo riêng kết quả harness với native drag/thiết bị thật; không lấy mock làm bằng chứng về kho trình duyệt hay trợ năng.

## 10. Điều cần giữ lại

Kéo thả đáng tin cậy bắt đầu từ một hợp đồng nhỏ: nguồn ghi ID, đích nhận sơ bộ theo metadata, drop giải mã rồi gọi một lệnh đã có. Kho DataTransfer không phải model, viền dự kiến không phải commit và dragend không phải tín hiệu thành công nghiệp vụ.

Khi đường select/button tạo được cùng kết quả, cleanup kết thúc đúng phiên và một chuỗi không hợp lệ không thể tự sinh thẻ mới, ứng dụng đã có nền tảng tốt hơn nhiều so với một demo chỉ di chuyển node bằng mắt.

## Tài liệu tham khảo

- [WHATWG HTML: Drag and drop](https://html.spec.whatwg.org/multipage/dnd.html#dnd): mô hình nguồn, đích và kho dữ liệu.
- [MDN: Drag operations](https://developer.mozilla.org/en-US/docs/Web/API/HTML_Drag_and_Drop_API/Drag_operations): luồng thao tác và khác biệt triển khai cần đối chiếu.
- [MDN: Working with the drag data store](https://developer.mozilla.org/en-US/docs/Web/API/HTML_Drag_and_Drop_API/Drag_data_store): cấu trúc dữ liệu và cửa sổ truy cập.
- [MDN: DataTransfer](https://developer.mozilla.org/en-US/docs/Web/API/DataTransfer): tra các phần của giao diện.
- [MDN: setData()](https://developer.mozilla.org/en-US/docs/Web/API/DataTransfer/setData) và [getData()](https://developer.mozilla.org/en-US/docs/Web/API/DataTransfer/getData): ghi chuỗi theo type và đọc đúng thời điểm.
- [MDN: effectAllowed](https://developer.mozilla.org/en-US/docs/Web/API/DataTransfer/effectAllowed) và [dropEffect](https://developer.mozilla.org/en-US/docs/Web/API/DataTransfer/dropEffect): chính sách nguồn và phản hồi thao tác.
- [MDN: dragstart](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/dragstart_event), [dragover](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/dragover_event) và [drop](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/drop_event): ba điểm xử lý chính.
- [MDN: dragleave](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/dragleave_event) và [dragend](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/dragend_event): phân biệt rời một đích với kết thúc thao tác.
- [MDN: draggable](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/draggable): giá trị thuộc tính và kéo mặc định.
- [W3C WAI: Understanding Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html): đường thao tác không kéo bằng con trỏ đơn, tách khỏi hỗ trợ bàn phím.
