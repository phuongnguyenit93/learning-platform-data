# Giữ dữ liệu nhập và khôi phục biểu mẫu sau lỗi

> **Trọng tâm bài học:** Giữ bản người dùng đang sửa khi một lượt gửi thất bại và chỉ phục hồi snapshot cũ sau một lệnh thay nội dung rõ ràng. **Nguyên tắc cốt lõi:** Kết quả thuộc về snapshot và lượt đã tạo nó; không kết quả muộn nào được tự nạp đè bản hiện tại, chiếm focus hoặc xóa dấu vết chỉnh sửa mới hơn.

## Mục tiêu học tập

- Phân biệt bản hiện tại, snapshot gửi, mốc được nhận và snapshot phục hồi bằng đầu ra cụ thể.
- Thiết kế nhánh lỗi không reset hoặc dựng lại control đang được biên tập.
- Ràng buộc lỗi theo trường với snapshot và revision trước khi gắn custom validity.
- Kiểm chứng quyền cập nhật của lượt bất đồng bộ khi hủy, gửi mới hoặc tháo view.
- Thực hiện khôi phục có xác nhận, giữ đúng mã lựa chọn và phạm vi selection.
- Xây dựng ca thử độc lập cho A được nhận trong khi B đang sửa, kết quả cũ và giới hạn lưu trong bộ nhớ.

Một lượt gửi thất bại không nên biến thành một lượt nhập lại từ đầu. Nhưng “giữ dữ liệu” cũng không có nghĩa chép mọi giá trị cũ ngược vào form mỗi khi có phản hồi. Trong lúc chờ, người dùng có thể đã sửa câu, đổi lựa chọn hoặc chuyển sang việc khác. Khôi phục sai phiên cũng làm mất công sức, chỉ theo một cách khó nhận ra hơn.

Bài này xây dựng một biểu mẫu kế hoạch đọc JavaScript chạy hoàn toàn trong trình duyệt. Nơi nhận chỉ là một hàm mô phỏng. Ta dùng lỗi giả lập để kiểm chứng ba điều: nội dung hiện tại không bị xóa, bản đã gửi vẫn có danh tính riêng, và người dùng kiểm soát việc thay thế nội dung bằng một bản cũ. Không có yêu cầu mạng, lưu trữ bền vững hoặc dữ liệu tài khoản.

## 1. Chọn thứ cần giữ trước khi chọn API khôi phục

Trong một form đang sống có ít nhất bốn lớp trạng thái khác nhau:

| Lớp | Ví dụ trong bài | Ai được thay đổi? |
| --- | --- | --- |
| Bản đang sửa | Giá trị của tên kế hoạch, ghi chú, nhịp đọc và ô chọn | Người dùng; lệnh thay nội dung có chủ đích của view |
| Snapshot của lượt gửi | Các chuỗi và Boolean đã chụp lúc bấm gửi | Không thay đổi sau khi tạo lượt |
| Mốc đã được nhận | Snapshot của lượt thành công gần nhất | Chỉ nhánh thành công còn sở hữu lượt |
| Trạng thái phục hồi | Snapshot thất bại gần nhất, lỗi theo trường, quyền cho phép thay nội dung | Bộ điều khiển của instance và hành động rõ ràng của người dùng |

Một object Event, collection DOM sống hoặc đối tượng control không phải snapshot của dữ liệu. Giữ `textarea` rồi đọc `textarea.value` sau một giây là đọc bản hiện tại, không phải bản lúc gửi. Ví dụ dưới chép đúng bốn giá trị nguyên thủy vào object mới. Việc `Object.freeze()` phù hợp ở đây vì object phẳng; nó không biến một cấu trúc lồng bất kỳ thành bản sao sâu.

Ta không xây bộ thu toàn trang. Chỉ các control của phòng thử được đọc, và chỉ nên nhập câu mẫu không nhạy cảm. Ngay cả dữ liệu chỉ nằm trong bộ nhớ vẫn cần giới hạn phạm vi và thời gian giữ.

### Giữ nguyên là lựa chọn đầu tiên

Nếu view chưa bị tháo, cách bảo toàn tốt nhất thường là **không ghi đè control**. Không gọi reset trong `catch`, không dựng lại toàn bộ cây form chỉ để đổi dòng lỗi, không nạp lại dữ liệu ban đầu vào mỗi lần render.

Khi lỗi đến, việc cần làm có thể chỉ là:

- Giữ nguyên các node và giá trị đang có.
- Nhả trạng thái đang gửi của đúng lượt.
- Báo loại lỗi cùng hành động tiếp theo.
- Giữ snapshot bị lỗi để người dùng đối chiếu hoặc chủ động khôi phục.

Các quyết định này thuộc thiết kế ứng dụng, không có một phương thức DOM duy nhất làm thay cả bốn việc.

## 2. Reset, khôi phục và mở mẫu mới không cùng nghĩa

`form.reset()` đưa control về mốc mặc định mà nền tảng đang giữ. Nó không biết “bản cuối người dùng muốn giữ”, không biết snapshot nào bị nơi nhận từ chối, và không tự dọn toàn bộ state JavaScript. Vì vậy reset không phải thao tác hoàn tác lỗi gửi. [MDN: HTMLFormElement.reset()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset)

Trong bài này, ba lệnh được phân biệt rõ:

| Lệnh | Nguồn dữ liệu | Có ghi lại control? | Có coi là đã nhận thành công? |
| --- | --- | --- | --- |
| Thử gửi lại | Bản hiện tại | Không | Chỉ sau kết quả thành công |
| Khôi phục bản gửi lỗi | Snapshot thất bại gần nhất | Có, sau xác nhận thay nội dung | Không |
| Mở mẫu trắng mới | Object trắng do bài quy định | Có, sau xác nhận thay nội dung | Không; bắt đầu một mốc đầu phiên mới |

Khôi phục bản cũ có thể ghi đè phần người dùng vừa sửa. Nút mang tên rõ ràng, kèm ô xác nhận dùng một lần, làm trade-off đó nhìn thấy được. Một hộp thoại xác nhận cũng có thể phù hợp trong sản phẩm khác, nhưng không nên ngầm thay giá trị chỉ vì một Promise reject.

`value` của textarea là đường đọc/ghi nội dung hiện tại. Khi một lệnh ứng dụng gán property, chính lệnh đó phải cập nhật state liên quan; không trông chờ một `input` của người dùng tự xuất hiện. [MDN: textarea.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/value), [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event)

Với select, khôi phục theo mã option đã quy định, không theo nhãn dịch hoặc vị trí thứ ba. Nếu mã cũ không còn hợp lệ trong một danh sách động, ứng dụng cần báo xung đột hoặc yêu cầu chọn lại. Không tự đổi sang một lựa chọn khác mà vẫn thông báo “đã khôi phục nguyên vẹn”.

## 3. Lỗi thuộc một dữ kiện và một thời điểm

### Lỗi liên lạc khác lỗi theo trường

Nơi nhận mô phỏng có ba chế độ độc lập:

- **Không liên lạc được:** Promise reject. Chưa có xác nhận thành công. Không đánh dấu mọi trường là sai.
- **Từ chối tên:** Trả kết quả nghiệp vụ có lỗi của tên kế hoạch. Đây là lỗi giả lập của đúng snapshot.
- **Thành công:** Trả xác nhận cục bộ. Không xóa bản đang sửa, kể cả khi bản đó giống snapshot.

Lỗi theo trường chỉ được gắn vào control khi toàn bộ snapshot hiện tại vẫn khớp lượt bị từ chối, revision cũng chưa đổi và không có phiên composition đang biết. Điều kiện này cố ý thận trọng. Nếu đã sửa rồi hoàn tác về cùng chuỗi, revision vẫn khác: bài không tự khẳng định phản hồi cũ lại có hiệu lực.

Thông báo lỗi tên được gắn với giá trị đã bị từ chối. Khi người dùng sửa chính tên đó, mã xóa custom validity và nhãn lỗi của nó. Sửa ghi chú không tự tuyên bố tên đã hợp lệ. `setCustomValidity("")` là thao tác bỏ custom error; chỉ đổi chữ trong một thẻ `<p>` không xóa cờ lỗi của control. [MDN: setCustomValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity)

### Phản hồi cũ không được thắng bản mới

Giả sử A được gửi, sau đó người dùng nhập B. Khi A được chấp nhận:

- Mốc đã nhận có thể trở thành A, vì đó là dữ liệu nơi nhận thực sự xử lý.
- Control vẫn là B.
- B vẫn khác mốc đã nhận; giao diện không nói mọi nội dung đang thấy đã được nhận.

Khi A bị từ chối, giao diện có thể nói kết quả thuộc lượt A và giữ nó trong vùng phục hồi, nhưng không gắn lỗi tên của A lên tên đã sửa thành B. Đây là khác biệt giữa **báo kết quả một lượt** và **phán xét bản hiện tại**.

Abort là yêu cầu cộng tác với tác vụ. Ngoài signal, ví dụ vẫn kiểm tra object lượt đang sở hữu quyền cập nhật. Một hàm tích hợp không nhận signal hoặc không tôn trọng hủy không được phép dùng kết quả trả muộn để sửa view đã đóng. [DOM Standard: aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities)

### Sơ đồ quyền sở hữu bản nháp và kết quả

Sơ đồ diễn tả chính sách của bài, không phải toàn bộ thuật toán gửi form của nền tảng. Nhánh trả sớm trước khi tạo lượt không được thay mốc đã nhận; nhánh phục hồi không quay lại nút gửi.

```mermaid
flowchart TD
    A["Người dùng yêu cầu gửi"] --> B{"Dữ kiện hợp lệ, không bận và không composition?"}
    B -->|Không| X["Giữ control và báo điều cần sửa"]
    B -->|Có| C["Chụp dữ liệu, revision và selection của lượt mới"]
    C --> D["Giữ active rồi chờ nơi nhận mô phỏng"]
    E["Người dùng sửa tiếp"] --> F["Tăng revision, giữ bản hiện tại trong control"]
    D --> G{"Kết quả còn thuộc active và view còn sống?"}
    G -->|Không| H["Bỏ kết quả cũ, không nhả khóa lượt mới"]
    G -->|Có| I{"Được nhận thành công?"}
    I -->|Có| J["Mốc nhận thành snapshot gửi, control vẫn giữ bản hiện tại"]
    I -->|Không| K["Giữ snapshot lỗi, chỉ gắn lỗi nếu revision còn khớp"]
    J --> L["Finally của đúng lượt nhả active"]
    K --> L
    M["Lệnh khôi phục có quyền thay và không bận"] --> N["Ghi snapshot lỗi, bỏ quyền thay và phục hồi selection"]
    N --> O["Sửa tiếp, chưa tạo lượt gửi hoặc xác nhận mới"]
    P["Hủy hoặc tháo view"] --> Q["Bỏ active trước rồi abort công việc"]
    Q --> H
```

## 4. Ví dụ hoàn chỉnh: giữ bản hiện tại, phục hồi bản lỗi theo yêu cầu

### Phạm vi và dữ kiện

Tạo file `recover-form.html`, chép toàn bộ mã dưới đây và mở trong trình duyệt hiện đại hỗ trợ module script và AbortController. Không cần dịch vụ ngoài. Có thể phục vụ file bằng máy chủ phát triển đang dùng. Form dùng `method="dialog"` và không nằm trong dialog: mẫu không có đường gửi HTTP native; handler còn hủy submit đồng bộ. Đây là phòng thử vòng đời, không phải cấu hình endpoint sản xuất.

Dữ liệu ban đầu:

- Tên: `Ôn DOM`.
- Ghi chú: `Đọc lại ví dụ.`.
- Nhịp đọc: `steady`.
- Thêm bài tập: chưa chọn.
- Kết quả lượt tiếp theo: không liên lạc được.

Thời gian `900` ms chỉ tạo khoảng chờ dễ thử trong demo, không phải thời hạn giao mạng hay cam kết timer của trình duyệt.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Giữ bản nháp sau lỗi</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; margin: 2rem auto;
      max-width: 52rem; padding: 0 1rem; color: #192538; }
    label, .field { display: block; margin: .8rem 0; }
    input[type="text"], textarea, select { font: inherit; max-width: 100%; }
    input[type="text"], textarea { box-sizing: border-box; width: 100%; }
    textarea { min-height: 7rem; }
    button { font: inherit; margin: .3rem .3rem .3rem 0; }
    :focus-visible { outline: 3px solid #185db9; outline-offset: 3px; }
    [aria-invalid="true"] { border: 2px solid #a02020; }
    .error { color: #8b1919; }
    #error-box { border: 2px solid #a02020; padding: .8rem; }
    pre { background: #edf2f7; padding: .8rem; white-space: pre-wrap;
      overflow-wrap: anywhere; }
  </style>
</head>
<body>
<main id="lab">
  <h1>Giữ bản nháp sau lỗi</h1>
  <p>Chỉ nhập câu mẫu. Mọi bản chụp ở bộ nhớ của tài liệu này,
    không có mạng hoặc lưu bền vững. Tải lại có thể mất bản nháp.</p>
  <p id="status" role="status">Sẵn sàng thử với dữ liệu mẫu.</p>
  <section id="error-box" aria-labelledby="error-heading" hidden>
    <h2 id="error-heading">Cần sửa dữ kiện</h2>
    <ul id="error-list"></ul>
  </section>

  <form id="plan" method="dialog">
    <fieldset id="fields">
      <legend>Kế hoạch đọc mẫu</legend>
      <div class="field">
        <label for="title">Tên kế hoạch, bắt buộc</label>
        <input id="title" name="title" type="text" value="Ôn DOM"
          required aria-describedby="title-help title-error">
        <small id="title-help">Không quá 80 code point; không dùng dữ liệu cá nhân.</small>
        <p id="title-error" class="error" hidden></p>
      </div>
      <div class="field">
        <label for="notes">Ghi chú mẫu</label>
        <textarea id="notes" name="notes"
          aria-describedby="notes-help notes-error">Đọc lại ví dụ.</textarea>
        <small id="notes-help">Không quá 300 code point. Không sửa giá trị khi đang ghép chữ.</small>
        <p id="notes-error" class="error" hidden></p>
      </div>
      <label for="pace">Nhịp đọc</label>
      <select id="pace" name="pace">
        <option value="steady">Đều đặn</option>
        <option value="quick">Ôn nhanh</option>
      </select>
      <label><input id="extra" name="extra" type="checkbox"> Thêm bài tập</label>
      <button id="send" type="submit">Gửi tới nơi nhận giả lập</button>
    </fieldset>
  </form>

  <label for="mode">Kết quả của lượt được tạo kế tiếp</label>
  <select id="mode">
    <option value="unavailable">Không liên lạc được</option>
    <option value="field">Từ chối tên</option>
    <option value="success">Thành công</option>
  </select>
  <button id="cancel" type="button" disabled>Hủy chờ, giữ nội dung</button>

  <h2>Thay nội dung có chủ đích</h2>
  <p>Khôi phục lấy bản gửi lỗi gần nhất, không phải bản sửa mới nhất.
    Cả hai lệnh dưới đây có thể thay phần bạn vừa sửa.</p>
  <label><input id="allow-replace" type="checkbox">
    Tôi cho phép lệnh tiếp theo thay nội dung hiện tại.</label>
  <button id="restore" type="button" disabled>Khôi phục bản gửi lỗi, sửa tiếp ghi chú</button>
  <button id="new" type="button" disabled>Mở mẫu trắng mới</button>
  <button id="dispose" type="button">Gỡ hành vi của phòng thử</button>

  <h2>Trạng thái cục bộ</h2>
  <pre id="state"></pre>
</main>
<script type="module">
  function waitForDemo(ms, signal) {
    return new Promise((resolve, reject) => {
      if (signal.aborted) {
        reject(signal.reason);
        return;
      }
      const onAbort = () => {
        clearTimeout(timer);
        signal.removeEventListener("abort", onAbort);
        reject(signal.reason);
      };
      const timer = setTimeout(() => {
        signal.removeEventListener("abort", onAbort);
        resolve();
      }, ms);
      signal.addEventListener("abort", onAbort, { once: true });
    });
  }

  async function receiveDemo(snapshot, mode, signal) {
    await waitForDemo(900, signal);
    if (mode === "unavailable") throw new Error("DEMO_UNAVAILABLE");
    if (mode === "field") {
      return {
        ok: false,
        errors: {
          title: "Tên bị từ chối trong ca giả lập. Sửa tên rồi chọn kết quả Thành công."
        }
      };
    }
    return { ok: true, receipt: "XAC-NHAN-CUC-BO" };
  }

  function mountRecovery(root, receive) {
    const get = (id) => {
      const node = root.querySelector(`#${id}`);
      if (!node) throw new Error(`Thiếu node của demo: ${id}`);
      return node;
    };
    const form = get("plan");
    const fields = get("fields");
    const title = get("title");
    const notes = get("notes");
    const pace = get("pace");
    const extra = get("extra");
    const send = get("send");
    const mode = get("mode");
    const cancel = get("cancel");
    const allowReplace = get("allow-replace");
    const restore = get("restore");
    const newButton = get("new");
    const disposeButton = get("dispose");
    const status = get("status");
    const state = get("state");
    const errorBox = get("error-box");
    const errorList = get("error-list");
    const errorControls = new Map([
      ["title", { control: title, output: get("title-error"), label: "Tên kế hoạch" }],
      ["notes", { control: notes, output: get("notes-error"), label: "Ghi chú" }]
    ]);
    const dataControls = new Set([title, notes, pace, extra]);
    const textControls = new Set([title, notes]);
    const composing = new Set();
    const host = new AbortController();
    const errors = new Map();
    const listen = (target, type, callback) =>
      target.addEventListener(type, callback, { signal: host.signal });

    let disposed = false;
    let revision = 0;
    let attempts = 0;
    let acceptedCount = 0;
    let baselineKind = "Mốc đầu phiên, chưa có xác nhận";
    let active = null;
    let lastFailed = null;

    function readFields() {
      return Object.freeze({
        title: title.value,
        notes: notes.value,
        pace: pace.value,
        extra: extra.checked
      });
    }
    function same(a, b) {
      return a.title === b.title && a.notes === b.notes &&
        a.pace === b.pace && a.extra === b.extra;
    }
    let lastSeen = readFields();
    let baseline = lastSeen;

    function say(message) { status.textContent = message; }
    function observeCurrent() {
      const next = readFields();
      if (!same(next, lastSeen)) {
        revision += 1;
        lastSeen = next;
        allowReplace.checked = false;
      }
      return next;
    }
    function render() {
      if (disposed) return;
      const busy = active !== null;
      const inComposition = composing.size > 0;
      send.disabled = busy || inComposition;
      cancel.disabled = !busy;
      allowReplace.disabled = busy || inComposition;
      restore.disabled = busy || inComposition || !lastFailed || !allowReplace.checked;
      newButton.disabled = busy || inComposition || !allowReplace.checked;
      form.setAttribute("aria-busy", String(busy));
      state.textContent = JSON.stringify({
        revision,
        attempts,
        acceptedCount,
        pendingAttempt: active?.id ?? null,
        composing: inComposition,
        differentFromBaseline: !same(readFields(), baseline),
        baselineKind,
        failedAttemptAvailable: lastFailed?.id ?? null,
        current: readFields(),
        baseline
      }, null, 2);
    }
    function renderErrors() {
      errorList.replaceChildren();
      for (const [key, entry] of errorControls) {
        const error = errors.get(key);
        entry.control.setCustomValidity(error?.message ?? "");
        entry.control.setAttribute("aria-invalid", String(Boolean(error)));
        entry.output.hidden = !error;
        entry.output.textContent = error?.message ?? "";
        if (error) {
          const li = document.createElement("li");
          const link = document.createElement("a");
          link.href = `#${entry.control.id}`;
          link.dataset.errorField = key;
          link.textContent = `${entry.label}: ${error.message}`;
          li.append(link);
          errorList.append(li);
        }
      }
      errorBox.hidden = errors.size === 0;
    }
    function clearErrors() {
      errors.clear();
      renderErrors();
    }
    function setErrors(messages, snapshot) {
      errors.clear();
      for (const [key, message] of Object.entries(messages)) {
        if (errorControls.has(key) && typeof message === "string" && message) {
          errors.set(key, { message, rejectedValue: snapshot[key] });
        }
      }
      renderErrors();
    }
    function validate(snapshot) {
      const result = {};
      if (!snapshot.title.trim()) result.title = "Nhập tên kế hoạch mẫu.";
      else if ([...snapshot.title].length > 80) result.title = "Rút tên còn tối đa 80 code point.";
      if ([...snapshot.notes].length > 300) result.notes = "Rút ghi chú còn tối đa 300 code point.";
      if (!["steady", "quick"].includes(snapshot.pace)) {
        throw new Error("Lựa chọn nhịp đọc không thuộc schema của demo.");
      }
      return result;
    }
    function owns(job) {
      return !disposed && active === job && !job.controller.signal.aborted;
    }
    function cancelActive(message) {
      const job = active;
      active = null;
      if (job) job.controller.abort();
      if (!disposed) {
        say(message);
        render();
      }
    }
    function rememberFailure(job) {
      lastFailed = {
        id: job.id,
        snapshot: job.snapshot,
        selection: job.selection
      };
      allowReplace.checked = false;
    }
    async function onSubmit(event) {
      event.preventDefault();
      if (disposed || active) return;
      if (composing.size > 0) {
        say("Hãy kết thúc ghép chữ trước khi gửi mẫu.");
        return;
      }
      const snapshot = observeCurrent();
      let messages;
      try { messages = validate(snapshot); }
      catch {
        say("Cấu trúc lựa chọn không còn đúng; chưa tạo lượt. Nội dung vẫn được giữ.");
        render();
        return;
      }
      setErrors(messages, snapshot);
      if (errors.size > 0) {
        say("Chưa gửi. Sửa trường được nêu; dữ liệu hiện tại vẫn còn.");
        form.reportValidity();
        render();
        return;
      }
      const chosenMode = mode.value;
      if (!["unavailable", "field", "success"].includes(chosenMode)) {
        say("Chọn kết quả mô phỏng hợp lệ trước khi thử.");
        render();
        return;
      }
      const job = {
        id: ++attempts,
        snapshot,
        revision,
        controller: new AbortController(),
        selection: {
          start: notes.selectionStart,
          end: notes.selectionEnd,
          direction: notes.selectionDirection
        }
      };
      allowReplace.checked = false;
      active = job;
      say(`Đang chờ lượt ${job.id}. Bạn có thể tiếp tục sửa nội dung.`);
      render();
      try {
        const result = await receive(job.snapshot, chosenMode, job.controller.signal);
        if (!owns(job)) return;
        const current = observeCurrent();
        if (result.ok) {
          baseline = job.snapshot;
          baselineKind = `Snapshot được nhận ở lượt ${job.id}`;
          acceptedCount += 1;
          say(same(current, job.snapshot)
            ? `Lượt ${job.id} được nhận cục bộ. Giữ nguyên nội dung để đọc hoặc sửa tiếp.`
            : `Lượt ${job.id} được nhận cục bộ; bản đang sửa đã khác và chưa được nhận.`);
        } else {
          rememberFailure(job);
          const stillSame = revision === job.revision && same(current, job.snapshot) &&
            composing.size === 0;
          if (stillSame) {
            setErrors(result.errors ?? {}, job.snapshot);
            say(`Lượt ${job.id} bị từ chối. Nội dung còn nguyên; dùng liên kết lỗi khi muốn tới trường.`);
          } else {
            say(`Lượt ${job.id} bị từ chối, nhưng bản đang sửa đã đổi; không gắn lỗi cũ lên bản mới.`);
          }
        }
      } catch {
        if (!owns(job)) return;
        observeCurrent();
        rememberFailure(job);
        say(`Lượt ${job.id} chưa có xác nhận do lỗi mô phỏng. Không xóa hoặc nạp đè dữ liệu.`);
      } finally {
        if (owns(job)) {
          active = null;
          render();
        }
      }
    }
    function onEdit(event) {
      if (disposed || !dataControls.has(event.target)) return;
      observeCurrent();
      for (const [key, entry] of errorControls) {
        const error = errors.get(key);
        if (entry.control === event.target && error &&
            entry.control.value !== error.rejectedValue) errors.delete(key);
      }
      renderErrors();
      render();
    }
    function onCompositionStart(event) {
      if (disposed || !textControls.has(event.target)) return;
      composing.add(event.target);
      allowReplace.checked = false;
      render();
    }
    function onCompositionEnd(event) {
      if (disposed || !textControls.has(event.target)) return;
      composing.delete(event.target);
      onEdit(event);
    }
    function canReplace() {
      return !disposed && !active && composing.size === 0 && allowReplace.checked;
    }
    function writeFields(snapshot) {
      title.value = snapshot.title;
      notes.value = snapshot.notes;
      pace.value = snapshot.pace;
      extra.checked = snapshot.extra;
      allowReplace.checked = false;
      clearErrors();
      observeCurrent();
    }
    function onRestore() {
      if (!canReplace() || !lastFailed) return;
      const failed = lastFailed;
      writeFields(failed.snapshot);
      notes.focus();
      notes.setSelectionRange(failed.selection.start, failed.selection.end,
        failed.selection.direction);
      say(`Đã khôi phục snapshot lỗi của lượt ${failed.id}. Đây chưa phải xác nhận thành công.`);
      render();
    }
    function onNew() {
      if (!canReplace()) return;
      writeFields({ title: "", notes: "", pace: "steady", extra: false });
      baseline = readFields();
      baselineKind = "Mốc mẫu trắng mới, chưa có xác nhận";
      lastFailed = null;
      title.focus();
      say("Đã mở mẫu trắng theo yêu cầu. Số lượt của phòng thử vẫn được giữ.");
      render();
    }
    function onErrorLink(event) {
      if (disposed || !(event.target instanceof Element)) return;
      const link = event.target.closest("a[data-error-field]");
      if (!link || !errorBox.contains(link)) return;
      const entry = errorControls.get(link.dataset.errorField);
      if (!entry) return;
      event.preventDefault();
      entry.control.focus();
    }
    function onReset(event) {
      event.preventDefault();
      if (!disposed) say("Demo không dùng reset để phục hồi. Dùng lệnh thay nội dung có xác nhận.");
    }
    function dispose() {
      if (disposed) return;
      disposed = true;
      const job = active;
      active = null;
      job?.controller.abort();
      host.abort();
      composing.clear();
      clearErrors();
      lastFailed = null;
      lastSeen = null;
      baseline = null;
      fields.disabled = true;
      for (const node of [mode, cancel, allowReplace, restore, newButton, disposeButton]) {
        node.disabled = true;
      }
      form.setAttribute("aria-busy", "false");
      state.textContent = "Đã gỡ. Giá trị mẫu còn trong control; không còn công bố snapshot từ view này.";
      say("Hành vi đã dừng; không kết quả cũ nào được cập nhật phòng thử này.");
    }

    listen(form, "submit", onSubmit);
    listen(form, "input", onEdit);
    listen(form, "change", onEdit);
    listen(form, "compositionstart", onCompositionStart);
    listen(form, "compositionend", onCompositionEnd);
    listen(form, "reset", onReset);
    listen(allowReplace, "change", render);
    listen(restore, "click", onRestore);
    listen(newButton, "click", onNew);
    listen(cancel, "click", () => cancelActive("Đã hủy chờ. Nội dung hiện tại không đổi."));
    listen(errorBox, "click", onErrorLink);
    listen(disposeButton, "click", dispose);
    listen(window, "pagehide", () => cancelActive("Đã dừng lượt chờ khi rời tài liệu; bản nháp vẫn thuộc tài liệu này."));
    renderErrors();
    render();
    return dispose;
  }

  const disposeRecovery = mountRecovery(document.getElementById("lab"), receiveDemo);
</script>
</body>
</html>
```

### Hợp đồng đầu ra của sản phẩm mẫu

Mỗi ca dưới dùng một lần tải mới; A là bộ bốn giá trị ban đầu đã nêu. Các con số là dữ kiện kiểm thử của bài, không phải số đo hiệu năng.

| Đầu vào và sự kiện hoàn tất | Đầu ra cần nghiệm thu |
| --- | --- |
| Gửi A ở chế độ Không liên lạc được, không sửa tiếp | Control vẫn giữ A; attempts=1, acceptedCount=0, pendingAttempt=null; snapshot lỗi lượt 1 có thể được chọn để phục hồi |
| Gửi A ở chế độ Thành công rồi sửa tên thành B trước khi hoàn tất | Current.title=B, baseline.title=A, acceptedCount=1, differentFromBaseline=true; thông báo nói rõ bản hiện tại chưa được nhận |
| Gửi A ở chế độ Từ chối tên, giữ nguyên mọi dữ kiện | Lỗi liên kết với tên; ghi chú không đổi; không tự chuyển focus khi phản hồi tới |
| Có snapshot lỗi A, current đã là B, bật quyền thay rồi phục hồi | Bốn control trở về A; attempts không tăng, acceptedCount không tăng; quyền thay tự bỏ và focus đi tới ghi chú theo chính lệnh người dùng |

**Biên dữ liệu:** tên chỉ có khoảng trắng hoặc ghi chú vượt giới hạn không bị cắt hay xóa; phản hồi yêu cầu sửa đúng dữ kiện và chưa tạo lượt nhận. **Biên vòng đời:** lượt đã hủy hoặc view đã gỡ không được đổi baseline, thông báo hay khóa của một lượt mới, kể cả khi hàm nhận không cộng tác với signal.

Các phân tích bên dưới tách ít nhất bốn quyết định: cho phép sửa tiếp, giữ mốc nhận riêng, không gán value từ render và chỉ phục hồi selection sau lệnh trực tiếp. Cùng một chính sách ownership được dùng ở cả nhánh thành công và nhánh lỗi; không có quyền ghi đặc biệt chỉ vì một Promise vừa reject.

### Vì sao không khóa toàn bộ form khi đang chờ?

Mẫu cho phép sửa tiếp. Chỉ nút gửi và các lệnh thay toàn bộ nội dung bị khóa; người học có thể tạo tình huống A đang chờ, B đang được gõ. Do đó “không đổi control sau lỗi” là hành vi quan sát được chứ không phải kết quả tình cờ vì người dùng không thể tương tác.

Một sản phẩm khác có thể khóa một nhóm trường trong lúc gửi, nhưng phải nói rõ khả năng tiếp tục sửa và vẫn chụp dữ liệu **trước** khi thay điều kiện control. Không nên suy rằng mọi control đều phải disabled mới chống được gửi lặp. Ở đây `active` mới là chốt nhận lượt trong handler; `send.disabled` là phản hồi giao diện đi cùng chốt đó.

### Vì sao giữ mốc được nhận thay vì đặt dirty về false?

Dirty của ứng dụng được tính từ dữ liệu hiện tại và baseline. Khi A thành công mà người dùng đã sửa thành B, baseline=A và current=B nên vẫn khác. Không có dòng `dirty = false` vô điều kiện trong nhánh thành công.

Mốc đầu phiên không được gọi là dữ liệu đã được nơi nhận lưu. `baselineKind` phân biệt mốc so sánh khi mở phòng thử với snapshot đã nhận. Khi mở mẫu trắng, bộ đếm vẫn phản ánh các lần đã thử trong tài liệu, nhưng mốc mới lại chưa có xác nhận. Điều này tránh dùng một con số thành công cũ để nói thay cho form trắng hiện tại.

### Vì sao không gán lại value trong render?

`render()` chỉ đổi nút, thông báo trạng thái và bản kiểm kê văn bản. Nó không dựng lại input/textarea và không chạm selection đang dùng. Hai lệnh `onRestore` và `onNew` mới gọi `writeFields` để thay nội dung, sau khi kiểm tra quyền thay.

Đây là lựa chọn quan trọng với tiếng Việt. Không cần đợi đến lúc bị mất dấu mới thêm một điều kiện vào từng dòng gán. Giữ một ranh giới lệnh ghi rõ ràng dễ kiểm chứng hơn. Composition làm các lệnh ghi và gửi tạm ngừng; nó không ngăn native editor tiếp tục hoạt động. Không tái tạo văn bản bằng các phím đã nhấn hoặc dữ liệu của riêng một CompositionEvent.

### Selection được khôi phục có phạm vi hẹp

Snapshot giữ selection của ghi chú lúc tạo lượt, không giữ lịch sử mọi con trỏ. Sau thao tác khôi phục trực tiếp, mã đưa focus tới ghi chú và đặt lại vùng chọn. Offset của API selection tính theo code unit của chuỗi giá trị liên quan, không phải grapheme hoặc số code point; không dùng số ký tự tự đếm làm offset thay thế. Giá trị cuối cùng cần được thử với chuỗi Unicode và control thật. [HTML Standard: text control selections](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#textFieldSelection), [MDN: setSelectionRange()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/setSelectionRange)

Phản hồi bất đồng bộ không tự gọi focus. Người đang sửa một trường khác không bị giật trở lại tên kế hoạch sau khoảng chờ. Nếu muốn tới trường lỗi, họ kích hoạt liên kết đã có nhãn rõ. Tại lần kiểm tra đồng bộ do người dùng vừa gửi, `reportValidity()` có thể dùng phản hồi native. Hai thời điểm đó không nên áp chung một chính sách focus.

## 5. Thử từng đường kết thúc bằng đầu ra xác định

Mỗi hàng dưới bắt đầu bằng bản demo vừa tải lại, trừ khi hàng nêu rõ chuỗi bước trong cùng một ca. Không cộng bộ đếm giữa các hàng. Các phép nhập là thao tác thật trong control của phòng thử; không dùng event tổng hợp để khẳng định bộ gõ hoặc validation native đã chạy.

| Ca | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| Lỗi liên lạc | Giữ dữ kiện đầu, gửi rồi chờ | attempts=1, acceptedCount=0, không pending; các control còn đúng giá trị đầu, có snapshot lỗi lượt 1 |
| Tiếp tục sửa khi chờ | Chọn Thành công, gửi A=`Ôn DOM`; sửa tên thành B=`Ôn sự kiện` trước khi xong | Baseline nhận A; current vẫn B; differentFromBaseline=true, không reset |
| Lỗi theo trường | Chọn Từ chối tên, gửi và không sửa khi chờ | Tên có custom error và liên kết lỗi; ghi chú vẫn nguyên; không tự đổi focus do kết quả muộn |
| Bỏ lỗi đã lỗi thời | Chọn Từ chối tên, gửi A; sửa tên thành B trước phản hồi | Có snapshot lỗi A; không gắn lỗi tên của A lên B |
| Sửa lỗi đúng trường | Sau ca lỗi tên, chỉ sửa ghi chú rồi thử gửi; tiếp đó sửa tên và chọn Thành công | Sửa ghi chú không tự xóa lỗi tên; sửa tên mới bỏ custom error của tên, sau đó gửi được nếu dữ liệu đạt |
| Khôi phục có xác nhận | Tạo một lỗi liên lạc với A, sửa thành B; bật quyền thay rồi khôi phục | Current trở về A và focus tới ghi chú; acceptedCount không tăng; quyền thay tự tắt |
| Không ghi giữa composition | Dùng bộ gõ có composition trong tên hoặc ghi chú | Lệnh gửi/khôi phục/mẫu mới bị khóa trong phiên đang biết; gõ và dấu không bị render nạp đè |
| Hủy chờ rồi gửi mới | Gửi lượt 1, hủy, chọn Thành công và gửi lượt 2 | Kết quả/finally của lượt 1 không nhả khóa hoặc đổi trạng thái lượt 2 |
| Mẫu trắng | Bật quyền thay, mở mẫu trắng | Tên/ghi chú rỗng, nhịp steady, extra=false, không còn snapshot lỗi; chưa có xác nhận cho mốc mới |
| Gỡ khi chờ | Gửi rồi bấm Gỡ hành vi | Các lệnh bị vô hiệu hóa; bản mẫu còn trong control; kết quả muộn không đổi status hoặc state |

Biên đáng thử thêm: gửi tên chỉ gồm khoảng trắng. Required native không thay thế quy tắc `trim()` của bài; handler báo chưa gửi và giữ nguyên chuỗi để sửa. Với tên quá 80 code point hoặc ghi chú quá 300, không cắt bớt tự động. Sự khác nhau giữa code point, UTF-16 và ký tự người dùng cảm nhận phải nằm trong đặc tả sản phẩm nếu giới hạn có ý nghĩa nghiệp vụ.

Một biên vòng đời khác là quay đi và Back. `pagehide` của mẫu chỉ dừng lượt đang chờ; không tháo listener của tài liệu còn sống. Nếu trình duyệt khôi phục chính tài liệu, form có thể tiếp tục hoạt động. Nếu tạo tài liệu mới, bộ nhớ của instance trước không phải một nguồn khôi phục bền vững. Chỉ nhìn lại thấy chữ không đủ kết luận ứng dụng đã lưu bản nháp; trình duyệt có thể có cơ chế khôi phục control riêng.

## 6. Lỗi không được làm lệch quyền sở hữu

### Đừng giao việc nhả khóa cho mọi finally

`finally` là nơi dễ vô tình mở khóa lượt mới. Trong ví dụ, chỉ `owns(job)` còn đúng mới được đặt `active=null` và render kết thúc. Khi hủy, mã bỏ active **trước** khi gọi abort. Nhánh reject được kích hoạt bởi abort sẽ thấy mình không còn sở hữu và không công bố một lỗi mới.

Cả bắt đầu lẫn kết thúc đều phải tôn trọng cùng một object lượt. Dùng một biến Boolean busy mà không có danh tính lượt làm việc rà soát khó hơn: callback cũ có thể thấy busy=true của lượt mới rồi tưởng đó là busy mình đã đặt.

### Đừng coi retry là rollback của nơi nhận

Trong phòng thử, nơi nhận chỉ chạy timer và không có tác động bên ngoài. Vì vậy thử lại cùng nội dung chỉ tạo một lần mô phỏng khác. Với dịch vụ thật, mất phản hồi không chứng minh tác vụ chưa xảy ra. Thiết kế xác nhận, tra cứu trạng thái và quy tắc idempotency của backend cần được xét riêng; việc giữ nguyên form chỉ giải quyết phía giao diện.

Khi tích hợp, không tự động gửi lại chỉ vì người dùng vừa quay lại tab hoặc bấm khôi phục. Nút khôi phục phải dừng ở khôi phục; hành động gửi vẫn cần đường nhận ý định riêng. Bản thân việc gán value cũng không phải lệnh nghiệp vụ gửi dữ liệu.

### Lỗi từ nơi nhận vẫn phải qua hợp đồng

Ví dụ dùng một hàm giả lập do bài kiểm soát. Nếu thay bằng bộ giải mã phản hồi thật, hãy giới hạn key lỗi theo schema và tạo thông báo dạng văn bản, không biến một chuỗi bên ngoài thành HTML. Key không biết, dạng dữ liệu sai hoặc lỗi chung không được tự biến thành một selector bất kỳ rồi ghi vào form.

Chỉ sao chép dữ liệu cần thiết cho tác vụ. Đừng giữ nguyên object response lớn hoặc DOM tree trong lastFailed khi chỉ cần bốn giá trị. Với cấu trúc động, cần thêm mã form, phiên bản schema và danh tính record để bản cũ không phục hồi vào một bản ghi khác.

## 7. Khôi phục qua điều hướng cần một hợp đồng khác

Bài cố ý không dùng localStorage, sessionStorage hoặc IndexedDB. Đó không phải thiếu sót được bù bằng việc thêm một dòng `setItem` vào `catch`. Một cơ chế lưu qua lần tải cần trả lời trước:

1. Ai cho phép lưu và người dùng biết trạng thái nào đang được giữ?
2. Tên khóa có tách bản nháp theo form, record và người dùng hợp lệ không?
3. Phiên bản schema, thời hạn giữ và cách xóa bản cũ là gì?
4. Có quyền không được lưu, hết dung lượng hoặc dữ liệu đọc lại sai định dạng không?
5. Bản nháp cũ và dữ liệu mới từ dịch vụ xung đột thì ai chọn bản dùng?
6. Trường nào tuyệt đối không được đưa vào snapshot bền vững?

Mật khẩu, mã xác minh, thông tin thanh toán và nội dung nhạy cảm không được đưa vào một tiện ích “lưu mọi input” dùng chung. Không cố gán lại giá trị file từ một đường dẫn đã chụp. Với file, báo rõ cần chọn lại hoặc thiết kế một luồng giữ tài nguyên có đồng ý phù hợp; không hứa rằng việc chép name của file là giữ được nội dung file.

Bản phục hồi cũng không nên xóa ngay khi bắt đầu một yêu cầu mới. Nếu cần xóa sau thành công, xóa đúng snapshot đã được xác nhận, không xóa bản chỉnh sửa mới hơn. Quy tắc A đã nhận nhưng B đang sửa vẫn áp dụng, dù nơi giữ bản nháp là bộ nhớ hay kho bền vững.

Tóm lại, có ba mức bảo toàn khác nhau: không làm mất nội dung trong view đang mở; phục hồi view trong cùng document; và phục hồi từ dữ liệu bền vững sau lần tải mới. Giao diện phải nói đúng mức thực sự đã triển khai.

## Lỗi thường gặp và cách sửa

Đi từ lớp trạng thái bị thay sai thay vì thêm lưu trữ hoặc lệnh gán bù trừ. Mỗi hàng nêu một biểu hiện độc lập và cách xác nhận hướng sửa.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Lỗi xảy ra làm mọi ô rỗng | Catch gọi reset, unmount hoặc nạp lại mặc định; công sức nhập bị mất | Bỏ thao tác phá control khỏi nhánh lỗi; chỉ cập nhật thông báo và trạng thái đúng lượt, rồi đối chiếu đủ bốn giá trị trước/sau |
| Caret nhảy sau mỗi ký tự | Render gán value hoặc thay node textarea; native editing bị khởi động lại | Để render chỉ ghi báo cáo; mọi lệnh writeFields phải qua quyền thay nội dung và chốt composition |
| Ẩn chữ lỗi nhưng vẫn không gửi được | Custom validity còn chuỗi khác rỗng nên control vẫn lỗi | Dọn cả errors, thông báo và setCustomValidity("") cho đúng trường khi giá trị bị từ chối đã thay đổi |
| Lỗi tên A xuất hiện trên bản B | Chỉ xét số lượt mà không đối chiếu snapshot và revision | Gắn lỗi muộn khi đúng lượt, cùng revision, cùng dữ liệu và không composing; nếu không, báo kết quả A riêng |
| Thành công của A làm bản B được báo sạch | Gán dirty=false hoặc nạp lại A vào control | Đặt baseline=A nhưng giữ current=B; tính differentFromBaseline từ hai bộ dữ liệu, không từ Boolean cũ |
| Khôi phục xóa phần vừa sửa mà không hỏi | Coi snapshot lỗi là bản mới nhất và tự nạp trong catch | Giữ lỗi để đối chiếu; đòi quyền thay một lần ngay trước lệnh khôi phục, bỏ quyền đó sau khi ghi hoặc khi có sửa mới |
| Hủy lượt 1 rồi finally của nó mở khóa lượt 2 | Callback cũ không kiểm tra object active trước khi dọn | Thu hồi active trước abort; chỉ owns(job) đúng mới được nhả khóa, sửa baseline hoặc render kết quả |
| Thử lại gây tác động hai lần ở dịch vụ thật | UI chỉ biết chưa có xác nhận, không biết nơi nhận đã xử lý hay chưa | Tách giữ form khỏi hợp đồng xử lý một lần ở backend; dùng trạng thái/xác nhận và quy tắc idempotency được dịch vụ quy định |
| Back vẫn có chữ nên thông báo đã lưu bền vững | Nhầm document đang sống hoặc khôi phục của trình duyệt với kho do ứng dụng quản lý | Nói đúng phạm vi in-memory; thử riêng tài liệu mới và chỉ báo có bản lưu sau khi đã thực hiện, đọc lại theo hợp đồng lưu rõ ràng |

Khi kiểm thử tự động, thay nơi nhận bằng Promise do harness điều khiển để buộc thứ tự A/B, success/reject, hủy và kết quả muộn. Phép thử đó chứng minh chốt ứng dụng. Nó không chứng minh native validation, bộ gõ tiếng Việt, focus hoặc vùng chọn trên mọi trình duyệt. Những phần đó cần kiểm thử tương tác thật đúng thiết bị và công nghệ hỗ trợ liên quan.

## Bài thực hành

Năm bài độc lập, từ đối chiếu bản dữ liệu đến xử lý lỗi, quyền thay, công việc đến muộn và thiết kế record động. Mỗi bài chỉ dùng dữ liệu mẫu, không gửi ra ngoài.

### Bài 1. Mốc được nhận không phải bản hiện tại

Dùng bản demo mới. Chọn Thành công. Giữ tên A=`Ôn DOM`, gửi, rồi đổi tên sang B=`Ôn sự kiện` trước khi kết quả tới. Không sửa các trường khác.

Yêu cầu: ghi tên trong current, tên trong baseline, acceptedCount, differentFromBaseline và nội dung thông báo kết quả. Giải thích vì sao không nên gán lại control từ snapshot A. Sau đó gửi B thành công và mô tả thay đổi mốc; không gọi reset.

### Bài 2. Lỗi theo trường có dữ kiện ràng buộc

Dùng bản mới. Chọn Từ chối tên, gửi và đợi lỗi. Giữ tên, chỉ đổi ghi chú thành `Thử đọc lại.`. Sau đó sửa tên thành `Ôn DOM lần hai`, chọn Thành công rồi gửi.

Yêu cầu: chứng minh sửa ghi chú không tự xác nhận tên đã hợp lệ, trong khi sửa chính tên xóa đúng custom error của nó. Cuối ca phải có một lần được nhận và không mất ghi chú mới. Nêu khác biệt giữa nội dung thẻ báo lỗi và cờ validity của control.

### Bài 3. Khôi phục không tự gửi

Dùng bản mới với kết quả Không liên lạc được. Gửi A, đợi lỗi; sửa tên thành B và ghi chú thành `Bản sửa mới.`. Thử khôi phục trước khi cho phép thay, sau đó bật quyền thay và khôi phục.

Yêu cầu: before/after cho bốn trường, số attempts và acceptedCount, trạng thái ô quyền thay, vị trí focus dự kiến. Bản bị từ chối phải được phục hồi nhưng không có lượt gửi mới và không được báo là đã nhận. Giải thích trade-off mất phần sửa B mà lệnh đã cảnh báo.

### Bài 4. Kết quả không cộng tác với hủy

Dùng một bản riêng của mã. Thay receiveDemo bằng một hàm thử trả Promise mà harness có thể resolve/reject thủ công, không đọc signal và không gọi mạng. Giữ nguyên các chốt ở mountRecovery.

Yêu cầu: tạo lượt 1, hủy, tạo lượt 2; resolve lượt 1 trước rồi hoàn tất lượt 2. Lặp bằng fixture mới với reject của lượt 1. Trong cả hai nhánh, lượt 1 không được đổi baseline, lỗi, status hoặc active của lượt 2. Sau đó thử dispose khi lượt đang chờ: callback tới muộn không sửa DOM đã gỡ. Ghi giới hạn rằng đây là kiểm thử ownership bằng Promise được kiểm soát, không phải kiểm thử máy chủ thật.

### Bài 5. Chọn chính sách phục hồi cho form động

Không sửa demo chính. Thiết kế record snapshot cho một form kế hoạch đọc có `recordId`, `schemaVersion`, `notes` và một mã nhịp đọc. Tình huống: snapshot cũ thuộc record `demo-a`, còn view hiện tại là `demo-b`; danh sách nhịp hiện tại cũng đã bỏ mã `quick`.

Yêu cầu: nêu điều kiện từ chối phục hồi trước khi ghi bất kỳ control nào, thông báo giúp người dùng chọn đường tiếp theo, và cách giữ bản nháp hiện tại. Không tự chuyển mã quick sang steady, không phục hồi chéo record, không đưa mật khẩu, mã xác minh hoặc file vào record. Phân biệt phiên bản schema dữ liệu với revision chỉnh sửa trong một instance.

<details>
<summary>Đáp án gợi ý cho năm bài thực hành</summary>

### Đáp án bài 1

Sau lần hoàn tất đầu: current.title là `Ôn sự kiện`, baseline.title là `Ôn DOM`, acceptedCount=1, differentFromBaseline=true và pendingAttempt=null. Thông báo phải nói lượt 1 được nhận nhưng bản đang sửa khác, chưa được nhận. Snapshot A không có quyền viết lại B chỉ vì nó thành công; đó sẽ là mất dữ liệu mới.

Gửi B thành công, không sửa thêm: attempts=2, acceptedCount=2, baseline.title và current.title đều là B, differentFromBaseline=false. Các trường khác vẫn giữ giá trị đầu. Không cần reset, vì thành công chỉ thay mốc so sánh và thông báo của lượt.

### Đáp án bài 2

Lần đầu attempts=1, acceptedCount=0; title có custom error và lỗi được hiển thị bằng văn bản/liên kết. Sửa riêng notes thành `Thử đọc lại.` không làm giá trị bị từ chối của title thay đổi, nên lỗi title còn. Một lần yêu cầu gửi native khi title vẫn có custom error có thể bị dừng trước submit; không tính đó là một lần receiver đã được gọi.

Khi đổi chính title thành `Ôn DOM lần hai`, onEdit bỏ lỗi của đúng trường và renderErrors đặt custom validity về chuỗi rỗng. Chọn Thành công rồi gửi: attempts=2, acceptedCount=1; baseline nhận title mới cùng notes mới, current vẫn nguyên. Ẩn paragraph mà không dọn custom validity chỉ sửa hình thức, không sửa trạng thái validation. Nếu dữ kiện khác còn lỗi thì vẫn phải sửa theo quy tắc của nó.

### Đáp án bài 3

Trước khi bật quyền thay: current là B với notes=`Bản sửa mới.`, pace=steady, extra=false; attempts=1, acceptedCount=0. Nút khôi phục disabled và guard cũng từ chối; bản B không đổi.

Sau khi bật quyền và khôi phục: title=`Ôn DOM`, notes=`Đọc lại ví dụ.`, pace=steady, extra=false; attempts vẫn 1, acceptedCount vẫn 0. Quyền thay là false; focus hướng tới textarea notes và range theo selection đã chụp ở lượt A. Selection thực cần thử với control thật. LastFailed vẫn là lượt 1; lệnh khôi phục không tự gọi receive.

Bản sửa B bị thay có chủ đích, đúng cảnh báo. Nếu muốn giữ cả A lẫn B thì phải thiết kế thêm đường so sánh hoặc sao chép chọn lọc, không đổi nhãn của hành vi ghi đè hiện tại thành “hợp nhất”.

### Đáp án bài 4

Dùng các deferred Promise riêng do fixture quản lý, gắn số thứ tự lúc receive được gọi. Sau khi tạo job1, bấm Hủy làm active=null trước abort. Gửi lại tạo job2 khác object, attempts=2. Khi resolve job1, owns(job1) phải false: baseline, errors, status và pendingAttempt của job2 không đổi. Finally của job1 cũng không render hoặc mở nút gửi. Hoàn tất job2 thành công mới được acceptedCount=1, baseline=snapshot2 và pendingAttempt=null.

Làm lại bằng fixture mới cho reject job1: catch của nó trả sớm vì không còn ownership, không tạo snapshot lỗi hoặc thông báo chen vào job2. Với dispose trong lúc chờ, chụp status/state sau cleanup; cả resolve lẫn reject tới sau đều phải giữ nguyên hai chuỗi đó. Việc Promise không nghe signal là chủ đích phép thử: nó kiểm tra chốt ứng dụng, không kiểm tra mạng hoặc bảo đảm nơi nhận đã dừng.

### Đáp án bài 5

Một record được mô tả gồm `recordId`, `schemaVersion`, `notes` và `pace`; tất cả là dữ liệu cần thiết, không giữ Event/control hoặc trường nhạy cảm. Trước khi ghi, giải mã hình dạng/kiểu và kiểm tra recordId đúng view, phiên bản được hỗ trợ, pace thuộc tập mã hiện hành, notes đúng quy tắc và có quyền thay bản hiện tại. Việc kiểm tra phải xong trước phép gán control đầu tiên.

Ca đã cho phải bị từ chối vì snapshot demo-a không thuộc demo-b; mã quick cũng không có trong danh sách hiện tại. Không âm thầm chuyển sang steady hoặc phục hồi một phần. Thông báo có thể là: “Bản phục hồi thuộc kế hoạch khác hoặc phiên bản lựa chọn không còn phù hợp. Nội dung hiện tại được giữ; mở đúng kế hoạch để xem lại bản cũ.” Không tự mở kế hoạch khác hay gửi dữ liệu.

SchemaVersion mô tả hợp đồng record, còn revision tăng theo chỉnh sửa trong một lần mount để phát hiện phản hồi cũ. Cùng phiên bản schema không làm hai recordId trở thành một, và cùng chuỗi dữ liệu không làm revision đã thay đổi quay lại giá trị cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ một tham chiếu textarea rồi đọc value sau khi chờ không phải giữ snapshot lúc gửi?
2. Vì sao reset về mặc định không phải phục hồi snapshot bị từ chối, kể cả khi hai bản tình cờ giống nhau?
3. Khi nào lỗi theo trường từ một phản hồi còn được gắn lên control, và vì sao so sánh cùng chuỗi chưa đủ sau sửa rồi hoàn tác?
4. Abort và chốt owns(job) giải quyết hai trách nhiệm khác nhau nào? Có nên cho finally của mọi lượt cùng nhả active không?
5. Vì sao phản hồi muộn không tự focus vào lỗi, trong khi lệnh khôi phục trực tiếp có thể focus và đặt selection?
6. Vì sao còn thấy dữ liệu sau Back hoặc giữ snapshot trong bộ nhớ không đủ để hứa có bản nháp qua lần tải mới?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Tham chiếu vẫn là control đang được sửa; value đọc sau sẽ là trạng thái sau. Snapshot phẳng mới chép các primitive tại thời điểm nhận lượt và không phụ thuộc thay đổi tiếp theo của node.
2. Mặc định thuộc hợp đồng HTML/control, còn snapshot lỗi thuộc lượt nghiệp vụ. Reset không biết mốc được nơi nhận chấp nhận hoặc revision của người đang sửa, cũng không tự dọn mọi state ứng dụng.
3. Cần đúng job còn sở hữu, current khớp snapshot, revision chưa đổi và không composition đang biết. Revision ghi nhận quá trình sửa; quay lại cùng chuỗi không chứng minh lỗi của lượt trước vẫn phù hợp ngữ cảnh hiện tại.
4. Signal yêu cầu tác vụ cộng tác hủy; owns kiểm tra quyền công bố kết quả trên view. Tác vụ không nghe signal vẫn có thể hoàn tất, nên finally chỉ được nhả active của chính object job đang sở hữu.
5. Người dùng có thể đã chuyển việc khi kết quả tới; tự focus sẽ lấy mất vị trí đang sửa. Khôi phục là lệnh thay nội dung được kích hoạt trực tiếp và đã mô tả đích; selection dùng offset của text control, không lấy số grapheme làm offset thay thế.
6. Document cũ có thể còn sống hoặc trình duyệt tự khôi phục control. Muốn hứa phục hồi sau tài liệu mới phải có cơ chế lưu riêng với phạm vi, thời hạn, quyền lưu, kiểm tra dữ liệu và xung đột được triển khai, không chỉ một object còn trong closure.

</details>

## Checklist trước khi xuất bản

- [ ] Lần lỗi liên lạc giữ nguyên cả bốn giá trị và không reset hoặc dựng lại form.
- [ ] Snapshot gửi chép primitive mới; render không gán lại value/checked hoặc thay control đang biên tập.
- [ ] A thành công khi B đang sửa đặt baseline=A nhưng giữ current=B và báo chưa nhận bản mới.
- [ ] Lỗi theo trường chỉ gắn khi job, snapshot, revision và trạng thái composition còn phù hợp.
- [ ] Sửa đúng trường bị từ chối dọn cả thông báo và custom validity; sửa trường khác không che lỗi đó.
- [ ] Khôi phục đòi quyền thay một lần, tự bỏ quyền sau ghi/sửa mới và không tự tạo lượt gửi.
- [ ] Selection phục hồi gắn với đúng chuỗi ghi chú; kiểm thử thật focus/range và bộ gõ tiếng Việt.
- [ ] Hủy, gửi mới rồi resolve hoặc reject lượt cũ không đổi active, baseline, lỗi hoặc thông báo mới.
- [ ] Gỡ view thu hồi job, abort đủ 13 listener và khóa lệnh; callback muộn không sửa DOM sau cleanup.
- [ ] Nhãn mốc đầu phiên, snapshot được nhận và mẫu trắng không bị dùng thay nhau để báo đã lưu.
- [ ] Không có network, kho bền vững hoặc trường nhạy cảm trong demo; giới hạn in-memory được nêu rõ.
- [ ] Kiểm thử control/bộ gõ/công nghệ hỗ trợ thật được tách khỏi mock ownership; không báo mock là bằng chứng tương tác native.

## Kết luận

Giữ dữ liệu sau lỗi bắt đầu từ việc không phá bản đang sửa. Một snapshot gửi đi, một bản bị từ chối và một bản đã được nhận có thể cùng tồn tại mà không cái nào được tự động nạp đè cái còn lại.

Hãy xác định ai còn quyền nhận kết quả, lỗi đang nói về dữ kiện nào, và khi nào người dùng thực sự muốn thay nội dung. Với những ranh giới đó, lỗi gửi trở thành một trạng thái có đường sửa tiếp, không phải một lý do để người dùng mất công nhập lại.

## Tài liệu tham khảo

- [WHATWG HTML: Form control infrastructure](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html): phân biệt giá trị control, defaults, validation, reset và cơ chế form.
- [MDN: HTMLFormElement.reset()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset): tra ý nghĩa khôi phục mặc định; không nhầm với hoàn tác nghiệp vụ.
- [MDN: HTMLTextAreaElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/value): đường đọc/ghi chuỗi hiện tại của textarea.
- [MDN: Element input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event): giới hạn của sự kiện khi giá trị được đổi bằng mã hoặc được khôi phục.
- [MDN: HTMLSelectElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/value): đối chiếu mã của lựa chọn, thay vì dùng nhãn hiển thị làm định danh.
- [MDN: HTMLInputElement.setCustomValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity): đặt và bỏ thông báo custom error.
- [MDN: HTMLTextAreaElement.setSelectionRange()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/setSelectionRange): phục hồi vùng chọn trong phạm vi text control được hỗ trợ.
- [MDN: HTMLElement.focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus): di chuyển focus có chủ đích, không coi đó là bước mặc định của mọi phản hồi muộn.
- [MDN: compositionend](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event): tín hiệu kết thúc hoặc hủy một phiên ghép chữ.
- [DOM Standard: Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities) và [MDN: AbortController.abort()](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort): hợp đồng signal và yêu cầu tác vụ cộng tác với hủy.
- [W3C WAI: User Notification](https://www.w3.org/WAI/tutorials/forms/notifications/): thông báo rõ ràng, liên kết lỗi với control và hỗ trợ người dùng sửa tiếp.
