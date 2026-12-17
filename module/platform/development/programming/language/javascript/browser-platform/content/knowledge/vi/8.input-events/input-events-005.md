# Pointer capture, pointercancel và vòng đời thao tác kéo

> **Trọng tâm bài học:** Thiết kế vòng đời một lượt kéo từ lúc nhận con trỏ đến khi xác nhận hoặc hoàn tác, kể cả khi capture thất bại hay mất giữa chừng. **Nguyên tắc cốt lõi:** Capture chỉ định tuyến luồng pointer; ứng dụng phải tự giữ chủ sở hữu, tách preview khỏi committed và thu hồi quyền cập nhật đúng một lần.

## Mục tiêu học tập

- Phân biệt pointer capture với capture của listener và với khóa con trỏ.
- Dự đoán hậu điều kiện của pointerup, pointercancel và lostpointercapture trong từng trạng thái.
- Tính vị trí từ mốc đầu và tọa độ cuối, có giới hạn theo miền của track.
- Thiết kế một cửa kết thúc gọi lặp an toàn, không xác nhận lại hoặc hoàn tác kết quả đã chấp nhận.
- Dọn lượt kéo, capture và công việc chờ khi hình học đổi hoặc thành phần kết thúc.
- Kiểm chứng đường không cần kéo và tách kết quả mock khỏi hành vi cử chỉ thật.

## 1. Kéo là một phiên có điểm kết thúc, không phải một công thức tọa độ

Một thẻ xem trước có thể đi theo chuột rất đúng cho đến khi người dùng kéo ra ngoài thẻ rồi thả. Nếu mã chỉ nghe `pointermove` và `pointerup` theo kết quả trỏ thông thường, thẻ có thể bỏ lỡ phần cuối của thao tác. Giao diện tiếp tục mang trạng thái “đang kéo”, nút điều khiển bị khóa hoặc lần kéo sau dùng nhầm mốc cũ.

Trong bài này, ta xây dựng một thẻ di chuyển ngang trong vùng thử nghiệm. Vị trí chỉ là số pixel CSS cục bộ, không có dữ liệu cá nhân, tải mạng hay lưu trữ. Vấn đề chính là quyền sở hữu của **một lượt kéo**:

- Sự kiện nào được nhận làm đầu vào bắt đầu?
- Con trỏ nào đang sở hữu lượt đó?
- Phần tử nào cần tiếp tục nhận sự kiện khi con trỏ đi khỏi nó?
- Khi nào vị trí xem trước trở thành kết quả đã xác nhận?
- Khi nào phải bỏ bản xem trước và trả về kết quả trước đó?
- Ai hủy lượt kéo khi thành phần không còn hoạt động?

Ta chọn chính sách rõ ràng cho ví dụ: **thả bình thường thì xác nhận; bị hủy hoặc mất quyền theo dõi giữa chừng thì hoàn tác phần xem trước**. Đây là lựa chọn của ứng dụng mẫu, không phải kết quả mà Pointer Events tự áp đặt cho mọi sản phẩm. Trình sửa hình có thể giữ bản nháp khác với bảng sắp xếp; cả hai vẫn cần định nghĩa kết thúc nhất quán.

Kiến thức cần có là listener, `pointerId`, tọa độ `clientX`, biến trạng thái và cập nhật DOM. Không cần thư viện kéo thả. Pointer capture cũng không phải HTML Drag and Drop: bài không dùng `draggable`, `dragstart` hay `DataTransfer`.

## 2. Capture đổi đích nhận sự kiện, không khóa thiết bị

### Chọn đúng nghĩa của từ capture

`element.setPointerCapture(pointerId)` yêu cầu chuyển các sự kiện pointer tiếp theo của ID đó về một phần tử cụ thể, thay vì chỉ dựa vào phần tử nằm dưới tọa độ. Vì vậy tay nắm nhỏ vẫn có thể theo dõi lượt kéo khi người dùng đi ra ngoài hình của nó. Phương thức trả về `undefined`, không phải một object phiên kéo. ID không còn hoạt động có thể gây `NotFoundError`; phần gọi cần có đường thất bại thay vì khóa UI trước rồi bỏ quên. [MDN: setPointerCapture()](https://developer.mozilla.org/en-US/docs/Web/API/Element/setPointerCapture)

Đây là **pointer capture**, khác với `{ capture: true }` của `addEventListener()`. Tùy chọn listener chọn lượt tham gia đường phân phối; pointer capture thay đích nhận cho một con trỏ. Một listener bubble vẫn có thể nhận sự kiện của phần tử đang giữ pointer capture.

Capture không di chuyển con trỏ hệ điều hành, không giữ người dùng trong trang và không bảo đảm mọi sự kiện ngoài trình duyệt sẽ đến ứng dụng. Không lấy nó làm thay thế cho nhánh hủy hoặc chính sách mất focus.

### Yêu cầu, quan sát và giải phóng

Ba phương thức được dùng với cùng một `pointerId`:

| API | Câu hỏi hoặc hành động của mã ứng dụng |
| --- | --- |
| `setPointerCapture(id)` | Yêu cầu phần tử giữ luồng pointer này |
| `hasPointerCapture(id)` | Kiểm tra trạng thái capture của phần tử đối với ID đó |
| `releasePointerCapture(id)` | Chủ động bỏ capture đang giữ cho ID đó |

`hasPointerCapture()` trả boolean. Trong mô hình chuẩn, nó xét đích capture đang chờ; `true` ngay sau yêu cầu không có nghĩa callback `gotpointercapture` đã chạy đồng bộ. Dùng nó để kiểm tra yêu cầu của mình, không dùng làm biến duy nhất biểu diễn toàn bộ nghiệp vụ kéo. [MDN: hasPointerCapture()](https://developer.mozilla.org/en-US/docs/Web/API/Element/hasPointerCapture)

`gotpointercapture` cho biết phần tử nhận capture. Trong ví dụ, sự kiện này chỉ đổi dòng chẩn đoán. Nó không khởi tạo lượt kéo thứ hai, không ghi đè mốc bắt đầu và không xác nhận kết quả. [MDN: gotpointercapture](https://developer.mozilla.org/en-US/docs/Web/API/Element/gotpointercapture_event)

`releasePointerCapture()` bỏ capture cho ID cụ thể; gọi với ID không hoạt động có thể ném lỗi. Cleanup kiểm tra quyền đang giữ, thử giải phóng và vẫn kết thúc trạng thái ứng dụng ngay cả khi luồng nền tảng đã kết thúc trước. Không để lỗi giải phóng ngăn việc mở lại các nút. [MDN: releasePointerCapture()](https://developer.mozilla.org/en-US/docs/Web/API/Element/releasePointerCapture)

Một số đầu vào chạm có capture ngầm. Mã không nên dựa vào việc quan sát chuột rồi suy ra mọi thiết bị giống hệt. Theo chuẩn, capture đòi hỏi pointer ở trạng thái nút đang hoạt động; phần tử nhận cần còn nối với document hợp lệ. Sau `pointerup` hoặc `pointercancel`, trình duyệt tự giải phóng capture và phát `lostpointercapture` khi cần. [W3C Pointer Events: pointer capture](https://www.w3.org/TR/pointerevents3/#pointer-capture)

### Con trỏ nào thuộc lượt hiện tại?

Giữ `pointerId` trong object phiên rồi so sánh ở **mọi** nhánh move, up, cancel và lost. ID giúp nối sự kiện của lượt hiện tại; không dùng làm danh tính thiết bị hay người dùng. Không suy thiết bị từ độ lớn của con số. [MDN: pointerId](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/pointerId)

Bộ điều khiển mẫu nhận `button === 0`, bỏ pointer không primary và chỉ cho một `active` cùng lúc. `isPrimary` có ý nghĩa theo loại pointer, không phải khóa độc quyền toàn trang: chuột và chạm có thể đồng thời đều primary. Chính biến `active` mới ngăn hai lượt cùng điều khiển thẻ. [MDN: isPrimary](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/isPrimary)

## 3. Phân biệt thả bình thường, hủy luồng và mất capture

### pointerup: một đường xác nhận của ứng dụng mẫu

Khi nhận `pointerup` đúng ID, ví dụ đọc tọa độ cuối rồi mới xác nhận. Không chỉ lưu vị trí của `pointermove` gần nhất, vì sự kiện thả có thể mang tọa độ mới hơn phần đã vẽ.

Thứ tự kết thúc được thiết kế như sau:

1. Kiểm tra object phiên vẫn là `active`.
2. Bỏ `active` để phiên mất quyền ghi tiếp.
3. Chép vị trí xem trước vào `committed` nếu đây là nhánh xác nhận.
4. Vẽ lại trạng thái nghỉ và mở các điều khiển.
5. Thử giải phóng capture của đúng ID.

Việc bỏ `active` trước bước giải phóng rất quan trọng. Khi thông báo mất capture đến sau đó, handler thấy không còn lượt đang chờ nên không hoàn tác kết quả vừa xác nhận.

### pointercancel: chấm dứt mà không diễn giải thành thành công

`pointercancel` có thể xuất hiện khi trình duyệt chuyển sang xử lý cử chỉ cuộn/phóng, có gián đoạn phần cứng hoặc đánh giá luồng pointer không còn tiếp tục phù hợp. Lý do cụ thể không được mã trong bài đoán từ một dòng tọa độ. Đừng chờ thêm `pointerup` như điều kiện bắt buộc mới chịu dọn. [MDN: pointercancel](https://developer.mozilla.org/en-US/docs/Web/API/Element/pointercancel_event)

Ví dụ dùng sự kiện này để bỏ preview và giữ `committed`. Thao tác hủy không báo “đã di chuyển”, không tăng bộ đếm xác nhận và không lấy tọa độ của cancel làm điểm thả.

### lostpointercapture: mất quyền nhận, không tự nói đã hoàn tất

`lostpointercapture` được phát khi capture bị giải phóng. Sự kiện này có thể theo sau kết thúc bình thường, hoặc xảy ra khi lượt của ứng dụng vẫn đang mở. Bởi vậy, chỉ dựa vào tên sự kiện để gọi hàm lưu sẽ nhầm hai trường hợp. [MDN: lostpointercapture](https://developer.mozilla.org/en-US/docs/Web/API/Element/lostpointercapture_event)

Chính sách của mẫu:

| Trạng thái ứng dụng lúc nhận lost | Cách xử lý |
| --- | --- |
| Không còn `active` | Không làm gì; lượt trước đã có người kết thúc |
| Có `active` nhưng ID khác | Bỏ qua, không đụng lượt đang sở hữu |
| Đúng ID và lượt còn mở | Hoàn tác preview, kết thúc lượt |

Không tự gọi capture lại từ `lostpointercapture` để “giành” con trỏ. Nếu một chủ sở hữu khác đã nhận hoặc luồng đã kết thúc, làm vậy che đi xung đột vòng đời. Muốn thao tác tiếp, chờ một đầu vào bắt đầu mới hợp lệ.

`pointerleave` cũng không được dùng làm lệnh hoàn tác trong mẫu. Đi ra khỏi hình của thẻ là tình huống mà capture cần hỗ trợ, không phải bằng chứng người dùng yêu cầu dừng.


### Sơ đồ quyền cập nhật của một lượt

Sơ đồ mô tả chính sách mẫu, không khẳng định thứ tự mọi sự kiện phần cứng. Các sự kiện sai ID không đi vào cửa kết thúc; chúng bị bỏ qua trước đó.

```mermaid
flowchart TD
    A["Nhận pointerdown hợp lệ khi đang nghỉ"] --> B["Tạo object phiên và giữ mốc committed"]
    B --> C["Yêu cầu capture cho đúng ID"]
    C --> D{"Yêu cầu thành công?"}
    D -->|Không| X["Kết thúc không xác nhận"]
    D -->|Có| E["Move đúng phiên cập nhật preview có giới hạn"]
    E --> F{"Nguồn kết thúc của lượt?"}
    F -->|Up hợp lệ| G["Tính lại preview từ tọa độ cuối"]
    G --> H["Bỏ active và chép preview sang committed đúng một lần"]
    F -->|Cancel hoặc lost bất ngờ| X
    F -->|Ẩn trang hoặc hình học đổi| X
    X --> I["Bỏ active và giữ committed"]
    H --> J["Vẽ trạng thái nghỉ, đồng bộ điều khiển và thử release"]
    I --> J
    J --> K["Lost hoặc callback cũ không còn quyền tác động"]
    L["Chủ sở hữu dispose view"] --> X
    L --> M["Abort listener và khóa điều khiển của instance"]
```

Nhánh dispose chỉ đi qua hủy khi có phiên còn mở; khi đã nghỉ, nó chỉ thu hồi listener và khóa hành vi. Sau resize, committed còn được giới hạn về miền mới mà không tăng bộ đếm. Vì thế “không xác nhận” không luôn có nghĩa tọa độ phải giữ nguyên khi miền hợp lệ đã đổi.

## 4. Khai báo cử chỉ và giữ riêng bản xem trước

### touch-action cần có trước khi người dùng bắt đầu

Với thẻ chỉ kéo ngang, CSS mẫu dùng `touch-action: pan-y pinch-zoom`: dành hướng cuộn dọc và phóng bằng cử chỉ cho trình duyệt, còn mã xử lý thay đổi ngang. Nếu trình duyệt nhận cử chỉ thuộc quyền của nó, đường hủy vẫn phải hoạt động. Thay `touch-action` trong `pointerdown` không đổi quyết định của cử chỉ đã bắt đầu; cấu hình của các tổ tiên liên quan cũng có ảnh hưởng. [MDN: touch-action](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/touch-action)

Không đặt `touch-action: none` lên cả `body` chỉ để một thẻ kéo dễ hơn. Phạm vi tương tác càng nhỏ càng dễ kiểm tra tác động với cuộn, phóng và nội dung khác. `user-select: none` trong mẫu chỉ nằm trên thẻ kéo, không ngăn chọn văn bản toàn tài liệu.

### Hai giá trị giúp hoàn tác đơn giản

- `committed`: vị trí đã chấp nhận trước khi lượt mới bắt đầu.
- `preview`: vị trí đang vẽ; có thể thay đổi nhiều lần trong cùng một lượt.

Một phiên lưu thêm `startClientX`, `startX` và giới hạn hình học lúc bắt đầu. Phép tính của mẫu là:

```js
function projectX(session, clientX) {
  const next = session.startX + clientX - session.startClientX;
  return Math.round(Math.min(session.max, Math.max(0, next)));
}
```

Đây là phép tính cho track ngang, không có transform co giãn hay xoay ở tổ tiên. `clientX` và độ lệch CSS của thẻ được coi là cùng hệ quy chiếu trong bố cục đó. Nếu đưa vào canvas co giãn, vùng có CSS transform hoặc hệ tọa độ khác, phải chuyển hệ trước; thêm `scrollX` tùy tiện không giải quyết mọi trường hợp.

Ví dụ cố ý hủy lượt nếu giới hạn ngang đổi giữa chừng. Nhờ vậy, nó không trộn một mốc kéo cũ với một track mới. Khi không còn kéo, giá trị xác nhận được giới hạn lại theo chiều rộng hiện có. Với thay đổi bố cục do ứng dụng tự gây ra mà không tạo `window.resize`, chủ sở hữu cần gọi hàm đồng bộ bố cục hoặc tích hợp observer riêng.

## 5. Ví dụ hoàn chỉnh: thẻ kéo ngang có xác nhận và hoàn tác

Tạo file `pointer-drag.html`, chép toàn bộ mã rồi mở bằng trình duyệt hỗ trợ Pointer Events. Bản mẫu không tải thư viện, không gọi dịch vụ, không lưu lịch sử tọa độ và không gửi dữ liệu. Thẻ chỉ có một trục; nó không phải một slider ARIA tự chế.

Dữ kiện ban đầu: vị trí mong muốn là `40` pixel CSS, được giới hạn theo track thực tế. Số vị trí đã xác nhận bắt đầu bằng `0`. Người dùng có thể kéo, hoặc nhập số rồi bấm áp dụng, hoặc bấm hai nút dịch `10` pixel. Trên track đủ rộng, kéo sang vị trí `90` và thả phải cho `committed = 90`, bộ đếm thành `1`. Kéo tiếp tới preview `140` rồi hủy phải giữ `committed = 90` và bộ đếm vẫn `1`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Vòng đời một lượt kéo ngang</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      margin: 1.5rem;
      color: #182332;
      background: #f5f7fa;
    }
    #demo {
      max-width: 40rem;
      padding: 1rem;
      background: white;
      border: 1px solid #8190a3;
      border-radius: .5rem;
    }
    .rail {
      position: relative;
      height: 8rem;
      padding: 0;
      border: 0;
      overflow: hidden;
      outline: 1px solid #66778d;
      background: #edf2f8;
    }
    .card {
      position: absolute;
      left: 0;
      top: 1.5rem;
      box-sizing: border-box;
      width: 112px;
      padding: .6rem;
      border: 2px solid #294fa3;
      border-radius: .4rem;
      background: #e3ecff;
      cursor: grab;
      user-select: none;
      touch-action: pan-y pinch-zoom;
    }
    .card[data-dragging="true"] {
      cursor: grabbing;
      border-style: dashed;
    }
    .card span { display: block; }
    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: .6rem;
      align-items: center;
      margin-block: 1rem;
    }
    input { width: 6rem; }
    button, input { font: inherit; padding: .4rem; }
    button:focus-visible, input:focus-visible {
      outline: 3px solid #7e3caa;
      outline-offset: 2px;
    }
    .values { font-variant-numeric: tabular-nums; }
  </style>
</head>
<body>
<section id="demo" aria-labelledby="heading">
  <h1 id="heading">Di chuyển thẻ xem trước</h1>
  <p id="help">
    Kéo thẻ theo chiều ngang rồi thả để xác nhận.
    Bạn cũng có thể dùng ô vị trí hoặc hai nút dịch chuyển bên dưới.
    Nếu lượt bị hủy, thẻ trở về vị trí đã xác nhận.
  </p>
  <div class="rail" id="rail">
    <div class="card" id="card" data-dragging="false">
      <strong>Bài DOM</strong>
      <span>Kéo ngang</span>
    </div>
  </div>
  <p class="values" id="position"></p>
  <p id="captureState">Không có lượt kéo.</p>
  <div class="controls">
    <button type="button" id="left">Trái 10 px</button>
    <button type="button" id="right">Phải 10 px</button>
    <label for="value">Vị trí (px)</label>
    <input type="number" id="value" min="0" step="1" required>
    <button type="button" id="apply">Áp dụng vị trí</button>
  </div>
  <div class="controls">
    <button type="button" id="cancel" disabled>Hủy lượt kéo</button>
    <button type="button" id="dispose">Gỡ hành vi demo</button>
  </div>
  <p role="status" id="message"></p>
</section>
<script type="module">
function mountDrag(root) {
  const rail = root.querySelector("#rail");
  const card = root.querySelector("#card");
  const position = root.querySelector("#position");
  const captureState = root.querySelector("#captureState");
  const message = root.querySelector("#message");
  const valueInput = root.querySelector("#value");
  const left = root.querySelector("#left");
  const right = root.querySelector("#right");
  const apply = root.querySelector("#apply");
  const cancel = root.querySelector("#cancel");
  const disposeButton = root.querySelector("#dispose");
  const host = new AbortController();
  const options = { signal: host.signal };
  const supportsCapture = "PointerEvent" in window &&
    typeof card.setPointerCapture === "function" &&
    typeof card.hasPointerCapture === "function" &&
    typeof card.releasePointerCapture === "function";

  let disposed = false;
  let active = null;
  let limit = readMax();
  let committed = fit(40);
  let preview = committed;
  let confirmations = 0;

  function readMax() {
    return Math.max(0, rail.clientWidth - card.offsetWidth);
  }

  function fit(x) {
    return Math.round(Math.min(limit, Math.max(0, x)));
  }

  function announce(text) {
    message.textContent = text;
  }

  function draw(x) {
    preview = x;
    card.style.transform = `translateX(${x}px)`;
    position.textContent =
      `Xem trước: ${preview}px; đã xác nhận: ${committed}px; ` +
      `số lần xác nhận: ${confirmations}; giới hạn: 0–${limit}px.`;
  }

  function syncControls() {
    const editing = active !== null;
    for (const control of [left, right, valueInput, apply]) {
      control.disabled = disposed || editing;
    }
    valueInput.max = String(limit);
    valueInput.value = String(committed);
    cancel.disabled = disposed || !editing;
    disposeButton.disabled = disposed;
    card.dataset.dragging = String(editing);
  }

  function releaseOwned(id) {
    try {
      if (card.hasPointerCapture(id)) {
        card.releasePointerCapture(id);
      }
    } catch {
      // Luồng pointer có thể đã kết thúc; UI vẫn phải được dọn.
    }
  }

  function finish(session, accept, text) {
    if (active !== session) return false;
    active = null;
    if (accept) {
      committed = preview;
      confirmations += 1;
    }
    draw(committed);
    syncControls();
    captureState.textContent = "Không có lượt kéo.";
    releaseOwned(session.id);
    announce(text);
    return true;
  }

  function cancelActive(text) {
    const session = active;
    if (session) finish(session, false, text);
  }

  function refreshLayout() {
    if (disposed) return;
    const next = readMax();
    if (next === limit) return;
    cancelActive("Đã hủy lượt kéo vì kích thước vùng thay đổi.");
    limit = next;
    committed = fit(committed);
    draw(committed);
    syncControls();
  }

  function project(session, clientX) {
    return Math.round(Math.min(session.max, Math.max(0,
      session.startX + clientX - session.startClientX
    )));
  }

  function currentSession(event) {
    if (disposed || !active || event.pointerId !== active.id) {
      return null;
    }
    return active;
  }

  function geometryStillMatches(session) {
    if (readMax() === session.max) return true;
    cancelActive("Đã hủy lượt kéo vì kích thước vùng thay đổi.");
    refreshLayout();
    return false;
  }

  function onDown(event) {
    if (disposed || active || !supportsCapture ||
        event.button !== 0 || !event.isPrimary) return;
    if (!Number.isFinite(event.clientX)) return;
    refreshLayout();
    if (limit === 0) {
      announce("Vùng hiện tại không còn khoảng trống để kéo ngang.");
      return;
    }
    const session = {
      id: event.pointerId,
      startClientX: event.clientX,
      startX: committed,
      max: limit
    };
    active = session;
    try {
      card.setPointerCapture(session.id);
      if (!card.hasPointerCapture(session.id)) {
        finish(session, false, "Không giữ được capture; chưa bắt đầu kéo.");
        return;
      }
    } catch {
      finish(session, false, "Không giữ được capture; hãy dùng ô vị trí.");
      return;
    }
    draw(committed);
    syncControls();
    captureState.textContent = "Đã yêu cầu capture cho lượt hiện tại.";
    announce("Đang xem trước; thả để xác nhận hoặc hủy để hoàn tác.");
  }

  function onMove(event) {
    const session = currentSession(event);
    if (!session) return;
    if ((event.buttons & 1) === 0) {
      finish(session, false, "Đã hủy vì nút chính không còn được giữ.");
      return;
    }
    if (!geometryStillMatches(session)) return;
    if (!Number.isFinite(event.clientX)) return;
    draw(project(session, event.clientX));
  }

  function onUp(event) {
    const session = currentSession(event);
    if (!session || !geometryStillMatches(session)) return;
    if (!Number.isFinite(event.clientX)) {
      finish(session, false, "Đã hủy vì không có tọa độ kết thúc hợp lệ.");
      return;
    }
    draw(project(session, event.clientX));
    finish(session, true, "Đã xác nhận vị trí mới.");
  }

  function onCancel(event) {
    const session = currentSession(event);
    if (session) {
      finish(session, false, "Luồng pointer bị hủy; giữ vị trí đã xác nhận.");
    }
  }

  function onLostCapture(event) {
    const session = currentSession(event);
    if (session) {
      finish(session, false, "Đã mất capture; hoàn tác phần xem trước.");
    }
  }

  function commitFromControl(next, text) {
    if (disposed || active) return;
    refreshLayout();
    committed = fit(next);
    confirmations += 1;
    draw(committed);
    syncControls();
    announce(text);
  }

  function applyNumber() {
    if (disposed || active) return;
    const raw = valueInput.value.trim();
    const next = Number(raw);
    refreshLayout();
    if (raw === "" || !Number.isSafeInteger(next) ||
        next < 0 || next > limit) {
      announce(`Nhập số nguyên từ 0 đến ${limit}; vị trí chưa đổi.`);
      return;
    }
    commitFromControl(next, "Đã áp dụng vị trí từ ô số.");
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    cancelActive("Đã hủy lượt đang mở.");
    host.abort();
    draw(committed);
    syncControls();
    captureState.textContent = "Hành vi demo đã được gỡ.";
    announce("Đã gỡ hành vi; giữ lại thẻ và vị trí đã xác nhận.");
  }

  card.addEventListener("pointerdown", onDown, options);
  card.addEventListener("pointermove", onMove, options);
  card.addEventListener("pointerup", onUp, options);
  card.addEventListener("pointercancel", onCancel, options);
  card.addEventListener("lostpointercapture", onLostCapture, options);
  card.addEventListener("gotpointercapture", (event) => {
    if (currentSession(event)) {
      captureState.textContent = "Capture đã có hiệu lực cho lượt hiện tại.";
    }
  }, options);

  left.addEventListener("click", () => {
    commitFromControl(committed - 10, "Đã dịch trái bằng nút.");
  }, options);
  right.addEventListener("click", () => {
    commitFromControl(committed + 10, "Đã dịch phải bằng nút.");
  }, options);
  apply.addEventListener("click", applyNumber, options);
  cancel.addEventListener("click", () => {
    cancelActive("Đã hủy theo yêu cầu; giữ vị trí đã xác nhận.");
  }, options);
  disposeButton.addEventListener("click", dispose, options);

  window.addEventListener("resize", refreshLayout, options);
  window.addEventListener("blur", () => {
    cancelActive("Cửa sổ mất focus; đã hoàn tác phần xem trước.");
  }, options);
  window.addEventListener("pagehide", () => {
    cancelActive("Trang tạm rời đi; đã kết thúc lượt kéo.");
  }, options);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      cancelActive("Trang bị ẩn; đã hoàn tác phần xem trước.");
    }
  }, options);

  draw(committed);
  syncControls();
  announce(supportsCapture
    ? "Sẵn sàng. Kéo thẻ hoặc dùng các điều khiển vị trí."
    : "Không có đầy đủ API capture; hãy dùng ô số và các nút.");
  return { dispose, refreshLayout };
}

const dragDemo = mountDrag(document.querySelector("#demo"));
// Khi một router thật sự tháo view, chủ sở hữu gọi dragDemo.dispose().
// Nếu chính ứng dụng đổi chiều rộng vùng, gọi dragDemo.refreshLayout().
</script>
</body>
</html>
```


### Hợp đồng nghiệm thu của sản phẩm mẫu

Dùng một bản tải mới cho mỗi dòng trừ khi ghi rõ tiếp tục. Với các phép tính, giả định track có max ít nhất 200 px; dữ kiện là đầu vào kiểm thử, không phải số đo trên mọi thiết bị.

| Đầu vào / thao tác | Đầu ra cần kiểm chứng |
| --- | --- |
| Khởi tạo trên track đủ rộng | Committed và preview bằng 40; số lần xác nhận bằng 0; chưa có lượt |
| Down tại 100, move tại 145, up tại 150 | Preview sau move là 85; cuối lượt committed bằng 90 và số lần xác nhận bằng 1 |
| Tiếp tục sau dòng trên: preview đến 140 rồi nhận cancel đúng ID | Trở về 90; số lần xác nhận vẫn 1; điều khiển được mở |
| Đang kéo rồi nhận up/cancel của ID khác | Không đổi owner hoặc kết thúc nhầm lượt đang mở |
| Yêu cầu capture ném lỗi trong fixture giả | Không còn lượt kéo, không tăng xác nhận; đường ô số và nút vẫn dùng được |
| Đang kéo rồi gỡ instance | Giữ vị trí đã xác nhận; không còn listener hoặc frame của instance được phép cập nhật |
| Không kéo, nhập 90 rồi áp dụng | Cùng kết quả vị trí 90 và một lệnh xác nhận; không tạo pointer tổng hợp |

**Biên luồng pointer:** up đã xác nhận rồi lost cùng ID đến sau phải là no-op, trong khi lost đến lúc phiên còn mở phải hoàn tác. **Biên bố cục:** nếu max giảm dưới committed, lượt đang kéo bị hủy rồi committed được giới hạn theo max mới, không tính là một lệnh xác nhận. Hai nhánh phải được quan sát riêng, không dùng cùng một kết luận “lost luôn là hủy dữ liệu”.

### Những lựa chọn thiết kế trong mã

**Mỗi lượt giữ một object riêng.** `finish(session, ...)` chỉ có hiệu lực nếu object đó còn là `active`. Việc trùng ID chưa đủ để một callback cũ được ghi vào lượt mới nếu sau này mẫu được mở rộng bằng frame hoặc công việc bất đồng bộ. Không tái sử dụng cùng object phiên rồi sửa ID của nó.

**Bỏ quyền trước, giải phóng sau.** `active = null` đứng trước `releaseOwned()`. Khi pointerup được xử lý thành công, một lost đến sau chỉ là thông báo nền tảng, không phải lệnh hoàn tác lần nữa. Khi mất capture bất ngờ, lost vẫn thấy lượt mở nên đi đường hủy. Cùng một hàm kết thúc phục vụ cả hai mà không cần hai tập lệnh dọn khác nhau.

**Không cần biết con trỏ đang nằm trên thẻ nào để tính X.** Mã dùng độ lệch từ mốc bắt đầu, không dùng `offsetX` như khoảng cách cố định từ mép track. Trong lúc capture, target không còn là kết quả hit-test thông thường, nên dựa vào target để suy “đang ở dưới con trỏ” cũng không phù hợp.

**Không thu thập chuỗi chuyển động.** Demo chỉ giữ mốc đầu và preview hiện tại. Dòng trạng thái cho biết kết quả, không lưu một mảng tọa độ tăng dần. Các listener ở document/window chỉ nhận tín hiệu vòng đời để hủy lượt, không nghe chuyển động hoặc phím của người dùng ngoài vùng demo.

**Số lần xác nhận là bộ đếm lệnh, không phải số pixel hay số lần giá trị khác đi.** Thả mà không di chuyển vẫn là một lần xác nhận trong chính sách mẫu; nút Phải ở sát biên cũng xác nhận vị trí đã giới hạn. Nếu sản phẩm chỉ muốn đếm thay đổi thật, hãy so sánh giá trị mới với `committed` trước khi tăng, ở cả đường pointer lẫn đường nút.

### Giới hạn có chủ đích

Mẫu chỉ giữ một lượt. Con trỏ thứ hai không thay mốc của lượt đang có, kể cả nó cũng primary của loại khác. Một lệnh từ nút hoặc ô số trong lúc kéo bị từ chối; UI cũng vô hiệu hóa các điều khiển đó. Bộ điều khiển không mở rộng thành kéo nhiều thẻ đồng thời.

`readMax()` dùng `rail.clientWidth - card.offsetWidth`, phù hợp CSS không viền/padding của rail và kích thước bố cục cố định theo CSS pixel. Nó không phải công thức phổ quát cho mọi flex/grid, zoom CSS hoặc transform. Khi cửa sổ hẹp hơn, `refreshLayout()` giới hạn lại giá trị đã xác nhận; đây là điều chỉnh theo miền hợp lệ mới, không phải một xác nhận từ người dùng và không tăng bộ đếm.

Khi tích hợp vào panel đổi chiều rộng bằng code, gọi `dragDemo.refreshLayout()` ngay sau thay đổi có hiệu lực hoặc sử dụng cơ chế quan sát kích thước của ứng dụng. Trong lúc kéo, `geometryStillMatches()` cũng phát hiện giới hạn đổi ở move/up kế tiếp. Không hứa rằng một thay đổi CSS bất kỳ tự phát ra `window.resize`.

Nút Hủy và Gỡ có thể được kích hoạt bằng bàn phím hoặc một con trỏ khác. Với chính chuột đang bị capture, đi tới nút bên ngoài không có nghĩa click sẽ đến nút đó như lúc nghỉ. Không thiết kế phương án hủy chỉ dựa vào khả năng bấm nút ngoài bằng cùng con trỏ đang kéo. Ví dụ còn có các đường hủy khi luồng bị cancel, mất capture hoặc cửa sổ/trang thay trạng thái.

## 6. Đọc các đường đi để tìm lỗi vòng đời

### Lượt thành công

Bắt đầu từ `committed = 40`, một pointerdown hợp lệ tại `clientX = 100` tạo session có `startX = 40`. Pointermove tại `145` cho preview `85`. Nếu pointerup đến tại `150`, mẫu xác nhận `90`, không phải `85`. Sau đó:

- `active` là `null`;
- `committed` và `preview` cùng bằng `90`;
- các nút dịch/ô số hoạt động trở lại;
- một lost tương ứng đến sau không đổi `90`;
- pointermove tiếp theo của ID cũ không còn tác dụng.

Các con số này là dữ kiện tính toán độc lập trên track có giới hạn ít nhất `90`, không phải kết quả đo sẵn từ mọi màn hình.

### Lượt bị hủy

Bắt đầu một fixture mới tại `committed = 40`, đi tới preview `100`, rồi nhận pointercancel đúng ID. `finish()` không chép preview sang committed. Thẻ trở về `40` và bộ đếm giữ nguyên. Một pointerup muộn không khôi phục lại preview vì không còn active.

Thay pointercancel bằng lost bất ngờ hoặc lệnh Hủy phải cho cùng hậu điều kiện của ứng dụng. Nguyên nhân khác nhau có thể có thông báo khác nhau; phần trạng thái cần thống nhất.

### Capture thất bại

Nếu yêu cầu ném lỗi hoặc kiểm tra quyền không đạt, session vừa tạo phải kết thúc ngay. Đừng giữ lớp CSS kéo, để nút Hủy sáng và chờ một pointerup sẽ không tới theo đường dự kiến. Người dùng vẫn có thể nhập số hoặc bấm nút dịch chuyển.

Trong kiểm thử logic, có thể thay phương thức capture của một phần tử giả bằng hàm ném lỗi để đi đúng nhánh. Phép thử giả chỉ chứng minh mã xử lý thất bại; nó không chứng minh trình duyệt thật sẽ ném lỗi trong cùng hoàn cảnh.

### Hai đường kết thúc nối nhau

Một lỗi phổ biến là đặt `commit()` trong pointerup và đặt `rollback()` vô điều kiện trong lost. Kết quả là thẻ chạy đúng rồi nhảy lại ngay sau khi thả. Lỗi ngược lại là commit trong cả hai: mỗi lần kéo tăng bộ đếm hai lần.

Hãy kiểm tra **trạng thái tại cửa vào** của hàm kết thúc, không cố sửa bằng việc đoán một khoảng thời gian trì hoãn đủ dài. Hàm gọi lần hai với session cũ phải trả về `false` và không đổi dữ liệu. Đó là tính chất cần kiểm chứng khi kết thúc có nhiều nguồn.

## 7. Mở rộng mà không làm callback cũ sống lại

### Nếu thêm requestAnimationFrame

Bản mẫu vẽ trực tiếp để đường cuối lượt dễ đọc. Nếu thêm frame để gom nhiều move, lưu mẫu tọa độ mới nhất trong session, chỉ giữ tối đa một frame chờ và kiểm tra object sở hữu trong callback. Khi kết thúc phải hủy frame chờ. Pointerup cần tính điểm cuối trực tiếp hoặc flush dữ liệu cuối trước khi xác nhận; không để frame chưa chạy trở thành kết quả “đã lưu”.

Một cấu trúc minh họa, không phải phần cần chép đè vào HTML hiện tại:

```js
function schedulePreview(session, clientX) {
  session.latestX = clientX;
  if (session.frame !== null) return;
  session.frame = requestAnimationFrame(() => {
    session.frame = null;
    if (disposed || active !== session) return;
    draw(project(session, session.latestX));
  });
}

function cancelScheduledPreview(session) {
  if (session.frame !== null) {
    cancelAnimationFrame(session.frame);
    session.frame = null;
  }
}
```

Khi áp dụng cấu trúc này, khởi tạo `frame: null`, `latestX` trong object session và gọi hàm hủy frame bên trong `finish()` trước khi trả UI về nghỉ. Chỉ thêm hai hàm mà không nối cleanup thì chưa hoàn tất thiết kế.

### Nếu xác nhận dẫn tới lưu lên máy chủ

Không gửi mỗi pointermove như một bản ghi đã xác nhận. Kết thúc kéo tạo một lệnh với snapshot dữ liệu cần thiết, chẳng hạn mã thẻ, vị trí hợp lệ và phiên bản bản ghi. Giao diện phân biệt “đã chọn vị trí” với “máy chủ đã lưu”; lỗi lưu có cách thử lại rõ ràng.

Capture không cung cấp quyền nghiệp vụ hay sự đúng đắn dữ liệu. Bên nhận lệnh vẫn kiểm tra miền vị trí và đối tượng được phép sửa. Không đưa Event hoặc node DOM nguyên vẹn vào hàng đợi lưu; lấy giá trị nhỏ cần dùng khi callback còn đang chạy.

Nếu một lượt lưu cũ hoàn tất sau một lượt mới, kết quả cũ không được ghi đè vị trí mới. Vấn đề đó thuộc phiên bản lệnh và quyền nhận kết quả, không được giải quyết chỉ bằng `releasePointerCapture()`.

### Nếu thành phần bị tháo hoặc giữ trong lịch sử trang

Chủ sở hữu view gọi `dispose()` trước khi bỏ node. Hàm gỡ không đợi một lost đến trên node đã bị tháo mới chịu kết thúc. Nó cũng không xóa file hay xóa bản ghi: chỉ thu hồi hành vi của một lần mount.

Trong mẫu, `pagehide` chỉ hủy lượt đang kéo, không abort toàn bộ listener. Nếu document được khôi phục, các điều khiển còn dùng được mà không nhân đôi mount. Khi thật sự tháo view trong router, dùng `dispose()`. Hai tình huống này có điểm kết thúc khác nhau.

Không mount hai bộ điều khiển lên cùng một root. Một biến active của instance thứ nhất không biết instance thứ hai cũng đang nghe pointerdown; có thể cả hai cùng xử lý một thao tác và cùng tăng bộ đếm riêng. Quyền sở hữu vùng DOM phải được xác định ở mức tích hợp.

## 8. Phương án không kéo và kiểm thử thực tế

### Giữ chức năng dùng được khi người dùng không kéo

Kéo không nên là đường duy nhất để đổi vị trí. Ô số, nút Trái/Phải trong mẫu gọi cùng logic giới hạn vị trí mà không tạo pointer tổng hợp. Chúng dùng nút và input HTML thật, nên không cần dựng một bộ bàn phím giả cho thẻ trang trí.

Yêu cầu có phương án **con trỏ đơn không cần kéo** tách biệt với hỗ trợ bàn phím. Hai nút bấm và ô nhập tạo đường thao tác thay thế; chỉ thêm phím mũi tên vào một thẻ tùy biến chưa tự đáp ứng phần yêu cầu đó. Đây là lý do cần xem cả tương tác chạm lẫn bàn phím khi kiểm tra. [W3C WAI: Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html)

Dòng vị trí cập nhật khi di chuyển nhưng không phải live region đọc liên tục. Chỉ thông báo bắt đầu, xác nhận, hủy và lỗi đi vào `role="status"`. Khi sản phẩm thật có nhiều thẻ, nội dung thông báo cần nói rõ thẻ nào và kết quả nào, thay vì chỉ dựa vào màu hoặc hình viền.

### Các ca độc lập nên tự chạy

Mỗi ca dùng một lần tải trang mới, trừ khi có chỉ dẫn tiếp tục trong cùng ca. Nếu miền vị trí nhỏ hơn số trong đề, mở track đủ rộng hoặc dùng số nằm trong miền hiển thị; không coi việc bị giới hạn là lỗi capture.

| Ca | Đầu vào | Kết quả cần quan sát |
| --- | --- | --- |
| Kéo ra khỏi hình thẻ | Giữ con trỏ, kéo ngang vượt mép thẻ nhưng vẫn trong cửa sổ có thể nhận sự kiện, rồi thả | Lượt không bị kết thúc chỉ vì rời hình; thả hợp lệ xác nhận một lần |
| Đi vượt biên track | Kéo sang phải quá giới hạn | Preview dừng ở max, không tạo vị trí âm hoặc lớn hơn miền |
| Hủy trước xác nhận | Tạo preview khác vị trí cũ rồi dùng đường hủy có thể kích hoạt | Preview trở lại committed, bộ đếm không tăng |
| Lượt tiếp sau hủy | Sau ca hủy, bắt đầu một lượt mới | Mốc mới là committed cũ, không là tọa độ của lượt bị hủy |
| Hai con trỏ | Giữ lượt đầu, thêm ngón chạm khác trong vùng | Lượt thứ hai không đổi owner; bỏ ngón thứ hai không xác nhận lượt đầu |
| Cửa sổ mất focus | Đang xem trước rồi chuyển sang cửa sổ khác | Nếu nhận blur, lượt bị hủy; quay lại không tự tiếp tục lượt cũ |
| Trang bị ẩn | Đang kéo rồi chuyển tab theo khả năng thiết bị | Khi nhận hidden, phần xem trước bị hoàn tác |
| Thay miền hình học | Đang kéo rồi làm cửa sổ hẹp đi | Lượt kết thúc; committed nằm trong miền mới, không tăng bộ đếm do resize |
| Nhập sai | Để ô trống, nhập thập phân hoặc số ngoài miền rồi áp dụng | Báo yêu cầu số nguyên hợp lệ, không dùng chuỗi rỗng như số 0 |
| Gỡ hành vi | Bấm Gỡ rồi thử các điều khiển | Giữ hình thẻ, mọi hành vi của instance dừng; không thêm xác nhận |

Để thử pointercancel thực tế, có thể cần thiết bị chạm và cử chỉ mà trình duyệt nhận xử lý; không phải chuột nào cũng tạo cùng tình huống. Không sửa bài để tự phát cancel rồi tuyên bố đã kiểm chứng cuộn/phóng thật. Sự kiện tổng hợp chỉ giúp thử đường ứng dụng, không tạo capture của một pointer phần cứng.

Kiểm tra trên chuột, chạm và bút khi chúng nằm trong phạm vi sản phẩm. Ghi rõ loại đầu vào và trình duyệt trong kết quả thử. Một bộ kiểm thử giả chạy đúng state machine không thay thế được quan sát hit-testing, capture, mất focus và cử chỉ thật.


## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Rời hình thẻ là kéo bị treo hoặc kết thúc ngay | Chỉ dựa vào hit-test hoặc dùng pointerleave như lệnh hủy; bỏ lỡ phần cuối của luồng | Yêu cầu capture tại down hợp lệ; kết thúc theo up/cancel/lost và tín hiệu vòng đời |
| Đặt capture: true rồi cho rằng con trỏ đã bị giữ | Nhầm giai đoạn listener với pointer capture; đích pointer vẫn theo hit-test | Gọi setPointerCapture với ID hoạt động; giữ riêng lựa chọn capture của listener |
| Thẻ nhảy lại hoặc bộ đếm tăng hai lần sau thả | Up và lost đều tự commit/rollback mà không xét quyền sở hữu | Cho chúng qua cùng cửa finish; bỏ active trước release; lost khi không còn lượt là no-op |
| Ngón thứ hai đổi mốc hoặc thả nhầm lượt đầu | Chỉ xét isPrimary hoặc dùng một biến tọa độ toàn cục, không đối chiếu ID | Chỉ giữ một active; lọc ID ở move/up/cancel/lost và giữ object phiên cho callback chờ |
| Thẻ bị lệch ở điểm thả | Commit preview từ move cuối thay vì tọa độ mới của up | Tính lại từ session.startX, startClientX và clientX của up rồi mới xác nhận |
| Capture thất bại nhưng các nút vẫn khóa | Chỉ xử lý ngoại lệ API, không dọn trạng thái ứng dụng vừa mở | Kết thúc phiên không xác nhận cả khi ném lỗi lẫn hasPointerCapture trả false; giữ đường nút/ô số |
| Hủy rồi frame cũ vẽ preview trở lại | Disconnect/release không tự hủy công việc ứng dụng đã xếp | Hủy frame chờ tại finish/dispose và kiểm tra active === session ngay trong callback |
| Chặn cuộn/phóng toàn trang để làm kéo hoạt động | touch-action áp dụng quá rộng hoặc thay sau khi cử chỉ đã bắt đầu; phương án không kéo bị bỏ quên | Khai báo trên đúng vùng, dành pan-y/pinch-zoom theo thiết kế; kiểm tra nút và ô số trên thiết bị thật |

## Bài thực hành

Bốn bài là các ca độc lập với bộ đếm xác nhận ban đầu bằng 0 và miền hình học riêng. Bài 1–2 tính trạng thái; bài 3 xử lý công việc chờ; bài 4 thiết kế chính sách dữ liệu mới, không mang kết quả giữa các bài.

### Bài 1. Tính điểm kết thúc

Dùng track có `max = 250`, committed ban đầu `40`. Pointerdown tại `clientX = 100`, move tại `145`, up tại `150`. Ghi preview sau move, committed sau up, số lần xác nhận và kết quả khi lost cùng ID đến sau đó. Giải thích vì sao lấy preview trước up làm kết quả sẽ sai dữ kiện.

### Bài 2. Hủy và bắt đầu lại

Tạo một fixture mới với committed `60`. Lượt A kéo tới preview `130` rồi bị cancel. Lượt B bắt đầu tại `clientX = 200`, kéo sang `220`, thả tại `225`, max ít nhất `200`. Tính vị trí cuối và số lần xác nhận. Không dùng `130` làm mốc của lượt B.

### Bài 3. Dọn một frame đang chờ

Trong một bản sao riêng, áp dụng phần gom frame ở mục 7. Tạo move rồi hủy trước khi callback frame chạy. Đầu ra bắt buộc là committed không đổi, frame cũ không vẽ lại preview, các nút hoạt động. Sau đó tạo lượt mới và kiểm tra callback giữ object session cũ không có quyền tác động lượt mới.

### Bài 4. Đổi chính sách tại đúng chỗ

Trong bản thử riêng, đổi yêu cầu: nếu lost đến bất ngờ thì **giữ preview như bản nháp cục bộ nhưng chưa xác nhận**, còn cancel vẫn hoàn tác. Mô tả các biến cần thêm để bản nháp không bị gọi là committed; xác định nhãn UI và hành vi lần kéo kế tiếp. Không chỉ thay `false` thành `true` trong lost, vì như vậy nó sẽ tăng bộ đếm xác nhận và làm sai ý nghĩa đề.


<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1. Tính điểm kết thúc

Preview sau move là `40 + 145 - 100 = 85`. Up mang tọa độ cuối 150 nên phải tính lại `40 + 150 - 100 = 90`; committed và preview đều về 90, số lần xác nhận là 1. Miền 0–250 không làm thay đổi hai số này.

Lost đến sau không đổi 90 hoặc tăng bộ đếm: finish đã bỏ active trước khi release. Nếu giữ preview của move để commit, kết quả sẽ là 85, tức bỏ mất 5 px từ dữ kiện up. Hậu điều kiện cần kiểm tra gồm cả số và việc nút đã được mở, không chỉ vị trí nhìn thấy.

### Bài 2. Hủy và bắt đầu lại

Lượt A chỉ tạo preview 130 rồi bị cancel; committed vẫn 60 và xác nhận vẫn 0. Lượt B tạo object mới có startX bằng 60, startClientX bằng 200. Move 220 cho preview 80; up 225 cho kết quả 85. Cuối ca: committed bằng 85 và tổng xác nhận bằng 1.

Điểm khác biệt với lỗi dùng preview cũ là mốc 60, không phải 130. Các phép tính ở hai bài độc lập; không mang committed 90 hoặc số xác nhận của bài 1 sang đây. Một up muộn của A khi đã bị hủy không được phục hồi mốc của A.

### Bài 3. Dọn một frame đang chờ

Trong bản sao, nối hai hàm ở mục 7 vào đầy đủ vòng đời theo thứ tự sau:

1. Thêm `frame: null` và `latestX: event.clientX` vào object session tạo trong onDown.
2. Ở onMove, giữ nguyên kiểm tra owner, buttons, hình học và tọa độ; chỉ thay lệnh draw cuối bằng `schedulePreview(session, event.clientX)`.
3. Trong finish, ngay sau `active = null`, gọi `cancelScheduledPreview(session)` trước khi draw trạng thái nghỉ. Vì dispose cũng qua finish khi đang kéo, đường gỡ dùng cùng cleanup.
4. Ở onUp, sau kiểm tra hợp lệ, hủy frame đang chờ trước khi tính/vẽ tọa độ up trực tiếp rồi gọi finish. Không chờ một frame để quyết định committed.
5. Callback frame giữ đúng object session và kiểm tra disposed/active như mẫu; không chỉ so sánh ID, vì ID có thể được dùng lại ở một lượt khác.

Ca thử có committed 40, move tạo frame chờ, rồi cancel trước khi chạy frame: committed và preview trở lại 40, xác nhận 0, nút được mở và frame chờ đã bị hủy. Trong harness, nếu vẫn gọi closure cũ để kiểm tra bảo vệ, nó phải không ghi DOM. Mở lượt B với object khác, kể cả tái dùng cùng số ID trong fixture, closure A vẫn không được ghi vào B. Đây là kiểm tra quyền của mã, không phải mô phỏng trình duyệt tái phát một sự kiện phần cứng cũ.

### Bài 4. Đổi chính sách tại đúng chỗ

Một thiết kế rõ là thêm `draftX` có giá trị số hoặc null; committed vẫn là mốc đã xác nhận. Tách lý do kết thúc thành accept, cancel và lost thay vì chỉ thay cờ accept trong handler lost:

- Accept tính điểm up, ghi committed, xóa draftX và tăng xác nhận đúng một lần.
- Cancel xóa draftX, vẽ committed, không tăng xác nhận.
- Lost bất ngờ chép preview hợp lệ vào draftX, giữ committed và bộ đếm, kết thúc quyền của session rồi vẽ draftX với nhãn “Bản nháp, chưa xác nhận”.
- Lost sau một accept vẫn là no-op vì không còn active, không tạo draft mới.
- Định nghĩa chính sách bắt đầu tiếp theo: ở thiết kế này, down mới dùng draftX nếu còn hợp lệ, nếu không dùng committed; tọa độ bắt đầu lấy từ giá trị thật đang vẽ. Up của lượt mới mới xác nhận giá trị cuối. Nút Hủy bản nháp riêng có thể xóa draftX để về committed khi đang nghỉ.

Ví dụ độc lập: committed 60, xác nhận 0; lost tại preview 130 cho draftX 130 nhưng committed vẫn 60. Lượt mới down tại 200, up tại 220 cho committed 150, draftX null, xác nhận 1 nếu max ít nhất 200. Cancel của lượt mới phải về 60 theo chính sách đã chọn, không âm thầm xác nhận 130. Khi max đổi, giới hạn hoặc loại bỏ draft theo miền mới; dispose phải kết thúc cả quyền kéo lẫn hành vi của bản nháp. Cần sửa draw/syncControls để ô số, nhãn và trạng thái không gọi draft là đã xác nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao setPointerCapture và tùy chọn capture của addEventListener không thay thế cho nhau?
2. hasPointerCapture trả true ngay sau yêu cầu có buộc gotpointercapture đã chạy không? Có đủ để chứng minh dữ liệu đã xác nhận không?
3. Vì sao lost sau up thành công và lost trong lúc đang kéo đi hai nhánh khác nhau?
4. isPrimary có đủ để bảo đảm chỉ một thiết bị điều khiển thẻ không? pointerId có dùng làm danh tính người dùng được không?
5. Tại sao releasePointerCapture không đủ để dọn một frame hoặc kết quả lưu tới muộn? Vì sao không chỉ lọc theo ID?
6. Vì sao đường bàn phím và phương án con trỏ không cần kéo là hai điều phải kiểm chứng riêng? Mock pass có xác nhận cuộn/phóng thật không?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Capture của listener chọn lượt tham gia đường phân phối; pointer capture đặt đích nhận tiếp cho một ID pointer đang hoạt động. Một listener không capture vẫn có thể nhận pointer đã được định tuyến về phần tử, nên phải chọn từng cơ chế theo đúng mục đích.
2. Không. Giá trị true có thể phản ánh đích capture đang chờ, trong khi thông báo chưa được giao. Nó không nói gì về committed; chỉ chính sách ứng dụng xác định lúc dữ liệu được chấp nhận.
3. Up thành công đã kết thúc session và bỏ active nên lost tiếp theo không còn quyền đổi kết quả. Lost lúc session còn mở báo mất đường theo dõi; mẫu chọn hoàn tác preview. Không được commit hoặc rollback vô điều kiện theo tên sự kiện.
4. Không; primary xét theo loại pointer, nên chuột và chạm có thể cùng primary. Giữ một active và so sánh pointerId trong phạm vi lượt; ID phục vụ nối luồng đầu vào đang hoạt động, không phải định danh người hoặc khóa dài hạn.
5. Release chỉ tác động capture nền tảng, không hủy lịch hoặc Promise của ứng dụng. Hủy công việc chờ và kiểm tra object/phiên bản sở hữu tại nơi nhận kết quả; callback phiên cũ không được nhận quyền chỉ vì một ID trùng với lượt mới.
6. Nút/ô số cung cấp chức năng không cần kéo bằng một con trỏ, đồng thời HTML native còn hỗ trợ đường bàn phím. Hai khả năng liên quan nhưng không đồng nhất. Mock chỉ kiểm tra logic do harness kiểm soát; cuộn, phóng, hit-test và luồng thiết bị cần thử thật.

</details>

## Checklist trước khi xuất bản

- [ ] Có chính sách rõ cho accept, cancel và lost khi session còn hoặc không còn mở.
- [ ] Phân biệt capture listener với pointer capture; down chỉ nhận đầu vào hợp lệ khi chưa có active.
- [ ] Move, up, cancel và lost lọc đúng pointerId; callback chờ giữ đúng object phiên.
- [ ] Committed, preview và số xác nhận cho đúng các ca tính độc lập, kể cả up khác move cuối.
- [ ] Up thành công rồi lost chỉ xác nhận một lần; hủy rồi up muộn không đổi kết quả.
- [ ] Capture ném lỗi hoặc không được giữ đều trả UI về trạng thái dùng được.
- [ ] Có đường hủy cho blur, hidden, pagehide và đổi miền hình học phù hợp chính sách.
- [ ] Track thay miền không trộn mốc cũ; điều chỉnh giới hạn không tăng xác nhận nghiệp vụ.
- [ ] Nếu thêm frame/tác vụ lưu, cleanup hủy công việc chờ và chặn kết quả của phiên cũ.
- [ ] Touch-action được đặt trước cử chỉ trên đúng vùng; thử lại cuộn dọc và pinch-zoom khi phù hợp.
- [ ] Nút và ô số đổi được cùng chức năng mà không kéo; thông báo không đọc liên tục từng move.
- [ ] Dispose gọi lặp an toàn; báo cáo tách mock pass khỏi kiểm thử capture/cử chỉ trên thiết bị thật.

## Kết luận

Một lượt kéo đáng tin cậy cần ba ranh giới: pointer nào được nhận, phiên nào còn quyền cập nhật và điều gì được tính là xác nhận. Pointer capture giúp phần tử tiếp tục nhận luồng phù hợp; nó không tự sở hữu dữ liệu, hoàn tác hoặc dọn thành phần. Giữ preview riêng, kết thúc theo một cửa chung và cung cấp đường không cần kéo sẽ làm cả đường thành công lẫn đường bị gián đoạn dễ kiểm chứng hơn.

## Tài liệu tham khảo

- [W3C Pointer Events: pointer capture](https://www.w3.org/TR/pointerevents3/#pointer-capture): thuật toán capture chờ, capture ngầm và tự giải phóng; dùng khi cần đối chiếu thứ tự nền tảng.
- [MDN: setPointerCapture()](https://developer.mozilla.org/en-US/docs/Web/API/Element/setPointerCapture): cú pháp yêu cầu và lỗi ID không hoạt động.
- [MDN: hasPointerCapture()](https://developer.mozilla.org/en-US/docs/Web/API/Element/hasPointerCapture): kiểm tra capture đối với đúng phần tử và ID.
- [MDN: releasePointerCapture()](https://developer.mozilla.org/en-US/docs/Web/API/Element/releasePointerCapture): giải phóng chủ động và giới hạn của lời gọi.
- [MDN: gotpointercapture](https://developer.mozilla.org/en-US/docs/Web/API/Element/gotpointercapture_event) và [lostpointercapture](https://developer.mozilla.org/en-US/docs/Web/API/Element/lostpointercapture_event): thông báo thay đổi capture, tách khỏi kết quả nghiệp vụ.
- [MDN: pointercancel](https://developer.mozilla.org/en-US/docs/Web/API/Element/pointercancel_event): bối cảnh luồng đầu vào bị gián đoạn.
- [MDN: touch-action](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/touch-action): khai báo cách chia sẻ cử chỉ với trình duyệt trước khi bắt đầu.
- [MDN: pointerId](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/pointerId) và [isPrimary](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/isPrimary): nhận diện luồng đang hoạt động và giới hạn của khái niệm primary.
- [W3C WAI: Understanding Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html): lý do cần phương án con trỏ không kéo, bên cạnh khả năng dùng bàn phím.
