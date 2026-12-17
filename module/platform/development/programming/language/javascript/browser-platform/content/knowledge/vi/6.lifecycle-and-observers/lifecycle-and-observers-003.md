# Theo dõi kích thước phần tử bằng ResizeObserver

> **Trọng tâm bài học:** Dùng ResizeObserver để lấy đúng kích thước của phần tử sau bố cục, kể cả khi viewport không đổi. **Nguyên tắc cốt lõi:** Chọn đúng hộp và đơn vị trước khi xử lý, giữ đường cập nhật hội tụ và chấm dứt mọi công việc thuộc phiên đã dừng.

## Mục tiêu học tập

- Phân biệt sự kiện resize của cửa sổ, container query và nhu cầu đo kích thước bằng JavaScript.
- Chọn content box, border box hoặc device-pixel content box theo hợp đồng đầu vào.
- Đọc một lô entry theo đúng target, hệ trục và đơn vị, không giả định có số đo đồng bộ.
- Phân tích đường phản hồi giữa phép đo và thao tác ghi để loại bỏ quy tắc không hội tụ.
- Xây dựng bảng số đo có trạng thái bắt đầu, dừng và hủy, chặn cập nhật từ phiên cũ.
- Kiểm chứng kích thước thực tế, fallback và cleanup bằng các ca độc lập.

## Kích thước của một thành phần không phải kích thước cửa sổ

Một bảng điều khiển có thanh bên đóng mở, một thẻ sản phẩm nằm trong lưới, hay một biểu đồ nằm trong hộp thoại đều có thể đổi kích thước trong khi cửa sổ trình duyệt đứng yên. Nếu biểu đồ chỉ vẽ lại khi nhận `window.resize`, nó có thể tiếp tục dùng chiều rộng cũ sau khi thanh bên mở ra.

`ResizeObserver` giúp JavaScript nhận thông báo về kích thước của phần tử được chọn. Trong module JavaScript trên nền tảng trình duyệt, đây là cầu nối giữa kết quả bố cục DOM và công việc cần số đo thực tế, chẳng hạn bố trí các điểm trên biểu đồ hoặc cập nhật bộ đệm vẽ. Không cần thăm dò liên tục mọi phần tử bằng một bộ hẹn giờ.

Sau bài này, bạn cần làm được ba việc: chọn đúng hộp cần quan sát, xử lý số đo mà không tạo vòng phản hồi bố cục, và dừng toàn bộ công việc liên quan khi thành phần hết vòng đời.

Kiến thức đầu vào: truy vấn DOM, callback, vòng lặp, CSS box model và `requestAnimationFrame`. Các ví dụ không cần thư viện hay dịch vụ mạng.

## 1. Chọn công cụ theo câu hỏi

Đừng bắt đầu bằng việc gắn observer vào mọi thẻ. Hãy viết câu hỏi của tính năng trước:

| Câu hỏi của tính năng | Hướng giải quyết phù hợp |
| --- | --- |
| Cửa sổ trình duyệt vừa đổi kích thước? | `window.resize` |
| Thẻ con cần đổi cách trình bày theo chiều rộng vùng chứa? | Ưu tiên CSS container query |
| Thuật toán JavaScript cần kích thước mới của một phần tử? | `ResizeObserver` |
| Cần một số đo hình học ngay tại thời điểm xử lý thao tác? | Một phép đo như `getBoundingClientRect()`, với đúng ngữ nghĩa cần dùng |

`resize` của cửa sổ phản ánh việc thay đổi document view, không phải sự kiện tự phát trên mọi phần tử. Container query cho phép CSS áp dụng kiểu theo vùng chứa. Vì vậy, đổi từ hai cột sang một cột thường không cần đi vòng qua JavaScript. Tham khảo [sự kiện resize của Window](https://developer.mozilla.org/en-US/docs/Web/API/Window/resize_event) và [CSS container queries](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Containment/Container_queries).

Ví dụ sau là một lựa chọn CSS thuần cho thẻ tin, không phải mã bắt buộc phải kết hợp với observer:

```css
.news-region {
  container-type: inline-size;
}

.news-card {
  display: grid;
  gap: 1rem;
}

@container (min-width: 32rem) {
  .news-card {
    grid-template-columns: 10rem 1fr;
  }
}
```

Ngược lại, nếu thư viện biểu đồ yêu cầu gọi `chart.resize(width, height)`, một quy tắc CSS không tự cung cấp hai đối số cho thư viện. Đó là lý do hợp lý để dùng `ResizeObserver`.

## 2. Hợp đồng cơ bản của API

Observer nhận một callback; `observe()` đăng ký phần tử; callback nhận một tập các `ResizeObserverEntry`. Không coi callback là lời gọi dành riêng cho phần tử đầu tiên.

```js
const panel = document.querySelector(".chart-panel");

if (panel && typeof ResizeObserver === "function") {
  const observer = new ResizeObserver((entries) => {
    for (const entry of entries) {
      console.log(entry.target, entry.contentRect.width);
    }
  });

  observer.observe(panel); // Mặc định: content-box.

  // Khi chủ sở hữu của panel thực sự bị gỡ:
  // observer.disconnect();
}
```

Đây là ví dụ cú pháp ngắn, chưa phải một hàm quản lý vòng đời hoàn chỉnh. `observe()` không trả về số đo. Sau khi gọi nó, không được giả định callback đã chạy hoặc một biến chiều rộng đã được cập nhật. Hãy thiết kế giao diện có trạng thái “đang chờ số đo”. [Tài liệu observe()](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserver/observe) mô tả đối tượng đích, tùy chọn `box` và giá trị trả về.

Một observer có thể theo dõi nhiều phần tử. Một phần tử cũng có thể được nhiều observer theo dõi. Đăng ký lại cùng đích trong cùng observer không tạo một subscription độc lập thứ hai; lựa chọn hộp của đăng ký đó được thay thế. Nếu cần theo dõi độc lập hai loại hộp, thiết kế hai observer có mục đích rõ ràng. [Đặc tả Resize Observer, phần API](https://drafts.csswg.org/resize-observer/#resize-observer-interface).

## 3. Chọn đúng hộp trước khi viết điều kiện

Với phần tử HTML thông thường, hãy phân biệt phần nội dung với phần viền:

```text
┌──────────────────── border box ──────────────────────┐
│ border                                               │
│   ┌──────────────── padding ─────────────────────┐   │
│   │   ┌──────────── content box ──────────────┐   │   │
│   │   │ văn bản, hình ảnh, vùng vẽ             │   │   │
│   │   └───────────────────────────────────────┘   │   │
│   └──────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────┘
```

| Giá trị `box` khi đăng ký | Thay đổi được dùng để kích hoạt quan sát | Đơn vị |
| --- | --- | --- |
| `content-box` | Kích thước vùng nội dung | CSS pixel |
| `border-box` | Kích thước bao gồm nội dung, padding và border | CSS pixel |
| `device-pixel-content-box` | Kích thước vùng nội dung theo pixel thiết bị | Device pixel |

```js
observer.observe(panel, { box: "border-box" });
```

Lựa chọn này là lựa chọn **điều kiện quan sát**, không phải thao tác thay đổi `box-sizing` của CSS. Nó cũng không có nghĩa callback chỉ chứa duy nhất trường số đo tương ứng. Một entry có nhiều trường; cần đọc trường phù hợp với bài toán. [Tài liệu tùy chọn box](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserver/observe#parameters).

### Một phép tính để tránh nhầm đơn vị

Giả sử hộp trong bài tập có:

```css
.sample {
  box-sizing: border-box;
  width: 400px;
  padding: 20px;
  border: 2px solid;
}
```

Trong giả định hộp không có thanh cuộn và không chịu ràng buộc làm thay đổi chiều rộng khai báo:

- Chiều rộng border box là `400 CSS px`.
- Tổng padding trái phải là `40 CSS px`.
- Tổng viền trái phải là `4 CSS px`.
- Chiều rộng content box là `400 - 40 - 4 = 356 CSS px`.

Nếu thuật toán cần không gian cho nội dung, truyền `400` thay vì `356` sẽ cho một kết quả có thể tràn ra padding. Nếu thuật toán bố trí các hộp cạnh nhau, chỉ tính `356` lại bỏ sót phần diện tích hộp chiếm chỗ. Số đo đúng không phải số lớn hơn hay nhỏ hơn, mà là số có hợp đồng phù hợp.

Một tình huống phân biệt điều kiện kích hoạt: với `box-sizing: border-box` và chiều rộng cố định, tăng padding có thể làm content box hẹp lại nhưng border box không đổi. Observer chọn `border-box` không trở thành bộ theo dõi mọi thay đổi CSS trong tình huống đó. Nếu kích thước vùng nội dung là đầu vào của thuật toán, chọn `content-box` ngay từ đầu.

## 4. Đọc entry: vật lý, logic và khả năng hỗ trợ

Các trường quan trọng của entry:

| Trường | Cách hiểu |
| --- | --- |
| `target` | Chính phần tử tạo ra entry |
| `contentRect.width`, `contentRect.height` | Kích thước vật lý của content box đối với hộp HTML thông thường |
| `contentBoxSize` | Dãy số đo content box theo trục logic |
| `borderBoxSize` | Dãy số đo border box theo trục logic |
| `devicePixelContentBoxSize` | Dãy số đo content box theo pixel thiết bị, khi có hỗ trợ |

`contentRect` được duy trì để tương thích. Nó không phải tọa độ của phần tử trong viewport; đừng dùng `contentRect.x` để đặt tooltip lên màn hình. Tổng quan các trường nằm trong [ResizeObserverEntry](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserverEntry).

### `inlineSize` không luôn là `width`

Trong `writing-mode: horizontal-tb`, `inlineSize` tương ứng chiều rộng và `blockSize` tương ứng chiều cao. Với chế độ viết dọc, hai cách gọi vật lý và logic không còn tương ứng như vậy. Đặt tên biến `inlineSize` và `blockSize` nếu thuật toán làm việc theo hướng dòng chữ; đặt tên `width` và `height` chỉ khi bạn đã xác định hệ trục vật lý. [Ngữ nghĩa borderBoxSize](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserverEntry/borderBoxSize#value).

```js
// Hàm nhỏ dành cho một hộp không phân mảnh.
function readSingleLogicalSize(sizes) {
  if (!sizes || sizes.length !== 1) return null;
  const size = sizes[0];
  if (!Number.isFinite(size.inlineSize)) return null;
  if (!Number.isFinite(size.blockSize)) return null;
  return {
    inlineSize: size.inlineSize,
    blockSize: size.blockSize,
  };
}
```

Các trường `*BoxSize` là dãy, không phải một đối tượng có thể đọc trực tiếp bằng `borderBoxSize.inlineSize`. Cấu trúc dãy dành chỗ cho phân mảnh; bản đặc tả hiện được tham chiếu quy định một số đo và có giới hạn với bố cục nhiều cột. Trong bài này, đích là một khối không phân mảnh nên hàm cố ý chỉ nhận một phần tử. Đừng lấy phần tử đầu rồi khẳng định đó là tổng kích thước mọi mảnh. [Đặc tả ResizeObserverEntry](https://drafts.csswg.org/resize-observer/#resize-observer-entry-interface).

Nếu thiếu `borderBoxSize`, `contentRect.width` không biến thành chiều rộng border box. Một fallback trung thực là báo “không có số đo border box”, đồng thời vẫn dùng số đo nội dung cho tác vụ vốn cần nội dung. Không đổi nhãn đơn vị để che giấu việc thiếu dữ liệu.

### Không đồng nhất với phép đo hình chữ nhật trên màn hình

`getBoundingClientRect()` trả về hình chữ nhật bao quanh phần tử và vị trí tương đối với viewport; nó hữu ích cho hình học hiển thị và có thể phản ánh transform. `ResizeObserver` không tự thông báo chỉ vì `transform: scale(...)` thay đổi. Phần tử trông lớn hơn không nhất thiết có một kích thước layout mới. So sánh [getBoundingClientRect()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect) với [các giới hạn quan sát trong đặc tả](https://drafts.csswg.org/resize-observer/#introduction).

## 5. Thời điểm thông báo và vòng phản hồi

Mô hình làm việc hữu ích là đồ thị phụ thuộc sau. Nhánh báo cáo được thiết kế không tác động ngược đến kích thước đích:

```mermaid
flowchart TD
    U["Thao tác hoặc nội dung thay đổi"] --> L["Style và layout của đích"]
    L --> O["ResizeObserver nhận lô entry"]
    O --> D["Lọc target và lưu số đo mới nhất"]
    D --> F["Một frame cập nhật đang chờ"]
    F --> R["Ghi báo cáo ngoài đích"]
    R --> P["Trình duyệt tiếp tục dựng hình"]
    C["Chủ sở hữu kết thúc phiên"] --> X["Disconnect, hủy frame và chặn việc cũ"]
    X --> S["Không còn quyền ghi UI của phiên đó"]
```

Callback được xử lý trước paint trong quy trình cập nhật rendering. Nếu callback lại làm kích thước thay đổi, trình duyệt có thể phải xử lý thêm layout. Vì thế observer không phải một vùng miễn phí để chạy thuật toán nặng. [ResizeObserver: observation errors](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserver#observation_errors).

Vòng phản hồi điển hình có dạng:

```text
đo width = w → đặt width = w + 1 → layout mới → đo width = w + 1 → ...
```

Ở đây không có điểm dừng. Giới hạn chống lặp của trình duyệt không sửa được quy tắc ứng dụng. Thông báo `ResizeObserver loop completed with undelivered notifications.` cho biết một số thông báo chưa được chuyển trong vòng xử lý đó; không nên chặn toàn bộ lỗi trên `window` để làm console im lặng. [Giải thích lỗi vòng lặp của MDN](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserver#observation_errors).

Các cách thiết kế an toàn hơn:

1. Quan sát vùng chứa, rồi cập nhật đầu ra không quyết định kích thước vùng chứa đó.
2. Nếu bắt buộc cập nhật, tính giá trị đích từ trạng thái độc lập, không từ phép “cộng thêm một ít” vào số vừa đo.
3. Chỉ ghi khi trạng thái thực sự đổi. Điều này giảm công việc thừa nhưng không tự chứng minh mọi vòng phản hồi đã biến mất.
4. Với ngưỡng dễ dao động, cân nhắc hai ngưỡng vào/ra hoặc chuyển toàn bộ thay đổi trình bày sang CSS.

`requestAnimationFrame` có thể gom việc ghi UI và giữ callback quan sát ngắn. Nó không chứng minh công thức đã hội tụ. Chuyển quy tắc `w → w + 1` vào frame kế tiếp chỉ chuyển vòng lặp thành nhiều frame.

## 6. Ví dụ hoàn chỉnh: bảng đo kích thước của thẻ xem trước

Tạo một tệp `index.html` với nội dung dưới đây rồi mở bằng trình duyệt có JavaScript. Ví dụ tự chứa, không tải tài nguyên ngoài. Người dùng thay đổi chiều rộng yêu cầu; observer báo chiều rộng thực tế sau ràng buộc CSS. Kết quả nằm **ngoài** thẻ được quan sát. Các nút cho phép dừng, bắt đầu lại và gỡ toàn bộ tiện ích.

**Hợp đồng kiểm chứng của sản phẩm mẫu:** Đầu vào ban đầu là yêu cầu border box `440 CSS px`, padding mỗi cạnh `20px`, border mỗi cạnh `2px`, `writing-mode: horizontal-tb` và một khối không phân mảnh. Đầu ra là trang HTML hoàn chỉnh: bảng báo content width/height, số đo border nếu có và số callback của đúng phiên. Khi vùng chứa đủ rộng và không có thanh cuộn trong thẻ, yêu cầu `400px` cho content width gần `356px`; đó là phép đối chiếu theo giả định CSS, không phải số cứng để ghi vào báo cáo.

**Hai nhánh biên:** Khi viewport hẹp, `min(100%, ...)` giới hạn thẻ nên số đo phải dùng kích thước thật thay cho số yêu cầu. Nếu constructor không có, trang báo thiếu khả năng đo, vô hiệu nút bắt đầu nhưng vẫn cho đổi kích thước và gỡ tiện ích; nếu chỉ thiếu số đo border đơn mảnh, dòng border báo thiếu dữ liệu thay vì gắn nhầm nhãn cho content width.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đo thẻ bằng ResizeObserver</title>
  <style>
    * { box-sizing: border-box; }
    html { scrollbar-gutter: stable; }
    body {
      margin: 0;
      padding: 1rem;
      font: 1rem/1.5 system-ui, sans-serif;
      color: #172533;
      background: #f4f7fa;
    }
    #size-demo { max-inline-size: 48rem; margin-inline: auto; }
    .controls { display: grid; gap: 0.75rem; margin-block: 1rem; }
    input[type="range"] { inline-size: 100%; }
    .buttons { display: flex; flex-wrap: wrap; gap: 0.5rem; }
    button { padding: 0.5rem 0.75rem; font: inherit; }
    button:focus-visible, input:focus-visible {
      outline: 3px solid #265cc5;
      outline-offset: 3px;
    }
    #preview {
      writing-mode: horizontal-tb;
      inline-size: min(100%, var(--preview-width, 440px));
      padding: 20px;
      border: 2px solid #356283;
      background: white;
      overflow-wrap: anywhere;
    }
    #preview h2 { margin-block-start: 0; }
    #preview p { margin-block-end: 0; }
    #report {
      white-space: pre-wrap;
      overflow: auto;
      block-size: 11rem;
      inline-size: 100%;
      padding: 0.75rem;
      background: #e4edf5;
      font: 0.9rem/1.5 ui-monospace, monospace;
    }
  </style>
</head>
<body>
  <main id="size-demo">
    <h1>Thẻ thay đổi, cửa sổ có thể đứng yên</h1>
    <div class="controls">
      <label for="width-control">
        Chiều rộng border box yêu cầu:
        <output id="requested" for="width-control">440 px</output>
      </label>
      <input id="width-control" type="range"
             min="180" max="680" step="1" value="440">
      <div class="buttons">
        <button id="start" type="button">Bắt đầu theo dõi</button>
        <button id="stop" type="button" disabled>Dừng theo dõi</button>
        <button id="destroy" type="button">Gỡ tiện ích</button>
      </div>
      <p id="state" role="status">Chưa theo dõi.</p>
    </div>

    <article id="preview">
      <h2>Ghi chép học tập</h2>
      <p>Thu hẹp thẻ để văn bản xuống dòng. Chiều cao có thể đổi
         dù bạn chỉ trực tiếp điều chỉnh chiều rộng.</p>
    </article>

    <h2>Số đo gần nhất</h2>
    <p>Khi đang dừng, đây là số đo cũ, không phải số đo trực tiếp.</p>
    <pre id="report">Chưa nhận số đo.</pre>
  </main>

  <script type="module">
    const root = document.querySelector("#size-demo");
    const preview = root.querySelector("#preview");
    const slider = root.querySelector("#width-control");
    const requested = root.querySelector("#requested");
    const report = root.querySelector("#report");
    const state = root.querySelector("#state");
    const startButton = root.querySelector("#start");
    const stopButton = root.querySelector("#stop");
    const destroyButton = root.querySelector("#destroy");
    const view = root.ownerDocument.defaultView;
    const listeners = new AbortController();
    let stopCurrent = null;
    let destroyed = false;

    function readSingleLogicalSize(sizes) {
      if (!sizes || sizes.length !== 1) return null;
      const item = sizes[0];
      if (!Number.isFinite(item.inlineSize) ||
          !Number.isFinite(item.blockSize)) return null;
      return {
        inlineSize: item.inlineSize,
        blockSize: item.blockSize,
      };
    }

    function watchPreview() {
      let stopped = false;
      let frameId = null;
      let latest = null;
      let deliveries = 0;

      function renderLatest() {
        frameId = null;
        if (stopped || destroyed || !latest) return;
        if (!preview.isConnected || !root.contains(preview)) return;

        const { width, height, border } = latest;
        const borderLine = border
          ? `${border.inlineSize.toFixed(2)} × ` +
            `${border.blockSize.toFixed(2)} CSS px (inline × block)`
          : "Không có số đo borderBoxSize đơn mảnh";

        // Ví dụ cố định writing-mode: horizontal-tb.
        // Chế độ ở đây là dữ liệu trình bày trong report, không sửa preview.
        const mode = width < 360 ? "không gian hạn chế" : "không gian rộng";
        report.textContent = [
          `Content: ${width.toFixed(2)} × ${height.toFixed(2)} CSS px`,
          `Border: ${borderLine}`,
          `Phân loại theo content width: ${mode}`,
          `Số callback của phiên hiện tại: ${deliveries}`,
        ].join("\n");
      }

      const observer = new view.ResizeObserver((entries) => {
        if (stopped || destroyed) return;
        if (!preview.isConnected || !root.contains(preview)) {
          stop();
          return;
        }

        let received = false;
        for (const entry of entries) {
          if (entry.target !== preview) continue;
          // Sao chép dữ liệu cần dùng, không giữ nguyên entry để dùng lâu dài.
          latest = {
            width: entry.contentRect.width,
            height: entry.contentRect.height,
            border: readSingleLogicalSize(entry.borderBoxSize),
          };
          received = true;
        }
        if (!received) return;
        deliveries += 1;
        if (frameId === null) {
          frameId = view.requestAnimationFrame(renderLatest);
        }
      });

      function stop() {
        if (stopped) return;
        stopped = true;
        observer.disconnect();
        if (frameId !== null) {
          view.cancelAnimationFrame(frameId);
          frameId = null;
        }
        latest = null;
      }

      // Chọn content-box vì phân loại dựa trên không gian nội dung.
      observer.observe(preview, { box: "content-box" });
      return stop;
    }

    function applyRequestedWidth() {
      const value = slider.valueAsNumber;
      if (!Number.isFinite(value) || value < 180 || value > 680) return;
      preview.style.setProperty("--preview-width", `${value}px`);
      requested.textContent = `${value} px`;
    }

    function startWatching() {
      if (destroyed || stopCurrent) return;
      if (typeof view.ResizeObserver !== "function") {
        state.textContent = "Trình duyệt chưa có ResizeObserver; " +
          "thẻ vẫn đổi kích thước nhưng không có số đo tự động.";
        startButton.disabled = true;
        return;
      }
      state.textContent = "Đang theo dõi; chờ số đo khi bắt đầu phiên.";
      stopCurrent = watchPreview();
      startButton.disabled = true;
      stopButton.disabled = false;
    }

    function stopWatching() {
      if (!stopCurrent) return;
      const cleanup = stopCurrent;
      stopCurrent = null;
      cleanup();
      startButton.disabled = false;
      stopButton.disabled = true;
      state.textContent = "Đã dừng. Số đo phía dưới được giữ lại để đối chiếu.";
    }

    function destroy() {
      if (destroyed) return;
      destroyed = true;
      if (stopCurrent) {
        stopCurrent();
        stopCurrent = null;
      }
      listeners.abort();
      slider.disabled = true;
      startButton.disabled = true;
      stopButton.disabled = true;
      destroyButton.disabled = true;
      state.textContent = "Đã gỡ tiện ích. Tải lại trang để tạo phiên mới.";
    }

    const options = { signal: listeners.signal };
    slider.addEventListener("input", applyRequestedWidth, options);
    startButton.addEventListener("click", startWatching, options);
    stopButton.addEventListener("click", stopWatching, options);
    destroyButton.addEventListener("click", destroy, options);
    applyRequestedWidth();
    startWatching();

    // Nếu tích hợp vào một trang SPA, chủ sở hữu gọi destroy()
    // trước khi gỡ root. Ví dụ này cung cấp nút gỡ thay cho router.
  </script>
</body>
</html>
```

### Đọc thiết kế thay vì chỉ chép mã

**Số yêu cầu và số thực tế được tách riêng.** Thanh trượt yêu cầu border box rộng đến `680px`, nhưng `min(100%, ...)` có thể giới hạn nó trên màn hình nhỏ. `requested` không được dùng làm bằng chứng kích thước thật. Entry là nguồn số đo sau bố cục.

**Chọn quan sát theo content box.** Phân loại “không gian hạn chế” dựa trên diện tích dành cho nội dung. Dòng border chỉ là thông tin bổ sung lấy từ entry, không phải lời hứa sẽ nhận callback cho mọi thay đổi riêng của border.

**Callback chỉ lưu dữ liệu và xếp một công việc.** Nếu có nhiều thông báo trước khi công việc chạy, `latest` giữ dữ liệu mới nhất và chỉ còn một frame đang chờ. Đây là chính sách “trạng thái cuối cùng thắng”, thích hợp cho bảng số đo, không thích hợp nếu bạn cần lưu lịch sử mọi quan sát để phân tích.

**Không ghi kích thước trở lại đích.** `renderLatest()` ghi vào `report`, không đổi padding, font hoặc chiều rộng của `preview`. Vùng báo cáo có chiều cao riêng và cuộn nội bộ để việc báo số không liên tục làm tăng chiều cao trang. Kiểm tra lại quan hệ layout nếu đưa thiết kế này vào một lưới tự định cỡ khác.

**Không dùng dữ liệu đo làm HTML.** `textContent` đủ để hiển thị báo cáo. Ví dụ không cần ghép chuỗi rồi đưa vào `innerHTML`.

**Có hai cấp dọn dẹp.** `stop()` chỉ kết thúc một phiên observer và frame liên quan; các nút vẫn hoạt động. `destroy()` kết thúc cả tiện ích, bao gồm listener. Có cờ riêng cho mỗi phiên nên công việc của phiên cũ không được phép cập nhật UI sau khi phiên đó dừng.

**Không phát thông báo trợ năng cho từng pixel.** Báo cáo cập nhật bằng văn bản nhưng không đặt `aria-live` trên toàn bộ vùng số đo. Chỉ trạng thái bắt đầu/dừng/gỡ là `role="status"`. Mục tiêu là không đọc liên tục hàng chục số khi người dùng kéo thanh trượt.

## 7. Kịch bản tự quan sát trong trình duyệt

Đây là các bước kiểm tra dành cho người học, không phải khẳng định rằng mọi trình duyệt đã được chạy thử bằng bảng này. Mở DevTools để xem cả giao diện và lỗi console.

| Thao tác | Điều cần đối chiếu | Kết luận nếu không đạt |
| --- | --- | --- |
| Tải trang | Có số đo ban đầu sau khi bắt đầu quan sát | Không đòi người dùng kéo thanh trượt mới có dữ liệu |
| Giữ cửa sổ, kéo thanh trượt | Content width đổi; văn bản xuống dòng có thể làm height đổi | Nếu chỉ cập nhật khi đổi cửa sổ, có thể đang dùng nhầm `window.resize` |
| Chọn 400px khi vùng chứa đủ rộng | Border inline gần 400; content width gần 356 | Xem lại padding, border, zoom và ràng buộc thực tế trước khi kết luận sai |
| Thu hẹp cửa sổ rồi yêu cầu 680px | Số yêu cầu có thể lớn hơn border box thật | Không lấy giá trị input thay cho phép đo layout |
| Nhấn Dừng, sau đó kéo | Thẻ đổi nhưng số đo giữ nguyên | Nếu số đo vẫn đổi, kiểm tra observer hoặc frame chưa được dọn |
| Nhấn Bắt đầu lại | Phiên mới có số đo hiện tại; bộ đếm bắt đầu lại | Không tích lũy observer sau mỗi lần bấm |
| Nhấn Gỡ tiện ích | Điều khiển bị vô hiệu, không còn cập nhật | Chỉ `disconnect()` mà không gỡ listener là dọn dẹp chưa đầy đủ |
| Kéo nhanh nhiều lần | UI vẫn sử dụng được, không có chuỗi lỗi vòng lặp | Xem lại công việc trong callback và đường ghi tác động đến đích |

Không kiểm thử bằng cách yêu cầu chính xác “một callback cho một lần thay đổi input”. Bố cục, thời điểm dựng hình và khả năng gom thông báo không tạo hợp đồng như vậy. Hãy kiểm tra trạng thái cuối cùng phù hợp với kích thước đã ổn định.

Để thử giới hạn transform, tạm thêm `transform: scale(0.9)` cho `preview` trong DevTools. Hình hiển thị thay đổi nhưng chỉ transform không phải điều kiện để có thông báo resize. Sau đó bỏ thử nghiệm. Đừng thay đổi code sản phẩm chỉ để làm một bộ đếm callback tăng.

Để thử fallback, dùng một môi trường kiểm thử không cung cấp constructor hoặc tiêm phụ thuộc ở lớp khởi tạo. Không ghi đè `window.ResizeObserver` trên trang làm việc thật chỉ để giả lập. Nhánh fallback của ví dụ chỉ thông báo thiếu khả năng tự đo, không giả vờ cung cấp một polyfill đầy đủ.

## 8. Quản lý nhiều đích và vòng đời thành phần

`unobserve(target)` dừng một đích; `disconnect()` dừng mọi đích trong observer đó. Hai thao tác này khác nhau về phạm vi. Hãy gắn một observer với một chủ sở hữu rõ ràng, chẳng hạn toàn bộ bảng biểu đồ, thay vì tạo một observer mới cho từng lần render. [Các phương thức ResizeObserver](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserver#instance_methods).

Mẫu rút gọn sau dành cho việc điều phối nhiều đích. `onSize` là hàm ứng dụng phải cung cấp; nó phải tôn trọng nguyên tắc không tạo vòng phản hồi. Mẫu không thay thế phần quản lý listener, frame hay tài nguyên riêng bên trong từng `onSize`.

```js
function createSizeRegistry(onSize) {
  const targets = new Set();
  let disposed = false;
  const observer = new ResizeObserver((entries) => {
    if (disposed) return;
    for (const entry of entries) {
      if (!targets.has(entry.target)) continue;
      onSize(entry.target, {
        width: entry.contentRect.width,
        height: entry.contentRect.height,
      });
    }
  });

  return {
    add(target) {
      if (disposed) throw new Error("Registry đã đóng");
      if (targets.has(target)) return;
      observer.observe(target, { box: "content-box" });
      targets.add(target);
    },
    remove(target) {
      observer.unobserve(target);
      targets.delete(target);
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      observer.disconnect();
      targets.clear();
    },
  };
}
```

Ví dụ này dùng `Set` có chủ ý: registry giữ các đích cho đến khi `remove()` hoặc `dispose()` được gọi. Không được viện cớ có garbage collector để bỏ qua dọn dẹp. Nếu chuyển sang `WeakMap` để chứa metadata, observer đang đăng ký đích và các callback còn chờ vẫn cần được xem xét riêng.

Với Web Component, thường bắt đầu quan sát khi kết nối và dọn khi ngắt kết nối. Nếu phần tử được gắn lại, khởi tạo phiên quan sát mới hoặc đăng ký lại một cách có kiểm soát. Không để mỗi lần `connectedCallback()` tạo thêm một observer mà không kết thúc phiên trước. Với SPA, hàm cleanup của màn hình hoặc component là nơi gọi `disconnect()`, hủy frame, bỏ các tham chiếu và listener mà màn hình sở hữu.

Tháo node khỏi DOM không thay cho hợp đồng cleanup của ứng dụng. Cũng không dùng số đo `0` làm tín hiệu duy nhất rằng thành phần đã hết vòng đời: trạng thái ẩn tạm thời và trạng thái bị hủy là hai chuyện khác nhau.

## 9. Trạng thái ẩn, kích thước bằng không và thay đổi nội dung

Một widget có thể bắt đầu trong tab chưa mở, hộp thoại chưa hiện, hoặc khung đang bị thu gọn. Thiết kế nghiệp vụ phải nói rõ nó làm gì khi chiều rộng hoặc chiều cao bằng không: chờ, giữ hình cũ, hay hiển thị placeholder. Không chia cho chiều rộng mà chưa kiểm tra giá trị.

```js
function chooseChartAction({ width, height }) {
  if (!Number.isFinite(width) || !Number.isFinite(height)) {
    return { kind: "invalid" };
  }
  if (width <= 0 || height <= 0) {
    return { kind: "wait" };
  }
  return { kind: "draw", width, height };
}
```

Việc đổi nội dung chỉ cần quan tâm ở đây nếu cuối cùng kích thước hộp được chọn thay đổi. Thay một chữ bằng chữ khác nhưng giữ nguyên hộp không buộc phải tạo thông báo. Một phần tử inline không thay thế cũng không phải đích quan sát kích thước thông thường; nếu cần theo dõi một nhãn, cân nhắc một hộp `inline-block` hoặc một wrapper phù hợp về ngữ nghĩa và layout. [Điều kiện quan sát trong đặc tả](https://drafts.csswg.org/resize-observer/#introduction).

Từ đó, đừng dùng ResizeObserver để suy ra “người dùng vừa sửa nội dung” hay “DOM vừa thêm phần tử”. Nó cung cấp đầu vào về kích thước, không cung cấp nguyên nhân nghiệp vụ. Nếu cần nguyên nhân, giữ trạng thái ở nơi thực hiện thao tác thay đổi.

## 10. Pixel thiết bị và trường hợp canvas

Một CSS pixel không phải lúc nào cũng tương ứng một pixel trong bộ đệm canvas. `devicePixelContentBoxSize` phục vụ các tác vụ cần kích thước content box theo pixel thiết bị. Khả năng này không đồng đều với việc hỗ trợ constructor `ResizeObserver`; cần kiểm tra dữ liệu thực tế và các trình duyệt mục tiêu. [Tài liệu devicePixelContentBoxSize](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserverEntry/devicePixelContentBoxSize).

Với một canvas, nên viết rõ hai hợp đồng:

1. CSS quyết định kích thước hiển thị của canvas hoặc vùng chứa.
2. Bộ đệm vẽ dùng kích thước pixel được tính độc lập, rồi nội dung được vẽ lại.

Không để việc đặt thuộc tính `canvas.width` vô tình quyết định lại kích thước CSS của chính đích quan sát. Đó là một đường phản hồi dễ bị bỏ qua. Việc đổi kích thước bộ đệm cũng đòi hỏi ứng dụng thiết lập lại và vẽ lại trạng thái vẽ cần thiết.

Nếu fallback dùng `Math.round(cssWidth * devicePixelRatio)`, hãy gọi nó là ước lượng cho cấu hình đã chọn, không phải bản sao chính xác tuyệt đối của số đo native. Cần kiểm tra cả zoom, màn hình có mật độ pixel khác nhau và kết quả hiển thị; không chỉ kiểm tra xem thuộc tính có tồn tại. Không cần đưa phần xử lý canvas vào mọi observer thông thường.

## 11. Hiệu năng: tiết kiệm đúng công việc

Giả sử một trang có nhiều thẻ. Hai thiết kế sau có chi phí rất khác:

- Mỗi lần resize, quét toàn bộ DOM, đọc geometry của tất cả thẻ rồi tạo lại toàn bộ biểu đồ.
- Xử lý `entry.target` của những đích có thông báo, cập nhật dữ liệu cần thiết, rồi vẽ lại đúng các biểu đồ liên quan.

Thiết kế thứ hai có phạm vi công việc rõ hơn. Dữ liệu entry đã có sẵn nên không cần gọi thêm một phép đo layout cho cùng thông tin. Khi buộc phải thực hiện phép đo khác, tách phần đọc và phần ghi thay vì luân phiên “đọc geometry → ghi style → đọc geometry” cho từng đích.

Một observer không phải lý do để gửi request Fetch sau mỗi pixel thay đổi. Nếu một dịch vụ thật sự cần cấu hình theo kích thước, hãy đặt chính sách ổn định, hủy request cũ và tránh gửi dữ liệu vượt quá nhu cầu tính năng. Phần lớn việc bố trí lại biểu đồ với dữ liệu đã có nên diễn ra cục bộ.

Với công việc nặng có thể xử lý nền, chỉ chuyển dữ liệu thuần sang Web Worker, không chuyển DOM node hay observer. Luồng giao diện vẫn chịu trách nhiệm quan sát và áp dụng kết quả. Kết quả bất đồng bộ cần mã phiên hoặc số thứ tự để không ghi đè trạng thái mới bằng kết quả tính từ kích thước cũ.

Trước khi tối ưu sâu, hãy đo: callback làm gì, tần suất cập nhật UI ra sao, và phần nào thật sự tốn thời gian. Một bộ đếm callback không phải số đo thời gian tương tác của ứng dụng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Đổi padding nhưng không thấy thông báo mong đợi | Đang quan sát border box cố định; content có thể đổi mà hộp đã đăng ký không đổi | Xác định hộp thực sự là đầu vào; chọn `content-box` nếu thuật toán cần không gian nội dung |
| Chiều rộng lệch đúng khoảng padding và border | Trộn content width với border width nên thuật toán bố trí bị tràn hoặc chừa sai chỗ | Đặt tên và nhãn theo hộp; đối chiếu ca border 400, padding 20, border 2 cho content 356 |
| Đổi transform rồi chờ số resize mới | Nhầm hình chữ nhật hiển thị với kích thước layout; transform đơn thuần không kích hoạt quan sát | Giữ observer cho layout; khi cần hình học hiển thị, đo bằng phương thức phù hợp như `getBoundingClientRect()` |
| Nhiều thẻ nhưng chỉ thẻ đầu được cập nhật | Luôn dùng `entries[0]` khiến bỏ sót các target khác trong lô | Duyệt toàn bộ entries và định tuyến bằng `entry.target` |
| UI giật và console lặp lỗi loop | Callback ghi ngược kích thước đích theo quy tắc tiếp tục thay đổi, tạo vòng phản hồi | Vẽ đồ thị phụ thuộc, cắt đường ghi ngược hoặc chứng minh giá trị đích ổn định; không chỉ giấu lỗi hay thêm rAF |
| Rời màn hình rồi UI vẫn bị ghi | Chỉ disconnect observer nhưng còn frame hoặc tác vụ cũ giữ quyền ghi | Đóng phiên trước, disconnect, hủy công việc chờ và kiểm tra cờ phiên ngay trước khi áp dụng |
| Thẻ đang đổi nhưng báo cáo trông như sai | Nhầm trạng thái đã dừng hoặc số yêu cầu với số đo layout đã ổn định | Hiển thị trạng thái rõ, đánh dấu số cũ khi dừng và không lấy input làm số đo |
| Fallback ghi nhãn border cho content width | Ép hai hợp đồng khác nhau thành một làm người dùng tin số đo không tồn tại | Báo thiếu `borderBoxSize` và chỉ dùng content width cho đúng tác vụ content |

Một quy trình sửa lỗi hiệu quả là: xác định đích → xác định hộp → xác định hệ trục và đơn vị → xác nhận kích thước thực sự đổi → kiểm tra callback → kiểm tra phần áp dụng kết quả → kiểm tra cleanup. Đổi nhiều thứ cùng lúc sẽ làm mất dấu nguyên nhân.

## Bài thực hành

Bốn ca dưới đây độc lập; mỗi ca dùng trang hoặc fixture mới. Mỗi bài phải nêu đầu ra và giải thích lựa chọn, không chỉ chụp một con số từ DevTools.

### Bài 1 — Lựa chọn hộp và phép tính

Một thẻ có `box-sizing: border-box`, border box rộng `520 CSS px`, padding trái phải mỗi bên `16 CSS px`, border mỗi bên `3 CSS px`. Không có thanh cuộn. Thuật toán chia nội dung thành hai vùng bằng nhau, có khoảng cách `12 CSS px` giữa chúng.

1. Cần đo hộp nào?
2. Mỗi vùng nội dung rộng bao nhiêu?
3. Nếu tăng padding nhưng giữ nguyên border box, nên quan sát hộp nào để thuật toán được cập nhật?

### Bài 2 — Cleanup có thể gọi nhiều lần

Cho một root đã gắn vào document, bên trong có `#preview` và `#report`; constructor ResizeObserver có sẵn. Viết `mountSizeDisplay(root)` trả về hàm `dispose`, chỉ cần hiển thị content width/height, không cần các nút của sản phẩm mẫu. Callback nhận hai entry liên tiếp cho preview với số đo `300 × 120` rồi `310 × 120` trước khi frame chạy. Yêu cầu: chỉ một frame chờ, đầu ra cuối là `310 × 120 CSS px`; gọi `dispose()` hai lần không lỗi; callback mô phỏng cũ và frame cũ sau dispose không đổi báo cáo. Không dùng observer toàn cục cho mọi root.

### Bài 3 — Ngưỡng không dao động

Một biểu đồ chuyển sang chế độ gọn khi content width nhỏ hơn `340 CSS px` và chỉ trở lại chế độ đầy đủ khi lớn hơn `360 CSS px`. Trong khoảng `[340, 360]`, nó giữ chế độ cũ.

Viết một hàm thuần nhận `previousMode` và `width`. Với trạng thái ban đầu `full`, tìm chuỗi kết quả cho các giá trị: `370, 339, 350, 361, 355`. Sau đó giải thích vì sao hai ngưỡng chỉ giúp ổn định chuyển trạng thái, không tự sửa mọi vòng lặp layout.

### Bài 4 — Chứng minh không phụ thuộc vào cửa sổ

Trong một trang mới dùng sản phẩm mẫu, giữ viewport đủ rộng để chứa vùng `600 CSS px`, bọc riêng preview vào `#preview-region` có chiều rộng `600px` và `max-inline-size: 100%`. Giữ thanh trượt ở `440px`; thêm nút bên ngoài vùng quan sát để đổi vùng chứa qua lại `600px` và `300px` mà không resize cửa sổ. Đầu ra cần có: đoạn cài đặt nút, bảng dự đoán content width ở hai trạng thái, và cách đối chiếu khi theo dõi / đã dừng / bắt đầu lại. Không gửi dữ liệu đo ra mạng. Nếu chỉ muốn đổi trình bày thẻ con, nêu một phương án container query thay JavaScript.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1:** Content width là `520 - 2 × 16 - 2 × 3 = 482 CSS px`. Sau khi trừ khoảng cách, mỗi vùng là `(482 - 12) / 2 = 235 CSS px`. Thuật toán dùng `content-box`; tăng padding có thể làm nội dung hẹp lại dù border box đứng yên.

**Bài 2:** Cần một cờ đóng phiên, `disconnect()`, hủy frame đang chờ, bỏ listener do phiên tạo và chặn mọi công việc cũ trước khi ghi UI. Chỉ kiểm tra node còn trong tài liệu là chưa đủ: node có thể vẫn ở đó nhưng đã thuộc phiên mới. Một lời giải tối thiểu cho hợp đồng riêng của bài 2:

```js
function mountSizeDisplay(root) {
  const preview = root.querySelector("#preview");
  const report = root.querySelector("#report");
  const view = root.ownerDocument.defaultView;
  if (!preview || !report || typeof view?.ResizeObserver !== "function") {
    throw new Error("Thiếu phần tử hoặc ResizeObserver");
  }
  let disposed = false;
  let frameId = null;
  let latest = null;
  const observer = new view.ResizeObserver((entries) => {
    if (disposed) return;
    for (const entry of entries) {
      if (entry.target === preview) {
        latest = {
          width: entry.contentRect.width,
          height: entry.contentRect.height,
        };
      }
    }
    if (!latest || frameId !== null) return;
    frameId = view.requestAnimationFrame(() => {
      frameId = null;
      if (disposed || !latest || !preview.isConnected ||
          !root.contains(preview)) return;
      report.textContent = `${latest.width} × ${latest.height} CSS px`;
    });
  });
  observer.observe(preview, { box: "content-box" });
  return function dispose() {
    if (disposed) return;
    disposed = true;
    observer.disconnect();
    if (frameId !== null) view.cancelAnimationFrame(frameId);
    frameId = null;
    latest = null;
  };
}
```

Hàm này không tạo listener nên không có listener riêng để hủy. Kiểm thử lần một bằng cách chạy frame sau hai entry: báo cáo chỉ nhận số mới nhất. Kiểm thử độc lập lần hai bằng cách dispose trước khi chạy frame: báo cáo không đổi dù harness cố gọi lại callback cũ; cờ `disposed` là lớp chặn cuối.

**Bài 3:** Chuỗi là `full, compact, compact, full, full`. Hàm chuyển trạng thái có thể viết như sau:

```js
function nextMode(previousMode, width) {
  if (!Number.isFinite(width) || width < 0) {
    throw new RangeError("width phải là số hữu hạn không âm");
  }
  if (previousMode !== "full" && previousMode !== "compact") {
    throw new TypeError("Chế độ không hợp lệ");
  }
  if (previousMode === "full" && width < 340) return "compact";
  if (previousMode === "compact" && width > 360) return "full";
  return previousMode;
}
```

Hai ngưỡng chỉ tạo vùng giữ trạng thái. Nếu thay đổi chế độ vẫn làm kích thước nhảy qua cả hai ngưỡng theo hai hướng, vòng phản hồi vẫn tồn tại. Cần xem quan hệ phụ thuộc của layout chứ không chỉ thay hằng số.

**Bài 4:** Khi đang theo dõi, số đo cuối cùng phải phản ánh hộp mới dù cửa sổ không đổi. Khi dừng, hộp vẫn có thể đổi nhờ CSS nhưng báo cáo giữ số cũ. Đó là hai cơ chế độc lập, không phải một lỗi của observer. Với giả định không có thanh cuộn trong preview: vùng chứa 600px cho border width 440 và content width 396; vùng 300px giới hạn border width 300 và content width 256. Nếu layout bị ràng buộc khác, kiểm tra ràng buộc trước khi so sánh.

| Vùng chứa | Border width thực tế | Content width dự đoán |
| --- | --- | --- |
| 600 CSS px | 440 CSS px | 396 CSS px |
| 300 CSS px | 300 CSS px | 256 CSS px |

Có thể thêm markup sau bên trong `#size-demo` trước phần số đo, chuyển nguyên article `#preview` vào div vùng chứa. Nút nằm ngoài vùng đó:

```html
<button id="toggle-region" type="button">Đổi vùng chứa 600 / 300</button>
<div id="preview-region" style="inline-size: 600px; max-inline-size: 100%">
  <!-- Di chuyển nguyên article có id preview của ví dụ vào đây. -->
</div>
```

Thêm vào script module của ví dụ sau khi đã khai báo `listeners`; nó dùng chính signal của tiện ích để nút cũng được dọn khi destroy:

```js
const region = root.querySelector("#preview-region");
const regionButton = root.querySelector("#toggle-region");
let narrowRegion = false;
regionButton.addEventListener("click", () => {
  narrowRegion = !narrowRegion;
  region.style.inlineSize = narrowRegion ? "300px" : "600px";
}, { signal: listeners.signal });
```

Đang theo dõi: chờ layout ổn định rồi đối chiếu 396/256, không yêu cầu đúng một callback mỗi click. Dừng trước khi đổi vùng: báo cáo giữ số cũ; bắt đầu lại: báo số hiện tại của phiên mới. Nếu thay vì cần số để tính toán, mục tiêu chỉ là đổi một/hai cột của thẻ con, đặt `container-type: inline-size` trên vùng chứa và dùng `@container` như phần 1.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể lấy số đo bằng cách đọc giá trị trả về của `observe()` ngay sau khi gọi?
2. Chọn `box: "border-box"` có khiến entry chỉ còn trường `borderBoxSize` không? Điều gì thật sự được chọn?
3. Trong chế độ viết dọc, vì sao đặt tên `width = borderBoxSize[0].inlineSize` có thể làm sai thuật toán?
4. Vì sao đổi riêng `transform: scale(...)` không phải một phép thử đủ để chứng minh observer bị hỏng?
5. Đưa thao tác ghi UI vào rAF có tự bảo đảm quy tắc thay đổi kích thước đã hội tụ không?
6. Với observer theo dõi nhiều target, `unobserve(one)` khác `disconnect()` ở đâu, và vì sao cả hai không tự hủy rAF do ứng dụng tạo?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. `observe()` trả về `undefined`, không phải số đo; nó đăng ký quan sát. Thiết kế phải chờ callback có dữ liệu và có trạng thái chờ ban đầu.
2. Không. Tùy chọn chọn hộp có thay đổi dùng làm điều kiện thông báo, không cắt entry thành một trường; vẫn đọc đúng trường cần dùng và không kỳ vọng callback cho thay đổi chỉ ở hộp khác.
3. `inlineSize` theo trục dòng chữ, không cố định là chiều ngang vật lý. Thuật toán cần giữ trục logic hoặc chuyển đổi có chủ đích, thay vì đổi tên rồi giả định hai đại lượng bằng nhau.
4. Transform thay đổi hình học hiển thị mà không nhất thiết đổi kích thước layout được quan sát. Cần kiểm tra hộp thật sự thay đổi; nếu cần hình chữ nhật hiển thị thì dùng phép đo đúng ngữ nghĩa.
5. Không. rAF thay thời điểm áp dụng và có thể gom công việc; quy tắc tiếp tục tăng kích thước vẫn không có điểm dừng. Hãy cắt phản hồi hoặc chứng minh trạng thái đích ổn định.
6. `unobserve(one)` chỉ bỏ đích đó; `disconnect()` bỏ mọi đích của observer. rAF là công việc ứng dụng đã đăng ký riêng nên cleanup phải hủy nó và thu hồi quyền ghi của phiên cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ target, hộp được quan sát, hệ trục và đơn vị của đầu vào thuật toán.
- [ ] Chứng minh cần số đo JavaScript thay vì chỉ cần một container query cho trình bày.
- [ ] Có trạng thái chờ dữ liệu; không dùng return của observe hoặc giá trị input làm số đo layout.
- [ ] Duyệt lô entries theo target; chỉ dùng phần tử đầu của dãy BoxSize trong hợp đồng đơn mảnh đã công bố.
- [ ] Ca đổi vùng chứa không resize cửa sổ cập nhật đúng số cuối sau khi layout ổn định.
- [ ] Ca border 400, padding 20, border 2 cho content gần 356 dưới đúng giả định, không gắn nhãn lẫn hai hộp.
- [ ] Đồ thị phụ thuộc không có đường ghi ngược không hội tụ; kiểm tra console khi kéo nhanh.
- [ ] Chỉ còn tối đa một frame chờ cho chính sách giữ số mới nhất, và không làm việc nặng không cần thiết trong callback.
- [ ] Dừng rồi đổi kích thước không ghi số mới; bắt đầu lại tạo đúng một phiên; dispose hai lần an toàn.
- [ ] Cleanup đóng phiên, disconnect và hủy frame/listener thuộc quyền sở hữu; callback cũ không còn được ghi UI.
- [ ] Thiếu constructor hoặc số đo border có thông báo trung thực; trường hợp kích thước 0 có chính sách riêng trước phép chia/vẽ.
- [ ] Báo cáo dùng textContent, không gửi số đo ra mạng và không đọc liên tục mọi pixel qua vùng aria-live.

## Kết luận

Để dùng `ResizeObserver` đúng, cần chốt bốn điều: đích nào được quan sát, hộp nào là đầu vào, số đo thuộc hệ trục/đơn vị nào, và ai chịu trách nhiệm dọn dẹp. Giữ callback ngắn, ưu tiên CSS cho trình bày thuần túy và không để đầu ra kích thước quay lại điều khiển chính đầu vào theo một vòng lặp không có điểm dừng.

## Tài liệu tham khảo

- [CSSWG — Resize Observer Module Level 1](https://drafts.csswg.org/resize-observer/): đặc tả đang phát triển; đối chiếu API và mô hình quan sát.
- [MDN — ResizeObserver](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserver): constructor, dừng quan sát và lỗi vòng lặp.
- [MDN — observe()](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserver/observe): lựa chọn `box`.
- [MDN — ResizeObserverEntry](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserverEntry): các trường kết quả.
- [MDN — borderBoxSize](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserverEntry/borderBoxSize): dãy kích thước và trục logic.
- [MDN — devicePixelContentBoxSize](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserverEntry/devicePixelContentBoxSize): số đo pixel thiết bị và khả năng hỗ trợ.
- [MDN — CSS container queries](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Containment/Container_queries): phương án CSS cho thay đổi trình bày theo vùng chứa.
- [MDN — getBoundingClientRect()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect): phép đo hình học so với viewport.
