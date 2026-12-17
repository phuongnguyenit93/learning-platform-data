# Tương tác cảm ứng, touch-action và cuộn tự nhiên

> **Trọng tâm bài học:** Thiết kế vùng đọc cảm ứng bằng cuộn native, rồi chọn đúng phạm vi của touch-action, hành vi ở biên và phần nâng cấp bằng JavaScript. **Nguyên tắc cốt lõi:** Trình duyệt sở hữu pan/zoom; ứng dụng đọc vị trí thực, cung cấp đường điều khiển bổ sung và chỉ thu hồi những tài nguyên do chính mình tạo.

## Mục tiêu học tập

- Phân biệt quyền pan/zoom, điều kiện nội dung tràn, scroll chaining và scroll snap.
- Kiểm chứng ảnh hưởng của touch-action trên đường tổ tiên và bằng một cử chỉ mới.
- Thiết kế dải đọc còn dùng được khi tắt JavaScript, tăng chữ hoặc không thao tác kéo.
- Tính trạng thái biên và phần trăm từ số đo LTR hiện tại, kể cả nhánh không tràn.
- Thu hồi listener, observer và frame mà không làm mất nội dung hoặc cuộn native.
- Chọn bằng chứng kiểm thử phù hợp, tách logic mock khỏi pan/zoom trên thiết bị thật.

## 1. Quyết định ai sở hữu chuyển động trước khi viết handler

Một dải bài học nằm ngang có thể được xây dựng theo hai cách rất khác nhau. Cách thứ nhất tạo vùng có nội dung tràn và để trình duyệt cuộn. Cách thứ hai giữ tọa độ ngón tay, tính quãng kéo rồi dịch các thẻ bằng JavaScript. Hai cách có thể trông giống nhau trong một ảnh chụp, nhưng không có cùng hợp đồng tương tác.

Trong cách thứ nhất, ứng dụng sở hữu nội dung và những lệnh bổ sung như nút “Cuộn phải”. Trình duyệt sở hữu thao tác cuộn: nhận đầu vào, lựa chọn hướng, dịch vùng nhìn và xử lý chuyển động tiếp diễn theo khả năng của nền tảng. Trong cách thứ hai, ứng dụng phải định nghĩa thêm lúc bắt đầu, cập nhật, hoàn thành, hủy, mất quyền điều khiển và phương án không cần kéo. Chỉ nên nhận thêm trách nhiệm đó khi sản phẩm thật sự có một thao tác không thể biểu diễn bằng cuộn nội dung thông thường.

Bài này chọn một **dải đọc nội dung dùng cuộn native**, rồi phân tích nơi `touch-action` tham gia quyết định hành vi. Ví dụ chỉ dùng dữ liệu bài học tĩnh trong trang, không lưu dấu vết cử chỉ, không ghi tọa độ đầu vào và không gửi dữ liệu ra ngoài.

Ba câu hỏi cần trả lời riêng:

| Câu hỏi | Công cụ phù hợp để bắt đầu |
| --- | --- |
| Nội dung có dài hoặc rộng hơn vùng nhìn không? | Layout, `overflow` và kích thước thực |
| Trình duyệt được nhận những thao tác pan/zoom nào từ vùng này? | `touch-action` |
| Đến biên vùng cuộn thì có tiếp tục chuyển động sang tổ tiên không? | `overscroll-behavior` |

Một khai báo không giải quyết cả ba câu hỏi. Đặt `touch-action: pan-x` không tạo ra nội dung tràn ngang. Đặt `overflow-x: auto` cũng không vô hiệu hóa một hạn chế cảm ứng đã được khai báo ở vùng tổ tiên liên quan.

Kiến thức nền cần có là listener DOM, CSS box/layout và sự khác nhau giữa trạng thái giao diện với trạng thái nghiệp vụ. Việc người dùng đã đưa một thẻ vào vùng nhìn không tự xác nhận họ đã đọc hay hoàn thành bài đó.

## 2. Đọc touch-action như quyền dành cho trình duyệt

Tên thuộc tính dễ dẫn tới cách đọc ngược: `pan-y` không có nghĩa “JavaScript được kéo dọc”. Nó cho phép trình duyệt xem xét xử lý thao tác pan dọc. Quyền còn lại không tự trở thành một thuật toán của ứng dụng; nếu cần một hành vi tùy biến, ứng dụng vẫn phải viết hành vi đó.

| Giá trị | Ý nghĩa cần dùng khi thiết kế |
| --- | --- |
| `auto` | Giữ các thao tác pan và zoom do trình duyệt cung cấp |
| `pan-x` | Cho phép pan một ngón theo trục ngang |
| `pan-y` | Cho phép pan một ngón theo trục dọc |
| `pan-y pinch-zoom` | Cho phép pan dọc và pinch zoom; thường được xét cho bề mặt thao tác ngang do ứng dụng tự quản lý |
| `manipulation` | Cho phép pan và pinch zoom, không giữ một số cử chỉ phụ như double-tap zoom |
| `none` | Không cho trình duyệt nhận pan/zoom từ vùng theo hợp đồng thuộc tính này |

Không cần dùng `none` chỉ vì trang có JavaScript. Với dải đọc của bài, `auto` là lựa chọn đúng: cả cuộn ngang của dải, cuộn dọc trang và phóng to đều có ích. `manipulation` cũng không phải một bản “nhanh hơn” tương đương hoàn toàn với `auto`; nó thay đổi tập cử chỉ.

Đặc tả không cam kết một ngưỡng góc hay số pixel cố định để mọi trình duyệt nhận hướng giống nhau. Đừng lấy một kết quả kéo chéo trên máy phát triển làm quy tắc phổ quát. Đối chiếu các giá trị tại [MDN: touch-action](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/touch-action).

### Quyết định có phạm vi và thời điểm

Trình duyệt xét phần tử được chạm và các tổ tiên theo thuật toán của Pointer Events. Đối với pan, phạm vi xét tới tổ tiên bao gồm gần nhất là scroll container; với zoom, phạm vi liên quan tới document. Đây không đơn giản là “CSS con ghi đè CSS cha”. `touch-action` không phải thuộc tính kế thừa thông thường, nhưng các hạn chế trên đường tổ tiên vẫn có thể cùng tham gia quyết định.

Ví dụ thử độc lập:

```html
<div class="surface">
  <div class="handle">Chạm bắt đầu trong vùng này</div>
</div>
```

```css
.surface { touch-action: none; }
.handle { touch-action: auto; }
```

Nếu `.surface` nằm trong đường được xét, `auto` ở `.handle` không phục hồi quyền pan/zoom đã bị giới hạn tại `.surface`. Hướng sửa là xem lại phạm vi của hạn chế ở cha, không thêm nhiều `auto` vào mọi node con.

Chính sách phải có trước khi cử chỉ bắt đầu. Đổi `touch-action` từ `auto` sang `none` trong `pointerdown` không phải cách thu hồi một cử chỉ hiện tại. Một lần đổi cấu hình cần được đánh giá bằng **lần chạm mới**. Xem [W3C Pointer Events: xác định hành vi direct manipulation](https://www.w3.org/TR/pointerevents3/#determining-supported-direct-manipulation-behavior).

## 3. Pointercancel là đường kết thúc hợp lệ, không phải dấu hiệu cuộn hỏng

Trình duyệt có thể bắt đầu giao một chuỗi pointer, sau đó quyết định dùng đầu vào để pan hoặc zoom. Khi chuỗi pointer bị hủy, mã ứng dụng cần kết thúc trạng thái tạm của chuỗi đó. Không nên chờ thêm một `pointerup` để dọn cờ mà lẽ ra đã phải dọn ở nhánh hủy.

Một bề mặt tùy biến cần phân biệt:

- Hoàn thành thao tác của ứng dụng và chấp nhận kết quả.
- Hủy thao tác của ứng dụng, bỏ preview hoặc trở về mốc đã chốt.
- Tài liệu hoặc thành phần không còn sở hữu thao tác nữa.

Nếu tự viết thanh kéo, cần đối chiếu `pointerId`, xét `pointercancel`, mất capture và cleanup. Không được coi mọi đường kết thúc là một lần commit. `setPointerCapture()` định tuyến sự kiện pointer, không cấp quyền tắt pan/zoom cho ứng dụng.

Dải đọc native trong bài **không mở một phiên kéo JavaScript**, vì vậy không cần giữ cờ `dragging` hoặc một handler `pointercancel` chỉ để cuộn nội dung. Trình duyệt nhận cuộn là hoạt động mong muốn, không phải điều cần ngăn chặn. Điều này làm giảm cả mã nguồn lẫn số trạng thái phải chứng minh. Các nguyên nhân hủy khác cũng tồn tại; không dùng `pointercancel` để suy đoán duy nhất rằng người dùng đã bắt đầu cuộn. Tra cứu [MDN: pointercancel](https://developer.mozilla.org/en-US/docs/Web/API/Element/pointercancel_event).

## 4. Tách cuộn, chuyển tiếp ở biên và bám điểm dừng

### Có vùng tràn trước khi có trải nghiệm cuộn

Với ví dụ dải ngang, các thẻ không co lại để cùng vừa một hàng. `overflow-x: auto` chỉ có ý nghĩa quan sát được khi tổng chiều rộng thực sự vượt vùng nhìn. Nếu parent là flex/grid item không chịu thu nhỏ, cần kiểm tra `min-width` hoặc `min-inline-size` của chính vùng bao; đừng sửa bằng listener cảm ứng.

Bài dùng `direction: ltr` rõ ràng cho dải vì hai nút có nhãn vật lý trái/phải và phép tính dùng `scrollLeft` tăng từ trái sang phải. Đây là **giới hạn công khai của bản mẫu**, không phải công thức chung cho RTL. `scrollLeft` có thể là số lẻ; một số môi trường còn thể hiện giá trị vượt biên trong lúc nảy. Chỉ số hiển thị được clamp cho mô hình LTR của bài, không được dùng clamp đó như bộ chuyển đổi RTL. Xem [MDN: scrollLeft](https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollLeft).

### Overscroll không thay thế touch-action

`overscroll-behavior` liên quan tới hành vi tại biên scroll container. `contain` ngăn chuyển tiếp ra ngoài nhưng giữ phản hồi biên cục bộ; `none` còn ngăn phản hồi biên đó. Áp dụng theo từng trục giúp tránh thay đổi những đường tương tác không liên quan.

Bản mẫu giữ `overscroll-behavior: auto`. Nếu sản phẩm cần thử `overscroll-behavior-x: contain`, chỉ thêm trên dải và kiểm tra thao tác ở mép. Quyết định đó có thể ảnh hưởng một số cử chỉ điều hướng của trình duyệt theo trục tương ứng. Không thêm `none` lên cả `html` và `body` như một bản vá mặc định. Đối chiếu [W3C CSS Overscroll Behavior](https://www.w3.org/TR/css-overscroll-1/).

### Snap chỉ là trợ giúp căn vị trí

`scroll-snap-type: x proximity` và `scroll-snap-align: start` giúp dải có cơ hội dừng gần đầu thẻ. Với `proximity`, trình duyệt quyết định khi nào bám; không được kiểm thử bằng giả định “mỗi lần vuốt luôn tăng đúng một thẻ”. Bản mẫu không dùng `mandatory`, không đặt chiều cao khóa nội dung và không lấy việc snap làm điều kiện mở khóa bài. Xem [MDN: scroll-snap-type](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/scroll-snap-type).

Người dùng có thể cuộn bằng nhiều đường. Mã bổ sung nên đọc **vị trí cuộn đã xảy ra**, không suy vị trí từ số lần `touchmove`, `wheel` hay khoảng cách ngón tay. Bàn phím, thanh cuộn và lệnh cuộn bằng mã cũng có thể làm vùng nhìn đổi vị trí.

### Luồng sở hữu trong bản mẫu

Sơ đồ tách đường cuộn của nền tảng khỏi lệnh nút của ứng dụng. Cả hai chỉ gặp nhau tại vị trí thực của cùng một rail, không tại một biến quãng kéo tự chế.

```mermaid
flowchart TD
    A["Nội dung và CSS tạo vùng tràn"] --> B["Trình duyệt xét quyền pan và zoom"]
    B --> C["Người đọc cuộn bằng đường native"]
    C --> D["Vị trí cuộn thực của rail thay đổi"]
    E["Kích hoạt nút trái hoặc phải"] --> F{"Instance còn sống và còn đường cuộn?"}
    F -->|Không| X["Không gửi lệnh cuộn"]
    F -->|Có| G["Đọc số đo mới rồi giới hạn đích"]
    G --> H["Gọi scrollTo trên đúng rail"]
    H --> D
    D --> I["Yêu cầu tối đa một frame báo cáo đang chờ"]
    I --> J{"Instance còn sở hữu việc cập nhật?"}
    J -->|Có| K["Đọc vị trí thực và cập nhật nhãn"]
    J -->|Không| L["Bỏ cập nhật của mã đã gỡ"]
    M["Chủ sở hữu gọi dispose"] --> L
    M --> N["Gỡ listener, disconnect và hủy frame"]
    N --> O["Giữ CSS, nội dung và khả năng cuộn native"]
```

## 5. Ví dụ hoàn chỉnh: dải đọc để trình duyệt giữ quyền cuộn

Tạo một file `native-reading-rail.html`, chép nguyên nội dung dưới đây rồi mở bằng trình duyệt hiện đại. Không cần thư viện, tài nguyên mạng hay dữ liệu cá nhân. Thiết bị có màn hình cảm ứng giúp kiểm tra pan/zoom thật; chuột và bàn phím vẫn dùng được các nút.

### Hợp đồng đầu vào và đầu ra của case

**Đầu vào:** Một section tĩnh, bốn thẻ theo thứ tự DOM, rail LTR có nội dung tràn, hai nút cuộn và một nút gỡ phần nâng cấp. Không nhận dịch vụ bên ngoài, dữ liệu cá nhân hay lịch sử cử chỉ. Một lần mount thuộc đúng một root.

**Đầu ra hoàn chỉnh:** File HTML bên dưới cung cấp vùng đọc tự cuộn được bằng trình duyệt; khi script hoạt động, nút gửi lệnh cuộn có giới hạn và báo cáo phần trăm đọc từ rail. Không có bước lưu tiến độ hoặc tự chuyển focus khi một thẻ đi vào vùng nhìn.

Hai nhánh biên phải được nghiệm thu riêng: một fixture chỉ có một thẻ không tràn phải cho hai hướng không khả dụng mà không chia cho 0; một lượt gỡ trước frame báo cáo phải ngăn mọi lần ghi muộn trong khi người đọc vẫn có thể cuộn native. Bảng sau mã mô tả thêm điều kiện chạy và kết quả của từng ca; sáu phân tích thiết kế giải thích vì sao các đường này không dùng chung quyền sở hữu.

Bản mẫu có bốn thẻ tĩnh. Nó không có khái niệm “thẻ đang được chọn”. Một phần trăm trong báo cáo chỉ là tỷ lệ vị trí trong khoảng cuộn ngang, **không phải tiến độ học tập**. Hai khối văn bản trước/sau tạo không gian cuộn dọc để thử thao tác bắt đầu ngay trên dải.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Dải đọc cuộn tự nhiên</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      color: #17233a;
      background: #f5f7fb;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    main {
      max-inline-size: 52rem;
      margin-inline: auto;
      padding: 1rem;
      min-inline-size: 0;
    }
    .context {
      min-block-size: 42vh;
      padding-block: 1.5rem;
    }
    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: .75rem;
      margin-block: 1rem;
    }
    button {
      font: inherit;
      min-block-size: 2.75rem;
      padding: .5rem .85rem;
    }
    button[aria-disabled="true"] {
      opacity: .65;
    }
    :focus-visible {
      outline: 3px solid #9e4300;
      outline-offset: 3px;
    }
    .rail-frame {
      border: 2px solid #6c7890;
      border-radius: .5rem;
      background: white;
    }
    .rail {
      display: flex;
      gap: 1rem;
      list-style: none;
      margin: 0;
      padding: .75rem;
      overflow-x: auto;
      direction: ltr;
      touch-action: auto;
      overscroll-behavior: auto;
      scroll-snap-type: x proximity;
      scroll-behavior: auto;
    }
    .card {
      flex: 0 0 82%;
      max-inline-size: 24rem;
      min-inline-size: 0;
      padding: 1rem;
      border: 1px solid #9ca8be;
      border-radius: .4rem;
      background: #edf3ff;
      scroll-snap-align: start;
      overflow-wrap: anywhere;
    }
    .card h3 { margin-block-start: 0; }
    .position {
      min-block-size: 1.8em;
      font-variant-numeric: tabular-nums;
    }
    @media (prefers-reduced-motion: reduce) {
      .rail { scroll-snap-type: none; }
    }
  </style>
</head>
<body>
<main>
  <h1>Đọc bằng cuộn tự nhiên</h1>
  <div class="context">
    <p>Đây là phần văn bản trước dải bài học.</p>
    <p>Trên thiết bị cảm ứng, thử cuộn dọc ở văn bản rồi bắt đầu một
      thao tác cuộn dọc mới ngay trên thẻ. Không có handler kéo của ứng dụng.</p>
  </div>

  <section id="reading-rail" aria-labelledby="rail-title">
    <h2 id="rail-title">Bốn ghi chú trình duyệt</h2>
    <p id="rail-hint">Cuộn ngang để đọc thêm. Có thể dùng hai nút
      Cuộn trái và Cuộn phải thay cho thao tác kéo. Trang vẫn cho phép zoom.</p>
    <div class="controls">
      <button type="button" data-back disabled>Cuộn trái</button>
      <button type="button" data-forward disabled>Cuộn phải</button>
      <button type="button" data-dispose disabled>Gỡ phần nâng cấp</button>
    </div>
    <div class="rail-frame">
      <ul class="rail" tabindex="0" role="list"
          aria-label="Ghi chú có thể cuộn ngang"
          aria-describedby="rail-hint">
        <li class="card">
          <h3>1. DOM</h3>
          <p>Cây tài liệu mô tả nội dung. Thứ tự đọc của bốn thẻ
            không thay đổi khi người dùng cuộn.</p>
        </li>
        <li class="card">
          <h3>2. Sự kiện</h3>
          <p>Sự kiện cuộn cho biết vùng nhìn thay đổi. Nó không xác
            nhận người đọc đã hoàn thành nội dung trong thẻ.</p>
        </li>
        <li class="card">
          <h3>3. Biểu mẫu</h3>
          <p>Điều khiển HTML có sẵn hành vi bàn phím. Đừng thay
            một nút thường bằng thao tác vuốt duy nhất.</p>
        </li>
        <li class="card">
          <h3>4. Vòng đời</h3>
          <p>Gỡ mã bổ sung không đồng nghĩa xóa nội dung hoặc
            tắt khả năng cuộn có sẵn của trình duyệt.</p>
        </li>
      </ul>
    </div>
    <p class="position" data-position>Báo cáo chưa được nâng cấp.</p>
    <p data-notice role="status">Nội dung có thể đọc bằng cuộn native.</p>
    <noscript><p>JavaScript đang tắt. Dải và thanh cuộn vẫn hoạt động;
      các nút bổ sung không được bật.</p></noscript>
  </section>

  <div class="context">
    <h2>Phần văn bản sau dải</h2>
    <p>Dùng vùng này để kiểm tra rằng trang vẫn tiếp tục cuộn dọc.</p>
    <p>Thử tăng cỡ chữ, đổi chiều màn hình và dùng bàn phím. Bốn ghi
      chú không bị đặt trong một chiều cao cố định phải cắt nội dung.</p>
  </div>
</main>
<script>
  function mountNativeRail(root) {
    const rail = root.querySelector('.rail');
    const back = root.querySelector('[data-back]');
    const forward = root.querySelector('[data-forward]');
    const stop = root.querySelector('[data-dispose]');
    const position = root.querySelector('[data-position]');
    const notice = root.querySelector('[data-notice]');
    const removers = [];
    const EPSILON = 1;
    let disposed = false;
    let frameId = null;
    let observer = null;

    function listen(target, type, callback, options = false) {
      target.addEventListener(type, callback, options);
      removers.push(() => {
        target.removeEventListener(type, callback, options);
      });
    }

    function readState() {
      const width = rail.clientWidth;
      const max = Math.max(0, rail.scrollWidth - width);
      const left = Math.min(max, Math.max(0, rail.scrollLeft));
      const canScroll = width > 0 && max > EPSILON;
      return {
        width,
        max,
        left,
        canScroll,
        atStart: !canScroll || left <= EPSILON,
        atEnd: !canScroll || max - left <= EPSILON,
        percent: canScroll ? Math.round(100 * left / max) : 0
      };
    }

    function render() {
      if (disposed) return;
      const state = readState();
      back.setAttribute('aria-disabled', String(state.atStart));
      forward.setAttribute('aria-disabled', String(state.atEnd));
      position.textContent = state.canScroll
        ? `Vị trí hiển thị: ${state.percent}% khoảng cuộn ngang.`
        : 'Nội dung vừa vùng nhìn hoặc vùng chưa có chiều rộng.';
    }

    function scheduleRender() {
      if (disposed || frameId !== null) return;
      frameId = requestAnimationFrame(() => {
        frameId = null;
        render();
      });
    }

    function move(direction) {
      if (disposed) return;
      const state = readState();
      if (!state.canScroll) return;
      if (direction < 0 && state.atStart) return;
      if (direction > 0 && state.atEnd) return;
      const target = Math.min(
        state.max,
        Math.max(0, state.left + direction * state.width * .8)
      );
      rail.scrollTo({ left: target, behavior: 'instant' });
      scheduleRender();
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      for (const remove of removers.splice(0)) remove();
      if (observer) observer.disconnect();
      if (frameId !== null) {
        cancelAnimationFrame(frameId);
        frameId = null;
      }
      back.disabled = true;
      forward.disabled = true;
      stop.disabled = true;
      notice.textContent = 'Đã gỡ mã bổ sung. Nội dung và cuộn native vẫn còn.';
    }

    listen(back, 'click', () => move(-1));
    listen(forward, 'click', () => move(1));
    listen(stop, 'click', dispose);
    listen(rail, 'scroll', scheduleRender, { passive: true });
    listen(window, 'resize', scheduleRender);
    if ('ResizeObserver' in window) {
      observer = new ResizeObserver(scheduleRender);
      observer.observe(rail);
    }
    back.disabled = false;
    forward.disabled = false;
    stop.disabled = false;
    render();
    notice.textContent = 'Đã bật các nút bổ sung. Vuốt và zoom vẫn do trình duyệt xử lý.';
    return dispose;
  }

  const disposeReadingRail = mountNativeRail(
    document.querySelector('#reading-rail')
  );
</script>
</body>
</html>
```

### Dữ kiện và kết quả quan sát

Mở một lần tải mới cho từng ca nếu ca trước đã gỡ phần nâng cấp. Đợi báo cáo cập nhật sau lượt dựng hình khi đang kiểm tra nút hoặc resize.

| Đầu vào | Kết quả mong đợi trong bản mẫu |
| --- | --- |
| Tải mới ở đầu dải | “Cuộn trái” có `aria-disabled="true"`; nội dung vẫn đọc được |
| Bấm “Cuộn phải” khi có chỗ tràn | Gửi một lệnh sang phải trong khoảng hợp lệ; báo cáo phản ánh vị trí sau đó |
| Cuộn bằng thanh cuộn thay vì nút | Báo cáo vẫn đổi vì nguồn đọc là vùng cuộn |
| Thử đi xa hơn biên cuối bằng nút | Handler trả về, không tự vòng về đầu hoặc đổi thứ tự thẻ |
| Bản thử riêng chỉ giữ một thẻ, vùng nhìn đủ rộng để thẻ không tràn | Hai nút có trạng thái không khả dụng; không chia cho 0 |
| Gỡ khi một frame báo cáo đang chờ | Frame bị hủy; callback cũ cũng bị chặn bởi `disposed` |
| Vuốt ngang sau khi gỡ | CSS/nội dung vẫn còn, nên khả năng cuộn native không bị mã cleanup tắt |

Số pixel cuối cùng có thể chịu tác động của snap và cách trình duyệt làm tròn. Vì vậy tiêu chí là ở trong khoảng cuộn và trạng thái điều khiển khớp vị trí thực, không phải “đã yêu cầu 300 thì mọi thiết bị phải đọc đúng 300.000”.

### Những quyết định thiết kế cần giữ khi sửa demo

Bốn thẻ của bản gốc luôn tạo một dải dài hơn vùng đọc tối đa trong CSS mẫu. Ca không tràn ở bảng là một fixture riêng chỉ còn một thẻ, không phải lời hứa rằng phóng rộng cửa sổ sẽ làm bốn thẻ tự vừa. Khi nhúng vào ứng dụng, chỉ mount một lần cho mỗi root; chủ sở hữu gọi hàm dispose trả về trước khi tháo view hoặc mount lại. Bản mẫu không tự phát hiện hai chủ sở hữu cùng mount lên một root.

**Không giữ hai nguồn vị trí cạnh tranh.** `scrollLeft` là dữ kiện của vùng cuộn. Bản mẫu không giữ một biến `dragOffset` riêng rồi cộng tiếp sau mỗi lần nhận sự kiện. Thao tác cảm ứng và nút không có hai hệ tọa độ phải đồng bộ.

**Nút là đường bổ sung, không phải mô phỏng ngón tay.** `move()` nhận ý nghĩa trái/phải, đọc kích thước hiện tại rồi gọi `scrollTo`. Nó không tạo `PointerEvent`, không giả lập quán tính và không chuyển số lần vuốt thành số bài học đã hoàn thành. Các lựa chọn của `scrollTo` được mô tả tại [MDN: Element.scrollTo](https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollTo).

**Ranh giới khoảng cuộn được xét lại mỗi lần.** Nếu người dùng xoay máy rồi bấm nút, `move()` không dùng chiều rộng từ lúc mount. `ResizeObserver` chỉ giúp báo cáo cập nhật sớm hơn; tính đúng của lệnh không dựa vào một số đo cũ đã cache.

**Không làm biến mất điểm focus ở mỗi biên.** Khi đang hoạt động, nút dùng `aria-disabled` thay vì thay `disabled` liên tục. Handler thực thi cùng điều kiện và không cuộn ở biên. `aria-disabled` một mình không chặn click, nên các nhánh `return` vẫn bắt buộc. Sau dispose, `disabled` thật được dùng vì cả nhóm nâng cấp đã kết thúc.

**Không phát thông báo mỗi pixel.** Dòng phần trăm là văn bản thường, không phải live region. Chỉ thông báo bật/gỡ dùng `role="status"`. Nếu cần một thông báo khi di chuyển bằng nút, hãy thiết kế thông báo ngắn theo lệnh hoặc theo kết quả ổn định, không đưa tất cả các lượt scroll vào lời đọc.

**Không cưỡng bức dừng phần trình duyệt sở hữu.** Cleanup hủy listener, observer và frame của mã bổ sung. Nó không hủy quán tính native đang diễn ra. Sau khi gỡ, báo cáo có thể giữ giá trị cuối cùng trong khi người dùng tiếp tục cuộn; đó là báo cáo đã ngừng, không phải dữ liệu còn được hứa cập nhật.

## 6. Hiệu năng: không nhận công việc không cần thiết

Một listener `touchmove` chỉ để “biết có đang cuộn” làm phát sinh hợp đồng không cần cho ví dụ. Bản mẫu nghe `scroll` trên đúng dải, không nghe mọi đầu vào ở `document`.

`passive: true` tuyên bố callback không yêu cầu hủy hành vi mặc định. Nó không chuyển callback sang luồng nền và không làm một phép tính nặng trở nên miễn phí. Riêng `scroll` không phải sự kiện có thể hủy; khai báo passive trong demo chỉ thể hiện ý định quan sát, không phải nguyên nhân tạo ra cuộn mượt. Sự khác biệt quan trọng với các listener cảm ứng hoặc wheel được giải thích ở [MDN: addEventListener và passive](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener#using_passive_listeners).

`scheduleRender()` chỉ cho giữ một frame báo cáo đang chờ. Điều đó gộp các lần yêu cầu tới cùng thời điểm cập nhật và làm cleanup có một đầu mối. **Nó không bảo đảm giảm tần suất xuống dưới tần suất scroll**, không phải throttle theo thời gian. Nếu một phép tính thật sự cần chạy tối đa mỗi khoảng thời gian dài hơn, thiết kế throttle riêng hoặc đổi sang quan sát theo ngưỡng. Không gắn việc tải dữ liệu mạng vào mọi frame của dải. Xem lưu ý tại [MDN: Document scroll, throttling](https://developer.mozilla.org/en-US/docs/Web/API/Document/scroll_event#scroll_event_throttling).

Báo cáo chỉ đọc số đo rồi sửa các nhãn bên ngoài dải. Không đổi chiều rộng thẻ từ chính tỷ lệ cuộn, vì việc đó có thể lại đổi `scrollWidth`, sinh thêm cập nhật và làm chỉ số mất ý nghĩa. Nếu tích hợp vào layout khác, kiểm tra quan hệ kích thước thực tế; một label tràn rộng vẫn có thể tác động bố cục nếu CSS parent cho phép.

`ResizeObserver` giúp khi vùng dải đổi kích thước do bố cục, không chỉ do `window.resize`. Khi API không có, bản mẫu vẫn đọc lại ở mỗi nút bấm hoặc scroll và khi viewport resize. Nó không hứa phát hiện ngay mọi thay đổi parent trong nhánh fallback. Với nội dung động, cần một hợp đồng invalidate sau khi thêm/xóa thẻ; không thể coi observer kích thước rail là quan sát mọi thay đổi của `scrollWidth`. Xem [MDN: ResizeObserver](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserver).

## 7. Giữ đường đọc và điều khiển ngoài cảm ứng

Không khóa zoom bằng `user-scalable=no` hoặc `maximum-scale=1` trong trang mẫu. Khả năng phóng to và kiểm tra chữ ở cỡ lớn là phần của trải nghiệm đọc, không phải phần trang trí. Khi tăng chữ, phải còn đọc được trọn nội dung và dùng được nút; một thẻ có chiều cao cố định cùng `overflow: hidden` có thể phá điều đó. Tham khảo [WAI: Resize Text](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html).

Dải có tên, hướng dẫn và một điểm focus có thể tới bằng Tab. Hai nút HTML cho phép chuyển vùng nhìn mà không cần giữ-kéo. Bản mẫu không tự bắt phím mũi tên trên toàn document, không thay Tab hoặc Escape và không tự đưa focus sang một thẻ chỉ vì thẻ đó vừa vào vùng nhìn. Nội dung tĩnh được đọc theo thứ tự DOM bình thường.

Đối với một thao tác kéo **do ứng dụng viết**, đường thay thế chỉ có bàn phím chưa giải quyết mọi nhu cầu của người dùng con trỏ. Nút bấm hoặc cách chạm hai điểm có thể tạo một phương án không phải kéo. Tiêu chí WAI về dragging có phạm vi và ngoại lệ cho hành vi do user agent quyết định; không được diễn dịch rằng mọi vùng cuộn native đều phải được viết lại. Trong bài, thêm nút là một lựa chọn hỗ trợ rõ ràng cho fixture này. Xem [WAI: Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html).

Lệnh nút của bài dùng `instant`, không tạo một chuyển động smooth do mã bắt đầu. Khi người dùng yêu cầu giảm chuyển động, CSS còn bỏ snap để bớt tác động căn vị trí phụ. Không mô tả điều này thành “tắt mọi chuyển động cảm ứng”: quán tính cuộn do trình duyệt và thao tác chủ động của người dùng là một phần khác. Nếu thêm smooth trong một bản mở rộng, phải đọc tùy chọn hiện tại và có nhánh giảm hoặc bỏ chuyển động không thiết yếu. Tra cứu [MDN: prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion).

Một thiết bị có cảm ứng vẫn có thể được dùng cùng bàn phím hoặc chuột. Không cần chia toàn trang thành “chế độ mobile” và “chế độ desktop” bằng một lần đo chiều rộng. Hãy để những đường tương tác dùng chung nội dung và cùng một hợp đồng trạng thái.

## 8. Khi thật sự cần một cử chỉ tùy biến

Giả sử thay dải đọc bằng một tay nắm để điều chỉnh preview ngang, còn trang vẫn cần cuộn dọc. Khi đó có thể xem xét khai báo sau **trước lần chạm mới**:

```css
.horizontal-preview-handle {
  touch-action: pan-y pinch-zoom;
}
```

Đây chỉ là chính sách dành phần pan dọc và pinch zoom cho trình duyệt. Nó chưa triển khai kéo ngang. Trước khi thêm mã, cần xác định:

1. Vùng nào bắt đầu được thao tác, có lồng vào điều khiển nhập liệu không?
2. Lần pointer nào được sở hữu; nhiều ngón hoặc bút xuất hiện thì làm gì?
3. Preview nằm ở đâu và lúc nào mới đổi dữ liệu đã chốt?
4. Nhánh cancel/mất capture/ẩn trang hoàn tác gì?
5. Người không kéo sẽ đạt cùng kết quả bằng nút hoặc điều khiển nào?
6. Chủ sở hữu gọi cleanup lúc nào, và kết quả đến muộn có còn quyền ghi không?

Nếu không thể trả lời, giữ cuộn native là phương án ít rủi ro hơn. Không “sửa” một thao tác tùy biến bằng cách chặn cảm ứng trên toàn bộ nội dung đọc. Cũng không giữ cả handler touch và pointer cho cùng một thao tác mà không có thiết kế loại trùng rõ ràng.

Các thuộc tính như pointer capture, `touch-action` và `passive` không thay thế nhau. Capture nói sự kiện pointer đi tới đâu; touch-action khai báo phần xử lý pan/zoom của nền tảng; passive nói callback có được yêu cầu hủy mặc định hay không. Việc vô tình dùng một công cụ cho cả ba trách nhiệm thường tạo lỗi chỉ lộ ra trên thiết bị thật.

## 9. Kiểm tra bằng các ca độc lập và đúng loại bằng chứng

Một bộ mock có thể kiểm tra `move()` không vượt giới hạn, cleanup chặn frame cũ và trạng thái nút khớp fixture số đo. Nó không chứng minh trình duyệt nhận vuốt chéo, zoom hoặc quán tính giống thiết bị thật. Phải tách kết quả logic ứng dụng khỏi kết quả nền tảng.

Dùng bảng thử sau cho **một bản HTML mới mỗi ca**, trừ khi ca nói rõ thử tiếp sau cleanup:

| Ca | Cách tạo đầu vào | Bằng chứng cần ghi |
| --- | --- | --- |
| Ngang trên màn hình cảm ứng | Bắt đầu bên trong thẻ, pan chủ yếu ngang | Dải đổi vùng nhìn; trang không bị mã tự gán tọa độ |
| Dọc bắt đầu trên thẻ | Bắt đầu một cử chỉ mới theo dọc | Trang vẫn đọc tiếp được; không có khóa cảm ứng toàn trang |
| Pinch zoom | Dùng thao tác của thiết bị/trình duyệt hỗ trợ | Nội dung phóng to được và không mất đường đọc |
| Thanh cuộn/trackpad | Đổi vị trí mà không dùng nút | Báo cáo vẫn cập nhật từ `scroll` |
| Bàn phím | Tab tới các nút, kích hoạt bằng cơ chế native | Không cần kéo; Tab vẫn ra khỏi cụm điều khiển |
| Không có JS | Mở lại với script bị tắt | Bốn thẻ và cuộn native còn; nút nâng cấp không bật |
| Resize | Đổi chiều rộng rồi bấm nút | Lệnh đọc số đo mới, không dùng bước cuộn cũ |
| Cleanup | Bấm gỡ rồi tiếp tục cuộn native | Báo cáo dừng; không mất nội dung hoặc khả năng cuộn |

Không yêu cầu tất cả trình duyệt vẽ hiệu ứng nảy giống nhau hoặc dùng cùng thời gian quán tính. Đó không phải dữ kiện cố định do ứng dụng sở hữu. Với ca pan/zoom, ghi thiết bị, trình duyệt, hướng thao tác mới và kết quả quan sát; việc chỉ phát một `PointerEvent` bằng script không phải ca cảm ứng thật.

Nếu đang gỡ lỗi trên ứng dụng tích hợp, thu hẹp lần lượt: dải có tràn chưa; CSS của phần tử/tổ tiên có hạn chế gì; có listener chặn mặc định không; một lớp phủ có đang nhận điểm chạm không; liệu mã đang đọc đúng scroll container không. Thay một biến mỗi lần để không lẫn lỗi layout với lỗi chính sách cử chỉ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Có overflow-x nhưng dải không tràn | Thẻ co lại hoặc vùng bao không thu nhỏ đúng; chưa có khoảng cuộn thật | Kiểm tra scrollWidth so với clientWidth, flex của thẻ và min-inline-size của vùng bao trước khi thêm handler |
| Thêm auto ở thẻ nhưng vẫn mất pan/zoom | Một tổ tiên trong đường được xét vẫn hạn chế touch-action | Thu hẹp hoặc bỏ hạn chế sai ở tổ tiên liên quan; thử lại bằng cử chỉ mới |
| Đổi touch-action trong pointerdown để ngăn lượt hiện tại | Chính sách của cử chỉ không được cập nhật theo cách đó | Khai báo CSS trước tương tác; đánh giá thay đổi ở lần chạm mới, không dựa vào một lượt còn đang chạy |
| Cứ mất pointer là chốt kết quả kéo | Nhầm hủy chuỗi với hoàn thành nghiệp vụ; preview có thể bị lưu ngoài ý muốn | Với thao tác tùy biến, có nhánh cancel/lost riêng và bỏ preview; dải native không tạo phiên kéo JS ngay từ đầu |
| Gọi contain như một cách bật cuộn ngang | Overscroll điều khiển hành vi ở biên, không tạo overflow và không cấp quyền pan | Tách layout, touch-action và overscroll theo ba câu hỏi ở đầu bài; đổi đúng một lớp để kiểm tra |
| Hai nút dùng aria-disabled nhưng vẫn cuộn vượt ý định | Thuộc tính ARIA không tự vô hiệu hóa handler | Giữ nhánh kiểm tra canScroll/atStart/atEnd trong move; không chỉ sửa màu hoặc nhãn |
| Báo cáo suy từ số lượt vuốt hoặc ép mỗi lần một thẻ | Không có quan hệ cố định giữa cử chỉ, quán tính, snap và khoảng cuộn | Đọc scrollLeft thực rồi render; kiểm tra miền và trạng thái, không hứa số pixel hay số thẻ cho mỗi vuốt |
| Gỡ listener nhưng frame cũ còn ghi nhãn | Công việc đã xếp và observer còn vượt tuổi thọ nhóm listener | Đặt disposed trước, gỡ đúng listener, disconnect observer, hủy frame và giữ guard trong render; không tắt CSS/cuộn native |

## Bài thực hành

Các bài dưới đây độc lập. Chỉ dùng bản sao của demo và dữ liệu giả nêu trong đề. Không cần dịch vụ ngoài hoặc ghi lại đầu vào của người dùng.

### Bài 1. Chứng minh quyền cuộn không đến từ JavaScript

**Đầu vào:** Một bản mới của HTML chính, giữ nguyên CSS. Tắt script hoặc bỏ riêng thẻ script trong bản sao.

**Yêu cầu:** Ghi trạng thái ba nút, khả năng cuộn ngang của dải và khả năng đọc phần văn bản sau. Sau đó nêu hai điều JavaScript bổ sung và hai điều nó không nên nhận sở hữu.

**Đầu ra cần có:** Một bảng phân biệt “native còn hoạt động” với “báo cáo/nút không được nâng cấp”. Không lấy việc vuốt bằng chuột thường không kéo nội dung như cảm ứng làm bằng chứng dải hỏng; có thể dùng thanh cuộn hoặc thiết bị phù hợp.

### Bài 2. Tính trạng thái biên mà không dựa vào cảm giác kéo

**Đầu vào giả lập:** `clientWidth = 300`, `scrollWidth = 1100`, `scrollLeft = 790`, `EPSILON = 1`, không xét snap cho ca số học này. Một lệnh sang phải dùng bước `0.8 * clientWidth` và clamp theo mã.

**Yêu cầu:** Tính `max`, `left`, `atEnd`, phần trăm làm tròn trước lệnh và đích của lệnh. Làm lại với một fixture độc lập có `clientWidth = scrollWidth = 500`.

**Đầu ra cần có:** Các con số cụ thể và lời giải thích vì sao nhánh không tràn không được chia cho `max`. Không dùng kết quả số học này để hứa một lần vuốt thật sẽ có đúng đích đó.

### Bài 3. Sửa một chính sách chặn quá rộng

**Đầu vào:** Trong một bản thử riêng, dải không cuộn bằng cảm ứng vì một vùng bao liên quan đã đặt `touch-action: none`. Người sửa thêm `touch-action: auto` vào từng thẻ nhưng không thay đổi vùng bao.

**Yêu cầu:** Nêu vì sao sửa ở con chưa đủ, chọn một phạm vi hạn chế nhỏ hơn nếu thật sự tồn tại tay nắm tùy biến và giữ dải đọc native. Chỉ mô tả cấu trúc CSS và quyền mong muốn; không cần viết toàn bộ thuật toán kéo.

**Đầu ra cần có:** Một chính sách nêu rõ vùng đọc dùng `auto`, vùng tùy biến nếu có dùng quyền nào, và yêu cầu phải bắt đầu một cử chỉ mới để đánh giá thay đổi. Không được dùng `preventDefault()` toàn document làm đáp án.

### Bài 4. Kiểm tra cleanup trước callback đang chờ

**Đầu vào:** Trong một harness có thể kiểm soát frame, gọi callback scroll của dải ba lần khi chưa chạy frame nào, sau đó gọi hàm dispose trả về từ mount. Harness vẫn cố gọi callback frame cũ để mô phỏng công việc đã được giữ lại ở một nơi khác.

**Yêu cầu:** Xác định số frame ứng dụng được xếp trước cleanup, trạng thái sau cleanup và các nhãn nào không được cập nhật từ callback cũ. Thêm một nhận xét về điều gì vẫn được phép xảy ra ở vùng cuộn native sau đó.

**Đầu ra cần có:** Các assertion về chỉ một frame đang chờ, hủy frame, disconnect observer, gỡ listener, dispose gọi lặp an toàn và không ghi báo cáo từ việc cũ. Không khẳng định cleanup phải đóng băng vị trí cuộn của trình duyệt.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án Bài 1. Tách phần nền và phần nâng cấp

| Quan sát khi không chạy script | Kết quả |
| --- | --- |
| Ba nút bổ sung | Vẫn disabled như HTML ban đầu; không có listener để nâng cấp |
| Bốn thẻ và thứ tự đọc | Vẫn còn trong DOM và được CSS trình bày |
| Cuộn ngang khi có overflow | Vẫn thuộc trình duyệt; dùng thiết bị phù hợp hoặc thanh cuộn để kiểm tra |
| Văn bản sau dải | Vẫn đọc được bằng cuộn trang; script không sở hữu nội dung đó |
| Báo cáo phần trăm | Giữ dòng chưa được nâng cấp, không hứa cập nhật theo cuộn |

JavaScript bổ sung lệnh trái/phải và báo cáo vị trí; nó không nên tự nhận quyền pan/zoom hoặc coi vị trí nhìn thấy là hoàn thành học tập. Vì phần nền đã có layout và overflow, bỏ script không phải bỏ cơ chế cuộn.

### Đáp án Bài 2. Hai fixture độc lập

Với fixture đầu, max = 1100 − 300 = 800; left sau clamp là 790. canScroll đúng, atStart sai và atEnd sai vì còn 10 px, lớn hơn EPSILON = 1. Phần trăm là Math.round(100 × 790 / 800) = Math.round(98.75) = 99. Một lệnh phải có bước 240 px; đích là min(800, 790 + 240) = 800. Sau khi mock áp dụng đúng đích và chạy render, báo cáo là 100%, hướng phải không khả dụng. Một trình duyệt có snap vẫn phải được quan sát lại từ vị trí thực.

Với fixture thứ hai, max = 0, left = 0 sau clamp đối với mọi giá trị hữu hạn được đưa vào phép clamp. canScroll sai; atStart và atEnd đều đúng; percent là 0 do nhánh điều kiện, không tính 0/0. move trả về trước scrollTo. Hai fixture không cộng dồn vị trí hoặc số lần bấm.

### Đáp án Bài 3. Sửa tại đúng phạm vi

Giá trị auto ở con không xóa một hạn chế của tổ tiên còn nằm trong đường xét. Đưa vùng đọc ra khỏi phạm vi tùy biến hoặc bỏ none không cần thiết ở vùng bao; khai báo riêng tay nắm nếu thật sự có thao tác do ứng dụng định nghĩa:

```css
.reading-area { touch-action: auto; }
.horizontal-preview-handle { touch-action: pan-y pinch-zoom; }
```

Hai selector trên mô tả hai trách nhiệm, không phải con đường ghi đè cha. Nếu tay nắm vẫn nằm dưới một tổ tiên liên quan có none thì phải sửa cấu trúc/chính sách của tổ tiên đó. pan-y pinch-zoom chỉ giữ các quyền tương ứng cho trình duyệt, chưa tạo kéo ngang. Bắt đầu một cử chỉ mới sau khi đổi CSS để đánh giá; không chặn touchmove toàn document.

### Đáp án Bài 4. Thu hồi mã, không đóng băng nền tảng

Trong harness mới, ba lần callback scroll trước khi chạy frame chỉ tạo **một** requestAnimationFrame nhờ frameId khác null. Dispose đặt disposed = true trước khi thu hồi; năm listener được gỡ, observer đã tạo thì disconnect, frame đang chờ bị cancel và frameId trở về null. Ba nút bị disabled, notice chuyển sang thông báo đã gỡ.

Giữ lại callback frame rồi cố gọi nó sau dispose không được ghi position, aria-disabled hoặc notice: callback chỉ đưa frameId về null rồi render trả sớm do disposed. Thử dispose lần hai không gỡ hay disconnect thêm và không ném lỗi. Một callback scroll/resize/observer cũ được harness giữ lại cũng không được xếp frame mới. Kiểm tra danh tính đăng ký và lệnh remove tương ứng, không chỉ nhìn một lần bấm không có tác dụng.

Cuộn native vẫn có thể đổi vị trí, kể cả chuyển động nền tảng đang tiếp diễn. Sau gỡ, position là bản báo cáo cuối đã dừng; đừng buộc mã đã kết thúc phải cập nhật tiếp, và đừng yêu cầu cleanup đặt scrollLeft về 0.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao overflow-x, touch-action và overscroll-behavior không thể dùng thay nhau?
2. Khi nào auto ở một thẻ không phục hồi được quyền pan/zoom? Đổi CSS giữa cử chỉ có đủ để thử lại không?
3. Vì sao dải native không cần một cờ dragging, trong khi thanh kéo do ứng dụng viết cần nhánh pointercancel?
4. passive trên scroll có khiến callback chạy nền hoặc biến requestAnimationFrame thành throttle theo thời gian không?
5. aria-disabled ở hai nút giải quyết điều gì và chưa giải quyết điều gì? Vì sao không nên đưa mọi phần trăm cuộn vào live region?
6. Một bộ mock kiểm tra cleanup thành công chứng minh được gì, và vì sao chưa đủ để kết luận zoom hoặc snap hoạt động trên thiết bị?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Overflow cùng layout tạo khoảng nhìn có thể dịch; touch-action khai báo pan/zoom nền tảng được xét; overscroll-behavior kiểm soát hành vi tại biên. Một vùng chưa tràn không tự có khoảng cuộn chỉ vì cho phép pan.
2. Khi đường tổ tiên liên quan vẫn có hạn chế không tương thích. Chính sách phải được đánh giá theo phạm vi của hành vi; bắt đầu cử chỉ mới sau khi sửa, không suy ra hiệu lực từ một lượt đang diễn ra.
3. Dải giao quyền dịch vùng nhìn cho trình duyệt, không có preview nghiệp vụ của một phiên JS cần chốt. Thanh kéo tùy biến tự tạo trạng thái tạm nên phải hủy/hoàn tác khi chuỗi kết thúc bất thường, không chờ pointerup bằng mọi giá.
4. Không. Passive chỉ cam kết không yêu cầu hủy mặc định; scroll vốn không cancelable. Một frame đang chờ giúp gộp yêu cầu và cleanup, nhưng không tự tạo giới hạn “mỗi 100 ms” hay giảm tần suất dưới scroll.
5. aria-disabled công bố trạng thái trong khi vẫn giữ nút trong đường focus, nhưng handler phải tự từ chối lệnh ở biên. Đọc liên tục mọi phần trăm có thể lấn át nội dung; mẫu chỉ dùng status cho bật/gỡ và giữ báo cáo vị trí là văn bản thường.
6. Mock chứng minh những nhánh đã mô hình hóa như clamp, một frame chờ, hủy và guard disposed. Nó không chạy bộ nhận dạng cử chỉ, layout, quán tính hay công nghệ hỗ trợ thực; phải bổ sung quan sát trình duyệt/thiết bị cho các kết luận đó.

</details>

## Checklist trước khi xuất bản

- [ ] Vùng có overflow thật được xác nhận bằng số đo, không chỉ bằng tên class.
- [ ] Quyền touch-action ở vùng và tổ tiên liên quan đã được xét đúng phạm vi pan/zoom.
- [ ] Thử thay chính sách bằng cử chỉ mới; không phụ thuộc đổi CSS trong pointerdown.
- [ ] Dải đọc giữ cuộn dọc trang và zoom; không có listener chặn cảm ứng toàn document.
- [ ] Nút native dùng được không cần kéo, Tab rời cụm được và focus có chỉ báo.
- [ ] Không chạy JS vẫn còn đủ bốn thẻ và đường cuộn/đọc; nút nâng cấp chưa được bật.
- [ ] Mô hình LTR được ghi rõ; phần trăm không được diễn dịch thành hoàn thành bài.
- [ ] Fixture không tràn hoặc chiều rộng bằng 0 không chia cho 0 và không gửi lệnh thừa.
- [ ] Handler nút kiểm tra lại biên bằng số đo hiện tại dù aria-disabled có giá trị gì.
- [ ] Một frame đang chờ được hủy khi dispose; callback cũ không còn ghi nhãn hoặc xếp việc mới.
- [ ] Listener và observer được thu hồi đúng chủ sở hữu; dispose lặp không phá cuộn native.
- [ ] Phân biệt kết quả mock với thử thật pan/zoom/snap, tăng chữ và giảm chuyển động.

## Kết luận

Tương tác cảm ứng tốt không đồng nghĩa có nhiều handler cảm ứng. Với vùng đọc, mô hình mạnh thường là giữ layout và cuộn của nền tảng, khai báo quyền pan/zoom vừa đủ, rồi thêm các lệnh có thể dùng bằng nhiều phương thức nhập. Chỉ khi cần một cử chỉ do ứng dụng định nghĩa mới nhận thêm trách nhiệm quản lý chuỗi pointer và nhánh hủy.

Khi tích hợp bản mẫu, giữ ba ranh giới: **quyền cử chỉ khác với khả năng tràn; vị trí vùng nhìn khác với tiến độ nghiệp vụ; cleanup của mã khác với việc tắt hành vi native**. Những ranh giới đó giúp cùng một nội dung dùng được trên cảm ứng, chuột, bàn phím và trong các trạng thái vòng đời khác nhau.

## Tài liệu tham khảo

- [W3C Pointer Events Level 3, direct manipulation](https://www.w3.org/TR/pointerevents3/#declaring-direct-manipulation-behavior): tra thuật toán xét touch-action, phạm vi tổ tiên và thời điểm chính sách có hiệu lực.
- [MDN: touch-action](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/touch-action): tra các giá trị CSS và ảnh hưởng tới pan, zoom, khả năng đọc.
- [MDN: pointercancel](https://developer.mozilla.org/en-US/docs/Web/API/Element/pointercancel_event): đọc nhánh hủy chuỗi pointer, không suy hủy đồng nghĩa hoàn thành.
- [W3C CSS Overscroll Behavior](https://www.w3.org/TR/css-overscroll-1/): đối chiếu hành vi ở biên và scroll chaining theo trục.
- [MDN: scroll-snap-type](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/scroll-snap-type): phân biệt proximity với mandatory.
- [MDN: scrollLeft](https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollLeft) và [scrollTo](https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollTo): tra số đo, phạm vi mô hình LTR và lệnh cuộn dùng trong demo.
- [MDN: addEventListener, passive](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener#using_passive_listeners): hiểu đúng cam kết không hủy mặc định.
- [MDN: Document scroll](https://developer.mozilla.org/en-US/docs/Web/API/Document/scroll_event#scroll_event_throttling): tránh gọi gộp frame là throttle theo thời gian.
- [MDN: ResizeObserver](https://developer.mozilla.org/en-US/docs/Web/API/ResizeObserver): quan sát kích thước vùng và kết thúc quan sát.
- [MDN: prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion): chọn nhánh bớt chuyển động không thiết yếu.
- [WAI: Resize Text](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html) và [Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html): thiết kế nội dung đọc được khi tăng cỡ và đường thao tác không cần kéo.
