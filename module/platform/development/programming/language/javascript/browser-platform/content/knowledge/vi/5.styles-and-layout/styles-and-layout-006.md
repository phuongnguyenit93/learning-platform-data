# Đọc và điều khiển cuộn với scrollTo và scrollIntoView

> **Trọng tâm:** Chọn đúng hộp nhận lệnh và hệ tọa độ để điều khiển vùng bài học mà không vô tình kéo cả trang. Tách yêu cầu cuộn, số đo quan sát được và focus thành ba hợp đồng riêng để kiểm thử được cả chuyển động, thao tác bàn phím và các lượt bấm chồng nhau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chọn `Window.scrollTo()`, `Element.scrollTo()` hoặc `scrollIntoView()` từ phạm vi thay đổi mà tính năng cho phép.
- Tính khoảng chạy và đổi tọa độ viewport sang đích local trong đúng giả định bố cục của mẫu.
- Phối hợp `scroll-padding`, `scroll-margin` và lựa chọn giảm chuyển động để giữ tiêu đề dễ thấy.
- Cài đặt báo cáo số đo, kiểm tra đích và dọn listener mà không nhầm một tín hiệu bất đồng bộ với hoàn tất yêu cầu.
- Kiểm thử riêng vị trí cuộn, focus, dữ liệu tỷ lệ không hợp lệ và callback cũ sau một lượt bấm mới.

Một bảng bài học có thể tự cuộn bên trong trang, trong khi trang chứa bảng cũng có thanh cuộn riêng. Khi bấm “Đến bài tiếp theo”, cần xác định **hộp nào phải thay đổi vị trí** và **thao tác nào người học thực sự yêu cầu**. Cuộn đúng hàng nhưng kéo cả trang khỏi thanh công cụ vẫn có thể là kết quả sai của tính năng.

Bài này thuộc phần Kiểu dáng và bố cục của JavaScript Browser Platform. Ta nối phép đo với hành vi giao diện: đọc vị trí đang có, chọn lệnh cuộn, chừa chỗ cho thanh tiêu đề và đối chiếu lại kết quả. Ví dụ chỉ dùng dữ liệu học tập trong trang, không gọi API, không lưu tiến độ và không gửi thông tin ra ngoài.

## 1. Chọn hộp cuộn và loại đích trước khi viết lệnh

Có hai nhu cầu khác nhau:

| Nhu cầu của tính năng | Điểm bắt đầu phù hợp | Dữ kiện phải xác định |
| --- | --- | --- |
| Đưa một vùng về đầu hoặc tới một vị trí đã tính | `scroller.scrollTo(...)` | Đúng Element sở hữu vùng cuộn và tọa độ trong vùng đó |
| Đưa trang về vị trí của tài liệu | `window.scrollTo(...)` | Viewport của đúng Window, không phải Element bất kỳ |
| Làm một bài cụ thể xuất hiện theo quan hệ bố cục | `target.scrollIntoView(...)` | Đúng node đích và các hộp tổ tiên có thể bị tác động |
| Chỉ đọc tiến độ cuộn hiện tại | Đọc số đo trên đúng đối tượng | Trục, hướng, khoảng cuộn và thời điểm đọc |

`scrollTo()` diễn đạt **vị trí của hộp nhận lệnh**; `scrollIntoView()` diễn đạt **quan hệ hiển thị của node đích**. Hai lời gọi có thể cùng đưa một bài vào vùng nhìn thấy nhưng không có cùng phạm vi tác động. [CSSOM View](https://www.w3.org/TR/cssom-view/) định nghĩa cả hai nhóm thuật toán; dùng đặc tả để tra hợp đồng, rồi kiểm thử trên trình duyệt mục tiêu.

Ví dụ một panel có `overflow: auto` và chiều cao bị giới hạn. Gọi `window.scrollTo({ top: 0 })` không có nghĩa đưa panel về đầu. Ngược lại, `panel.scrollTo({ top: 0 })` không hứa đưa cả panel đang ở cuối tài liệu vào viewport của trang.

Hãy viết yêu cầu theo đầu ra quan sát được: “vùng bài học về đầu, trang giữ nguyên vị trí” hoặc “đưa tiêu đề bài vào tầm nhìn kể cả khi phải cuộn trang”. Đừng dùng một nhãn mơ hồ như “scroll đúng” cho cả hai yêu cầu.

Luồng quyết định dưới đây giữ việc chọn API ở sau hợp đồng phạm vi, không bắt đầu từ hiệu ứng mượt:

```mermaid
flowchart TD
    A["Nhận yêu cầu từ người học"] --> B{"Chỉ đổi vị trí của một hộp?"}
    B -->|Có| C["Chọn đúng Window hoặc Element receiver"]
    C --> D["Đọc giới hạn và tính tọa độ trong hộp"]
    D --> E["Gửi scrollTo với đích hợp lệ"]
    B -->|Không| F["Chọn node đích và xét các hộp tổ tiên"]
    F --> G["Gửi scrollIntoView với căn chỉnh rõ"]
    E --> H["Đọc lại số đo khi có tín hiệu phù hợp"]
    G --> H
    H --> I["So với hợp đồng và điều kiện bố cục hiện tại"]
    I --> J{"Có yêu cầu focus riêng?"}
    J -->|Có| K["Focus tiêu đề và kiểm tra activeElement riêng"]
    J -->|Không| L["Giữ quyền điều khiển bàn phím hiện tại"]
```

Trong cả hai nhánh, chọn `behavior` sau khi đọc sở thích giảm chuyển động. Đồ thị không có bước “đợi đủ số mili giây rồi coi là xong” vì chuyển động và trạng thái giao diện có thể bị thay đổi giữa chừng.

### Điều kiện để có vùng có thể cuộn

Vùng cần có bố cục và nội dung vượt phạm vi thích hợp. Với một fixture thử nghiệm, kiểm tra computed `overflow`, kích thước viewport của vùng và kích thước nội dung. Chỉ đặt `overflow: auto` lên một div có chiều cao tự giãn hết nội dung chưa tạo ra tình huống thử hữu ích.

`overflow: hidden` không đồng nghĩa cấm mọi cuộn bằng mã; `overflow: clip` có hợp đồng khác. Nội dung bị ẩn vì `display: none` cũng không phải một hộp cuộn đang có hình học để đo. Những khác biệt này thuộc [CSS Overflow](https://drafts.csswg.org/css-overflow/), không nên chữa bằng cách đổi ngẫu nhiên từ `scrollTo()` sang `scrollIntoView()`.

## 2. Đọc số đo và giữ rõ hệ tọa độ

Trên một vùng dọc thông thường có `writing-mode: horizontal-tb`, hướng LTR và nội dung đi xuống:

```js
const current = panel.scrollTop;
const extent = panel.scrollHeight;
const visible = panel.clientHeight;
const maxTop = Math.max(0, extent - visible);
const ratio = maxTop === 0 ? 0 : current / maxTop;
```

Trong bài thử này, `maxTop` biểu đạt khoảng chạy dọc khả dụng, không phải số pixel đã đọc của một bài. `scrollHeight` lớn không cho biết người học đã nhìn thấy mọi đoạn chữ. Tránh gọi tỉ lệ này là “phần trăm hoàn thành khóa học”.

Số đo có thể thay đổi khi nội dung, font, kích thước vùng hoặc bố cục đổi. Nếu tính đích 50% từ mốc ban đầu rồi dùng sau khi thêm nhiều bài, đó là một đích của **mốc cũ**. Ví dụ bên dưới đọc giới hạn ngay tại lúc bấm.

Một số đo không cần là số nguyên tuyệt đối. Khi so sánh vị trí gần cuối trong fixture thông thường, dùng sai số được nêu rõ thay vì ép bằng nhau:

```js
const maxTop = Math.max(0, panel.scrollHeight - panel.clientHeight);
const nearEnd = maxTop > 0 && Math.abs(maxTop - panel.scrollTop) <= 1;
```

Ngưỡng 1 CSS pixel ở đây là chính sách kiểm thử minh họa. Nó không biến mọi khác biệt nhỏ thành lỗi trình duyệt và không định nghĩa “đã đọc xong”.

Đừng bê nguyên khoảng `[0, maxTop]` sang mọi layout. Bố cục đảo chiều, RTL trên trục ngang, overscroll hoặc cấu trúc tài liệu đặc biệt cần một hợp đồng riêng. Trong demo, CSS cố ý cố định chiều và hướng để đầu vào, công thức cùng kết quả có thể đối chiếu. Các giá trị được đọc không bị sửa để làm ảnh chụp “đẹp”; chỉ đích của lệnh mới được giới hạn theo hợp đồng của demo.

### Tọa độ vùng nhìn thấy không phải vị trí cuộn

`target.getBoundingClientRect().top` là vị trí hình học trong hệ viewport, không phải số có thể chuyển thẳng thành `panel.scrollTop`. Hai vùng cuộn ở hai vị trí khác nhau của trang có thể có cùng `scrollTop` nhưng rect khác nhau.

Với **fixture không transform, không CSS zoom, hướng viết thông thường**, một phép đổi có thể viết rõ như sau:

```js
const targetRect = target.getBoundingClientRect();
const panelRect = panel.getBoundingClientRect();
const localTop = panel.scrollTop
  + targetRect.top
  - panelRect.top
  - panel.clientTop;
```

`clientTop` tách viền trên của panel khỏi phần trong nơi nội dung được nhìn qua. Đây là công thức của cấu trúc cụ thể, không phải hàm tổng quát cho mọi hệ tọa độ, iframe, transform hay writing mode. Nếu chọn `scrollIntoView()`, trình duyệt làm phần xác định vị trí phù hợp theo thuật toán của nó; nếu tự chọn `scrollTo()`, ứng dụng chịu trách nhiệm cho các giả định của công thức.

## 3. Chọn căn chỉnh, khoảng chừa và chuyển động có chủ đích

Một lời gọi có thể biểu đạt ý định khá rõ:

```js
heading.scrollIntoView({
  behavior: "instant",
  block: "start",
  inline: "nearest"
});
```

`block` và `inline` là các hướng theo mô hình bố cục, không phải tên khác bất biến của trên và trái. Trong trang viết ngang từ trên xuống, `block: "start"` dễ quan sát ở phía trên. `nearest` chọn cách căn theo thuật toán để tránh dịch chuyển không cần thiết; nó không đảm bảo mọi kích thước của một bài dài đều nằm gọn trong một màn hình.

Mặc định, thao tác vào-tầm-nhìn có thể đi qua nhiều hộp tổ tiên. Tùy chọn `container: "nearest"` có trong đặc tả nhưng cần kiểm tra hành vi hỗ trợ trên tập trình duyệt được dùng. Không nên dựa vào việc truyền một dictionary mà không lỗi để kết luận một tùy chọn đã được áp dụng. Demo cố ý không cần tùy chọn này: một nút dùng cuộn-hộp tính tọa độ, nút khác dùng vào-tầm-nhìn với cảnh báo rõ về phạm vi.

### Chừa chỗ cho thanh sticky mà không dùng timer

Hai khai báo phục vụ hai phía của quan hệ:

```css
.reader {
  overflow: auto;
  scroll-padding-top: 72px;
}

.reader > article {
  scroll-margin-top: 8px;
}
```

Trong thiết kế ví dụ, phía trên vùng được dành 72px cho thanh chú giải và khoảng thở; mỗi bài có thêm 8px quanh đích. `scroll-padding` thuộc container, `scroll-margin` thuộc mục tiêu. Chúng không tạo thêm node và không thay thế chiều cao thật của thanh sticky. Các khai báo này có tác dụng cho thao tác cuộn-vào-tầm-nhìn dù không bật scroll snapping; xem [CSS Scroll Snap](https://drafts.csswg.org/css-scroll-snap/).

Nếu thanh có chiều cao biến đổi theo font hay số dòng, không coi một con số cố định là hợp đồng đúng mãi. Chọn thiết kế CSS đáp ứng hoặc cập nhật khoảng chừa từ phép đo đã kiểm chứng. Bài thử giữ thanh cao cố định, không thực hiện bài toán quan sát chiều cao động.

### `auto`, `smooth` và `instant` không phải ba khoảng thời gian

`auto` tham gia quy tắc `scroll-behavior`; `smooth` yêu cầu chuyển động mượt; `instant` diễn đạt cuộn tức thời theo thuật toán. Không có tùy chọn “500ms” trong các lời gọi này. Thời lượng, chuyển động và khả năng bị người học ngắt không phải hợp đồng do một timer của ứng dụng quyết định.

Tính năng nên để người học yêu cầu chuyển động và tôn trọng lựa chọn giảm chuyển động. Demo mặc định tắt ô mượt; mỗi lượt bấm đọc lại `(prefers-reduced-motion: reduce)`. Nếu yêu cầu giảm chuyển động, lệnh dùng `instant` ngay cả khi ô mượt đang được chọn. [Media Queries Level 5](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion) định nghĩa tín hiệu sở thích; quy tắc ưu tiên ở demo là một quyết định thiết kế của ứng dụng.

## 4. Tách ý định cuộn, kết quả quan sát và focus

Gửi lệnh chưa chứng minh đích cuối đã đạt. Một lệnh mới, thao tác bánh xe hoặc thay đổi layout có thể làm điều kiện khác đi. Vì vậy demo thông báo **“đã gửi yêu cầu”**, còn số liệu bên dưới là **“ảnh chụp hiện tại”**. Nó không đánh dấu hoàn tất học tập dựa trên một thanh cuộn.

Các sự kiện `scroll` phù hợp để cập nhật quan sát. `scrollend`, ở nơi hỗ trợ, cho thêm tín hiệu kết thúc một chuyển động nhưng không phải biên nhận nghiệp vụ của riêng lần bấm cuối. Nếu vị trí không thay đổi, không nên chờ bắt buộc một sự kiện cuộn mới. Cũng không dùng `setTimeout(..., 500)` làm bằng chứng.

Giá trị trả về của các API cuộn cần được đối chiếu với phiên bản đặc tả và triển khai đang dùng. Editor’s Draft CSSOM View có những cập nhật về Promise/kết quả cuộn; không sao chép giả định hỗ trợ từ bản thảo vào mọi trình duyệt. Ví dụ bên dưới không `await` để tuyên bố thành công. Nếu nhận một thenable, nó chỉ lên lịch đọc lại khi settle và xử lý rejection; kết quả quan sát vẫn được ghi bằng số đo.

`requestAnimationFrame()` trong demo chỉ gộp các lần **ghi báo cáo**, không đo thời lượng và không báo “cuộn xong”. Không gọi một chuỗi `scrollIntoView()` trong mọi callback `scroll`; vòng phản hồi ấy sẽ tranh quyền điều khiển với người học.

Cuộn và focus là hai quyết định khác nhau. Có thể yêu cầu đưa tiêu đề vào view mà không chuyển điểm nhập bàn phím. Ngược lại, `focus()` có thể kéo theo cuộn nếu không dùng `preventScroll`. [HTML Standard](https://html.spec.whatwg.org/multipage/interaction.html#dom-focus-dev) mô tả lựa chọn này. Demo có **nút focus riêng**; tiêu đề có `tabindex="-1"` để nhận focus bằng mã và có viền dễ thấy. Không tự cướp focus sau mọi cập nhật vị trí.

## 5. Sản phẩm mẫu: bảng bài học với hai phạm vi điều khiển

### Dữ kiện và hợp đồng của bản thử nghiệm

Tạo hai tệp trong một thư mục học tập riêng và phục vụ qua máy chủ HTTP tĩnh đang dùng. Không cần thư viện, tài khoản hay dữ liệu ngoài.

- Có bốn bài thuộc cùng panel dọc, thứ tự DOM cố định.
- Bấm tỷ lệ chỉ cuộn **panel** bằng một số từ 0 đến 100.
- Bấm “Đến đầu bài trong vùng” dùng công thức của layout mẫu và `panel.scrollTo()`.
- Bấm “Đưa bài vào tầm nhìn” dùng `article.scrollIntoView()`; trang ngoài cũng có thể dịch chuyển.
- Focus là lệnh riêng. Báo cáo không phải vùng `aria-live` để tránh đọc dồn mỗi lần cuộn.
- Fixture dùng hướng viết ngang LTR, không transform, không CSS zoom, không scroll snap và không nội dung nạp muộn. Thay những điều kiện ấy là mở một bài toán mới, không chỉ là thay màu giao diện.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn quan sát cuộn bài học</title>
  <style>
    * { box-sizing: border-box; }
    body {
      max-width: 60rem;
      margin: 0 auto;
      padding: 2rem 1rem 8rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #182334;
      background: #f4f7fb;
    }
    fieldset { margin: 1rem 0; padding: 1rem; }
    label { display: inline-block; margin: .3rem .6rem .3rem 0; }
    button, select, input { font: inherit; }
    button { margin: .3rem .3rem .3rem 0; }
    input[type="number"] { width: 7rem; }
    .reader {
      height: 340px;
      overflow: auto;
      border: 3px solid #435779;
      background: white;
      direction: ltr;
      writing-mode: horizontal-tb;
      scroll-behavior: auto;
      scroll-padding-top: 72px;
    }
    .reader-bar {
      position: sticky;
      top: 0;
      z-index: 1;
      height: 64px;
      padding: 12px;
      background: #dce8fa;
      border-bottom: 1px solid #435779;
    }
    .reader > article {
      min-height: 260px;
      padding: 1rem;
      border-bottom: 2px solid #a7b6ca;
      scroll-margin-top: 8px;
    }
    h2:focus { outline: 3px solid #8c2ed1; outline-offset: 4px; }
    #scroll-status { min-height: 3em; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main id="scroll-lab">
    <h1>Bàn quan sát cuộn bài học</h1>
    <p>Cuộn trang và cuộn khung là hai thao tác độc lập.</p>
    <fieldset>
      <legend>Điều khiển có chủ đích</legend>
      <label>Bài đích
        <select id="scroll-target">
          <option value="unit-1">1. Cây DOM</option>
          <option value="unit-2">2. Sự kiện</option>
          <option value="unit-3">3. Biểu mẫu</option>
          <option value="unit-4">4. Kiểm thử</option>
        </select>
      </label>
      <label>Tỷ lệ vùng (%)
        <input id="scroll-percent" type="number" min="0" max="100"
               step="1" value="50">
      </label>
      <label><input id="scroll-smooth" type="checkbox"> Yêu cầu cuộn mượt</label>
      <div>
        <button id="scroll-ratio" type="button">Đi theo tỷ lệ</button>
        <button id="scroll-local" type="button">Đến đầu bài trong vùng</button>
        <button id="scroll-view" type="button">Đưa bài vào tầm nhìn</button>
        <button id="scroll-top" type="button">Đầu vùng</button>
        <button id="scroll-focus" type="button">Focus tiêu đề, không cuộn</button>
        <button id="scroll-measure" type="button">Chụp số đo</button>
      </div>
    </fieldset>
    <p id="scroll-status" role="status">Chưa gửi yêu cầu cuộn.</p>
    <div id="reader" class="reader" tabindex="0" role="region"
         aria-label="Nội dung bốn bài học">
      <div class="reader-bar">Vùng giữ chỗ cho thanh công cụ: 64px</div>
      <article id="unit-1">
        <h2 tabindex="-1">1. Cây DOM</h2>
        <p>Đọc quan hệ cha, con trực tiếp và hậu duệ bằng một fixture cụ thể.</p>
        <p>Ghi loại node trước khi chọn phương thức cần dùng.</p>
      </article>
      <article id="unit-2">
        <h2 tabindex="-1">2. Sự kiện</h2>
        <p>Gắn một listener và ghi đúng nguồn, đích, điều kiện xử lý.</p>
        <p>Kiểm thử bằng chuột và bàn phím trong trình duyệt mục tiêu.</p>
      </article>
      <article id="unit-3">
        <h2 tabindex="-1">3. Biểu mẫu</h2>
        <p>Tách bản đang nhập, xác thực dữ liệu và phần kết quả.</p>
        <p>Trạng thái lỗi có đường sửa và thử lại.</p>
      </article>
      <article id="unit-4">
        <h2 tabindex="-1">4. Kiểm thử</h2>
        <p>Khôi phục fixture rồi thử từng trường hợp biên độc lập.</p>
        <p>Không lấy một log thành công thay cho mọi điều kiện của tính năng.</p>
      </article>
    </div>
    <h2>Ảnh chụp hiện tại</h2>
    <pre id="scroll-report"></pre>
  </main>
</body>
</html>
```

File `app.js`:

```js
"use strict";

function mountScrollLab(root) {
  if (!root || root.id !== "scroll-lab") {
    throw new Error("Thiếu root scroll-lab");
  }
  const doc = root.ownerDocument;
  const view = doc.defaultView;
  const definitions = {
    port: ["reader", "DIV"],
    select: ["scroll-target", "SELECT"],
    percent: ["scroll-percent", "INPUT"],
    smooth: ["scroll-smooth", "INPUT"],
    ratio: ["scroll-ratio", "BUTTON"],
    local: ["scroll-local", "BUTTON"],
    into: ["scroll-view", "BUTTON"],
    top: ["scroll-top", "BUTTON"],
    focus: ["scroll-focus", "BUTTON"],
    measure: ["scroll-measure", "BUTTON"],
    status: ["scroll-status", "P"],
    report: ["scroll-report", "PRE"]
  };
  const refs = {};
  for (const [key, [id, tag]] of Object.entries(definitions)) {
    const element = doc.getElementById(id);
    if (!element || !root.contains(element) || element.tagName !== tag) {
      throw new Error(`Sai hoặc thiếu phần tử ${id}`);
    }
    refs[key] = element;
  }
  if (!view || typeof refs.port.scrollTo !== "function") {
    throw new Error("Môi trường chưa có API cuộn cần dùng");
  }

  const allowedIds = new Set(["unit-1", "unit-2", "unit-3", "unit-4"]);
  const removers = [];
  let active = true;
  let frame = null;
  let serial = 0;
  let lastIntent = "chưa có";

  function isCurrent() {
    return active && root.isConnected
      && doc.getElementById("scroll-lab") === root;
  }

  function getTarget() {
    const id = refs.select.value;
    if (!allowedIds.has(id)) throw new Error("Mã bài ngoài hợp đồng");
    const target = doc.getElementById(id);
    if (!target || target.tagName !== "ARTICLE"
        || target.parentElement !== refs.port) {
      throw new Error("Bài không còn là con trực tiếp của vùng đọc");
    }
    return target;
  }

  function maxTop() {
    return Math.max(0, refs.port.scrollHeight - refs.port.clientHeight);
  }

  function clampTop(value) {
    if (!Number.isFinite(value)) throw new Error("Đích cuộn không hữu hạn");
    return Math.min(maxTop(), Math.max(0, value));
  }

  function behavior() {
    const reduced = typeof view.matchMedia !== "function"
      || view.matchMedia("(prefers-reduced-motion: reduce)").matches;
    return refs.smooth.checked && !reduced ? "smooth" : "instant";
  }

  function px(value) {
    const number = Number.parseFloat(value);
    if (!/^\d+(?:\.\d+)?px$/.test(value.trim())
        || !Number.isFinite(number) || number < 0) {
      throw new Error("Khoảng chừa của fixture phải là px không âm");
    }
    return number;
  }

  function localTargetTop(target) {
    const targetRect = target.getBoundingClientRect();
    const portRect = refs.port.getBoundingClientRect();
    const padding = px(view.getComputedStyle(refs.port).scrollPaddingTop);
    const margin = px(view.getComputedStyle(target).scrollMarginTop);
    return clampTop(refs.port.scrollTop + targetRect.top
      - portRect.top - refs.port.clientTop - padding - margin);
  }

  function render() {
    if (!isCurrent()) return;
    const target = getTarget();
    const portRect = refs.port.getBoundingClientRect();
    const targetRect = target.getBoundingClientRect();
    const limit = maxTop();
    refs.report.textContent = JSON.stringify({
      requestSerial: serial,
      lastIntent,
      selectedId: target.id,
      scrollTop: refs.port.scrollTop,
      scrollHeight: refs.port.scrollHeight,
      clientHeight: refs.port.clientHeight,
      maxTop: limit,
      windowScrollY: view.scrollY,
      targetTopInViewport: targetRect.top,
      targetTopFromPortInnerEdge: targetRect.top
        - portRect.top - refs.port.clientTop,
      nearEndInThisLayout: limit > 0
        && Math.abs(limit - refs.port.scrollTop) <= 1,
      note: "Số đo hiện tại, không phải biên nhận hoàn tất yêu cầu"
    }, null, 2);
  }

  function schedule() {
    if (!isCurrent() || frame !== null) return;
    frame = view.requestAnimationFrame(() => {
      frame = null;
      try {
        render();
      } catch (error) {
        if (isCurrent()) refs.status.textContent = error.message;
      }
    });
  }

  function issue(label, operation) {
    if (!isCurrent()) return;
    try {
      const result = operation();
      const ownSerial = ++serial;
      lastIntent = label;
      refs.status.textContent = `Đã gửi yêu cầu: ${label}. Đối chiếu số đo hiện tại.`;
      schedule();
      if (result && typeof result.then === "function") {
        result.then(() => {
          if (isCurrent() && ownSerial === serial) schedule();
        }, () => {
          if (isCurrent() && ownSerial === serial) {
            refs.status.textContent = "API báo lỗi cho lượt hiện hành; hãy kiểm tra lại vùng đích.";
            schedule();
          }
        });
      }
    } catch (error) {
      refs.status.textContent = error.message;
    }
  }

  function ratioClick() {
    issue("tỷ lệ của riêng vùng đọc", () => {
      const raw = refs.percent.value.trim();
      if (!/^(?:0|[1-9][0-9]?|100)$/.test(raw)) {
        throw new Error("Nhập số nguyên từ 0 đến 100");
      }
      const targetTop = maxTop() * Number(raw) / 100;
      return refs.port.scrollTo({ top: targetTop, behavior: behavior() });
    });
  }

  function localClick() {
    issue("đầu bài trong riêng vùng đọc", () => {
      const target = getTarget();
      return refs.port.scrollTo({
        top: localTargetTop(target),
        behavior: behavior()
      });
    });
  }

  function intoClick() {
    issue("đưa bài vào tầm nhìn, có thể cuộn cả tổ tiên", () => {
      return getTarget().scrollIntoView({
        block: "start",
        inline: "nearest",
        behavior: behavior()
      });
    });
  }

  function topClick() {
    issue("đầu của riêng vùng đọc", () => {
      return refs.port.scrollTo({ top: 0, behavior: behavior() });
    });
  }

  function focusClick() {
    if (!isCurrent()) return;
    try {
      const heading = getTarget().querySelector("h2");
      if (!heading) throw new Error("Thiếu tiêu đề của bài");
      heading.focus({ preventScroll: true });
      refs.status.textContent = "Đã yêu cầu focus tiêu đề mà không tự cuộn.";
      schedule();
    } catch (error) {
      refs.status.textContent = error.message;
    }
  }

  function on(target, type, callback, options) {
    target.addEventListener(type, callback, options);
    removers.push(() => target.removeEventListener(type, callback, options));
  }

  getTarget();
  render();
  on(refs.ratio, "click", ratioClick);
  on(refs.local, "click", localClick);
  on(refs.into, "click", intoClick);
  on(refs.top, "click", topClick);
  on(refs.focus, "click", focusClick);
  on(refs.measure, "click", schedule);
  on(refs.select, "change", schedule);
  on(refs.port, "scroll", schedule, { passive: true });
  on(view, "scroll", schedule, { passive: true });
  on(view, "resize", schedule);
  if ("onscrollend" in refs.port) on(refs.port, "scrollend", schedule);

  return {
    dispose() {
      if (!active) return;
      active = false;
      serial += 1;
      for (const remove of removers.splice(0)) remove();
      if (frame !== null) view.cancelAnimationFrame(frame);
      frame = null;
    }
  };
}

let scrollLab;
try {
  scrollLab = mountScrollLab(document.getElementById("scroll-lab"));
} catch (error) {
  console.error("Không khởi tạo bàn quan sát:", error);
}
```

### Cách thử và đầu ra cần đối chiếu

1. Chụp số đo lúc mới tải. Bài đầu có thể nằm dưới thanh sticky, panel có khoảng chạy dọc lớn hơn 0. Số pixel chính xác phụ thuộc font, viewport và cách bố trí, không được chép một tổng cố định vào tiêu chí đạt.
2. Giữ ô mượt tắt, nhập `50`, bấm “Đi theo tỷ lệ”. Số đo sau thao tác phải gần nửa `maxTop` của lượt ấy; chỉ panel là đối tượng nhận lệnh. Không nhân `scrollHeight` trực tiếp với 50%, vì một phần chiều cao đang nằm trong viewport.
3. Chọn bài 3, bấm “Đến đầu bài trong vùng”. Đối chiếu `windowScrollY` trước và sau, cùng vị trí bài so với mép trong của panel. Trong fixture không thay đổi từ bên ngoài, đích mong đợi chừa khoảng trên là 80px, trừ khi đích bị giới hạn bởi đầu/cuối vùng.
4. Tải lại rồi chọn bài 4, bấm “Đưa bài vào tầm nhìn”. Quan sát cả trang và panel. Việc trang có thể cuộn không phải bằng chứng thuật toán sai; đây chính là khác biệt cần thử với lệnh chỉ-cuộn-panel.
5. Bật mượt rồi bấm hai bài khác nhau gần nhau. Báo cáo chỉ cho biết ý định gần nhất và số đo đang có. Nó không cộng số request thành số bài đã đọc, không chờ một khoảng thời gian giả định rồi tự tuyên bố hoàn tất.
6. Bật lựa chọn giảm chuyển động trong môi trường thử, để ô mượt vẫn chọn rồi bấm lại. Kiểm tra nhánh chọn `instant`; không kết luận hỗ trợ chỉ từ việc checkbox có hiển thị.
7. Dùng Tab để đi tới các nút và vùng đọc. Bấm focus riêng cho bài đã chọn; inspect `document.activeElement`. Có focus không có nghĩa phần tử đã nhìn thấy, và nút focus không được dùng thay cho lệnh cuộn.

### Vì sao thiết kế này tách những phần tưởng như giống nhau?

- **Hai nút tương ứng hai phạm vi.** Nút local dùng đúng Element nhận lệnh; nút vào-tầm-nhìn ghi rõ khả năng cuộn tổ tiên. Mã không thử một option chưa được kiểm chứng rồi hứa rằng trang ngoài chắc chắn đứng yên.
- **Đọc lại giới hạn tại lúc bấm.** Giá trị tỷ lệ là dữ kiện người học nhập; đích pixel được suy ra từ layout hiện hành. Input sai bị chặn trước khi gọi API, không bị biến chuỗi rỗng thành số 0.
- **Khoảng chừa có chủ sở hữu.** Thanh sticky, `scroll-padding-top` và `scroll-margin-top` thuộc fixture. Phép tính local đọc hai khai báo để đích tính tay không bí mật bỏ qua khoảng dành cho tiêu đề.
- **Quan sát không giả làm xác nhận.** Scroll event, resize và request settle chỉ lên lịch chụp lại. `serial` bảo vệ callback của request cũ khỏi ghi trạng thái lỗi đè lên ý định mới; nó không cưỡng bức engine phải hoàn thành đúng vị trí.
- **Focus là quyết định riêng.** Tiêu đề nhận focus khi được yêu cầu, có viền rõ và không tự kéo viewport lần nữa. Các nút gốc được giữ để thử bàn phím mà không cần mô phỏng button bằng div.
- **Kết thúc instance không thay ý định người học.** `dispose()` dừng listener cùng frame báo cáo, nhưng không tuyên bố hủy mọi smooth scroll mà trình duyệt đang thực hiện. Nơi quản lý giao diện phải gọi dispose trước khi bỏ instance và bỏ cả tham chiếu đến object trả về khi không còn cần.

### Nhánh biên cần thử riêng

Để input trống hoặc nhập `101`, `-1`, `50.5`. Số serial và vị trí panel không được đổi do một request hợp lệ mới; trạng thái báo đúng giới hạn đầu vào. `min`, `max`, `step` trong HTML hỗ trợ nhập nhưng không thay cho validation của handler.

Trong một bản sao, chuyển bài đang chọn ra ngoài panel bằng Elements. Lệnh local và vào-tầm-nhìn phải báo mất quan hệ con trực tiếp thay vì tự tìm một mục giống tên ở nơi khác. Khôi phục fixture trước lượt thử tiếp theo.

Thử panel đủ cao để không còn overflow. `maxTop` thành 0 và lệnh tỷ lệ không tạo khoảng chạy mới. Báo cáo `nearEndInThisLayout` cố ý là false vì không có khoảng cuộn để biểu đạt “gần cuối”; ứng dụng khác có thể đặt chính sách khác nhưng phải gọi tên rõ.

Cuối cùng, đổi `id="scroll-report"` trong bản sao HTML rồi tải lại. Khởi tạo phải báo lỗi trước khi đăng ký một nửa nhóm điều khiển. Thêm timer hoặc gọi `scrollIntoView()` nhiều lần không sửa được một phần tử bắt buộc bị thiếu.

## Lỗi thường gặp và cách sửa

Một báo lỗi có ích cần ghi: trang/iframe nào, Element receiver, node đích, lệnh/options, `scrollTop` trước/sau, giới hạn đang có và thay đổi layout xen giữa. Video màn hình có thể hỗ trợ nhưng không thay thế các giá trị này.

| Cách làm sai hoặc biểu hiện | Nguyên nhân hoặc hậu quả | Cách sửa và đối chiếu |
| --- | --- | --- |
| Gọi `window.scrollTo()` để đưa panel về đầu | Receiver sai; trang đổi vị trí nhưng `panel.scrollTop` không được điều khiển | Gọi `panel.scrollTo({ top: 0, behavior: "instant" })`; kiểm tra panel và `windowScrollY` riêng |
| Thêm timer vì lệnh không gây chuyển động | Có thể không có overflow/box, sai document hoặc đích đã bằng vị trí hiện tại; timer không tạo khoảng chạy | Kiểm tra computed overflow, `scrollHeight`, `clientHeight`, node và document; thử fixture chắc chắn có khoảng chạy, không chờ bắt buộc event khi không dịch chuyển |
| Căn đầu bài nhưng để tiêu đề khuất dưới sticky | Khoảng chừa không khớp phần giao diện che nội dung | Đặt padding của container và margin của target theo thiết kế; so mép trong với khoảng 80px của fixture, trừ trường hợp clamp ở cuối |
| Ghi “xong” hoặc đọc một lần ngay sau lệnh smooth | Lệnh mới chỉ gửi ý định; số đo ngay sau call có thể chưa là vị trí sau cùng | Giữ listener `scroll` để đọc lại, dùng báo cáo trạng thái hiện tại; không dùng timer hay rAF như biên nhận hoàn tất |
| Để lỗi của lượt bấm cũ ghi đè thông báo mới | Callback bất đồng bộ không kiểm tra quyền sở hữu lượt hiện hành | So `ownSerial === serial` và trạng thái mount trước khi ghi; cho lượt cũ settle sau lượt mới trong harness để kiểm tra |
| Bù một hằng số khi công thức local lệch sau khi đổi CSS | Transform, CSS zoom, writing mode hoặc cấu trúc mới phá giả định đổi tọa độ | Phục hồi fixture hoặc thiết kế phép đổi phù hợp layout mới; không tái dùng công thức rồi vá bằng số đoán |
| Coi `scrollIntoView()` là lệnh chuyển focus | Vị trí nhìn thấy không quyết định điểm nhận phím; tự ép focus sau mọi scroll cũng có thể cướp thao tác | Chỉ khi có yêu cầu riêng mới dùng `heading.focus({ preventScroll: true })`; kiểm tra `activeElement` độc lập với số đo cuộn |

Không gắn listener `wheel` với `preventDefault()` chỉ để ép một nhánh cuộn của demo trông ổn. Người học vẫn cần quyền cuộn bằng phương tiện nhập thông thường. Cũng không tự cuộn về bài đã chọn trong mỗi event; đó là cách tạo cuộc giằng co giữa logic và thao tác thật.

Một lần `getBoundingClientRect()` tốn bao nhiêu không thể suy chỉ từ tên API. Trong mẫu nhỏ, gom đọc hình học rồi mới ghi báo cáo. Nếu mở rộng thành danh sách lớn hay công cụ tracking liên tục, cần đo hiệu năng, hạn chế vùng quan sát và xác định thời điểm phù hợp; tăng số lần gọi rAF không tự làm mọi luồng nhanh hơn.

## Bài thực hành

Các ca sau dùng một bản sao hoặc lần tải sạch. Dữ kiện chỉ thuộc bài học, không thao tác trên trang sản phẩm.

1. **Tỷ lệ và khoảng chạy.** Trong một mock, cho `scrollHeight = 1400`, `clientHeight = 400`. Với 0%, 50% và 100%, ghi các `top` mà handler phải gửi. Sau đó đổi nội dung để `scrollHeight = 1800` trước khi bấm lại 50%. Không giữ kết quả cũ làm đáp án cho lượt mới.
2. **Đổi hệ tọa độ có giả định.** Cho `scrollTop = 100`, rect top của bài là 530, rect top của panel là 200, `clientTop = 3`, padding 72 và margin 8. Tính đích local trước khi clamp, rồi ghi kết quả khi maxTop là 900 và khi maxTop là 300.
3. **Chọn phạm vi bằng hợp đồng.** Có một panel ở sâu trong trang. Yêu cầu A: panel cuộn nhưng trang ngoài không nhận lệnh. Yêu cầu B: bài nằm vào tầm nhìn của người học, có thể cần thay đổi vị trí trang. Viết lời gọi hoặc luồng phù hợp cho mỗi yêu cầu; giải thích vì sao một lần thấy hai kết quả giống nhau chưa chứng minh chúng tương đương.
4. **Thiết kế kiểm thử focus và vòng đời.** Bắt đầu từ nút tỷ lệ, chọn một bài ngoài view. Ghi activeElement, vị trí panel rồi dùng riêng lệnh cuộn và lệnh focus. Trong mock, giữ lại callback thenable của một lệnh, gọi `dispose()` rồi mới cho callback chạy. Lập bảng bước thao tác, số đo/focus/thông báo mong đợi và điều kiện không được ghi muộn; đừng yêu cầu số pixel cố định khi mục tiêu chỉ là focus.

<details>
<summary>Đáp án và lý do cho 4 bài thực hành</summary>

1. Khoảng chạy là 1000, nên đích lần lượt 0, 500, 1000. Ở lượt mới khoảng chạy là 1400, đích 50% là 700. Các con số là của bộ dữ kiện giả; báo cáo vị trí thật vẫn cần đọc lại sau call.
2. Đích là `100 + 530 - 200 - 3 - 72 - 8 = 347`. Với maxTop 900, giữ 347; với maxTop 300, gửi 300. Mục tiêu “đầu bài cách mép đúng 80px” có thể không đạt ở gần cuối vì vùng không còn khoảng chạy tương ứng.
3. A chọn đúng panel làm receiver và dùng tọa độ trong chính vùng đó. B chọn node bài cùng `scrollIntoView()` với căn chỉnh rõ. A không tự giải bài toán đưa panel ngoài viewport vào view; B có phạm vi tác động tổ tiên rộng hơn trong luồng mặc định của demo.
4. Bảng thử cần có ít nhất ba nhóm: (a) lệnh cuộn → đối chiếu vị trí quan sát, không suy focus; (b) focus với preventScroll → đúng heading trở thành activeElement, đồng thời đối chiếu vị trí để phát hiện thay đổi ngoài hợp đồng; (c) dispose trước khi callback chạy → không còn listener/rAF của instance và không có ghi thông báo muộn. Nhóm (c) đúng vì instance bị vô hiệu hóa và serial đổi, không phải vì native smooth scroll chắc chắn đã dừng. Sự kiện, browser/platform và tập công nghệ hỗ trợ vẫn cần được thử trong môi trường mục tiêu.

</details>

Ghi lại fixture, mức zoom, kích thước vùng và trạng thái giảm chuyển động khi so sánh hai lượt. Một kết quả đo chỉ có ý nghĩa với điều kiện đã tạo ra nó. Khi người học can thiệp hoặc nội dung thay đổi, ưu tiên tôn trọng tình huống mới hơn thay vì kéo giao diện trở lại một số pixel cũ bằng vòng lặp vô hạn.

## Câu hỏi tự kiểm tra

1. Vì sao cùng một node bài xuất hiện sau hai lời gọi không chứng minh `panel.scrollTo()` và `article.scrollIntoView()` có cùng hợp đồng?
2. Khi vùng đọc không còn overflow, vì sao mẫu đặt `nearEndInThisLayout` là false thay vì kết luận người học đã hoàn thành nội dung?
3. `scroll-padding-top` và `scroll-margin-top` thuộc hai đối tượng nào? Tại sao chúng không bảo đảm khoảng 80px khi đích đã bị giới hạn ở cuối vùng?
4. Ô mượt đang bật nhưng người học chọn giảm chuyển động. Lệnh trong mẫu dùng `behavior` nào và khi nào đọc sở thích đó?
5. Một API trả thenable và thenable đã resolve. Mẫu có thể đổi thông báo thành “bài đã được đọc xong” không? Vai trò đúng của callback và `scrollend` là gì?
6. Sau `dispose()`, một callback cũ vẫn settle và một chuyển động smooth gốc của trình duyệt chưa dừng. Mẫu chịu trách nhiệm ngăn điều gì, và không hứa điều gì?

<details>
<summary>Đáp án và lý do cho 6 câu hỏi tự kiểm tra</summary>

1. `scrollTo()` điều khiển hộp nhận lệnh bằng tọa độ của hộp; `scrollIntoView()` chọn vị trí từ quan hệ bố cục và có thể cuộn nhiều tổ tiên. Cần thử panel nằm ngoài viewport trang và so vị trí của cả hai vùng; một kết quả trùng nhau ở một fixture không xóa khác biệt phạm vi.
2. Không có khoảng chạy để tỷ lệ diễn đạt “gần cuối”, nên false là chính sách được gọi tên của mẫu. Nội dung ngắn vừa một vùng không cho biết người học đã đọc, hiểu hay hoàn thành; dữ kiện học tập cần tiêu chí riêng ngoài hình học.
3. Padding thuộc scroll container, margin thuộc target. Lệnh local tính khoảng chừa rồi clamp theo `[0, maxTop]`; nếu không còn đủ khoảng chạy, đích bị giới hạn và khoảng cách thực tế có thể khác 80px. Không thêm vòng lặp cuộn để cố thắng giới hạn đó.
4. Mẫu dùng `instant`; hàm `behavior()` đọc `matchMedia` mỗi lượt bấm thay vì giữ một giá trị từ lúc mở trang. Sở thích có thể đổi trong phiên, và bật ô mượt không được ưu tiên hơn chính sách giảm chuyển động đã chọn của tính năng.
5. Không. Thenable resolve chỉ làm mẫu lên lịch quan sát lại; kể cả hợp đồng Promise của bản thảo cũng không chứng minh việc đọc hiểu hay trạng thái học tập. `scrollend`, nếu hỗ trợ, bổ sung tín hiệu để đọc số đo, không tự gắn một chuyển động với biên nhận thành công của lần bấm cuối.
6. `dispose()` tháo listener, hủy rAF đang chờ, vô hiệu hóa instance và đổi serial để callback cũ không ghi lên giao diện đã hết quyền. Nó không hứa hủy chuyển động cuộn native; ngăn ghi lỗi thời là trách nhiệm khác với điều khiển chuyển động của trình duyệt.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ thao tác nào chỉ cuộn panel và thao tác nào cho phép cuộn cả tổ tiên.
- [ ] Chạy đủ hai tệp mẫu; xác nhận thiếu phần tử bắt buộc làm khởi tạo dừng trước khi gắn listener.
- [ ] Đối chiếu tỷ lệ 0%, 50%, 100% từ `scrollHeight - clientHeight`, rồi thử lại sau khi đổi kích thước nội dung.
- [ ] Thử tỷ lệ rỗng, âm, lớn hơn 100 và số thập phân; xác nhận không gửi yêu cầu cuộn hợp lệ.
- [ ] So vị trí đầu bài với mép trong của panel, viền, padding và margin; ghi riêng trường hợp clamp gần cuối.
- [ ] Kiểm tra công thức local chỉ được dùng khi fixture vẫn không transform, không CSS zoom và có hướng viết đã nêu.
- [ ] Bật giảm chuyển động trong môi trường thử, giữ ô mượt được chọn và xác nhận nhánh lệnh là `instant`.
- [ ] Kiểm tra bàn phím, focus tiêu đề và viền focus riêng; không suy focus từ vị trí đã cuộn.
- [ ] Bấm nhanh nhiều lượt và cho thenable cũ settle sau lượt mới; xác nhận callback cũ không ghi đè thông báo hiện hành.
- [ ] Thử không overflow và đích đã ở vị trí yêu cầu; không treo luồng vì chờ một `scroll` event không xuất hiện.
- [ ] Gọi `dispose()` trước callback chờ; xác nhận listener và rAF được dọn, giao diện không bị ghi muộn.
- [ ] Ghi trình duyệt, kích thước vùng, zoom và điều kiện bố cục khi kiểm thử; báo cáo số đo, không báo “hoàn thành học” từ thanh cuộn.

## Ghi nhớ

Chọn đúng đối tượng nhận lệnh trước khi chọn hiệu ứng. Giữ riêng tọa độ của hộp, quan hệ của node đích và điểm focus. Thiết kế khoảng chừa bằng hợp đồng bố cục; đọc lại bằng chứng sau thao tác. Một thanh cuộn là trạng thái trình bày, không phải bằng chứng người học đã xem hay hoàn thành nội dung.

## Tài liệu tham khảo

- [W3C CSSOM View Module](https://www.w3.org/TR/cssom-view/) — tra các thành viên cuộn của Window/Element, tọa độ và thuật toán đưa đích vào view; đây là bản thảo công bố, cần đối chiếu triển khai.
- [CSSOM View Editor’s Draft](https://drafts.csswg.org/cssom-view/) — theo dõi thay đổi mới, gồm hợp đồng kết quả cuộn; không mặc định mọi cập nhật đã có trên trình duyệt mục tiêu.
- [CSS Overflow Module Level 3](https://drafts.csswg.org/css-overflow/) — tra scroll container, khác biệt hidden/clip và scroll-behavior.
- [CSS Scroll Snap Module Level 1](https://drafts.csswg.org/css-scroll-snap/) — tra scroll-padding, scroll-margin và vùng nhìn tối ưu, kể cả khi không bật snapping.
- [Media Queries Level 5: prefers-reduced-motion](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion) — tra tín hiệu sở thích giảm chuyển động để chọn chính sách của tính năng.
- [HTML Standard: Focus management APIs](https://html.spec.whatwg.org/multipage/interaction.html#dom-focus-dev) — tra focus và preventScroll; đối chiếu riêng hành vi bàn phím với hành vi cuộn.
