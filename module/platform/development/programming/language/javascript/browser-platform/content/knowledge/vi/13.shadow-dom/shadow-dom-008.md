# Retargeting, composed và composedPath của sự kiện

> **Trọng tâm bài học:** Giải thích một lượt sự kiện bằng vị trí phát, hai cờ truyền và góc nhìn của từng listener, thay vì coi target hay path là một sự thật giống nhau ở mọi nơi. **Nguyên tắc cốt lõi:** Component công bố sự kiện tác vụ có hợp đồng rõ, còn dữ liệu chẩn đoán phải được chụp đồng bộ, tối thiểu và tách biệt với bằng chứng chạy native.

## Mục tiêu học tập

- Phân biệt target đã điều chỉnh, currentTarget, loại đăng ký và pha ở một dòng trace cụ thể.
- Dự đoán bốn tổ hợp bubbles/composed cho nguồn nội bộ và chỉ ra giới hạn của dự đoán khi chuyển sang nguồn light DOM.
- Đối chiếu path của cùng một dispatch ở listener trong và ngoài root open/closed mà không phụ thuộc vị trí chỉ số.
- Thiết kế public event có schema detail tối thiểu, không trao tham chiếu trạng thái hay node nội bộ.
- Bổ sung bộ đếm chẩn đoán theo lượt mà không giữ Event sống hoặc thay đổi cơ chế truyền.
- Viết ca kiểm thử tái hiện được và phân biệt helper fixture, native dispatch, thao tác bàn phím và công nghệ hỗ trợ.

## 1. Bối cảnh và kiến thức chuẩn bị

Một trang đặt listener bên ngoài component có Shadow DOM, nhưng `event.target` lại là host thay vì nút vừa được kích hoạt. Sau đó, đổi `bubbles` thành `true` vẫn chưa làm một custom event bên trong đến được trang. Hai hiện tượng này liên quan, nhưng không phải cùng một cơ chế.

Bài này giúp bạn tách bốn câu hỏi khi xây dựng giao diện JavaScript trong trình duyệt:

- Sự kiện được phát từ đối tượng nào trong thí nghiệm?
- Đường truyền nào có thể được dựng qua các cây và slot?
- Listener hiện tại được nhìn thấy `target` nào?
- Component nên công bố sự kiện nào để trang không phụ thuộc cấu trúc nội bộ?

Cần biết `addEventListener()`, capture/bubble, `CustomEvent`, `attachShadow()`, host và slot. Không cần thư viện, máy chủ, Fetch hay dữ liệu thật. Toàn bộ phòng thực hành chạy trong một tệp HTML ngoại tuyến, không gửi và không lưu thông tin.

Kết quả cần đạt là giải thích được một trace theo vị trí listener, thay vì học thuộc “sự kiện có đi ra hay không”. Kỹ năng này dùng khi ghép các component thành biểu mẫu, thanh công cụ hoặc thẻ bài học có nhiều tầng xử lý.

## 2. Tách target, currentTarget và đường truyền

### 2.1. Retargeting thay đổi góc nhìn, không chuyển node

Xét một nút do component tạo bên trong shadow root. Listener ở nút và listener ngoài host không nhất thiết đọc cùng `event.target`. Retargeting điều chỉnh đối tượng mục tiêu theo vị trí quan sát; node không bị chuyển sang cây khác và sự kiện không được nhân bản thành nhiều sự kiện độc lập. Với các shadow root lồng nhau, một listener xa hơn có thể nhìn thấy host ngoài hơn. [Thuật toán retargeting trong WHATWG DOM](https://dom.spec.whatwg.org/#retarget).

Hai mode `open` và `closed` đều có retargeting. Chọn `open` không biến nút bên trong thành `target` trực tiếp của mọi listener trên document. Mode chủ yếu cần được phân biệt thêm khi đọc những phần đường truyền được lộ ra cho một người quan sát.

### 2.2. currentTarget trả lời “handler này đang chạy ở đâu?”

`currentTarget` là đối tượng mà listener hiện tại đang được gọi trên đó. Ví dụ, listener đặt trên document có `currentTarget` là document, dù `target` ở thời điểm ấy là một host.

Chụp thông tin trong lúc listener đang chạy. Đừng giữ nguyên đối tượng `Event` rồi đợi một Promise hoàn tất mới đọc `currentTarget`: sau xử lý, giá trị đó không còn là đối tượng listener trước đây. [MDN: currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget).

### 2.3. eventPhase không đồng nghĩa với tùy chọn đăng ký

`capture: true` mô tả cách đăng ký listener. `eventPhase` mô tả pha ở lượt gọi hiện tại: `1` capture, `2` tại mục tiêu, `3` bubble; `0` là ngoài quá trình xử lý. Listener capture tại chính mục tiêu vẫn có thể thấy pha `2`. [MDN: eventPhase](https://developer.mozilla.org/en-US/docs/Web/API/Event/eventPhase).

Shadow host có một điểm cần đọc cẩn thận: khi sự kiện từ bên trong đi qua ranh giới với `composed: true`, host có thể được xử lý như mục tiêu đã điều chỉnh và thấy `AT_TARGET`. Không suy từ dòng chữ “listener bubble” trong logger rằng `eventPhase` nhất thiết phải bằng `3`.

Trong bài, logger ghi riêng **loại đăng ký** và **pha thực tế**. Cách đặt tên này giữ được thông tin khi dự đoán của người học sai.

## 3. bubbles và composed là hai lựa chọn độc lập

`bubbles` liên quan đến lượt nổi bọt dọc đường truyền. `composed` liên quan đến khả năng đường truyền đi qua một ranh giới shadow trong điều kiện của sự kiện. Không dùng hai từ này thay thế cho nhau. [MDN: composed](https://developer.mozilla.org/en-US/docs/Web/API/Event/composed).

Bảng dưới áp dụng cho **một custom event phát từ nút nội bộ**, một shadow root, host nối vào document; không listener nào gọi phương thức chặn truyền, không có `relatedTarget`, không sửa cây trong lúc dispatch:

| bubbles | composed | Cần dự kiến điều gì? |
| --- | --- | --- |
| `false` | `false` | Có capture trong shadow tree và listener tại nút; không đi ra host/trang. |
| `true` | `false` | Có thêm bubble trong shadow tree; vẫn không đi ra host/trang. |
| `false` | `true` | Document có thể thấy ở capture; host được xử lý như mục tiêu đã điều chỉnh. Không có bubble trên các tổ tiên thông thường. |
| `true` | `true` | Có capture và bubble ra bên ngoài, cùng việc điều chỉnh target qua ranh giới. |

Hàng thứ ba bác bỏ hai cách nhớ thường gặp: “không bubble thì document không bao giờ thấy” và “muốn vượt shadow root bắt buộc cả hai cờ đều true”. Trên host, cả listener capture và listener không-capture có thể được gọi ở pha tại mục tiêu trong trường hợp này. Trong shadow tree, listener không-capture trên root không vì thế mà được hưởng bubble khi `bubbles` là false. [WHATWG DOM: dispatch](https://dom.spec.whatwg.org/#concept-event-dispatch).

Bảng không phải quy tắc cho mọi vị trí phát. Một sự kiện phát **ngay trên host ở light DOM của document** không phải đi từ nội bộ xuyên qua root của chính host. Với `bubbles: true, composed: false`, nó vẫn có thể nổi bọt tới document. Nếu host nằm bên trong shadow root của component khác, ranh giới bao ngoài ấy lại cần được xét.

Các cờ của `new CustomEvent()` không nên được đoán theo tên sự kiện. Hãy khai báo rõ ý định. Việc đặt tên một sự kiện tổng hợp là `click` không làm nó có mọi hành vi của kích hoạt thật. Trong phòng thực hành, ta dùng tên riêng để không lẫn sự kiện đo đạc với thao tác nút HTML.

## 4. composedPath là ảnh quan sát của một lần dispatch

### 4.1. Không phải parentNode, không phải lịch sử handler

Trong listener, `composedPath()` cho một mảng đường truyền theo quy tắc sự kiện và khả năng nhìn thấy của người quan sát. Đây không phải kết quả nối lặp `parentNode`, cũng không phải danh sách “những handler đã chạy xong”. Một đối tượng nằm trên path chưa chứng minh có listener đăng ký ở đó. [MDN: composedPath](https://developer.mozilla.org/en-US/docs/Web/API/Event/composedPath).

Đối với sự kiện từ nút trong root `open`, listener bên ngoài có thể nhìn thấy nút nội bộ và shadow root trong path dù `target` của nó đã là host. Đối với root `closed`, listener bên ngoài không được cung cấp phần nội bộ bị ẩn; listener bên trong vẫn có góc quan sát nội bộ của nó. Đừng nói “closed luôn làm path bắt đầu từ host” mà bỏ qua **listener nào đang đọc**.

`composedPath()[0]` vì vậy không phải một API công khai bền vững cho “nút thực bên trong mọi component”. Đổi cách đóng gói có thể đổi kết quả quan sát; component cũng có thể thay một nút bằng cấu trúc khác mà không đổi tác vụ.

### 4.2. Slot làm lộ sự khác biệt giữa sở hữu và đường truyền

Nút light DOM được gán vào slot vẫn là node do trang sở hữu. Đường truyền của sự kiện trên nút ấy có thể đi qua slot và shadow root mà không làm nút trở thành con DOM nội bộ. Vì điểm bắt đầu thuộc light DOM, đừng áp dụng máy móc hàng “nút nội bộ, composed false” trong bảng trước cho nó. Phòng thực hành có riêng một nút light DOM để thấy khác biệt này. [WHATWG DOM: dựng đường truyền qua slottable](https://dom.spec.whatwg.org/#concept-event-dispatch).

Các nút, slot, root và host cũng không tạo ra một “cây tiếp cận” để ta suy ra trình đọc màn hình sẽ nói gì. Log sự kiện trả lời về dispatch. Thử bàn phím và công nghệ hỗ trợ là lớp bằng chứng khác.

### 4.3. Chụp chuỗi, không giữ cả hệ node

Sau `dispatchEvent()` kết thúc, `currentTarget` được dọn về null và đường truyền nội bộ của sự kiện được dọn. Muốn xem lại, hãy chụp các trường và đổi các node thành nhãn **ngay trong listener**. [WHATWG DOM: kết thúc dispatch](https://dom.spec.whatwg.org/#concept-event-dispatch).

Ví dụ logger nên lưu chuỗi `open-inner`, không giữ một mảng tham chiếu node suốt đời ứng dụng. Trace trong bài có dung lượng hữu hạn, chỉ chứa dữ liệu hư cấu và không ghi nội dung người dùng.

## 5. Thiết kế sự kiện công khai trước khi viết logger

Hãy tách hai giao diện học tập:

| Tên sự kiện | Vai trò trong lab | Vị trí phát | Hợp đồng |
| --- | --- | --- | --- |
| `bp-probe` | Đo đường truyền | Nút nội bộ hoặc nút light DOM | Bốn tổ hợp cờ, chỉ dùng trong lab. |
| `bp-recorded` | Thông báo tác vụ đã ghi nhận | Host | `bubbles: true`, `composed: true`, detail gồm các giá trị đơn giản. |

Trang thật nên tích hợp bằng sự kiện có nghĩa như `bp-recorded`, không bằng đường đi của `click` trên một ID nội bộ. Public event công bố kết quả mà component muốn bên ngoài dùng; diagnostic probe giúp ta học nền tảng, không mặc nhiên là API sản phẩm.

Trong thiết kế này, detail không chứa nút, shadow root hay đối tượng trạng thái có thể sửa trực tiếp. Snapshot có `panel` và `count` của đúng lần ghi nhận. Không coi cờ `composed` là sự đồng ý chia sẻ mọi dữ liệu; chỉ đưa dữ liệu cần cho hợp đồng.

Closed root không phải cơ chế phân quyền. Nó không thay thế kiểm soát dữ liệu, quyền thực hiện tác vụ hay kiểm tra phía dịch vụ. Bài chỉ khảo sát cách đóng gói giao diện, không dùng ví dụ vượt ranh giới bảo vệ.

### Luồng quyết định để đọc một lượt probe

Sơ đồ tổ chức câu hỏi cho đúng giới hạn lab, không mô phỏng đầy đủ thuật toán dispatch. Nhánh light DOM phải được xét riêng trước khi dùng bảng cờ của nguồn nội bộ.

```mermaid
flowchart TD
  A["Chọn nguồn phát và chụp cấu hình"] --> B{"Nguồn nằm ở đâu?"}
  B -->|"Nút nội bộ"| C{"composed có bật?"}
  C -->|"Không"| D["Đối chiếu listener trong root"]
  C -->|"Có"| E["Xét cả observer ngoài và host"]
  B -->|"Nút light được gán slot"| F["Giữ phân biệt cây sở hữu và đường qua slot"]
  B -->|"Public event từ host"| G["Đọc schema tác vụ của host"]
  E --> H{"Đang đọc loại đăng ký nào?"}
  D --> H
  F --> H
  G --> H
  H -->|"Capture"| I["Ghi vị trí, target và pha thực tế"]
  H -->|"Không capture"| J["Xét bubbles và trường hợp tại mục tiêu"]
  J --> I
  I --> K["Chụp path thành nhãn trong listener"]
  K --> L["Đối chiếu góc nhìn open hoặc closed"]
  L --> M["Ghi giới hạn và kết quả sau dispatch"]
  M --> N["Chạy riêng native, bàn phím và AT nếu có môi trường"]
```

## 6. Ví dụ hoàn chỉnh: hai panel và các góc quan sát

### 6.1. Dữ kiện, đầu vào và giới hạn

Lưu toàn bộ khối sau thành `shadow-events.html`, mở bằng trình duyệt có Shadow DOM, `CustomEvent`, `composedPath()` và `AbortController` cho listener. Không cần cài package. Đây là trang demo dùng một lần; không chép script hai lần vào cùng document.

Trang có:

- Hai panel, lần lượt dùng root `open` và `closed`.
- Mỗi panel có một nút nội bộ phát probe, một nút nội bộ ghi nhận và một nút light DOM được gán vào slot.
- Hai checkbox của probe; mặc định cả bubbles và composed đều true.
- Listener capture/không-capture ở document, host, root và từng nút nguồn.
- Một trace tối đa 120 dòng và một thông báo ngắn sau mỗi lượt.

Trang không thay đổi host, root, slot hay tổ tiên của nguồn probe trong lúc probe đang truyền; logger chỉ thay nội dung vùng trace ở nhánh khác. Lab không chặn sự kiện và không có nested root. Các giới hạn cố ý giúp so sánh bốn tổ hợp cờ. Những thay đổi ngoài phạm vi phải được kiểm tra lại, không lấy bảng trace này làm bằng chứng sẵn có.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng quan sát sự kiện qua Shadow DOM</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; margin: auto; padding: 1rem; max-width: 75rem; color: #182b3a; }
    fieldset, .panel { border: 2px solid #63798a; border-radius: .5rem; padding: 1rem; margin: 1rem 0; }
    .panels { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 25rem), 1fr)); gap: 1rem; }
    button { font: inherit; padding: .4rem .75rem; margin: .25rem; }
    :focus-visible { outline: 3px solid #9b3f00; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; max-height: 32rem; overflow: auto; padding: 1rem; background: #edf3f7; border: 1px solid #63798a; }
    #status { min-height: 1.6em; }
  </style>
</head>
<body>
  <h1>Quan sát retargeting và đường truyền</h1>
  <p>Chọn cờ, rồi kích hoạt một nút probe. Mỗi lượt thay trace cũ.
     Nút Ghi nhận luôn dùng hợp đồng sự kiện riêng, không lấy cờ probe.</p>
  <fieldset>
    <legend>Cấu hình bp-probe</legend>
    <label><input id="bubbles" type="checkbox" checked> bubbles</label>
    <label><input id="composed" type="checkbox" checked> composed</label>
  </fieldset>
  <div class="panels">
    <div id="open-host" class="panel">
      <button id="open-light" slot="action" type="button">Probe từ light DOM của panel open</button>
    </div>
    <div id="closed-host" class="panel">
      <button id="closed-light" slot="action" type="button">Probe từ light DOM của panel closed</button>
    </div>
  </div>
  <p id="status" role="status">Chưa có lượt quan sát.</p>
  <h2 id="trace-title">Trace gần nhất</h2>
  <p>registration nói về loại listener; phase là pha thực tế tại lượt gọi.
     Bảng trace không tự đọc từng dòng qua live region.</p>
  <button id="clear" type="button">Xóa trace</button>
  <button id="stop" type="button">Kết thúc lab</button>
  <pre id="trace" tabindex="0" aria-labelledby="trace-title">Chưa có dữ liệu.</pre>
  <script>
  (() => {
    "use strict";
    const status = document.getElementById("status");
    const trace = document.getElementById("trace");
    const bubblesInput = document.getElementById("bubbles");
    const composedInput = document.getElementById("composed");
    const clearButton = document.getElementById("clear");
    const stopButton = document.getElementById("stop");
    const supported = typeof Element.prototype.attachShadow === "function"
      && typeof Event.prototype.composedPath === "function"
      && typeof CustomEvent === "function"
      && typeof AbortController === "function";
    if (!supported) {
      status.textContent = "Môi trường thiếu API cần cho lab; chưa chạy thí nghiệm.";
      for (const button of document.querySelectorAll("button")) button.disabled = true;
      return;
    }
    const controller = new AbortController();
    const options = { signal: controller.signal };
    const labels = new WeakMap();
    const eventTypes = ["bp-probe", "bp-recorded"];
    const panels = [];
    let lines = [];
    let turn = 0;
    let stopped = false;

    function labelOf(value) {
      if (value === window) return "window";
      if (value === document) return "document";
      if (value === null) return "null";
      if (labels.has(value)) return labels.get(value);
      if (value instanceof Element) {
        return value.id ? `${value.localName}#${value.id}` : value.localName;
      }
      return "other-target";
    }
    function appendLine(value) {
      lines.push(typeof value === "string" ? value : JSON.stringify(value));
      if (lines.length > 120) lines.shift();
      trace.textContent = lines.join("\n");
    }
    function begin(kind, mode, origin) {
      lines = [];
      turn += 1;
      appendLine({ turn, kind, panel: mode, origin });
    }
    function snapshot(event, registration) {
      return Object.freeze({
        registration,
        type: event.type,
        target: labelOf(event.target),
        currentTarget: labelOf(event.currentTarget),
        phase: event.eventPhase,
        bubbles: event.bubbles,
        composed: event.composed,
        trusted: event.isTrusted,
        path: Object.freeze(event.composedPath().map(labelOf))
      });
    }
    function observe(target, name) {
      for (const type of eventTypes) {
        for (const capture of [true, false]) {
          target.addEventListener(type, event => {
            if (event.detail?.lab !== "shadow-events") return;
            appendLine(snapshot(event, `${name}:${capture ? "capture" : "noncapture"}`));
          }, { ...options, capture });
        }
      }
    }
    function fireProbe(source, mode, origin) {
      if (stopped) return;
      begin("probe", mode, origin);
      const event = new CustomEvent("bp-probe", {
        bubbles: bubblesInput.checked,
        composed: composedInput.checked,
        cancelable: false,
        detail: Object.freeze({ lab: "shadow-events", panel: mode, origin })
      });
      const notCanceled = source.dispatchEvent(event);
      appendLine({ afterDispatch: true, currentTarget: labelOf(event.currentTarget),
        pathLength: event.composedPath().length, notCanceled });
      status.textContent = `Lượt ${turn}: đã ghi probe từ ${origin} của panel ${mode}.`;
    }
    function makePanel(mode) {
      const host = document.getElementById(`${mode}-host`);
      const light = document.getElementById(`${mode}-light`);
      const root = host.attachShadow({ mode });
      labels.set(root, `shadow-root(${mode})`);
      const style = document.createElement("style");
      style.textContent = `
        :host { display: block; }
        button { font: inherit; margin: .25rem; padding: .4rem .75rem; }
        button:focus-visible, ::slotted(button:focus-visible) {
          outline: 3px solid #9b3f00; outline-offset: 3px;
        }
        h2 { margin-top: 0; }
      `;
      const title = document.createElement("h2");
      title.textContent = `Panel ${mode}`;
      const hint = document.createElement("p");
      hint.textContent = "Hai nút đầu do panel tạo; nút cuối do trang cung cấp qua slot.";
      const internal = document.createElement("button");
      internal.type = "button";
      internal.id = `${mode}-inner`;
      internal.textContent = `Probe từ nội bộ panel ${mode}`;
      const record = document.createElement("button");
      record.type = "button";
      record.id = `${mode}-record`;
      record.textContent = `Ghi nhận tại panel ${mode}`;
      const countText = document.createElement("p");
      countText.textContent = "Đã ghi nhận: 0";
      const slot = document.createElement("slot");
      slot.name = "action";
      root.append(style, title, hint, internal, record, countText, slot);
      let count = 0;
      observe(host, `${mode}-host`);
      observe(root, `${mode}-root`);
      observe(internal, `${mode}-inner`);
      observe(light, `${mode}-light`);
      internal.addEventListener("click", () => fireProbe(internal, mode, "internal"), options);
      light.addEventListener("click", () => fireProbe(light, mode, "light"), options);
      record.addEventListener("click", () => {
        if (stopped) return;
        begin("record", mode, "host");
        count += 1;
        countText.textContent = `Đã ghi nhận: ${count}`;
        host.dispatchEvent(new CustomEvent("bp-recorded", {
          bubbles: true,
          composed: true,
          cancelable: false,
          detail: Object.freeze({ lab: "shadow-events", panel: mode, count })
        }));
        status.textContent = `Lượt ${turn}: panel ${mode} đã ghi nhận ${count} lần.`;
      }, options);
      return Object.freeze({
        stop() {
          internal.disabled = true;
          record.disabled = true;
          light.disabled = true;
        }
      });
    }
    observe(document, "document");
    panels.push(makePanel("open"), makePanel("closed"));
    clearButton.addEventListener("click", () => {
      lines = [];
      trace.textContent = "Chưa có dữ liệu.";
      status.textContent = "Đã xóa trace; số ghi nhận và cấu hình không đổi.";
    }, options);
    stopButton.addEventListener("click", () => {
      stopped = true;
      controller.abort();
      for (const panel of panels) panel.stop();
      bubblesInput.disabled = true;
      composedInput.disabled = true;
      clearButton.disabled = true;
      stopButton.disabled = true;
      status.textContent = "Lab đã kết thúc; tải lại trang để chạy mới.";
      status.tabIndex = -1;
      status.focus();
    }, options);
  })();
  </script>
</body>
</html>
```

### 6.2. Cách đọc đầu ra

Một dòng đăng ký `document:capture` là listener trên document ở capture. Dòng `target` mô tả góc nhìn của listener ấy; `currentTarget` xác nhận địa điểm; `path` là mảng nhãn được chụp lúc gọi. `trusted: false` là bình thường cho hai loại custom event do script của lab dispatch, dù người học dùng bàn phím thật để kích hoạt nút.

Dòng `afterDispatch` không phải listener. Nó được thêm sau khi `dispatchEvent()` trả về. Ở đó, `currentTarget` cần là `null`, `pathLength` là `0`. `notCanceled` không phải “đã lưu thành công”; đây chỉ là giá trị trả về của dispatch, và probe của lab vốn không cancelable. [MDN: dispatchEvent](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent).

Logger không lưu sự kiện `click` nền tảng. Một lần kích hoạt nút có thể dẫn tới custom probe, nhưng trace chỉ ghi probe. Vì vậy, đừng xem danh sách này là toàn bộ sự kiện bàn phím/con trỏ của một thao tác.

### 6.3. Vì sao giữ root trong closure?

`makePanel()` nhận quyền tạo và quản lý root của chính panel. Không cần đi tìm root qua `host.shadowRoot` trong từng handler, và logic của panel không đổi chỉ vì chọn mode closed. Bên ngoài chỉ nhận một hàm dừng đã giới hạn.

Đây là quyết định về quyền sở hữu mã trong demo, không phải một phép thử bảo mật. Closure giữ root để công việc của panel hoạt động, không nhằm minh họa cách truy cập root không thuộc quyền quản lý.

### 6.4. Vì sao tạo snapshot ngay trong listener?

Nếu logger ghi đối tượng Event trực tiếp ra một công cụ xem có cách hiển thị lười, dữ liệu thấy về sau dễ không còn đại diện thời điểm gọi. Demo chuyển target/path thành nhãn và tạo record đơn giản trước khi trả khỏi listener. Nó cũng không giữ các node nội bộ để làm lịch sử dài hạn.

Trace bị giới hạn 120 dòng để một trang học nhỏ không tăng dữ liệu vô hạn. Mỗi probe bắt đầu lượt mới, làm rõ cặp cấu hình/đầu ra. Điều này là lựa chọn của lab; một công cụ ghi nhiều lượt thật cần thêm ID phiên và chính sách xóa rõ hơn.

### 6.5. Vì sao sự kiện ghi nhận phát trên host?

Nút nội bộ chỉ là một cách nhập. Trang cần biết panel đã ghi nhận bao nhiêu, không cần biết ID của nút. `bp-recorded` được phát tại host sau khi trạng thái đã đổi, với snapshot `{ panel, count }` cộng nhãn phân loại của lab.

Sự kiện ấy không dùng các checkbox probe. Nếu bạn tắt cả hai checkbox rồi bấm Ghi nhận, contract công khai vẫn không đổi. Một tùy chọn đo đạc không được âm thầm làm gãy giao tiếp tác vụ.

Nếu một sản phẩm muốn có bước phủ quyết trước khi cập nhật, nó cần một hợp đồng “đề xuất” riêng, có thời điểm và `cancelable` rõ ràng. Không biến sự kiện “đã ghi nhận” thành cơ chế xin phép sau khi trạng thái đã đổi.

## 7. Đối chiếu từng ca, không chỉ nhìn một dòng target

Các kết quả dưới là **dự kiến theo cấu trúc lab và mô hình chuẩn**, không phải báo cáo đã chạy trên trình duyệt hay trình đọc màn hình. Cần tự ghi quan sát ở môi trường thử.

### 7.1. Probe nội bộ, bubbles=true và composed=true

Với panel open, nhóm listener được quan sát theo thứ tự sau; lab không đặt listener trên `html`, `body` hay `window`, dù các đối tượng ấy có thể nằm trong path:

1. document capture;
2. host capture, pha tại mục tiêu đã điều chỉnh;
3. root capture;
4. nút nguồn capture rồi không-capture, đều tại mục tiêu;
5. root không-capture ở bubble;
6. host không-capture, pha tại mục tiêu đã điều chỉnh;
7. document không-capture ở bubble.

Document thấy target là `div#open-host`; root và nút nguồn thấy `button#open-inner`. Document có thể thấy các nhãn nút/root nội bộ trong path của open.

Lặp ở panel closed. Các vị trí listener vẫn phục vụ cùng thí nghiệm, nhưng document/host không thấy đoạn path nội bộ closed. Listener root/nút do panel quản lý vẫn thấy đoạn bên trong phù hợp góc quan sát của nó. Không so riêng `path.length` mà bỏ qua danh sách nhãn.

### 7.2. Probe nội bộ, bubbles=false và composed=true

Document capture vẫn là dòng cần tìm. Root capture và listener tại nút vẫn có mặt. Không có dòng root không-capture ở bubble hay document không-capture ở bubble. Host là trường hợp đặc biệt có thể được gọi ở `AT_TARGET` cho hai loại đăng ký.

Đây là ca quan trọng nhất để phát hiện một bài kiểm tra chỉ dùng listener document không-capture. Nếu bài kiểm tra ấy thấy “không có sự kiện”, kết luận đúng hẹp là **listener đang dùng không được gọi**, không phải “sự kiện chưa từng đến ngoài root”.

### 7.3. Probe nội bộ với composed=false

Khi bubbles false, xem root capture và listener tại nút. Khi bubbles true, có thêm root bubble. Hai trường hợp không đưa probe nội bộ tới host/document trong cấu trúc lab.

Đừng đổi mode closed sang open để chữa nhầm lỗi cờ. Mode open không tự bật composed cho custom event.

### 7.4. Probe từ nút light DOM

Giữ `bubbles: true`, tắt composed, rồi kích hoạt nút được trang truyền vào slot. Nút là light child của host; trace có thể đi qua slot/root và vẫn tới document. Document nhìn thấy nút light ấy làm target, không thay nó bằng host chỉ vì nó được trình bày ở vị trí slot.

Với panel closed, phần nội bộ của path vẫn bị lọc ở góc nhìn ngoài, còn nút light do trang sở hữu không trở thành một node nội bộ closed. Đây là lý do bảng điều kiện phải ghi rõ **origin là internal hay light**.

### 7.5. Public event từ host

Bấm Ghi nhận ở một panel. `bp-recorded` bắt đầu tại host. Các observer trên root/nút không nằm trên đường tổ tiên của một dispatch bắt đầu từ host, nên không vì host có root mà tự nhận public event ấy.

Document đọc target là host và detail là snapshot tác vụ. Component không phải phát lại `click`, không gửi ID của nút, không dùng path để tìm bộ đếm.

| Nhánh của lab | Điều cần giữ bất biến | Điều không được suy ra |
| --- | --- | --- |
| Chuyển checkbox probe | Chỉ các probe tiếp theo đổi cờ | Public event cũng đổi theo. |
| Đổi open sang closed | Tác vụ ghi nhận vẫn cùng contract | Mọi listener sẽ có cùng path. |
| Probe tại light button | Node vẫn thuộc light DOM | Hễ có slot là target bị thay bằng host. |
| Bấm Xóa trace | Xóa log, không xóa số ghi nhận | Component vừa được khởi tạo lại. |
| Bấm Kết thúc lab | Listener bị gỡ theo signal, nguồn nút bị disabled | Browser đã chứng minh không còn mọi tham chiếu bộ nhớ. |

## 8. Delegation: chọn bề mặt mình thật sự sở hữu

### 8.1. Bên trong component

Nếu root chứa nhiều nút nội bộ, component có thể delegation ở root trên những node nó sở hữu. Khi các thành phần con cũng có shadow root, `event.target.closest()` không tự trở thành phép đi xuyên mọi cây. Xác định rõ một handler muốn xử lý nút trực tiếp của mình hay muốn nghe sự kiện có nghĩa từ thành phần con.

Không sửa bằng cách lấy phần tử đầu tiên của `composedPath()` rồi đoán class nội bộ của một component khác. Cách đó biến chi tiết hiển thị thành dependency của logic tác vụ.

### 8.2. Ở trang tích hợp

Với contract của lab, trang không cần biết open/closed:

```js
// Đoạn tích hợp minh họa; đặt trong một trang có host của chính trang đó.
const host = document.getElementById("open-host");
host.addEventListener("bp-recorded", event => {
  if (event.target !== host) return;
  const detail = event.detail;
  if (!detail || detail.panel !== "open"
      || !Number.isSafeInteger(detail.count) || detail.count < 0) return;
  console.log(`Panel open báo số lần: ${detail.count}`);
});
```

Kiểm tra ở đây giúp code tích hợp không xử lý nhầm schema. Nó không làm custom event trở thành bằng chứng quyền truy cập, cũng không thay thế nguồn dữ liệu đáng tin cho một tác vụ thực sự có hậu quả.

`event.target === host` phù hợp chính cấu trúc và hợp đồng này: event phát trên host, listener gắn trực tiếp ở host, không có public event cùng tên từ một component lồng nhau được chủ đích hỗ trợ. Với cây lồng nhau, cần thiết kế lại cách nhận diện nguồn ở API công khai thay vì chép kiểm tra một cách mù quáng.

### 8.3. Đừng gắn nghĩa nghiệp vụ vào số thứ tự path

Chọn “phần tử thứ ba là card” rất dễ gãy khi thêm một wrapper hoặc slot. Path thích hợp để chẩn đoán một lần dispatch và để giải quyết những trường hợp đã có quyền sở hữu rõ; nó không thay cho tài liệu API. Khi cần định danh bài học, gửi một khóa bài học đã công bố trong detail, không gửi tham chiếu nút hoặc vị trí của nó trên path.

## 9. Tách chặn truyền, hủy mặc định và xử lý bất đồng bộ

`stopPropagation()` can thiệp việc đi tiếp của sự kiện, không tự hủy hành vi mặc định. `stopImmediatePropagation()` còn ảnh hưởng listener tiếp theo trên cùng đối tượng. Không dùng chúng để che một public event thiết kế sai; một logger capture đã chạy trước vẫn đã quan sát lượt của nó. [MDN: stopPropagation](https://developer.mozilla.org/en-US/docs/Web/API/Event/stopPropagation).

`preventDefault()` chỉ có tác dụng hủy khi sự kiện/cách lắng nghe cho phép; nó không thay thế chặn truyền. Probe trong lab có `cancelable: false`, nên không dùng giá trị `notCanceled` làm quyết định ghi dữ liệu. [MDN: preventDefault](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault).

`dispatchEvent()` gọi listener đồng bộ. Nếu một listener bắt đầu công việc async, Promise ấy không biến dispatch thành một bước chờ hoàn tất tác vụ. Một API cần chờ xác thực hoặc lưu dữ liệu nên có method trả Promise hoặc một máy trạng thái rõ, không dựa vào `await dispatchEvent(...)`. [MDN: dispatchEvent](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent).

Trong lab không có xử lý async và không chặn truyền: điều này làm trace dễ giải thích. Nếu thêm các cơ chế đó trong bài luyện tập, hãy ghi rõ listener nào can thiệp và tại thời điểm nào; đừng so trace mới với kỳ vọng cũ mà không cập nhật điều kiện.

## 10. Kiểm thử bằng đúng lớp bằng chứng

### 10.1. Kiểm tra mã và helper

Có thể kiểm tra cú pháp script, ID duy nhất, các nhãn `slot`, cấu hình event, hàm giới hạn trace, dữ liệu snapshot và việc gỡ listener bằng signal. Dùng đối tượng Event giả để thử `snapshot()` chỉ chứng minh phép đọc/biến đổi dữ liệu của helper trên fixture ấy.

Một mock trả mảng `[button, root, host]` không chứng minh trình duyệt thật sẽ dựng path như vậy. Tự gọi listener theo thứ tự dự kiến cũng không phải thử native retargeting. Ghi kết quả “helper PASS trên fixture”, không ghi “Shadow DOM PASS”.

### 10.2. Kế hoạch trình duyệt thật

Các ca dưới là kế hoạch chạy thủ công, chưa phải kết quả đã quan sát:

| Ca | Thiết lập và hành động | Điều phải ghi |
| --- | --- | --- |
| 1 | Open/internal, bật cả hai cờ | Tập listener, target trong/ngoài, thứ tự path. |
| 2 | Closed/internal, bật cả hai cờ | So path ở root và document; phần nào bị lọc. |
| 3 | Open/internal, bubbles=false/composed=true | Document capture có; document bubble không; pha trên host. |
| 4 | Closed/internal, cùng cờ ca 3 | Giữ phân biệt loại đăng ký và phase, không đoán từ mode. |
| 5 | Internal, bubbles=true/composed=false | Root bubble có, document không; kiểm tra cả hai panel. |
| 6 | Internal, cả hai false | Root capture và target; không có root bubble. |
| 7 | Light, bubbles=true/composed=false | Document thấy target nút light; ghi path theo từng mode. |
| 8 | Light, bubbles=false/composed=false | So capture ở document với lượt không bubble; không áp bảng internal. |
| 9 | Tắt hai checkbox rồi bấm Ghi nhận | Public event giữ contract và số đếm độc lập giữa panel. |
| 10 | Đọc dòng afterDispatch | currentTarget null, pathLength 0; trace trước đó còn nguyên. |
| 11 | Xóa trace và ghi nhận thêm | Log được xóa; số lần ghi nhận không trở về 0. |
| 12 | Kết thúc lab rồi thử thao tác | Các nguồn không còn hoạt động; cần tải lại để khởi chạy mới. |

Ghi tên/phiên bản trình duyệt, hệ điều hành, bản tệp và thao tác. Nếu một ca lệch, chép **dòng cụ thể và điều kiện cờ**, không chỉ viết “composed không chạy”. Trước hết xem có vô tình bấm light button thay vì internal button hay không.

Để thử một thay đổi có lồng root hoặc thêm `relatedTarget`, tạo ca riêng với mô tả mới; không mở rộng kết luận của lab một root. Một host đặt trong shadow tree khác có góc nhìn document khác với host trực tiếp ở document.

### 10.3. Bàn phím và công nghệ hỗ trợ

Dùng Tab/Shift+Tab đi qua checkbox và các nút; thử Enter/Space theo hành vi điều khiển HTML. Kỳ vọng trải nghiệm là có tên rõ, focus nhìn thấy, không bị giữ trong panel, không cần con trỏ để hoàn thành ca. Trace giống nhau không tự chứng minh đường bàn phím đúng.

Với trình đọc màn hình, kiểm tra tên nút, thứ tự đọc, vùng status ngắn sau lượt và khả năng đọc trace theo nhu cầu. Không đặt toàn bộ trace vào live region: một probe có nhiều dòng chẩn đoán, không đáng đọc tự động từng dòng. Ghi tổ hợp browser/AT thực tế; nếu chưa có môi trường, đánh dấu chưa chạy. Lab không phải một đánh giá tuân thủ WCAG hoàn chỉnh.

## Lỗi thường gặp và cách sửa

| Lỗi hoặc giả định | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Chỉ bật bubbles cho event nội bộ | Document không nhận như mong muốn | Xét cả composed và vị trí phát. |
| Cho rằng bubbles=false làm biến mất capture | Bài kiểm tra bỏ sót dòng document capture | Đăng ký hai loại listener và ghi phase riêng. |
| Mode open nghĩa là target nội bộ ở mọi nơi | Delegation ngoài component tìm sai nút | Tôn trọng retargeting; dùng public event. |
| Closed luôn làm path bắt đầu từ host | Giải thích sai log của listener nội bộ | Ghi currentTarget của mỗi ảnh chụp. |
| composedPath là chuỗi parentNode | Không giải thích được slot/root trên path | Tách DOM ancestry và đường dispatch. |
| Áp ma trận internal cho light button | Tưởng composed=false bị lỗi | Ghi origin và quyền sở hữu node. |
| Đọc currentTarget sau một lần chờ | Giá trị null làm debug khó hiểu | Chụp nhãn đồng bộ trong listener. |
| Lưu cả Event/node vô hạn để xem lại | Log nặng và phụ thuộc đối tượng sống | Lưu record tối thiểu, có giới hạn. |
| Dùng path index như API của component khác | Thêm wrapper làm gãy nghiệp vụ | Công bố schema detail và sự kiện có nghĩa. |
| Dùng stopPropagation thay cho preventDefault | Truyền bị chặn nhưng hành vi mặc định vẫn xảy ra | Chọn cơ chế theo mục đích, không trộn tên. |
| await dispatchEvent để chờ lưu | Code đi tiếp trước tác vụ async | Dùng method Promise hoặc luồng trạng thái được thiết kế. |
| Gọi mock path là kiểm thử trình duyệt | Báo cáo vượt quá bằng chứng | Tách helper/mocks, native dispatch, bàn phím và AT. |

## Bài thực hành

Làm từng bài trên một bản sao độc lập của tệp ngoại tuyến và dùng dữ liệu hư cấu. Ghi dự đoán trước khi thử; nếu chưa có trình duyệt hoặc AT, giữ cột quan sát là “chưa chạy”, không biến đáp án lý thuyết thành kết quả thực nghiệm.

### Bài 1: Bốn tổ hợp, hai loại đăng ký

**Đầu vào:** nút probe nội bộ panel open, host gắn trực tiếp vào document như lab; không chặn truyền hoặc sửa cây. Lần lượt chọn bốn cặp bubbles/composed.

**Đầu ra:** bảng bốn hàng với document capture, root noncapture, host noncapture, target tại document và phase của host khi nó được gọi. Mỗi ô vắng listener phải ghi “không có lượt đọc”; không gán target null cho một listener chưa chạy. Thêm một câu giải thích vì sao bubbles=false không đủ để dự đoán capture.

### Bài 2: So open và closed mà không đổi tác vụ

**Đầu vào:** bật cả hai cờ; mỗi panel dùng nguồn probe nội bộ. Sau đó tắt hai checkbox và bấm Ghi nhận một lần trên mỗi panel từ trạng thái mới tải.

**Đầu ra:** bốn bản dự đoán snapshot, tương ứng root/document của mỗi mode, nêu target, currentTarget và phần nội bộ có trong path. Thêm bảng schema public event: vị trí phát, cờ, panel, count; giải thích điều gì không đổi khi chọn closed. Không cần chép mọi tổ tiên HTML không có listener.

### Bài 3: Light DOM là nhánh riêng

**Đầu vào:** bubbles=true/composed=false, lần lượt kích hoạt internal và light button của từng panel, không di chuyển node.

**Đầu ra:** bảng bốn hàng ghi cây sở hữu nguồn, có/không có document capture, target ở document khi có lượt đọc và cách lọc phần nội bộ closed. Nêu vì sao cùng vị trí hiển thị trong panel chưa đủ để suy ra cùng đường truyền.

### Bài 4: Thêm log tổng hợp mà không giữ node

**Đầu vào:** giữ nguyên public event và hai cờ của lab. Chỉ bổ sung chẩn đoán cho bp-probe.

**Đầu ra:** một record tổng hợp sau mỗi probe có capture/noncapture/total; chỉ chứa số và chuỗi. Đếm từ record snapshot lúc listener chạy, reset ở đầu lượt mới và khi Xóa trace; không tính header, afterDispatch hay dòng tổng hợp, không chặn truyền. Bảng nghiệm thu phải phủ ít nhất: hai probe nối tiếp, Xóa trace, rồi một lần Ghi nhận không làm tăng bộ đếm probe. Tách loại đăng ký khỏi phase AT_TARGET.

### Bài 5: Viết bản báo lỗi tái hiện được

**Đầu vào:** câu báo mơ hồ “closed không phát event”; bạn chưa được cung cấp log hay môi trường của người báo.

**Đầu ra:** mẫu báo cáo có bản tệp, browser/hệ điều hành, nguồn internal/light/host, tên event, hai cờ, vị trí và loại listener, kỳ vọng, quan sát và phạm vi chưa chạy. Đề xuất hai ca độc lập giúp phân biệt lỗi cấu hình/quan sát với lỗi tác vụ. Không sửa mode hoặc điền kết quả tưởng tượng để khớp giả thuyết.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Theo các tiền đề của bài, bảng dự đoán là:

| bubbles | composed | document capture | root noncapture | host noncapture | target tại document | phase tại host khi có |
| --- | --- | --- | --- | --- | --- | --- |
| false | false | Không có lượt đọc | Không có lượt đọc | Không có lượt đọc | Không có lượt đọc | Không có lượt đọc |
| true | false | Không có lượt đọc | Có, pha 3 | Không có lượt đọc | Không có lượt đọc | Không có lượt đọc |
| false | true | Có, pha 1 | Không có lượt đọc | Có, pha 2 | div#open-host | 2 |
| true | true | Có, pha 1 | Có, pha 3 | Có, pha 2 | div#open-host | 2 |

Hai listener tại nút nguồn đều là lượt tại mục tiêu. Host có lượt tại mục tiêu đã điều chỉnh trong các hàng composed=true, nên noncapture tại host không đồng nghĩa bubble pha 3. Capture trên tổ tiên ngoài không đòi bubbles=true; bubbles chi phối lượt bubble thông thường, không xóa toàn bộ path. Bảng là dự đoán cho lab đơn giản, không phải kết quả đã chạy hay bảng chung cho relatedTarget/nested root.

### Đáp án bài 2

- Ở root open: target là button#open-inner, currentTarget là shadow-root(open); path có nút nội bộ/root cùng các tổ tiên ngoài.
- Ở document của panel open: target là div#open-host, currentTarget là document; path vẫn có thể chứa nút/root open. Target được điều chỉnh không buộc path mất phần nội bộ open.
- Ở root closed: target là button#closed-inner, currentTarget là shadow-root(closed); observer nội bộ vẫn đọc được phần path của nó.
- Ở document của panel closed: target là div#closed-host, currentTarget là document; path không liệt kê đoạn nút/root nội bộ closed.

Mỗi snapshot phải thuộc cùng loại đăng ký hoặc ghi rõ loại đang đối chiếu. Không lấy một dòng capture ở root so với afterDispatch ở document.

Public event bắt đầu trên host, tên bp-recorded, bubbles=true/composed=true/cancelable=false. Detail sau lần Ghi nhận đầu ở mỗi panel là lab="shadow-events", panel="open" hoặc "closed", count=1. Count độc lập theo panel; hai checkbox probe không chi phối public event. Trang dùng schema này thay vì tìm nút bên trong, nên đổi mode không buộc đổi code tích hợp. Closed vẫn không tạo bằng chứng phân quyền cho một tác vụ.

### Đáp án bài 3

| Panel và nguồn | Cây sở hữu nguồn | document capture | target tại document | Phần path cần chú ý |
| --- | --- | --- | --- | --- |
| Open/internal | Shadow tree open | Không có lượt đọc | Không có lượt đọc | Probe bị giới hạn trong root ở ca này |
| Closed/internal | Shadow tree closed | Không có lượt đọc | Không có lượt đọc | Cùng giới hạn composed=false cho nguồn nội bộ |
| Open/light | Light DOM của trang | Có | button#open-light | Có thể thấy đoạn slot/root open trên path |
| Closed/light | Light DOM của trang | Có | button#closed-light | Nút light vẫn hiện; đoạn nội bộ closed bị lọc bên ngoài |

Slot không chuyển parentNode hay quyền sở hữu nút light. Vì root của nguồn light không phải root nội bộ, quy tắc dừng cho nguồn nội bộ không được chép sang ca đó. Đây là lập luận theo cấu trúc và đặc tả; đánh dấu “chưa chạy” nếu chưa đối chiếu native.

### Đáp án bài 4

Một cách sửa hoàn chỉnh trong phạm vi IIFE của demo là dùng bộ đếm riêng sau đây. Đây là phần mở rộng ứng dụng, không mô phỏng thuật toán truyền của trình duyệt.

**A. Thêm trước hàm labelOf và trước khi gọi observe:**

```js
function createProbeCounter() {
  let capture = 0;
  let noncapture = 0;
  return Object.freeze({
    reset() {
      capture = 0;
      noncapture = 0;
    },
    accept(record) {
      if (record.type !== "bp-probe"
          || typeof record.registration !== "string") return;
      if (record.registration.endsWith(":capture")) capture += 1;
      else if (record.registration.endsWith(":noncapture")) noncapture += 1;
    },
    read() {
      return Object.freeze({
        kind: "probe-summary",
        capture,
        noncapture,
        total: capture + noncapture
      });
    }
  });
}
const probeCounter = createProbeCounter();
```

**B. Thay nguyên hàm begin bằng:**

```js
function begin(kind, mode, origin) {
  lines = [];
  probeCounter.reset();
  turn += 1;
  appendLine({ turn, kind, panel: mode, origin });
}
```

**C. Thay nguyên hàm observe bằng:**

```js
function observe(target, name) {
  for (const type of eventTypes) {
    for (const capture of [true, false]) {
      target.addEventListener(type, event => {
        if (event.detail?.lab !== "shadow-events") return;
        const record = snapshot(event,
          name + ":" + (capture ? "capture" : "noncapture"));
        probeCounter.accept(record);
        appendLine(record);
      }, { ...options, capture });
    }
  }
}
```

**D. Trong fireProbe, ngay sau appendLine của afterDispatch và trước dòng cập nhật status, thêm:**

```js
appendLine(probeCounter.read());
```

**E. Thay nguyên handler Xóa trace bằng:**

```js
clearButton.addEventListener("click", () => {
  lines = [];
  probeCounter.reset();
  trace.textContent = "Chưa có dữ liệu.";
  status.textContent = "Đã xóa trace; số ghi nhận và cấu hình không đổi.";
}, options);
```

Bộ đếm chỉ nhận record có type bp-probe và phân loại bằng registration; không đọc phase để đổi một host noncapture thành capture. Hậu tố ":capture" cũng không khớp ":noncapture". read trả object mới chỉ gồm chuỗi/số; không giữ Event, node hay path. begin reset cho cả lượt Ghi nhận để không hiển thị lại tổng probe cũ; record bp-recorded bị accept bỏ qua. Không thêm listener mới hay chặn truyền.

Các số dưới là **dự đoán** với đúng tập observer của lab, nguồn nội bộ, không đổi cây:

| Ca độc lập | capture | noncapture | total | Lý do |
| --- | --- | --- | --- | --- |
| bubbles=true/composed=true | 4 | 4 | 8 | Document, host, root và nguồn đều có hai loại đăng ký |
| Probe kế tiếp, bubbles=false/composed=true | 4 | 2 | 6 | Noncapture chỉ tại nguồn và host đã điều chỉnh |
| Xóa trace | 0 | 0 | 0 | Reset chẩn đoán không sửa số ghi nhận |
| Ghi nhận sau khi reset | 0 | 0 | 0 | Loại bp-recorded không thuộc bộ đếm probe |

Ở hai hàng probe, sau dispatch dòng tổng hợp được thêm một lần; không đưa chính nó trở lại accept. Trước khi công nhận chạy native, phải đếm record type bp-probe thực tế trong trace và so tổng; fixture do bạn cung cấp không chứng minh browser đã gọi đủ tám hoặc sáu listener.

### Đáp án bài 5

Một mẫu tối thiểu chưa chứa dữ liệu thực nghiệm có thể viết:

- Tệp: shadow-events.html theo bản đang rà soát; cần ghi hash/bản sửa khi tái hiện.
- Browser/phiên bản và hệ điều hành: người báo chưa cung cấp.
- Event cần khảo sát: bp-probe; không trộn với click hay bp-recorded.
- Nguồn: cần xác định internal, light hay host; panel closed.
- Ca A: internal, bubbles=true/composed=false, nghe document noncapture.
- Ca B: internal, bubbles=false/composed=true, đồng thời ghi document capture và noncapture.
- Kỳ vọng A: không có lượt document trong phạm vi cấu trúc lab.
- Kỳ vọng B: document capture có lượt, document noncapture không có lượt.
- Quan sát thực tế: chưa được cung cấp; cả hai ca chưa chạy trong báo cáo này.
- Kiểm tra tiền điều kiện: chưa bấm Kết thúc lab, listener đã đăng ký, bản tệp đúng, nguồn được kích hoạt đúng.
- Phạm vi còn thiếu: native dispatch và đường bàn phím; browser/AT chưa có tổ hợp để kiểm tra.

Hai ca tách giả thuyết “cờ giới hạn nguồn nội bộ” khỏi “chỉ nghe loại noncapture nên bỏ sót capture”. Nếu chỉ bp-recorded không tới được trang, phải lập ca khác trên public contract; không dùng ma trận probe để kết luận. Báo cáo phải bổ sung quan sát thật sau tái hiện trước khi gọi đó là lỗi nền tảng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một listener document có target là host nhưng composedPath vẫn chứa nút nội bộ open?
2. Hai listener cùng gắn trên host, một capture và một noncapture, có thể cùng báo phase 2 không? Vì sao tên đăng ký vẫn cần được giữ?
3. Một node nằm trong composedPath có chứng minh listener của node ấy đã chạy không? Điều gì xảy ra nếu đọc path sau dispatch?
4. Vì sao composed=false không đủ để dự đoán nguồn light được gán slot theo cùng bảng với nguồn nội bộ?
5. Giá trị true từ dispatchEvent của probe không cancelable có chứng minh tác vụ lưu thành công hoặc các Promise listener đã xong không?
6. Tại sao detail chứa panel/count phù hợp hơn một tham chiếu nút nội bộ cho trang tích hợp, và vì sao schema hợp lệ chưa phải bằng chứng phân quyền?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Target được điều chỉnh theo observer, còn path là danh sách đường dispatch có lọc theo góc nhìn. Open có thể cho observer ngoài thấy phần nội bộ trong path mà không biến node ấy thành target ngoài.
2. Có trong ca nguồn nội bộ composed=true của lab: host là mục tiêu đã điều chỉnh. Loại đăng ký trả lời cách listener được chọn; phase trả lời vị trí của lượt gọi, nên chúng không phải hai tên của cùng một trường.
3. Không. Path không phải lịch sử handler và node có thể không đăng ký listener. Sau dispatch, path được dọn rỗng và currentTarget về null; cần giữ snapshot chuỗi đã chụp trong lượt gọi nếu muốn xem lại.
4. Slot không đổi cây sở hữu nguồn. Nguồn light có quan hệ đường truyền qua slot nhưng vẫn nằm trong light DOM; phải xét vị trí phát chứ không chỉ vị trí vẽ ra màn hình.
5. Không. True chỉ là kết quả dispatch không bị hủy theo hợp đồng sự kiện; probe vốn không cho hủy. dispatch gọi listener đồng bộ nhưng không chờ Promise mà listener khởi động và không đại diện một dịch vụ lưu.
6. Snapshot tác vụ giảm phụ thuộc markup, giữ API dùng được khi thay cấu trúc/mode và tránh trao node sống. Kiểm tra schema chỉ bảo vệ giả định hình dạng dữ liệu của code tích hợp, không chứng minh nguồn hay quyền thực hiện một hành động có hậu quả.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi ca nêu rõ nguồn internal/light/host, tên event và vị trí host trong cây.
- [ ] Khai báo bubbles, composed và cancelable có chủ đích; không suy từ tên event.
- [ ] Logger ghi riêng registration, phase, target và currentTarget trong cùng lượt.
- [ ] Có ca bubbles=false/composed=true để phân biệt capture với bubble và host AT_TARGET.
- [ ] So sánh path open/closed theo cùng vị trí observer, không dựa mỗi path.length.
- [ ] Có ca slotted light DOM để không áp bảng nguồn nội bộ sai phạm vi.
- [ ] Snapshot chuyển node sang nhãn trong listener; trace hữu hạn và không giữ Event sống.
- [ ] Public event phát đúng thời điểm sau ghi nhận, schema chỉ chứa dữ liệu tối thiểu đã công bố.
- [ ] Checkbox probe, Xóa trace và Kết thúc lab không bị đánh đồng với API tác vụ hoặc bằng chứng bộ nhớ.
- [ ] Không dùng path index, mode closed hay isTrusted của custom event làm cơ chế phân quyền.
- [ ] Kiểm tra riêng cú pháp/helper, native dispatch, bàn phím và AT; thiếu môi trường phải ghi chưa chạy.
- [ ] Mỗi sai lệch có bản tệp, browser/hệ điều hành, cờ, nguồn, listener, kỳ vọng và quan sát tái hiện được.

## 11. Điều cần giữ lại

Một dòng event chỉ có nghĩa khi gắn với vị trí listener và vị trí phát. Retargeting không giống bubbling; composed không đồng nghĩa với bubbles; path không phải cây DOM hay lịch sử handler. Slot khiến mô hình “cứ qua root là một quy tắc duy nhất” không đủ.

Khi làm sản phẩm, dùng hiểu biết này để thiết kế API ít phụ thuộc nội bộ: trang nghe một sự kiện tác vụ có schema rõ, component tự xử lý nút và trạng thái của mình. Khi chẩn đoán, chụp dữ liệu trong listener và ghi đúng lớp bằng chứng. Một log fixture chính xác vẫn chưa phải một lượt kiểm thử native, bàn phím hoặc công nghệ hỗ trợ.

## Tài liệu tham khảo

- [WHATWG DOM: retargeting](https://dom.spec.whatwg.org/#retarget) và [dispatch](https://dom.spec.whatwg.org/#concept-event-dispatch): nguồn chuẩn để đối chiếu target đã điều chỉnh, dựng path, host và việc dọn sau dispatch.
- [MDN: composed](https://developer.mozilla.org/en-US/docs/Web/API/Event/composed): tra cờ đi qua ranh giới và trường hợp capture/host, không nhập nó làm một với bubbles.
- [MDN: composedPath](https://developer.mozilla.org/en-US/docs/Web/API/Event/composedPath): tra cách dùng và ví dụ góc quan sát open/closed.
- [MDN: currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget) và [eventPhase](https://developer.mozilla.org/en-US/docs/Web/API/Event/eventPhase): tra trường chẩn đoán ngay trong lượt listener.
- [MDN: CustomEvent constructor](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/CustomEvent) và [dispatchEvent](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent): tra cách tạo/phát sự kiện, detail, giá trị trả về và tính đồng bộ.
- [MDN: stopPropagation](https://developer.mozilla.org/en-US/docs/Web/API/Event/stopPropagation) và [preventDefault](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault): đối chiếu hai cơ chế can thiệp khác mục đích.
