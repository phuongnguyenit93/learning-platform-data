# Giai đoạn capture, target và bubble

> **Trọng tâm bài học:** Dự đoán thứ tự listener trong một lần phân phối bằng cách tách giai đoạn capture, xử lý tại đích và bubble. **Nguyên tắc cốt lõi:** Nhóm đăng ký của listener không đồng nghĩa giai đoạn đang báo; luôn đọc đường DOM, cờ của sự kiện và điểm dừng trước khi kết luận ai được gọi.

## Mục tiêu học tập

- Dự đoán thứ tự callback trên một cây DOM thường với đích phát được xác định.
- Phân biệt lựa chọn `capture` của listener với thuộc tính `bubbles` của Event.
- Đọc đúng `target`, `currentTarget` và `eventPhase` ngay trong callback.
- Kiểm chứng sự khác nhau giữa dừng lan truyền, dừng ngay và hủy hành động mặc định.
- Thiết kế nhật ký chụp dữ liệu đúng thời điểm, không gây thêm thay đổi trong lượt phân phối.
- Gỡ đúng các listener đã gắn và xác nhận demo không còn xử lý sau khi kết thúc.

Một lần bấm vào nút nằm trong thẻ bài học có thể làm nhiều listener chạy: listener của nút, của thẻ, của danh sách và của tài liệu. Đây không nhất thiết là bốn lần bấm. Có thể chỉ có một sự kiện đang được phân phối qua những đối tượng khác nhau.

Bài học này tập trung vào **thứ tự gọi listener trên một cây DOM thông thường**. Ta dùng sự kiện do mã tạo để thay đổi từng điều kiện một và kiểm chứng thứ tự, thay vì đoán từ hiệu ứng trên màn hình. Các ví dụ không gọi mạng, không gửi biểu mẫu, không lưu dữ liệu và không dùng Shadow DOM.

Bạn cần biết cách lấy phần tử, khai báo hàm và gọi `addEventListener()`. Sau bài, điều quan trọng không phải thuộc ba tên giai đoạn mà là dự đoán được **listener nào chạy, ở đâu, vì sao và listener nào không chạy**.

## 1. Bắt đầu bằng đường đi, không bắt đầu bằng tên hàm

Xét cây rút gọn:

```text
Document
└── phần tử #lab
    └── phần tử #panel
        └── phần tử #target
```

Khi mã gọi `target.dispatchEvent(event)`, `#target` là đích phát của lần này. Với cấu trúc trên, ta có thể nghe sự kiện ở cả bốn nơi. Mô hình quan sát gồm:

1. **Capture:** đi từ phía ngoài vào các tổ tiên gần đích hơn.
2. **Target:** xử lý tại đích.
3. **Bubble:** nếu sự kiện cho phép nổi bọt và chưa bị dừng, đi từ tổ tiên gần đích ra phía ngoài.

Đây là cùng một lần phân phối, không phải mỗi tổ tiên tự tạo lại sự kiện. `capture` là lựa chọn của **listener**; `bubbles` là thuộc tính của **sự kiện**. Hai thứ trả lời hai câu hỏi khác nhau. [MDN: eventPhase](https://developer.mozilla.org/en-US/docs/Web/API/Event/eventPhase), [MDN: bubbles](https://developer.mozilla.org/en-US/docs/Web/API/Event/bubbles)

Cây thật của ví dụ HTML còn có `body`, `html` và `Window`. Không thấy chúng trong nhật ký chỉ có nghĩa ví dụ không gắn listener ở những nơi ấy. **Danh sách các dòng log không phải toàn bộ đường đi.**

Không lấy thứ tự hiển thị hoặc vị trí CSS để suy ra thứ tự sự kiện. Một panel được vẽ chồng lên phần tử khác chưa chắc là tổ tiên DOM của phần tử đó. Với bài này, ta luôn biết chính xác cây và đích trước khi lập bảng dự đoán.

### Sơ đồ đọc lượt phân phối

Sơ đồ sau rút gọn đúng cây thử của bài, giả định **không gọi lệnh dừng**, không có Shadow DOM. `body`, `html` và `window` vẫn thuộc đường đi thật nhưng không có listener được gắn trong demo.

```mermaid
flowchart TD
    A["Tạo Event mới và phát tại target"] --> B["document C rồi lab C: phase 1"]
    B --> C["panel C rồi panel C-witness: phase 1"]
    C --> D["target C: phase 2"]
    D --> E["target N: vẫn phase 2"]
    E --> F{"bubbles là true?"}
    F -->|Có| G["panel N: phase 3"]
    G --> H["lab N rồi document N: phase 3"]
    H --> I["Kết thúc dispatch: phase 0, currentTarget null"]
    F -->|Không| I
```

Nếu thêm lệnh dừng, phải xét nó tại lượt gọi cụ thể; không chỉ xóa một nhánh theo tên node. Các ca dừng và witness ở phần 5 kiểm chứng phần này.

## 2. Chọn listener và đọc ba thuộc tính ngay trong callback

### 2.1. `capture` chọn nhóm listener

```javascript
panel.addEventListener("lesson:signal", onCapture, { capture: true });
panel.addEventListener("lesson:signal", onNonCapture, { capture: false });

function onCapture(event) {
  console.log("listener capture của panel", event.eventPhase);
}

function onNonCapture(event) {
  console.log("listener không-capture của panel", event.eventPhase);
}
```

Nếu bỏ tùy chọn, `capture` mặc định là `false`. Trên **tổ tiên**, listener capture xử lý ở lượt đi vào; listener không-capture xử lý ở lượt nổi bọt. Tại **chính đích**, cả hai nhóm đều có thể được gọi nhưng cùng báo `AT_TARGET`; nhóm capture của đích được xét trước nhóm không-capture. Vì vậy, gọi mọi listener không-capture là “đang ở bubble” sẽ dẫn đến cách đọc sai khi nó chạy tại đích. [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener), [WHATWG DOM: phân phối sự kiện](https://dom.spec.whatwg.org/#concept-event-dispatch)

Thứ tự đăng ký có ý nghĩa giữa các listener còn hợp lệ thuộc cùng lượt gọi trên cùng đối tượng. Nhưng nó không làm một listener bubble ở tổ tiên chạy trước capture ở phía ngoài. Cũng không làm nhóm không-capture tại đích chạy trước nhóm capture tại đích.

### 2.2. Đừng nhầm đích với nơi đang xử lý

| Thuộc tính | Câu hỏi nên đặt trong ví dụ DOM thường |
|---|---|
| `event.target` | Lần phát này nhắm đến đối tượng nào? |
| `event.currentTarget` | Listener hiện tại được gắn vào đối tượng nào? |
| `event.eventPhase` | Đang xử lý ở giai đoạn nào? |

Trong listener của `panel`, `currentTarget` là `panel`, nhưng `target` vẫn là `target` của ví dụ. Ta không di chuyển đích lên từng tổ tiên khi bubble.

`currentTarget` chỉ có ý nghĩa trong lúc callback đang được gọi. Nếu cần dùng về sau, chụp giá trị cần thiết ngay trong callback; đừng giữ Event rồi chờ đến một tác vụ sau mới đọc nó. [MDN: currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget)

```javascript
function rememberLocation(event) {
  const snapshot = {
    targetId: event.target instanceof Element ? event.target.id : "",
    listenerId: event.currentTarget instanceof Element
      ? event.currentTarget.id
      : "document",
    phase: event.eventPhase,
  };

  setTimeout(() => {
    console.log(snapshot);
  }, 0);
}
```

Đoạn trên lưu chuỗi và số, không dùng trạng thái phân phối đang thay đổi của Event làm bản ghi lịch sử. Nếu chương trình cần giữ một phần tử để cập nhật bất đồng bộ, ngoài việc chụp tham chiếu còn cần kiểm tra vòng đời thành phần; đó là bài toán khác với thứ tự capture/bubble.

### 2.3. Các mã `eventPhase`

| Hằng số | Giá trị | Ý nghĩa khi đọc log |
|---|---:|---|
| `Event.NONE` | 0 | Không đang ở một giai đoạn phân phối |
| `Event.CAPTURING_PHASE` | 1 | Đang ở lượt capture trên tổ tiên |
| `Event.AT_TARGET` | 2 | Đang xử lý tại đích |
| `Event.BUBBLING_PHASE` | 3 | Đang ở lượt bubble trên tổ tiên |

Tại đích, listener đăng ký capture và listener đăng ký không-capture đều báo `2`. Sau khi `dispatchEvent()` hoàn tất, `eventPhase` trở về `0`. Không dùng `eventPhase === 1` như điều kiện để nhận diện mọi listener đã đăng ký `{ capture: true }`. [MDN: eventPhase](https://developer.mozilla.org/en-US/docs/Web/API/Event/eventPhase)

## 3. Không bubble vẫn có thể đi qua capture và target

`new Event("lesson:signal")` mặc định không bubble. Khi muốn thử lượt nổi bọt, phải ghi rõ:

```javascript
const signal = new Event("lesson:signal", {
  bubbles: true,
  cancelable: true,
});

target.dispatchEvent(signal);
```

`cancelable` không bật bubble. Nó cho phép sự kiện được hủy hành động mặc định theo hợp đồng tương ứng; còn có đi qua listener không-capture ở tổ tiên hay không là câu hỏi của `bubbles`. Các tùy chọn mặc định của constructor không được suy từ tên sự kiện. [MDN: Event()](https://developer.mozilla.org/en-US/docs/Web/API/Event/Event)

Trong cây DOM thường, đổi `bubbles` thành `false` **không xóa lượt capture trên tổ tiên**, cũng không bỏ listener không-capture tại đích. Nó bỏ lượt bubble trên tổ tiên. Đây là một trong những phép thử quan trọng nhất của bài.

Thử độc lập đoạn sau trong một trang HTML đã có `body`. Khối `{ ... }` giữ tên biến của bài thử trong phạm vi riêng; đoạn mã tạo rồi tháo chính vùng thử của nó.

```javascript
{
  const parent = document.createElement("div");
  const child = document.createElement("button");
  child.type = "button";
  child.textContent = "Đích thử";
  parent.append(child);
  document.body.append(parent);

  const order = [];
  const type = "lesson:local-probe";

  // Cố tình đăng ký nhóm không-capture của đích trước.
  child.addEventListener(type, (event) => {
    order.push(`child N: ${event.eventPhase}`);
  });
  child.addEventListener(type, (event) => {
    order.push(`child C: ${event.eventPhase}`);
  }, { capture: true });

  parent.addEventListener(type, (event) => {
    order.push(`parent N: ${event.eventPhase}`);
  });
  parent.addEventListener(type, (event) => {
    order.push(`parent C: ${event.eventPhase}`);
  }, { capture: true });

  child.dispatchEvent(new Event(type, { bubbles: false }));
  console.log(order.join("\n"));
  parent.remove();
}
```

Dự đoán đầu ra của riêng các listener trong đoạn mã:

```text
parent C: 1
child C: 2
child N: 2
```

Không có `parent N`. `child C` vẫn trước `child N`, dù được đăng ký sau nó. Không dùng phép thử nhỏ này để kết luận mọi loại sự kiện của trình duyệt đều có cùng cờ mặc định; ở đây chính mã đã tạo một Event với cờ được biết rõ.

## 4. Ví dụ hoàn chỉnh: bảng theo dõi một lần phân phối

Tạo một tệp `index.html` với toàn bộ nội dung dưới đây, mở trong trình duyệt hiện đại. Chỉ dùng các nút **Phát một sự kiện** và **Gỡ bộ theo dõi**. Nút bên trong khung là đích của sự kiện `lesson:signal`, không phải nút điều khiển phát.

**Đầu ra để nghiệm thu:** Một trang HTML tự chứa, có điều khiển cho từng lượt và một nhật ký chỉ giữ kết quả lượt gần nhất. Các con số dưới đây là đầu ra của fixture cố định, không phải số liệu hiệu năng hay quy luật số listener của mọi trang.

| Dữ kiện / thao tác | Kết quả quan sát được |
| --- | --- |
| Tải trang, bubble bật, không can thiệp; bấm phát một lần | 9 callback; 4 dòng phase 1, 2 dòng phase 2, 3 dòng phase 3; footer báo accepted=true |
| Giữ cây và chọn bubble tắt, không can thiệp; phát lượt mới | 6 callback; vẫn có cả hai nhóm tại đích; không có listener N của tổ tiên |
| Bật bubble và chọn hủy tại target N; phát lượt mới | Vẫn 9 callback; từ target N trở đi defaultPrevented=true; footer accepted=false |
| Bấm Gỡ bộ theo dõi | Các điều khiển bị vô hiệu hóa, báo đã gỡ; nhật ký cũ được giữ để đọc, không phải một lượt phát mới |

**Biên cần thử riêng:** Khi bubble tắt, chế độ dừng tại panel N không tác động vì listener ấy không được gọi. Khi đã gỡ, muốn thử lại phải tải lại trang; không âm thầm gắn thêm một bộ listener lên bộ cũ. Hai biên này phân biệt “cấu hình handler” với “handler thực sự chạy” và “dữ liệu log còn” với “hành vi còn sống”.

Ta dùng sự kiện riêng để nhật ký không lẫn `click` của các ô chọn với sự kiện đang nghiên cứu. `dispatchEvent()` gọi các listener liên quan theo cách đồng bộ; dòng “sau dispatch” chỉ được thêm sau khi lượt gọi đó kết thúc. Điều này không có nghĩa nó chờ tất cả công việc bất đồng bộ mà listener có thể tự tạo. [MDN: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent)

### 4.1. Dữ kiện của bài thử

- Cây được gắn listener: `document → lab → panel → target`.
- Mỗi đối tượng có một listener capture, ký hiệu `C`, và một listener không-capture, ký hiệu `N`.
- `panel` có thêm một listener capture, ký hiệu `C-witness`, đăng ký sau listener `C` của nó.
- Mỗi lần phát tạo **một Event mới**, `cancelable: true`; ô chọn quyết định `bubbles`.
- Chế độ thử được chụp trước khi phát và không đổi trong một lượt phân phối.
- Tất cả listener chỉ ghi dữ liệu vào một mảng; giao diện được render sau dispatch.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát capture, target và bubble</title>
  <style>
    body {
      max-width: 58rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #18202a;
      background: #fff;
    }
    .controls { display: grid; gap: 0.75rem; margin-bottom: 1rem; }
    select, button { font: inherit; padding: 0.4rem; }
    #lab, #panel { border: 2px solid #576778; padding: 1rem; }
    #panel { margin-top: 0.75rem; }
    #target { margin-top: 0.5rem; }
    pre {
      min-height: 16rem;
      max-height: 32rem;
      overflow: auto;
      white-space: pre-wrap;
      border: 1px solid #576778;
      background: #f3f5f7;
      padding: 1rem;
    }
    :focus-visible { outline: 3px solid #005fcc; outline-offset: 3px; }
  </style>
</head>
<body>
  <h1>Một sự kiện, nhiều nơi xử lý</h1>
  <div class="controls">
    <label>
      <input id="bubbles" type="checkbox" checked>
      Sự kiện được phép bubble
    </label>
    <label for="mode">Chế độ của lượt kế tiếp</label>
    <select id="mode">
      <option value="none">Không can thiệp</option>
      <option value="panel-capture">stopPropagation tại panel C</option>
      <option value="panel-immediate">stopImmediatePropagation tại panel C</option>
      <option value="panel-bubble">stopPropagation tại panel N</option>
      <option value="target-capture">stopPropagation tại target C</option>
      <option value="cancel-target">preventDefault tại target N</option>
    </select>
    <div>
      <button id="send" type="button">Phát một sự kiện</button>
      <button id="dispose" type="button">Gỡ bộ theo dõi</button>
    </div>
  </div>

  <section id="lab" aria-label="Vùng tổ tiên ngoài">
    #lab
    <article id="panel" aria-label="Vùng tổ tiên gần đích">
      #panel<br>
      <button id="target" type="button">#target: đích phát cố định</button>
    </article>
  </section>

  <h2>Nhật ký lượt gần nhất</h2>
  <p id="status" role="status">Sẵn sàng.</p>
  <pre id="output" tabindex="0" aria-label="Nhật ký sự kiện"></pre>

  <script>
    "use strict";

    const type = "lesson:signal";
    const lab = document.getElementById("lab");
    const panel = document.getElementById("panel");
    const target = document.getElementById("target");
    const bubblesInput = document.getElementById("bubbles");
    const modeInput = document.getElementById("mode");
    const sendButton = document.getElementById("send");
    const disposeButton = document.getElementById("dispose");
    const output = document.getElementById("output");
    const status = document.getElementById("status");

    const traceRegistrations = [];
    let disposed = false;
    let run = null;
    let sequence = 0;

    function nameOf(object) {
      if (object === window) return "window";
      if (object === document) return "document";
      if (object === null) return "null";
      if (object instanceof Element) {
        return object.id || object.localName;
      }
      return "EventTarget";
    }

    function applyMode(event, node, group, primary) {
      if (!primary) return;

      if (node === panel && group === "C") {
        if (run.mode === "panel-capture") event.stopPropagation();
        if (run.mode === "panel-immediate") {
          event.stopImmediatePropagation();
        }
      }
      if (node === panel && group === "N" && run.mode === "panel-bubble") {
        event.stopPropagation();
      }
      if (node === target && group === "C" && run.mode === "target-capture") {
        event.stopPropagation();
      }
      if (node === target && group === "N" && run.mode === "cancel-target") {
        event.preventDefault();
      }
    }

    function registerTrace(node, capture, label, primary = true) {
      const group = capture ? "C" : "N";
      const handler = (event) => {
        if (disposed || run === null) return;

        if (run.path === null) {
          run.path = event.composedPath().map(nameOf).join(" → ");
        }
        applyMode(event, node, group, primary);
        run.count += 1;
        run.lines.push(
          `${run.count}. ${label}` +
          ` | phase=${event.eventPhase}` +
          ` | target=${nameOf(event.target)}` +
          ` | current=${nameOf(event.currentTarget)}` +
          ` | defaultPrevented=${event.defaultPrevented}`
        );
      };

      node.addEventListener(type, handler, { capture });
      traceRegistrations.push({ node, handler, capture });
    }

    for (const node of [document, lab, panel, target]) {
      registerTrace(node, true, `${nameOf(node)} C`);
      registerTrace(node, false, `${nameOf(node)} N`);
    }
    registerTrace(panel, true, "panel C-witness", false);

    function send() {
      if (disposed) return;

      sequence += 1;
      run = {
        mode: modeInput.value,
        count: 0,
        lines: [],
        path: null,
      };
      const bubbles = bubblesInput.checked;
      const event = new Event(type, { bubbles, cancelable: true });
      const accepted = target.dispatchEvent(event);

      const header = `Lượt ${sequence}; mode=${run.mode}; bubbles=${bubbles}`;
      const footer =
        `Sau dispatch: phase=${event.eventPhase}` +
        `; current=${nameOf(event.currentTarget)}` +
        `; accepted=${accepted}` +
        `; defaultPrevented=${event.defaultPrevented}`;
      output.textContent = [
        header,
        `Path chụp trong callback: ${run.path ?? "không có callback"}`,
        ...run.lines,
        footer,
      ].join("\n");
      status.textContent = `Lượt ${sequence}: ${run.count} callback theo dõi.`;
      run = null;
    }

    function dispose() {
      if (disposed) return;
      disposed = true;

      for (const { node, handler, capture } of traceRegistrations) {
        node.removeEventListener(type, handler, { capture });
      }
      traceRegistrations.length = 0;
      sendButton.removeEventListener("click", send);
      disposeButton.removeEventListener("click", dispose);
      sendButton.disabled = true;
      disposeButton.disabled = true;
      bubblesInput.disabled = true;
      modeInput.disabled = true;
      run = null;
      status.textContent = "Đã gỡ bộ theo dõi. Tải lại trang để thử từ đầu.";
    }

    sendButton.addEventListener("click", send);
    disposeButton.addEventListener("click", dispose);
  </script>
</body>
</html>
```

### 4.2. Lượt chuẩn: không can thiệp, bubble bật

Nhật ký có **9 callback theo dõi**, theo thứ tự sau. Bảng bỏ các cột lặp lại để nhìn rõ giai đoạn:

| Thứ tự | Listener | `eventPhase` | `currentTarget` |
|---:|---|---:|---|
| 1 | document C | 1 | document |
| 2 | lab C | 1 | lab |
| 3 | panel C | 1 | panel |
| 4 | panel C-witness | 1 | panel |
| 5 | target C | 2 | target |
| 6 | target N | 2 | target |
| 7 | panel N | 3 | panel |
| 8 | lab N | 3 | lab |
| 9 | document N | 3 | document |

`target` trong cả chín dòng là `target`. Tên `C` hay `N` trong log là nhãn nhóm do ta đăng ký; số `phase` là trạng thái do trình duyệt báo. Đọc cả hai mới nhận ra listener `target N` **không** báo phase `3`.

Dòng cuối báo `phase=0; current=null; accepted=true; defaultPrevented=false`. Đây là dòng của mã gọi sau khi phân phối, không phải callback thứ mười.

Path được chụp từ callback đầu tiên thường hiện:

```text
target → panel → lab → body → html → document → window
```

Nó đi từ đích ra ngoài. Thứ tự mảng path không đồng nghĩa thứ tự callback capture. `composedPath()` là công cụ quan sát đường sự kiện; ở cây có Shadow DOM, nội dung nhìn thấy còn phụ thuộc ranh giới và chế độ của shadow root. Không mở rộng bảng của ví dụ này thành quy luật đầy đủ cho mọi Web Component. [MDN: composedPath()](https://developer.mozilla.org/en-US/docs/Web/API/Event/composedPath)

### 4.3. Vì sao cấu trúc thử nghiệm này dễ đối chiếu?

**Tách nút phát khỏi đích.** Ta không cần đoán người dùng bấm vào phần chữ, một biểu tượng con hay phần padding của nút. Mã luôn dispatch lên đúng phần tử `target`. Với `click` thật, đích có thể là phần tử con bên trong nút; đó là ca thử khác.

**Ghi dữ liệu trước, render sau.** Các callback không nối lại HTML, không thay đổi cây đang quan sát và không phát tiếp sự kiện cùng loại. Điều đó giữ bài thử tập trung vào giai đoạn thay vì các hiệu ứng phụ do chính logger gây ra. Việc dùng `textContent` cũng phù hợp bản chất nhật ký văn bản.

**Có listener chứng kiến ở cùng lượt capture của panel.** Nó giúp phân biệt dừng chuyển sang lượt tiếp theo với dừng ngay các listener còn lại trong lượt hiện tại. Không có dòng chứng kiến, hai chế độ dừng tại panel có thể trông giống nhau một cách gây hiểu nhầm.

**Có đường gỡ đúng thứ đã gắn.** Registry giữ node, đúng hàm và giá trị capture của từng listener. Sau khi gỡ, mã không để listener tài liệu tồn tại ngoài thời gian dùng demo. Nút gỡ không xóa nội dung bài thử; nó chỉ chấm dứt hành vi đã gắn. [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener)

## 5. Dừng lan truyền khác với hủy hành động mặc định

Ba thao tác thường bị dùng thay nhau nhưng mục đích khác nhau:

| Thao tác | Điều bị tác động | Điều không tự được bảo đảm |
|---|---|---|
| `stopPropagation()` | Không tiếp tục sang các lượt phân phối tiếp theo | Không tự dừng những listener còn lại trong lượt đang gọi; không tự hủy hành động mặc định |
| `stopImmediatePropagation()` | Dừng cả những listener còn lại trong lượt hiện tại và chặn lan truyền tiếp | Không tự thay thế `preventDefault()` |
| `preventDefault()` | Yêu cầu hủy hành động mặc định của sự kiện có thể hủy, khi lời gọi có hiệu lực | Không tự chặn đường capture/bubble |

Cần đọc “cùng lượt đang gọi” cho chính xác. Tại đích, nhóm capture và nhóm không-capture được xét trong hai lượt gọi khác nhau. Nếu đặt cờ dừng ở `target C`, `target N` trong lượt sau không được gọi; nhưng một listener capture khác còn lại trong **chính lượt capture của đích** vẫn có thể được gọi nếu chỉ dùng `stopPropagation()`. Tránh suy ra rằng hễ cùng một phần tử thì mọi nhóm listener của nó chắc chắn vẫn chạy. Đây là cách phân phối được mô tả bởi bước `invoke` của chuẩn DOM. [WHATWG DOM: invoke](https://dom.spec.whatwg.org/#concept-event-listener-invoke)

### 5.1. Dừng ở tổ tiên trước khi đến đích

Bật bubble, chọn `stopPropagation tại panel C` rồi phát. Bốn dòng còn lại:

```text
document C          phase=1
lab C               phase=1
panel C             phase=1
panel C-witness     phase=1
```

`panel C-witness` vẫn chạy. Nhưng sự kiện không đến listener của đích. Việc đặt nút điều khiển bên ngoài giúp bạn vẫn đổi được chế độ sau phép thử này. [MDN: stopPropagation()](https://developer.mozilla.org/en-US/docs/Web/API/Event/stopPropagation)

Nếu đổi sang `stopImmediatePropagation tại panel C`, chỉ còn ba dòng đầu: listener chứng kiến không được gọi. Thao tác này ảnh hưởng các phần xử lý khác đang cùng nghe sự kiện, nên không nên dùng chỉ để “làm log bớt rối”. [MDN: stopImmediatePropagation()](https://developer.mozilla.org/en-US/docs/Web/API/Event/stopImmediatePropagation)

### 5.2. Dừng sau khi đích đã xử lý

Bật bubble, chọn `stopPropagation tại panel N`. Còn bảy callback: đủ bốn dòng capture trên tổ tiên gồm witness, hai dòng target và `panel N`. `lab N` cùng `document N` biến mất.

Những gì chạy trước đó không được hoàn tác. Capture của document đã ghi nhận lượt này; việc dừng ở panel bubble không làm dữ liệu của nó biến mất. Nếu một tác vụ cập nhật dữ liệu sai, phải sửa hợp đồng gọi tác vụ, không coi dừng lan truyền như cơ chế rollback.

### 5.3. Hủy không đồng nghĩa dừng

Bật bubble, chọn `preventDefault tại target N`. Vẫn có đủ chín callback. Từ dòng `target N` trở đi, `defaultPrevented` là `true`; dòng sau dispatch có `accepted=false`.

Sự kiện `lesson:signal` không có hành động mặc định của trình duyệt cần thực hiện trong demo. Cờ canceled ở đây chỉ phục vụ phép thử. `accepted=false` cho biết sự kiện có thể hủy đã bị hủy, **không phải** kết luận listener lỗi hoặc mọi tác vụ nghiệp vụ thất bại. Trong ứng dụng thật, bên phát và bên nghe phải thống nhất có dùng kết quả này để quyết định thực hiện một công việc mặc định hay không. [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault), [MDN: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent)

Đừng thay `preventDefault()` bằng `return false` trong callback của `addEventListener()`. Cũng đừng dựa vào nó khi sự kiện không thể hủy hoặc listener được khai báo passive. Trong bài thử, ta chọn rõ `cancelable: true` và không dùng passive. [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault)

## 6. Bảng thử độc lập và những giới hạn cần giữ

Mỗi hàng dưới là **một lượt phát mới** từ trang đang hoạt động; không cộng số callback của hàng trước. Không bấm Gỡ bộ theo dõi cho đến khi hoàn tất các ca muốn quan sát.

| `bubbles` | Chế độ | Số callback | Điểm cần kiểm chứng |
|---|---|---:|---|
| true | Không can thiệp | 9 | Capture, hai nhóm tại đích, bubble |
| false | Không can thiệp | 6 | Vẫn có bốn callback capture ở tổ tiên gồm witness và hai callback tại đích |
| true | Dừng tại panel C | 4 | Witness chạy; đích chưa nhận |
| true | Dừng ngay tại panel C | 3 | Witness không chạy |
| true | Dừng tại panel N | 7 | Đích đã xử lý; bubble không tới lab/document |
| true | Dừng tại target C | 5 | Nhóm không-capture của đích bị bỏ qua |
| true | Hủy tại target N | 9 | Không mất callback; kết quả dispatch là false |
| false | Dừng tại panel N | 6 | Panel N vốn không được gọi nên không thể đặt cờ dừng ở đó |

Ca cuối giúp phát hiện một lỗi lập luận phổ biến: bạn nhìn cấu hình handler và tưởng hành động trong đó chắc chắn đã xảy ra. Trước hết phải chứng minh handler ấy thực sự được gọi.

Có ba giới hạn cần tách khỏi bài thử:

- **Phân phối sự kiện không thay cho trình tự nghiệp vụ.** Nếu lưu dữ liệu phải xong trước khi đóng một hộp thoại, hãy thể hiện quan hệ ấy trong mã xử lý, không dựa ngầm vào một listener tổ tiên đăng ký trước.
- **Sự kiện tổng hợp không tái tạo đầy đủ thao tác người dùng.** Bài này kiểm chứng đường phân phối với cờ được chọn; nó không kiểm thử tương tác bàn phím, focus hay các điều kiện hành vi thật của một nút trong ứng dụng.
- **Cây có Shadow DOM cần mô hình bổ sung.** Không suy `target` luôn là node nội bộ ban đầu đối với mọi người nghe. Retargeting, `composed` và đường nhìn thấy qua shadow root nằm ngoài giả định cây DOM thường đang dùng.

Đường phân phối của một lượt được thiết lập trước các lượt gọi listener. Vì vậy, di chuyển hoặc tháo một node giữa callback không phải cách dễ hiểu để “đổi hướng” một sự kiện đã bắt đầu. Khi cần đổi cấu trúc ứng dụng, hãy kết thúc rõ công việc của lượt hiện tại và kiểm thử riêng lần phát tiếp theo. [WHATWG DOM: phân phối sự kiện](https://dom.spec.whatwg.org/#concept-event-dispatch)

## 7. Dùng giai đoạn có chủ đích trong ứng dụng

Trong một danh sách bài học, bạn có thể đặt listener không-capture ở container để xử lý các thao tác đi lên từ phần tử con. Cách này chỉ phù hợp khi loại sự kiện và hợp đồng thành phần cho phép nó đến container. Không phải cứ gắn ở cha là mọi sự kiện con đều xuất hiện ở đó.

Capture hữu ích khi thành phần thật sự cần quan sát ở lượt đi vào. Nó không phải nút “ưu tiên tuyệt đối”: một listener phía ngoài chạy trước vẫn có thể dừng sự kiện; nó cũng không làm các việc bất đồng bộ tự hoàn thành sớm hơn. Bắt đầu với phạm vi nhỏ nhất đáp ứng nhu cầu, rồi giải thích được lý do trước khi chuyển listener lên document.

Khi một thao tác bị thực hiện hai lần, kiểm tra theo thứ tự:

1. Có hai lần phát thật hay chỉ một lần qua hai listener?
2. Một listener có bị gắn lặp sau mỗi lần mount không?
3. Cả đích và tổ tiên có đang cùng gọi một tác vụ nghiệp vụ không?
4. Nhật ký đã ghi `target`, `currentTarget`, nhóm đăng ký và `eventPhase` chưa?
5. Việc dừng lan truyền có phải hợp đồng đã thống nhất hay chỉ đang che một handler sai phạm vi?

Không thêm `stopPropagation()` ngay ở bước đầu tiên. Một container khác có thể cần sự kiện đó để cập nhật giao diện của chính nó. Chỉnh điểm sở hữu hành động thường dễ bảo trì hơn việc chặn thông báo để phần còn lại không nhìn thấy vấn đề.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chờ listener N của cha chạy khi bubbles=false | Nhầm cờ sự kiện với lựa chọn capture của listener; lượt bubble của tổ tiên bị bỏ qua | Kiểm tra event.bubbles và nhóm đã đăng ký; nếu cần quan sát lượt đi vào, chọn capture có lý do rõ ràng |
| Đọc target N thành phase 3 | Nhãn N là do demo đặt, không phải giá trị eventPhase; kết quả dự đoán tại đích sai | Ghi riêng nhóm C/N và eventPhase; tại target, cả hai nhóm báo 2 |
| Thấy log panel rồi kết luận panel là target | Dùng currentTarget như đích ban đầu; một lần phát bị hiểu thành nhiều lần | Chụp cả target và currentTarget; với cây mẫu, target cố định trong các callback |
| Đến timer mới đọc currentTarget | Trạng thái phân phối đã kết thúc; thuộc tính là null nên mất nơi callback đã chạy | Chụp tên listener, target và phase trong callback; chỉ gửi bản chụp cho timer |
| Gọi stopPropagation rồi chờ witness cùng lượt biến mất | Lệnh này không cắt các listener còn lại trong chính lượt đang invoke | Kiểm tra witness; chỉ dùng stopImmediatePropagation khi hợp đồng thật sự cần dừng ngay người nghe còn lại |
| Gọi preventDefault để ngăn handler cha | Hủy và lan truyền là hai cơ chế riêng; handler tổ tiên vẫn có thể chạy | Chọn đúng mục đích; demo hủy tại target N vẫn có 9 callback, không coi đó là lỗi |
| Chạy mỗi ca lại addEventListener bằng hàm mới | Cùng hành vi được đăng ký nhiều lần; số log tăng và kết quả khó so sánh | Đăng ký một bộ, chỉ tạo Event mới mỗi lượt; lưu callback/capture để gỡ, không gắn lại trong send |
| Gỡ bằng một arrow mới hoặc sai capture | Không khớp đăng ký gốc; listener tài liệu có thể còn hoạt động sau khi đóng demo | Dùng registry giữ đúng node, callback và capture như dispose; kiểm tra lượt sau không có xử lý cũ |

## Bài thực hành

Bốn bài là bốn ca độc lập. Bài 1–3 dùng bản HTML gốc có cây và registry được mô tả ở phần 4; tải lại hoặc dùng bản sao mới trước mỗi bài. Bài 4 chỉ sửa một bản riêng theo yêu cầu. Không cộng số callback giữa các ca và không cần gọi mạng.

### Bài 1. Dự đoán trước khi bấm

**Đầu vào:** Bản gốc, `bubbles=false`, chế độ không can thiệp; chưa gỡ bộ theo dõi.

**Yêu cầu:** Viết sáu tên listener theo thứ tự, số phase của từng dòng và bộ ba `phase`, `current`, `accepted` ở footer; sau đó chạy một lượt đối chiếu. Giải thích vì sao `target N` có nhưng `panel N` không có.

### Bài 2. Thay điểm dừng, giữ nguyên cây

**Đầu vào:** Bản gốc với bubble bật. Ca A chọn `stopPropagation tại panel C`; ca B là một Event mới chọn `stopPropagation tại panel N`. Ngoài chế độ, không thay đổi gì.

**Yêu cầu:** Với mỗi ca, ghi thứ tự callback, tổng số, số listener tại đích đã chạy và giá trị accepted. Nêu rõ phần nào đã chạy không thể bị lệnh dừng ở ca B hoàn tác.

### Bài 3. Thêm chứng kiến tại đích

**Đầu vào:** Một bản thử mới. Sau dòng đăng ký witness của panel, thêm đúng dòng sau:

```javascript
registerTrace(target, true, "target C-witness", false);
```

Bật bubble, chọn dừng tại `target C` và phát một Event mới.

**Yêu cầu:** Dự đoán witness mới có chạy không, `target N` có chạy không, tổng số callback và số phase của witness. Giải thích vì sao không thể chỉ dùng câu “cùng phần tử thì đều chạy”.

### Bài 4. Nhật ký trễ có ranh giới kết thúc

**Đầu vào:** Một bản gốc mới, bubble bật và không can thiệp. Cần ghi thêm một mảng `history` bằng timer, gồm các object `{ label, target, current, phase }`, mỗi object chỉ chứa chuỗi hoặc số; bộ theo dõi có thể bị gỡ trước khi timer chạy.

**Yêu cầu:** Thiết kế hàm chụp để gọi ngay trong mỗi callback trace, hàm hủy gọi từ dispose và cách lưu các timer đang chờ. Sau một lượt bình thường, đợi timer: `history` có 9 bản ghi theo thứ tự đăng ký timer, hai bản ghi target cùng phase 2. Với một lượt thử độc lập, phát rồi gọi dispose trong cùng đoạn script trước khi trả quyền điều khiển: history vẫn rỗng. Không đưa nguyên Event vào history và không để kết quả cũ ghi sau khi gỡ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án 1

`document C`, `lab C`, `panel C`, `panel C-witness` cùng phase 1, rồi `target C`, `target N` cùng phase 2. Footer: `phase=0; current=null; accepted=true`. Cờ bubbles=false bỏ lượt N trên tổ tiên, không bỏ lượt capture hoặc hai nhóm tại đích. accepted vẫn true vì không listener nào hủy sự kiện.

### Đáp án 2

- **Ca A:** document C → lab C → panel C → panel C-witness: 4 callback; chưa listener đích nào chạy; accepted=true. Witness ở chính lượt capture của panel vẫn được gọi.
- **Ca B:** document C → lab C → panel C → panel C-witness → target C → target N → panel N: 7 callback; hai listener đích đã chạy; accepted=true. Lab N và document N không được gọi.

Dừng ở panel N không xóa những bản ghi capture và target đã tạo. Nếu các callback ấy đã cập nhật dữ liệu nghiệp vụ, dừng lan truyền không tự hoàn tác cập nhật. Hai ca có mục tiêu quan sát khác nhau, không phải hai cách tương đương để ngăn mọi xử lý ngoài nút.

### Đáp án 3

Witness capture của đích vẫn chạy, báo phase 2; target N ở lượt gọi sau không chạy. Thứ tự là document C → lab C → panel C → panel C-witness → target C → target C-witness, tổng 6 callback. `stopPropagation()` không dừng listener còn lại trong chính lượt capture đang invoke, nhưng cờ dừng được kiểm tra trước lượt invoke tiếp theo, kể cả lượt không-capture tại cùng đích. Nếu cần chặn ngay witness cùng lượt thì cơ chế là stopImmediatePropagation, với tác động tới các listener khác phải được cân nhắc.

### Đáp án 4

Một bộ ghi trễ độc lập có thể giữ timer và cờ vòng đời như sau; tạo **một bộ cho một lần gắn**, không tạo lại trong mỗi callback:

```javascript
function createDeferredHistory(history, schedule = setTimeout, cancel = clearTimeout) {
  const pending = new Set();
  let active = true;

  function capture(event, label, describe) {
    if (!active) return;
    const snapshot = {
      label,
      target: describe(event.target),
      current: describe(event.currentTarget),
      phase: event.eventPhase,
    };
    const id = schedule(() => {
      pending.delete(id);
      if (!active) return;
      history.push(snapshot);
    }, 0);
    pending.add(id);
  }

  function dispose() {
    if (!active) return;
    active = false;
    for (const id of pending) cancel(id);
    pending.clear();
  }

  return { capture, dispose };
}
```

Trong cùng script của demo, tạo `const history = []; const deferred = createDeferredHistory(history);` trước khi người dùng có thể phát sự kiện. Trong `registerTrace()` gọi `deferred.capture(event, label, nameOf)` ngay sau kiểm tra `disposed || run === null`. Trong dispose của demo gọi `deferred.dispose()` trước khi trả về, cùng với gỡ các listener. Không thay mảng `run.lines` bằng history: nhật ký trực tiếp và lịch sử trễ có hai mục đích khác nhau.

Ca bình thường phát một lượt, trả quyền điều khiển rồi kiểm tra history sau các timer. Chín timer cùng mức trễ được đăng ký từ các callback trong một lượt đồng bộ nên bản chụp giữ thứ tự đó; thời gian chạy thực không được bảo đảm đúng 0 ms. Đối chiếu hợp đồng xếp timer và hủy ở [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers). Ca hủy dùng bản mới và gọi `send(); dispose();` trong cùng đoạn script sau khi bộ ghi đã được tích hợp; hủy timer và cờ active ngăn các bản chụp pending ghi lịch sử. Sau khi đã ghi thành công, dispose không tự xóa các bản ghi lịch sử cũ; yêu cầu history rỗng chỉ áp dụng ca hủy bắt đầu từ mảng rỗng.

Đây là nâng cấp nguyên tắc chụp dữ liệu ở `rememberLocation()`: chụp ngay trong callback để giữ đúng vị trí, rồi quản lý riêng thời gian sống của công việc được dời lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một listener capture không được mô tả là có “ưu tiên tuyệt đối” trước mọi listener khác của trang?
2. Nếu CSS đổi thứ tự trình bày nhưng cây DOM không đổi, có nên đổi bảng dự đoán capture/bubble chỉ theo vị trí nhìn thấy không? Vì sao?
3. Không có dòng window trong log của demo có chứng minh Window không thuộc path không? Phải quan sát hai loại dữ liệu nào?
4. dispatchEvent chạy đồng bộ có nghĩa là nó chờ Promise của một listener async hoàn tất không? Điều gì cần được biểu diễn riêng trong mã nghiệp vụ?
5. Vì sao bảng đích cố định của bài không đủ để suy luận target và composedPath trong một Web Component bất kỳ?
6. Giá trị accepted=true có xác nhận mọi công việc do listener khởi động đều thành công không? accepted=false nói chính xác điều gì trong demo?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Capture chọn nhóm và lượt xét trên đường sự kiện, không cho listener đứng ngoài thuật toán. Listener phía ngoài trong lượt capture có thể chạy trước và dừng lượt; giữa người nghe cùng lượt còn có thứ tự đăng ký và tình trạng đã gỡ.
2. Không. Bảng này dựa trên quan hệ tổ tiên DOM và đích phát, không dựa trên vị trí CSS. Với bài thử, cố định cây và dispatch lên target giúp tách hai yếu tố đó; thao tác click thật còn cần xác định đúng đích thực tế.
3. Không. Log chỉ liệt kê những listener đã gắn và được gọi, còn path liệt kê đường phân phối nhìn thấy tại callback. Demo không gắn listener ở window nhưng path DOM thường của nó vẫn có window.
4. Không. Lời gọi phân phối gọi các listener và trở lại sau phần thực thi đồng bộ; nó không dùng giá trị trả về Promise để đợi công việc async. Nếu lưu phải xong trước đóng view, hãy viết quan hệ chờ, xử lý lỗi và vòng đời cho tác vụ ấy, không suy từ phase.
5. Bài giả định cây DOM thường, không có ranh giới shadow. Retargeting, cờ composed và chế độ của shadow root ảnh hưởng thứ người nghe ở các vị trí thấy; phải dùng mô hình và phép thử phù hợp Web Components thay vì kéo dài bảng này.
6. Không. true chỉ cho biết sự kiện không bị hủy theo cơ chế canceled, không tổng kết thành công của tác vụ. Trong demo cancelable=true, một preventDefault có hiệu lực làm accepted=false; các callback trước đó không bị hoàn tác và các callback sau vẫn có thể chạy.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định cây DOM, đích phát và loại sự kiện trước khi đếm callback.
- [ ] Ghi riêng capture của listener và bubbles/cancelable của Event; không suy cờ từ tên sự kiện.
- [ ] Ca chuẩn bubble bật cho đúng 9 callback và hai nhóm tại đích đều báo phase 2.
- [ ] Ca bubble tắt còn 6 callback; không có N của tổ tiên nhưng vẫn có target N.
- [ ] Phân biệt stopPropagation tại panel C với stopImmediatePropagation bằng witness.
- [ ] Ca dừng tại target C không gọi target N; nếu thêm witness capture thì witness vẫn chạy.
- [ ] Ca preventDefault tại target N vẫn có 9 callback và dispatch trả false.
- [ ] Chụp currentTarget, phase và path khi callback đang chạy; không coi Event là bản log bất biến.
- [ ] Từng ca dùng Event mới, một bộ listener và điều kiện độc lập; không cộng số lượt.
- [ ] Dispose gỡ đúng callback/capture, gọi lặp an toàn và chặn cả công việc ghi trễ được bổ sung.
- [ ] Nhãn và kết luận không nói thay tương tác thật hoặc Shadow DOM khi chưa có phép thử tương ứng.

## Kết luận

Hãy đọc một dòng nhật ký sự kiện theo bốn phần: **đích, nơi đang nghe, nhóm đăng ký và giai đoạn thực tế**. `capture` chọn listener; `bubbles` quyết định lượt nổi bọt của sự kiện; tại đích hai nhóm có thể cùng được gọi nhưng đều báo `AT_TARGET`. Dừng lan truyền và hủy hành động mặc định là hai quyết định riêng.

Một bài thử tốt cố định cây và đích, thay đúng một điều kiện, tạo Event mới cho mỗi ca và ghi lại dữ liệu ngay trong callback. Khi dự đoán được các ca trong bảng, bạn đã có nền tảng để thiết kế listener và cơ chế ủy quyền mà không phải chữa bằng những lệnh dừng không rõ mục đích.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Dispatching events](https://dom.spec.whatwg.org/#dispatching-events): nguồn chuẩn cho đường phân phối, thứ tự các lượt gọi, cờ dừng và giai đoạn tại đích.
- [MDN: Event.eventPhase](https://developer.mozilla.org/en-US/docs/Web/API/Event/eventPhase): tra các hằng số và ý nghĩa của phase trong nhật ký.
- [MDN: EventTarget.addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener): tra tùy chọn capture và cách đăng ký listener.
- [MDN: Event.bubbles](https://developer.mozilla.org/en-US/docs/Web/API/Event/bubbles): phân biệt khả năng nổi bọt với các cấu hình khác.
- [MDN: Event.currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget): đối chiếu nơi đang nghe với đích và giới hạn thời điểm đọc thuộc tính.
- [MDN: Event()](https://developer.mozilla.org/en-US/docs/Web/API/Event/Event): kiểm tra mặc định của sự kiện tổng hợp.
- [MDN: EventTarget.dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent): tra tính đồng bộ và ý nghĩa giá trị trả về.
- [MDN: Event.stopPropagation()](https://developer.mozilla.org/en-US/docs/Web/API/Event/stopPropagation): tra việc dừng lan truyền mà không hủy hành động mặc định.
- [MDN: Event.stopImmediatePropagation()](https://developer.mozilla.org/en-US/docs/Web/API/Event/stopImmediatePropagation): tra việc dừng các listener còn lại trong lượt gọi.
- [MDN: Event.preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault): tra điều kiện hủy và giới hạn của passive/cancelable.
- [MDN: Event.composedPath()](https://developer.mozilla.org/en-US/docs/Web/API/Event/composedPath): quan sát path và nhận biết giới hạn khi có shadow root.
