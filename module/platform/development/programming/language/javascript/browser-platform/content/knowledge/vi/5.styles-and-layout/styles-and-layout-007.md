# Theo dõi media query với matchMedia

> **Trọng tâm:** Dùng `matchMedia()` để đọc điều kiện môi trường hiện hành và theo dõi lúc kết quả khớp thay đổi, không thay nó cho phép đo phần tử hay suy đoán thiết bị. **Nguyên tắc cốt lõi:** Kết xuất ngay khi khởi tạo, giữ lựa chọn của người học độc lập với query và gỡ đúng các listener khi instance kết thúc.

## Mục tiêu học tập

- Phân biệt bố cục do CSS xử lý với hành vi JavaScript thật sự cần một media query.
- Đọc `matches`, giải thích giới hạn của `media` và nhận diện boolean chụp tại một thời điểm.
- Kết hợp lượt render ban đầu với sự kiện `change` mà không coi sự kiện này là mọi lần resize.
- Thiết kế trạng thái mở rộng riêng và đọc tùy chọn giảm chuyển động tại lúc thực hiện hành động.
- Kiểm chứng vòng mount–dispose, xử lý API/markup thiếu và ngăn callback cũ ghi nhầm cây DOM.

Một trang học có thể xếp thẻ thành hai cột khi có đủ chỗ, rút gọn danh sách trong cửa sổ hẹp và tránh yêu cầu cuộn có chuyển động khi người học đã chọn giảm chuyển động. Ba nhu cầu ấy không nhất thiết dùng cùng một cơ chế: CSS quyết định cách trình bày; JavaScript chỉ cần biết điều kiện môi trường khi điều kiện đó làm thay đổi hành vi của tính năng.

`matchMedia()` nối một biểu thức media query với mã JavaScript của tài liệu. Bài này tập trung vào cách đọc trạng thái ban đầu, phản ứng khi điều kiện đổi, phối hợp với lựa chọn riêng của người dùng và kết thúc đăng ký khi thành phần không còn được sử dụng. Nó không dùng media query để đo chính xác một card, nhận diện tên thiết bị hay kết luận về khả năng của người học.

## 1. Chọn điều kiện và hành vi trước khi đăng ký

Hãy viết một hợp đồng có thể đối chiếu trước khi gọi API:

| Câu hỏi | Ví dụ của trang học | Nơi nên xử lý |
| --- | --- | --- |
| Chỉ đổi cách xếp các thẻ? | Một cột hoặc hai cột | CSS `@media`; không cần listener JavaScript chỉ để gán lại chiều rộng |
| Chọn số mục xem nhanh? | Hẹp hiện ba mục, có nút mở đủ; rộng hiện sáu | JavaScript có thể đọc media query rồi kết xuất theo chính sách của tính năng |
| Đo chiều rộng thực của một card? | Card nằm trong sidebar chỉ rộng 280 px dù viewport lớn | API đo hoặc theo dõi kích thước phần tử; không dùng query chiều rộng viewport thay cho card |
| Chọn hiệu ứng theo tùy chọn giảm chuyển động? | Nút điều hướng yêu cầu cuộn ngay thay vì cuộn mượt | Đọc đúng preference; không suy preference từ kích thước cửa sổ |
| Chọn nút có dùng được bằng bàn phím không? | Mọi người học phải thao tác được | Thiết kế điều khiển gốc và kiểm thử bàn phím; không khóa theo query chuột |

Phần quan trọng là **hành vi đích**. Nếu chỉ muốn sửa `display`, CSS thường đủ. Nếu cần giữ một lựa chọn mở rộng của người học trong khi đổi chế độ xem, tính năng cần một model nhỏ; media query chỉ là một đầu vào của model đó.

Trong ví dụ ở phần 5, `wide` có nghĩa duy nhất là query `(min-width: 48rem)` đang khớp. Tên này không có nghĩa máy để bàn, màn hình tốt, có chuột hay người dùng có khả năng đọc một lượng nội dung nhất định. Hai máy khác nhau có thể cùng cho `wide: true`; một máy có thể đổi kết quả khi thay kích thước cửa sổ.

## 2. Đọc hiện tại và theo dõi về sau là hai bước riêng

Một lượt đọc tối thiểu:

```js
const query = window.matchMedia("(min-width: 48rem)");
const wideAtThisRead = query.matches;

console.log({ media: query.media, wideAtThisRead });
```

Kết quả là `MediaQueryList`, không phải boolean. `matches` cho kết quả của điều kiện; `media` biểu diễn danh sách query của đối tượng. Biến `wideAtThisRead` giữ boolean đã đọc, không tự đổi khi cửa sổ đổi. Giữ `const query` cũng không đóng băng trạng thái của đối tượng. [CSSOM View định nghĩa `matchMedia` và `MediaQueryList`](https://drafts.csswg.org/cssom-view/#the-mediaquerylist-interface).

Để giao diện đúng ngay khi khởi tạo **và** được cập nhật về sau, cần cả lượt kết xuất đầu tiên lẫn đăng ký thay đổi:

```js
const wideQuery = window.matchMedia("(min-width: 48rem)");
const result = document.querySelector("#query-result");

if (!(result instanceof HTMLParagraphElement)) {
  throw new Error("Thiếu p#query-result của bản thử nghiệm.");
}

function showCurrentState() {
  result.textContent = wideQuery.matches
    ? "Điều kiện khung rộng đang khớp."
    : "Điều kiện khung rộng chưa khớp.";
}

wideQuery.addEventListener("change", showCurrentState);
showCurrentState();

// Khi chủ sở hữu của đoạn thử nghiệm kết thúc:
// wideQuery.removeEventListener("change", showCurrentState);
```

Không chờ sự kiện đầu tiên để viết nội dung ban đầu. Một trang mở sẵn ở khung rộng có thể không đổi điều kiện trong cả phiên. Ngược lại, chỉ gọi `showCurrentState()` một lần sẽ bỏ phần theo dõi.

Sự kiện `change` theo **kết quả khớp**, không theo mọi pixel đã thay đổi. Với query trên, đổi viewport từ một bề rộng đang khớp sang một bề rộng khác vẫn khớp không tạo một thông báo chỉ vì số đo thay đổi. Nó cũng không phải sự kiện riêng của kích thước phần tử. Nếu cần tọa độ liên tục cho một thao tác kéo, đừng dùng số lần `change` như luồng tọa độ. [Tài liệu sự kiện của Mozilla](https://developer.mozilla.org/en-US/docs/Web/API/MediaQueryList/change_event) mô tả cách đăng ký trên chính `MediaQueryList`.

Có thể dùng `event.matches` để xử lý query gây sự kiện. Khi có nhiều query và cần kết xuất một trạng thái tổng hợp, đọc lại các `matches` hiện hành trong một hàm render chung thường làm hợp đồng dễ nhìn hơn. Số lượt render không phải chỉ số hiệu năng của trình duyệt, cũng không bảo đảm mọi trạng thái trung gian đều phải trở thành một khung hình được vẽ.

## 3. Query là một ngôn ngữ có phạm vi, không phải phép đo thiết bị

### Viết đúng loại biểu thức

Các chuỗi dưới đây có những ý nghĩa khác nhau:

```js
const atLeast = matchMedia("(min-width: 48rem)");
const exactly = matchMedia("(width: 768px)");
const printMode = matchMedia("print");
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
```

`min-width` là điều kiện từ ngưỡng trở lên, còn `width: 768px` hỏi đúng một giá trị. `print` hỏi loại môi trường xuất. Trong bối cảnh màn hình thông thường, query `width` không hỏi bề rộng vật lý của thiết bị hay chiều rộng riêng của Element. [Media Queries mô tả đặc trưng viewport và kiểu biểu thức](https://www.w3.org/TR/mediaqueries-4/).

Đặt cùng điều kiện trong CSS và JavaScript khi hai bên phải cùng chuyển chế độ. Đừng thay `48rem` ở CSS bằng một số pixel tùy đoán trong mã. Đơn vị tương đối trong media query có quy tắc riêng của media queries; không lấy `font-size` đã gán cho một card hay cho root rồi kết luận ngưỡng chắc chắn đã đổi theo nó. Khi hệ thống có nhiều điểm ngắt, nên có quy trình sinh hoặc đối chiếu các khai báo thay vì chép tay không kiểm soát.

### Đọc `false` đúng mức

`matches === false` chỉ nói điều kiện không khớp trong lượt đọc. Nó không tự phân biệt:

- Query hợp lệ nhưng môi trường hiện tại không đáp ứng.
- Một media feature hoặc giá trị không được môi trường hỗ trợ.
- Chuỗi bị viết sai nên không biểu đạt điều kiện mà tác giả muốn hỏi.

Không dùng `try/catch` quanh `matchMedia()` như bộ xác nhận ngữ pháp đầy đủ. Cơ chế phân tích media query có quy tắc xử lý lỗi; một chuỗi sai có thể cho một query không khớp thay vì tạo exception theo cách tác giả mong đợi. Hãy giữ query cố định, kiểm tra nó độc lập trong CSS/DevTools và đọc `media` để hỗ trợ chẩn đoán. Đừng dùng so sánh chuỗi serialize với chính chuỗi nhập làm một bộ kiểm tra hỗ trợ tổng quát.

Nếu đã biết cần kiểm tra một API, kiểm tra đúng API ấy. `matchMedia` tồn tại không chứng minh mọi tính năng mới trong ngữ pháp query đều được triển khai. Tương tự, việc query hover đang khớp không chứng minh một lần thao tác cảm ứng hoặc bàn phím sẽ không xảy ra.

### Gắn với đúng tài liệu

Gọi qua `Window` của tài liệu mà thành phần thuộc về. Trong một iframe, đừng mặc nhiên dùng kết quả query của cửa sổ cha cho một widget nằm trong khung con. Trang thử nghiệm có thể được mở trong tab riêng hoặc nhúng vào một vùng hẹp, và bằng chứng cần ghi gồm URL, execution context và query thực tế.

`matchMedia` không cấp quyền truy cập chéo nguồn và không thay đổi ranh giới same-origin. Bài này chỉ thao tác trên tài liệu hiện hành mà mã sở hữu.

## 4. Giữ lựa chọn của người học tách khỏi điều kiện môi trường

Một lỗi thiết kế thường gặp là coi giá trị môi trường như trạng thái ứng dụng duy nhất. Ví dụ, cứ đổi query chiều rộng thì đặt lại toàn bộ danh sách và quên rằng người học vừa bấm “Hiện đủ”. Hãy tách hai biến:

```js
function visibleCount({ wide, expandedByUser }, total) {
  return wide || expandedByUser ? total : Math.min(3, total);
}
```

Chính sách của hàm này là dữ kiện của ứng dụng, không phải điều browser tự làm:

| Query rộng | Người học đã chọn mở đủ trong khung hẹp | Số mục được hiển thị |
| --- | --- | --- |
| Không | Không | Tối đa ba |
| Không | Có | Toàn bộ |
| Có | Không | Toàn bộ |
| Có | Có | Toàn bộ |

Khi từ rộng trở lại hẹp, ứng dụng vẫn dùng lựa chọn `expandedByUser` trước đó. Dữ liệu không bị xóa và node không cần bị dựng lại. Một sản phẩm khác có thể chọn chính sách khác, nhưng phải nêu và kiểm thử rõ chứ không để handler vô tình quyết định hộ.

Sơ đồ dưới đây tách đường dữ liệu của query khỏi đường lựa chọn của người học. Cả hai đi qua một quy tắc render; nhánh kết thúc thu hồi quyền ghi trước khi một sự kiện muộn có thể chạy:

```mermaid
flowchart TD
  A["Mount: xác nhận root và API"] --> B["Tạo hai MediaQueryList"]
  B --> C["Đăng ký listener có cleanup"]
  C -->|Lượt đầu| D["Render chung: đọc matches hiện hành"]
  D --> E{"wide hoặc expandedByUser?"}
  E -->|Có| F["Hiện đủ sáu node cũ"]
  E -->|Không| G["Hiện ba node đầu"]
  C --> H["Query đổi kết quả"]
  H --> I["Giữ nguyên lựa chọn người học"]
  I --> D
  C --> J["Người học bấm mở hoặc thu gọn khi hẹp"]
  J --> K["Đảo expandedByUser"]
  K --> D
  C --> L["Dispose: bỏ quyền ghi và gỡ listener"]
  L --> M["Trả đủ sáu mục nếu vẫn sở hữu cây"]
```

Tùy chọn hệ thống cũng không phải lựa chọn riêng của một trang. Chẳng hạn, nếu sau này có bộ chọn theme, hãy lưu rõ giá trị `auto`, `light` hoặc `dark`; chỉ dùng query màu khi model đang ở `auto`. Đừng ghi `dark` vào model mỗi khi hệ thống đổi màu, vì thao tác đó làm mất ý nghĩa “theo hệ thống”.

Với `prefers-reduced-motion`, kết quả là tín hiệu để giảm chuyển động không thiết yếu; không dùng nó để suy đoán tình trạng sức khỏe, tự ẩn kiến thức hay gửi một nhãn cá nhân ra dịch vụ khác. Trạng thái không khớp không phải yêu cầu “hãy thêm thật nhiều chuyển động”. [Media Queries Level 5 định nghĩa preference này](https://drafts.csswg.org/mediaqueries-5/#prefers-reduced-motion). Ví dụ sau chỉ chọn một yêu cầu cuộn cho hành động rõ ràng của người dùng.

## 5. Sản phẩm mẫu: bảng xem nhanh có vòng đời theo dõi rõ ràng

### Hợp đồng và điều kiện thử

Tạo **hai tệp** bên dưới trong một thư mục học tập riêng và phục vụ qua máy chủ HTTP tĩnh của môi trường phát triển. Không cần thư viện, API, tài khoản hoặc lưu trữ. Dữ liệu cố định gồm sáu bài theo đúng thứ tự DOM:

1. Cây DOM.
2. Truy vấn.
3. Sự kiện.
4. Biểu mẫu.
5. Fetch.
6. Kiểm thử.

Khi chưa theo dõi, cả sáu bài vẫn có sẵn. Lúc mount thành công, khung hẹp hiện ba; khung rộng hiện đủ sáu. Nút mở rộng chỉ điều khiển danh sách ở khung hẹp. Nó không xóa bài hay thay dữ liệu. Nút “Đến ghi nhớ” đọc preference giảm chuyển động **tại lúc bấm**, không dùng một boolean đã chụp từ lúc tải trang.

Vỏ trang giữ hai nút bật/dừng. Dừng phải gỡ các listener media, bỏ quyền ghi của instance cũ và trả danh sách về đủ sáu mục. Bật lại tạo một instance mới với lựa chọn mở rộng ban đầu là false. Không có cam kết giữ lựa chọn qua việc tải lại hoặc qua một lần dừng có chủ đích.

### Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bảng theo dõi media query</title>
  <style>
    :root {
      color-scheme: light dark;
      font: 1rem/1.5 system-ui, sans-serif;
      scroll-behavior: auto;
    }
    body { margin: 0; }
    main { max-width: 64rem; margin: auto; padding: 1rem; }
    button { font: inherit; padding: .5rem .75rem; }
    .controls { display: flex; flex-wrap: wrap; gap: .5rem; }
    .lesson-list {
      display: grid;
      grid-template-columns: 1fr;
      gap: .75rem;
      padding: 0;
      list-style: none;
    }
    .lesson-list > li {
      border: 1px solid currentColor;
      border-radius: .5rem;
      padding: .75rem;
    }
    .lesson-list > li[hidden] { display: none; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; }
    .practice-space { min-height: 55vh; }
    #reminder { scroll-margin-block-start: 1rem; }
    @media (min-width: 48rem) {
      .lesson-list { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main>
    <h1>Theo dõi điều kiện, không đoán thiết bị</h1>
    <div class="controls">
      <button id="start-watch" type="button">Bật theo dõi</button>
      <button id="stop-watch" type="button" disabled>Dừng theo dõi</button>
    </div>

    <section id="media-board" aria-labelledby="board-title">
      <h2 id="board-title">Sáu bài xem nhanh</h2>
      <p data-role="status" role="status">Chưa theo dõi; đang hiện đủ sáu bài.</p>
      <div class="controls">
        <button data-role="more" type="button" aria-controls="lesson-list"
                aria-expanded="true" disabled>Hiện đủ sáu bài</button>
        <button data-role="jump" type="button" disabled>Đến ghi nhớ</button>
        <button data-role="read" type="button" disabled>Đọc lại trạng thái</button>
      </div>
      <ul id="lesson-list" class="lesson-list">
        <li>Cây DOM</li>
        <li>Truy vấn</li>
        <li>Sự kiện</li>
        <li>Biểu mẫu</li>
        <li>Fetch</li>
        <li>Kiểm thử</li>
      </ul>
      <pre data-role="report" aria-label="Bản chụp trạng thái"></pre>
      <div class="practice-space" aria-hidden="true"></div>
      <section id="reminder" aria-labelledby="reminder-title">
        <h3 id="reminder-title">Ghi nhớ</h3>
        <p>Điều kiện môi trường, lựa chọn người học và kết quả hiển thị là ba dữ kiện riêng.</p>
      </section>
    </section>
  </main>
</body>
</html>
```

CSS tự xử lý số cột và màu control theo môi trường. Nó không đợi một sự kiện JavaScript để làm responsive. Danh sách dùng `hidden` để không trình bày những mục ngoài bản xem nhanh; khi mở rộng, những node ấy vẫn là chính các node cũ. Khoảng trống trong demo chỉ giúp quan sát việc cuộn trong cửa sổ có chiều cao phù hợp.

### Tệp `app.js`

```js
"use strict";

const MEDIA = Object.freeze({
  wide: "(min-width: 48rem)",
  reduceMotion: "(prefers-reduced-motion: reduce)",
});

function mountMediaBoard(root, view) {
  const doc = root?.ownerDocument;
  if (!doc || doc.defaultView !== view || !root.isConnected) {
    throw new Error("Root phải thuộc tài liệu đang hiển thị của view.");
  }
  if (typeof view.matchMedia !== "function") {
    throw new Error("Môi trường thử không có matchMedia.");
  }

  function one(selector, tag) {
    const found = root.querySelectorAll(selector);
    if (found.length !== 1 || found[0].localName !== tag) {
      throw new Error(`Cần đúng một ${tag} tại ${selector}.`);
    }
    return found[0];
  }

  const refs = {
    status: one('[data-role="status"]', "p"),
    more: one('[data-role="more"]', "button"),
    jump: one('[data-role="jump"]', "button"),
    read: one('[data-role="read"]', "button"),
    report: one('[data-role="report"]', "pre"),
    list: one("#lesson-list", "ul"),
    reminder: one("#reminder", "section"),
  };
  const items = Array.from(refs.list.children);
  if (items.length !== 6 || items.some((item) => item.localName !== "li")) {
    throw new Error("Demo yêu cầu đúng sáu li trực tiếp.");
  }

  const queries = {
    wide: view.matchMedia(MEDIA.wide),
    reduceMotion: view.matchMedia(MEDIA.reduceMotion),
  };
  for (const query of Object.values(queries)) {
    if (
      !query || typeof query.matches !== "boolean" ||
      typeof query.addEventListener !== "function" ||
      typeof query.removeEventListener !== "function"
    ) {
      throw new Error("Demo yêu cầu MediaQueryList với EventTarget hiện hành.");
    }
  }

  let active = true;
  let expandedByUser = false;
  let changeCount = 0;
  const remove = [];

  function ownsCurrentTree() {
    return active && root.isConnected &&
      doc.getElementById("media-board") === root &&
      Object.values(refs).every((node) => root.contains(node)) &&
      items.every((item) => item.parentElement === refs.list);
  }

  function readState() {
    return {
      wide: queries.wide.matches,
      reduceMotion: queries.reduceMotion.matches,
      expandedByUser,
    };
  }

  function render(reason) {
    if (!ownsCurrentTree()) return;
    const state = readState();
    const showAll = state.wide || state.expandedByUser;
    items.forEach((item, index) => { item.hidden = !showAll && index >= 3; });
    refs.more.disabled = state.wide;
    refs.more.setAttribute("aria-expanded", String(showAll));
    refs.more.textContent = state.wide
      ? "Khung rộng: đang hiện đủ sáu bài"
      : showAll ? "Thu gọn còn ba bài" : "Hiện đủ sáu bài";
    refs.jump.disabled = false;
    refs.read.disabled = false;
    refs.status.textContent = showAll ? "Đang hiện sáu bài." : "Đang hiện ba trong sáu bài.";
    refs.report.textContent = JSON.stringify({
      reason,
      ...state,
      visibleCount: items.filter((item) => !item.hidden).length,
      changeCount,
      media: {
        wide: queries.wide.media,
        reduceMotion: queries.reduceMotion.media,
      },
    }, null, 2);
  }

  function subscribe(target, type, handler) {
    target.addEventListener(type, handler);
    remove.push(() => target.removeEventListener(type, handler));
  }

  function onMediaChange() {
    if (!ownsCurrentTree()) return;
    changeCount += 1;
    render("media-change");
  }

  function onMore() {
    if (!ownsCurrentTree() || queries.wide.matches) return;
    expandedByUser = !expandedByUser;
    render("user-toggle");
  }

  function onJump() {
    if (!ownsCurrentTree()) return;
    if (typeof refs.reminder.scrollIntoView !== "function") {
      refs.status.textContent = "Môi trường thử chưa hỗ trợ thao tác cuộn này.";
      return;
    }
    const behavior = queries.reduceMotion.matches ? "instant" : "smooth";
    refs.reminder.scrollIntoView({ behavior, block: "start" });
    refs.status.textContent = behavior === "instant"
      ? "Đã yêu cầu đến ghi nhớ không có chuyển động cuộn."
      : "Đã yêu cầu cuộn đến ghi nhớ; cách hiển thị còn theo trình duyệt.";
  }

  function onRead() { render("manual-read"); }

  function dispose() {
    if (!active) return;
    const canRestore = ownsCurrentTree();
    active = false;
    for (const release of remove.splice(0).reverse()) release();
    if (!canRestore) return;
    items.forEach((item) => { item.hidden = false; });
    refs.more.disabled = true;
    refs.more.setAttribute("aria-expanded", "true");
    refs.more.textContent = "Hiện đủ sáu bài";
    refs.jump.disabled = true;
    refs.read.disabled = true;
    refs.status.textContent = "Đã dừng theo dõi; đang hiện đủ sáu bài.";
    refs.report.textContent = "Không còn listener của instance này.";
  }

  try {
    subscribe(queries.wide, "change", onMediaChange);
    subscribe(queries.reduceMotion, "change", onMediaChange);
    subscribe(refs.more, "click", onMore);
    subscribe(refs.jump, "click", onJump);
    subscribe(refs.read, "click", onRead);
    render("initial");
  } catch (error) {
    dispose();
    throw error;
  }

  return Object.freeze({ dispose });
}

const root = document.getElementById("media-board");
const start = document.getElementById("start-watch");
const stop = document.getElementById("stop-watch");

if (
  !(root instanceof HTMLElement) ||
  !(start instanceof HTMLButtonElement) ||
  !(stop instanceof HTMLButtonElement)
) {
  throw new Error("Vỏ trang không đủ các điểm vào bắt buộc.");
}

let instance = null;

function startWatching() {
  if (instance) return;
  try {
    instance = mountMediaBoard(root, window);
    start.disabled = true;
    stop.disabled = false;
  } catch (error) {
    console.error("Không khởi tạo được bảng media query:", error);
    start.disabled = false;
    stop.disabled = true;
  }
}

function stopWatching() {
  if (!instance) return;
  instance.dispose();
  instance = null;
  start.disabled = false;
  stop.disabled = true;
}

// Hai đăng ký này thuộc vỏ của trang độc lập, không thuộc một lượt mount bảng.
start.addEventListener("click", startWatching);
stop.addEventListener("click", stopWatching);
startWatching();
```

### Đối chiếu đầu ra của từng lượt

1. Mở trang trong viewport hẹp hơn ngưỡng. Báo cáo ban đầu có `reason: "initial"`, `wide: false`, `expandedByUser: false`, `visibleCount: 3`. Không cần đổi kích thước để có kết quả đầu tiên.
2. Bấm “Hiện đủ sáu bài”. Sáu li hiện ra; `expandedByUser: true`. Ghi lại một node của bài Fetch rồi đổi kích thước: nó vẫn là đối tượng cũ, không được tạo lại bằng `innerHTML`.
3. Chuyển sang khung rộng. CSS xếp hai cột; query `wide` khớp. Nút mở rộng bị khóa vì rộng luôn hiện đủ, nhưng lựa chọn mở rộng không bị ghi đè thành false.
4. Trở lại hẹp. Nếu đã mở đủ ở bước 2, cả sáu vẫn hiện. Bấm thu gọn để trả về ba. Đây là kết quả của bảng chính sách ở phần 4.
5. Đổi chế độ mô phỏng `prefers-reduced-motion` bằng công cụ của trình duyệt. Bấm “Đến ghi nhớ” cho từng trạng thái. Báo cáo đọc lại phải cho đúng boolean; yêu cầu cuộn được chọn tại lần bấm hiện hành. Kiểm tra chuyển động thực trong trình duyệt, không chỉ đọc thông báo.
6. Bấm “Dừng theo dõi”. Cả sáu bài hiện; các nút trong bảng bị khóa. Đổi media query rồi quan sát: báo cáo dừng không được cập nhật bởi instance cũ. Bấm bật lại: một instance mới khởi tạo đúng môi trường đang có.

Không có số `innerWidth` trong báo cáo vì bài thử cần điều kiện khớp, không cần lập lại phép tính ngưỡng bằng một nguồn số đo khác. `changeCount` là số callback media mà instance đã xử lý, không phải số lần cửa sổ resize, số frame hay số lần hệ điều hành thay preference.

### Vì sao tổ chức như vậy?

- **Một nơi chọn số mục.** `render()` chỉ dùng hai đầu vào đã gọi tên và ghi `hidden` của đúng sáu node; CSS vẫn sở hữu số cột.
- **Query không ghi đè ý định.** `onMediaChange()` không đặt lại `expandedByUser`. `onMore()` không được tự đảo lựa chọn khi query rộng đang khớp, kể cả khi test harness gọi callback của một nút disabled.
- **Đọc cả trạng thái ở điểm cần dùng.** Một lượt đổi giảm chuyển động không cần rebuild bảng; `onJump()` đọc `queries.reduceMotion.matches` khi người học chủ động yêu cầu.
- **Đăng ký và kết thúc đi thành cặp.** Danh sách `remove` giữ đúng target, type và callback của chính lượt mount. Dispose lặp không gỡ listener của vỏ trang hoặc của instance khác.
- **Không tìm root mới bằng một ID cũ rồi ghi tiếp.** Guard xác nhận tài liệu vẫn quản lý đúng root và các node còn thuộc nó. Nếu một phần khác thay cây, callback cũ không được tự chiếm cây mới.

### Hai nhánh lỗi cần thử riêng

Trong một bản sao HTML, đổi `data-role="report"` thành `wrong-report`, rồi tải lại. Console phải báo thiếu vị trí bắt buộc. Sáu bài gốc vẫn có; nút bật của vỏ trang không được báo bảng đã hoạt động. Sửa markup rồi tải lại, không sửa bằng cách đợi thêm một `resize` hay tự bỏ qua báo cáo bắt buộc.

Với test harness, truyền một view không có `matchMedia` hoặc một MQL không có `addEventListener`. Mount phải bị từ chối trước khi đăng ký các nút của bảng. Demo cố ý yêu cầu API hiện hành. Trong một sản phẩm cần hỗ trợ môi trường cũ, hãy có adapter đã kiểm thử và gỡ đúng nhánh đã đăng ký; không gắn cả `addListener` lẫn `addEventListener` cho cùng một callback. [Mozilla đánh dấu `addListener()` là API cũ không nên dùng trong mã mới](https://developer.mozilla.org/en-US/docs/Web/API/MediaQueryList/addListener).

## 6. Thời điểm, cleanup và những giới hạn không nên hứa quá

### Không biến mỗi lần render thành một lần đăng ký

Mỗi lời gọi `matchMedia()` tạo một đối tượng query mới. Đăng ký trong render mà không kết thúc đối tượng trước sẽ làm khó xác định ai sở hữu callback. Tạo query tại mount, giữ nó và sử dụng lại; dọn khi instance kết thúc. Đây là cách tổ chức tài nguyên của ví dụ, không phải yêu cầu rằng toàn ứng dụng chỉ được có một MQL cho một chuỗi.

Không gỡ bằng một hàm mũi tên mới có cùng nội dung. Đăng ký và gỡ phải dùng cùng callback đã giữ. Với framework, đặt bước đăng ký trong hook vòng đời phù hợp và trả cleanup theo hợp đồng của framework; không chạy lại vô điều kiện mỗi lần dữ liệu render đổi.

### Không quy `change` thành tín hiệu cho mọi nguồn bố cục

Một vùng cha nhỏ đi do sidebar mở, nhưng viewport không đổi, có thể không làm query chiều rộng của trang đổi kết quả. Nếu hành vi thật sự phụ thuộc chiều rộng của chính vùng đó, hãy xem xét container query cho trình bày hoặc ResizeObserver cho công việc JavaScript cần kích thước. Hãy đặt tên điều kiện là `wideViewport` nếu cần nhắc rõ phạm vi, không đặt `wideCard` khi chưa đo card.

Thay đổi preference có thể đến mà không có một lần kéo cửa sổ. Ngược lại, một phép kéo trong cùng phía của ngưỡng có thể không tạo `change`. Lập test theo **đổi kết quả điều kiện**, thay vì kỳ vọng số callback luôn bằng số thao tác người kiểm thử đã thực hiện.

### Sự kiện không tự cấp tính đúng cho toàn tính năng

Callback chạy thành công chỉ chứng minh mã đã được gọi. Nó chưa chứng minh stylesheet tải đúng, breakpoint CSS đang giống JavaScript, nút nhận focus đúng, số dòng thật sự đọc được hay cuộn mượt được trình duyệt thể hiện như mong muốn. Cần đối chiếu cả DOM, Styles, viewport, mô phỏng preference và thao tác bàn phím.

Demo không lưu preference người học ra ngoài, không gửi các media feature làm dấu vết thiết bị và không theo dõi toàn bộ môi trường. Giữ số query đúng nhu cầu chức năng. Một kết quả boolean không phải hồ sơ nhận diện máy hay người.

## Lỗi thường gặp và cách sửa

Khi báo “matchMedia không chạy”, ghi đủ năm dữ kiện: query nguyên vẹn, `media`, `matches` tại lúc đọc, tài liệu đang chạy và vòng đời instance. Sau đó mới chọn phép đối chiếu:

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa và bằng chứng đối chiếu |
| --- | --- | --- |
| Nội dung chỉ đúng sau lần resize đầu tiên | Chỉ đăng ký `change`, không render lúc mount; trạng thái đã khớp khi tải không tự tạo sự kiện ban đầu. | Gọi `render("initial")` sau đăng ký. Mở sẵn ở mỗi phía ngưỡng, không kéo cửa sổ, đối chiếu số mục và báo cáo. |
| Kéo liên tục nhưng cho rằng listener bị hỏng | Hai bề rộng đều cho cùng boolean; `change` không phải luồng tọa độ resize. | Ghi `matches` trước/sau và thử qua hai phía ngưỡng. Nếu cần kích thước phần tử, chọn API theo dõi phần tử thay vì đếm callback media. |
| CSS hai cột mà JavaScript vẫn rút gọn | Chép hai ngưỡng khác nhau, tự đổi `rem` sang pixel hoặc dùng Window của tài liệu khác; hai bên không hỏi cùng điều kiện. | So `@media` trong Styles với hằng `MEDIA`, dùng đúng `ownerDocument.defaultView` và kiểm tra execution context của khung nhúng. |
| Đổi giảm chuyển động nhưng nút vẫn yêu cầu cuộn mượt | Dùng boolean chụp lúc mount hoặc suy preference từ độ rộng; hành động không theo trạng thái hiện hành. | Tạo query preference riêng; đọc `.matches` trong `onJump()`. Mô phỏng `reduce` sau mount, rồi kiểm tra yêu cầu `behavior: "instant"` và chuyển động thực. |
| Một điều kiện gây nhiều cập nhật sau vài vòng bật/dừng | Mỗi render/mount đăng ký thêm hoặc cleanup tạo callback mới; listener cũ giữ tài nguyên và có thể ghi dữ liệu lỗi thời. | Giữ đúng target, type, callback và capture tương ứng. Bật/dừng ba vòng trong harness, xác nhận mỗi lượt có hai listener media khi hoạt động và không còn listener media của nó sau dispose. |
| Sau thay root, mã còn sửa cây cũ | Không kết thúc instance hoặc không xác nhận quyền sở hữu; callback giữ tham chiếu đến node đã rời giao diện. | Dispose trước khi thay cây; thêm guard cho callback muộn. Thay root rồi gọi callback cũ trong harness: cả cây cũ lẫn cây mới không được bị nó ghi. |
| Thấy `false` rồi kết luận thiết bị không hỗ trợ API | `false` là kết quả khớp, không phải phép kiểm tra hỗ trợ; sai ngữ pháp, sai phạm vi và điều kiện hợp lệ chưa khớp có thể cùng cho false. | Kiểm tra API riêng, đọc `media` để chẩn đoán và thử query cố định trong đúng tài liệu. Không dùng `try/catch` hay một lần so chuỗi serialize làm bộ xác nhận ngữ pháp/hỗ trợ tổng quát. |

Nếu dùng một breakpoint bằng `rem`, đừng giả định ngưỡng ở mọi trình duyệt và mọi cấu hình người dùng là cùng một số pixel mà bạn đã nhẩm. Nếu trình duyệt có mô phỏng thiết bị hoặc DevTools dock làm viewport nhỏ hơn, ghi cấu hình thử. Không dùng tên model điện thoại trong công cụ để thay cho bằng chứng query.

## Bài thực hành

Các ca dưới đây dùng bản sao mới hoặc tải lại trang gốc trước mỗi lần. Không sửa website đang làm việc và không cần đổi preference thật của hệ điều hành nếu công cụ mô phỏng của trình duyệt đã đáp ứng mục tiêu thử.

1. **Khởi tạo không đợi sự kiện.** Dữ kiện: sáu mục, `expandedByUser: false`, hai lần mount độc lập với `wide` lần lượt false và true; chưa phát `change`. Nộp hai snapshot gồm `reason`, `wide`, `expandedByUser`, `visibleCount`, cùng một câu giải thích vì sao không đợi resize.
2. **Lựa chọn còn hay mất.** Dữ kiện: mount hẹp, người học mở đủ, chuyển rộng, trở lại hẹp; preference chuyển động giữ nguyên. Nộp ba bộ `(wide, expandedByUser, visibleCount)` từ sau lần bấm và chứng minh node Fetch không đổi danh tính. Làm một lượt độc lập không bấm mở đủ, chỉ chuyển rộng rồi hẹp; nêu kết quả cuối.
3. **Một bên ngưỡng.** Dữ kiện: harness khởi tạo `wide: false`, `changeCount: 0`; sau đó cập nhật theo chuỗi false, false, true, true, false. Harness chỉ phát một `change` khi boolean khác giá trị ngay trước đó, và hoàn tất callback trước bước tiếp; query preference không đổi. Nộp số callback sau mỗi bước, tổng cuối và số mục cuối. Giải thích vì sao kết quả harness này không phải công thức đếm mọi cử chỉ resize trong trình duyệt.
4. **Preference đổi muộn và API thiếu.** Dữ kiện: mount với `reduceMotion: false`, sau đó đổi thành true trước khi bấm “Đến ghi nhớ”; spy ghi tham số gọi `scrollIntoView`. Nộp tham số mong đợi và nơi đọc boolean. Ở một fixture độc lập, bỏ phương thức `scrollIntoView`; nêu thông báo phải xuất hiện và điều gì không được báo thành công.
5. **Tài nguyên kết thúc.** Dữ kiện: harness đếm listener của hai MQL, ba nút trong bảng và hai nút vỏ trang; mỗi lượt chỉ mount một instance. Thực hiện ba vòng bật/dừng, giữ root nguyên vẹn, kết thúc trong khung hẹp; sau mỗi dừng đổi query. Nộp số listener từng nhóm khi đang hoạt động và đã dừng, trạng thái sáu mục/báo cáo sau dừng, rồi kết quả bật mới khi `wide: false`. Thêm hai ca độc lập: sai `data-role="report"` và thiếu `matchMedia`; xác nhận không đăng ký listener của bảng và không báo mount thành công.

<details>
<summary>Đáp án gợi ý bài thực hành 1–5</summary>

1. Hai snapshot lần lượt là `("initial", false, false, 3)` và `("initial", true, false, 6)` theo thứ tự trường của đề. `render("initial")` chủ động đọc trạng thái hiện hành; đăng ký listener không hứa tự gọi callback ngay khi đăng ký.
2. Ba bộ là `(false, true, 6)`, `(true, true, 6)`, `(false, true, 6)`. Handler media không sửa lựa chọn, còn việc dùng `hidden` giữ nguyên node Fetch: tham chiếu lưu trước và sau bằng nhau với `===`. Lượt không bấm mở đủ kết thúc ở `(false, false, 3)`; chế độ rộng tạm thời không phải một lựa chọn mở của người học.
3. Số callback lũy kế sau năm bước là `0, 0, 1, 1, 2`; cuối cùng `changeCount: 2`, `visibleCount: 3`. Chỉ hai bước đảo boolean phát sự kiện theo hợp đồng harness đã cho. Trình duyệt đánh giá/report query trong vòng đời rendering của nó; các trạng thái trung gian của một chuỗi thao tác không phải lời hứa về số frame hay số callback.
4. Spy nhận `{ behavior: "instant", block: "start" }`. Phải đọc `queries.reduceMotion.matches` bên trong `onJump()`, không đọc lại một biến boolean đã chụp từ mount. Fixture thiếu phương thức hiển thị “Môi trường thử chưa hỗ trợ thao tác cuộn này.”, không gọi API cuộn và không thông báo đã yêu cầu đến ghi nhớ thành công. Với nhánh có API, spy chỉ xác nhận yêu cầu; vẫn cần kiểm tra cuộn thực trong browser.
5. Khi hoạt động có `2` listener media, `3` listener click trong bảng và `2` listener click của vỏ; sau dừng là `0, 0, 2`. Số này chỉ tính các target của fixture, không đo listener nội bộ trình duyệt. Ba vòng không tích lũy đăng ký; dừng giữ sáu mục hiện, báo cáo “Không còn listener của instance này.” không đổi theo query. Bật mới ở hẹp cho `expandedByUser: false`, ba mục và bộ đếm mới bằng 0. Sai report hoặc thiếu API đều bị từ chối trước đăng ký của bảng; vỏ còn dùng được, start không bị đánh dấu đã chạy. Một dòng log đơn lẻ không chứng minh cleanup: cần cả số đăng ký lẫn kiểm tra không ghi sau dừng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao query `(min-width: 48rem)` của trang không thể xác nhận một card trong sidebar đủ rộng?
2. `matches === false` có chứng minh query sai hoặc media feature chưa được hỗ trợ không? Cần thêm bằng chứng gì?
3. Vì sao `const mql = matchMedia(query)` có thể phản ánh trạng thái mới, còn `const matched = mql.matches` không tự cập nhật?
4. Nếu yêu cầu duy nhất là xếp danh sách một cột hoặc hai cột, tại sao không nên thêm listener chỉ để gán lại kiểu dáng?
5. Nếu sản phẩm bổ sung bộ chọn theme `auto/light/dark`, khi nào query màu hệ thống được quyền quyết định theme hiển thị? Vì sao không ghi đè lựa chọn riêng mỗi lần query đổi?
6. Khi hỗ trợ môi trường cũ, tại sao không gọi đồng thời `addListener()` và `addEventListener()`? Cleanup phải ghép những thông tin nào với lần đăng ký đã dùng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Query chiều rộng của tài liệu màn hình đánh giá viewport, không đánh giá chiều rộng riêng của card. Sidebar có thể hẹp trong viewport rộng; dùng container query cho trình bày phụ thuộc container hoặc phép đo/theo dõi phần tử khi hành vi JavaScript thực sự cần nó.
2. Không. Điều kiện hợp lệ chưa khớp, biểu thức lỗi hoặc tính năng không được nhận diện có thể cùng cho kết quả không khớp. Kiểm tra query cụ thể, `media`, ngữ pháp chuẩn, Window đang dùng và thử qua môi trường có/không đáp ứng; kiểm tra sự tồn tại API là một bước riêng.
3. `mql` giữ tham chiếu tới `MediaQueryList`; `const` cấm gán lại biến chứ không làm trạng thái đối tượng bất biến. `matched` chỉ là giá trị boolean được sao chép ở lượt đọc đó, không phải liên kết sống đến thuộc tính.
4. CSS `@media` đã sở hữu quy tắc trình bày. Thêm listener không đem lại hành vi mới nhưng tạo thêm trạng thái phải đồng bộ, chi phí cleanup và nguy cơ lệch breakpoint. Chỉ đưa query vào JavaScript khi có quyết định hành vi cần kiểm chứng.
5. Chỉ khi lựa chọn ứng dụng là `auto`; `light` và `dark` là quyết định rõ ràng của người học. Giữ hai nguồn tách nhau để đổi hệ thống không xóa lựa chọn riêng và người học có thể quay về theo hệ thống đúng nghĩa.
6. Chọn đúng một nhánh API đã kiểm tra; đăng ký cả hai không phải chiến lược tương thích rõ ràng và làm việc sở hữu/cleanup khó kiểm chứng. Với EventTarget phải ghép đúng target, loại sự kiện, cùng đối tượng callback và capture tương ứng; nhánh cũ phải gỡ callback bằng API tương ứng. Demo mới chỉ dùng nhánh EventTarget, không tự mở nhánh cũ khi lỗi khác xảy ra.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận mỗi query có mục đích hành vi; để CSS xử lý số cột, không suy tên thiết bị từ boolean.
- [ ] Đối chiếu chuỗi `(min-width: 48rem)` trong CSS và JavaScript, thử đúng Window của tài liệu đang hiển thị.
- [ ] Mở mới ở cả hai phía ngưỡng và thấy snapshot `initial` đúng mà không cần resize.
- [ ] Qua ngưỡng theo cả hai chiều, rồi đổi bề rộng trong cùng phía; kiểm tra trạng thái thay vì đếm mọi pixel.
- [ ] Mở đủ ở hẹp, chuyển rộng rồi về hẹp; lựa chọn vẫn còn và node Fetch giữ nguyên danh tính.
- [ ] Đổi mô phỏng giảm chuyển động sau mount; kiểm tra tham số cuộn tại lần bấm và quan sát chuyển động thực.
- [ ] Bật/dừng ba vòng; xác nhận gỡ hai listener media và ba listener nút của từng instance, không gỡ nhầm hai listener vỏ trang.
- [ ] Kiểm tra dispose lặp và callback muộn sau thay root; không ghi vào cây đã mất quyền sở hữu.
- [ ] Thử markup thiếu và API thiếu trong fixture độc lập; giữ nội dung gốc truy cập được, không báo mount thành công giả.
- [ ] Thao tác bằng bàn phím, đối chiếu `hidden`, `disabled`, `aria-expanded`, số cột và thông báo trong trình duyệt mục tiêu; không lấy mock DOM thay cho kiểm thử hiển thị.

## Ghi nhớ

Render ban đầu trả lời “điều kiện đang thế nào”; listener trả lời “kết quả vừa đổi”; model lưu “người học đã chọn gì”. Ghép ba phần ấy với cleanup có chủ sở hữu rõ ràng, thay vì biến mọi thay đổi viewport thành một lần dựng lại tính năng.

## Tài liệu tham khảo

- [CSSOM View: matchMedia và MediaQueryList](https://drafts.csswg.org/cssom-view/#the-mediaquerylist-interface) — nguồn chuẩn cho đối tượng query, matches, media và thông báo thay đổi; bản thảo cần đối chiếu với trình duyệt mục tiêu.
- [Media Queries Level 4](https://www.w3.org/TR/mediaqueries-4/) — tra ngữ pháp, phạm vi đặc trưng viewport, điều kiện phạm vi và xử lý query không được nhận diện.
- [Media Queries Level 5: prefers-reduced-motion](https://drafts.csswg.org/mediaqueries-5/#prefers-reduced-motion) — tra ý nghĩa preference giảm chuyển động; không dùng boolean này để suy đặc điểm cá nhân.
- [Mozilla: Window.matchMedia](https://developer.mozilla.org/en-US/docs/Web/API/Window/matchMedia) và [MediaQueryList change event](https://developer.mozilla.org/en-US/docs/Web/API/MediaQueryList/change_event) — đối chiếu cách đọc trạng thái và đăng ký trong mã thực tế.
- [Mozilla: MediaQueryList.addListener](https://developer.mozilla.org/en-US/docs/Web/API/MediaQueryList/addListener) — nhận diện nhánh API cũ và lý do chọn EventTarget cho demo mới.
- [WHATWG DOM: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget) — tra cách ghép đăng ký, callback và thao tác gỡ trong vòng đời của thành phần.
