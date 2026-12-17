# Đo vị trí và kích thước với getBoundingClientRect

> **Trọng tâm:** Chọn đúng hộp, hệ tọa độ và mốc đọc trước khi dùng số đo để đặt một lớp đánh dấu. Nguyên tắc cốt lõi là kiểm chứng riêng hình học, quyền sở hữu node và phần thực sự nhìn thấy; một rectangle hợp lệ không tự chứng minh cả ba điều ấy.

## Mục tiêu học tập

- Chọn giữa hộp bao theo viewport, kích thước bố cục và các mảnh client rect theo yêu cầu cụ thể.
- Quy đổi một điểm về tài liệu hoặc mặt phẳng cuộn đơn giản với các giả định được ghi rõ.
- Dự đoán tác động khác nhau của cuộn trang, cuộn vùng chứa, transform và việc không có box.
- Thiết kế lượt đọc số nguyên thủy, gộp lịch đo và cập nhật lớp đánh dấu mà không tạo vòng phản hồi kích thước.
- Kiểm chứng đầu ra, nguồn làm mất hiệu lực và cleanup của một instance đo còn sở hữu đúng cây.

Một viền đánh dấu có thể lệch khỏi thẻ dù cả hai phép đo đều trả về số hợp lệ. Nguyên nhân thường nằm ở hợp đồng: đo so với viewport nhưng ghi như tọa độ của một vùng cuộn, dùng chiều rộng sau transform để suy chiều rộng bố cục, hoặc giữ kết quả của lượt trước sau khi cây đã thay đổi.

Bài này xây một bàn quan sát thẻ bài học. Người học thay chiều rộng, xoay thẻ, cuộn trang và cuộn một vùng bên trong để đối chiếu các hệ tọa độ. Phạm vi là Element HTML trong tài liệu đang mở, với bố cục ngang thông thường; không xây hệ thống tooltip tổng quát, phép biến đổi 3D hay thuật toán xác định mọi phần pixel thực sự nhìn thấy.

## 1. Gọi tên dữ kiện cần đo trước khi gọi API

Hãy ghi ba điều trong yêu cầu của tính năng:

- **Đối tượng:** đúng node nào của instance hiện hành?
- **Đại lượng:** hộp bao phục vụ đặt viền, kích thước bố cục hay kích thước nội dung?
- **Hệ tọa độ và thời điểm:** so với viewport nào, sau thao tác nào?

Ví dụ “vẽ một viền bao thẻ lúc này” khác “lưu vị trí của thẻ trong dữ liệu khóa học”. Viền là kết quả tạm của bố cục; vị trí của bản ghi trong model không nên được suy ra từ số `top` mà một lần cuộn có thể làm đổi.

```js
const card = document.querySelector("#lesson-card");
if (!card) throw new Error("Thiếu thẻ cần đo");

const rect = card.getBoundingClientRect();
const sample = {
  left: rect.left,
  top: rect.top,
  right: rect.right,
  bottom: rect.bottom,
  width: rect.width,
  height: rect.height,
};
console.log(sample);
```

`sample` là một bản ghi số của lượt đọc này. Nó phù hợp để so sánh hai lượt thử hơn việc chỉ mở một Element trong Console rồi suy rằng các thuộc tính đang thấy đều thuộc lúc log ban đầu. Không dùng phép trải `{ ...rect }` như hợp đồng “lấy đủ trường hình học”: các member của interface không nhất thiết là own enumerable properties. Chọn rõ các trường cần lưu. Hình dạng và cách diễn giải các trường được định nghĩa trong [Geometry Interfaces: DOMRect](https://drafts.csswg.org/geometry/#DOMRect).

### Luồng quyết định của một lượt đo

```mermaid
flowchart TD
    Need["Xác định hộp, gốc tọa độ và mốc đọc"] --> Own{"Node còn thuộc đúng instance?"}
    Own -->|Không| Stop["Dừng công bố; bỏ viền cũ"]
    Own -->|Có| Read["Đọc rectangle và dữ kiện cuộn cùng lượt"]
    Read --> Box{"Có client rect để diễn giải?"}
    Box -->|Không| Empty["Báo không có box; không gán vị trí nghiệp vụ"]
    Box -->|Có| Axes{"Đầu ra cần hệ tọa độ nào?"}
    Axes -->|Viewport| Direct["Giữ tọa độ rectangle"]
    Axes -->|Tài liệu| Page["Cộng offset cuộn của cửa sổ"]
    Axes -->|Vùng cuộn đơn giản| Local["Trừ host và border; cộng cuộn nội bộ"]
    Direct --> Publish["Ghi viền và snapshot sau khối đọc"]
    Page --> Publish
    Local --> Publish
```

Đường quy đổi của vùng cuộn chỉ được chọn khi các giả định ở mục 3 còn đúng. Nếu nguồn thay đổi nằm ngoài các sự kiện đã đăng ký, nơi sở hữu thay đổi phải gọi đo lại; sơ đồ không hứa một phép đo theo dõi mọi chuyển động về sau.

Các giá trị hình học ở đây dùng CSS pixel, có thể có phần thập phân. Khi dùng chúng để ghi `left`, `top`, `width` trong CSS, không nhân thêm `devicePixelRatio`. Pixel của ảnh chụp màn hình là một đầu ra khác; cần một phép ánh xạ đã biết nếu công việc thực sự làm trên ảnh.

## 2. Một hộp bao không phải mọi kích thước của phần tử

Với một hộp chữ nhật thông thường chưa transform, phép đo bao gồm content, padding và border, không cộng margin. Khi `box-sizing: content-box`, cộng padding và border mới đối chiếu được chiều rộng border box với khai báo `width`. Khi dùng `border-box`, khai báo chiều rộng đã chứa hai phần ấy. Xem [CSS Box Model](https://www.w3.org/TR/css-box-3/#box-model).

Đừng dùng cùng nhãn “width” cho tất cả các cột dưới đây:

| Dữ kiện | Câu hỏi mà cột giúp trả lời |
| --- | --- |
| `rect.width` | Hộp bao theo trục viewport của phần tử ở lượt đo này rộng bao nhiêu? |
| `card.offsetWidth` | Kích thước hộp bố cục theo hợp đồng offset, không tính transform, là bao nhiêu? |
| `getComputedStyle(card).width` | Giá trị width được API kiểu dáng trả về là gì? Cần đọc cùng box-sizing. |
| `card.scrollWidth` | Nội dung có thể cuộn chiếm phạm vi ngang nào theo hợp đồng scrolling? |

Không nên lấy hiệu giữa hai số tùy ý trong bảng để gọi là “padding thực tế”. Chúng có thể khác nhau vì loại hộp, làm tròn, transform hoặc vùng nội dung tràn. Trong bàn thử bên dưới, thẻ dùng `border-box`, không có thanh cuộn riêng và chỉ có một hộp; đó là điều kiện làm phép đối chiếu dễ giải thích, không phải đặc tính chung của mọi Element.

Một Element inline có thể tạo nhiều mảnh qua các dòng. [getClientRects()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getClientRects) giúp xem từng mảnh; một hình chữ nhật bao chung có thể chứa khoảng trống giữa chúng. Nếu bài toán cần đánh dấu từng dòng của một liên kết dài, hãy giữ danh sách mảnh thay vì giả định một khung chung là biên chữ chính xác.

```js
const link = document.querySelector("#long-link");
if (link) {
  const fragments = Array.from(link.getClientRects(), (r) => ({
    left: r.left,
    top: r.top,
    width: r.width,
    height: r.height,
  }));
  console.table(fragments);
}
```

Trường hợp không có box cũng cần được đặt tên. Với phần tử bị `display: none`, kết quả đo không trở thành lỗi JavaScript chỉ vì không có hộp để trình bày. Kiểm tra `getClientRects().length` giúp tách “không có box trong lượt đọc” khỏi “có box nhưng rộng hoặc cao bằng 0”. Các nhánh tạo bounding box được mô tả tại [CSSOM View: getBoundingClientRect](https://drafts.csswg.org/cssom-view/#dom-element-getboundingclientrect).

Không suy ngược một chiều: số 0 không đủ chứng minh node đã bị tháo, cũng không đủ chứng minh một selector đã tìm sai. Cần kiểm tra node identity, `isConnected`, style và cấu trúc của đúng lượt thử.

## 3. Đổi hệ tọa độ phải có giả định rõ ràng

### Viewport và tài liệu

`top` hoặc `left` không phải tọa độ màn hình của thiết bị và không mặc nhiên là tọa độ từ đầu tài liệu. Với trang HTML thông thường trong một cửa sổ, phép chuyển hay dùng là:

```js
const r = card.getBoundingClientRect();
const pointInDocument = {
  left: r.left + window.scrollX,
  top: r.top + window.scrollY,
};
```

Đó là cách biểu đạt điểm của **hộp đang được trình bày ở thời điểm đo** theo gốc tài liệu. Nó không biến phần tử fixed, sticky, đang animate hoặc đang nằm trong vùng cuộn thành một điểm bố cục bất biến. Hãy đọc rectangle và scroll offset trong cùng lượt, không ghép rectangle cũ với scroll mới. [Tài liệu getBoundingClientRect](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect) giải thích sự phụ thuộc vào vị trí cuộn và phép cộng offset của trang.

Trong bài thử, khi chỉ cuộn trang xuống 50 CSS pixel và không có thay đổi khác, `top` của thẻ giảm xấp xỉ 50, còn `top + scrollY` gần giữ nguyên. Nhưng nếu cuộn **vùng chứa** xuống 50 trong khi trang đứng yên, hộp trình bày của thẻ cũng đi lên; `top + scrollY` lúc này thay đổi. Vì thế đừng dùng phép cộng scroll của cửa sổ để “hủy mọi kiểu cuộn”.

### Tọa độ trong một vùng cuộn đơn giản

Giả sử vùng chứa và các tổ tiên của nó không có transform hoặc CSS zoom, hướng ngang là LTR, cùng tài liệu và cùng hệ trục. Ta có thể diễn đạt vị trí hộp bao của con trong mặt phẳng cuộn như sau:

```js
const childRect = card.getBoundingClientRect();
const hostRect = scroller.getBoundingClientRect();

const inScrollPlane = {
  left: childRect.left - hostRect.left
    - scroller.clientLeft + scroller.scrollLeft,
  top: childRect.top - hostRect.top
    - scroller.clientTop + scroller.scrollTop,
};
```

Gốc mà công thức chọn là mép trong border của vùng chứa ở vị trí cuộn 0. Padding của vùng nội dung, nếu có, vẫn có thể đóng góp vào vị trí con. Đây là phép quy đổi của bàn thử, không phải định nghĩa chung của `offsetLeft`/`offsetTop`.

Nếu xoay hoặc scale vùng chứa, trừ hai giá trị `left` rồi cộng `scrollLeft` không khôi phục hệ tọa độ cục bộ. Kết quả đầu vào đã là hộp bao theo các trục bên ngoài. Cần xác định đầy đủ phép biến đổi cùng containing block, hoặc chọn một thiết kế không cần đổi qua hệ đó. Không vá bằng cách thử nhân một tỉ lệ lấy từ chiều rộng: phép xoay không chỉ có một hệ số scale.

Với iframe, phép đọc trong tài liệu con không tự cho tọa độ của tab cha. Quyền đọc tài liệu và việc chuyển hệ tọa độ là hai việc riêng. Trong bài này không ghép tọa độ xuyên iframe. Tương tự, pinch zoom và bàn phím ảo có thêm quan hệ layout/visual viewport; không mở rộng bảo đảm của demo desktop sang mọi cấu hình di động.

## 4. Transform, phần bị cắt và thời điểm đọc là các lớp khác nhau

Transform ảnh hưởng tới client rectangles, nhưng không làm kích thước bố cục trở thành kích thước đã transform. Đây là khác biệt cần giữ khi đối chiếu `offsetWidth` với rectangle; [CSS Transforms: rendering model](https://drafts.csswg.org/css-transforms-1/#transform-rendering) mô tả quan hệ này.

Trong thí nghiệm chỉ xoay một thẻ chữ nhật với góc θ, không có transform khác, hộp bao chiếu lên trục ngang có chiều rộng dự kiến theo mô hình toán học:

```text
boundingWidth = abs(w × cos(θ)) + abs(h × sin(θ))
```

Ở đây `w` và `h` là hai cạnh border box trước xoay. Đây là dự đoán cho fixture đã nêu, không phải cách suy ngược layout của mọi trang. Thẻ có nội dung dài hơn có thể thay chiều cao, nên cùng góc xoay vẫn cho bounding width khác. Một viền theo trục viewport sẽ bao ngoài bốn góc, không nằm sát từng cạnh nghiêng.

Hộp bao cũng không phải phép đo phần đang nhìn thấy. Nó có thể có diện tích dương khi thẻ bị cắt bởi overflow, nằm ngoài viewport, bị một lớp khác che hoặc có opacity 0. Bàn thử cố ý vẽ viền ở lớp riêng để thấy điều đó; viền có thể tiếp tục ngoài vùng cuộn đang cắt thẻ. Nó không thông báo “người dùng đã đọc được thẻ”.

Kết quả nhận từ lần gọi trước không tự chạy lại phép đo khi cuộn hoặc sửa CSS. Quy tắc về rectangle không live được nêu trong [CSSOM View](https://drafts.csswg.org/cssom-view/#dom-element-getboundingclientrect). Hãy quyết định các sự kiện làm mất hiệu lực kết quả: trong demo là cuộn trang/vùng chứa, resize, các control của chính demo và ResizeObserver nếu môi trường có hỗ trợ.

Một lần gộp cập nhật bằng `requestAnimationFrame()` có thể tránh việc mỗi sự kiện cuộn đều tạo một lượt render riêng. Nó **không** bảo đảm mọi layout đã ổn định hoặc phép đọc không phải đồng bộ tính bố cục. Ví dụ vẫn cần đọc hình học trước rồi mới ghi viền và báo cáo, thay vì xen kẽ ghi style và đọc kích thước của nhiều hàng. Xem [HTML: Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames).

## 5. Sản phẩm mẫu: bàn quan sát thẻ trong vùng cuộn

### Hợp đồng của bản thử nghiệm

Tạo hai file dưới đây trong một thư mục học tập riêng rồi mở bằng máy chủ HTTP tĩnh của môi trường đang dùng. Không cần npm package, Fetch, tài khoản hay quyền thiết bị.

- Thẻ ban đầu có `width: 280px`, `box-sizing: border-box`.
- Người học đổi chiều rộng trong khoảng 180–420 CSS pixel, bật xoay 12 độ hoặc ẩn box.
- Viền đỏ dùng `position: fixed` dưới body không transform. Nó hiển thị hộp bao theo viewport, không hiển thị vùng giao thực sự nhìn thấy.
- Báo cáo tách viewport, điểm quy đổi về tài liệu và điểm trong mặt phẳng cuộn đơn giản.
- Thí nghiệm không quản lý animate liên tục, CSS zoom, transform của vùng chứa/tổ tiên hoặc overlay production trên mobile.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn đo thẻ bài học</title>
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; font: 16px/1.5 system-ui, sans-serif; color: #172033; }
    main { max-width: 900px; margin: 0 auto; padding: 24px; }
    .controls { display: flex; flex-wrap: wrap; gap: 16px; align-items: center; }
    .controls label { display: inline-flex; gap: 8px; align-items: center; }
    button, input { font: inherit; }
    .page-space { height: 100px; background: #f1f5f9; padding: 16px; }
    #scroller {
      width: 100%; height: 330px; overflow: auto;
      border: 6px solid #475569; direction: ltr;
    }
    #canvas { min-width: 780px; min-height: 700px; padding: 48px; }
    #lesson-card {
      width: 280px; margin: 60px 0 260px 120px;
      padding: 20px; border: 4px solid #2563eb;
      background: #dbeafe; transform-origin: center;
    }
    #lesson-card.is-rotated { transform: rotate(12deg); }
    [hidden] { display: none !important; }
    #measure-outline {
      position: fixed; left: 0; top: 0;
      outline: 2px solid #dc2626; outline-offset: 0;
      pointer-events: none; z-index: 1000;
    }
    #report {
      height: 28rem; overflow: auto; padding: 12px;
      background: #111827; color: #e5e7eb; font-size: 13px;
      white-space: pre-wrap;
    }
    #status { min-height: 3em; }
    .bottom-space { height: 60vh; }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main id="rect-lab">
    <h1>Đo cùng một thẻ, đọc đúng hệ tọa độ</h1>
    <div class="controls">
      <label>Chiều rộng
        <input id="card-width" type="range" min="180" max="420" step="10" value="280">
      </label>
      <label><input id="rotate-card" type="checkbox"> Xoay 12 độ</label>
      <label><input id="hide-card" type="checkbox"> Ẩn box</label>
      <button id="measure-now" type="button">Đo lại</button>
    </div>
    <p>Cuộn riêng khung bên dưới, rồi cuộn cả trang để so sánh.</p>
    <div class="page-space">Khoảng đầu trang dùng cho phép đối chứng cuộn.</div>
    <div id="scroller" tabindex="0" aria-label="Vùng cuộn thí nghiệm">
      <div id="canvas">
        <article id="lesson-card">
          <h2>Đo một thẻ bài học</h2>
          <p>Nội dung ngắn có thể xuống dòng khi chiều rộng thay đổi.</p>
          <p>Viền đỏ là hộp bao, không phải phần nhìn thấy sau khi cắt.</p>
        </article>
      </div>
    </div>
    <p id="status" role="status"></p>
    <pre id="report" aria-label="Snapshot hình học"></pre>
    <div class="bottom-space" aria-hidden="true"></div>
  </main>
  <div id="measure-outline" hidden aria-hidden="true"></div>
</body>
</html>
```

File `app.js`:

```js
"use strict";

function mountRectLab(root, view) {
  if (!root || root.ownerDocument.defaultView !== view) {
    throw new Error("Thiếu root hoặc không đúng cửa sổ của tài liệu");
  }
  const doc = root.ownerDocument;
  const schema = {
    width: ["#card-width", "INPUT"],
    rotate: ["#rotate-card", "INPUT"],
    hide: ["#hide-card", "INPUT"],
    measure: ["#measure-now", "BUTTON"],
    scroller: ["#scroller", "DIV"],
    canvas: ["#canvas", "DIV"],
    card: ["#lesson-card", "ARTICLE"],
    status: ["#status", "P"],
    report: ["#report", "PRE"],
  };
  const refs = {};
  for (const [name, [selector, tag]] of Object.entries(schema)) {
    const found = root.querySelectorAll(selector);
    if (found.length !== 1 || found[0].tagName !== tag) {
      throw new Error(`Cần đúng một ${tag} cho ${name}`);
    }
    refs[name] = found[0];
  }
  if (refs.width.type !== "range" || refs.rotate.type !== "checkbox"
      || refs.hide.type !== "checkbox") {
    throw new Error("Loại control không đúng hợp đồng");
  }
  const outlines = doc.querySelectorAll("#measure-outline");
  if (outlines.length !== 1 || outlines[0].parentElement !== doc.body) {
    throw new Error("Viền phải là một phần tử riêng trực tiếp dưới body");
  }
  const outline = outlines[0];
  let disposed = false;
  let frame = null;
  let observer = null;
  let sequence = 0;

  const ownsTree = () => root.isConnected
    && root.ownerDocument === doc
    && Object.values(refs).every((node) => root.contains(node))
    && refs.card.parentElement === refs.canvas
    && refs.canvas.parentElement === refs.scroller
    && outline.parentElement === doc.body;

  function rectNumbers(rect) {
    const result = {};
    for (const key of ["x", "y", "left", "top", "right", "bottom", "width", "height"]) {
      if (!Number.isFinite(rect[key])) throw new Error(`Giá trị ${key} không hữu hạn`);
      result[key] = rect[key];
    }
    return result;
  }

  // Làm tròn chỉ tại đầu ra để xem; giữ số gốc cho việc đặt viền.
  const displayNumber = (value) => Math.round(value * 100) / 100;
  const displayObject = (record) => Object.fromEntries(
    Object.entries(record).map(([key, value]) => [key, displayNumber(value)]),
  );

  function updateMeasurement() {
    frame = null;
    if (disposed) return;
    if (!ownsTree()) {
      outline.hidden = true;
      refs.status.textContent = "Instance không còn sở hữu cấu trúc cần đo.";
      refs.report.textContent = "";
      return;
    }
    try {
      // Khối đọc: chưa ghi style của viền hoặc nội dung báo cáo.
      const hasBox = refs.card.getClientRects().length > 0;
      const r = rectNumbers(refs.card.getBoundingClientRect());
      const host = rectNumbers(refs.scroller.getBoundingClientRect());
      const documentPoint = {
        left: r.left + view.scrollX,
        top: r.top + view.scrollY,
      };
      const scrollPlane = {
        left: r.left - host.left - refs.scroller.clientLeft + refs.scroller.scrollLeft,
        top: r.top - host.top - refs.scroller.clientTop + refs.scroller.scrollTop,
      };
      const layoutBox = {
        offsetWidth: refs.card.offsetWidth,
        offsetHeight: refs.card.offsetHeight,
      };
      const scroll = {
        pageX: view.scrollX,
        pageY: view.scrollY,
        insideX: refs.scroller.scrollLeft,
        insideY: refs.scroller.scrollTop,
      };
      const sample = {
        sample: ++sequence,
        hasBox,
        viewport: displayObject(r),
        documentPoint: hasBox ? displayObject(documentPoint) : null,
        scrollPlane: hasBox ? displayObject(scrollPlane) : null,
        layoutBox,
        scroll: displayObject(scroll),
        observerInstalled: observer !== null,
      };

      // Khối ghi: chỉ đầu ra của phép đo, không sửa kích thước thẻ.
      const canOutline = hasBox && r.width > 0 && r.height > 0;
      if (canOutline) {
        outline.style.left = `${r.left}px`;
        outline.style.top = `${r.top}px`;
        outline.style.width = `${r.width}px`;
        outline.style.height = `${r.height}px`;
      }
      outline.hidden = !canOutline;
      refs.report.textContent = JSON.stringify(sample, null, 2);
      refs.status.textContent = hasBox
        ? "Đã đo hộp bao; kết quả không xác nhận vùng thực sự nhìn thấy."
        : "Thẻ không có box ở lượt đọc này; không vẽ viền.";
    } catch (error) {
      outline.hidden = true;
      refs.report.textContent = "";
      refs.status.textContent = `Không công bố kết quả: ${error.message}`;
    }
  }

  function scheduleMeasurement() {
    if (disposed || frame !== null) return;
    frame = view.requestAnimationFrame(updateMeasurement);
  }

  function applyControls() {
    if (disposed || !ownsTree()) return;
    const width = Number(refs.width.value);
    if (!Number.isInteger(width) || width < 180 || width > 420) {
      refs.status.textContent = "Chiều rộng phải là số nguyên từ 180 đến 420.";
      return;
    }
    refs.card.style.width = `${width}px`;
    refs.card.classList.toggle("is-rotated", refs.rotate.checked);
    refs.card.hidden = refs.hide.checked;
    scheduleMeasurement();
  }

  refs.width.addEventListener("input", applyControls);
  refs.rotate.addEventListener("change", applyControls);
  refs.hide.addEventListener("change", applyControls);
  refs.measure.addEventListener("click", scheduleMeasurement);
  refs.scroller.addEventListener("scroll", scheduleMeasurement, { passive: true });
  view.addEventListener("scroll", scheduleMeasurement, { passive: true });
  view.addEventListener("resize", scheduleMeasurement);
  if (typeof view.ResizeObserver === "function") {
    observer = new view.ResizeObserver(scheduleMeasurement);
    observer.observe(refs.card);
    observer.observe(refs.scroller);
  }
  applyControls();

  return {
    refresh: scheduleMeasurement,
    dispose() {
      if (disposed) return;
      disposed = true;
      if (frame !== null) view.cancelAnimationFrame(frame);
      frame = null;
      observer?.disconnect();
      refs.width.removeEventListener("input", applyControls);
      refs.rotate.removeEventListener("change", applyControls);
      refs.hide.removeEventListener("change", applyControls);
      refs.measure.removeEventListener("click", scheduleMeasurement);
      refs.scroller.removeEventListener("scroll", scheduleMeasurement);
      view.removeEventListener("scroll", scheduleMeasurement);
      view.removeEventListener("resize", scheduleMeasurement);
      outline.hidden = true;
    },
  };
}

const rectLab = mountRectLab(document.querySelector("#rect-lab"), window);
```

### Chạy đối chứng và đọc đầu ra

1. Tải trang, giữ 280 và chưa xoay. Viền đỏ phải bám hộp thẻ. `layoutBox.offsetWidth` dự kiến là 280; `viewport.width` gần 280 trong điều kiện không có zoom/transform bên ngoài. Không cố định chiều cao theo một con số vì font và xuống dòng có thể khác.
2. Cuộn vùng có border xám. `viewport.top` đổi. `scroll.insideY` tăng; `scrollPlane.top` gần giữ nguyên nếu không có tác động khác. Quan sát viền có thể nằm ngoài phần thẻ bị overflow cắt: đây là chủ ý, không phải lỗi tính vị trí.
3. Cuộn trang bằng wheel ở ngoài khung. `pageY` đổi; so sánh `viewport.top` với `documentPoint.top`. Đừng trộn kết quả của hai lượt có thêm thay đổi chiều rộng hoặc góc xoay.
4. Bật xoay. `offsetWidth` không trở thành chiều rộng hộp bao đã xoay. Viền đỏ song song với các trục của cửa sổ, không xoay theo cạnh thẻ. Đó là đầu ra cần có của bản thử nghiệm.
5. Bật ẩn box. Báo cáo có `hasBox: false`, hai phép quy đổi được ghi `null` thay vì lấy điểm 0 giả làm vị trí nghiệp vụ. Viền bị ẩn. Bỏ chọn để xác nhận có thể đo lại.
6. Đổi chiều rộng và kéo khung trình duyệt. Báo cáo được cập nhật theo những nguồn sự kiện đã đăng ký, không chạy vòng đo vô hạn khi không có việc.

Một JSON có số đúng vẫn có thể thuộc node cũ nếu một thư viện đã thay cả widget. Demo giữ ranh giới cây và dừng công bố khi mất quyền sở hữu. Nếu dùng trong giao diện mount/unmount, nơi quản lý gọi `rectLab.dispose()` trước khi tháo root; mount mới cần nhận đúng root mới. Không gọi dispose ngay sau mount trong bản HTML độc lập.

### Vì sao chọn cấu trúc này?

- **Chỉ một nguồn sửa kích thước thẻ:** control của demo ghi width, class xoay và hidden. Callback đo không lấy kích thước vừa đo rồi áp lại lên chính thẻ, nên không tự tạo một vòng phản hồi kích thước.
- **Viền ở lớp độc lập:** cố định trực tiếp dưới body giúp phép ghi dùng cùng hệ tọa độ của rectangle trong fixture này. Nếu chuyển viền vào một tổ tiên có transform, giả định containing block đã khác; cần sửa thiết kế, không chỉ chỉnh một hằng bù.
- **Đọc một lượt, ghi một lượt:** các số của báo cáo được gom trước khi đổi DOM đầu ra. Không có phép đọc lại hình học ngay sau mỗi field style của viền.
- **Đặt tên riêng cho ba tọa độ:** dữ liệu không dùng một trường `top` duy nhất cho mọi gốc. `documentPoint` vẫn chỉ là phép quy đổi của hình đang trình bày, còn `scrollPlane` có giả định không transform của vùng chứa.
- **Không nhận là đã kiểm chứng visibility:** viền chỉ phục vụ giải thích hình học. Muốn đặt tooltip dùng được còn cần clipping, vị trí cạnh, keyboard, focus, viewport thực tế và các vùng che; đó là một hợp đồng sản phẩm khác.

ResizeObserver là nguồn báo cần đo lại khi kích thước thay đổi, không phải nguồn mọi lần đổi vị trí. Nó không tự báo vì chỉ xoay CSS; control xoay đã gọi schedule. Khi một banner ngoài demo được chèn phía trên mà không resize các đối tượng đang quan sát, người học dùng “Đo lại” hoặc nơi sở hữu thay đổi chủ động gọi `refresh()`. Xem [Resize Observer](https://drafts.csswg.org/resize-observer/#resize-observer-interface). Bản thử nghiệm không hứa theo dõi mọi thay đổi layout do mã không thuộc quyền sở hữu của nó.

### Nhánh biên để kiểm tra trên bản sao

Đổi `id="lesson-card"` sang tên khác rồi tải lại. Mount phải báo thiếu card trước khi gắn các listener; thêm timer hoặc chờ `load` không tạo lại ID bị viết sai.

Trong một lượt khác, chuyển chính card sang ngoài canvas bằng Elements rồi bấm “Đo lại”. Thông báo mất quyền sở hữu xuất hiện và viền bị ẩn, dù node vẫn còn trong tài liệu. Đây là lý do `isConnected` riêng lẻ không thay điều kiện đúng instance.

Tắt hỗ trợ ResizeObserver trong mock kiểm thử, không cần sửa API toàn cục của trình duyệt thật. Các control và nút đo lại vẫn phải hoạt động; trường `observerInstalled` cho biết độ phủ của bản thử. Mock không chứng minh hình học của engine; xác nhận viền và clipping phải dùng trình duyệt thật.

## 6. Chẩn đoán một viền bị lệch bằng bằng chứng

Khi báo lỗi, ghi URL, trạng thái control, vị trí cuộn trang/vùng chứa và một snapshot số trước khi đổi mã. Kiểm tra theo đường đi của dữ kiện:

| Điểm cần xác minh | Bằng chứng nên lấy từ đúng lượt tái hiện |
| --- | --- |
| Đúng node và đúng instance chưa? | So sánh tham chiếu, cha trực tiếp, document sở hữu; xem có lần thay cây trước callback không. |
| Có box để đo không? | Số client rects, computed display và điều kiện tổ tiên; không chỉ nhìn width 0. |
| Tọa độ đầu vào thuộc gốc nào? | Đặt cạnh nhau viewport, page scroll và containing block của lớp đánh dấu. |
| Đang đo layout hay hộp sau transform? | Đối chiếu box-sizing, offsetWidth, rect.width và transform ở cả tổ tiên. |
| Một thao tác có làm số đo cũ hết hiệu lực không? | Chụp số trước/sau cuộn, đổi chữ, đổi font hoặc thay class, rồi xem nguồn schedule tương ứng. |
| Viền đúng nhưng không ôm vùng nhìn thấy? | Kiểm tra phần bị overflow cắt, phần tử che và phép xoay; đó không nhất thiết là lỗi rectangle. |

Đừng làm tròn dữ liệu quá sớm chỉ để hai số “bằng nhau”. Có thể dùng ngưỡng sai số cho phép khi đối chiếu fixture, ví dụ chênh không quá 0,5 CSS pixel ở một phép thử đã định rõ. Ngưỡng này là tiêu chí của bài thử, không phải lời hứa API. Nếu chỉ làm tròn khi hiển thị nhưng đặt viền bằng số gốc như demo, việc giải thích hai cột cũng rõ hơn.

Không đặt hàng trăm phép đọc bounding rect giữa hàng trăm lần ghi style rồi mặc định chúng miễn phí. Khi thật sự cần đo nhiều phần tử, định nghĩa nhóm cần đo, đọc số của nhóm trước, tính trong bộ nhớ rồi ghi đầu ra. Dùng profiler của trình duyệt để xác định nút thắt thay vì thêm `requestAnimationFrame` quanh từng dòng và gọi đó là tối ưu.

## Lỗi thường gặp và cách sửa

Mỗi hàng cần đối chiếu số đo của cùng một lượt và một fixture đã biết. Đừng cộng một giá trị bù chỉ vì viền lệch ở một vị trí cuộn.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Đặt viền fixed bằng `rect.top + scrollY`. | Viền dưới body của fixture dùng tọa độ viewport; cộng page scroll làm nó lệch khi cuộn trang. | Ghi `rect.top` và `rect.left` cho viền fixed này. Cuộn riêng trang, xác nhận viền vẫn theo thẻ mà không thêm một lần offset. |
| Tính điểm trong scroller bằng `child.top - host.top` rồi dừng. | Gốc host đang ở mép ngoài border và dữ kiện chưa bù cuộn nội bộ. Kết quả đổi dù vị trí trong mặt phẳng cuộn chưa đổi. | Trong fixture không transform, trừ `clientTop` và cộng `scrollTop`; làm hai lượt cuộn đối chứng với cùng nội dung. Không áp công thức này cho host xoay/scale. |
| Lấy `rect.width` sau xoay làm width layout mới rồi ghi lại vào thẻ. | Hộp bao đã chứa tác động trình bày; ghi ngược có thể làm thẻ to dần và thay phép đo kế tiếp. | Chọn dữ liệu kích thước theo yêu cầu layout, đọc riêng `offsetWidth` hoặc hợp đồng CSS thích hợp. Callback đo của demo chỉ sửa viền, không sửa kích thước nguồn. |
| Thấy width bằng 0 rồi kết luận không có phần tử. | Node có thể tồn tại và có box suy biến; số 0 riêng lẻ không chỉ ra selector sai hay `display: none`. | Kiểm tra kết quả query, identity, connectivity và `getClientRects().length` riêng. Khi không có box, báo rõ trạng thái thay vì dùng điểm 0 làm tọa độ nghiệp vụ. |
| Giữ DOMRect từ lượt đầu và tái dùng sau khi cuộn. | Rectangle không live; node còn là cùng đối tượng nhưng vị trí được trình bày đã đổi. | Gọi lại API tại lượt cần công bố, chụp các trường số và đọc scroll offset cùng lượt. Ghi mốc trước/sau để không nhầm bản cũ với kết quả mới. |
| Rectangle có diện tích dương nên báo thẻ đã được nhìn thấy hoặc đã được đọc. | Hộp bao không giải bài toán overflow clipping, che phủ, opacity hay chú ý của người dùng. | Chỉ gọi đầu ra là hình học. Nếu tính năng cần visibility, đặt tiêu chí và công cụ kiểm chứng riêng; không dùng viền đỏ như chứng cứ người học đã thấy nội dung. |
| Chỉ dùng ResizeObserver và chờ nó báo mọi lần vị trí đổi. | Chèn một banner phía trước có thể dời thẻ mà không đổi kích thước của thẻ/scroller; snapshot và viền cũ có thể còn lại. | Gắn refresh tại nơi thực sự sở hữu thay đổi hoặc cho phép đo thủ công. Thử chèn khối 70px, chờ tác vụ của lượt ấy kết thúc rồi đo lại, không hứa observer kích thước theo dõi mọi layout. |

## Bài thực hành

Làm mỗi bài từ một lần tải sạch hoặc bộ số giả riêng. Các số là dữ kiện học tập, không là số đo đã xác nhận trên thiết bị của bạn. Với bài có thao tác trong trình duyệt, giữ nguyên điều kiện không transform của host và ghi cùng một lượt đọc.

1. **Đổi gốc có chủ đích.** Cho rectangle giả `left = 140`, `top = 90`, scroll trang `(20, 300)`. Tính `documentPoint`. Sau đó giữ trang đứng yên nhưng cuộn vùng chứa xuống 30: rectangle mới có `left = 140`, `top = 60`. Nộp hai cặp số và giải thích vì sao cộng page scroll không làm hai kết quả giống nhau.
2. **Tính trong vùng cuộn.** Cho `child.top = 170`, `host.top = 80`, `clientTop = 6`, `scrollTop = 120`, cùng hệ trục và không transform. Cuộn thêm 40: `child.top = 130`, `scrollTop = 160`, host.top không đổi. Nộp hai kết quả trong mặt phẳng cuộn và một điều kiện làm công thức không còn dùng trực tiếp được.
3. **Chọn đại lượng và xử lý biên.** Một thẻ border-box có cạnh layout 200 × 100 CSS pixel, không scrollbar riêng, chỉ xoay 90 độ. Dự đoán cặp kích thước bounding box và cặp offset dimensions trong fixture lý tưởng. Sau đó đặt `display: none`. Nộp chính sách cho viền và hai trường quy đổi của báo cáo; cuối cùng giải thích vì sao phép bao không đo diện tích nhìn thấy khi thẻ bị cắt.
4. **Kiểm tra thời điểm.** Ở bản demo chưa xoay, lưu một DOMRect và một snapshot các trường số. Cuộn riêng scroller 30 CSS pixel ở khoảng chưa chạm biên, không đổi nội dung, rồi gọi API lần mới. Nộp hai snapshot, mức scroll thực tế trước/sau và một phép kiểm tra chứng minh số cũ không tự cập nhật. Không coi việc giữ cùng node là giữ cùng kết quả đo.
5. **Thiết kế nguồn làm mất hiệu lực.** Bắt đầu bằng demo sạch, chèn một khối cao 70px trước scroller bằng Elements. Sau khi lượt đo ban đầu đã xong, ghi tác động lên vị trí và kích thước; bấm “Đo lại” để đối chiếu. Nộp nơi gọi `refresh()` nếu ứng dụng sở hữu thao tác chèn đó và cách cleanup khi tháo cả root. Giải thích vì sao không sửa bằng cách cho callback đo ghi lại chiều rộng nguồn.

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

1. Điểm đầu là `(160, 390)`, điểm sau là `(160, 360)`. Page scroll vẫn là `(20, 300)` nên chỉ bù được gốc của cửa sổ; cuộn nội bộ đã làm hộp thẻ dịch tương đối trong tài liệu. Hai kết quả khác nhau không phải lỗi làm tròn.
2. Lượt đầu: `170 - 80 - 6 + 120 = 204`; lượt sau: `130 - 80 - 6 + 160 = 204`. Đã trừ border để chọn mép trong làm gốc và bù đúng cuộn của host. Ví dụ host bị scale là trường hợp các hiệu tọa độ bên ngoài và scroll offset không còn cùng phép ánh xạ cục bộ; cần đổi thiết kế hoặc tính transform đầy đủ.
3. Hộp bao lý tưởng gần `100 × 200`, còn `offsetWidth/offsetHeight` gần `200 × 100` theo fixture đã cho. Khi display none, không có client rect, nên ẩn viền, báo `hasBox: false`, đặt `documentPoint` và `scrollPlane` là `null`. Khi chỉ bị overflow cắt, bounding box vẫn không phải phần giao với vùng cắt; nó cũng không tính lớp khác đang che lên.
4. Giữ `const old = card.getBoundingClientRect()`, chụp các số cần so, rồi lấy `fresh` sau lượt cuộn. Với mức cuộn nội bộ thực tế tăng 30 và không có thay đổi khác, `fresh.top` thường giảm gần 30; `old.top` vẫn giữ giá trị đã đọc. Nếu chạm biên và scroll chỉ tăng ít hơn, dự đoán phải theo mức tăng thực tế, không theo ý định wheel. Cần lưu primitive để tránh chỉ dựa vào cách Console hiển thị object.
5. Khi chỉ thêm khối phía trước, top của scroller và thẻ có thể tăng gần 70 trong cùng hệ viewport, còn kích thước của hai đối tượng được observer theo dõi không nhất thiết đổi. Nơi thêm/xóa khối gọi `rectLab.refresh()` sau thao tác thuộc quyền sở hữu; lịch đo gộp các yêu cầu cùng đợt. Trước khi tháo root, gọi `dispose()` để hủy frame còn chờ, disconnect observer và gỡ listener. Không ghi ngược kích thước nguồn từ số đo: đó là thay dữ kiện đang đo và có thể tạo vòng phản hồi, không phải cách làm snapshot mới hơn.

</details>

## Câu hỏi tự kiểm tra

Các câu hỏi này kiểm tra mô hình API và giới hạn lời kết luận, tách khỏi các phép tính thực hành.

1. Vì sao một liên kết dài xuống hai dòng có thể cần `getClientRects()` thay vì chỉ một `getBoundingClientRect()`?
2. Có được nhân `rect.left` với `devicePixelRatio` trước khi ghi `left` của viền CSS không? Đầu ra ảnh chụp màn hình có cùng hợp đồng không?
3. Nếu thẻ có `opacity: 0` nhưng rectangle dương, số đo có mâu thuẫn không và có xác nhận người dùng đã đọc thẻ không?
4. Vì sao kết quả `top + scrollY` của một phần tử fixed không nên được lưu như vị trí layout bất biến?
5. Một requestAnimationFrame đã chạy có đủ chứng minh font, dữ liệu bất đồng bộ và mọi thay đổi layout về sau đều đã ổn định không?
6. Tại sao `isConnected === true` chưa đủ để một callback cũ được phép ghi kết quả của thẻ? Cần kiểm chứng thêm điều gì trong hợp đồng demo?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. Một Element có thể có nhiều mảnh theo dòng. Hộp bao chung chứa cả khoảng trống giữa các mảnh, nên không mô tả biên của từng dòng; dùng danh sách client rect khi đầu ra cần từng mảnh.
2. Không khi đang ghi CSS theo cùng hệ viewport của fixture. Số API dùng CSS pixel, còn devicePixelRatio liên quan một ánh xạ khác; nhân thêm làm viền lệch. Nếu công việc xử lý bitmap ảnh chụp, cần xác định tỉ lệ và gốc của chính ảnh thay vì ngầm dùng quy tắc của viền.
3. Không mâu thuẫn: opacity không biến hộp bao thành phép đo pixel nhìn thấy. Không có căn cứ kết luận đã đọc; việc đo hình học và sự chú ý của người dùng là hai câu hỏi khác nhau.
4. Phần tử fixed có thể giữ vị trí viewport trong khi page scroll đổi, nên phép cộng tạo điểm quy đổi đổi theo lượt. Nó vẫn là dữ kiện hợp lệ của hộp đang trình bày, không phải một neo layout lâu dài.
5. Không. Callback là cơ hội chạy công việc trước một lượt trình bày; nguồn dữ liệu, font hoặc mã khác vẫn có thể làm số đo mất hiệu lực sau đó. Tính năng phải xác định nguồn refresh, không coi một frame là lời hứa hoàn tất toàn ứng dụng.
6. Node có thể vẫn nối với tài liệu nhưng đã được chuyển sang cây do thành phần khác sở hữu. Demo còn kiểm tra document, các node bắt buộc, cha trực tiếp card/canvas và vị trí của viền; instance phải còn hoạt động. Kiểm tra những điều đó tách tham chiếu còn sống khỏi quyền công bố hiện hành.

</details>

## Checklist nghiệm thu

- [ ] Mỗi báo cáo gọi rõ node, đại lượng, hệ tọa độ và mốc đọc; không dùng một trường top cho mọi gốc.
- [ ] Fixture giữ host/tổ tiên không transform hoặc CSS zoom khi dùng phép đổi sang mặt phẳng cuộn đơn giản.
- [ ] Có phép đối chứng riêng cuộn trang và cuộn nội bộ; rectangle và scroll offset được lấy cùng lượt.
- [ ] Dữ liệu đặt viền giữ số gốc và CSS pixel; chỉ làm tròn khi hiển thị báo cáo.
- [ ] Kích thước layout và hộp sau transform có tên cột riêng; callback đo không ghi ngược vào kích thước nguồn.
- [ ] Ca không có box ẩn viền và không công bố điểm 0 như vị trí nghiệp vụ; ca box suy biến được phân biệt.
- [ ] Viền không được dùng làm bằng chứng clipping, che phủ hay người dùng đã nhìn thấy/đọc nội dung.
- [ ] Các lần đọc hình học được gom trước các lần ghi output; các sự kiện dồn được gộp mà không hứa loại mọi layout đồng bộ.
- [ ] Nguồn thay đổi ngoài kích thước có đường refresh được sở hữu rõ; trường hợp không có ResizeObserver vẫn đo thủ công được.
- [ ] Mất quyền sở hữu hoặc dispose chặn công bố cũ; frame, observer và listener được dọn trước lần mount mới.

## Ghi nhớ

Rectangle trả lời một câu hỏi hình học tại một mốc. Muốn dùng kết quả đáng tin cậy, giữ đúng gốc tọa độ, đúng instance và đúng nguồn làm mới; những điều kiện ấy không thay cho kiểm chứng trên engine khi đầu ra cần bám giao diện thực.

## Tài liệu tham khảo

- [CSSOM View: getBoundingClientRect](https://drafts.csswg.org/cssom-view/#dom-element-getboundingclientrect) — nguồn chuẩn cho thuật toán lấy hộp bao và rectangle không live; đây là bản dự thảo đang được duy trì.
- [Geometry Interfaces: DOMRect](https://drafts.csswg.org/geometry/#DOMRect) — tra hình dạng dữ liệu x, y, width, height cùng các cạnh dẫn xuất.
- [CSS Box Model Level 3](https://www.w3.org/TR/css-box-3/#box-model) — đối chiếu content, padding, border và margin trước khi so sánh kích thước.
- [CSS Transforms: Transform rendering model](https://drafts.csswg.org/css-transforms-1/#transform-rendering) — tra tác động của transform lên hình học trình bày và client rectangles.
- [Resize Observer Level 1](https://drafts.csswg.org/resize-observer/#resize-observer-interface) — tra phạm vi theo dõi kích thước, không dùng thay cho mọi thay đổi vị trí.
- [HTML Standard: Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames) — tra cơ chế callback khung hình dùng để gộp việc cập nhật của demo.
- [MDN: getBoundingClientRect](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect) và [getClientRects](https://developer.mozilla.org/en-US/docs/Web/API/Element/getClientRects) — đối chiếu cách sử dụng API và trường hợp nhiều mảnh khi cần đọc ví dụ bổ sung.
