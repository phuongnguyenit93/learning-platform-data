# Visual Viewport, phóng to và bàn phím ảo trên thiết bị di động

> **Trọng tâm bài học:** Phân biệt khung dùng để bố cục với vùng trang người dùng đang nhìn, rồi chọn đúng kích thước và gốc tọa độ khi cập nhật giao diện. **Nguyên tắc cốt lõi:** Đo hình học hiện tại thay vì suy đoán bàn phím từ một chênh lệch chiều cao; giữ quyền phóng to của người dùng, lối cuộn tự nhiên và khả năng dọn dẹp bộ quan sát.

Một biểu mẫu trông vừa màn hình khi mở trang vẫn có thể bị bàn phím che nút gửi. Một thanh công cụ `position: fixed` có thể đứng đúng đáy bố cục nhưng nằm ngoài vùng người dùng đang nhìn sau khi phóng to. Cả hai hiện tượng đều dễ bị sửa nhầm bằng một phép trừ chiều cao hoặc một lệnh cấm zoom.

Bài này tiếp cận vấn đề theo thứ tự khác: xác định vùng đang đo, quan sát thay đổi, rồi mới quyết định có cần can thiệp bố cục không. Trong ứng dụng JavaScript trên trình duyệt, đây là bước nối giữa CSS responsive, hình học DOM, sự kiện và kiểm thử trên thiết bị thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kích thước phục vụ bố cục với phần trang hiện đang nhìn thấy.
- Đọc đúng hệ tọa độ của `VisualViewport` mà không trộn với pixel vật lý.
- Giải thích vì sao thay đổi chiều cao không đồng nghĩa với mở bàn phím.
- Xây dựng một công cụ quan sát có giới hạn tài nguyên và tháo listener được.
- Chọn giữa CSS thông thường, viewport units và API chuyên biệt dựa trên nhu cầu thực tế.

## 1. Hai cửa sổ nhìn vào cùng một tài liệu

### Layout viewport và visual viewport

Hãy hình dung một bản đồ được bày trên bàn. Kích thước bàn quyết định cách các tờ giấy được sắp xếp. Một khung kính nhỏ hơn đặt phía trên quyết định phần bản đồ mà bạn đang nhìn. Di chuyển khung kính không nhất thiết làm các tờ giấy sắp xếp lại.

- **Layout viewport** là khung tham chiếu cho nhiều quyết định bố cục của trang.
- **Visual viewport** là vùng nhìn hiện tại vào trang; nó có thể nhỏ hơn và lệch bên trong layout viewport.

Trong cửa sổ cấp cao nhất, pinch-zoom thường làm phần trang nhìn thấy nhỏ đi mà không chia lại dòng như khi thu hẹp cửa sổ desktop. API `window.visualViewport` cung cấp hình học vùng nhìn đó. Đây không phải API đọc toàn bộ màn hình thiết bị. [Tài liệu giới thiệu của nhóm Chrome](https://developer.chrome.com/blog/visual-viewport-api) giải thích mô hình hai viewport và các độ lệch tương ứng.

Ví dụ học tập sau dùng số liệu giả định, không phải kích thước chuẩn của một điện thoại:

```text
Bố cục rộng 390 CSS px
┌──────────────────────────────────────┐
│ Nội dung vẫn được xếp theo bố cục này │
│       ┌───────────────────┐          │
│       │ Phần đang nhìn    │          │
│       │ sau khi zoom      │          │
│       └───────────────────┘          │
│                                      │
└──────────────────────────────────────┘
```

Nếu vùng nhìn lúc đầu rộng `390` rồi còn `195` CSS px khi scale xấp xỉ `2`, không nên lập tức đặt toàn bộ ứng dụng rộng `195px`. Làm vậy có thể vừa phóng to vừa ép bố cục hẹp đi, khiến người dùng mất điểm đang đọc.

Một quyết định tốt hơn cho màn hình đọc bài là giữ luồng tài liệu tự nhiên. Chỉ thành phần thật sự phụ thuộc vùng nhìn, chẳng hạn một lớp đánh dấu phục vụ chẩn đoán, mới cần đọc visual viewport.

### Không lấy `screen.height` làm chiều cao làm việc

Ứng dụng không sở hữu toàn bộ màn hình: còn giao diện trình duyệt, cửa sổ chia đôi, thanh hệ thống và những vùng có thể bị che. Vì vậy:

```js
// Không phải phép đo đáng tin cho chiều cao nội dung đang nhìn thấy.
const guessedUsableHeight = screen.height;
```

Biến này sai ngay từ tên gọi: một thông số màn hình đã bị gán ý nghĩa “vùng nội dung dùng được”. Hãy đặt tên theo nguồn đo như `layoutHeight` hoặc `visualHeight`, thay vì một tên mơ hồ như `realHeight`.

## 2. Đọc kích thước và tọa độ có chủ đích

### Đơn vị trước, công thức sau

Phần lớn số đo hình học trong bài là **CSS pixel**. Một CSS pixel không bắt buộc tương ứng một pixel vật lý. Không nhân tọa độ CSS với `devicePixelRatio` rồi gán ngược vào `style.left`, `style.top`, `style.width` hoặc `style.height`.

`devicePixelRatio` hữu ích ở những bài toán khác, ví dụ độ phân giải vùng vẽ canvas. Nó không thay thế `visualViewport.scale`. Tương tự, `transform: scale(...)` trên một phần tử không biến giá trị đó thành mức phóng to của visual viewport.

Các thuộc tính dưới đây cần được đọc theo đúng gốc tọa độ. Bảng tóm tắt định nghĩa trong [CSSOM View, phần VisualViewport](https://drafts.csswg.org/cssom-view/#the-visualviewport-interface), hiện là bản thảo biên tập:

| Thuộc tính | Ý nghĩa ngắn gọn |
|---|---|
| `width`, `height` | Kích thước vùng nhìn, tính bằng CSS px |
| `offsetLeft`, `offsetTop` | Độ lệch vùng nhìn so với layout viewport |
| `pageLeft`, `pageTop` | Vị trí vùng nhìn so với gốc initial containing block của tài liệu |
| `scale` | Hệ số phóng của visual viewport |

`width` và `height` không bao gồm classic scrollbar được cố định vào viewport. Tài liệu không còn hoạt động đầy đủ có thể cho hình học bằng `0`; đừng chia cho `scale` hoặc dùng chiều cao bằng `0` để thu gọn giao diện.

### Vì sao có hai cặp tọa độ?

Giả sử tại một thời điểm quan sát:

```text
window.scrollY             = 600
visualViewport.offsetTop   = 120
visualViewport.pageTop     ≈ 720
```

Bạn đang ở sâu trong tài liệu và còn dịch khung nhìn thêm bên trong bố cục. Nếu vẽ một dấu ở tọa độ tài liệu, `720` có ý nghĩa khác hẳn `120`.

Trong mô hình đơn giản của cửa sổ cấp cao nhất, có thể dùng quan hệ sau để tự kiểm tra cách hiểu:

```text
pageTop ≈ scrollY + offsetTop
pageLeft ≈ scrollX + offsetLeft
```

Đây không phải lời hứa rằng nhiều lần đọc rời rạc trong lúc cuộn sẽ tạo một ảnh chụp nguyên tử. Khi cần vẽ, hãy đọc các thuộc tính trong cùng một lượt và dùng trực tiếp cặp tọa độ phù hợp, thay vì tự dựng lại bằng các giá trị thu ở những sự kiện khác nhau.

Hai lựa chọn thiết kế cần phân biệt:

- Lớp phủ `fixed` với containing block là viewport: bắt đầu từ độ lệch `offsetLeft/offsetTop`.
- Đối tượng đặt theo tọa độ tài liệu: bắt đầu từ `pageLeft/pageTop`, rồi xét containing block thực sự của nó.

Không sao chép hai cách đó qua lại. Một tổ tiên có `transform` có thể đổi containing block của phần tử `fixed`; một vùng cuộn lồng nhau lại có hệ tọa độ riêng. Trước khi sửa một phép cộng, hãy kiểm tra nơi phần tử được đặt và CSS của tổ tiên.

### `innerHeight` và `clientHeight` vẫn hữu ích

`window.innerHeight` và `document.documentElement.clientHeight` cho phép đối chiếu hình học phía bố cục; chúng không phải tên khác của `visualViewport.height`. Sự khác nhau giữa các số đo là dữ liệu cần quan sát, không phải lỗi phải làm cho bằng nhau.

Một bản ghi chẩn đoán nên giữ cả hai nhóm. Ví dụ:

```js
const layout = {
  innerHeight: window.innerHeight,
  clientHeight: document.documentElement.clientHeight,
};

const visualHeight = window.visualViewport?.height ?? null;
```

Ở đây `null` nghĩa là chưa có phép đo visual viewport. Thay bằng `innerHeight` rồi vẫn ghi nhãn `visualHeight` sẽ làm mất thông tin về khả năng API.

## 3. Zoom, thanh trình duyệt và bàn phím không phải một sự kiện

### Phóng to có nhiều đường vào

Người dùng có thể phóng bằng cử chỉ, bằng chức năng zoom của trình duyệt hoặc bằng thiết lập cỡ chữ. Một số môi trường còn tự phóng khi ô nhập được focus. Đừng xây logic dựa trên giả định “chỉ hai ngón tay mới làm `scale` thay đổi”.

Một kiểm thử có ích phải ghi cách thao tác: “pinch trong trang”, “zoom trang bằng menu”, “đổi cỡ chữ hệ thống” khác nhau về mục đích và kết quả cần quan sát. Chụp hai con số trước/sau nhưng bỏ qua thao tác gây ra chúng sẽ rất khó tái hiện lỗi.

Không giải quyết vấn đề bằng:

```html
<!-- Không dùng cách này để ép giao diện đứng yên. -->
<meta name="viewport"
      content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
```

Bài thực hành dùng `width=device-width, initial-scale=1` và không chặn phóng to. Khả năng tăng kích thước chữ đến 200% mà không mất nội dung hoặc chức năng là một yêu cầu tiếp cận quan trọng; xem [W3C WAI về Resize Text](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html).

### Khi bàn phím xuất hiện, có nhiều chính sách hình học

Có môi trường giảm vùng nhìn mà giữ bố cục; có môi trường giảm cả hai; cũng có chế độ bàn phím phủ lên nội dung. Vì vậy, phép trừ sau chỉ là **chênh lệch hai phép đo**, không phải chiều cao bàn phím:

```js
const difference = window.innerHeight - window.visualViewport.height;
// Không đổi tên difference thành keyboardHeight.
```

Pinch-zoom cũng có thể tạo chênh lệch lớn. Focus không chứng minh bàn phím đang hiện: người dùng có thể gắn bàn phím vật lý, đóng bàn phím nhưng giữ focus, hoặc dùng công nghệ hỗ trợ. Bàn phím nổi cũng không nhất thiết chiếm toàn bộ một dải ngang đáy màn hình.

Tài liệu [Chrome về thay đổi hành vi resize trên Android](https://developer.chrome.com/blog/viewport-resize-behavior) là ví dụ triển khai cụ thể: Chrome 108 đã thay đổi hành vi mặc định liên quan bàn phím, và bài viết tách riêng Android WebView. Đây là tài liệu lịch sử của một triển khai, không phải bảng tương thích hiện tại cho mọi trình duyệt.

Quy tắc của bài: **điều chỉnh theo hình học đã đo nếu cần, không tự tuyên bố đã nhận diện nguyên nhân**. Có thể hiển thị “vùng nhìn hiện cao 430 CSS px”; không nên hiển thị “bàn phím cao 350 px” chỉ từ phép trừ.

### Sự kiện chỉ báo rằng cần đọc lại

Lắng nghe `resize` và `scroll` trên đối tượng `visualViewport` để lấy lại số đo. Vẫn quan sát `window.resize` và `window.scroll` để thấy phía bố cục. Không giả định mỗi tương tác chỉ phát một sự kiện, hoặc hai loại sự kiện luôn đến theo cùng thứ tự.

Một thiết kế đơn giản:

```mermaid
flowchart TD
    E["resize, scroll hoặc thay đổi focus"] --> R["Gộp nhãn nguyên nhân vào Set"]
    R --> Q{"Đã có frame đang chờ?"}
    Q -->|Có| W["Giữ frame hiện tại, không xếp thêm"]
    Q -->|Chưa| F["Xếp một requestAnimationFrame"]
    F --> A{"Màn hình còn hoạt động?"}
    A -->|Không| D["Dọn listener và hủy công việc"]
    A -->|Có| C["Đọc hình học mới nhất một lượt"]
    C --> P["Ghi bảng và viền một lượt"]
```

Sơ đồ mô tả đường cập nhật tự động; nút chụp thủ công đọc số đo mới ngay lúc bấm. Nhánh đã có frame không tự lấy mẫu thêm: frame hiện tại sẽ dùng các nhãn nguyên nhân đã được gộp.

Đây là cách gộp cập nhật, không phải cam kết nhận đủ mọi trạng thái trung gian của bàn phím đang chuyển động. Với giao diện quan sát, trạng thái mới nhất thường quan trọng hơn lịch sử của từng sự kiện.

## 4. Chọn công cụ nhỏ nhất giải quyết được bài toán

### Bắt đầu từ luồng tài liệu bình thường

Nếu biểu mẫu chỉ cần nhập và gửi được, hãy thử bố cục một cột, nội dung có thể cuộn và nút gửi nằm sau ô nhập. Tránh khóa `overflow: hidden` toàn trang để rồi phải tự mô phỏng cuộn. Nếu phải có vùng cuộn riêng, kiểm tra việc đưa ô focus vào vùng nhìn và thao tác bằng bàn phím.

Một nền CSS có khả năng tăng chiều cao theo nội dung thường dễ bảo vệ hơn một khung cao cứng:

```css
.page {
  min-block-size: 100vh;  /* Dự phòng khi chưa hiểu dvh. */
  min-block-size: 100dvh;
}
```

`min-block-size` không ép nội dung dài phải nằm trong một màn hình. Dùng `block-size: 100dvh` kèm cắt tràn có thể làm nút gửi mất đường tiếp cận, dù số đo viewport hoàn toàn chính xác.

### `svh`, `lvh`, `dvh` không phải API bàn phím

Theo [CSS Values and Units, viewport-relative lengths](https://www.w3.org/TR/css-values-4/#viewport-relative-lengths), nhóm `sv*` tham chiếu viewport nhỏ, `lv*` tham chiếu viewport lớn, còn `dv*` theo viewport động; `vh` tương ứng nhóm lớn. Sự biến đổi của giao diện trình duyệt và sự che phủ của bàn phím không phải cùng một cơ chế.

Do đó, `100dvh` hữu ích nhưng không đảm bảo khối luôn bằng phần không bị bàn phím che. Bài [web.dev về các viewport units](https://web.dev/blog/viewport-units) cũng nêu giới hạn này và việc cập nhật đơn vị động có thể được điều tiết. Không dùng `dvh` làm tín hiệu “bàn phím đã mở”.

### `interactive-widget`: yêu cầu chính sách, không nhận diện bàn phím

[Bản thảo CSS Viewport](https://drafts.csswg.org/css-viewport/#interactive-widget-section) mô tả ba giá trị cho mục `interactive-widget` trong viewport meta:

| Giá trị | Chính sách được yêu cầu khi widget tương tác chiếm chỗ |
|---|---|
| `resizes-visual` | Thay đổi visual viewport, không yêu cầu thu nhỏ layout viewport |
| `resizes-content` | Thay đổi cả hai viewport |
| `overlays-content` | Nội dung bị phủ, không yêu cầu resize viewport |

Ví dụ một trang chủ động yêu cầu bố cục co theo widget:

```html
<meta name="viewport"
      content="width=device-width, initial-scale=1, interactive-widget=resizes-content">
```

Đây là một lựa chọn kiến trúc cho cả trang. Nó có thể khiến bố cục, vùng cuộn và thành phần cố định thay đổi cùng nhau. Không thêm vào sản phẩm chỉ vì một lỗi ở một ô nhập; cần kiểm tra toàn bộ luồng thao tác và các môi trường mục tiêu. Trình duyệt chưa hỗ trợ có thể bỏ qua yêu cầu, nên trang vẫn phải dùng được khi đó.

### VirtualKeyboard API là một nhánh tăng cường riêng

[VirtualKeyboard API của W3C](https://www.w3.org/TR/virtual-keyboard/) là tài liệu dự thảo cho API chuyên biệt: hình học `boundingRect`, sự kiện `geometrychange` và lựa chọn `overlaysContent`. Việc tự nhận trách nhiệm xử lý vùng bị che khác với chỉ quan sát visual viewport.

Một kiểm tra khả năng ban đầu có thể là:

```js
const canObserveVirtualKeyboard =
  window.isSecureContext && "virtualKeyboard" in navigator;
```

Nhánh này cần kiểm tra triển khai cụ thể, khả năng phương thức và bố cục dự phòng. Không coi nó là API bắt buộc tồn tại. Bài thực hành bên dưới **không** gọi `show()`, `hide()` và **không** đặt `overlaysContent = true`, vì mục tiêu là quan sát mà không đổi chính sách của trình duyệt.

Nếu sản phẩm thực sự cần nhánh này, xem [hướng dẫn triển khai của Chrome](https://developer.chrome.com/docs/web-platform/virtual-keyboard). Đừng biến hình chữ nhật được báo cáo thành giả định bàn phím luôn là một dải nguyên chiều rộng: bố cục cần được thiết kế cho phần giao thực sự bị che.

## 5. Ví dụ hoàn chỉnh: bàn quan sát viewport không đoán bàn phím

### Bối cảnh và dữ kiện đầu vào

Một nhóm phát triển cần tái hiện hiện tượng ô nhập bị che mà không cài detector bàn phím thiếu tin cậy. Đầu vào là một trang tĩnh có textarea, ba nút thao tác và checkbox vẽ viền; số đo đến từ cửa sổ hiện tại, không đến từ nội dung người dùng gõ. Bộ số liệu giả định để đối chiếu bằng tay là layout cao `780`, visual rộng `195`, cao `390`, scale `2`, offset `(50.5, 80.25)` và vị trí cuộn dọc `600` CSS px.

Đầu ra hoàn chỉnh là hai tệp dưới đây: bảng JSON cập nhật theo sự kiện, lịch sử tối đa sáu bản ghi và viền trang trí có thể tắt. Sau khi chạy, bật viền, cuộn hoặc phóng, chụp bảy lần rồi dừng; lịch sử phải giữ sáu lần gần nhất và giao diện không tiếp tục cập nhật sau khi dừng. Các con số trên chỉ dùng làm fixture kiểm tra phép tính, không ép lên kích thước trình duyệt thật.

### Hợp đồng của ví dụ

Ta xây một trang có ô nhập và bảng số đo. Nó có bốn việc:

1. Hiển thị riêng hình học layout và visual viewport.
2. Lưu tối đa sáu ảnh chụp số đo khi người dùng bấm nút.
3. Cho bật một viền **trang trí** quanh vùng nhìn để kiểm tra hệ tọa độ.
4. Dừng quan sát và tháo toàn bộ listener khi không cần nữa.

Viền không chứa nút bấm, không chặn pointer, không chống lại zoom và không được dùng làm thanh gửi tin nhắn. Bản ví dụ được thiết kế cho cửa sổ cấp cao nhất. Trong iframe, nó vẫn hiện số đo của cửa sổ hiện tại nhưng không vẽ viền và không suy ra viewport của trang cha.

Dữ liệu nhập không được đưa vào bản ghi, URL, storage hay mạng. Trong sản phẩm thực, hình học và trạng thái focus vẫn nên được cân nhắc trước khi đưa vào telemetry; ví dụ này chỉ giữ lịch sử tạm trong bộ nhớ.

### Tệp `index.html`

Tạo hai tệp bên cạnh nhau, mở trang bằng máy chủ phát tệp tĩnh sẵn có của bạn rồi mở URL trên thiết bị cần kiểm tra. Ví dụ không cần thư viện hoặc backend. Không nhập dữ liệu nhạy cảm vào trang thử.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn quan sát viewport</title>
  <style>
    :root { color-scheme: light dark; }
    * { box-sizing: border-box; }
    [hidden] { display: none !important; }
    body {
      margin: 0;
      font: 1rem/1.6 system-ui, sans-serif;
      /* Không thêm transform/filter/contain ở tổ tiên của viền fixed. */
    }
    main {
      max-inline-size: 52rem;
      margin-inline: auto;
      padding: 1rem;
      min-block-size: 100vh;
      min-block-size: 100dvh;
    }
    h1 { font-size: clamp(1.5rem, 4vw, 2.2rem); line-height: 1.25; }
    textarea {
      display: block;
      inline-size: 100%;
      min-block-size: 8rem;
      font: inherit;
      margin-block: .5rem 1rem;
    }
    button, input { font: inherit; }
    button { padding: .6rem .9rem; }
    .controls { display: flex; flex-wrap: wrap; gap: .75rem; }
    .option { display: block; margin-block: 1rem; }
    pre {
      block-size: 21rem;
      overflow: auto;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      padding: .75rem;
      border: 1px solid currentColor;
      font-size: .875rem;
    }
    .space {
      min-block-size: 55vh;
      border-inline-start: .3rem solid currentColor;
      padding-inline-start: 1rem;
      margin-block: 2rem;
    }
    #visual-outline {
      position: fixed;
      top: 0;
      left: 0;
      border: 2px dashed #b43d00;
      pointer-events: none;
      z-index: 1000;
    }
    :focus-visible { outline: 3px solid #087cc1; outline-offset: 3px; }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main id="viewport-lab">
    <h1>Bàn quan sát viewport</h1>
    <p>Thử cuộn, phóng to và focus ô nhập. Bảng không kết luận bàn phím đang mở.</p>

    <label for="sample-input">Ô nhập thử, không ghi nội dung vào lịch sử</label>
    <textarea id="sample-input" autocomplete="off"
              placeholder="Bạn có thể để trống ô này."></textarea>

    <div class="controls">
      <button id="capture" type="button">Chụp số đo</button>
      <button id="clear-history" type="button">Xóa lịch sử số đo</button>
      <button id="stop-observing" type="button">Dừng quan sát</button>
    </div>
    <label class="option">
      <input id="show-outline" type="checkbox">
      Vẽ viền chẩn đoán, chỉ trong cửa sổ cấp cao nhất
    </label>
    <p id="manual-status" role="status">Đang quan sát. Chưa lưu ảnh chụp.</p>

    <h2>Số đo mới nhất</h2>
    <p>Bảng này không phải vùng thông báo tự đọc khi mỗi sự kiện xảy ra.</p>
    <pre id="live-metrics" tabindex="0" aria-label="Số đo viewport mới nhất"></pre>

    <div class="space">
      <p>Khoảng nội dung để bạn thử cuộn trang.</p>
      <p>Phóng to rồi di chuyển vùng nhìn sang ngang. Quan sát độ lệch thay vì
         chỉ nhìn chiều cao. Viền có thể cập nhật chậm hơn chuyển động hiển thị.</p>
      <p>Đừng biến dữ liệu của một máy thành ngưỡng nhận diện cho mọi máy.</p>
    </div>

    <h2>Lịch sử, tối đa sáu ảnh chụp</h2>
    <pre id="snapshot-history" tabindex="0" aria-label="Lịch sử số đo">[]</pre>
    <p>Để khởi động lại sau khi dừng, tải lại trang. Trong ứng dụng một trang,
       bộ phận quản lý màn hình phải gọi hàm dọn dẹp trước khi bỏ màn hình cũ.</p>
  </main>
  <div id="visual-outline" hidden aria-hidden="true"></div>
</body>
</html>
```

`pre` có vùng cuộn và chiều cao giới hạn để một bản ghi dài không liên tục đẩy phần còn lại của trang xuống. Vẫn có thể dùng Tab để vào vùng số đo rồi cuộn nội dung. Không đặt `aria-live` lên các bảng cập nhật liên tục; chỉ thông báo hành động thủ công qua `role="status"`.

### Tệp `app.js`

Đây là mã đầy đủ. Nó giữ số thập phân cho tính toán và chỉ làm tròn lúc hiển thị. `readViewport()` không ghi DOM; `mountViewportLab()` chịu trách nhiệm listener, lịch sử và vòng đời.

```js
"use strict";

function readViewport(view, doc) {
  const root = doc.documentElement;
  const vv = view.visualViewport;
  const topLevel = view.self === view.top;
  const layout = {
    innerWidth: view.innerWidth,
    innerHeight: view.innerHeight,
    clientWidth: root.clientWidth,
    clientHeight: root.clientHeight,
    scrollX: view.scrollX,
    scrollY: view.scrollY,
  };

  let visual = null;
  let mode = "layout-fallback";
  if (vv) {
    const candidate = {
      width: vv.width,
      height: vv.height,
      scale: vv.scale,
      offsetLeft: vv.offsetLeft,
      offsetTop: vv.offsetTop,
      pageLeft: vv.pageLeft,
      pageTop: vv.pageTop,
    };
    const finite = Object.values(candidate).every(Number.isFinite);
    if (finite && candidate.width > 0 && candidate.height > 0 &&
        candidate.scale > 0) {
      visual = candidate;
      mode = topLevel ? "top-level-visual" : "nested-window";
    } else {
      mode = "visual-not-ready";
    }
  }

  return {
    units: "CSS px; scale và devicePixelRatio không có đơn vị px",
    mode,
    topLevel,
    layout,
    visual,
    devicePixelRatio: view.devicePixelRatio,
    visibility: doc.visibilityState,
  };
}

function mountViewportLab(view, doc) {
  const root = doc.getElementById("viewport-lab");
  if (!root || root.tagName !== "MAIN") {
    throw new Error("Thiếu main#viewport-lab.");
  }

  // Xác minh toàn bộ DOM trước khi đăng ký listener đầu tiên.
  function requireInside(id, tag) {
    const node = doc.getElementById(id);
    if (!node || node.tagName !== tag || !root.contains(node)) {
      throw new Error(`Thiếu hoặc sai phần tử ${tag}#${id}.`);
    }
    return node;
  }
  const input = requireInside("sample-input", "TEXTAREA");
  const capture = requireInside("capture", "BUTTON");
  const clear = requireInside("clear-history", "BUTTON");
  const stop = requireInside("stop-observing", "BUTTON");
  const checkbox = requireInside("show-outline", "INPUT");
  const status = requireInside("manual-status", "P");
  const live = requireInside("live-metrics", "PRE");
  const historyView = requireInside("snapshot-history", "PRE");
  const outline = doc.getElementById("visual-outline");
  if (!outline || outline.tagName !== "DIV" || outline.parentNode !== doc.body) {
    throw new Error("Viền phải là div#visual-outline trực tiếp dưới body.");
  }

  const vv = view.visualViewport;
  const removers = [];
  const pendingReasons = new Set();
  const history = [];
  let frameId = null;
  let active = true;

  function ownsCurrentRoot() {
    return root.isConnected && doc.getElementById("viewport-lab") === root;
  }

  function listen(target, type, handler, options) {
    target.addEventListener(type, handler, options);
    // Tất cả listener ở đây dùng capture=false.
    removers.push(() => target.removeEventListener(type, handler, false));
  }

  function printable(value) {
    return JSON.stringify(value, (_key, item) =>
      typeof item === "number" && Number.isFinite(item)
        ? Number(item.toFixed(3))
        : item, 2);
  }

  function collect() {
    // Không đọc input.value, selection hay nội dung người dùng nhập.
    return {
      ...readViewport(view, doc),
      sampleInputFocused: doc.activeElement === input,
    };
  }

  function paint(record, reasons) {
    const text = printable({ reasons, ...record });
    if (live.textContent !== text) live.textContent = text;

    const canDraw = checkbox.checked && record.topLevel &&
      record.mode === "top-level-visual" && record.visibility === "visible";
    outline.hidden = !canDraw;
    if (!canDraw) return;

    const v = record.visual;
    const inset = 2;
    // Fixed theo viewport: dùng offset, không cộng scrollY/pageTop.
    // Viền được zoom tự nhiên, không chia kích thước cho scale hoặc DPR.
    outline.style.left = `${v.offsetLeft + inset}px`;
    outline.style.top = `${v.offsetTop + inset}px`;
    outline.style.width = `${Math.max(0, v.width - 2 * inset)}px`;
    outline.style.height = `${Math.max(0, v.height - 2 * inset)}px`;
  }

  function dispose() {
    if (!active) return;
    active = false;
    if (frameId !== null) {
      view.cancelAnimationFrame(frameId);
      frameId = null;
    }
    for (const remove of removers) remove();
    removers.length = 0;
    pendingReasons.clear();
    outline.hidden = true;
    if (ownsCurrentRoot()) {
      capture.disabled = true;
      clear.disabled = true;
      stop.disabled = true;
      checkbox.disabled = true;
      status.textContent = "Đã dừng quan sát; tải lại trang để bắt đầu lại.";
    }
  }

  function ensureCurrent() {
    if (!active) return false;
    if (!ownsCurrentRoot()) {
      dispose();
      return false;
    }
    return true;
  }

  function schedule(reason) {
    if (!ensureCurrent()) return;
    pendingReasons.add(reason);
    if (frameId !== null) return;
    frameId = view.requestAnimationFrame(() => {
      frameId = null;
      if (!ensureCurrent()) return;
      const record = collect();        // Đọc trước.
      const reasons = [...pendingReasons];
      pendingReasons.clear();
      paint(record, reasons);          // Sau đó mới ghi DOM.
    });
  }

  function takeSnapshot() {
    if (!ensureCurrent()) return;
    // Chụp số đo mới, không sao chép một bảng có thể đã cũ.
    const record = collect();
    const snapshot = {
      capturedAt: new Date().toISOString(),
      ...record,
    };
    history.push(snapshot);
    if (history.length > 6) history.shift();
    paint(record, ["manual-snapshot"]);
    historyView.textContent = printable(history);
    status.textContent = `Đã lưu ${history.length} ảnh chụp, tối đa sáu.`;
  }

  function clearHistory() {
    if (!ensureCurrent()) return;
    history.length = 0;
    historyView.textContent = "[]";
    status.textContent = "Đã xóa lịch sử số đo; nội dung ô nhập không đổi.";
  }

  listen(view, "resize", () => schedule("window-resize"));
  listen(view, "scroll", () => schedule("window-scroll"), { passive: true });
  if (vv) {
    listen(vv, "resize", () => schedule("visual-resize"));
    listen(vv, "scroll", () => schedule("visual-scroll"), { passive: true });
  }
  listen(root, "focusin", () => schedule("focus-change"));
  listen(root, "focusout", () => schedule("focus-change"));
  listen(doc, "visibilitychange", () => schedule("visibility-change"));
  listen(checkbox, "change", () => schedule("outline-change"));
  listen(capture, "click", takeSnapshot);
  listen(clear, "click", clearHistory);
  listen(stop, "click", dispose);
  schedule("mount");

  return { dispose };
}

mountViewportLab(window, document);
```

### Cách đọc kết quả

Các nhãn `mode` là hợp đồng của ví dụ, không phải tên trạng thái chuẩn của trình duyệt:

| `mode` | Cách hiểu |
|---|---|
| `top-level-visual` | Có số đo hợp lệ của visual viewport ở cửa sổ cấp cao nhất |
| `nested-window` | Đang ở cửa sổ lồng; không diễn giải thành vùng nhìn toàn thiết bị |
| `layout-fallback` | Không có đối tượng API; chỉ báo cáo phía layout |
| `visual-not-ready` | Có API nhưng hình học đang không dùng được |

`visual: null` không có nghĩa “bàn phím đã đóng”. Nó chỉ mô tả việc không có bộ số đo visual hợp lệ trong lượt đọc đó. `sampleInputFocused: true` cũng không có nghĩa “bàn phím đã mở”.

Ví dụ một bản ghi giả định sau khi zoom:

```json
{
  "mode": "top-level-visual",
  "layout": { "innerWidth": 390, "innerHeight": 780 },
  "visual": {
    "width": 195,
    "height": 390,
    "scale": 2,
    "offsetLeft": 50.5,
    "offsetTop": 80.25,
    "pageLeft": 50.5,
    "pageTop": 680.25
  }
}
```

Bản rút gọn trên bỏ một số field để dễ đọc, không phải đầu ra đầy đủ bắt buộc của mọi máy. Viền dùng `left = 52.5px`, `top = 82.25px`, rộng `191px` và cao `386px`. Phần inset chỉ đưa nét viền vào phía trong, không bù zoom. Đưa `pageTop = 680.25` vào `top` của viền này sẽ trộn hai gốc tọa độ.

### Phân tích thiết kế và trường hợp biên

1. **Tách phép đo khỏi ý nghĩa nguyên nhân:** `readViewport()` trả cả layout và visual, còn nhãn mode chỉ mô tả khả năng đo. Nhờ vậy một lần pinch không bị diễn giải thành sự kiện bàn phím.
2. **Chọn một hệ tọa độ cho viền:** viền là con trực tiếp của `body`, có `position: fixed`, nên dùng offset của visual viewport trong các điều kiện CSS đã nêu. Nội dung và nút không bị chuyển thành lớp phủ, không chống lại mức zoom người dùng chọn.
3. **Đọc trước rồi ghi:** các sự kiện tự động được gộp vào một frame, trong khi chụp thủ công thu số đo mới. Thiết kế giữ công cụ quan sát nhẹ mà không giả vờ ghi được mọi trạng thái trung gian.
4. **Giới hạn dữ liệu và thời gian sống:** lịch sử sáu mục, chỉ lưu trong bộ nhớ; `dispose()` tháo listener và hủy frame. Không có lý do thu nội dung textarea hoặc lưu vĩnh viễn dữ liệu chẩn đoán.

| Trường hợp biên | Đầu ra và cách xử lý |
|---|---|
| API không tồn tại | `layout-fallback`, `visual: null`; bảng layout và chụp số đo vẫn dùng được, không vẽ viền |
| Có API nhưng `height = 0`, `scale = 0` hoặc số không hữu hạn | `visual-not-ready`, `visual: null`; không chia cho scale, không thu nhỏ trang |
| Chạy trong iframe | `nested-window` khi số đo hợp lệ; chỉ báo cáo cửa sổ hiện tại và không vẽ viền |
| Dừng khi frame còn chờ | Hủy frame, tháo listener, ẩn viền; gọi dừng lần hai không tạo tác dụng mới |

## 6. Vì sao vòng đời và chi phí cập nhật quan trọng?

### Đọc trước, ghi sau

Đọc kích thước sau khi vừa sửa nhiều thuộc tính bố cục có thể làm trình duyệt phải giải quyết công việc đồng bộ không cần thiết. Ví dụ tách `collect()` khỏi `paint()` để các phép đọc hình học nằm cùng một lượt; các handler không thay chiều cao `body` rồi đọc ngược lại để “ổn định”.

Một vòng phản hồi cần tránh:

```text
resize → đặt chiều cao trang → bố cục thay đổi → resize → đặt chiều cao trang ...
```

Bảng quan sát không cần điều khiển chiều cao trang. Nó chỉ báo cáo số đo và vẽ một phần tử nằm ngoài luồng bố cục. Nếu một dự án thật phải cập nhật CSS custom property theo vùng nhìn, hãy giới hạn nơi dùng biến, bỏ qua giá trị không đổi và kiểm tra có vòng phản hồi hay không.

### Gộp sự kiện không đồng nghĩa chạy một vòng vô hạn

Ví dụ chỉ có tối đa một animation frame đang chờ. Không có `setInterval` và không tự gọi lại `requestAnimationFrame` sau mỗi lần vẽ. Khi không có sự kiện, không có công việc lấy mẫu định kỳ.

`pendingReasons` là một `Set` của các nhãn cố định, nên nhiều sự kiện giống nhau không làm danh sách dài vô hạn. Lịch sử cũng bị chặn ở sáu mục. Nếu bỏ giới hạn rồi chụp mọi sự kiện cuộn, một công cụ chẩn đoán có thể trở thành chính nguyên nhân gây chậm.

### Dừng và tháo màn hình

`dispose()` có tính lặp an toàn: gọi hai lần không đăng ký lại listener hay gây cập nhật mới. Nó hủy frame đang chờ, tháo listener và ẩn viền.

Trong trang tĩnh, nút “Dừng quan sát” sử dụng cơ chế này. Trong ứng dụng một trang, mã quản lý màn hình phải giữ đối tượng trả về và gọi `dispose()` **trước** khi tháo DOM. Không chạy thêm lệnh mount thứ hai bên cạnh lệnh cuối tệp; hãy thay chỗ gọi khởi động bằng cách quản lý vòng đời của ứng dụng.

Ví dụ còn kiểm tra node gốc đang kết nối và vẫn là node có ID tương ứng. Điều đó giảm nguy cơ callback cũ ghi vào một màn hình đã bị thay. Tuy nhiên, kiểm tra này chỉ chạy khi có công việc; nó không thay cho dọn dẹp chủ động. Việc tháo màn hình giữa lúc không có sự kiện sẽ không tự phát sinh phép kiểm tra.

Không cần tự gắn `pagehide` để dừng vĩnh viễn trong ví dụ. Nếu một ứng dụng xử lý sự kiện vòng đời trang, cần xét cả quay lại từ bộ nhớ back/forward, nếu không trang có thể được khôi phục nhưng observer đã bị tắt mà không được khởi động lại.

### Tính riêng tư và khả năng tiếp cận

Không cần biết người dùng gõ gì để khảo sát viewport. Bản ghi chỉ có hình học và việc ô thử đang focus. Không log giá trị ô nhập, không đọc clipboard, không ghi storage và không gửi mạng.

Cũng không nên gọi `focus()` hoặc `scrollIntoView()` liên tục trong mỗi handler resize. Một hành động có vẻ giúp giữ ô nhập trong tầm nhìn có thể kéo trang khỏi vị trí người dùng đang đọc. Nếu cần cuộn vì một hành động cụ thể, chẳng hạn mở bước mới của biểu mẫu, hãy gắn hành vi với hành động đó và kiểm tra bằng bàn phím lẫn trình đọc màn hình.

Viền được phóng cùng trang vì nó chỉ là dấu chẩn đoán. Đừng áp dụng phép chia theo `scale` cho toàn bộ nút hoặc chữ nhằm giữ chúng nhỏ như trước: người dùng vừa yêu cầu phóng to để nhìn rõ hơn.

## 7. Kiểm thử theo hành vi, không theo một con số chuẩn

### Quy trình tái hiện có thể lặp lại

Trên mỗi môi trường mục tiêu, ghi rõ trình duyệt và phiên bản, hệ điều hành, thiết bị, cách mở trang thường hay WebView, hướng màn hình và kiểu bàn phím. Không đưa thông tin nhận diện cá nhân vào báo cáo lỗi.

Thực hiện từng ca riêng. Sau mỗi ca, đưa trang về trạng thái nền dễ nhận biết để không trộn ảnh hưởng của zoom cũ với thao tác mới.

| Ca | Thao tác | Điều cần quan sát, không phải giá trị cứng |
|---|---|---|
| Nền | Mở trang, chưa focus, chưa pinch | Bảng có dữ liệu hoặc fallback rõ ràng, không có lỗi script |
| Cuộn | Cuộn tài liệu bình thường | So sánh `scrollY`, `pageTop`, `offsetTop`; không buộc chúng bằng nhau |
| Phóng | Pinch rồi dịch vùng nhìn | Layout và visual có thể khác; viền không trộn page và offset |
| Focus | Chạm ô nhập rồi đóng bàn phím | Giá trị có thể đổi; bảng không suy ra trạng thái bàn phím |
| Kết hợp | Focus trong lúc đã zoom | Không gán mọi chênh lệch cho bàn phím |
| Xoay | Đổi hướng thiết bị | Số đo cập nhật, không để chiều cao cũ khóa nội dung |
| Thanh trình duyệt | Cuộn để hiện/ẩn thanh địa chỉ nếu môi trường có | Ghi hiện tượng thực tế, không quy thành bàn phím |
| Bàn phím vật lý | Focus bằng bàn phím ngoài nếu có | Focus không bị hiểu thành bàn phím ảo đang hiện |
| Dừng | Bật viền, bấm dừng rồi cuộn/zoom | Viền ẩn, bảng không tiếp tục thay đổi |
| Truy cập | Zoom trang/chữ và chỉ dùng bàn phím | Nội dung, ô nhập, các nút và bảng vẫn tiếp cận được |

Không viết assertion dạng `visualHeight === 430` cho mọi điện thoại. Một assertion phù hợp hơn với hợp đồng công cụ là: “Không có API thì `visual` là `null` và không vẽ viền”. Phần giả lập có thể kiểm tra logic này; hành vi bàn phím thật vẫn cần kiểm tra thiết bị.

Device emulation trên desktop hữu ích cho kích thước và responsive CSS, nhưng không chứng minh chính sách bàn phím, chuyển động thanh trình duyệt hoặc thao tác zoom trên điện thoại sẽ giống thật.

### Phân lớp kiểm tra

- **Hàm thuần đọc số đo:** cung cấp đối tượng giả có các thuộc tính số, xác minh giữ được phần thập phân và phân biệt thiếu API với số đo chưa hợp lệ.
- **Tích hợp DOM:** phát nhiều sự kiện trước một frame, kiểm tra chỉ xếp một lần lấy mẫu; bấm chụp nhiều lần vẫn chỉ có sáu mục.
- **Vòng đời:** dừng khi frame còn chờ, phát thêm sự kiện và xác minh không có lần ghi mới.
- **Trình duyệt thật:** kiểm tra CSS containing block, zoom, bàn phím, focus và khả năng đọc. Đối tượng giả không mô phỏng bộ máy bố cục.

Không cần kiểm tra thứ tự sự kiện chính xác để chứng minh công cụ hoạt động. Tính đúng của ví dụ dựa trên việc đọc trạng thái hiện tại sau khi được báo thay đổi, không dựa trên một chuỗi sự kiện được đoán trước.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Viền trượt xa sau khi cuộn vì gán `pageTop` vào `top` của viền fixed | Trộn gốc tài liệu với gốc viewport, làm độ lệch tăng theo vị trí cuộn | Với containing block đúng như ví dụ, dùng `offsetTop + inset`; nếu đối tượng theo tài liệu thì chọn `pageTop` và xét containing block của nó |
| Viền lệch trong một component dù công thức giống ví dụ | Tổ tiên có `transform`, `filter` hoặc thuộc tính khác tạo containing block mới; tọa độ không còn theo viewport mong đợi | Kiểm tra computed styles của tổ tiên; đặt lớp chẩn đoán ngoài tổ tiên đó hoặc chuyển tọa độ theo containing block thật, không nhân/chia DPR tùy cảm giác |
| Nhãn “keyboard open” bật khi pinch | Chênh lệch chiều cao có nhiều nguyên nhân; đổi ngưỡng 150 thành 200 px vẫn cho dương tính giả | Bỏ kết luận nguyên nhân, hiển thị hình học đã đo; nếu cần tính năng bàn phím chuyên biệt thì feature-detect API phù hợp và giữ fallback |
| Nút gửi bị che dù đã đặt `100dvh` | Đơn vị động không phải cam kết tránh mọi bàn phím; chiều cao cứng kèm cắt tràn có thể khóa đường cuộn | Đưa nút vào luồng sau ô nhập, ưu tiên `min-block-size`, giữ nội dung cuộn được và kiểm tra chính sách resize trên thiết bị mục tiêu; không cấm zoom |
| Viền sai kích thước sau khi nhân số đo với `devicePixelRatio` | CSS pixel bị nhầm thành pixel vật lý rồi gán ngược vào CSS | Giữ số đo CSS px cho `style.width/height/left/top`; chỉ làm tròn để hiển thị, không bù DPR cho tọa độ CSS |
| Bảng nhấp nháy hoặc trang giật khi cuộn | Đo/ghi xen kẽ và log không giới hạn làm công cụ tự tạo tải hoặc vòng phản hồi | Tách collect/paint, chỉ một frame chờ, bỏ ghi không đổi và chặn lịch sử sáu mục; không thêm timer chạy nhanh hơn |
| Quay lại màn hình cũ thì số đo đứng yên hoặc mỗi sự kiện chạy nhiều lần | Observer đã dừng nhưng chưa remount, hoặc mount trùng mà không dọn instance cũ | Quản lý đúng một instance; gọi `dispose()` trước khi tháo DOM, mount lại theo vòng đời màn hình; kiểm tra riêng trường hợp khôi phục back/forward |
| Trong iframe số đo không giống trang ngoài | Đang đo cửa sổ lồng, không phải vùng nhìn của trang cấp cao nhất; đọc DOM cha trái nguồn còn bị chặn | Giữ nhãn cửa sổ hiện tại và tắt viền; nếu có yêu cầu trao đổi thì thiết kế giao thức rõ ràng với kiểm tra origin, không cố vượt kiểm soát cùng nguồn |

Nếu cần một giao diện luôn theo vùng nhìn, chẳng hạn một công cụ hỗ trợ kiểm tra, hãy tách yêu cầu đó khỏi giao diện nội dung. Xác định nó có cần tương tác không, có thể che ô nhập không và có tôn trọng mức phóng của người dùng không. Một viền trang trí chạy được chưa chứng minh một thanh công cụ tương tác sẽ dùng được.

## Bài thực hành

Các bài dùng số liệu giả định hoặc đối tượng giả, không yêu cầu sửa thuộc tính native của trình duyệt và không yêu cầu ghi nội dung ô nhập. Làm riêng từng bài rồi mới mở phần đáp án.

### Bài 1. Chọn gốc tọa độ và giữ phần thập phân

**Đầu vào:** cửa sổ cấp cao nhất có `scrollY = 480`, `offsetTop = 36.5`, `pageTop = 516.5`, `offsetLeft = 18.25`, visual rộng `210.5`, cao `420.25` CSS px. Viền fixed như ví dụ có inset `2` CSS px.

**Đầu ra:** tính bốn giá trị CSS `left/top/width/height`. Ghi rõ độ lệch dọc nếu cố ý dùng `pageTop` thay `offsetTop`, giải thích vì sao sửa DPR không chữa được lỗi đó. Có thể tái hiện trên một bản thử riêng, nhưng phải khôi phục công thức gốc trước khi nghiệm thu.

### Bài 2. Bác bỏ một detector bàn phím

**Đầu vào:** detector đề xuất `innerHeight - visualViewport.height > 150`; fixture X có `innerHeight = 800`, visual cao `400`, scale `2`, chưa focus và không mở bàn phím. Fixture Y có ô thử đang focus, bàn phím vật lý được gắn, visual cao bằng `innerHeight = 800`.

**Đầu ra:** lập bảng chênh lệch và kết luận của detector cho X/Y; nêu điều nào có thể quan sát, điều nào không thể suy ra từ số đo. Viết hai nhãn hiển thị trung thực thay cho “keyboard open/closed”. Không đưa detector này vào sản phẩm.

### Bài 3. Thiết kế fallback và kiểm tra biên

**Đầu vào:** chạy `readViewport(view, doc)` với bốn đối tượng giả độc lập: A thiếu `visualViewport`; B có các số đo hữu hạn nhưng `height = 0`; C có hình học hợp lệ, scale `1.25`, `self !== top`; D có hình học hợp lệ và `self === top`. Checkbox bật, tài liệu visible.

**Đầu ra:** bảng bốn dòng gồm mode, giá trị visual là null hay object, và có vẽ viền không. Nêu thêm ít nhất hai assertion để phân biệt A với B mà vẫn bảo toàn chức năng chụp layout. Không đổi `visual: null` thành số đo layout giả danh visual.

### Bài 4. Kiểm chứng gộp việc và dọn dẹp

**Đầu vào:** bộ giả lập có hàng đợi frame do bạn điều khiển; mount tạo frame đầu tiên. Phát thêm `resize`, `scroll`, `resize` trước khi chạy frame. Sau khi chạy, bấm chụp bảy lần với bảy mốc phân biệt. Tiếp đó phát resize, gọi `dispose()` trước khi chạy frame mới, phát scroll và gọi dispose lần hai.

**Đầu ra:** mô tả hoặc viết một ca kiểm thử có các assertion về số frame đang chờ, số bản ghi và thứ tự lịch sử, hủy frame, số listener còn lại và số lần ghi sau khi dừng. Với triển khai tích hợp DOM thật, kiểm tra thêm nút bị vô hiệu và viền ẩn. Đừng coi “text không đổi vì số đo giống nhau” là bằng chứng đã tháo listener.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `left = 20.25px`, `top = 38.5px`, `width = 206.5px`, `height = 416.25px`. Nếu thay bằng pageTop thì top thành `518.5px`, lệch thêm `480px`, đúng phần vị trí cuộn đã bị đưa nhầm vào hệ fixed. DPR không đổi gốc tọa độ; nhân/chia nó chỉ tạo thêm lỗi đơn vị. Các phép tính giữ phần thập phân, chỉ bảng hiển thị mới cần làm tròn.

**Bài 2.** X có chênh lệch `400`, detector báo mở dù fixture nói không có bàn phím: một phản ví dụ đã đủ bác bỏ detector tổng quát. Y có chênh lệch `0`, detector báo đóng; focus vẫn không chứng minh có bàn phím ảo. Chỉ khẳng định được số đo và trạng thái focus đã quan sát, không suy ra bàn phím có mở hoặc chiều cao của nó. Hai nhãn phù hợp là “Vùng nhìn hiện cao 400 CSS px” và “Ô thử đang focus”; đổi ngưỡng 150 không giải quyết việc nhiều nguyên nhân sinh cùng dấu hiệu.

**Bài 3.**

| Ca | Mode | Visual | Vẽ viền? |
|---|---|---|---|
| A | `layout-fallback` | `null` | Không |
| B | `visual-not-ready` | `null` | Không |
| C | `nested-window` | Object giữ scale `1.25` | Không |
| D | `top-level-visual` | Object | Có |

Hai assertion cần có là `A.mode !== B.mode` và `A.visual === null && B.visual === null`: cùng thiếu hình học dùng được nhưng nguyên nhân khác nhau. Thêm assertion `A.layout.innerHeight` và `B.layout.innerHeight` vẫn bằng fixture, rồi kiểm tra thao tác chụp vẫn thêm bản ghi layout. Với C, số đo cửa sổ lồng không được diễn giải thành viewport trang cha; điều kiện topLevel ngăn vẽ viền.

**Bài 4.** Sau mount và ba sự kiện, chỉ có **một** frame chờ, vì schedule gộp lý do vào Set. Chạy frame đó chỉ tạo một lượt cập nhật tự động; bảy lần chụp thủ công là bảy lượt thu mới, lịch sử giữ lần `2…7` theo thứ tự thời gian, dài sáu. Resize tiếp theo xếp một frame; dispose phải hủy nó, xóa pendingReasons và tháo mọi listener của instance. Sau scroll và dispose lần hai, không có frame mới, không còn listener của instance và không có lần ghi giao diện nào ngoài những lần do dispose đầu tiên thực hiện. Ghi baseline số lần callback/ghi ngay sau dispose thứ nhất rồi so sánh sau các thao tác tiếp theo. Nút bị vô hiệu, viền ẩn; gọi dọn lần hai không đăng ký hay ghi thêm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao pinch-zoom có thể làm visual viewport nhỏ lại mà đoạn văn không chia dòng như khi thu hẹp cửa sổ desktop?
2. Khi nào chọn `offsetTop`, khi nào chọn `pageTop`? Vì sao phải kiểm tra containing block trước khi dùng công thức?
3. `devicePixelRatio`, `visualViewport.scale` và `transform: scale()` có thể dùng thay nhau không? Nêu lý do.
4. Tại sao `100dvh` không phải lời hứa rằng nút gửi sẽ luôn nằm ngoài vùng bàn phím che? `interactive-widget` thay đổi loại quyết định nào?
5. Nếu chuyển nội dung cập nhật liên tục vào một vùng `aria-live`, người dùng trình đọc màn hình có thể gặp vấn đề gì? Ví dụ chọn cách thông báo nào khác?
6. Vì sao phải giữ dispose trong vòng đời màn hình, dù mã đã kiểm tra `root.isConnected`? Kiểm tra bằng đối tượng giả có thay cho kiểm tra trên điện thoại thật không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Pinch thay đổi khung nhìn và mức phóng vào bố cục đã có, không nhất thiết thu nhỏ layout viewport. Vì vậy phần đang nhìn có thể hẹp đi mà ngắt dòng vẫn theo bố cục trước đó; không nên ép chiều rộng toàn trang theo visual width để “bù”.
2. Offset bắt đầu từ layout viewport, page bắt đầu từ gốc tài liệu. Viền fixed theo viewport của ví dụ dùng offset; vật thể theo tài liệu cân nhắc page. Tổ tiên tạo containing block mới hoặc vùng cuộn lồng có thể khiến công thức không còn áp dụng, nên phải xác định gốc trước khi cộng tọa độ.
3. Không. DPR liên hệ pixel thiết bị với CSS pixel; visual scale mô tả mức phóng vùng nhìn; transform chỉ biến đổi phần tử theo CSS. Dùng chúng thay nhau khiến kích thước hoặc vị trí CSS sai và có thể chống lại lựa chọn phóng của người dùng.
4. Đơn vị viewport động xử lý mô hình kích thước viewport theo chính sách trình duyệt, không tự nhận diện hoặc trừ mọi bàn phím phủ nội dung. Interactive-widget yêu cầu chính sách resize/overlay của trang nơi được hỗ trợ, không cung cấp sự kiện “bàn phím mở” hay bảo đảm hỗ trợ ở mọi môi trường. Vẫn cần luồng cuộn và kiểm tra thiết bị.
5. Mỗi resize/scroll có thể gây thông báo lặp và ngắt việc đang nghe. Ví dụ không gắn aria-live vào bảng số đo; giữ bảng có thể focus để đọc khi cần và dùng role=status cho kết quả hành động thủ công như chụp hoặc xóa lịch sử.
6. Kiểm tra node chỉ chạy khi có công việc; nếu tháo màn hình lúc không có sự kiện, listener cũ vẫn tồn tại. Dispose chủ động giải phóng đúng thời điểm và ngăn instance cũ sống tiếp. Đối tượng giả kiểm chứng logic, giới hạn lịch sử và cleanup, nhưng không mô phỏng CSS containing block, chính sách bàn phím, zoom hoặc công nghệ hỗ trợ của thiết bị thật.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt layout, visual và screen trong tên trường lẫn nhãn hiển thị; không gọi chênh lệch chiều cao là chiều cao bàn phím.
- [ ] Giữ tất cả tọa độ gán cho CSS ở CSS px, bảo toàn phần thập phân khi tính toán, không nhân/chia DPR tùy ý.
- [ ] Xác minh containing block của viền fixed; thử cuộn rồi pinch để phát hiện việc trộn offset và page.
- [ ] Thiếu API và số đo bằng 0 đều có fallback rõ ràng; viền chỉ vẽ ở cửa sổ cấp cao nhất với hình học hợp lệ.
- [ ] Giữ tối đa một frame tự động đang chờ; nhiều sự kiện không tạo vòng lấy mẫu liên tục hoặc vòng resize phản hồi.
- [ ] Chụp bảy lần chỉ giữ sáu bản mới nhất; xóa lịch sử không thay nội dung ô nhập.
- [ ] Dừng khi frame còn chờ phải hủy frame, tháo listener, ẩn viền và không ghi thêm khi có sự kiện về sau.
- [ ] Không đọc giá trị textarea, selection, clipboard; không đưa dữ liệu nhập vào console, URL, storage hoặc mạng.
- [ ] Không chặn zoom, không thu nhỏ chữ/nút để bù zoom; kiểm tra tăng cỡ chữ tới 200% và điều khiển bằng bàn phím.
- [ ] Bảng số đo không là live region liên tục; các nút có nhãn, vùng số đo focus được và focus hiển thị rõ.
- [ ] Kiểm tra riêng focus với bàn phím ảo, bàn phím vật lý nếu có, xoay màn hình và thanh trình duyệt; ghi môi trường thay vì áp một con số chuẩn.
- [ ] SPA giữ đúng một instance và dọn trước khi tháo DOM; kế hoạch kiểm tra có ca remount/khôi phục back-forward phù hợp.

## 8. Kết luận

Ba câu hỏi giúp tránh phần lớn cách sửa sai:

1. Tôi đang đo bố cục, vùng nhìn hay màn hình?
2. Tọa độ này bắt đầu từ viewport hay từ tài liệu?
3. Tôi có thật sự cần biết nguyên nhân thay đổi, hay chỉ cần dùng hình học hiện tại?

Ưu tiên luồng tài liệu và CSS có khả năng co giãn. Chỉ dùng VisualViewport cho phần việc cần vùng nhìn, giữ fallback rõ ràng và quản lý vòng đời observer. Không đánh đổi khả năng zoom chỉ để một ảnh chụp màn hình trông ổn định.

## Tài liệu tham khảo

Các nguồn trong bài là tiêu chuẩn/bản thảo tiêu chuẩn và tài liệu chính chủ của nhóm trình duyệt. Bản thảo mô tả mô hình API, không tự chứng minh mọi triển khai đã hỗ trợ đầy đủ. Khi ra quyết định tương thích, kiểm tra môi trường mục tiêu thay vì suy từ một ví dụ lịch sử.

- [CSSOM View — VisualViewport](https://drafts.csswg.org/cssom-view/#the-visualviewport-interface): định nghĩa hình học và sự kiện; bản thảo biên tập.
- [Chrome — Introducing visualViewport](https://developer.chrome.com/blog/visual-viewport-api): cách hiểu hai viewport và tọa độ trong triển khai trình duyệt.
- [CSS Viewport — interactive-widget](https://drafts.csswg.org/css-viewport/#interactive-widget-section): các yêu cầu chính sách resize; bản thảo biên tập.
- [Chrome — Viewport resize behavior](https://developer.chrome.com/blog/viewport-resize-behavior): bối cảnh thay đổi trên Chrome Android và phân biệt WebView.
- [CSS Values and Units Level 4](https://www.w3.org/TR/css-values-4/#viewport-relative-lengths) và [web.dev — Viewport units](https://web.dev/blog/viewport-units): mô hình đơn vị viewport và giới hạn thực tế.
- [W3C — VirtualKeyboard API](https://www.w3.org/TR/virtual-keyboard/) và [Chrome — VirtualKeyboard](https://developer.chrome.com/docs/web-platform/virtual-keyboard): nhánh chuyên biệt cần tăng cường có điều kiện.
- [W3C WAI — Resize Text](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html): giữ nội dung và chức năng khi người dùng tăng kích thước chữ.
