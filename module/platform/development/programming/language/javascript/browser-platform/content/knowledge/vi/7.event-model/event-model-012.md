# Quản lý vòng đời listener bằng AbortController

> **Trọng tâm bài học:** Nhóm listener theo đúng tuổi thọ của vỏ giao diện, từng phiên và công việc do phiên tạo ra. **Nguyên tắc cốt lõi:** Abort thu hồi đăng ký có cùng signal, nhưng quyền cập nhật sau khi chờ và việc dọn tài nguyên không nhận signal vẫn phải được thiết kế, kiểm chứng riêng.

## Mục tiêu học tập

- Xác định chủ sở hữu và điểm kết thúc của từng nhóm listener trên một view.
- Kiểm chứng đăng ký với signal đang sống, signal đã hủy và callback trùng danh tính.
- Phân biệt gỡ listener, dừng callback đang chạy và hủy công việc đang chờ.
- Thiết kế mở–đóng–mở lại bằng controller mới mà không nhân đôi phiên.
- Nối timer hoặc frame vào cleanup, đồng thời loại kết quả không còn thuộc phiên hiện hành.
- Kiểm tra phạm vi cha–con và chứng minh đóng một tiện ích không làm tiện ích ngang hàng dừng theo.

Một bảng học tập có thể được mở, đóng rồi mở lại nhiều lần mà trang không tải lại. Lần mở trước có listener trên nút, ô nhập và `document`; một listener còn khởi động việc kiểm tra chậm. Nếu chỉ ẩn bảng, những hành vi đó chưa chắc đã kết thúc. Nếu cứ gắn thêm trong mỗi lần mở, một thao tác có thể được xử lý bởi nhiều phiên.

`AbortController` giúp gom **các đăng ký có chung điểm kết thúc**. Tuy nhiên, nó không thay thế việc xác định chủ sở hữu, không ngắt phần JavaScript đang chạy và không tự thu hồi mọi tài nguyên mà callback tạo ra. Bài này xây một bộ điều khiển mở–đóng có thể dùng lại để thấy rõ những ranh giới đó.

Kiến thức nền cần có: tham chiếu hàm, closure, `addEventListener()`, Promise và `async`/`await`. Các ví dụ chỉ thay đổi giao diện học tập cục bộ; không gửi dữ liệu, không lưu bản nháp và không cần thư viện ngoài.

## 1. Một signal là đường thông báo kết thúc, không phải nút đặt lại

Tạo controller rồi truyền signal của nó vào các bên cần cùng kết thúc:

```js
const controller = new AbortController();
const { signal } = controller;

console.log(signal.aborted); // false
controller.abort();
console.log(signal.aborted); // true
```

Giữ controller tại nơi có quyền kết thúc; truyền signal cho nơi cần nhận thông báo. Cách chia này làm rõ trách nhiệm: một hàm nhận signal có thể kiểm tra hoặc lắng nghe, nhưng không có phương thức `abort()` của controller để tùy tiện kết thúc các bên khác.

Có thể cho nhiều listener, trên nhiều target, dùng cùng một signal. Số target không quyết định phạm vi hủy; **việc cùng thuộc một phiên** mới là lý do nhóm chúng.

```js
function attachSession(button, input, doc) {
  const controller = new AbortController();
  const { signal } = controller;

  button.addEventListener("click", () => {
    console.log("Thao tác của phiên");
  }, { signal });

  input.addEventListener("input", () => {
    console.log("Tên đang sửa:", input.value);
  }, { signal });

  doc.addEventListener("keydown", event => {
    if (event.key === "Escape") controller.abort();
  }, { signal });

  return () => controller.abort();
}
```

Đoạn này chỉ minh họa nhóm đăng ký; chưa là thành phần hoàn chỉnh. Caller phải gọi hàm trả về khi phiên kết thúc. Trong ứng dụng nhiều panel, handler Escape cần được phối hợp với hệ thống quản lý focus hoặc view đang hoạt động, không nên để mọi panel trên trang cùng nhận quyền đóng.

Sau `abort()`, signal vẫn là object cũ và giữ trạng thái đã hủy. Không có thao tác “unabort”. Một phiên mới cần controller mới, dù dùng lại cùng các node DOM. Giá trị trả về của `abort()` là `undefined`, không phải Promise hoàn tất cleanup. Có thể truyền lý do, nhưng đừng hiểu lý do đó là một lỗi mạng bắt buộc hoặc một thông báo nên luôn đưa nguyên văn ra UI. [MDN: AbortController.abort()](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort)

## 2. Hợp đồng chính xác của listener có signal

`{ signal }` là một tùy chọn đăng ký của `addEventListener()`. Khi controller hủy signal, listener được đăng ký với signal đó bị gỡ. Nó không cần đợi sự kiện kế tiếp để mới ngừng đăng ký. Nếu signal đã bị hủy trước lúc thêm, listener mới không được thêm theo hợp đồng chuẩn. [WHATWG DOM: thêm listener](https://dom.spec.whatwg.org/#concept-event-listener-add)

Phép thử sau dùng `EventTarget` độc lập để không lẫn hành vi mặc định của một phần tử HTML:

```js
const target = new EventTarget();
const owner = new AbortController();
let calls = 0;

function handlePing() {
  calls += 1;
}

target.addEventListener("lesson:ping", handlePing, {
  signal: owner.signal,
});

target.dispatchEvent(new Event("lesson:ping"));
console.log(calls); // 1

owner.abort();
target.dispatchEvent(new Event("lesson:ping"));
console.log(calls); // vẫn 1

target.addEventListener("lesson:ping", handlePing, {
  signal: owner.signal,
});
target.dispatchEvent(new Event("lesson:ping"));
console.log(calls); // vẫn 1: không thể mở lại bằng signal cũ
```

### Signal không sửa danh tính callback

Trên cùng target, một đăng ký trùng được xác định bằng loại sự kiện, cùng object callback và giá trị capture. Đừng dùng việc gọi `addEventListener()` lần nữa để chuyển một đăng ký từ controller A sang controller B. Tạo một controller mới không tự thay thế đăng ký cũ. Khi muốn đổi chủ sở hữu, kết thúc đăng ký cũ rồi thêm đăng ký mới theo hợp đồng rõ ràng.

Với phiên thật, cách dễ kiểm soát là tạo các callback trong một lần mount, giữ chúng trong closure của lần đó, rồi hủy phiên trước khi mount lại. Hai arrow có nội dung giống nhau vẫn là hai callback khác nhau, nên cách đó không tự chống mount trùng; caller vẫn phải bảo đảm mỗi vùng có một chủ sở hữu đang hoạt động.

### Gỡ riêng và gỡ cả nhóm vẫn cùng tồn tại

Nếu một nút không cần nhận sự kiện nữa nhưng những listener khác trong phiên còn hợp lệ, có thể gọi `removeEventListener()` cho đúng đăng ký của nút. Muốn cả phiên kết thúc, dùng controller. Không cần abort toàn bộ nhóm chỉ để tiêu thụ một hành động một lần.

Với gỡ riêng, vẫn phải khớp target, tên sự kiện, callback và capture. Không cần truyền lại nguyên object options. Listener capture và non-capture là những đăng ký khác nhau. [MDN: removeEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener)

### `once` và `signal` trả lời hai câu hỏi khác nhau

- `once: true`: đăng ký này được gọi tối đa một lần.
- `signal`: đăng ký này còn thuộc phiên đang sống hay không.

Dùng cả hai là hợp lý khi một hành động chỉ được xử lý một lần trong một phiên. Nhưng callback trả về sớm vì dữ liệu chưa phù hợp cũng đã là một lần được gọi. Nếu cần chờ lần nhập hợp lệ đầu tiên, không nên gắn `once` rồi trông chờ nó tự hiểu điều kiện nghiệp vụ. [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener)

## 3. Abort trong callback không dừng phần thân callback đó

Hãy dự đoán nhật ký của ca độc lập này trước khi chạy:

```js
const target = new EventTarget();
const session = new AbortController();
const log = [];

target.addEventListener("lesson:step", () => {
  log.push("A: trước abort");
  session.abort();
  log.push("A: sau abort");
}, { signal: session.signal });

target.addEventListener("lesson:step", () => {
  log.push("B: cùng phiên");
}, { signal: session.signal });

target.addEventListener("lesson:step", () => {
  log.push("C: độc lập");
}, { once: true });

target.dispatchEvent(new Event("lesson:step"));
console.log(log);
```

Kết quả là A trước abort, A sau abort rồi C. B đã bị gỡ trước khi tới lượt gọi. A đã được gọi nên vẫn tiếp tục chạy sau `abort()`. C không dùng signal của phiên nên không thuộc phạm vi hủy. Nếu logic A cần ngừng ở đó, chính A phải `return`.

Đây là phép thử về danh sách listener, không phải bằng chứng rằng abort tương đương `stopImmediatePropagation()`. Hai thao tác có phạm vi khác nhau: một bên thu hồi đăng ký thuộc nhóm, bên kia điều khiển lần phân phối sự kiện. Abort cũng không tự gọi `preventDefault()` và không hoàn tác các dòng mã đã chạy.

Đặt việc thu hồi quyền trước khi phát thông báo kết thúc là một lựa chọn thiết kế quan trọng. Các listener `abort` của ứng dụng có thể chạy trong lời gọi abort. Nếu chúng đọc trạng thái quản lý phiên, trạng thái đó nên phản ánh rằng phiên đã kết thúc, thay vì còn trỏ tới một phiên tưởng như sống. Trong mẫu hoàn chỉnh, `active = null` xảy ra trước `controller.abort()`.

## 4. Phân biệt tuổi thọ của vỏ giao diện và tuổi thọ của phiên

Bảng học tập trong bài có ba lớp trách nhiệm:

| Lớp | Bắt đầu | Kết thúc | Những gì thuộc lớp |
| --- | --- | --- | --- |
| Bộ điều khiển vỏ bảng | Một lần mount trang mẫu | Gỡ toàn bộ demo | Nút mở, đóng, gỡ và tham chiếu tới phiên hiện tại |
| Một phiên học | Mỗi lần mở hợp lệ | Đóng hoặc gỡ demo | Nút tăng, ô tên, nút kiểm tra và handler Escape |
| Một lượt kiểm tra | Khi bấm Kiểm tra | Thành công hoặc hủy | Timer mô phỏng, snapshot đầu vào và Promise đang chờ |

Không đưa nút Mở vào signal của phiên: sau khi phiên bị hủy, nút Mở còn phải tạo được phiên mới. Cũng không dùng một controller toàn trang cho mọi bảng độc lập: đóng một bảng không nên làm bảng khác mất listener.

Ở đây mỗi phiên sở hữu tối đa một lượt kiểm tra đang chờ. Nếu yêu cầu sản phẩm cho phép nhiều yêu cầu độc lập hoặc chính sách “lượt mới thay lượt cũ”, nên mô hình hóa riêng controller của từng lượt. Không cần làm cấu trúc phức tạp hơn trước khi xác định chính sách.

Ẩn bằng CSS là thay đổi trình bày. Gọi `element.remove()` là thay đổi cây DOM. Cả hai đều không thay cho hợp đồng kết thúc công việc của ứng dụng. Chủ sở hữu view cần gọi hàm dọn, dù giao diện được giữ trong DOM để tái sử dụng hay được tháo khỏi cây.

### Sơ đồ quyền sở hữu và đường kết thúc

```mermaid
flowchart TD
    A["Mount vỏ: controller host"] --> B["Mở phiên nếu chưa có active"]
    B --> C["Controller mới và callback của phiên"]
    C --> D["Gắn listener bằng signal phiên"]
    D --> E["Callback khởi động khoảng chờ có signal"]
    E --> F["Promise tiếp tục sau khi hoàn tất hoặc hủy"]
    F --> G{"Còn đúng phiên và phiên bản đầu vào?"}
    G -->|Có| H["Cập nhật kết quả của phiên hiện tại"]
    G -->|Không| I["Bỏ kết quả và không sửa UI"]
    J["Đóng phiên"] --> K["Bỏ active trước rồi abort phiên"]
    K --> L["Gỡ nhóm listener và kết thúc timer Promise"]
    L --> F
    K -->|Mở lại khi host còn sống| B
    M["Gỡ vỏ"] --> N["Đặt disposed, đóng phiên và abort host"]
    N --> I
```

Đường từ đóng phiên về mở phiên chỉ còn hợp lệ khi vỏ chưa bị gỡ. Nút mở thuộc host nên sống qua lần đóng; kết quả cũ đi tới nhánh bỏ qua, không được coi lần mở mới là quyền tiếp tục của mình.

## 5. Viết một công việc phụ biết nhận signal

Timer của `setTimeout()` không tự nhận tùy chọn signal theo cách `addEventListener()` nhận. Muốn dừng timer khi phiên kết thúc, phải nối hai hợp đồng đó bằng mã của ứng dụng. Đừng viết một Promise chỉ `clearTimeout()` khi hủy mà không resolve hoặc reject: caller có thể chờ mãi.

Hàm sau tạo khoảng chờ phục vụ mô phỏng, không phải công cụ đo thời gian chính xác. Xem hợp đồng timer trong [MDN: setTimeout()](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout):

```js
function waitForPreview(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(signal.reason);
      return;
    }

    let timer = null;
    let settled = false;

    function cleanup() {
      clearTimeout(timer);
      signal.removeEventListener("abort", onAbort);
    }

    function onAbort() {
      if (settled) return;
      settled = true;
      cleanup();
      reject(signal.reason);
    }

    timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      cleanup();
      resolve();
    }, ms);

    signal.addEventListener("abort", onAbort, { once: true });
  });
}
```

Có bốn điểm cần giữ khi dùng mẫu này:

1. **Xét trạng thái đầu vào.** Listener `abort` mới thêm không nhận lại một sự kiện abort đã xảy ra trước đó. Vì vậy phải đọc `signal.aborted` trước khi tạo công việc.
2. **Hủy phải chấm dứt cả việc vật lý lẫn Promise.** `clearTimeout()` ngăn callback timer; `reject()` kết thúc việc chờ của caller.
3. **Thành công cũng phải tháo quan sát.** `{ once: true }` chỉ tự gỡ khi abort thật sự xảy ra. Nếu timer hoàn thành mà signal còn sống rất lâu, phải gỡ handler `onAbort` ngay khi không cần nữa.
4. **Không gắn signal đang quan sát làm signal gỡ của chính handler dọn.** Trong mẫu, handler `abort` dùng `{ once: true }`, không dùng `{ signal }`. Mục đích của nó là thực hiện dọn khi signal kết thúc, không phải để bị gỡ trước khi nhận thông báo đó.

JavaScript trong phần thiết lập này chạy đồng bộ, không gọi mã bên ngoài có thể tự hủy giữa bước kiểm tra và bước thêm listener. Khi thiết kế API phức tạp có callback do caller cung cấp, cần xem lại thứ tự và khả năng callback đó chạy lại vào bộ điều khiển. Không suy rộng mẫu ngắn thành bảo đảm cho mọi API.

Sự kiện `abort` là thông báo tại signal. `reason` nằm trên signal, không phải một thuộc tính dữ liệu riêng được tự gắn vào event. [MDN: AbortSignal abort event](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/abort_event)

## 6. Ví dụ hoàn chỉnh: bảng học tập mở, đóng và mở lại

Tạo một file HTML bằng toàn bộ mã dưới đây, mở trong trình duyệt hiện đại có hỗ trợ listener với signal. Ví dụ tự chứa, không gọi mạng. Các nút giữ được cách dùng bằng bàn phím của HTML; Escape chỉ đóng phiên khi focus đang ở vùng điều khiển của phiên đó.

Mỗi lần mở tạo một phiên mới, đặt số lượt về 0 và đặt tên về “DOM”. Đóng giữ lại số lượt trên màn hình, thay dòng kết quả bằng thông báo đã đóng và vô hiệu hóa vùng thao tác. Mở lại là một lần bắt đầu mới, không phải khôi phục controller cũ. Bấm Gỡ demo là kết thúc hẳn bộ điều khiển trên trang mẫu; muốn chạy lại thì tải lại trang.

### Hợp đồng đầu vào và đầu ra của sản phẩm mẫu

Dữ kiện thử là HTML bên dưới, tên mặc định DOM, bộ đếm bắt đầu từ 0, mỗi phiên tối đa một lượt kiểm tra chờ 900 ms. Không dùng tên hay dữ liệu thật; khoảng chờ chỉ mô phỏng công việc cục bộ.

| Đầu vào / thao tác trong một lần tải mới | Đầu ra để nghiệm thu |
| --- | --- |
| Mở, rồi bấm Mở thêm ba lần | Chỉ có phiên 1, một dòng mở; count vẫn 0 |
| Mở rồi Tăng hai lần trong phiên 1 | Count bằng 2, không phải 4 hay 6 |
| Mở, Đóng rồi mở lại | Phiên 2, count bằng 0, tên DOM, kết quả chưa kiểm tra |
| Mở, bắt đầu kiểm tra DOM rồi sửa tên thành Sự kiện khi còn chờ | Không nhận kết quả DOM; sau khi chờ, yêu cầu kiểm tra lại |
| Mở, kiểm tra, Đóng trong lúc chờ rồi mở ngay | Phiên mới giữ Chưa kiểm tra; catch/finally cũ không sửa nút hay kết quả mới |
| Mở rồi Gỡ demo khi đang có phiên | Cả nhóm phiên lẫn host kết thúc; không có đường mở lại trong document này |

**Biên đầu vào rỗng:** xóa tên hoặc chỉ nhập khoảng trắng rồi bấm kiểm tra. Không tạo timer, nút không bị giữ ở trạng thái bận, focus trở về ô tên và có lời nhắc nhập hợp lệ. **Biên cleanup lặp:** close khi không có active là no-op; dispose lặp không phát sinh phiên hay nhóm đăng ký mới. Khi tích hợp vào router, kiểm tra các hàm này trực tiếp trong phạm vi mount thay vì suy từ nút đã disabled.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phiên listener có chủ sở hữu</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 2rem auto; max-width: 48rem; padding: 0 1rem; }
    button, input { font: inherit; }
    button { margin: .2rem; }
    fieldset { margin: 1rem 0; padding: 1rem; }
    label { display: block; margin-bottom: .8rem; }
    input { display: block; width: min(22rem, 90%); }
    output { font-weight: 650; }
    pre { white-space: pre-wrap; background: #f2f4f7; padding: 1rem; min-height: 8rem; }
    :focus-visible { outline: 3px solid #175cd3; outline-offset: 3px; }
  </style>
</head>
<body>
  <main id="demo">
    <h1>Phiên listener có chủ sở hữu</h1>
    <p>Mỗi phiên có bộ nghe riêng. Đóng không xóa nội dung HTML.</p>
    <div>
      <button id="open" type="button">Mở phiên</button>
      <button id="close" type="button" disabled>Đóng phiên</button>
      <button id="dispose" type="button">Gỡ demo</button>
    </div>
    <p id="status" role="status">Chưa mở phiên.</p>
    <fieldset id="controls" disabled>
      <legend>Thao tác của phiên hiện tại</legend>
      <label for="name">Tên bài học
        <input id="name" value="DOM" maxlength="40" autocomplete="off">
      </label>
      <button id="increase" type="button">Tăng lượt</button>
      <button id="preview" type="button">Kiểm tra tên sau khoảng chờ</button>
      <p>Số lượt: <output id="count">0</output></p>
      <p id="result">Chưa kiểm tra.</p>
    </fieldset>
    <p>Focus trong vùng phiên rồi nhấn Escape để đóng. Nhật ký tối đa 12 dòng.</p>
    <pre id="log" aria-label="Nhật ký phiên"></pre>
  </main>
  <script>
  (() => {
    "use strict";

    const root = document.querySelector("#demo");
    const openButton = root.querySelector("#open");
    const closeButton = root.querySelector("#close");
    const disposeButton = root.querySelector("#dispose");
    const controls = root.querySelector("#controls");
    const nameInput = root.querySelector("#name");
    const increaseButton = root.querySelector("#increase");
    const previewButton = root.querySelector("#preview");
    const countOutput = root.querySelector("#count");
    const result = root.querySelector("#result");
    const status = root.querySelector("#status");
    const logOutput = root.querySelector("#log");
    const lines = [];

    function log(message) {
      lines.push(message);
      if (lines.length > 12) lines.shift();
      logOutput.textContent = lines.join("\n");
    }

    function supportsSignalListeners() {
      if (typeof AbortController !== "function" ||
          typeof EventTarget !== "function") return false;
      try {
        const target = new EventTarget();
        const owner = new AbortController();
        let calls = 0;
        target.addEventListener("lesson:probe", () => {
          calls += 1;
        }, { signal: owner.signal });
        owner.abort();
        target.dispatchEvent(new Event("lesson:probe"));
        return calls === 0;
      } catch {
        return false;
      }
    }

    if (!supportsSignalListeners()) {
      status.textContent = "Môi trường chưa đáp ứng listener với signal; demo không gắn hành vi.";
      openButton.disabled = true;
      disposeButton.disabled = true;
      return;
    }

    function waitForPreview(ms, signal) {
      return new Promise((resolve, reject) => {
        if (signal.aborted) {
          reject(signal.reason);
          return;
        }
        let timer = null;
        let settled = false;

        function cleanup() {
          clearTimeout(timer);
          signal.removeEventListener("abort", onAbort);
        }
        function onAbort() {
          if (settled) return;
          settled = true;
          cleanup();
          reject(signal.reason);
        }

        timer = setTimeout(() => {
          if (settled) return;
          settled = true;
          cleanup();
          resolve();
        }, ms);
        signal.addEventListener("abort", onAbort, { once: true });
      });
    }

    const host = new AbortController();
    let active = null;
    let nextSessionId = 0;
    let disposed = false;

    function closeSession(reason = "Đóng bằng nút") {
      const old = active;
      if (!old) return;
      active = null;
      old.controller.abort(new DOMException(reason, "AbortError"));
      controls.disabled = true;
      closeButton.disabled = true;
      previewButton.disabled = false;
      result.textContent = "Phiên đã đóng; kết quả chờ không được nhận.";
      status.textContent = `Đã đóng phiên ${old.id}. Có thể mở phiên mới.`;
      log(`Đóng phiên ${old.id}.`);
      openButton.focus();
    }

    function openSession() {
      if (disposed || active) return;
      const controller = new AbortController();
      const session = { id: ++nextSessionId, controller };
      const { signal } = controller;
      active = session;
      let count = 0;
      let busy = false;
      let inputVersion = 0;

      function isCurrent() {
        return !disposed && active === session && !signal.aborted;
      }

      nameInput.value = "DOM";
      countOutput.textContent = "0";
      result.textContent = "Chưa kiểm tra.";
      controls.disabled = false;
      closeButton.disabled = false;
      previewButton.disabled = false;
      status.textContent = `Phiên ${session.id} đang hoạt động.`;
      log(`Mở phiên ${session.id}.`);

      increaseButton.addEventListener("click", () => {
        if (!isCurrent()) return;
        count += 1;
        countOutput.textContent = String(count);
        log(`Phiên ${session.id}: số lượt ${count}.`);
      }, { signal });

      nameInput.addEventListener("input", () => {
        if (!isCurrent()) return;
        inputVersion += 1;
        result.textContent = busy
          ? "Tên đã đổi; kết quả đang chờ sẽ không được áp dụng."
          : "Tên đã đổi; chưa kiểm tra.";
      }, { signal });

      previewButton.addEventListener("click", async () => {
        if (!isCurrent() || busy) return;
        const value = nameInput.value.trim();
        if (!value) {
          result.textContent = "Nhập tên không rỗng rồi thử lại.";
          nameInput.focus();
          return;
        }
        const version = inputVersion;
        busy = true;
        previewButton.disabled = true;
        result.textContent = `Đang kiểm tra “${value}”…`;
        log(`Phiên ${session.id}: bắt đầu kiểm tra.`);

        try {
          await waitForPreview(900, signal);
          if (!isCurrent()) return;
          if (version !== inputVersion) {
            result.textContent = "Tên đã đổi trong lúc chờ; hãy kiểm tra lại.";
            return;
          }
          result.textContent = `Đã kiểm tra tên “${value}” của phiên ${session.id}.`;
          log(`Phiên ${session.id}: nhận kết quả.`);
        } catch (error) {
          if (!isCurrent()) return;
          result.textContent = "Lượt kiểm tra không hoàn tất; có thể thử lại.";
          log(`Phiên ${session.id}: kiểm tra lỗi.`);
        } finally {
          if (isCurrent()) {
            busy = false;
            previewButton.disabled = false;
          }
        }
      }, { signal });

      document.addEventListener("keydown", event => {
        if (!isCurrent() || event.key !== "Escape" || event.isComposing) return;
        if (!controls.contains(document.activeElement)) return;
        closeSession("Đóng bằng Escape");
      }, { signal });

      nameInput.focus();
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      closeSession("Gỡ toàn bộ demo");
      host.abort();
      openButton.disabled = true;
      closeButton.disabled = true;
      disposeButton.disabled = true;
      controls.disabled = true;
      status.textContent = "Demo đã gỡ; tải lại trang nếu muốn bắt đầu lại.";
      log("Đã gỡ bộ điều khiển vỏ bảng.");
    }

    openButton.addEventListener("click", openSession, { signal: host.signal });
    closeButton.addEventListener("click", () => closeSession(), { signal: host.signal });
    disposeButton.addEventListener("click", dispose, { signal: host.signal });
  })();
  </script>
</body>
</html>
```

### Đọc phiên theo các đường đi quan trọng

**Mở lần đầu.** `active` đang null nên tạo controller và closure mới. Nút tăng, input, kiểm tra và keyboard cùng dùng signal phiên. Nút mở không bị vô hiệu hóa trong thời gian phiên sống; bấm nó tiếp chỉ đi qua chốt `if (disposed || active) return`, không tạo thêm phiên.

**Đóng khi không có việc chờ.** `active` bị bỏ trước, rồi abort gỡ nhóm listener phiên. Các nút vỏ vẫn còn listener vì thuộc signal `host`. DOM được giữ lại. Nhấn mở tiếp tạo controller mới và phiên có mã mới.

**Đóng trong lúc kiểm tra.** Abort gỡ listener và kích hoạt `onAbort()` của khoảng chờ. Timer được xóa, Promise reject. `catch` của callback async sẽ được tiếp tục theo cơ chế Promise, nhưng `isCurrent()` false nên không được sửa UI đã đóng. `finally` của phiên cũ cũng bị chặn, tránh bật nút thuộc một phiên mới vừa mở.

**Sửa tên trong lúc kiểm tra.** Input vẫn dùng được. Biến phiên bản thay đổi nên kết quả của snapshot cũ không được nhận, dù phiên chưa đóng. Trong chính sách của mẫu, việc cũ được để hoàn thành khoảng chờ; nó chỉ mất quyền công bố. Đó là lựa chọn đơn giản cho phép thử 900 ms, không phải lời khuyên để mặc mọi yêu cầu mạng cũ tiếp tục chạy.

**Gỡ demo.** Đây là điểm kết thúc tuổi thọ vỏ, không chỉ một phiên. Cờ `disposed` được đặt trước cleanup. Nếu đang có phiên thì đóng nó; sau đó abort `host` thu hồi ba nút điều khiển. Tải lại trang tạo một tài liệu mới và bộ điều khiển mới.

### Ba lựa chọn thiết kế cần giải thích được

- **Controller theo đúng điểm kết thúc.** Có controller vỏ và controller phiên, không dùng chung chỉ vì các handler ở cùng file. Mã mở lại sống lâu hơn nhóm bị đóng.
- **Signal là một phần điều kiện nhận kết quả.** Kiểm tra thêm `active === session` làm quyền sở hữu hiện hành rõ ràng, còn `inputVersion` phát hiện snapshot đầu vào đã lỗi thời. Một biến boolean “đang mở” dùng chung không phân biệt được phiên cũ và phiên mới.
- **Cleanup không xóa nội dung học.** Trạng thái đóng thể hiện bằng fieldset và thông báo; không xóa node để che việc quên gỡ. Nhật ký bị giới hạn và mọi văn bản đi qua `textContent`, không dựng HTML từ tên người dùng nhập.

Timer 900 ms chỉ là khoảng chờ yêu cầu cho phép thử. Trình duyệt có thể trì hoãn callback; không đo đúng 900 ms bằng mắt rồi coi sai lệch là lỗi AbortController. Việc mẫu dùng nút bị disabled cũng không tự chứng minh listener đã gỡ: khi kiểm thử hợp đồng đăng ký, dùng các EventTarget độc lập như phần 2 và đối chiếu đường abort trong mã.

## 7. Listener async: hủy nhận sự kiện và hủy công việc là hai hợp đồng

Một listener `async` đã chạy có thể đang tạm dừng ở `await`. Gỡ đăng ký không kéo nó ra khỏi Promise đang chờ. Công việc được gọi phải nhận signal nếu muốn hợp tác hủy, và caller vẫn phải kiểm tra trước khi nhận kết quả.

Ví dụ tích hợp sau minh họa một lượt đọc JSON từ endpoint do ứng dụng của bạn quản lý. Các biến `refreshButton`, `output` là node hiện có của một view; `readSnapshot` nhận signal và trả dữ liệu đúng hợp đồng. Hàm không được tự mount nhiều lần lên cùng view nếu chưa cleanup lần trước.

```js
function attachRefresh(refreshButton, output, readSnapshot) {
  const owner = new AbortController();
  const { signal } = owner;
  let latest = 0;

  refreshButton.addEventListener("click", async () => {
    const ticket = ++latest;
    try {
      const data = await readSnapshot({ signal });
      if (signal.aborted || ticket !== latest) return;
      output.textContent = String(data.label);
    } catch (error) {
      if (signal.aborted || ticket !== latest) return;
      output.textContent = "Không làm mới được; thử lại sau.";
    }
  }, { signal });

  return () => {
    latest += 1;
    owner.abort();
  };
}
```

Mẫu chọn “lần bấm mới nhất được nhận”, nhưng chưa hủy riêng công việc của các lần bấm trước. Nếu `readSnapshot` bỏ qua signal, guard vẫn chặn công bố sau cleanup, nhưng công việc bên dưới chưa chắc đã dừng. Muốn giới hạn chi phí khi người dùng bấm liên tục, bổ sung chốt chỉ một lượt hoặc controller riêng cho lượt thay thế; không mô tả guard là bảo đảm tiết kiệm mạng.

Với Fetch, truyền signal vào options của Fetch chứ không chỉ listener. Abort không hoàn tác một thay đổi mà máy chủ đã nhận. Bài tập về listener không nên được dùng để suy ra rằng hủy phía trình duyệt tương đương giao dịch đã rollback trên server. [MDN: AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal)

Không chỉ nhận diện hủy bằng `error.name === "AbortError"`: lý do hủy có thể là giá trị do ứng dụng truyền. Với handler thuộc view, câu hỏi đầu tiên thường là view/lượt đó còn được phép cập nhật không. Nếu không còn, cả lỗi lẫn thành công đến muộn đều phải bỏ qua. Nếu còn, phân loại lỗi theo hợp đồng nguồn dữ liệu và đưa phản hồi phù hợp; đừng nuốt mọi lỗi chỉ vì mã có dùng controller.

Một đoạn tính toán đồng bộ dài vẫn cần được thiết kế để trả quyền điều khiển hoặc chia công việc. Đặt `signal.throwIfAborted()` ở một điểm kiểm tra chỉ có hiệu lực khi mã thực sự đi qua điểm đó; nó không tạo preemption cho một vòng lặp đang chiếm main thread. [MDN: throwIfAborted()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/throwIfAborted)

## 8. Phạm vi cha–con và những gì không được tự động nối

Nếu view chứa một tiện ích tạm thời, hai điểm kết thúc có thể khác nhau: đóng tiện ích không đóng view, nhưng đóng view phải đóng tiện ích. Truyền cả controller cha xuống dưới làm con có quyền hủy quá rộng. Thay vào đó, con nhận signal cha và sở hữu controller của chính nó.

Hàm dưới đây chỉ tạo liên kết tuổi thọ, không tự gắn listener UI. Caller dùng signal trả về cho tiện ích, và luôn gọi `dispose` khi tiện ích kết thúc sớm:

```js
function createChildScope(parentSignal) {
  const child = new AbortController();

  function onParentAbort() {
    child.abort(parentSignal.reason);
  }

  if (parentSignal.aborted) {
    onParentAbort();
  } else {
    parentSignal.addEventListener("abort", onParentAbort, { once: true });
  }

  return {
    signal: child.signal,
    dispose() {
      parentSignal.removeEventListener("abort", onParentAbort);
      child.abort();
    },
  };
}
```

Tại sao phải gỡ `onParentAbort` khi con kết thúc trước? `{ once: true }` không giúp nếu cha vẫn sống và chưa hủy. Một view cha tồn tại lâu, liên tục tạo con rồi bỏ con, không nên giữ các callback cầu nối không còn cần thiết. Gọi dispose lặp lại không tạo một phiên mới và không đổi signal đã kết thúc.

Liên kết trên **một chiều**: cha hủy thì con hủy; con dispose không hủy cha. Các nhóm ngang hàng không nên dùng cùng controller nếu chúng phải đóng độc lập.

Trong nền tảng có hỗ trợ, `AbortSignal.any()` có thể biểu đạt việc nhận kết thúc từ nhiều signal đầu vào. Điều đó không thay việc chọn chủ sở hữu, không cấp phương thức reset và không tự đóng tài nguyên không biết đọc signal. Hãy kiểm tra hỗ trợ của phương thức cụ thể thay vì suy từ việc `AbortController` tồn tại. [MDN: AbortSignal.any()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/any_static)

Đối với tài nguyên khác, cần hợp đồng tương ứng:

| Tài nguyên do callback tạo | Điểm dọn cần thiết | Signal tự giải quyết chưa? |
| --- | --- | --- |
| Listener đã đăng ký với `{ signal }` | Abort controller đúng nhóm | Có, cho chính đăng ký đó |
| Listener không nhận signal | Gỡ đúng target/type/callback/capture | Chưa |
| Timer | `clearTimeout()` hoặc `clearInterval()` và xử lý Promise nếu có | Chưa, trừ khi ứng dụng đã nối vào signal |
| Frame đang chờ | `cancelAnimationFrame()` và chặn callback cũ | Chưa |
| Observer | `disconnect()` hoặc phương thức phù hợp của API | Chưa |
| Tác vụ async nhận signal | Yêu cầu hủy và kiểm tra quyền trước khi nhận kết quả | Phụ thuộc hợp đồng của tác vụ |
| Tham chiếu do registry ngoài giữ | Bỏ mục registry tại điểm kết thúc | Chưa |

Một hàm cleanup tốt là bản đồ những gì thành phần sở hữu. “Đã gọi abort” chỉ đủ khi bản đồ đó thực sự chỉ gồm tài nguyên đã nối đúng vào signal.

## 9. Kiểm thử vòng đời bằng các ca độc lập

Mỗi ca bắt đầu từ bản HTML mới hoặc một target/fixture mới. Không cộng dồn mã phiên và bộ đếm giữa các ca.

### Ca A: chống mở trùng

Mở phiên, bấm Mở thêm ba lần, rồi bấm Tăng một lần. Số lượt là 1, nhật ký chỉ có một dòng mở và một dòng tăng. Nếu số lượt tăng nhiều hơn, hãy tìm lần mount trùng hoặc callback cũ còn đăng ký, thay vì thêm `stopPropagation()` để che triệu chứng.

### Ca B: đóng rồi mở lại

Mở, tăng hai lần, đóng. Vùng thao tác bị vô hiệu hóa, mã phiên cũ xuất hiện ở thông báo đóng. Mở lại: mã phiên tăng, số lượt bằng 0. Tăng một lần chỉ ra 1. Không dùng cùng controller đã hủy để đăng ký lần mới.

### Ca C: kết quả không được vượt phiên

Mở và bấm Kiểm tra, đóng trước khi khoảng chờ hoàn tất, rồi mở phiên mới ngay. Sau khi chờ lâu hơn khoảng giả lập, phiên mới vẫn báo “Chưa kiểm tra.”; không xuất hiện kết quả của phiên cũ và nút của phiên mới không bị `finally` cũ điều khiển. Đây là ca trực tiếp kiểm chứng việc gỡ listener chưa đủ để giải quyết phần async đã bắt đầu.

### Ca D: tên nhập đổi trong lúc chờ

Mở, kiểm tra “DOM”, đổi tên thành “Sự kiện” trước khi kết thúc khoảng chờ. Kết quả cũ không được nhận; trang yêu cầu kiểm tra lại. Bấm lần nữa và không sửa tên thì nhận “Sự kiện”. So sánh tên cũ với tên hiện tại không đủ để phát hiện chuỗi sửa A → B → A; biến phiên bản trong mẫu ghi nhận rằng dữ liệu đã thay đổi qua các thao tác input.

Việc gán `.value` bằng script không tự phát `input` như thao tác nhập của người dùng. Nếu mã khác cùng sửa dữ liệu, mọi đường thay đổi cần đi qua hàm cập nhật trạng thái được thống nhất; không được tin rằng listener input nhìn thấy mọi phép gán trên trang. [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event)

### Ca E: ranh giới focus của Escape

Focus trong ô tên rồi Escape phải đóng. Mở lại, focus nút Mở bên ngoài fieldset rồi Escape không đóng theo chính sách của mẫu. Trong một giao diện dialog thật, dùng chính sách focus và đóng của dialog; đừng lấy quy tắc minh họa này thay cho toàn bộ thiết kế trợ năng.

### Ca F: kết thúc vỏ bảng

Bấm Gỡ demo khi đang kiểm tra. Tất cả điều khiển của demo bị vô hiệu hóa và kết quả cũ không được công bố. Không có đường Mở mới bởi controller vỏ cũng đã hủy. Gọi lại hàm dispose trong một bộ kiểm thử tích hợp phải không tạo thêm nhóm listener hoặc báo lỗi do cleanup lặp.

Ngoài kiểm tra đầu ra, hãy xem đường đăng ký nào nhận signal, controller nào được abort và công việc nào có cleanup riêng. Một cờ `disposed` có thể che listener còn sót bằng cách return sớm, nên “không nhìn thấy thay đổi” là cần nhưng chưa đủ để chứng minh toàn bộ tài nguyên đã được thu hồi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Tạo controller trong callback rồi không giữ lại | Chủ sở hữu không còn đường kết thúc nhóm đã gắn | Tạo controller ở đầu vòng đời; giữ tại closure quản lý hoặc trả hàm dispose |
| Đóng một bảng làm bảng khác mất handler | Dùng một controller toàn ứng dụng cho các điểm kết thúc độc lập | Chia controller theo host, phiên và các bảng riêng; app chỉ điều phối dispose |
| Mở lại nhưng không nhận sự kiện | Tái sử dụng signal đã aborted; đăng ký mới không được thêm | Tạo controller mới cho mỗi phiên, không chỉ reset bộ đếm |
| Đóng xong không thể bấm mở lại | Listener Mở bị gắn vào signal phiên vừa hủy | Đưa Mở/Đóng/Gỡ vào host, chỉ nhóm thao tác phiên dùng signal phiên |
| Đã đóng mà timer còn chạy hoặc kết quả mới bị đè | Chỉ gỡ listener mới, không dọn việc cũ và không xét quyền sau await | Nối hủy timer với settle Promise; chặn bằng identity phiên, signal và phiên bản đầu vào |
| API nhận signal đã hủy nhưng Promise chờ mãi | Chỉ thêm abort listener sau sự kiện quá khứ, hoặc chỉ clear timer mà chưa settle | Kiểm tra aborted ngay đầu; reject bằng reason và dọn mọi đường hoàn tất |
| Thao tác đã thành công mà handler abort vẫn tồn tại | once chỉ tiêu thụ khi abort xảy ra, không khi công việc thành công | Gỡ handler khi resolve/reject theo đường khác; cầu nối cha–con cũng được gỡ khi con kết thúc sớm |
| Tháo hoặc ẩn DOM được xem là cleanup đầy đủ | Listener document hay registry bên ngoài có thể vẫn giữ vòng đời cũ | Chủ sở hữu gọi dispose và xóa mục registry mình sở hữu, dù giữ hay tháo DOM |
| Hứa bộ nhớ được giải phóng ngay sau abort | Thu hồi đăng ký không quyết định thời điểm garbage collection | Kiểm tra đường giữ tham chiếu, mount/unmount và công việc phụ; không dùng một lần UI im lặng làm bằng chứng duy nhất |

## Bài thực hành

Các bài dưới đây độc lập, từ kiểm tra đăng ký đến thiết kế nhiều phạm vi. Mỗi bài dùng một bản demo mới hoặc EventTarget mới; không mang bộ đếm, controller hay timer từ bài trước sang bài sau.

### Bài 1: hai nhóm không ảnh hưởng nhau

Tạo hai `EventTarget`, hai controller và hai bộ đếm đều bắt đầu bằng 0. Mỗi target nhận `lesson:ping`. Phát một lần trên mỗi target, abort nhóm thứ nhất rồi phát thêm một lần trên mỗi target.

Yêu cầu: ghi dự đoán số đếm cuối, chạy kiểm chứng và chỉ ra vì sao việc abort nhóm thứ nhất không liên quan tới nhóm thứ hai. Không dùng một biến cờ sống chung cho cả hai nhóm.

### Bài 2: mở lại bằng chủ sở hữu mới

Từ bản HTML gốc, mở, tăng ba lần và đóng; mở lại rồi tăng hai lần. Ghi mã phiên và đầu ra từng mốc. Giải thích dòng nào bảo đảm phiên cũ không còn listener, dòng nào tạo quyền mới và vì sao reset bộ đếm không đồng nghĩa reset signal.

### Bài 3: dọn công việc không hiểu signal

Dùng một button thử nghiệm, một output đang ghi “Chưa có frame” và một phiên mới. Mỗi click xếp tối đa một `requestAnimationFrame()` để ghi “Đã vẽ”; không cần tải mạng. Thiết kế phiên giữ id frame và trả hàm cleanup. Cleanup phải gỡ listener, hủy frame đang chờ và làm callback cũ không được ghi nếu nó đã đi vào một đường tiếp tục khác. Nêu điều gì xảy ra khi cleanup được gọi hai lần và khi frame chưa từng được tạo. Đầu ra bắt buộc: click rồi cleanup trước lượt frame không làm output đổi; hai click trước lượt frame chỉ xếp một frame; sau cleanup, click không tạo frame mới.

### Bài 4: thiết kế hai bảng độc lập

Muốn cùng một trang có bảng A và bảng B, mỗi bảng có nút mở/đóng riêng. Mỗi bảng giữ một phiên đang sống tối đa, nhưng app có thể gỡ cả hai khi chuyển route.

Hãy viết sơ đồ trách nhiệm bằng lời hoặc mã: ai giữ controller, ai chỉ nhận signal, hàm nào dispose, listener nào tồn tại sau khi đóng riêng A. Nêu ca thử chứng minh đóng A không làm B mất handler, và gỡ route không để handler document của bảng nào tiếp tục hoạt động. Không nhân đôi các id HTML của ví dụ khi dựng hai bảng; dùng root riêng cùng selector nội bộ thích hợp hoặc tham chiếu node được truyền vào.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

Hai số đếm cuối là 1 và 2. Mỗi listener nhận signal của đúng controller; abort A không tác động đăng ký thuộc B. Một cách kiểm chứng hoàn chỉnh cho ca độc lập:

```js
const first = new EventTarget();
const second = new EventTarget();
const firstOwner = new AbortController();
const secondOwner = new AbortController();
let firstCalls = 0;
let secondCalls = 0;
first.addEventListener("lesson:ping", () => { firstCalls += 1; }, {
  signal: firstOwner.signal,
});
second.addEventListener("lesson:ping", () => { secondCalls += 1; }, {
  signal: secondOwner.signal,
});
first.dispatchEvent(new Event("lesson:ping"));
second.dispatchEvent(new Event("lesson:ping"));
firstOwner.abort();
first.dispatchEvent(new Event("lesson:ping"));
second.dispatchEvent(new Event("lesson:ping"));
console.log(firstCalls, secondCalls); // 1 2
secondOwner.abort(); // kết thúc cả fixture sau phép thử
```

### Đáp án bài 2

| Mốc | Phiên và đầu ra |
| --- | --- |
| Mở lần đầu | Phiên 1; count 0, tên DOM |
| Tăng ba lần | Phiên 1; count 3 |
| Đóng | Count giữ 3; controls disabled; thông báo đóng phiên 1 |
| Mở lại | Phiên 2; count 0, tên DOM, chưa kiểm tra |
| Tăng hai lần | Phiên 2; count 2 |

closeSession bỏ active rồi abort controller của phiên 1, thu hồi các listener đã nhận signal đó. openSession tạo controller, closure và count mới; đây là ba việc khác với chỉ ghi 0 lên output. Signal cũ không reset và không được dùng cho phiên 2. Mở nhiều lần khi active đã có không tạo callback bổ sung nhờ chốt đầu hàm.

### Đáp án bài 3

Hàm sau dùng button/output là các node thử nghiệm caller truyền vào. Gọi hàm một lần cho fixture; gọi hàm trả về trước khi bỏ view:

```js
function attachFramePreview(button, output) {
  const owner = new AbortController();
  let disposed = false;
  let frame = null;

  button.addEventListener("click", () => {
    if (disposed || frame !== null) return;
    frame = requestAnimationFrame(() => {
      frame = null;
      if (disposed || owner.signal.aborted) return;
      output.textContent = "Đã vẽ";
    });
  }, { signal: owner.signal });

  return function dispose() {
    if (disposed) return;
    disposed = true;
    owner.abort();
    if (frame !== null) {
      cancelAnimationFrame(frame);
      frame = null;
    }
  };
}
```

Hai click trước frame gặp cùng id khác null nên chỉ có một callback. Cleanup trước frame hủy id đang chờ và thu hồi quyền; ngay cả khi kiểm thử cố gọi lại callback đã giữ, guard vẫn không ghi. Callback đang chạy đồng bộ không bị abort ngắt giữa hai dòng; nếu thêm await vào công việc mới, phải kiểm tra disposed/signal lại ngay sau await trước khi ghi. Khi chưa tạo frame, nhánh null không hủy gì. Cleanup lần hai là no-op; không tạo controller hay đăng ký mới.

### Đáp án bài 4

App giữ hai disposer do mount A và mount B trả về; mỗi mount giữ controller host riêng, active riêng và tạo controller phiên mới khi mở. Các helper của từng bảng chỉ nhận signal cần thiết. Nếu dùng cầu nối từ signal route sang từng host, gỡ cầu nối khi bảng kết thúc sớm như createChildScope ở phần 8. Tuyệt đối không truyền controller A làm controller chung cho B.

Đường route dispose gọi dispose A rồi dispose B; từng hàm đặt disposed trước, kết thúc active, abort host và bỏ tham chiếu/cầu nối ngoài của mình. Listener Mở/Đóng của A vẫn tồn tại sau **đóng riêng phiên A**, còn nhóm phiên A không tồn tại. Toàn bộ B vẫn sống. Khi gỡ route, cả listener document của phiên A/B lẫn host đều phải kết thúc; không chỉ xóa hai root DOM.

Ca nghiệm thu dùng root A/B riêng: mở cả hai, tăng A một lần và B hai lần; đóng A rồi tăng B một lần cho B=3. Mở A lại cho A=0 rồi tăng một lần cho A=1; B vẫn bằng 3. Cuối cùng gỡ route trong lúc hai bảng có việc chờ; không callback hay kết quả cũ nào được đổi UI. Thử dispose route lần hai không tạo lỗi hoặc đăng ký thêm. Các con số là dữ kiện của riêng bài này, không cộng với bài 2.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao helper thường nhận AbortSignal thay vì nhận cả AbortController của chủ sở hữu?
2. Signal đã hủy trước khi addEventListener có làm listener mới nhận lại sự kiện abort hay nhận sự kiện nghiệp vụ không?
3. A abort nhóm trong chính callback: phần sau abort của A, listener B cùng nhóm chưa tới lượt và listener C độc lập khác nhau thế nào?
4. Vì sao once trên handler abort chưa đủ để dọn một timer Promise đã hoàn thành bình thường?
5. Sau await, signal chưa hủy có đủ để nhận kết quả không, nếu người dùng đã sửa đầu vào hoặc lượt mới thay lượt cũ?
6. Abort có đồng nghĩa stopPropagation, hủy timer bất kỳ và server rollback không? Cần kiểm tra điều gì thay vì suy từ tên thao tác?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Signal cho phép quan sát trạng thái và lý do kết thúc nhưng không trao phương thức abort của controller. Controller được giữ ở nơi có quyền kết thúc; con chỉ tự kết thúc phạm vi riêng nếu đã sở hữu controller riêng.
2. Listener nghiệp vụ với signal đã aborted không được thêm. Abort listener thông thường thêm sau đó cũng không nhận lại lịch sử; helper phải đọc aborted ngay lúc nhận signal rồi xử lý đường đã hủy.
3. A tiếp tục phần thân đang chạy, trừ khi chính A return hoặc throw. B đã bị gỡ trước lượt nên không được gọi. C không dùng signal ấy nên vẫn thuộc lần phân phối; điều này chứng minh nhóm sở hữu khác cờ dừng lan truyền.
4. Once chỉ gỡ khi callback đó được gọi. Timer có thể resolve trong lúc signal sống rất lâu, nên success cleanup phải remove handler abort; clear timer hoặc settle Promise riêng lẻ cũng không thay toàn bộ cleanup.
5. Chưa đủ. Kết quả còn phải thuộc identity/ticket hiện hành và snapshot còn hợp lệ theo chính sách; demo kiểm tra active === session cùng inputVersion. Tách quyền sống của phiên khỏi tính mới của dữ liệu để không nhận kết quả cũ nhưng chưa bị hủy.
6. Không. Cần lập danh sách tài nguyên, xem API nào thật sự nhận signal, đường dọn riêng và guard sau khi chờ. Abort phía trình duyệt không hoàn tác công việc server đã nhận; phần tính toán đồng bộ cũng không tự bị ngắt.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi nhóm listener có chủ sở hữu và điểm kết thúc cụ thể, không chỉ được nhóm vì ở cùng file.
- [ ] Host tồn tại đủ lâu để mở phiên mới; đóng riêng phiên không thu hồi listener Mở.
- [ ] Mỗi lần mở hợp lệ tạo controller mới; mở trùng khi active tồn tại không nhân đôi callback.
- [ ] Ca signal đã aborted không thêm listener nghiệp vụ; helper xử lý ngay trạng thái đầu vào.
- [ ] Controller không được dùng để chuyển chủ đăng ký trùng; gỡ cũ rồi thêm mới khi đổi phạm vi.
- [ ] Cleanup bỏ quyền active/disposed trước khi abort; gọi lại cleanup không lỗi hoặc tái gắn.
- [ ] Timer/frame có thao tác dọn riêng; Promise chờ phải resolve hoặc reject, không bị treo khi hủy.
- [ ] Handler abort được gỡ cả khi công việc thành công, không chỉ dựa vào once.
- [ ] Sau await kiểm tra quyền phiên/lượt và snapshot đầu vào trước khi sửa kết quả hoặc nút.
- [ ] Hai bảng có root và controller riêng; đóng A không thu hồi B, route dispose thu hồi cả hai.
- [ ] Thử Escape trong/ngoài vùng đúng chính sách, giữ nút HTML và focus dùng được bằng bàn phím.
- [ ] Xác minh tác dụng đăng ký và đường giữ tham chiếu; không coi DOM bị ẩn hoặc nút disabled là bằng chứng cleanup đầy đủ.

## Kết luận

Quản lý listener bằng AbortController không bắt đầu từ việc thêm `{ signal }` vào mọi dòng. Nó bắt đầu từ câu hỏi **ai sở hữu hành vi này, và khi nào quyền đó kết thúc?** Sau đó mới nhóm đúng các đăng ký, tạo controller cho mỗi đời phiên, nối công việc phụ vào cleanup và kiểm tra quyền nhận kết quả sau `await`.

Mẫu cần giữ là: tạo phiên một lần, gắn đúng nhóm, kết thúc lặp an toàn, không tái sử dụng signal đã hủy, và mở lại bằng một phiên mới. Abort giúp diễn đạt ranh giới đó rõ hơn; tính đúng vẫn đến từ ranh giới mà bạn thiết kế và kiểm chứng.

## Tài liệu tham khảo

- [WHATWG DOM Standard: AbortController và AbortSignal](https://dom.spec.whatwg.org/#aborting-ongoing-activities): nguồn chuẩn cho mô hình thông báo hủy và thứ tự các bước; [thuật toán thêm listener](https://dom.spec.whatwg.org/#concept-event-listener-add) xác định tác dụng của signal lên đăng ký.
- [MDN: AbortController.abort()](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort): tra tham số reason và giá trị trả về của lệnh kết thúc.
- [MDN: EventTarget.addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener): tra signal, once và những tùy chọn của đăng ký.
- [MDN: EventTarget.removeEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener): đối chiếu gỡ riêng và callback/capture phải khớp.
- [MDN: AbortSignal abort event](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/abort_event): dùng sự kiện abort khi nối cleanup của tài nguyên ứng dụng.
- [MDN: AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal): tra trạng thái, lý do và cách API bất đồng bộ nhận signal.
- [MDN: AbortSignal.throwIfAborted()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/throwIfAborted): đặt điểm kiểm tra hợp tác trong công việc của ứng dụng.
- [MDN: AbortSignal.any()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/any_static): tham khảo việc kết hợp tín hiệu khi môi trường mục tiêu hỗ trợ.
