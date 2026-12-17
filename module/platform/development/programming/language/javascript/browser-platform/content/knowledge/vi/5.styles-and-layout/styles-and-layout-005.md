# Phân biệt client, offset, scroll và hệ tọa độ viewport

> **Trọng tâm:** Chọn hộp, gốc tọa độ và mốc đọc trước khi ghép các số đo của giao diện. Nguyên tắc cốt lõi là giữ riêng kích thước bố cục, vị trí đang trình bày và mẫu sự kiện; một phép cộng đúng số học vẫn sai nếu hai đầu vào thuộc hai hệ khác nhau.

## Mục tiêu học tập

- Chọn nhóm client, offset, scroll hoặc rect theo câu hỏi và loại hộp cần đo.
- Tính kích thước client và offset từ dữ kiện box-sizing, padding, border và scrollbar đã biết.
- Đổi một điểm client sang nội dung scroller trong hợp đồng LTR không transform, có kiểm tra biên.
- Phân biệt giá trị tại lúc lấy mẫu sự kiện với hình học đọc ở lượt sau khi cuộn hoặc resize.
- Thiết kế phép đối chứng giữ nguyên offset nhưng đổi rect khi cuộn hoặc scale thẻ con.

Một bảng bài học cuộn bên trong trang có thể cho ba số khác nhau khi hỏi “rộng bao nhiêu”. Một lần bấm lên tiêu đề bên trong bảng cũng có thể cho tọa độ khác lần bấm lên nền bảng, dù người học muốn đo cùng một bề mặt. Trước khi chọn API, cần gọi đúng câu hỏi: đang đo hộp bố cục, vùng bên trong, diện tích có thể cuộn hay vị trí đã trình bày trong viewport?

Bài này thuộc chương **Kiểu dáng và bố cục** của JavaScript Browser Platform. Ta dùng những phép đọc ấy để kiểm thử giao diện, xác định đúng điểm trong vùng cuộn và tránh trộn tọa độ của các gốc khác nhau. Ví dụ chỉ xử lý dữ liệu hình học trong trang thử nghiệm, không đọc tài khoản, không gọi API mạng và không lưu thao tác con trỏ.

## 1. Ghi rõ đối tượng, hộp và gốc trước mỗi phép đo

Một giá trị hình học cần ít nhất bốn nhãn đi kèm:

- **Đối tượng:** phần tử nào trong tài liệu nào, không chỉ một selector dùng ở thời điểm trước.
- **Loại hộp:** cần content, padding, border hay vùng tràn để cuộn.
- **Gốc tọa độ:** viewport, trang, offsetParent hay nội dung của một vùng cuộn.
- **Mốc đọc:** trước hay sau khi cuộn, thay kích thước hoặc đổi transform.

Các số dưới đây dùng **CSS pixel**, không phải số điểm ảnh vật lý trên màn hình. Không tự nhân hoặc chia mọi giá trị cho `devicePixelRatio`. Canvas backing store, ảnh xuất và tọa độ CSS là những hợp đồng khác nhau; việc chuyển đổi cho canvas cần được thiết kế riêng.

Trong hộp đơn giản, thứ tự từ trong ra ngoài là content → padding → border → margin. Đo kích thước không đồng nghĩa đo khoảng cách giữa hai phần tử: margin thường không nằm trong kích thước mà các nhóm API ở bài này trả về. [CSS Box Model](https://www.w3.org/TR/css-box-3/) là nguồn chuẩn cho các vùng ấy.

| Cần trả lời | Điểm xuất phát phù hợp | Không nên suy thêm |
| --- | --- | --- |
| Vùng trong hộp đang dành cho nội dung và padding rộng bao nhiêu? | `clientWidth`, `clientHeight` | Đây không phải tổng chiều rộng có border. |
| Hộp bố cục HTML chiếm kích thước bao ngoài nào? | `offsetWidth`, `offsetHeight` | Chưa tính ảnh hưởng hiển thị của transform. |
| Vùng nội dung cuộn có kích thước và vị trí cuộn nào? | `scrollWidth`, `scrollHeight`, `scrollLeft`, `scrollTop` | Có vùng tràn không tự chứng minh người dùng được cuộn bằng thanh cuộn. |
| Mép hộp đang ở đâu so với viewport? | `getBoundingClientRect()` | Không phải vị trí trong offsetParent hoặc tọa độ nội tại của một hình đã xoay. |
| Điểm của sự kiện thuộc vị trí nào trong viewport? | `clientX`, `clientY` | Không phải tọa độ từ đầu trang hoặc từ một widget tùy chọn. |

Một API có tên gần giống API khác không làm hai kết quả có cùng gốc. `clientWidth` là kích thước của hộp; `event.clientX` là tọa độ của một điểm. Không cộng chúng trước khi xác định ý nghĩa hình học của phép cộng.

## 2. client và offset: hai cách nhìn kích thước bố cục

Với một phần tử khối HTML thông thường, `clientWidth` gồm phần content và padding, không gồm border, margin hoặc phần thanh cuộn dọc chiếm chỗ. `clientHeight` là cặp theo chiều đứng. Giá trị thuộc nhóm kích thước này là số nguyên; không dùng nó để khẳng định kích thước chính xác đến phần lẻ CSS pixel. Xem [clientWidth](https://developer.mozilla.org/en-US/docs/Web/API/Element/clientWidth).

`offsetWidth` và `offsetHeight` cho kích thước bố cục bao gồm border, padding và phần thanh cuộn được bố trí trong hộp. Chúng không gồm margin. Với phần tử không có hộp bố cục, chẳng hạn nằm dưới tổ tiên `display: none`, số đo có thể là 0; đó không phải thông báo rằng dữ liệu DOM đã bị xóa. [offsetWidth](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/offsetWidth) mô tả hợp đồng này.

Giả sử một `div` thử nghiệm không có scrollbar, dùng `box-sizing: content-box`, content rộng 200, padding trái/phải mỗi bên 12 và border trái/phải mỗi bên 3 CSS pixel. Dự đoán cho hộp ấy là:

- `clientWidth` khoảng 224: content cộng hai bên padding.
- `offsetWidth` khoảng 230: thêm hai bên border.
- Margin hai bên không được cộng vào hai phép đo trên.

Đây là phép tính từ dữ kiện giả định của bài thử, không phải số đo đã chạy trên thiết bị của người học. Nếu thay bằng `box-sizing: border-box; width: 200px`, chiều rộng khai báo 200 đã bao cả padding và border. Không lấy công thức của content-box rồi cộng thêm một lần nữa.

### clientLeft và clientTop không phải vị trí của phần tử trên trang

`clientLeft`/`clientTop` giúp đi từ mép border đến mép vùng client. Chúng thường trùng độ dày border trái/trên trong một bố cục LTR đơn giản, nhưng có thể còn tính phần scrollbar nằm ở phía đó. Đặc biệt, không coi `clientLeft` luôn là tên gọi khác của `borderLeftWidth` khi đổi hướng viết.

Các phần tử gốc của tài liệu và body có quy tắc riêng trong CSSOM View; không suy kích thước trang bằng cách áp cơ học công thức hộp con cho body. Muốn lấy viewport trong tài liệu chuẩn, đối chiếu `document.documentElement.clientWidth` với `window.innerWidth` theo việc có tính scrollbar hay không. Muốn thao tác phần tử cuộn của tài liệu, xác định `document.scrollingElement`; đừng mặc định nó luôn là body. Bài thử dưới đây đo div cuộn riêng, không dùng những trường hợp gốc ấy làm dữ kiện cho công thức.

Ngược lại, `offsetLeft`/`offsetTop` mô tả vị trí bố cục liên hệ với **offsetParent**, không với viewport. `offsetParent` cũng không phải tên khác của `parentElement`: các tổ tiên định vị và các trường hợp bố cục đặc biệt ảnh hưởng đến đối tượng này. Trước khi dùng vị trí offset, hãy kiểm tra chính `element.offsetParent`. Xem [offsetParent](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/offsetParent).

Ví dụ trong một sân khấu có `position: relative`, một thẻ `position: absolute; left: 180px; top: 140px` có thể lấy sân khấu làm offsetParent. Cuộn hộp bao ngoài không đổi hai thuộc tính `left` và `top` ấy; vị trí đang nhìn thấy của thẻ vẫn dịch trong viewport. Vì vậy, đặt tooltip cố định ở `offsetLeft` chỉ vì nó có đơn vị pixel là một lỗi chọn gốc.

## 3. scroll: đo vùng tràn và trạng thái cuộn riêng với hộp nhìn thấy

`scrollWidth`/`scrollHeight` phản ánh kích thước vùng cuộn. Chúng có thể lớn hơn vùng client nếu nội dung tràn, và không nên được hiểu là tổng kích thước border-box của mọi node con. Các nội dung hoặc pseudo-element tham gia vùng tràn có thể ảnh hưởng kết quả. [scrollHeight](https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollHeight) giải thích thêm về kích thước vùng cuộn và sai số khi đối chiếu.

Trong một hộp cuộn **LTR, horizontal-tb thông thường**, có nội dung đi từ trên xuống và không dùng trục đảo, có thể lập một chỉ báo tiến độ như sau:

```js
function readVerticalProgress(element, tolerance = 1) {
  const range = Math.max(0, element.scrollHeight - element.clientHeight);
  const current = element.scrollTop;
  const bounded = Math.min(range, Math.max(0, current));
  return {
    range,
    current,
    ratio: range === 0 ? null : bounded / range,
    nearEnd: range <= tolerance || range - bounded <= tolerance
  };
}
```

Ba lựa chọn có chủ ý:

1. `current` giữ giá trị gốc để chẩn đoán; chỉ `bounded` được chặn cho **chỉ báo của demo**.
2. Không có vùng cuộn thì `ratio` là `null`, nghĩa là “không áp dụng”, không tự báo người học đã đọc hết bài.
3. Một ngưỡng dung sai được nêu rõ thay cho so sánh bằng tuyệt đối: vị trí cuộn có thể có phần lẻ trong khi hai kích thước là số nguyên.

Không dùng việc chạm cuối scroll để chứng minh đã đọc, đã hiểu hay đã đồng ý. Nó chỉ là một trạng thái hình học tại thời điểm đọc. Nội dung có thể vừa được thêm hoặc cửa sổ vừa đổi kích thước, làm phạm vi thay đổi mà người dùng không chủ động cuộn.

Đừng mang công thức miền dương sang mọi hướng. Với một vùng RTL mà nội dung tăng về bên trái, `scrollLeft` có thể âm; flex đảo chiều và hành vi cuộn vượt biên cũng cần được xem xét theo môi trường. [scrollLeft](https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollLeft) mô tả những trường hợp này. Việc `Math.abs(scrollLeft)` làm mất dấu không tự tạo một chuẩn hóa đúng cho mọi layout. Hãy giới hạn rõ trục, hướng và miền giá trị của thành phần trước khi chọn hàm quy đổi.

## 4. Viewport, trang và nội dung vùng cuộn là ba hệ khác nhau

`getBoundingClientRect()` trả hình chữ nhật bao của phần tử trong hệ viewport, có tính sự dịch chuyển do cuộn và ảnh hưởng của transform. `left`/`top` có thể âm khi phần tử nằm một phần ngoài vùng nhìn. Kết quả không có nghĩa phần tử thật sự nhìn thấy, không bị cắt hoặc không bị phần tử khác che. Đối chiếu [getBoundingClientRect()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect).

Khi cần vị trí cùng điểm ấy trong hệ trang, trong một trường hợp thông thường có thể dùng `rect.left + window.scrollX` và `rect.top + window.scrollY` tại **cùng lượt đọc**. Đó là phép đổi gốc tại mốc hiện tại. Nó không biến vị trí của một phần tử fixed, sticky hoặc thẻ trong một hộp cuộn con thành một hằng số bất biến qua mọi lần cuộn.

Đối với sự kiện con trỏ, `clientX`/`clientY` cùng loại hệ với rect của viewport; `pageX`/`pageY` thuộc hệ trang. Trong điều kiện trang thông thường, sự khác biệt là độ cuộn của cửa sổ ở lúc sự kiện xảy ra. Không trừ `pageX` trực tiếp cho `rect.left`: một bên đã có phần dịch cuộn của trang, bên kia chưa có. Xem [MouseEvent.clientX](https://developer.mozilla.org/en-US/docs/Web/API/MouseEvent/clientX) và phần sự kiện trong [CSSOM View](https://drafts.csswg.org/cssom-view/#extensions-to-the-mouseevent-interface).

### Đổi một điểm viewport thành điểm trong một scroller đã biết

Với một hộp LTR không transform, không CSS zoom, không có transform/zoom trên tổ tiên, padding bằng 0, ta đặt gốc nội dung ở mép client trên-trái khi `scrollLeft = scrollTop = 0`. Khi ấy:

```js
function pointInScroller(scroller, clientX, clientY) {
  const rect = scroller.getBoundingClientRect();
  const visibleX = clientX - rect.left - scroller.clientLeft;
  const visibleY = clientY - rect.top - scroller.clientTop;
  const inside = visibleX >= 0 && visibleY >= 0 &&
    visibleX < scroller.clientWidth && visibleY < scroller.clientHeight;
  if (!inside) return null;
  return {
    x: visibleX + scroller.scrollLeft,
    y: visibleY + scroller.scrollTop
  };
}
```

Đây là công thức cho **hợp đồng hình học vừa nêu**, không phải helper cho mọi DOM. Chẳng hạn scroller có border trái 6, rect.left là 100, điểm clientX là 156 và scrollLeft là 80 thì tọa độ nội dung X là `156 - 100 - 6 + 80 = 130`. Quên trừ clientLeft gây lệch 6; quên cộng độ cuộn chỉ cho điểm 50 trong phần cửa sổ client đang thấy.

`event.offsetX`/`offsetY` không được dùng thay thế tự động. Khi đọc trong callback đang phân phối sự kiện, chúng liên hệ với **mép padding của target**, không phải root mà tính năng tự chọn. Khi handler trên scroller nhận sự kiện nổi bọt từ span bên trong thẻ, target vẫn có thể là span, không trở thành scroller chỉ vì `currentTarget` là scroller. Hãy chép các giá trị cần thiết thành dữ liệu ngay trong callback; đừng giữ object sự kiện để đọc lại offset ở một lượt bất đồng bộ khác. [MouseEvent.offsetX](https://developer.mozilla.org/en-US/docs/Web/API/MouseEvent/offsetX) và [CSSOM View](https://drafts.csswg.org/cssom-view/#extensions-to-the-mouseevent-interface) là nguồn tra cứu trực tiếp.

### Transform thay đổi câu hỏi nào?

Với một thẻ có hộp bố cục 160 × 90 và `transform: scale(1.25)` không kèm xoay, kích thước rect được kỳ vọng khoảng 200 × 112.5, còn offset vẫn mô tả kích thước bố cục chưa transform. Đây là đối chứng thích hợp để nhận ra rằng “chiều rộng nhìn thấy” và “chiều rộng dùng cho bố cục” khác nhau. [CSS Transforms](https://drafts.csswg.org/css-transforms/#transform-rendering) quy định quan hệ giữa transform, layout và hình học được trả về.

Nếu xoay một hình, rect là hộp bao song song với trục viewport; lấy tỷ lệ `offsetWidth / rect.width` không đủ khôi phục tọa độ nội tại. Phép đổi tổng quát cần quan hệ biến đổi phù hợp, không phải thêm hoặc bớt một scrollTop. Trong ví dụ sau chỉ thẻ con được scale, còn gốc scroller và tổ tiên không được transform; công thức điểm vẫn đổi về **scroller**, không đổi về không gian của thẻ đã scale.

Pinch zoom còn làm nổi bật khác biệt giữa layout viewport và visual viewport. Nếu thiết kế UI bám vùng nhìn khi zoom hoặc bàn phím ảo xuất hiện, phải chọn mô hình đó riêng, xem `window.visualViewport` và kiểm thử trên thiết bị mục tiêu. Không coi những công thức cho bản desktop thông thường dưới đây là một thuật toán đặt overlay hỗ trợ mọi trạng thái zoom.

## 5. Sản phẩm mẫu: bàn đo hộp, cuộn và điểm con trỏ

Sơ đồ sau tách đường đọc trạng thái hiện tại khỏi đường lấy mẫu một sự kiện. Chỉ báo cáo cuối cùng mới đặt hai nhóm cạnh nhau, không dùng scroll mới để diễn giải lại client cũ:

```mermaid
flowchart TD
    Ask["Chọn câu hỏi và gốc đo"] --> Contract["Kiểm tra miền LTR và cấu trúc fixture"]
    Contract --> Kind{"Đọc hiện tại hay lấy mẫu điểm?"}
    Kind -->|Hiện tại| Layout["Đọc client, offset, scroll và rect cùng lượt"]
    Kind -->|Điểm sự kiện| Event["Chép client và rect trong callback"]
    Event --> Inside{"Điểm nằm trong vùng client?"}
    Inside -->|Không| Ignore["Bỏ mẫu ngoài vùng; giữ báo cáo trước"]
    Inside -->|Có| Convert["Trừ rect và inset; cộng scroll cùng mốc"]
    Convert --> History["Giữ điểm cùng scroll lúc lấy mẫu"]
    Layout --> Report["Xuất snapshot theo nhóm có nhãn"]
    History --> Report
    Report --> Compare["Đối chiếu sau cuộn, resize hoặc scale thẻ"]
```

### Dữ kiện và đầu ra

Tạo hai file trong một thư mục thử nghiệm riêng, phục vụ bằng máy chủ HTTP tĩnh đang dùng trong môi trường phát triển. Trang không cần thư viện ngoài. Demo quy định LTR, horizontal-tb, scroller không padding và không transform. Thẻ mục tiêu được đặt tại X = 180, Y = 140 trong bề mặt 760 × 500. Không thêm CSS zoom hoặc transform lên body, root, scroller hay bề mặt.

Đầu ra là một snapshot JSON gồm các nhóm được đặt tên riêng: hộp scroller, vị trí thẻ trong offsetParent, rect trong viewport và mẫu điểm của một lần nhấn. Các mẫu điểm luôn được ghi nhãn **lúc lấy mẫu**; khi cuộn tiếp, ứng dụng không giả vờ rằng tọa độ client cũ là vị trí hiện tại của con trỏ.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn đo hình học</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 160vh;
      font: 16px/1.45 system-ui, sans-serif;
    }
    #geometry-lab {
      width: min(48rem, calc(100% - 2rem));
      margin: 3rem auto;
    }
    .controls { display: flex; flex-wrap: wrap; gap: .5rem; margin: 1rem 0; }
    button { font: inherit; padding: .4rem .7rem; }
    #scroller {
      width: min(100%, 420px);
      height: 240px;
      padding: 0;
      border: 6px solid #334155;
      overflow: auto;
      direction: ltr;
      writing-mode: horizontal-tb;
      scroll-behavior: auto;
      overscroll-behavior: none;
      background: #f8fafc;
    }
    #scroller:focus-visible { outline: 3px solid #0e7490; outline-offset: 3px; }
    #surface {
      position: relative;
      width: 760px;
      height: 500px;
      background-image:
        linear-gradient(#cbd5e1 1px, transparent 1px),
        linear-gradient(90deg, #cbd5e1 1px, transparent 1px);
      background-size: 40px 40px;
    }
    #target {
      position: absolute;
      left: 180px;
      top: 140px;
      width: 160px;
      height: 90px;
      border: 4px solid #0e7490;
      padding: 12px;
      display: grid;
      place-content: center;
      background: #cffafe;
      transform-origin: 0 0;
      line-height: 1.3;
    }
    #target.is-scaled { transform: scale(1.25); }
    #target span { display: block; }
    #report {
      height: 28rem;
      overflow: auto;
      padding: .75rem;
      border: 1px solid #94a3b8;
      background: #f1f5f9;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      font: 13px/1.4 ui-monospace, monospace;
    }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main id="geometry-lab">
    <h1>Bàn đo hình học</h1>
    <p id="instructions">Cuộn hộp hoặc cuộn trang, rồi so các nhóm trong báo cáo.
      Nhấn lên nền, thẻ và dòng chữ để lấy mẫu điểm. Có thể dùng bàn phím
      để cuộn vùng được focus và dùng các nút đo độc lập.</p>
    <div class="controls">
      <button id="measure" type="button">Đọc lại</button>
      <button id="step" type="button">Cuộn hộp thêm 80 × 50</button>
      <button id="reset" type="button">Về đầu hộp</button>
      <button id="scale" type="button" aria-pressed="false">Scale thẻ 1.25</button>
    </div>
    <div id="scroller" tabindex="0" role="region"
      aria-label="Bề mặt thử hình học" aria-describedby="instructions">
      <div id="surface">
        <div id="target">
          <span>Thẻ bài học</span>
          <span>160 × 90 CSS px</span>
        </div>
      </div>
    </div>
    <p id="status" role="status">Chưa khởi tạo.</p>
    <h2>Snapshot số liệu</h2>
    <pre id="report"></pre>
  </main>
</body>
</html>
```

File `app.js`:

```js
function mountGeometryLab(root) {
  if (!root || root.nodeType !== 1) throw new Error("Thiếu root Element");
  const doc = root.ownerDocument;
  const view = doc.defaultView;
  if (!view) throw new Error("Tài liệu không có Window");
  const one = (id, tag) => {
    const found = root.querySelectorAll(`#${id}`);
    if (found.length !== 1 || found[0].localName !== tag) {
      throw new Error(`Cần đúng một ${tag}#${id}`);
    }
    return found[0];
  };
  const refs = {
    scroller: one("scroller", "div"),
    surface: one("surface", "div"),
    target: one("target", "div"),
    measure: one("measure", "button"),
    step: one("step", "button"),
    reset: one("reset", "button"),
    scale: one("scale", "button"),
    status: one("status", "p"),
    report: one("report", "pre")
  };
  if (refs.surface.parentElement !== refs.scroller ||
      refs.target.parentElement !== refs.surface) {
    throw new Error("Sai cấu trúc của bề mặt đo");
  }
  let active = true;
  let frame = null;
  let lastPoint = null;
  let reason = "Khởi tạo";
  const listeners = [];
  const current = () => active && root.isConnected &&
    refs.surface.parentElement === refs.scroller &&
    refs.target.parentElement === refs.surface &&
    root.contains(refs.scroller) && root.contains(refs.report);
  const rounded = value => Math.round(value * 1000) / 1000;
  const rectData = node => {
    const r = node.getBoundingClientRect();
    return {
      left: rounded(r.left), top: rounded(r.top),
      width: rounded(r.width), height: rounded(r.height)
    };
  };
  function readSnapshot() {
    const box = refs.scroller;
    const target = refs.target;
    const maxX = Math.max(0, box.scrollWidth - box.clientWidth);
    const maxY = Math.max(0, box.scrollHeight - box.clientHeight);
    return {
      contract: "LTR; horizontal-tb; gốc và tổ tiên không transform/zoom",
      reason,
      windowAtRead: { scrollX: view.scrollX, scrollY: view.scrollY },
      scroller: {
        client: { width: box.clientWidth, height: box.clientHeight,
          leftInset: box.clientLeft, topInset: box.clientTop },
        offset: { width: box.offsetWidth, height: box.offsetHeight },
        scroll: { width: box.scrollWidth, height: box.scrollHeight,
          left: box.scrollLeft, top: box.scrollTop, maxX, maxY },
        rectInViewport: rectData(box)
      },
      target: {
        expectedOffsetParent: target.offsetParent === refs.surface,
        offsetInParent: { left: target.offsetLeft, top: target.offsetTop },
        layoutSize: { width: target.offsetWidth, height: target.offsetHeight },
        clientSize: { width: target.clientWidth, height: target.clientHeight },
        scaled: target.classList.contains("is-scaled"),
        rectInViewport: rectData(target)
      },
      pointAtCapture: lastPoint
    };
  }
  function render() {
    if (!current()) return;
    const snapshot = readSnapshot();
    refs.report.textContent = JSON.stringify(snapshot, null, 2);
    refs.status.textContent = `${reason}. Số liệu mới đã được đọc.`;
  }
  function requestRead(nextReason) {
    if (!current()) return;
    reason = nextReason;
    if (frame !== null) return;
    frame = view.requestAnimationFrame(() => {
      frame = null;
      render();
    });
  }
  function capture(event) {
    if (!current() || !Number.isFinite(event.clientX) ||
        !Number.isFinite(event.clientY)) return;
    const box = refs.scroller;
    const r = box.getBoundingClientRect();
    const vx = event.clientX - r.left - box.clientLeft;
    const vy = event.clientY - r.top - box.clientTop;
    if (vx < 0 || vy < 0 || vx >= box.clientWidth || vy >= box.clientHeight) {
      return;
    }
    lastPoint = {
      targetTag: event.target.localName || "không phải Element",
      client: { x: event.clientX, y: event.clientY },
      page: { x: event.pageX, y: event.pageY },
      offsetFromActualTarget: { x: event.offsetX, y: event.offsetY },
      scrollAtCapture: { left: box.scrollLeft, top: box.scrollTop },
      contentPointInScroller: { x: rounded(vx + box.scrollLeft),
        y: rounded(vy + box.scrollTop) }
    };
    requestRead("Lấy mẫu pointerdown; mẫu không tự cập nhật khi cuộn tiếp");
  }
  function listen(target, type, fn, options) {
    target.addEventListener(type, fn, options);
    listeners.push(() => target.removeEventListener(type, fn, options));
  }
  listen(refs.measure, "click", () => requestRead("Đọc theo yêu cầu"));
  listen(refs.step, "click", () => {
    if (!current()) return;
    refs.scroller.scrollLeft += 80;
    refs.scroller.scrollTop += 50;
    requestRead("Yêu cầu cuộn thêm; báo cáo đọc vị trí thực nhận");
  });
  listen(refs.reset, "click", () => {
    if (!current()) return;
    refs.scroller.scrollLeft = 0;
    refs.scroller.scrollTop = 0;
    lastPoint = null;
    requestRead("Về đầu hộp và xóa mẫu điểm cũ");
  });
  listen(refs.scale, "click", () => {
    if (!current()) return;
    const next = !refs.target.classList.contains("is-scaled");
    refs.target.classList.toggle("is-scaled", next);
    refs.scale.setAttribute("aria-pressed", String(next));
    requestRead("Đổi scale của riêng thẻ con");
  });
  listen(refs.scroller, "pointerdown", capture);
  listen(refs.scroller, "scroll", () => requestRead("Cuộn bên trong hộp"),
    { passive: true });
  listen(view, "scroll", () => requestRead("Cuộn trang"), { passive: true });
  listen(view, "resize", () => requestRead("Đổi kích thước viewport"));
  render();
  return {
    dispose() {
      if (!active) return;
      active = false;
      if (frame !== null) view.cancelAnimationFrame(frame);
      frame = null;
      for (const remove of listeners) remove();
      lastPoint = null;
    }
  };
}

mountGeometryLab(document.getElementById("geometry-lab"));
```

### Cách đối chiếu các lượt thử

1. Tải trang, đọc `target.expectedOffsetParent`. Nó phải là true trong đúng fixture này. `offsetInParent` dự kiến là 180/140, `layoutSize` là 160/90; `clientSize` dự kiến là 152/82 vì border bốn phía, không có scrollbar trên thẻ. Các kích thước cụ thể này chỉ áp dụng cho CSS của bản thử.
2. Bấm cuộn thêm. `scroll.left/top` của scroller tăng đến mức trình duyệt chấp nhận, nhưng offset của thẻ vẫn giữ 180/140. Rect của thẻ trong viewport thay đổi. Khi chạm biên, lệnh “thêm 80” không có nghĩa kết quả luôn tăng đủ 80.
3. Bấm scale. Offset size của thẻ không đổi, trong khi rect width/height dự kiến tăng lên khoảng 200/112.5 trong điều kiện đã nêu. Scroller không bị scale nên các phép đổi về nó vẫn dùng cùng công thức.
4. Nhấn lên nền rồi nhấn lên chữ của thẻ. Đọc `targetTag` và `offsetFromActualTarget` để thấy vì sao không nên coi offset của sự kiện là điểm tính từ scroller. Nhóm `contentPointInScroller` luôn dùng gốc mà ứng dụng chọn.
5. Cuộn cả trang. Rect của hộp so với viewport đổi; trạng thái cuộn nội bộ có thể vẫn như cũ. `pointAtCapture` vẫn là lịch sử của lần nhấn, không là điểm con trỏ mới.
6. Bấm về đầu: tọa độ cuộn thực nhận trở về 0 trong hợp đồng demo và mẫu điểm bị xóa. Không có trạng thái cần lấy từ Local Storage để khôi phục.

Không khóa một con số cố định cho chiều rộng scrollbar của hệ điều hành. Với scroller, hãy đối chiếu `offsetWidth`, `clientWidth`, hai border và scrollbar thực tế. Thanh cuộn overlay có thể không chiếm chỗ như một thanh cuộn truyền thống. Tỷ lệ hiển thị và kích thước viewport cũng ảnh hưởng những giá trị đo, nên kết quả kiểm thử cần ghi kèm môi trường.

Các quyết định thiết kế quan trọng:

- **Một gốc đo tường minh:** chỉ `scroller` là gốc của phép đổi điểm. Scale của thẻ con không bị nhầm là scale của gốc ấy.
- **Báo cáo giữ số nguyên thủy:** rect được chép thành dữ liệu; offsetParent được kiểm chứng bằng so sánh đối tượng. Không để người học mở một DOM object đã đổi tiếp rồi tưởng đó là log lịch sử.
- **Tách mẫu điểm và hình học hiện tại:** không trộn sự kiện đã xảy ra với scroll được đọc ở lượt sau để tính lại một điểm giả.
- **Báo cáo ở ngoài hộp đang đo:** ghi JSON không chèn thêm con hoặc làm tăng nội dung scroll của bề mặt. Nhiều sự kiện được gom về một lần đọc theo frame, nhưng đây không phải lời bảo đảm mọi layout read đều miễn phí.
- **Có điểm kết thúc vòng đời:** `dispose()` bỏ listener và hủy frame chờ. Khi nhúng lại như thành phần, nơi quản lý phải giữ object trả về, gọi dispose trước khi tháo hoặc mount lại. Bản HTML độc lập chỉ mount một lần.

**Nhánh biên:** bấm cuộn thêm nhiều lần đến cuối. Phải thấy tọa độ dừng tại miền thực của hộp, không có bộ đếm tự tăng giả. Đổi kích thước cửa sổ rồi đo lại: maxX/maxY được tính mới, không lấy giới hạn của lúc mount. Trong một bản sao khác, đổi `id="report"` rồi tải lại. Khởi tạo phải báo thiếu phần tử trước khi gắn bất kỳ listener nào; chờ thêm một timer không sửa được hợp đồng HTML.

Không đặt transform lên scroller để “thử xem công thức có tự đúng không” rồi dùng kết quả sai trong sản phẩm. Muốn nghiên cứu trường hợp đó, tạo một phép thử riêng với hợp đồng đổi hệ đầy đủ. Cũng không dùng bảng này làm công cụ xác nhận khả năng tiếp cận hoặc va chạm chính xác của hình xoay; nó chỉ so các lớp hình học đã nêu.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Sửa width vì offsetWidth là 160 nhưng rect.width là 200. | Scale làm đổi hộp trình bày, không đổi kích thước bố cục; sửa width để ép hai số bằng nhau làm sai dữ kiện gốc. | Tắt rồi bật scale của thẻ con, giữ offset và rect thành hai cột; chọn API theo mục đích thay vì ép bằng nhau. |
| Dùng offsetX của sự kiện nổi bọt làm điểm tính từ scroller. | Target chuyển từ nền sang span; gốc offset đổi và vị trí bị lệch dù handler không đổi. | Dùng clientX/Y và rect/inset của scroller cùng mốc; nhấn cả nền lẫn chữ để kiểm tra cùng phép đổi gốc. |
| Trừ pageX cho rect.left rồi cộng scrollLeft. | Một số đã có phần cuộn trang, một số còn trong hệ viewport; kết quả lệch theo window.scrollX. | Dùng clientX với rect.left, hoặc đổi cả hai sang hệ trang tại cùng mốc. Thử lại sau khi cuộn trang, không chỉ ở gốc. |
| Đặt overlay viewport ở offsetTop của thẻ trong vùng cuộn. | Offset liên hệ offsetParent, không tự trừ mọi nguồn cuộn; overlay đứng yên khi thẻ dịch. | Kiểm tra offsetParent và đọc rect hiện tại cho overlay; đối chiếu riêng một lượt cuộn trang và một lượt cuộn hộp. |
| Đợi scrollTop + clientHeight bằng tuyệt đối scrollHeight. | Vị trí có phần lẻ còn kích thước là số nguyên; chỉ báo có thể không nhận ra trạng thái gần cuối. | Nêu dung sai trong miền LTR hỗ trợ, giữ current gốc và thử giá trị cách biên 0.4 thay vì sửa số bằng làm tròn mọi đầu vào. |
| Tăng bộ đếm cuộn nội bộ thêm 80 sau mỗi lần bấm. | Lệnh bị chặn ở biên hoặc kích thước vùng đã đổi; bộ đếm không còn là scroll thực. | Đọc scrollLeft/Top sau lệnh và tính lại maxX/maxY; ở gần cuối, xác nhận báo cáo chỉ tăng phần thực nhận. |
| Thấy client hoặc offset bằng 0 rồi tạo lại node vì nghĩ node đã mất. | Node có thể vẫn trong DOM nhưng không có hộp do display của chính nó hoặc tổ tiên; thao tác dựng lại chữa sai tầng. | Kiểm tra danh tính, connectivity và computed display riêng; khôi phục CSS trong fixture rồi đo lại mà không thay đối tượng. |

Khi gửi một báo lỗi, kèm URL của bản thử, viewport, tỉ lệ zoom, hướng viết, phần tử nhận lệnh, offsetParent, các nhóm số trước/sau và một chuỗi thao tác tái hiện. Một ảnh chụp có thẻ nằm lệch không tự cho biết phép cộng đã trộn những hệ nào.

Không đọc nối tiếp toàn bộ chiều cao của hàng trăm thẻ sau từng lần ghi style chỉ để “chắc chắn”. Chốt yêu cầu đo, gom các phép đọc cần thiết và chỉ công bố báo cáo sau lượt đọc. Tối ưu tránh layout lặp là chủ đề sâu hơn; `requestAnimationFrame` không tự chứng minh mã không thể làm trình duyệt tính lại layout.

## Bài thực hành

Mỗi ca dưới đây dùng một lần tải mới hoặc fixture riêng. Ghi dự đoán trước, rồi nộp dữ kiện đo cùng điều kiện môi trường; không sửa trang sản phẩm.

1. Một khối content-box có content rộng 240, padding ngang mỗi bên 10, border ngang mỗi bên 2 và không có scrollbar. Tính clientWidth và offsetWidth. Sau đó đổi cùng width khai báo 240 sang border-box, giữ padding/border, rồi tính lại. Phân biệt chiều rộng khai báo với vùng content còn lại.
2. Trong demo, ghi offsetInParent và rect của thẻ trước/sau một lần cuộn nội bộ. Nêu nhóm nào phải giữ theo CSS, nhóm nào thay và thông tin nào cần đọc lại sau khi cuộn trang.
3. Một điểm có clientX = 210, clientY = 180. Scroller không transform có rect.left = 100, rect.top = 80, clientLeft = clientTop = 6, scrollLeft = 40, scrollTop = 25; clientWidth = 300, clientHeight = 200. Kiểm tra điểm có nằm trong vùng client rồi tính tọa độ nội dung.
4. Với scrollHeight = 801, clientHeight = 200, scrollTop = 600.6 và dung sai 1, tính range, ratio gần đúng và nearEnd theo helper. Sau đó nội dung tăng làm scrollHeight = 1001, các số còn lại giữ nguyên. Tính lại kết quả và viết rõ vì sao lần gần-cuối trước không chứng minh đã đọc hết.

<details>
<summary>Gợi ý đối chiếu cho các lượt thực hành</summary>

1. Lượt content-box: client khoảng 260, offset khoảng 264. Lượt border-box: offset khoảng 240, client khoảng 236; content còn khoảng 216. Không có scrollbar và các giá trị nguyên là giả định để phép tính này đủ dữ kiện.
2. Offset giữ 180/140 trong đúng cấu trúc offsetParent của fixture. Rect thay theo phần dịch scroll; nếu trang cũng cuộn, phải lấy rect ở mốc mới. Hai nguồn cuộn không phải cùng một biến.
3. Điểm thấy trong client là X = 104, Y = 94, nằm trong miền 300 × 200. Điểm nội dung là X = 144, Y = 119. Border được trừ trước, scroll được cộng sau; không cộng thêm window.scrollX vào công thức dùng client/rect cùng hệ.
4. Ban đầu range = 601, tỷ lệ xấp xỉ 0.999334 và nearEnd là true vì còn 0.4. Sau khi thêm nội dung, range = 801, tỷ lệ xấp xỉ 0.749813 và nearEnd là false vì còn 200.4. Mốc cuộn chỉ mô tả hình học đã đọc, không ghi nhận việc người học đã hiểu nội dung hay tạo một kết luận bất biến cho lần sau.

</details>

## Câu hỏi tự kiểm tra

Trả lời bằng loại hộp, gốc hoặc thời điểm cụ thể, không chỉ bằng tên phương thức.

1. Vì sao clientWidth của một div khối không phải chiều rộng vùng content thuần, dù tên property có chữ client? Hai loại phần nào phải phân biệt khi có scrollbar dọc chiếm chỗ?
2. Một thẻ giữ nguyên offsetLeft sau khi hộp cha cuộn. Có phải scroll handler đã không chạy không? Cần dùng phép đọc nào để biết vị trí hiện tại của thẻ trong viewport?
3. Trong đúng demo, scale chỉ đặt trên target chứ không trên scroller. Có thể dùng công thức pointInScroller để lấy tọa độ nội dung scroller không? Kết quả ấy có phải tọa độ nội tại của target đã scale không?
4. Vì sao offsetX đọc trong handler trên scroller vẫn có thể tính từ span? Việc đổi nơi đăng ký listener có tự đổi target thành currentTarget không?
5. Đã lưu pointAtCapture, rồi người học cuộn hộp thêm 50 CSS px. Vì sao không nên cộng 50 vào client cũ và gọi đó là vị trí hiện tại của con trỏ? Báo cáo nên giữ những nhóm dữ liệu nào?
6. Một phần tử có rect.width lớn hơn 0 và rect nằm trong viewport. Có thể kết luận nó không bị cắt, không bị che và có thể dùng làm đích tương tác chính xác không? Nêu một giới hạn của hộp bao.

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Với div khối thông thường, clientWidth tính cả padding nhưng không tính border hoặc phần scrollbar chiếm chỗ trong hộp. Cần tách vùng client khỏi content thuần và khỏi border-box; không dùng một tổng cộng padding/border mà quên chính sách scrollbar của phép đo.
2. Không thể kết luận handler không chạy: offset vẫn mô tả quan hệ bố cục với offsetParent, không phải kết quả trừ cuộn của mọi tổ tiên. Đọc getBoundingClientRect ở lượt cần vị trí trình bày và so với dữ kiện trước lượt cuộn.
3. Có, nếu vẫn giữ đầy đủ hợp đồng không transform/zoom ở scroller và tổ tiên cùng padding bằng 0. Kết quả thuộc hệ nội dung scroller. Nó không hoàn nguyên phép scale để thành điểm nội tại của target, nên không dùng nó như phép đổi chung cho hình con có transform.
4. Sự kiện nổi bọt giữ target của lần phát; listener đang chạy chỉ xác định currentTarget. Trong fixture, span có thể là target nên offset liên hệ mép padding của span. Công thức dùng rect của scroller giải quyết lựa chọn gốc một cách tường minh, không bằng cách chuyển nơi nghe.
5. Mẫu cũ không cho biết con trỏ có đứng yên, di chuyển hay đã rời vùng; cuộn nội dung không phải một sự kiện đo vị trí con trỏ mới. Giữ client, scroll và điểm nội dung ở lúc capture riêng với scroll/rect hiện tại. Chỉ cập nhật nhóm điểm khi có mẫu sự kiện mới hợp lệ.
6. Không. Rect là hộp bao hình học, không là bản đồ phần thực sự nhìn thấy hoặc nhận tương tác; nó có thể bao cả vùng trống của hình xoay, vùng bị overflow cắt hoặc vùng bị phần tử khác che. Cần thêm quy tắc và phép kiểm thử phù hợp nếu tính năng cần visibility hoặc hit testing.

</details>

## Checklist nghiệm thu

- [ ] Mỗi số đo trong báo cáo có nhãn phần tử, loại hộp, gốc và thời điểm đọc.
- [ ] Fixture được xác nhận LTR, horizontal-tb; scroller cùng tổ tiên không có transform/zoom và giữ padding bằng 0.
- [ ] Các phép tính client/offset ghi rõ box-sizing, border, padding và giả định scrollbar, không khóa một độ rộng scrollbar chung cho mọi thiết bị.
- [ ] offsetParent của target được đối chiếu với surface trước khi dùng giá trị offset làm dữ kiện thử.
- [ ] Mọi phép đổi điểm trừ rect cùng hệ client, trừ inset rồi cộng scroll của cùng lượt lấy mẫu.
- [ ] Điểm ở border, scrollbar hoặc ngoài vùng client bị loại theo biên đã công bố, không ghi thành mẫu nội dung hợp lệ.
- [ ] Đã đối chiếu riêng cuộn trang, cuộn hộp, resize và scale thẻ con; không yêu cầu offset size đổi theo transform.
- [ ] Báo cáo giữ giá trị primitive của lần capture riêng với hình học hiện tại; không đọc lại object sự kiện muộn để tạo lịch sử.
- [ ] Trường hợp chạm cuối đọc scroll thực; giới hạn và nearEnd được tính lại khi kích thước nội dung đổi, không dùng làm bằng chứng đã đọc.
- [ ] Thiếu report làm mount dừng trước khi đăng ký handler; dispose hủy frame chờ và bỏ listener trước khi nơi quản lý tháo hoặc mount lại.

## Ghi nhớ giới hạn trước khi dùng vào sản phẩm

Các nhóm số đo không cạnh tranh để trả một “kích thước đúng nhất”. Chúng trả lời những câu hỏi khác nhau. Chọn hộp và gốc trước, giữ đúng tài liệu và thời điểm đọc, rồi mới cộng trừ.

Với một thành phần cần tương tác chính xác, hãy kiểm thử ít nhất hai kiểu scrollbar, một lượt resize, trang đã cuộn và nguồn cuộn con. Nếu hỗ trợ RTL, writing-mode khác, zoom/transform hoặc iframe, phải mở rộng hợp đồng một cách tường minh. Không âm thầm tái sử dụng một helper LTR đơn giản cho các trường hợp ấy.

## Tài liệu tham khảo

- [CSSOM View Module Level 1](https://drafts.csswg.org/cssom-view/) — đặc tả đang phát triển cho client, offset, scroll, rect, sự kiện tọa độ và VisualViewport; dùng các phần tương ứng khi cần thuật toán chi tiết.
- [CSS Box Model Level 3](https://www.w3.org/TR/css-box-3/) và [CSS Transforms Level 1](https://drafts.csswg.org/css-transforms/#transform-rendering) — tra các vùng hộp và phân biệt bố cục với phép biến đổi trình bày.
- [MDN: clientWidth](https://developer.mozilla.org/en-US/docs/Web/API/Element/clientWidth), [offsetWidth](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/offsetWidth) và [offsetParent](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/offsetParent) — tra hình dạng giá trị, hộp được đo và gốc của vị trí offset.
- [MDN: scrollHeight](https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollHeight) và [scrollLeft](https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollLeft) — tra phạm vi cuộn, dung sai và lưu ý về chiều cuộn có dấu.
- [MDN: getBoundingClientRect](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect) — đối chiếu hộp trong viewport, cuộn và cách lấy snapshot hình học.
- [MDN: clientX](https://developer.mozilla.org/en-US/docs/Web/API/MouseEvent/clientX) và [offsetX](https://developer.mozilla.org/en-US/docs/Web/API/MouseEvent/offsetX) — tra sự khác nhau giữa gốc viewport và target của sự kiện.
