# Phân biệt sự kiện do người dùng và sự kiện được tổng hợp

> **Trọng tâm bài học:** Quan sát nguồn phát của Event và phân biệt nó với trạng thái user activation của Window trong các phép thử giao diện cục bộ. **Nguyên tắc cốt lõi:** Callback đã chạy, cờ trusted hay snapshot activation đều không thay thế kiểm tra dữ liệu, quyền nghiệp vụ và kết quả thực tế của hành động.

## Mục tiêu học tập

- Phân biệt nguồn Event trong các đường constructor/dispatch, click và thay đổi focus được mô tả.
- Đối chiếu dữ kiện thuộc Event với hai snapshot activation thuộc Window mà không suy diễn bên này thành bên kia.
- Dự đoán bộ đếm và thứ tự nhật ký của phòng thử cho từng đầu vào độc lập.
- Chụp dữ kiện ngay trong callback, giới hạn lịch sử và thu hồi đúng listener của phiên.
- Tách quy tắc chọn bài khỏi mô phỏng một thao tác UI để kiểm thử đúng tầng.
- Thiết kế ca bàn phím, API không sẵn có và cleanup, đồng thời ghi rõ giới hạn kết luận.

## 1. Phân biệt nguồn phát để hiểu hành vi, không để phán đoán người dùng

Một nút chọn bài học có thể nhận `click` khi người học bấm vào nút, dùng bàn phím để kích hoạt nút, hoặc khi mã của trang gọi một phương thức. Nếu chỉ thấy handler chạy và số lượt tăng, bạn chưa biết đường nào đã đưa sự kiện đến handler.

Bài này dùng ba câu hỏi riêng:

- **Sự kiện này được phát theo đường nào của nền tảng?** Đọc `event.isTrusted` và quan sát nơi phát.
- **Cửa sổ hiện có trạng thái user activation nào?** Đọc `navigator.userActivation` nếu được hỗ trợ.
- **Ứng dụng có nên thực hiện yêu cầu không?** Kiểm tra dữ liệu, trạng thái và quyền theo hợp đồng của ứng dụng.

Không lấy đáp án của câu thứ nhất thay cho hai câu còn lại. Đặc biệt, “trusted” trong tên API không có nghĩa là “nội dung đáng tin”, “đã xác nhận giao dịch” hoặc “người này có quyền”.

Để theo dõi bài, bạn cần biết cách lấy phần tử DOM, gắn và gỡ listener, đọc `target`/`currentTarget`, cùng ý nghĩa cơ bản của `dispatchEvent()`. Toàn bộ ví dụ chỉ thay văn bản, đếm lượt và ghi nhật ký ngay trên trang. Không có gửi mạng, lưu dữ liệu riêng tư, mở cửa sổ, xin quyền hay thao tác bên ngoài.

### Ngôn ngữ dễ gây hiểu nhầm

Trong tài liệu, **sự kiện được tổng hợp** thường chỉ sự kiện do mã tạo và phân phối, chẳng hạn `new Event(...)` kết hợp `dispatchEvent(...)`. Đây là cơ chế bình thường để kiểm thử và giao tiếp thành phần, không phải một loại lỗi.

Ngược lại, nhóm sự kiện do trình duyệt phát rộng hơn “một người vừa bấm chuột”. Trình duyệt còn thông báo thay đổi focus và các diễn biến của nền tảng. Vì thế, cách chia “thật” và “giả” không đủ chính xác để thiết kế ứng dụng.

[DOM Standard: mô hình Event](https://dom.spec.whatwg.org/#interface-event) định nghĩa nguồn phát của Event. Trong bài, ta gọi đúng các đường phát quan sát được, không suy ra danh tính hoặc ý định của một người từ tên cờ.

## 2. Đọc đúng isTrusted và những gì nó không trả lời

`isTrusted` là thuộc tính boolean chỉ đọc của `Event`. Các Event do tác giả tạo để phát bằng `dispatchEvent()` có giá trị `false`. Trình duyệt phát nhiều sự kiện với giá trị `true`; một trường hợp cần nhớ là `click` từ `HTMLElement.click()` vẫn có giá trị `false`.

Một ví dụ quan trọng khác: khi `focus()` thực sự đổi focus, trình duyệt có thể phát sự kiện focus trusted dù lời gọi bắt đầu từ JavaScript. Do đó không viết quy tắc “hễ có JavaScript tham gia thì isTrusted phải false”. Xem [MDN: Event.isTrusted](https://developer.mozilla.org/en-US/docs/Web/API/Event/isTrusted).

Hãy diễn giải một bản ghi như sau:

| Bản ghi quan sát | Kết luận có thể dùng | Điều chưa được chứng minh |
| --- | --- | --- |
| `type: "click", isTrusted: false` trong phép thử của bài | Click đi qua đường tổng hợp mà bài đang dùng | Toàn bộ chuỗi tương tác vật lý đã diễn ra |
| Click trusted khi thử nút trực tiếp | Trình duyệt phát click theo đường trusted | Người học đã đọc hoặc hiểu nội dung |
| Focus trusted sau lời gọi `focus()` | Nền tảng đã xử lý thay đổi focus | Người dùng vừa tự tay chọn chính ô đó |
| Sự kiện `lesson:probe` có `isTrusted: false` | Thành phần đang gửi tín hiệu do mã tạo | Tín hiệu có dữ liệu hợp lệ theo nghiệp vụ |

Các dòng trên mô tả **đầu vào của phòng thử này**, không phải quy tắc phân loại mọi môi trường tự động hóa hay công nghệ hỗ trợ. Một phép đo ở trang không phải công cụ nhận diện người hay xác nhận thiết bị nhập.

### Không suy nguồn từ một trường dữ liệu gần giống

`type` chọn tên thông báo để tìm listener. `bubbles`, `cancelable` và `composed` nói về hợp đồng phân phối. Một chuỗi tên `"click"` không tự tạo ra một thao tác con trỏ đầy đủ; các cờ của constructor cũng không thay đổi nguồn phát.

Ví dụ sau tạo một tín hiệu riêng cho ứng dụng, rồi đọc cờ trong callback:

```js
const channel = new EventTarget();

channel.addEventListener("lesson:probe", (event) => {
  console.log(event.type, event.isTrusted);
});

channel.dispatchEvent(new Event("lesson:probe"));
// Trong đường phát này: lesson:probe false.
```

Constructor khởi tạo Event; nó không tự gọi listener. Các tùy chọn Event và giá trị mặc định được mô tả tại [MDN: Event()](https://developer.mozilla.org/en-US/docs/Web/API/Event/Event). Bản thử trên cố ý không có cây DOM hoặc hành vi mặc định để chỉ còn một đầu ra cần giải thích.

Không dùng tọa độ bằng 0, tên constructor hay số lần click làm bằng chứng thay thế cho nguồn phát. Các kiểu nhập khác nhau và các đầu vào thử nghiệm có thể cho dữ liệu trùng nhau.

## 3. dispatchEvent, click và focus không phải ba cách viết cùng một hành động

### Phát đúng một Event do mã tạo

`dispatchEvent(event)` gọi các listener phù hợp theo quy trình phân phối, ngay trong lời gọi đồng bộ. Nó không đợi công việc bất đồng bộ mà callback khởi động. Boolean trả về nói về việc Event bị hủy theo hợp đồng cancelable, không nói rằng dữ liệu đã được lưu hay một tác vụ đã hoàn thành.

Đối chiếu [MDN: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent). Khi kiểm thử, nên đặt tên cho boolean theo nghĩa “không bị hủy”, không đặt là `saved` hay `completed`.

Đây là phép thử độc lập; không có hành vi mặc định hay công việc gửi dữ liệu:

```js
const bus = new EventTarget();
const order = [];

bus.addEventListener("lesson:sample", (event) => {
  order.push(`listener:${event.isTrusted}`);
});

order.push("before");
const notCanceled = bus.dispatchEvent(new Event("lesson:sample"));
order.push(`after:${notCanceled}`);

console.log(order.join(" | "));
// before | listener:false | after:true
```

Kết quả này chỉ chứng minh listener đồng bộ đã có cơ hội chạy và Event không bị hủy. Nó không là mẫu hoàn tất một yêu cầu máy chủ.

### Gọi phương thức click của phần tử

`element.click()` yêu cầu thực hiện đường click của phần tử theo HTML. Nó không phải một cam kết mô phỏng lần lượt chuyển động con trỏ, nhấn, thả và mọi thay đổi focus như một thao tác nhập thực. Một form control đang disabled cũng có quy tắc riêng của phương thức này. Bài không dùng control disabled làm đầu vào cho phép đo.

Vì một phần tử có thể có hành vi kích hoạt riêng, hãy chọn đối tượng an toàn khi học: nút `type="button"` chỉ tăng bộ đếm. Đừng lấy kết quả từ một nút thử rồi suy sang liên kết hoặc điều khiển biểu mẫu khác. Tham khảo [MDN: HTMLElement.click()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/click).

### Gọi phương thức focus của phần tử

`focus()` yêu cầu đưa focus vào phần tử có thể nhận focus. Trạng thái focus có thể thay đổi mà không có một click vào chính phần tử đó. Nếu focus không thực sự đổi, không nên đòi có một sự kiện thay đổi mới.

Khi cần đối chiếu, đọc `document.activeElement` và nhật ký sự kiện, không chỉ nhìn đường viền. Ví dụ đầy đủ bên dưới dùng ô input readonly, không dùng phần tử ẩn hoặc phần tử không thể nhận focus. Cách gọi và tùy chọn `preventScroll` được mô tả tại [MDN: HTMLElement.focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus).

## 4. Nguồn của một Event khác với user activation của Window

### Hai phạm vi dữ liệu

`event.isTrusted` thuộc về Event đang được quan sát. `navigator.userActivation` cho biết trạng thái liên quan đến tương tác của cửa sổ. Đọc một bên không thay thế bên kia.

Có thể chụp hai giá trị chẩn đoán mà không yêu cầu một tính năng đặc quyền nào:

```js
function readActivationSnapshot() {
  const activation = navigator.userActivation;
  if (!activation) {
    return { supported: false, isActive: null, hasBeenActive: null };
  }
  return {
    supported: true,
    isActive: activation.isActive,
    hasBeenActive: activation.hasBeenActive,
  };
}
```

Feature detection giúp nhật ký phân biệt “không được cung cấp API” với “API báo false”. Đọc thêm [MDN: navigator.userActivation](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/userActivation) về đối tượng được trả về trong ngữ cảnh cửa sổ.

- **Transient activation**, quan sát qua `isActive`, là trạng thái kích hoạt có thời hạn và có thể bị tiêu thụ theo quy tắc của API liên quan. Đừng hard-code một khoảng mili giây hoặc coi nó là một token luôn còn đến hết công việc async. Xem [MDN: UserActivation.isActive](https://developer.mozilla.org/en-US/docs/Web/API/UserActivation/isActive).
- **Sticky activation**, quan sát qua `hasBeenActive`, mô tả trạng thái đã có kích hoạt theo mô hình nền tảng. Nó không có nghĩa là “người dùng đang tương tác ngay lúc này”. Cũng không nên lấy việc tải lại hoặc điều hướng làm cách mặc định suy ra nó đã false; có quy tắc duy trì trạng thái qua lịch sử/điều hướng. Xem [MDN: UserActivation.hasBeenActive](https://developer.mozilla.org/en-US/docs/Web/API/UserActivation/hasBeenActive).

Không phải mọi Event trusted đều là đầu vào kích hoạt. HTML quy định một nhóm đầu vào đủ điều kiện, không chỉ kiểm tra boolean trusted. Mô hình và các điều kiện nằm trong [HTML Standard: Tracking user activation](https://html.spec.whatwg.org/multipage/interaction.html#tracking-user-activation).

### Ca dễ đọc sai trong một nút thử

Người học bấm nút A. Callback của A gọi `.click()` lên nút B. Callback của B có thể thấy đồng thời:

- Event của B có `isTrusted: false`.
- Snapshot activation của Window đang có `isActive: true`.

Không có mâu thuẫn. Bản ghi của B nói về **Event mới**, còn snapshot Window có thể đang phản ánh tương tác ban đầu ở A. Không kết luận rằng Event B đã tạo một kích hoạt mới.

Đây là lý do ví dụ ghi riêng callback của nút điều khiển và callback của đích thử. Nếu gom hai lượt thành một dòng “đã bấm”, bạn làm mất thông tin quan trọng nhất của phép đo.

### Hai tuyến thông tin trong cùng một callback

Sơ đồ mô tả cách **đọc** dữ kiện, không phải cách cấp quyền. Nhãn đường gọi chỉ giúp truy vết phòng thử; nguồn Event và activation phải được đọc riêng từ nền tảng.

```mermaid
flowchart TD
    A["Một callback đang được phân phối"] --> B["Chụp type, target, currentTarget và isTrusted"]
    A --> C{"Window có userActivation?"}
    C -->|Có| D["Chụp isActive và hasBeenActive hiện tại"]
    C -->|Không| E["Ghi supported false và hai giá trị null"]
    B --> F["Gắn nhãn đường gọi chỉ để chẩn đoán"]
    D --> G["Ghép snapshot Window vào record"]
    E --> G
    F --> H["Tạo chuỗi lịch sử có giới hạn"]
    G --> H
    H --> I["Đối chiếu đầu vào với bộ đếm cục bộ"]
    I --> J["Chọn tầng kiểm thử phù hợp"]
    J --> K["Kiểm tra quy tắc dữ liệu riêng"]
    K --> L["Không suy ra danh tính, quyền hay kết quả tương lai"]
```

Hai nhánh nhập vào record là hai phạm vi quan sát, không có mũi tên nói rằng Event false buộc Window phải có isActive=false. Sau callback, record chỉ giữ dữ kiện lúc chụp; hành động khác cần dữ kiện hiện tại của chính nó.

### Giữ ranh giới của nền tảng

Đối với một tính năng có yêu cầu user activation, thiết kế UI phải có thao tác rõ ràng và xử lý được trường hợp tính năng không khả dụng hoặc bị từ chối. Sự kiện tự tạo không phải cách cấp quyền hoặc làm mới activation. Một snapshot chẩn đoán cũng không phải bảo đảm một lời gọi trong tương lai sẽ được chấp nhận.

Bài này không gọi tính năng yêu cầu activation để “thử cho được”. Ta quan sát trạng thái chỉ đọc, giữ phép thử không gây tác động ngoài. Phần tổng quan về mục đích của giới hạn này có tại [MDN: User activation](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/User_activation).

## 5. Ví dụ hoàn chỉnh: phòng thử nguồn sự kiện ngay trên trang

### Phạm vi và đầu vào

Tạo một file `event-source-lab.html`, chép toàn bộ mã sau rồi mở trong trình duyệt hiện đại, tốt nhất qua môi trường phát triển HTTP/HTTPS đang dùng. Đây là HTML có script thường ở cuối body; không cần thư viện, module, backend hay cấu hình build.

Phòng thử có:

- Một nút đích, kích hoạt trực tiếp chỉ tăng số lượt.
- Hai nút điều khiển tạo click bằng hai đường khác nhau.
- Một nút phát thông báo `lesson:probe` không phải click.
- Một nút đưa focus vào ô readonly.
- Một nhật ký giới hạn 40 dòng và một nút gỡ toàn bộ hành vi.

Để chứng minh sự kiện tổng hợp không cần một click trước đó, script phát **một** `lesson:probe` ngay lúc khởi tạo. Nó làm số thông báo riêng bắt đầu bằng 1, không tăng số click. Không dùng snapshot activation lúc mở trang làm tiêu chí pass/fail vì trạng thái trước đó và cách điều hướng cần được xét riêng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử nguồn sự kiện</title>
  <style>
    body {
      max-width: 58rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.55 system-ui, sans-serif;
      color: #17202a;
      background: #f8fafc;
    }
    section {
      margin-block: 1rem;
      padding: 1rem;
      border: 1px solid #8b99aa;
      border-radius: .5rem;
      background: white;
    }
    button, input {
      font: inherit;
      padding: .5rem .75rem;
      margin: .25rem;
    }
    button { cursor: pointer; }
    button:disabled { cursor: default; }
    :focus-visible { outline: 3px solid #155eef; outline-offset: 3px; }
    input { max-width: calc(100% - 2rem); }
    pre {
      min-height: 12rem;
      max-height: 26rem;
      overflow: auto;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      background: #eef2f6;
      padding: .75rem;
      border: 1px solid #8b99aa;
    }
  </style>
</head>
<body>
  <h1>Phòng thử nguồn sự kiện</h1>
  <p>Chỉ đếm và ghi nhật ký trên trang. Không có gửi dữ liệu hoặc xin quyền.</p>

  <section aria-labelledby="target-heading">
    <h2 id="target-heading">Đích thử</h2>
    <button id="lesson-action" type="button"><span>Thử chọn bài</span></button>
    <p id="counts"></p>
    <label for="focus-target">Ô nhận focus bằng lời gọi focus():</label>
    <input id="focus-target" readonly value="Vùng nhận focus">
  </section>

  <section aria-labelledby="controls-heading">
    <h2 id="controls-heading">Các đường gọi từ mã</h2>
    <button id="call-click" type="button">Gọi click()</button>
    <button id="call-dispatch" type="button">Phát Event click</button>
    <button id="call-custom" type="button">Phát lesson:probe</button>
    <button id="call-focus" type="button">Gọi focus()</button>
    <button id="clear-log" type="button">Xóa nhật ký</button>
    <button id="stop-demo" type="button">Gỡ hành vi</button>
    <p id="state" role="status">Phòng thử đang hoạt động.</p>
  </section>

  <section aria-labelledby="log-heading">
    <h2 id="log-heading">Snapshot từng callback</h2>
    <p>pathHint là nhãn nội bộ của demo, không phải chứng nhận nguồn.</p>
    <pre id="log" tabindex="0" aria-label="Nhật ký sự kiện"></pre>
  </section>

  <script>
    "use strict";

    const action = document.querySelector("#lesson-action");
    const focusTarget = document.querySelector("#focus-target");
    const countOutput = document.querySelector("#counts");
    const logOutput = document.querySelector("#log");
    const stateOutput = document.querySelector("#state");
    const callClick = document.querySelector("#call-click");
    const callDispatch = document.querySelector("#call-dispatch");
    const callCustom = document.querySelector("#call-custom");
    const callFocus = document.querySelector("#call-focus");
    const clearLog = document.querySelector("#clear-log");
    const stopDemo = document.querySelector("#stop-demo");

    const controls = [
      callClick, callDispatch, callCustom, callFocus, clearLog, stopDemo,
    ];
    const registrations = [];
    const lines = [];
    let sequence = 0;
    let clicks = 0;
    let trustedClicks = 0;
    let untrustedClicks = 0;
    let customSignals = 0;
    let disposed = false;
    let pathHint = "đường trực tiếp hoặc đường khác";

    function activationSnapshot() {
      const activation = navigator.userActivation;
      return activation
        ? {
            supported: true,
            isActive: activation.isActive,
            hasBeenActive: activation.hasBeenActive,
          }
        : { supported: false, isActive: null, hasBeenActive: null };
    }

    function describeTarget(target) {
      if (!target) return null;
      if (target.id) return `#${target.id}`;
      return target.nodeName || "EventTarget";
    }

    function record(label, event = null, extra = {}) {
      const snapshot = {
        pathHint,
        type: event ? event.type : null,
        isTrusted: event ? event.isTrusted : null,
        target: event ? describeTarget(event.target) : null,
        currentTarget: event ? describeTarget(event.currentTarget) : null,
        activation: activationSnapshot(),
        ...extra,
      };
      lines.push(`${++sequence}. ${label} ${JSON.stringify(snapshot)}`);
      if (lines.length > 40) lines.splice(0, lines.length - 40);
      logOutput.textContent = lines.join("\n");
    }

    function renderCounts() {
      countOutput.textContent =
        `Click ở đích: ${clicks}; trusted: ${trustedClicks}; ` +
        `untrusted: ${untrustedClicks}; lesson:probe: ${customSignals}.`;
    }

    function listen(target, type, callback) {
      target.addEventListener(type, callback);
      registrations.push({ target, type, callback });
    }

    function withPath(label, actionToRun) {
      const previous = pathHint;
      pathHint = label;
      try {
        return actionToRun();
      } finally {
        pathHint = previous;
      }
    }

    function onTargetClick(event) {
      if (disposed) return;
      clicks += 1;
      if (event.isTrusted) trustedClicks += 1;
      else untrustedClicks += 1;
      renderCounts();
      record("callback click của đích", event, { clicks });
    }

    function onProbe(event) {
      if (disposed) return;
      customSignals += 1;
      renderCounts();
      const kind = typeof event.detail?.kind === "string"
        ? event.detail.kind
        : "không có kind";
      record("callback lesson:probe của đích", event, { kind });
    }

    function onFocus(event) {
      if (disposed) return;
      record("callback focus của ô", event, {
        activeElement: describeTarget(document.activeElement),
      });
    }

    function onCallClick(event) {
      if (disposed) return;
      record("callback nút điều khiển click()", event);
      withPath("HTMLElement.click() của demo", () => action.click());
      record("đã trở về sau click()");
    }

    function onCallDispatch(event) {
      if (disposed) return;
      record("callback nút điều khiển dispatch", event);
      const notCanceled = withPath("dispatchEvent(Event click) của demo", () =>
        action.dispatchEvent(new Event("click", {
          bubbles: true,
          cancelable: true,
        }))
      );
      record("đã trở về sau dispatchEvent", null, { notCanceled });
    }

    function onCallCustom(event) {
      if (disposed) return;
      record("callback nút điều khiển CustomEvent", event);
      withPath("CustomEvent của demo", () =>
        action.dispatchEvent(new CustomEvent("lesson:probe", {
          bubbles: true,
          detail: { kind: "manual-control" },
        }))
      );
    }

    function onCallFocus(event) {
      if (disposed) return;
      record("callback nút điều khiển focus()", event);
      withPath("focus() của demo", () =>
        focusTarget.focus({ preventScroll: true })
      );
      record("đối chiếu activeElement sau focus()", null, {
        activeElement: describeTarget(document.activeElement),
      });
    }

    function onClearLog() {
      if (disposed) return;
      lines.length = 0;
      logOutput.textContent = "";
      // Không đặt lại bộ đếm hoặc trạng thái activation của Window.
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      for (const { target, type, callback } of registrations) {
        target.removeEventListener(type, callback);
      }
      registrations.length = 0;
      action.disabled = true;
      focusTarget.disabled = true;
      for (const control of controls) control.disabled = true;
      stateOutput.textContent =
        "Đã gỡ hành vi; kết quả giữ nguyên. Tải lại trang để thử từ đầu.";
      record("chủ sở hữu đã gỡ toàn bộ đăng ký");
    }

    listen(action, "click", onTargetClick);
    listen(action, "lesson:probe", onProbe);
    listen(focusTarget, "focus", onFocus);
    listen(callClick, "click", onCallClick);
    listen(callDispatch, "click", onCallDispatch);
    listen(callCustom, "click", onCallCustom);
    listen(callFocus, "click", onCallFocus);
    listen(clearLog, "click", onClearLog);
    listen(stopDemo, "click", dispose);

    renderCounts();
    record("đã gắn phòng thử");
    withPath("script lúc khởi tạo", () =>
      action.dispatchEvent(new CustomEvent("lesson:probe", {
        detail: { kind: "startup" },
      }))
    );
  </script>
</body>
</html>
```

### Hợp đồng đầu ra và các biên của sản phẩm mẫu

Các số theo thứ tự **click tổng; trusted; untrusted; probe**. Mỗi hàng bắt đầu bằng trang mới; đây là đầu ra của demo, không phải bộ nhận diện con người.

| Đầu vào cụ thể | Đầu ra quan sát để nghiệm thu |
| --- | --- |
| Script khởi tạo xong, chưa bấm gì | Bộ đếm `0; 0; 0; 1`; probe có kind startup |
| Bấm Gọi click() đúng một lần | `1; 0; 1; 1`; callback điều khiển, callback đích rồi dòng trở về |
| Bấm Phát Event click đúng một lần | Cũng `1; 0; 1; 1`, nhưng nhãn đường dispatch; notCanceled true |
| Bấm Phát lesson:probe đúng một lần | `0; 0; 0; 2`; không có callback click ở đích |
| Gỡ hành vi | Giữ số lượt, điều khiển disabled và một dòng cleanup cuối |

Ba quyết định thiết kế cần đối chiếu với mã:

1. **Đếm ở đích:** Hai callback điều khiển/đích là hai Event. Chỉ onTargetClick đổi ba số click nên một lệnh gọi không bị tính thành hai lần chọn.
2. **Chụp trước khi giữ lịch sử:** record biến vị trí thành chuỗi trong callback; lines giữ tối đa 40 dòng và xuất bằng textContent, không giữ Event hay diễn giải log như HTML.
3. **Kết thúc hành vi, không xóa kết quả:** dispose gỡ đúng callback, làm rỗng registry và vô hiệu điều khiển. Kết quả còn để đối chiếu; một lần tải mới tạo phiên mới.

**Biên API không được cung cấp:** activationSnapshot trả supported=false và hai null, trong khi đếm click/probe vẫn hoạt động. Không tự đổi null thành false vì thiếu API khác với API báo false.

**Biên focus không đổi hoặc cleanup lặp:** Nếu focus đã ở ô đích, lời gọi nữa không bắt buộc tạo record mới; đối chiếu activeElement. Gọi dispose lần thứ hai phải trở về ngay, không thêm log hoặc đổi số lượt. Để xác nhận đã gỡ, kiểm tra đúng đăng ký; disabled và cờ disposed riêng lẻ chưa chứng minh callback đã được thu hồi.

### Đọc kết quả theo đúng callback

Mới mở trang, dãy bộ đếm là `0; 0; 0; 1`: chưa có click ở đích và đã có một thông báo riêng lúc khởi tạo. Dòng thông báo đó có `isTrusted: false`.

Bấm “Gọi click()” một lần. Nhật ký có dòng của **nút điều khiển**, rồi dòng `callback click của đích`, rồi dòng sau khi lời gọi trở về. Dòng ở đích mới là đối tượng cần so sánh: nó có `isTrusted: false`. Trên một lần tải mới, bộ đếm sau phép thử là `1; 0; 1; 1`.

Bấm “Phát Event click” trên một bản trang mới cho kết quả bộ đếm giống trên, nhưng nhãn `pathHint` khác. Boolean `notCanceled` của bản demo là `true` vì không có callback nào hủy Event; đây không phải một xác nhận nghiệp vụ. Một Event và một lời gọi click có thể cùng đi đến handler của nút thử, nhưng không vì thế mà đồng nhất chúng trong mọi phần tử HTML.

Bấm trực tiếp “Thử chọn bài” trong trình duyệt: bộ đếm phân loại theo cờ nhận được. Trong phép thử thủ công thông thường, một click trusted làm dãy trên bản mới thành `1; 1; 0; 1`. Nếu bấm vào chữ `span`, `target` có thể là span còn `currentTarget` là `#lesson-action`. Đây là khác biệt vị trí, không phải sự thay đổi nguồn phát.

Kích hoạt nút đích bằng bàn phím cũng cần là đường sử dụng được. Không viết bộ lọc “phải có tọa độ con trỏ” cho hành vi chọn bài. `click` được thiết kế không gắn với một thiết bị nhập duy nhất; xem [MDN: click event](https://developer.mozilla.org/en-US/docs/Web/API/Element/click_event).

### Ca focus và trạng thái activation

Bấm “Gọi focus()”. Nếu ô nhận focus mới, dòng focus do trình duyệt phát có thể hiện trusted dù `pathHint` là lời gọi từ mã. `activeElement` sau lời gọi phải giúp đối chiếu xem focus thật sự đã chuyển chưa. Không chỉ tìm một dòng trong log rồi bỏ qua trạng thái hiện tại.

Đặc biệt, snapshot activation ở dòng của một click tổng hợp có thể đang true do bạn vừa bấm nút điều khiển. `pathHint` chỉ giúp đọc luồng của demo; nó không nói rằng đường này đã tạo activation mới. Trạng thái Window không được “đặt lại” bằng nút Xóa nhật ký.

## 6. Vì sao ví dụ tách các dữ kiện này?

### Dùng nút đích không có tác động ngoài

Ta cần một kết quả nhìn thấy để biết handler đã chạy nhưng không cần gắn nó với lưu bài, thanh toán hay quyền truy cập. Bộ đếm là tác động an toàn, có thể bỏ bằng cách tải lại trang. Nhờ vậy, mọi nhánh của phép thử có thể được quan sát độc lập mà không phải hoàn tác dữ liệu thật.

Các nút `type="button"` cũng tránh một lượt submit ngoài ý định nếu người học đặt mẫu vào một trang có form. Đây là lựa chọn về phạm vi demo, không phải phát biểu rằng mọi phần tử tương tác đều không có hành vi mặc định.

### Ghi cả sự kiện khởi đầu và sự kiện được tạo sau đó

Bấm một nút điều khiển là một đầu vào. Click được tạo lên nút đích là một Event khác. Hai snapshot giữ được mối quan hệ này, thay vì gọi cả hai là “một click”. Đây cũng là cách hữu ích khi gỡ lỗi một thành phần thông báo cho thành phần khác.

`withPath()` khôi phục nhãn bằng `finally` để một lời gọi lồng không để nhãn sai cho lượt tiếp theo. Nhãn đó do ứng dụng giữ, chỉ phục vụ đọc phòng thử. Nó không được dùng làm chứng nhận hoặc dữ liệu xác thực.

### Chụp giá trị, không giữ Event làm lịch sử

Nhật ký lưu chuỗi được tạo trong callback, không giữ object Event để đọc `currentTarget` sau này. Vị trí callback có ý nghĩa trong lúc phân phối; lịch sử cần chụp tên và boolean ở thời điểm ấy. Bộ đệm 40 dòng giữ chi phí có giới hạn; `textContent` phù hợp đầu ra văn bản của logger.

Chụp `activation.isActive` vào một record cũng không giữ cho trạng thái đó tiếp tục còn hiệu lực. Record là dữ kiện lịch sử, không phải một lời hứa cho tác vụ về sau.

### Không biến phân loại nguồn thành điều kiện cho mọi hành vi

Handler đích tăng đếm cho cả hai loại nguồn vì mục đích của demo là so sánh, không ngăn chúng. Nếu một ứng dụng quyết định bỏ qua một nguồn trong một tình huống cụ thể, quyết định ấy cần được ghi rõ trong yêu cầu và được kiểm thử riêng.

Ví dụ, “chỉ ghi một loại số liệu tương tác” và “có cho phép thay dữ liệu không” là hai chính sách khác nhau. Đừng để một nhánh telemetry vô tình chặn một luồng khởi tạo hoặc một công cụ hỗ trợ hợp lệ.

### Cleanup thuộc về chủ sở hữu phòng thử

Nút Gỡ hành vi thu hồi đúng các callback đã gắn. Mỗi record trong `registrations` giữ đúng node, tên sự kiện và cùng tham chiếu hàm. HTML còn ở lại để người học xem kết quả; hành vi không còn thuộc phiên đã đóng.

Đặt disabled giúp người dùng thấy demo đã dừng, nhưng việc gỡ listener mới là phần hợp đồng cleanup trong mã. Nếu đem mẫu vào một ứng dụng có router, chủ sở hữu view cần gọi `dispose()` lúc tháo view, không đợi người dùng tự bấm.

## 7. Muốn dùng chung logic, không nhất thiết phải tạo một click

Trong sản phẩm, một thao tác chọn bài có thể đến từ nút UI, trạng thái khởi tạo hoặc một luồng ứng dụng khác. Đừng mặc định cho mọi đường gọi “bấm hộ” một nút. Hãy tách phép đổi trạng thái khỏi Event nếu bản chất yêu cầu là gọi cùng một quy tắc.

Đoạn dưới là logic thuần, dùng dữ liệu bài học giả lập. Nó không đọc Event hay activation:

```js
function createLessonPicker(allowedIds) {
  const allowed = new Set(allowedIds);
  let selectedId = null;

  return {
    select(id) {
      if (typeof id !== "string" || !allowed.has(id)) {
        return { ok: false, selectedId, reason: "Bài không thuộc danh sách" };
      }
      selectedId = id;
      return { ok: true, selectedId };
    },
    read() {
      return selectedId;
    },
  };
}

const picker = createLessonPicker(["dom", "events"]);
console.assert(picker.select("dom").ok === true);
console.assert(picker.read() === "dom");
console.assert(picker.select("unknown").ok === false);
console.assert(picker.read() === "dom");
```

Ở lớp UI, gắn callback gọi `picker.select()` rồi render kết quả. Khi khởi tạo, có thể gọi quy tắc đó trực tiếp với dữ liệu khởi tạo hợp lệ. Hai đường dùng chung logic nhưng không làm sai một bản ghi “người dùng vừa bấm nút”.

Khi thật sự cần thông báo giữa các thành phần, hãy dùng tên sự kiện riêng và dữ liệu có hợp đồng, thay vì mượn `click` để gói mọi loại yêu cầu. Thông báo việc đã chọn khác với yêu cầu chọn; hệ thống cần phân biệt hai thời điểm đó bằng tên hoặc tài liệu của nó.

Trong một ứng dụng có máy chủ, danh sách cho phép và trạng thái ở trình duyệt chỉ giúp UI đúng. Quyền thay dữ liệu phải được kiểm tra ở đúng lớp có thẩm quyền. Không nâng `isTrusted`, một chuỗi `pathHint`, hoặc `detail` của CustomEvent thành bằng chứng được phép thực hiện thao tác.

## 8. Chọn đúng tầng kiểm thử cho kết luận muốn đưa ra

Một kiểm thử phát Event qua `dispatchEvent()` là hữu ích để kiểm tra listener nhận đúng loại, đọc dữ liệu, cập nhật state và cleanup. Nó không tự kiểm tra mọi hành vi tương tác của trình duyệt. Kết quả nên mang nhãn đúng phạm vi.

| Mục tiêu | Cách thử phù hợp trong bài | Điều không được suy thêm |
| --- | --- | --- |
| Quy tắc chọn một mã bài | Gọi hàm thuần với dữ liệu hợp lệ và không hợp lệ | UI có thể dùng được bằng bàn phím |
| Listener có phản ứng với một thông báo | Phát Event/CustomEvent do mã tạo trên fixture riêng | Người dùng đã thực sự thao tác |
| Phân loại nguồn trong demo | Đọc cờ ngay trong callback và đối chiếu đường gọi | Phân loại con người hoặc công cụ tự động |
| Focus có chuyển đúng chỗ không | Thử trên trình duyệt, đọc activeElement và log | Chỉ từ lời gọi focus đã có click |
| Nút dùng được không cần chuột | Thử điều hướng và kích hoạt bằng bàn phím | Mọi công nghệ hỗ trợ đều đã được kiểm tra |
| Tính năng phụ thuộc nền tảng có được chấp nhận không | Kiểm thử tích hợp đúng tính năng, môi trường và trạng thái | Một boolean activation là giấy bảo đảm mọi lần gọi |

Một môi trường giả lập hoặc mock có thể giúp kiểm tra logic riêng của ứng dụng, nhưng chỉ khi bạn biết phần hợp đồng nào đang được giả lập. Nếu bạn tự cung cấp giá trị cho một record thử nghiệm, kiểm thử chứng minh mã xử lý record đó, không chứng minh trình duyệt đã phát một Event trusted.

Không tạo phép thử nhằm đổi nguồn phát hoặc bỏ qua một yêu cầu activation. Khi một tính năng cần người dùng tương tác, phép thử và thiết kế đều phải giữ nguyên điều kiện đó. Với bài này, kiểm thử thật cần thiết chỉ là mở trang và thao tác vào các điều khiển cục bộ.

### Bộ ca độc lập của phòng thử

Mỗi dòng dưới đây bắt đầu bằng **một lần tải trang mới**, không cộng dồn số lượt từ dòng trước. Theo thứ tự hiển thị, bốn số là click tổng, trusted click, untrusted click và `lesson:probe`.

| Đầu vào sau khi tải xong | Kết quả đếm cần kiểm tra | Đọc nhật ký để giải thích |
| --- | --- | --- |
| Chưa làm gì | `0; 0; 0; 1` | Probe khởi tạo là false; không có click |
| Bấm trực tiếp nút đích một lần trong phép thử thủ công | `1; 1; 0; 1` với click trusted quan sát được | Phân biệt target con và currentTarget nút |
| Bấm Gọi click() một lần | `1; 0; 1; 1` | Có Event của điều khiển và click false ở đích |
| Bấm Phát Event click một lần | `1; 0; 1; 1` | Có callback ở đích trước dòng trả về; notCanceled true |
| Bấm Phát lesson:probe một lần | `0; 0; 0; 2` | Không có callback click ở đích |
| Bấm Gọi focus() một lần | `0; 0; 0; 1` | Đối chiếu focus callback nếu có đổi và activeElement |
| Bấm Xóa nhật ký | `0; 0; 0; 1` | Log trống, không đặt lại activation hoặc đếm |
| Bấm Gỡ hành vi, rồi quan sát | `0; 0; 0; 1` | Controls disabled, một dòng cleanup cuối, không có phiên mới |

Để thử bàn phím, tải trang mới, đưa focus đến nút đích bằng Tab rồi kích hoạt nút theo cách trình duyệt hỗ trợ. Kiểm tra chỉ một lượt chọn tương ứng với một lần kích hoạt; không tự gắn cả click lẫn keydown để cộng đếm hai lần.

Nếu browser có cách xử lý focus khác hoặc bạn dùng môi trường tự động hóa, ghi rõ điều kiện đã thử và giá trị quan sát thực tế. Đừng sửa cờ trong logger để ép kết quả trông giống bảng.

## 9. Chẩn đoán lỗi theo câu hỏi bị trộn lẫn

### Handler chạy nhưng bạn nói “không phải sự kiện thật”

Đó có thể là một thông báo hợp lệ từ thành phần khác. Trước hết hỏi: hợp đồng của handler có yêu cầu một loại nguồn cụ thể không, hay yêu cầu là cập nhật state khi nhận đúng dữ liệu? Nếu không có chính sách lọc nguồn, bỏ qua mọi false có thể làm hỏng kiểm thử hoặc luồng đồng bộ UI.

### Click ở đích false nhưng activation đang true

Hãy xem callback ngay trước nó. Trong demo, đó thường là click trusted của nút điều khiển. So sánh hai Event khác nhau với một snapshot Window chung sẽ giải thích kết quả. Không cần thêm một lần dispatch để “sửa” activation.

### Không thấy focus callback lần thứ hai

Kiểm tra activeElement và đầu vào. Nếu phần tử đã giữ focus, lời gọi không nhất thiết tạo một lần đổi mới. Khi thử, đưa focus sang phần tử khác bằng tương tác thông thường rồi quan sát lại. Không coi số dòng log là thay thế cho trạng thái focus.

### Synthetic click không tạo toàn bộ trải nghiệm nhập

Kiểm tra mục tiêu thử. Nếu cần listener của thông báo riêng, phát đúng thông báo là đủ. Nếu cần hành vi UI cuối cùng, phải thử trên trình duyệt với đường tương tác phù hợp. Không thêm hàng loạt sự kiện con trỏ để giả định đã có bằng chứng tương đương một tương tác thật.

### Thấy log sau khi view đã đóng

Xác định chủ sở hữu callback và điểm gọi cleanup. Một tham chiếu Event trong mảng lịch sử không phải cơ chế giữ phiên còn hoạt động. Giữ snapshot nhỏ, thu hồi listener đúng tham chiếu, và nếu view khởi động async work thì phải có chính sách hủy hoặc bỏ kết quả đến muộn riêng.

### Dữ liệu nghiệp vụ sai dù Event trusted

Trở về quy tắc xử lý dữ liệu. Nguồn Event không xác nhận một mã bài còn tồn tại, một phiên chưa hết hạn, hoặc yêu cầu có quyền thay dữ liệu. Trong ví dụ hàm thuần, mã lạ bị từ chối bởi danh sách cho phép, không phải bởi thiết bị nhập.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Gọi mọi trusted Event là “người dùng vừa tự bấm” | Nền tảng có thể phát focus từ lời gọi mã; cờ không mô tả ý định | Ghi type và đường gọi; đối chiếu activeElement, không suy danh tính từ cờ |
| Cho rằng tên click hoặc bubbles=true làm nguồn trusted | Tên và cờ phân phối không xác nhận nguồn; kết luận vượt phép thử | Đọc isTrusted của Event thực nhận, không đổi logger để ép kết quả |
| Thấy Event false, activation true rồi coi logger sai | Trộn Event mới với trạng thái Window từ tương tác trước | Giữ hai trường riêng và hai callback điều khiển/đích theo thứ tự |
| Ghi false khi userActivation không tồn tại | Mất phân biệt giữa thiếu API và trạng thái âm | Feature detect; ghi supported=false và hai null |
| Dùng element.click() cho mọi đường dùng chung logic | Phụ thuộc vỏ UI và làm lịch sử tương tác sai ý nghĩa | Tách hàm chọn bài nhận mã; để UI gọi hàm, thông báo riêng dùng tên riêng |
| Giữ Event rồi đọc currentTarget muộn | Ngữ cảnh phân phối không phải lịch sử bất biến; có thể giữ DOM quá lâu | Chụp tên và boolean trong callback; giới hạn số dòng |
| Chỉ thử dispatch rồi kết luận bàn phím/focus đạt | Listener hoạt động không chứng minh đường nhập và trạng thái focus thật | Thêm ca Tab/kích hoạt nút, đối chiếu activeElement và ghi môi trường |
| Chỉ disabled nút khi view đóng | Triệu chứng không tăng đếm che đăng ký còn sống | Gỡ đúng target/type/callback, làm rỗng registry và kiểm tra cleanup gọi lặp |

## Bài thực hành

Bốn bài độc lập, tăng từ đọc đầu ra đến thiết kế bản ghi. Mỗi bài dùng một bản phòng thử hoặc fixture mới; chỉ dùng dữ liệu học tập, không gọi tính năng đặc quyền hay cố thay nguồn Event.

### Bài 1. Hai callback không phải một Event

**Đầu vào:** Một lần tải mới của HTML phần 5; bấm Gọi click() đúng một lần. Trong phép thử thủ công, ghi rõ cờ nguồn thực quan sát của click ở điều khiển.

**Yêu cầu đầu ra:** Nêu bộ đếm cuối; lập hai hàng callback điều khiển/đích với type, isTrusted, target và currentTarget. Chỉ vị trí dòng trở về; giải thích vì sao cùng activation snapshot không chứng minh cả hai Event tạo activation mới. Phân biệt target con nếu bấm chữ với currentTarget của nút.

### Bài 2. Thông báo riêng không phải thao tác click

**Đầu vào:** Tải bản mới, không bấm nút đích; bấm Phát lesson:probe ba lần.

**Yêu cầu đầu ra:** Nêu bốn số cuối, callback nhận probe và kind của lượt khởi tạo/lượt điều khiển. Giải thích vì sao không đổi tên mọi thông báo thành click chỉ để dùng chung listener.

### Bài 3. Một bằng chứng chưa đủ cho hai tầng kiểm thử

**Đầu vào:** Kiểm thử createLessonPicker xác nhận chọn dom thành công và unknown không thay lựa chọn đó. HTML phòng thử vẫn là bản gốc.

**Yêu cầu đầu ra:** Viết hai ca nghiệm thu UI độc lập: một ca chỉ dùng bàn phím để kích hoạt nút đích, một ca kết thúc phòng thử. Mỗi ca có trạng thái đầu, thao tác, kết quả nhìn thấy; ca cleanup nêu thêm kiểm tra đăng ký. Không dùng “không lỗi Console” làm kết quả duy nhất hoặc suy nguồn Event từ số lượt.

### Bài 4. Bản ghi lịch sử không giữ activation

**Đầu vào:** Logger mới cần record phẳng gồm label, type, isTrusted, targetName, currentTargetName, activationSupported, isActive, hasBeenActive. Khi API thiếu dùng null cho hai giá trị; tên target ưu tiên id, rồi nodeName hoặc EventTarget. Record không giữ DOM/Event.

**Yêu cầu đầu ra:** Viết hàm capture nhận Event thực trong callback và nhãn, đọc navigator hiện tại, chỉ tạo record. Thêm một câu cảnh báo về dữ kiện cũ; nêu phép thử fallback ở fixture và phép đối chiếu trên trang thật, phân biệt điều mỗi phép chứng minh.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

Bộ đếm cuối là `1; 0; 1; 1`. Callback điều khiển nhận click của nút #call-click; currentTarget là nút đó, target là phần được bấm. Callback đích nhận click do HTMLElement.click phát, isTrusted=false, target và currentTarget là #lesson-action. Chỉ callback đích đổi số click.

Dòng “đã trở về sau click()” ở sau callback đích vì listener được gọi đồng bộ. Snapshot Window có thể còn phản ánh tương tác ở điều khiển; Event đích false không buộc Window phải có isActive=false. Không dùng hai dòng này để đếm hai thao tác nghiệp vụ.

### Đáp án bài 2

Kết quả `0; 0; 0; 4`: một probe startup và ba probe manual-control được onProbe nhận tại đích. Callback click của điều khiển chỉ ghi log nên không tăng click đích. Tên riêng mô tả thông báo, còn nhu cầu dùng chung quy tắc nên tách thành hàm; đổi tên probe thành click làm sai nghĩa lịch sử.

### Đáp án bài 3

- **Ca bàn phím:** Trang mới có `0; 0; 0; 1`. Tab tới “Thử chọn bài”, quan sát focus rồi kích hoạt nút theo phím trình duyệt hỗ trợ. Click tổng tăng đúng một, probe còn 1; ghi cờ nguồn thực nhận và callback đích. Không thêm keydown để cộng lần nữa. Ca này xác nhận đường bàn phím đã thử, chưa chứng minh mọi công nghệ hỗ trợ.
- **Ca cleanup:** Trang mới khác, bấm Gỡ hành vi. Dãy vẫn `0; 0; 0; 1`, trạng thái đã gỡ xuất hiện, controls disabled và log có một dòng cleanup cuối. Rà dispose thấy gỡ đúng target/type/callback, registry rỗng; gọi lại không thêm log. Fixture kiểm tra đăng ký cần xác nhận callback cũ không còn, thay vì chỉ nhìn nút không hoạt động.

Hàm thuần không có DOM, focus hay listener nên không thể chứng minh hai hợp đồng UI này.

### Đáp án bài 4

Một lời giải dùng trong callback hiện có; không gắn thêm listener chạy song song bộ đếm:

```js
function capture(event, label) {
  const name = (target) =>
    target ? (target.id ? "#" + target.id : target.nodeName || "EventTarget") : null;
  const activation = navigator.userActivation;
  return {
    label: String(label),
    type: event.type,
    isTrusted: event.isTrusted,
    targetName: name(event.target),
    currentTargetName: name(event.currentTarget),
    activationSupported: Boolean(activation),
    isActive: activation ? activation.isActive : null,
    hasBeenActive: activation ? activation.hasBeenActive : null,
  };
}
```

Các vị trí được chuyển thành chuỗi ngay trong callback; activation là snapshot Window cùng thời điểm. Câu cảnh báo: “Record mô tả lúc chụp, không giữ hiệu lực activation hay xác nhận quyền cho hành động về sau.”

Fixture không cung cấp userActivation phải cho supported=false và hai null; nó chứng minh nhánh fallback, không chứng minh API thiếu trên mọi trình duyệt. Trên trang thật, gọi capture trong callback cục bộ rồi đối chiếu Event/navigator lúc đó, ghi môi trường và giá trị quan sát. Không sửa cờ Event hoặc coi mock là bằng chứng trusted input.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao focus trusted không chứng minh người dùng vừa tự tay bấm ô đích?
2. Có suy nguồn Event từ type, bubbles hoặc tọa độ con trỏ bằng 0 được không? Chúng trả lời câu hỏi nào khác?
3. Vì sao isTrusted=false và isActive=true có thể cùng xuất hiện ở callback đích?
4. hasBeenActive khác isActive ở điểm nào? Record cũ isActive=true chứng minh gì cho hành động sau?
5. Vì sao dispatchEvent trả true chưa xác nhận quy tắc chọn bài hoặc công việc async thành công?
6. Khi API thiếu, vì sao hai null tốt hơn hai false? Phép thử Event do mã tạo còn thiếu gì để kết luận UI dùng được bằng bàn phím?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nền tảng có thể phát focus khi mã gọi focus và trạng thái thực sự đổi. Cờ mô tả nguồn Event, không xác nhận ai chọn ô hoặc ý định.
2. Không. Type chọn loại thông báo, bubbles nói về truyền, tọa độ là dữ kiện của đầu vào phù hợp; các kiểu nhập có thể trùng giá trị. Đọc Event thực nhận và không suy danh tính từ một trường gần giống.
3. Event mới từ click() là false, còn Window có thể phản ánh thao tác trên điều khiển trước đó. Hai dữ kiện thuộc hai phạm vi.
4. hasBeenActive mô tả sticky activation, không phải tương tác hiện tại; isActive là transient hiện tại. Record cũ chỉ giữ giá trị quan sát lúc chụp, không bảo đảm hành động sau được chấp nhận.
5. True chỉ mô tả Event không bị hủy theo hợp đồng; caller còn kiểm tra dữ liệu và kết quả tác vụ. Listener async không biến boolean dispatch thành Promise hoàn tất.
6. Null giữ khác biệt “API không được cung cấp” với “có API và báo false”. Event tổng hợp kiểm tra listener; cần thêm ca focus/kích hoạt bàn phím trên trình duyệt và đầu ra quan sát được.

</details>

## Checklist trước khi xuất bản

- [ ] Tách nguồn Event, trạng thái Window và kiểm tra dữ liệu/quyền trong cả tài liệu lẫn mã.
- [ ] Demo chỉ đếm/log cục bộ, không gửi mạng, dữ liệu nhạy cảm hay tác động đặc quyền.
- [ ] Đọc isTrusted của Event thực nhận, không suy từ tên, tọa độ hoặc record thử.
- [ ] So sánh dispatch, click và focus theo đúng phần tử, không coi là chuỗi nhập tương đương.
- [ ] API userActivation thiếu cho supported=false và hai null, không báo false giả.
- [ ] Chụp target/currentTarget và activation trong callback; không đọc Event lịch sử muộn.
- [ ] Phân biệt probe khởi tạo với click; ca mới bắt đầu bằng 0;0;0;1.
- [ ] Ca gọi click/dispatch độc lập tăng một click untrusted và đúng thứ tự callback.
- [ ] Thử nút bằng bàn phím, đối chiếu focus/một lượt xử lý, không đòi dữ liệu con trỏ.
- [ ] Gỡ đúng target/type/callback, registry rỗng và cleanup lặp không thêm log.
- [ ] Nhật ký giữ tối đa 40 dòng, dùng textContent và không chứa dữ liệu riêng tư.
- [ ] Báo đúng phần đã thử bằng fixture/trình duyệt; snapshot cũ không bảo đảm hành động mới.

## Kết luận

Phân biệt nguồn phát là một việc quan sát nền tảng, không phải một phép xác minh con người. `isTrusted` giúp giải thích Event; user activation mô tả trạng thái liên quan đến tương tác của Window; quyết định nghiệp vụ còn cần dữ liệu và quyền đúng ở lớp chịu trách nhiệm.

Để viết mã dễ kiểm thử, hãy để logic chọn bài là logic chọn bài, thông báo thành phần là thông báo thành phần, và click là một đầu vào UI cụ thể. Chụp dữ kiện ngay trong callback, ghi rõ phạm vi phép thử, giữ tương tác bàn phím và kết thúc hành vi khi chủ sở hữu không còn.

## Tài liệu tham khảo

- [DOM Standard: Event](https://dom.spec.whatwg.org/#interface-event): định nghĩa chuẩn của Event, isTrusted và các cờ nền tảng; dùng để phân biệt nguồn phát với ý nghĩa nghiệp vụ.
- [HTML Standard: Tracking user activation](https://html.spec.whatwg.org/multipage/interaction.html#tracking-user-activation): mô hình activation và điều kiện thông báo; xem cùng [Activation behavior of elements](https://html.spec.whatwg.org/multipage/interaction.html#activation-behavior-of-elements) khi so sánh click với một lần phân phối Event.
- [MDN: Event.isTrusted](https://developer.mozilla.org/en-US/docs/Web/API/Event/isTrusted): giải thích giá trị chỉ đọc, trường hợp click() và ví dụ focus phát từ xử lý nền tảng.
- [MDN: Event()](https://developer.mozilla.org/en-US/docs/Web/API/Event/Event): tra các tùy chọn constructor, không suy nguồn phát từ tên loại hay cờ bubbles/cancelable.
- [MDN: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent): thứ tự gọi đồng bộ và ý nghĩa boolean trả về.
- [MDN: HTMLElement.click()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/click): phạm vi phương thức click, khác với một chuỗi thao tác nhập đầy đủ.
- [MDN: HTMLElement.focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus): hợp đồng chuyển focus, điều kiện phần tử nhận focus và tùy chọn preventScroll.
- [MDN: click event](https://developer.mozilla.org/en-US/docs/Web/API/Element/click_event): sự kiện click không gắn riêng với thiết bị chuột; hữu ích khi kiểm tra khả năng dùng bàn phím.
- [MDN: navigator.userActivation](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/userActivation), [isActive](https://developer.mozilla.org/en-US/docs/Web/API/UserActivation/isActive) và [hasBeenActive](https://developer.mozilla.org/en-US/docs/Web/API/UserActivation/hasBeenActive): tra đối tượng và hai loại snapshot, không nhầm tính sẵn có của API với giá trị false.
- [MDN: User activation](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/User_activation): mục đích của activation và giới hạn khi sử dụng tính năng nền tảng; bài chỉ quan sát, không tìm cách thay điều kiện này.
