# Quan hệ giữa DOM, CSSOM, render tree và accessibility tree

> **Trọng tâm:** Tách bằng chứng về node, kiểu dáng, hình học và ngữ nghĩa trước khi kết luận giao diện đúng hay sai. Nguyên tắc cốt lõi là dùng đúng tầng quan sát cho từng yêu cầu, rồi kiểm tra hành vi đầu-cuối thay vì lấy một selector hoặc một kích thước làm kết luận thay mọi tầng.

## Mục tiêu học tập

- Phân loại một lỗi giao diện vào cấu trúc DOM, kiểu dáng, bố cục hoặc ngữ nghĩa accessibility.
- Đối chiếu khai báo inline, rule thắng trong cascade và giá trị đọc từ `getComputedStyle()`.
- Dự đoán khác biệt giữa ẩn bằng CSS, ẩn bằng ARIA và tháo node khỏi tài liệu.
- Giữ trạng thái `hidden`, `aria-expanded` và hành vi bàn phím nhất quán trong một vùng mở rộng.
- Thiết kế bảng bằng chứng không suy accessible name hay khả năng tương tác chỉ từ hình học.

Một thẻ có thể vẫn được `querySelector()` tìm thấy nhưng không tạo hộp trên trang. Một vùng không thấy bằng mắt vẫn có thể xuất hiện trong thứ tự Tab hoặc trong thông tin mà công nghệ hỗ trợ nhận được. Ngược lại, chữ nhìn thấy qua nội dung sinh bởi CSS không nhất thiết tương ứng với một Text node do ứng dụng tạo.

Để giải thích những tình huống đó, cần tách **cấu trúc tài liệu**, **quy tắc và giá trị kiểu dáng**, **cấu trúc phục vụ bố cục/vẽ** và **thông tin ngữ nghĩa được cung cấp cho công nghệ hỗ trợ**. Bài học dùng mô hình này để chọn đúng bằng chứng khi kiểm thử ứng dụng JavaScript trong trình duyệt; không nhằm mô tả mọi cấu trúc nội bộ của một engine.

## 1. Bốn góc nhìn trả lời bốn nhóm câu hỏi

| Góc nhìn | Câu hỏi phù hợp | Ví dụ bằng chứng | Không được suy ra chỉ từ bằng chứng đó |
| --- | --- | --- | --- |
| DOM | Node nào tồn tại, đang nối vào tài liệu nào, cha–con ra sao? | Elements, `querySelector`, `childNodes`, `isConnected` | Người dùng nhìn thấy hoặc thao tác được node ấy |
| CSSOM và kiểu dáng đã giải quyết | Có quy tắc CSS nào, khai báo inline nào, giá trị kiểu dáng hiện tại là gì? | Styles, Computed, `element.style`, `getComputedStyle()` | Toàn bộ hình học, điểm ảnh cuối cùng hay ngữ nghĩa accessibility |
| Hộp bố cục và quá trình render | Hộp nào được tạo, chiếm chỗ ở đâu, nội dung được bố trí và vẽ như thế nào? | Layout, box model, client rects, Performance | Mỗi hộp có đúng một DOM Element, hoặc giao diện đã có tên truy cập đúng |
| Accessibility tree | Vai trò, tên, trạng thái và quan hệ nào được đưa ra accessibility API? | Accessibility inspector, kiểm thử bàn phím và công nghệ hỗ trợ | Cây này là bản sao của DOM hoặc hình chụp màn hình |

Đây là những cách biểu diễn có liên hệ, không phải bốn danh sách có cùng số phần tử. Cũng không nên coi chúng là một chuỗi duy nhất mà JavaScript có thể duyệt trọn qua bốn API tiêu chuẩn tương ứng.

Trong bài, **render tree** là tên gọi khái quát cho cấu trúc mà phần hiện thực trình duyệt sử dụng để render. Khi cần nói chính xác về quy tắc CSS, ta dùng **box tree**, **box**, **layout** và **paint**. Tên gọi, cách chia tầng và dữ liệu nội bộ của engine có thể khác nhau; không có một đối tượng `document.renderTree` chung để ứng dụng đọc. [CSS Display](https://drafts.csswg.org/css-display/) mô tả cách tạo box tree từ cây phần tử theo mô hình CSS.

Sơ đồ sau diễn đạt quan hệ khái niệm, không khẳng định mọi lần sửa DOM đều xây lại toàn bộ các cây:

```mermaid
flowchart TD
    H["HTML và thao tác JavaScript"] --> D["DOM hiện tại"]
    C["Nguồn CSS và điều kiện môi trường"] --> S["Quy tắc và giá trị kiểu dáng"]
    D --> S
    D --> B["Cấu trúc hộp phục vụ bố cục"]
    S --> B
    B --> L["Tính hình học và bố trí"]
    L --> P["Vẽ và trình bày kết quả"]
    D --> A["Ngữ nghĩa accessibility"]
    S --> A
    A --> X["Accessibility API của nền tảng"]
    X --> T["Công nghệ hỗ trợ"]
```

Một thay đổi có thể ảnh hưởng nhiều nhánh. Đổi `aria-expanded` chủ yếu thay thông tin trạng thái; đổi `hidden` còn tác động việc hiển thị. Đổi chữ trong nút có thể đổi tên truy cập lẫn kích thước hộp. Cần đọc kết quả ở đúng nhánh thay vì đoán theo tên thao tác.

## 2. DOM giữ cấu trúc, không chứng minh khả năng nhìn thấy

DOM là cây node mà mã của trang thao tác: Document, Element, Text, Comment và các quan hệ của chúng. [DOM Standard](https://dom.spec.whatwg.org/) định nghĩa những hợp đồng như truy vấn, nối node và dữ liệu văn bản. Khi một Element có `display: none`, phần tử không bị xóa khỏi DOM chỉ vì giá trị CSS ấy.

```html
<p id="course-note" style="display: none">Bài học vẫn nằm trong tài liệu.</p>
```

```js
const note = document.querySelector("#course-note");
console.log(note !== null);       // true
console.log(note.isConnected);    // true
console.log(note.textContent);    // Bài học vẫn nằm trong tài liệu.
```

Ba kết quả cùng đúng nhưng chưa kết luận đoạn văn đang hiển thị. Nếu gọi `note.remove()`, phần tử không còn được selector từ `document` tìm thấy; biến `note` vẫn giữ đối tượng và `note.isConnected` chuyển thành `false`. Đây là khác biệt giữa **ẩn** và **tháo khỏi cây**.

Khi kiểm tra nội dung, chọn phạm vi phù hợp:

- `textContent` quan sát dữ liệu văn bản theo cây node; không lọc theo một tiêu chí “người dùng nhìn thấy”.
- `innerText` có hành vi phụ thuộc việc render và bố cục; không dùng nó như một hàm tính accessible name.
- Đọc `outerHTML` cho biết biểu diễn tuần tự hóa của Element, không chứa toàn bộ trạng thái hiện hành hay thông tin accessibility mà trình duyệt tính toán.

Một bản sửa lỗi tốt thường giữ rõ yêu cầu: muốn bỏ nội dung khỏi tài liệu, đóng một vùng giao diện tạm thời hay chỉ thay cách trình bày? Ba ý định đó không nhất thiết dùng chung một thao tác.

## 3. CSSOM, khai báo inline và giá trị kiểu dáng không phải một thứ

CSSOM là mô hình đối tượng và các API liên quan đến stylesheet, rule, declaration cùng việc đọc/ghi CSS. Cách dạy “CSSOM là một cây giống DOM nhưng chỉ chứa những gì được vẽ” dễ gây nhầm. Rule có selector và điều kiện áp dụng; một rule có thể khớp nhiều phần tử hoặc không khớp phần tử nào.

[CSSOM](https://drafts.csswg.org/cssom/) là nguồn định nghĩa các API này. Với một phần tử:

```html
<style>
  .course-title { color: navy; }
</style>
<h2 class="course-title" id="course-title">Cấu trúc DOM</h2>
```

```js
const heading = document.querySelector("#course-title");
console.log(heading.style.color); // "": không có khai báo color inline
console.log(getComputedStyle(heading).color); // giá trị màu đã được giải quyết
```

`heading.style` không tự tập hợp mọi rule đang khớp. `getComputedStyle()` trả một đối tượng cung cấp **resolved values**; tùy property, giá trị đọc được có thể liên hệ với computed value hoặc used value theo đặc tả. Đừng suy rằng nó trả nguyên văn token tác giả viết, chẳng hạn đúng chuỗi `navy`, hay hoàn toàn không liên quan tới layout.

Các nguyên nhân khiến “đã thêm class nhưng không thấy đổi” bao gồm:

1. Selector không khớp đúng phần tử hoặc scope đang xem.
2. Rule bị điều kiện media khác làm vô hiệu.
3. Rule khác thắng trong cascade.
4. Giá trị bị kế thừa hoặc không tác động đúng loại hộp cần thay đổi.
5. Tổ tiên chặn việc render dù giá trị riêng của phần tử có vẻ bình thường.

Styles cho biết rule nào đang áp dụng hoặc bị ghi đè; Computed giúp nhìn giá trị cuối cho property đang xét. Dùng chúng cùng DOM thật, không thay tất cả bằng việc nhìn `style` attribute.

Đọc `document.styleSheets` cũng không cho phép mặc định đọc mọi `cssRules`. Một stylesheet khác origin có thể tham gia hiển thị trong khi script không được đọc rule list của nó. Việc bắt lỗi truy cập rule không chứng minh stylesheet không được áp dụng. Bài mẫu dưới đây không cần duyệt stylesheet để tránh đánh đồng hai việc này.

## 4. Box tree và render không sao chép nguyên cây DOM

Một Element không phải lúc nào cũng tạo đúng một hộp. Theo mô hình CSS, phần tử có thể không sinh hộp, sinh nhiều mảnh hoặc gắn với cấu trúc hộp phụ; một số hộp không có một Element tác giả tương ứng. [CSS Display](https://drafts.csswg.org/css-display/) và [Visual formatting model của CSS 2](https://www.w3.org/TR/CSS2/visuren.html) giúp giải thích điều đó.

Các đối chứng đáng nhớ:

- `display: none` làm phần tử và phần cây con liên quan không sinh hộp trong mô hình hiển thị thông thường, nhưng không tự xóa các node DOM.
- `visibility: hidden` khác việc bỏ hộp: trong trường hợp đơn giản nó giữ chỗ bố cục nhưng không vẽ nội dung. Con có thể có `visibility` khác, nên đừng dùng câu “mọi hậu duệ chắc chắn không thể thấy” cho mọi cây.
- `opacity: 0` không bỏ chỗ bố cục. Nó cũng không tự vô hiệu hóa hit testing, focus hay thông tin accessibility. Dùng nó như một cách ẩn hoàn chỉnh có thể tạo vùng tương tác không nhìn thấy.
- `display: contents` thường bỏ hộp riêng của Element, để nội dung được xử lý theo mô hình quy định. Nó không tương đương `remove()`; cũng không phải lời hứa accessibility bất biến trên mọi phần tử, trình duyệt và công nghệ hỗ trợ.
- `::before` hoặc `::after` có thể tạo nội dung phục vụ render mà không phải Element con do `querySelector()` tìm thấy. Không dùng generated content làm nguồn duy nhất cho thông tin nghiệp vụ quan trọng.

Chỉ cần nhìn một `<span>` nhiều dòng cũng thấy quan hệ một–một không đủ: nội dung inline có thể đóng góp nhiều hình chữ nhật. `getClientRects()` và `getBoundingClientRect()` phục vụ quan sát hình học; API sau cho hình chữ nhật bao, không phải danh sách điểm ảnh được vẽ. Hình chữ nhật dương vẫn có thể nằm ngoài viewport hoặc bị che.

[CSSOM View](https://drafts.csswg.org/cssom-view/) định nghĩa các API hình học. Kết quả hình học không tự trả về khả năng đọc bằng công nghệ hỗ trợ. Không nên viết `rect.width > 0` rồi đặt tên biến là `isAccessible`.

## 5. Accessibility tree là thông tin ngữ nghĩa được ánh xạ

Trình duyệt cung cấp thông tin như role, name, state, value và quan hệ qua accessibility API của nền tảng. [HTML-AAM](https://www.w3.org/TR/html-aam-1.0/) mô tả việc ánh xạ HTML; [Core-AAM](https://www.w3.org/TR/core-aam-1.2/) mô tả các ánh xạ tổng quát. Các tài liệu này có trạng thái và mức hoàn thiện riêng; không coi một ảnh inspector là hợp đồng giống hệt ở mọi hệ điều hành.

```html
<button type="button" aria-expanded="false" aria-controls="lesson-details">
  Chi tiết bài học
</button>
<section id="lesson-details" hidden>
  <h2>Nội dung bổ sung</h2>
  <p>Một phần giải thích ngắn.</p>
</section>
```

Đây là các dữ kiện khác nhau:

- Nút có ngữ nghĩa native; tên của nó có thể đến từ nội dung theo thuật toán tên truy cập.
- `aria-expanded` công bố trạng thái mở/đóng; nó không tự viết handler hay đổi CSS cho vùng chi tiết.
- `aria-controls` biểu đạt quan hệ tham chiếu; nó không tự thực hiện việc điều khiển.
- `hidden` trên vùng chi tiết thay cách phần tử tham gia hiển thị. Mã ứng dụng vẫn phải giữ trạng thái và giao diện nhất quán.

[WAI-ARIA](https://www.w3.org/TR/wai-aria-1.2/) quy định ý nghĩa của role và state. Không cần thay `<button>` thành `<div role="button">` để “có accessibility”: cách sau còn cần tự xử lý focus và bàn phím nếu muốn mô phỏng nút. Native HTML là điểm bắt đầu phù hợp cho ví dụ này.

`aria-hidden="true"` không phải thuộc tính CSS. Nó không làm mất hộp và không tự ngăn phím Tab. Không đặt nó trên phần tử đang focus hoặc vùng chứa điều khiển vẫn có thể nhận focus. Với một vùng đóng, ưu tiên cơ chế đóng phù hợp rồi kiểm tra lại cả focus và cây accessibility, thay vì chỉ gắn ARIA cho yên cảnh báo.

Phần tử không có accessible object riêng vẫn có thể đóng góp thông tin qua con hoặc thuật toán tên. Accessible name không phải phép lấy `textContent`: nó có quy tắc nguồn tên, quan hệ tham chiếu và xử lý trường hợp ẩn. Đặc biệt, không suy rằng chữ bị ẩn tuyệt đối không bao giờ có thể được dùng cho tên qua một tham chiếu phù hợp. Tra [Accessible Name and Description Computation](https://www.w3.org/TR/accname-1.2/) khi cần phân tích trường hợp này.

## 6. Sản phẩm mẫu: bàn quan sát một đoạn ghi chú và một vùng mở rộng

Ta tạo hai tệp thử nghiệm, phục vụ qua máy chủ HTTP tĩnh của môi trường học tập. Không cần thư viện, Fetch, tài khoản hay lưu trữ. Sản phẩm có hai phần độc lập:

- Một đoạn văn **không chứa điều khiển** để thử năm cách trình bày/ẩn.
- Một nút native mở vùng chi tiết, giữ `hidden` và `aria-expanded` nhất quán.

Bảng JSON chỉ báo DOM, giá trị CSS và hình học đo được. Nó **không giả vờ xuất accessibility tree**. Phần accessibility được quan sát bằng inspector và kiểm thử bàn phím ở bước sau.

### Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bốn góc nhìn của một giao diện</title>
  <style>
    body {
      max-width: 58rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.5 system-ui, sans-serif;
    }
    button, select { font: inherit; }
    button:focus-visible, select:focus-visible {
      outline: 3px solid #1949bf;
      outline-offset: 3px;
    }
    .test-slot {
      border: 2px dashed #59667a;
      margin: 1rem 0;
      padding: .5rem;
    }
    .sample {
      background: #edf4ff;
      border: 1px solid #355d85;
      padding: 1rem;
      margin: .5rem 0;
    }
    .sample[data-mode="none"] { display: none; }
    .sample[data-mode="invisible"] { visibility: hidden; }
    .sample[data-mode="transparent"] { opacity: 0; }
    #lesson-details {
      border-left: .25rem solid #355d85;
      padding-left: 1rem;
    }
    [hidden] { display: none !important; }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      background: #f4f5f7;
      padding: 1rem;
    }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main>
    <h1>Một DOM, nhiều cách quan sát</h1>
    <p>Đổi chế độ của đoạn văn, rồi so sánh Elements, Computed và Accessibility.</p>

    <label for="sample-mode">Chế độ thử</label>
    <select id="sample-mode">
      <option value="normal">Bình thường</option>
      <option value="none">display: none</option>
      <option value="invisible">visibility: hidden</option>
      <option value="transparent">opacity: 0</option>
      <option value="aria-only">Chỉ aria-hidden</option>
    </select>
    <button id="restore" type="button">Khôi phục mẫu</button>

    <div class="test-slot">
      <p id="sample" class="sample" data-mode="normal">
        Ghi chú thử nghiệm: cấu trúc DOM vẫn có thể tồn tại khi cách biểu diễn đổi.
      </p>
    </div>

    <h2>Vùng mở rộng độc lập</h2>
    <button id="details-toggle" type="button"
            aria-controls="lesson-details" aria-expanded="false">
      Chi tiết bài học
    </button>
    <section id="lesson-details" aria-labelledby="details-title" hidden>
      <h3 id="details-title">Bằng chứng cần ghi</h3>
      <p>Ghi node, kiểu dáng, hình học và thông tin ngữ nghĩa thành các cột riêng.</p>
    </section>

    <p id="status" role="status">Đang chuẩn bị bản quan sát.</p>
    <h2>Ảnh chụp bằng API của trang</h2>
    <pre id="snapshot"></pre>
    <p>Bảng trên không phải accessibility tree và không khẳng định khả năng nhìn thấy.</p>
  </main>
</body>
</html>
```

Các rule `[hidden]` của bản thử nghiệm giúp ý định đóng vùng không bị các rule hiển thị khác trong chính ví dụ ghi đè. Không suy rộng rằng mọi stylesheet ngoài sản phẩm đều đã được kiểm tra chỉ vì rule này có mặt.

### Tệp `app.js`

```js
(() => {
  "use strict";

  const modeSelect = document.querySelector("#sample-mode");
  const restore = document.querySelector("#restore");
  const sample = document.querySelector("#sample");
  const toggle = document.querySelector("#details-toggle");
  const details = document.querySelector("#lesson-details");
  const status = document.querySelector("#status");
  const snapshot = document.querySelector("#snapshot");

  const required = {
    modeSelect, restore, sample, toggle, details, status, snapshot
  };
  const missing = Object.entries(required)
    .filter(([, element]) => element === null)
    .map(([name]) => name);
  if (missing.length > 0) {
    console.error("Thiếu phần tử bắt buộc:", missing.join(", "));
    return;
  }

  const modes = new Set([
    "normal", "none", "invisible", "transparent", "aria-only"
  ]);
  let changes = 0;

  function describe(element) {
    const css = window.getComputedStyle(element);
    const rect = element.getBoundingClientRect();
    return {
      id: element.id,
      isConnected: element.isConnected,
      text: element.textContent.trim(),
      inlineDisplay: element.style.display,
      resolvedDisplay: css.display,
      resolvedVisibility: css.visibility,
      resolvedOpacity: css.opacity,
      ariaHiddenAttribute: element.getAttribute("aria-hidden"),
      clientRectCount: element.getClientRects().length,
      boundingSize: {
        width: Number(rect.width.toFixed(2)),
        height: Number(rect.height.toFixed(2))
      }
    };
  }

  function report() {
    const observation = {
      mode: sample.dataset.mode,
      sample: describe(sample),
      disclosure: {
        hidden: details.hidden,
        expandedAttribute: toggle.getAttribute("aria-expanded"),
        focusIsOnToggle: document.activeElement === toggle
      },
      accessibilityEvidence: "Xem inspector; bảng này không tính cây accessibility"
    };
    snapshot.textContent = JSON.stringify(observation, null, 2);
  }

  function setMode(value) {
    if (!modes.has(value)) {
      status.textContent = "Chế độ không hợp lệ; bản thử nghiệm chưa thay đổi.";
      return;
    }
    sample.dataset.mode = value;
    if (value === "aria-only") {
      sample.setAttribute("aria-hidden", "true");
    } else {
      sample.removeAttribute("aria-hidden");
    }
    modeSelect.value = value;
    changes += 1;
    status.textContent = `Đã áp dụng chế độ ${value}, lượt ${changes}.`;
    report();
  }

  function onModeChange() {
    setMode(modeSelect.value);
  }

  function onRestore() {
    setMode("normal");
  }

  function onToggle() {
    const open = details.hidden;
    details.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    status.textContent = open ? "Đã mở vùng chi tiết." : "Đã đóng vùng chi tiết.";
    report();
  }

  modeSelect.addEventListener("change", onModeChange);
  restore.addEventListener("click", onRestore);
  toggle.addEventListener("click", onToggle);
  setMode("normal");
})();
```

Mã đọc hình học ngay sau thao tác đổi chế độ để tạo bản quan sát. Trình duyệt có thể phải làm công việc style/layout để đáp ứng phép đọc; không gọi thời điểm này là “đã paint ra màn hình”. Ví dụ cố ý nhỏ, không dùng nó làm benchmark tốc độ hoặc làm vòng đọc/ghi layout trên hàng nghìn node.

### Chạy và ghi kết quả theo từng cột

Mở `index.html` qua HTTP rồi kiểm tra Console không có lỗi. Ở chế độ bình thường, chọn `#sample` trong Elements và mở Computed. Chú ý `inlineDisplay` có thể là chuỗi rỗng trong khi `resolvedDisplay` có giá trị, vì nguồn rule nằm trong stylesheet.

Ghi bảng dưới đây từ các lượt độc lập. Không đặt trước số pixel; kích thước phụ thuộc viewport, font và môi trường:

| Chế độ | DOM/query | Chỗ bố cục của mẫu đơn giản | Thông tin cần đối chiếu riêng |
| --- | --- | --- | --- |
| `normal` | Node còn tồn tại | Có hộp với kích thước quan sát được | Đoạn văn và nội dung trong inspector |
| `none` | Node vẫn nối vào DOM | Không tạo hộp của đoạn văn | Thường không được đưa ra cây accessibility như nội dung hiển thị |
| `invisible` | Node vẫn nối vào DOM | Giữ chỗ trong fixture này | Không suy từ hình học rằng chữ vẫn được công bố |
| `transparent` | Node vẫn nối vào DOM | Giữ chỗ nhưng không thấy chữ | Có thể vẫn được công bố; opacity không tự ẩn khỏi accessibility |
| `aria-only` | Node vẫn nối vào DOM | Không đổi hiển thị do ARIA | Đối chiếu việc loại khỏi accessibility tree dù chữ vẫn thấy |

Các nhận xét về accessibility ở đây là kỳ vọng để kiểm chứng, không phải API báo trực tiếp trong JSON. Nếu inspector dùng tên, cách gộp Text hoặc thông tin “ignored” khác nhau, ghi rõ trình duyệt/hệ điều hành. Không kết luận hỏng chỉ vì số nút không giống nhau.

Với vùng mở rộng, dùng Tab đến nút **Chi tiết bài học**, thử Enter và Space theo hành vi nút native. Khi mở, `hidden` là `false` và `aria-expanded` là chuỗi `"true"`; khi đóng hai giá trị đổi tương ứng. Trong fixture này vùng chi tiết không chứa phần tử focusable nên không cần chuyển focus ra khỏi nó. Nếu sau này thêm input hoặc liên kết bên trong, phải thiết kế trường hợp đóng khi focus đang ở bên trong; không dùng ví dụ hiện tại làm bằng chứng đã giải quyết trường hợp ấy.

### Vì sao thiết kế tách hai phần?

1. **Không tạo focus vô hình để minh họa.** Chế độ `aria-only` chỉ áp dụng cho đoạn văn không chứa điều khiển, không phải toàn bộ `main` hoặc nút điều khiển.
2. **Không giả lập accessibility bằng phỏng đoán CSS.** JSON không có trường `accessible: true`; người kiểm thử mở inspector để đọc role, name và trạng thái thực tế.
3. **Một nơi giữ trạng thái disclosure.** Handler đổi `hidden` và `aria-expanded` trong cùng thao tác. Nội dung được giữ trong DOM nên không cần dựng lại khi mở.
4. **Có phép đọc lại.** `report()` lấy giá trị hiện tại từ phần tử; không chỉ in một bảng kết quả cố định viết sẵn cho mỗi chế độ.
5. **Thông báo bằng văn bản.** `textContent` hiển thị JSON và trạng thái, không diễn giải dữ liệu quan sát thành HTML mới.

**Nhánh biên:** Trong một bản sao thử nghiệm, đổi `id="snapshot"` thành tên khác rồi tải lại. Console phải liệt kê `snapshot` và mã dừng trước khi gắn handler. Đây là lỗi hợp đồng DOM; đặt thêm `aria-live` hoặc chờ thêm thời gian không tạo ra phần tử bị thiếu. Khôi phục id và tải lại trước lượt đối chứng tiếp theo.

## 7. Chẩn đoán một lỗi bằng tầng bằng chứng đúng

Một báo cáo “JavaScript không thấy chữ” quá rộng. Hãy viết lại thành một trong các câu có thể kiểm chứng:

- Selector không tìm được Element trong tài liệu đang chọn.
- Element còn tồn tại nhưng style của chính nó hoặc tổ tiên không cho tạo hộp.
- Element có hình học nhưng ở ngoài viewport, bị che hoặc có opacity khiến không nhìn thấy.
- Nút nhìn được và bấm được bằng chuột nhưng tên truy cập không mô tả hành động.
- Nội dung đã mở bằng CSS nhưng trạng thái mở/đóng công bố vẫn là giá trị cũ.

Sau đó đi theo thứ tự:

1. **Chọn đúng tài liệu và node.** Kiểm tra iframe/execution context, selector, `isConnected` và tổ tiên.
2. **Đối chiếu khai báo và giá trị.** Xem Styles/Computed, không chỉ `element.style`.
3. **Đối chiếu hộp và vị trí.** Đọc hình học, scroll và vùng che; nếu cần xem dấu vết layout/paint trong công cụ hiệu năng.
4. **Đọc ngữ nghĩa.** Xem role, name, state, các quan hệ và lý do node bị bỏ qua trong Accessibility.
5. **Thử hành vi đầu-cuối.** Tab, kích hoạt, mở/đóng, focus, đường báo lỗi và công nghệ hỗ trợ phù hợp môi trường mục tiêu.

[Chrome DevTools Accessibility reference](https://developer.chrome.com/docs/devtools/accessibility/reference/) minh họa công cụ inspector của một trình duyệt. Công cụ đó hữu ích để đọc cấu trúc được trình duyệt công bố; kiểm thử người dùng hoặc screen reader vẫn là một lớp kiểm chứng khác.

Đừng tối ưu bằng suy đoán “đổi class luôn nhanh hơn đổi DOM” hoặc “mỗi thay đổi luôn gây reflow”. Công việc thực tế phụ thuộc property, phụ thuộc layout và cách trình duyệt gộp cập nhật. Với ứng dụng có đo hiệu năng, tách phép đo khỏi ví dụ sư phạm, ghi fixture và điều kiện tái hiện trước khi kết luận.

## Lỗi thường gặp và cách sửa

Ghi rõ phần tử, tài liệu và lượt tái hiện trước khi đối chiếu bảng. Không thử “sửa accessibility” chỉ bằng cách thêm ARIA vào một lỗi selector hoặc CSS.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Selector tìm thấy node nên báo nội dung đã hiển thị. | DOM tồn tại độc lập với việc tạo hộp; thông báo thành công che mất lỗi trình bày. | Đọc style của node và tổ tiên, đối chiếu hình học rồi quan sát viewport; ghi riêng kết quả query và kết quả hiển thị. |
| `element.style.display` rỗng nên cho rằng không có CSS áp dụng. | API này đọc khai báo inline, không tổng hợp cascade; mã chẩn đoán bỏ sót stylesheet. | Xem Styles/Computed và đọc `getComputedStyle(element).display`; giữ cả nguồn rule lẫn giá trị trong báo cáo. |
| Dùng `opacity: 0` để đóng một vùng có nút hoặc liên kết. | Hộp và khả năng tương tác không tự bị loại; người dùng bàn phím có thể đến điều khiển vô hình. | Chọn cơ chế đóng theo yêu cầu, chẳng hạn `hidden` cho vùng chưa dùng; kiểm tra thứ tự Tab và việc trả focus khi vùng có điều khiển. |
| Chỉ gắn `aria-hidden="true"` rồi chờ vùng biến mất và hết nhận focus. | Thuộc tính này không thay CSS hay hành vi focus; cách nhìn và cách công bố có thể lệch nhau. | Không đặt trên phần tử focusable hoặc tổ tiên của điều khiển còn hoạt động; sửa cơ chế đóng và kiểm thử lại cả inspector lẫn bàn phím. |
| Đổi `hidden` nhưng giữ `aria-expanded` cũ. | Giao diện và trạng thái công bố có hai nơi ghi không đồng bộ. | Đưa hai phép cập nhật vào cùng một hàm; kiểm tra cặp `false/"true"` khi mở và `true/"false"` khi đóng. |
| Đặt tên `isAccessible` cho biểu thức `rect.width > 0`. | Kích thước không mô tả tên, role, trạng thái, vùng che hay hành vi; điều kiện đạt sai ngay từ thiết kế. | Đổi tên theo điều thực sự đo như `hasMeasuredWidth`, rồi lập các kiểm tra ngữ nghĩa và tương tác riêng. |
| Đếm accessibility node rồi so bằng số Element trong DOM. | Ánh xạ có thể bỏ qua, gộp hoặc lấy tên từ quan hệ khác; tổng node không phải hợp đồng chức năng. | Kiểm tra role/name/state của các điều khiển quan trọng và ghi môi trường, không dùng bằng nhau về số lượng làm tiêu chí nghiệm thu. |

## Bài thực hành

Dùng một tài liệu thử nghiệm riêng cho từng bài, chạy qua HTTP và khôi phục fixture trước mỗi nhánh. Các URL, nhãn và trạng thái ở đây chỉ là dữ kiện học tập; không sửa trang sản phẩm.

1. **Phân biệt ẩn và tháo.** Cho `<p id="demo">DOM <strong>còn</strong> đây</p>` trong `body`, không có rule khác áp dụng. Lưu tham chiếu `saved`, đặt `saved.style.display = "none"`, rồi chụp kết quả query từ `document`, `isConnected`, `textContent` và số client rect. Sau đó gọi `saved.remove()` và chụp lại bốn dữ kiện từ query hoặc tham chiếu thích hợp. Nộp bảng hai hàng và giải thích vì sao giữ được đối tượng không có nghĩa còn nối vào tài liệu.
2. **Tìm nguồn giá trị kiểu dáng.** Cho một trang chỉ có rule `.note { display: block; color: navy; }` và `<p id="note" class="note" style="color: maroon">Bằng chứng</p>`. Ghi `style.display`, `style.color`, display và màu đọc từ `getComputedStyle()`, cùng rule thắng trong Styles. Xóa riêng màu inline bằng `note.style.removeProperty("color")` rồi ghi lại. Nộp bảng nguồn/giá trị; không yêu cầu trình duyệt trả lại tên màu đúng như token tác giả.
3. **Sửa hợp đồng mở/đóng.** Một trang có `<button id="toggle" type="button" aria-controls="panel" aria-expanded="false">Chi tiết</button>` và `<section id="panel" hidden><p>Ghi chú</p></section>`. CSS cố định `[hidden] { display: none !important; }`. Handler lỗi chỉ đổi `panel.hidden`. Viết hàm `setOpen(open)` nhận boolean, cập nhật cả hai giá trị, rồi handler dùng nó để đảo trạng thái. Nộp cặp giá trị sau hai lượt bấm từ trạng thái đầu; ghi thêm phép thử Tab, Enter và Space trên trang thật.
4. **Thiết kế phép đối chứng nhiều tầng.** Cho đoạn văn `<p id="sample">Ghi chú thử</p>` không chứa điều khiển, có hộp và không bị tổ tiên ẩn trong trạng thái gốc. Tạo ba lượt độc lập: bình thường, chỉ `opacity: 0`, chỉ `aria-hidden="true"`. Nộp bảng dự đoán và bảng quan sát có các cột DOM, computed opacity, client rect, thông tin trong accessibility inspector. Ghi trình duyệt/hệ điều hành và không đặt trước số pixel hay số accessibility node. Kết luận điều gì cần thêm ngoài bảng này nếu một sản phẩm thật có điều khiển tương tác.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Sau `display: none`, query vẫn trả đúng `saved`, `isConnected` là `true`, chữ vẫn là `"DOM còn đây"` và danh sách client rect rỗng trong fixture đã cho. Sau `remove()`, query từ tài liệu trả `null`; `saved.isConnected` là `false` và chữ trên tham chiếu vẫn giữ nguyên. Cả hai lượt có thể không có rect nhưng chỉ lượt sau thay đổi quan hệ cây, nên không dùng rect để phân biệt một mình.
2. Ban đầu `style.display === ""`, `style.color` phản ánh màu inline maroon, resolved display là `block`, màu đang thắng là maroon. Sau xóa riêng màu inline, `style.color === ""` và màu navy của rule lớp thắng. Giá trị computed có thể được tuần tự hóa thành dạng màu khác; Styles cho biết nguồn khai báo, còn API cho giá trị đã giải quyết. Hai bằng chứng phục vụ hai câu hỏi khác nhau.
3. Một lời giải có thể dùng mã sau. Khi `open=true`, cặp là `hidden=false` và `aria-expanded="true"`; khi `open=false`, cặp đảo lại. Hai lượt bấm từ ban đầu lần lượt mở rồi đóng. Nút native cung cấp cơ chế kích hoạt bằng bàn phím, nhưng phải thử trong trình duyệt vì gọi handler bằng mock không xác minh focus hay sự kiện bàn phím thực.

   ```js
   const toggle = document.querySelector("#toggle");
   const panel = document.querySelector("#panel");
   if (toggle === null || panel === null) {
     throw new Error("Thiếu DOM của vùng mở rộng");
   }

   function setOpen(open) {
     if (typeof open !== "boolean") {
       throw new TypeError("open phải là boolean");
     }
     panel.hidden = !open;
     toggle.setAttribute("aria-expanded", String(open));
   }

   toggle.addEventListener("click", () => setOpen(panel.hidden));
   setOpen(false);
   ```

   Với fixture không chứa điều khiển trong panel, focus có thể ở nút khi đóng. Nếu sản phẩm bổ sung phần tử focusable vào panel, cần thêm chính sách cho trường hợp đóng khi focus đang ở trong đó; lời giải này chưa thay thế chính sách ấy.
4. Cả ba lượt vẫn query được node và giữ chữ. Normal và lượt chỉ ARIA có cùng opacity mặc định; lượt opacity có giá trị `0` nhưng không tự mất hộp. Lượt chỉ ARIA không tự đổi style hoặc hình học. Đối chiếu nội dung ngữ nghĩa thật qua inspector: opacity không phải chỉ thị ẩn khỏi accessibility, còn `aria-hidden` tác động việc công bố. Ghi kết quả theo môi trường thay vì áp số node cố định. Nếu có điều khiển, cần thử tên/role/state, Tab, kích hoạt và quản lý focus; hình học của đoạn văn không chứng minh các hành vi ấy.

</details>

Khi tự đối chiếu, nhớ ba nguyên tắc: selector kiểm tra cấu trúc; style và hình học giải thích một phần render; accessibility phải đọc ngữ nghĩa và thử hành vi. Không dùng kết quả ở một cột để điền thay tất cả các cột khác.

## Câu hỏi tự kiểm tra

1. Vì sao một Element không luôn tương ứng đúng một hộp hoặc một hình chữ nhật khi render?
2. Một node cho `getClientRects().length === 0`. Có thể kết luận node không còn trong DOM hay không? Cần thêm dữ kiện gì?
3. Script không đọc được `cssRules` của một stylesheet khác origin. Có thể kết luận các rule ấy không tác động giao diện không?
4. Nút có `textContent` là “Nộp bài” nhưng có `aria-label="Xóa"`. Vì sao đọc chữ từ DOM chưa đủ để xác nhận tên truy cập đúng?
5. CSS tạo chữ qua `::before`. Có thể tìm một Element con tương ứng với pseudo-element bằng `querySelector()` không?
6. Ngay sau đổi class, mã đọc một bounding rect mới. Phép đọc ấy có chứng minh màn hình đã được paint và công nghệ hỗ trợ đã nhận đủ thông tin không?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Quy tắc tạo box phụ thuộc kiểu hiển thị và nội dung: `display: none` có thể không tạo hộp, còn nội dung inline bị ngắt dòng có nhiều mảnh hình học. Một số cấu trúc hộp còn không có Element tác giả tương ứng, nên mô hình một–một không dùng được.
2. Không. Node có thể còn nối vào tài liệu nhưng không có hộp. Đọc query trong đúng tài liệu, tham chiếu và `isConnected`, rồi xét CSS của node/tổ tiên để phân biệt thiếu cấu trúc với không render.
3. Không. Quyền đọc rule list từ JavaScript và khả năng trình duyệt dùng stylesheet là hai việc khác nhau. Kiểm tra Network và Styles/Computed cho hiệu ứng thực; không mở rộng quyền chỉ để làm im lỗi chẩn đoán.
4. Tên truy cập theo thuật toán tên và nguồn đặt tên, không phải phép lấy mọi `textContent`. Với nút này, `aria-label` tạo một nguồn tên cần đối chiếu và có thể làm tên khác chữ nhìn thấy. Sửa yêu cầu tên và kiểm tra inspector, thay vì lấy DOM text làm bằng chứng cuối.
5. Không theo cách tìm Element con do tác giả tạo. Pseudo-element thuộc cơ chế CSS; inspect rule và phần hiển thị thích hợp. Nếu chữ là dữ liệu nghiệp vụ quan trọng, đặt dữ liệu/ngữ nghĩa phù hợp trong tài liệu thay vì phụ thuộc riêng vào generated content.
6. Không. Trình duyệt có thể đáp ứng phép đọc bằng cập nhật style/layout cần thiết; đó không phải chứng nhận paint đã xuất hiện hay ánh xạ accessibility đã đúng. Dùng bằng chứng render và kiểm thử ngữ nghĩa/hành vi riêng theo yêu cầu.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng tài liệu và node được kiểm tra, không nhầm context của iframe.
- [ ] Báo cáo tách query, connectivity, chữ, style và hình học thành trường riêng.
- [ ] Đối chiếu khai báo inline với rule thắng trong cascade trước khi kết luận CSS thiếu.
- [ ] Thử ẩn bằng CSS và tháo node như hai nhánh khác nhau, không đánh đồng kết quả.
- [ ] Không dùng bounding rect hoặc opacity làm hàm xác nhận accessibility tổng quát.
- [ ] Mỗi lượt mở/đóng giữ `hidden` và `aria-expanded` nhất quán.
- [ ] Nút native dùng được qua Tab, Enter và Space trong môi trường trình duyệt mục tiêu.
- [ ] Không đặt `aria-hidden` trên điều khiển đang focus hoặc tổ tiên của điều khiển còn hoạt động.
- [ ] Đã quan sát role, tên và trạng thái thực trong inspector, kèm trình duyệt/hệ điều hành.
- [ ] Nhánh thiếu DOM báo rõ nguyên nhân và dừng trước khi đăng ký một phần handler.

## Ghi nhớ

DOM, CSSOM, cấu trúc render và accessibility tree cùng liên quan tới một tài liệu nhưng phục vụ những nhiệm vụ khác nhau. Một tính năng đúng cần giữ cấu trúc, trạng thái hiển thị, hành vi bàn phím và thông tin ngữ nghĩa nhất quán. Cách sửa đáng tin là xác định tầng đang sai, đọc bằng chứng tại tầng ấy rồi kiểm tra lại cả hành trình tương tác.

## Tài liệu tham khảo

- [WHATWG DOM Standard](https://dom.spec.whatwg.org/) — hợp đồng node, cây tài liệu, truy vấn và dữ liệu văn bản.
- [CSSOM Module Level 1](https://drafts.csswg.org/cssom/) và [CSSOM View](https://drafts.csswg.org/cssom-view/) — API stylesheet/kiểu dáng, resolved values và các phép đọc hình học; đây là các bản dự thảo đang được phát triển.
- [CSS Display Module Level 3](https://drafts.csswg.org/css-display/) và [CSS 2 Visual formatting model](https://www.w3.org/TR/CSS2/visuren.html) — box generation, display và quan hệ giữa cây phần tử với cấu trúc hộp.
- [HTML Accessibility API Mappings](https://www.w3.org/TR/html-aam-1.0/) và [Core Accessibility API Mappings](https://www.w3.org/TR/core-aam-1.2/) — cách ánh xạ ngữ nghĩa ra API nền tảng; đọc kèm trạng thái của từng tài liệu.
- [WAI-ARIA 1.2](https://www.w3.org/TR/wai-aria-1.2/) và [Accessible Name and Description Computation 1.2](https://www.w3.org/TR/accname-1.2/) — ý nghĩa role/state và cách tính tên, mô tả truy cập.
- [Chrome DevTools: Accessibility features reference](https://developer.chrome.com/docs/devtools/accessibility/reference/) — cách quan sát thuộc tính và cây accessibility bằng công cụ của Chrome.
