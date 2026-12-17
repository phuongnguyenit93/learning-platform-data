# Tùy biến giao diện bằng CSS custom properties, part và ::part

> **Trọng tâm bài học:** Thiết kế kênh tùy biến bằng giá trị token và tên bề mặt công khai, thay vì buộc trang sử dụng biết cấu trúc shadow tree. **Nguyên tắc cốt lõi:** Thay đổi trình bày phải giữ hợp đồng dữ liệu và thao tác của component; kết quả cascade, focus và khả năng tiếp cận cần được kiểm tra ở đúng lớp bằng chứng.

## Mục tiêu học tập

- Phân loại một yêu cầu thành token giá trị, part bề mặt hoặc API hành vi.
- Thiết kế custom properties có miền giá trị và fallback tại nơi tiêu thụ.
- Viết selector `::part()` và ánh xạ `exportparts` đúng chiều qua component lồng.
- Chẩn đoán tùy biến không hiệu lực bằng nơi khai báo, đường xuất và cascade thay vì chỉ tăng specificity.
- Kiểm chứng việc đổi theme không làm đổi boolean `saved` hoặc tạo lại instance.
- Lập ca kiểm tra riêng cho CSS thực, bàn phím và công nghệ hỗ trợ, không suy từ mock hay `CSS.supports()`.

## 1. Bối cảnh và phạm vi

Một thẻ bài học xuất hiện ở trang danh mục, trang ôn tập và bảng điều khiển. Mỗi nơi muốn màu hoặc khoảng cách khác nhau, nhưng không muốn sửa CSS mỗi lần component đổi một thẻ bọc bên trong.

Bài này thiết kế một hợp đồng giao diện cho tình huống đó:

- Truyền giá trị có ý nghĩa bằng custom properties.
- Công bố bề mặt được định kiểu bằng tên part.
- Dùng `::part()` ở trang sử dụng, không phụ thuộc class nội bộ.
- Chuyển tiếp có chọn lọc part của component con bằng `exportparts`.
- Giữ trạng thái chức năng độc lập với theme.

Bạn cần biết custom element, shadow root, thuộc tính HTML và sự kiện DOM. Các ví dụ chạy cục bộ, dùng dữ liệu giả, không tải thư viện, không gửi biểu mẫu và không lưu lựa chọn. Kết quả hình thức trong phần thực hành là kỳ vọng cần kiểm tra, không phải chứng nhận đã thử trên mọi trình duyệt.

## 2. Chọn loại hợp đồng trước khi viết CSS

Giả sử nhóm sản phẩm yêu cầu:

1. Mọi thẻ trong khu vực ôn tập dùng màu nhấn tím.
2. Một thẻ riêng cần khoảng đệm nhỏ hơn.
3. Nút và nhãn trạng thái cần hình dạng phù hợp với trang.

Đừng giải cả ba bằng cách mở shadow root rồi tìm từng node. Hãy phân loại đầu vào:

| Yêu cầu của bên dùng | Hợp đồng trong bài | Ai quyết định nơi áp dụng? |
| --- | --- | --- |
| Đổi màu cả khu vực | Token `--lc-accent` trên ancestor | Component chọn chỗ tiêu thụ token |
| Đổi khoảng đệm một thẻ | Token `--lc-space` trên host | Component dùng cho bề mặt |
| Trang trí nút công khai | Part `action` | Trang dùng viết declaration |
| Trang trí nhãn của component con | Part được chuyển tiếp thành `badge` | Component ngoài chọn tên xuất |
| Đổi trạng thái lưu | Property hoặc hành động | JavaScript quản lý dữ liệu |
| Đổi nội dung nghiệp vụ | API nội dung riêng | Không suy từ màu hay selector |

Đây là quyết định của lab, không phải quy tắc mọi component phải có cùng token. Trường nhập, biểu đồ hoặc hộp thông báo có thể cần hợp đồng khác.

Tên công khai nên gắn với trách nhiệm. `action`, `heading` và `surface` nói được bên dùng đang tùy biến thứ gì. Tên như `div-2` hoặc `wrapper-left-v3` làm người dùng phụ thuộc bố cục hiện tại.

### Luồng quyết định cho một yêu cầu tùy biến

```mermaid
flowchart TD
  A["Nhận yêu cầu của trang sử dụng"] --> B{"Yêu cầu thay đổi điều gì?"}
  B -->|"Giá trị trình bày"| C["Chọn token và miền giá trị"]
  B -->|"Bề mặt cụ thể"| D["Chọn tên part công khai"]
  B -->|"Dữ liệu hoặc thao tác"| E["Dùng property, method hoặc sự kiện"]
  C --> F{"Áp dụng một thẻ hay cả khu vực?"}
  F -->|"Một thẻ"| G["Khai báo trên đúng host"]
  F -->|"Cả khu vực"| H["Khai báo trên ancestor và kiểm tra kế thừa"]
  D --> I{"Bề mặt thuộc component con?"}
  I -->|"Có"| J["Ánh xạ tên bằng exportparts qua lớp ngoài"]
  I -->|"Không"| K["Công bố part trong shadow tree"]
  G --> L["Quan sát computed style và declaration thắng"]
  H --> L
  J --> L
  K --> L
  L --> M["Đổi theme rồi đối chiếu dữ liệu và thao tác"]
  E --> M
  M --> N["Ghi riêng kết quả CSS, bàn phím và AT đã chạy"]
```

Sơ đồ là quy trình thiết kế và kiểm tra, không phải mô phỏng thuật toán cascade. Khi chưa có trình duyệt thực, dừng ở hợp đồng và kiểm tra mã; không điền kết quả nhìn thấy từ một object giả.

## 3. Custom properties: truyền giá trị, không truyền đường dẫn DOM

Custom properties chưa đăng ký thường kế thừa. Component có thể tiêu thụ giá trị từ host hoặc ancestor bằng `var()`. Fallback xử lý trường hợp biến không dùng được cho phép thay thế; nó không tự kiểm tra kiểu của giá trị đối với thuộc tính đích. Token chứa độ dài vẫn có thể không hợp lệ khi thay vào `color`. Tên token phân biệt hoa/thường. Tra [CSS Custom Properties Level 1](https://www.w3.org/TR/css-variables-1/).

Hợp đồng trong bài:

- `--lc-accent`: màu nền nút và màu nhấn.
- `--lc-on-accent`: màu chữ đi trên nền nhấn.
- `--lc-surface` và `--lc-ink`: cặp nền/chữ của thẻ.
- `--lc-space`: khoảng đệm không âm.
- `--lc-radius`: độ bo góc không âm.

Component dùng fallback ở nơi tiêu thụ:

```css
/* Bên trong shadow tree của thẻ. */
article {
  padding: var(--lc-space, 1rem);
  background: var(--lc-surface, #ffffff);
  color: var(--lc-ink, #17212b);
  border-radius: var(--lc-radius, 0.75rem);
}
```

Cách này phù hợp yêu cầu “cả khu vực kế thừa một theme”. Nếu mọi host tự khai báo giá trị mặc định cho token công khai, declaration cục bộ có thể chặn giá trị kế thừa từ ancestor. Đó có thể là hợp đồng khác với điều bạn muốn.

Lab không khai báo mặc định `--lc-accent` trên từng host. Trang quản lý palette ở khu vực bao ngoài; component quyết định sử dụng palette ở đâu. Khi trang không cung cấp palette, fallback giữ hình thức nền tảng.

Cũng không coi token là kho dữ liệu nghiệp vụ. Trạng thái đã lưu là boolean. Đổi theme không được tự đổi boolean đó.

## 4. part là tên công khai; ::part() là selector của bên dùng

Một phần tử trong shadow tree có thể mang tên qua thuộc tính `part`. Trang chọn bề mặt được công bố bằng selector trên host, chẳng hạn `theme-lesson-card::part(action)`. Nhiều phần tử có thể dùng cùng tên; một phần tử có thể mang nhiều tên. Tên part không phải class. Xem [CSS Shadow Parts Level 1](https://www.w3.org/TR/css-shadow-parts-1/).

```html
<!-- Mảnh minh họa trong shadow tree, không phải trang hoàn chỉnh. -->
<article part="surface">
  <h2 part="heading">Một bài học</h2>
  <button type="button" part="action">Lưu bài</button>
</article>
```

Trang không cần biết heading nằm trong article hay section:

```css
/* Stylesheet của trang sử dụng. */
theme-lesson-card::part(heading) {
  text-decoration: underline;
  text-underline-offset: 0.18em;
}
theme-lesson-card::part(action) {
  border-radius: 999px;
}
```

Giá trị của hợp đồng nằm ở khả năng thay bố cục bên trong mà vẫn giữ `heading` và `action`. Đổi tên hoặc bỏ part đã công bố phải được xem như đổi API, không phải “dọn CSS không ảnh hưởng ai”.

Part không loại bỏ trách nhiệm tích hợp. Trang dùng có thể làm nút khó đọc hoặc không nhìn thấy nếu declaration không phù hợp. Lab chỉ tùy biến màu, khoảng cách, đường viền và kiểu chữ; không ẩn điều khiển chức năng.

## 5. Lồng component cần công bố qua từng lớp

Thẻ có component con `theme-mark`, sở hữu nhãn với tên `chip`. Thẻ công bố nhãn ấy bằng tên `badge`:

```html
<!-- Trong shadow tree của theme-lesson-card. -->
<theme-mark exportparts="chip: badge"></theme-mark>
```

`exportparts` ánh xạ tên trong sang tên ngoài; nhiều ánh xạ phân cách bằng dấu phẩy. Lồng host không tự xuất mọi part con. Không dùng chuỗi `::part()` để lần qua cấu trúc shadow tree. Tra [CSS Shadow Module Level 1: exportparts](https://drafts.csswg.org/css-shadow-1/#exportparts-attr). Đây là Editor’s Draft, không phải khẳng định mọi tính năng trong tài liệu đã triển khai.

Lab không xuất tên `chip` trực tiếp ra trang. Nếu sau này thẻ thay component con bằng span, nhóm viết thẻ vẫn có thể giữ tên `badge`.

Đây là lớp đặt tên cho tích hợp, không phải cơ chế kiểm soát quyền truy cập.

## 6. Ví dụ hoàn chỉnh: cùng dữ liệu, nhiều cách trình bày

### 6.1. Dữ kiện và phạm vi

Trang có hai thẻ độc lập: “DOM theo hợp đồng” và “Sự kiện và trạng thái”. Cả hai ban đầu chưa lưu.

Người dùng có thể đổi palette toàn khu vực, ghi đè khoảng đệm riêng thẻ đầu, bật/tắt CSS part của trang, lưu từng thẻ và đặt lại bài thực hành.

Không có mạng, timer hoặc chuyển động tự chạy. “Lưu” chỉ là trạng thái trong bộ nhớ của lần mở trang, không lưu xuống máy.

Ba quyết định cần đối chiếu:

1. Giá trị theme đi từ ngoài vào; dữ liệu lưu đi qua API. Handler đổi palette không gọi setter `saved`.
2. Trang không tìm node nội bộ để định kiểu. Nó dùng token và tên part.
3. Chỉ có một vùng thông báo của trang. Nhãn trong mỗi thẻ là chữ thông thường, không tạo thêm live region.


### 6.2. Đầu ra và các nhánh cần phân biệt

Sản phẩm là một tệp HTML độc lập, gồm cả CSS, hai định nghĩa phần tử và bộ điều khiển trang. Ngoài hình thức, có thể đối chiếu những bất biến sau:

| Đầu vào / hành động | Đầu ra theo hợp đồng | Phần còn cần quan sát thực |
| --- | --- | --- |
| Mở trang mới | Hai `saved` là false; có hai tên bài khác nhau | Custom element được nâng cấp, bố cục và chữ |
| Lưu thẻ hai rồi đổi palette | Chỉ `secondary.saved` là true; theme đặt ở main | Màu sau kế thừa và cascade |
| Chọn khoảng đệm rộng | Chỉ host đầu nhận inline `--lc-space: 1.5rem` | Padding thực của bề mặt |
| Tắt kiểu part | Bỏ `data-part-style`, không xóa token hoặc boolean | Các declaration nền được dùng thế nào |
| Mất ánh xạ `chip: badge` trong bản sao | Không còn đường xuất tên badge cho trang | Selector ngoài không còn định kiểu nhãn con qua tên ấy |
| Thiếu API phần tử / shadow root | Bộ điều khiển bị disabled và có thông báo; không tạo tương tác giả | Hình thức nội dung nền trong môi trường đó |

Ba lựa chọn đầu là ba kênh độc lập, nên cùng một ca cần nhìn cả trạng thái lẫn CSS. Nhánh không hỗ trợ không giả lập một component tương đương; nhánh bỏ ánh xạ chỉ thay hợp đồng trình bày, không phải lý do đặt lại dữ liệu.

### 6.3. Trang hoàn chỉnh

Lưu toàn bộ khối sau thành `shadow-theme-lab.html` và mở trong trình duyệt hỗ trợ Custom Elements và Shadow DOM. Template là chuỗi hằng do người viết kiểm soát; dữ liệu động đi qua `textContent`, không ghép vào markup.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hợp đồng giao diện của thẻ bài học</title>
  <style>
    body {
      margin: 0;
      padding: 1.25rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #17212b;
      background: #f2f4f7;
    }
    main { max-width: 58rem; margin-inline: auto; }
    fieldset {
      display: grid;
      gap: 0.65rem;
      padding: 1rem;
      margin-block: 1rem;
    }
    label { display: block; }
    select, button { font: inherit; }
    select { max-width: 100%; }
    button { padding: 0.5rem 0.8rem; }
    :focus-visible { outline: 3px solid #17212b; outline-offset: 4px; }
    #cards { display: grid; gap: 1rem; margin-block: 1.25rem; }
    theme-lesson-card { display: block; }

    #lab[data-theme="ocean"] {
      --lc-accent: #244d72;
      --lc-on-accent: #ffffff;
      --lc-surface: #ffffff;
      --lc-ink: #17212b;
    }
    #lab[data-theme="berry"] {
      --lc-accent: #65365f;
      --lc-on-accent: #ffffff;
      --lc-surface: #fff8fd;
      --lc-ink: #291e29;
    }
    #lab[data-part-style] theme-lesson-card::part(action) {
      border-radius: 999px;
      padding-inline: 1.1rem;
    }
    #lab[data-part-style] theme-lesson-card::part(heading) {
      text-decoration: underline;
      text-underline-offset: 0.18em;
    }
    #lab[data-part-style] theme-lesson-card::part(badge) {
      border-style: dashed;
      border-width: 2px;
    }
    #lab[data-part-style] theme-lesson-card::part(action):hover {
      text-decoration: underline;
    }
    #status { min-height: 3.2em; }
    #support { font-size: 0.95rem; }
  </style>
</head>
<body>
<main id="lab" data-theme="ocean" data-part-style>
  <h1>Hợp đồng giao diện của thẻ bài học</h1>
  <p>
    Hai thẻ dùng cùng định nghĩa. Theme không thay đổi việc bài đã lưu hay chưa.
    Dữ liệu chỉ tồn tại trong lần mở trang này.
  </p>
  <fieldset id="controls">
    <legend>Lựa chọn trình bày</legend>
    <label for="palette">Palette của toàn khu vực</label>
    <select id="palette">
      <option value="ocean">Xanh biển</option>
      <option value="berry">Tím quả mọng</option>
    </select>
    <label for="spacing">Khoảng đệm của riêng thẻ đầu</label>
    <select id="spacing">
      <option value="inherit">Theo mặc định của component</option>
      <option value="compact">Gọn: 0.65rem</option>
      <option value="roomy">Rộng: 1.5rem</option>
    </select>
    <label>
      <input id="part-style" type="checkbox" checked>
      Áp dụng kiểu part do trang cung cấp
    </label>
    <button id="reset" type="button">Đặt lại bài thực hành</button>
  </fieldset>
  <p id="support"></p>
  <section id="cards" aria-label="Hai bài học minh họa">
    <theme-lesson-card id="primary" lesson-title="DOM theo hợp đồng">
      <p>Phân chia trách nhiệm giữa trang và component.</p>
    </theme-lesson-card>
    <theme-lesson-card id="secondary" lesson-title="Sự kiện và trạng thái">
      <p>Đọc thay đổi dữ liệu mà không dựa vào màu sắc.</p>
    </theme-lesson-card>
  </section>
  <p id="status" role="status">Sẵn sàng thử các lựa chọn trình bày.</p>
</main>
<script>
(() => {
  "use strict";

  const lab = document.getElementById("lab");
  const controls = document.getElementById("controls");
  const support = document.getElementById("support");
  const status = document.getElementById("status");

  if (!window.customElements || !HTMLElement.prototype.attachShadow) {
    controls.disabled = true;
    support.textContent =
      "Thiếu Custom Elements hoặc Shadow DOM; chỉ hiển thị nội dung nền.";
    status.textContent = "Không chạy phần tương tác component trong môi trường này.";
    return;
  }

  const markTemplate = document.createElement("template");
  markTemplate.innerHTML = `
    <style>
      :host { display: inline-block; font: inherit; }
      span {
        display: inline-block;
        border: 1px solid currentColor;
        border-radius: 0.35rem;
        padding: 0.15rem 0.55rem;
        font-size: 0.875em;
      }
    </style>
    <span part="chip"></span>
  `;

  class ThemeMark extends HTMLElement {
    #text;

    constructor() {
      super();
      const root = this.attachShadow({ mode: "open" });
      root.append(document.importNode(markTemplate.content, true));
      this.#text = root.querySelector("span");
      this.#text.textContent = "Chưa lưu";
    }

    set label(value) {
      if (typeof value !== "string") {
        throw new TypeError("label phải là chuỗi.");
      }
      this.#text.textContent = value;
    }
  }

  customElements.define("theme-mark", ThemeMark);

  const cardTemplate = document.createElement("template");
  cardTemplate.innerHTML = `
    <style>
      :host { display: block; font: inherit; }
      *, *::before, *::after { box-sizing: border-box; }
      article {
        padding: var(--lc-space, 1rem);
        border: 1px solid #8995a2;
        border-inline-start: 0.4rem solid var(--lc-accent, #244d72);
        border-radius: var(--lc-radius, 0.75rem);
        background: var(--lc-surface, #ffffff);
        color: var(--lc-ink, #17212b);
      }
      h2 {
        margin-block: 0 0.6rem;
        font-size: 1.2rem;
        color: var(--lc-accent, #244d72);
      }
      .row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.7rem;
        margin-block-start: 1rem;
      }
      button {
        font: inherit;
        padding: 0.55rem 0.8rem;
        border: 2px solid transparent;
        border-radius: 0.35rem;
        color: var(--lc-on-accent, #ffffff);
        background: var(--lc-accent, #244d72);
        cursor: pointer;
      }
      button:focus-visible {
        outline: 3px solid #17212b;
        outline-offset: 4px;
      }
    </style>
    <article part="surface">
      <h2 part="heading"></h2>
      <slot></slot>
      <div class="row">
        <button type="button" part="action" aria-pressed="false">Lưu bài</button>
        <theme-mark exportparts="chip: badge"></theme-mark>
      </div>
    </article>
  `;

  class ThemeLessonCard extends HTMLElement {
    static observedAttributes = ["lesson-title"];
    #heading;
    #button;
    #mark;
    #saved = false;

    constructor() {
      super();
      const root = this.attachShadow({ mode: "open" });
      root.append(document.importNode(cardTemplate.content, true));
      this.#heading = root.querySelector("h2");
      this.#button = root.querySelector("button");
      this.#mark = root.querySelector("theme-mark");
      this.#button.addEventListener("click", () => {
        this.saved = !this.#saved;
        this.dispatchEvent(new CustomEvent("lesson-save-change", {
          bubbles: true,
          composed: true,
          detail: Object.freeze({
            title: this.lessonTitle,
            saved: this.#saved
          })
        }));
      });
    }

    connectedCallback() {
      this.#render();
    }

    attributeChangedCallback(name, oldValue, newValue) {
      if (name === "lesson-title" && oldValue !== newValue) {
        this.#render();
      }
    }

    get lessonTitle() {
      return this.getAttribute("lesson-title")?.trim() || "Bài học chưa đặt tên";
    }

    get saved() {
      return this.#saved;
    }

    set saved(value) {
      if (typeof value !== "boolean") {
        throw new TypeError("saved phải là boolean.");
      }
      this.#saved = value;
      this.#render();
    }

    #render() {
      this.#heading.textContent = this.lessonTitle;
      this.#button.textContent = "Lưu bài";
      this.#button.setAttribute("aria-pressed", String(this.#saved));
      this.#mark.label = this.#saved ? "Đã lưu" : "Chưa lưu";
    }
  }

  customElements.define("theme-lesson-card", ThemeLessonCard);

  const primary = document.getElementById("primary");
  const secondary = document.getElementById("secondary");
  const palette = document.getElementById("palette");
  const spacing = document.getElementById("spacing");
  const partStyle = document.getElementById("part-style");
  const reset = document.getElementById("reset");

  const recognizesPart = window.CSS?.supports?.(
    "selector(theme-lesson-card::part(action))"
  ) === true;
  support.textContent = recognizesPart
    ? "Bộ phân tích CSS nhận cú pháp ::part(). Vẫn cần quan sát kiểu thực tế."
    : "Chưa xác nhận cú pháp ::part(); giữ giao diện nền và thử token trước.";

  function report(message) {
    status.textContent = message;
  }

  function applyPalette() {
    const selected = palette.value;
    if (selected !== "ocean" && selected !== "berry") {
      report("Palette không thuộc lựa chọn của bài; không thay đổi giao diện.");
      return;
    }
    lab.setAttribute("data-theme", selected);
    report(selected === "ocean"
      ? "Đã chọn palette xanh biển; trạng thái lưu được giữ nguyên."
      : "Đã chọn palette tím; trạng thái lưu được giữ nguyên.");
  }

  function applySpacing() {
    const values = { compact: "0.65rem", roomy: "1.5rem" };
    if (spacing.value === "inherit") {
      primary.style.removeProperty("--lc-space");
      report("Thẻ đầu dùng lại khoảng đệm nền của component.");
      return;
    }
    if (!Object.hasOwn(values, spacing.value)) {
      report("Khoảng đệm không thuộc lựa chọn của bài; không thay đổi.");
      return;
    }
    primary.style.setProperty("--lc-space", values[spacing.value]);
    report("Đã đổi khoảng đệm riêng thẻ đầu; thẻ thứ hai không bị ghi đè.");
  }

  palette.addEventListener("change", applyPalette);
  spacing.addEventListener("change", applySpacing);
  partStyle.addEventListener("change", () => {
    lab.toggleAttribute("data-part-style", partStyle.checked);
    report(partStyle.checked
      ? "Đã bật các quy tắc part của trang."
      : "Đã tắt các quy tắc part; token và chức năng vẫn giữ nguyên.");
  });

  lab.addEventListener("lesson-save-change", (event) => {
    if (event.target !== primary && event.target !== secondary) return;
    const { title, saved } = event.detail;
    report(saved ? `Đã lưu “${title}” trong lần mở trang này.`
                 : `Đã bỏ lưu “${title}”.`);
  });

  reset.addEventListener("click", () => {
    palette.value = "ocean";
    spacing.value = "inherit";
    partStyle.checked = true;
    lab.setAttribute("data-theme", "ocean");
    lab.setAttribute("data-part-style", "");
    primary.style.removeProperty("--lc-space");
    primary.saved = false;
    secondary.saved = false;
    report("Đã đặt lại palette, kiểu part, khoảng đệm và trạng thái hai thẻ.");
  });
})();
</script>
</body>
</html>
```

### 6.4. Đọc đường đi của thay đổi

**Palette:** handler chỉ đặt `data-theme` trên main. Quy tắc trang chọn cặp màu sẵn có. Component không cần observer hoặc JavaScript sao chép màu xuống node.

**Khoảng đệm:** handler chỉ ghi token trên host đầu. Nó không sửa `article.style.padding`, không thay stylesheet nội bộ và không đụng thẻ thứ hai. Chọn mặc định gọi `removeProperty()`. Ghi/xóa declaration dựa trên [CSSOM: CSSStyleDeclaration](https://drafts.csswg.org/cssom/#the-cssstyledeclaration-interface); xóa declaration inline không xóa mọi giá trị đến từ stylesheet.

**Kiểu part:** checkbox chỉ thêm/bỏ điều kiện ở trang. Nó không xóa tên part, không đổi palette và không đăng ký lại custom element.

**Lưu:** listener nội bộ thay boolean, render chữ/nút và phát sự kiện trên host. Trang không đoán trạng thái từ “nút nào nền tím”.

**Đặt lại:** đây là hành động tổng hợp được công bố rõ. Nó chủ động đặt lại cả trình bày lẫn dữ liệu minh họa, khác riêng việc chọn lại palette.

### 6.5. Các giới hạn đã chọn

Lab dùng hai tên custom element cố định, giả định mở trang mới chưa có định nghĩa chiếm tên. Không trình diễn nhiều phiên bản hoặc scoped registry.

Constructor dựng shadow tree và listener của instance. Đọc thuộc tính host xảy ra khi render sau đó. Những giới hạn callback dựa trên [WHATWG: yêu cầu custom element](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance). Trang chỉ gán property sau đăng ký; không triển khai phát lại property gán sớm.

Listener nằm trên nút nội bộ, không trên window/document. Nối lại cùng instance không dựng nút hoặc gắn listener đó lần nữa. Mã khác tự ý thay shadow tree nằm ngoài hợp đồng.

Setter `saved` dùng cho lệnh chương trình không phát sự kiện hành động người dùng. Reset vì vậy không tạo thêm hai thông báo “đã bỏ lưu”.

`CSS.supports()` chỉ cung cấp tín hiệu cú pháp. True không chứng minh selector khớp, declaration thắng cascade, layout đúng hoặc công nghệ hỗ trợ đọc đúng.

## 7. Khi màu không đổi: chẩn đoán theo câu hỏi

Trước khi thêm `!important`, ghi lại:

1. Bên dùng muốn thay token hay declaration của part?
2. Giá trị được đặt ở node nào?
3. Component tiêu thụ đúng token hoặc xuất đúng tên part không?
4. Declaration nào quyết định thuộc tính đang quan sát?

Thẻ thứ hai không đổi khoảng đệm là đúng yêu cầu, vì declaration inline chỉ nằm ở thẻ đầu. Nếu cả hai cùng đổi, kiểm tra handler có đặt token lên ancestor hay không.

Đặt `--lc-space: blue` là dữ liệu ngoài hợp đồng, không phải chế độ “mặc định gọn”. Bỏ declaration sai rồi chọn giá trị có đơn vị của lab. Đừng coi fallback là bộ lọc kiểu.

Với part, kiểm tra tên host, tên công khai, điều kiện trang và đường xuất. Trong lab, `badge` là tên công khai; `chip` thuộc component con. Selector `theme-lesson-card::part(chip)` không biểu đạt hợp đồng của trang.

### 7.1. Cascade không chỉ là specificity

Khi declaration cùng áp dụng cho một phần tử nhưng thuộc các ngữ cảnh đóng gói khác nhau, normal và important có thứ tự ngữ cảnh khác nhau: normal ưu tiên ngoài, important ưu tiên trong. Specificity không phải bước duy nhất. Xem [CSS Cascade Level 6: thứ tự cascade](https://drafts.csswg.org/css-cascade-6/#cascade-sort).

Lab tránh `!important` ở cả hai phía để tùy biến dễ hiểu. Đây không phải phát biểu mọi CSS ngoài luôn thắng bất kể origin, layer hoặc inline.

Với lỗi thật, ghi Matched Rules/Computed của đúng phần tử: declaration thắng, declaration bị gạch và context của chúng. Không có trình duyệt thì để cascade là chưa kiểm tra. Object giả không thay thế bộ máy CSS.

## 8. Hợp đồng nhỏ nhưng có ích

Công bố nhiều token nhưng không giải thích token đi đâu sẽ làm bên dùng khó tích hợp. Bộ tên nhỏ với ví dụ trước/sau thường dễ sử dụng hơn.

| Tên công khai | Ý nghĩa trong lab | Điều không cam kết |
| --- | --- | --- |
| `--lc-accent` | Nhấn heading, viền và nền nút | Không tự chọn màu chữ |
| `--lc-on-accent` | Chữ nút | Không quyết định trạng thái lưu |
| `--lc-surface`, `--lc-ink` | Cặp nền/chữ chính | Không tự thành chế độ tối |
| `--lc-space` | Khoảng đệm bề mặt | Không đổi mọi khoảng cách |
| `--lc-radius` | Bo bề mặt | Không mặc nhiên bo nút |
| `surface` | Bề mặt thẻ | Không bảo đảm luôn là article |
| `heading` | Tiêu đề | Không công bố class nội bộ |
| `action` | Nút lưu/bỏ lưu | Không thay hành vi bằng CSS |
| `badge` | Nhãn chữ trạng thái | Không xuất tên chip trực tiếp |

Nếu token tác động nhiều bề mặt, ghi rõ. Nếu có cả khoảng đệm bề mặt và khoảng đệm nút, đặt tên khác nhau. Đừng buộc người dùng đọc toàn bộ CSS để đoán.

Đổi flex sang grid có thể giữ hợp đồng. Bỏ `action`, đổi `--lc-space` thành chiều rộng hoặc để `badge` trỏ sang bề mặt khác thì có thể làm người dùng hỏng tích hợp. Cần bản dùng mẫu kiểm tra chính tên công khai, không chỉ ảnh component đứng một mình.

## 9. Theme phải đi cùng kiểm tra thao tác

Thay theme không chỉ xem ảnh đẹp. Chữ cần đọc được ở các trạng thái; focus phải nhìn thấy khi thao tác bàn phím. Không xóa outline chỉ để ảnh “sạch”. Xem [WAI: Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html).

Với chữ thông thường, mốc tương phản tối thiểu thường dùng là 4.5:1; chữ lớn theo định nghĩa WCAG có mốc 3:1 cùng các ngoại lệ cụ thể. Dùng [WAI: Contrast Minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) để chọn đúng trường hợp.

Palette trong lab là dữ liệu thực hành, không phải xác nhận toàn trang đạt WCAG. Khi đo, ghi màu thực sau cascade, nền thực, cỡ/chất chữ và kết quả. Chạy lại hành trình với phóng to chữ hoặc chế độ hiển thị cần hỗ trợ.

Trạng thái lưu có chữ và `aria-pressed`, không chỉ màu. Nhãn nút toggle giữ nguyên “Lưu bài” khi bật/tắt; đây là lựa chọn theo [WAI APG: Button Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/button/). Đổi màu không chủ ý thay tên hoặc thứ tự focus. Tuy vậy, kết quả bàn phím/công nghệ hỗ trợ phải quan sát trên tổ hợp thực tế.

## 10. Ma trận tự kiểm tra và giới hạn bằng chứng

Đây là kế hoạch, không phải nhật ký đã chạy. Bổ sung hệ điều hành, trình duyệt, zoom, theme và kết quả quan sát khi thực hiện.

| Ca | Thao tác | Kỳ vọng theo hợp đồng |
| --- | --- | --- |
| 1 | Mở trang mới | Hai thẻ có tên khác nhau, đều chưa lưu |
| 2 | Chọn palette tím | Hai thẻ nhận màu mới; dữ liệu không đổi |
| 3 | Chọn khoảng đệm rộng | Chỉ thẻ đầu đổi |
| 4 | Chọn lại mặc định | Declaration inline của token được bỏ |
| 5 | Tắt kiểu part | Kiểu nền còn; token còn hiệu lực |
| 6 | Bật lại kiểu part | Action, heading, badge nhận kiểu trang |
| 7 | Lưu thẻ đầu | Chỉ thẻ đầu đổi trạng thái; trang có phản hồi |
| 8 | Đổi palette sau ca 7 | Thẻ đầu vẫn lưu, thẻ hai vẫn chưa lưu |
| 9 | Tab qua điều khiển | Thấy focus, còn đường đi tiếp |
| 10 | Đặt lại | Các lựa chọn và hai trạng thái về ban đầu |
| 11 | Bỏ exportparts trong bản sao | Tùy biến badge ngoài mất đường xuất |
| 12 | Bỏ token palette trong bản sao | Nơi tiêu thụ có hình thức nền |
| 13 | Màn hình hẹp/phóng to chữ | Chữ và điều khiển còn dùng được |
| 14 | Trình đọc màn hình | Kiểm tra tên/trạng thái/phản hồi thực tế |

Phân biệt các lớp:

- Đọc mã/cú pháp giúp tìm script chưa đóng, ID sai hoặc tên không khớp.
- Mock ứng dụng có thể kiểm tra handler chọn host, reset bỏ declaration và kiểu dữ liệu setter. Phải chỉ ra phần nào là fixture.
- Trình duyệt thật cần cho cascade, kế thừa, khớp/chuyển tiếp part, layout và focus.
- Công nghệ hỗ trợ thật cần để ghi điều được đọc trong tổ hợp cụ thể.
- Đánh giá khả năng tiếp cận cần phạm vi/tiêu chí đầy đủ, không suy từ một ca hoặc một công cụ.

Chạy script bằng Node không xác nhận `::part()` hoạt động. Trả sẵn true từ `CSS.supports()` trong mock chỉ kiểm tra nhánh chương trình, không tạo bằng chứng hỗ trợ CSS.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể gặp | Cách sửa trong bài |
| --- | --- | --- |
| Theme ancestor không tới thẻ | Token cục bộ che kế thừa | Kiểm tra host, dùng mặc định tại nơi tiêu thụ nếu đúng hợp đồng |
| Token có giá trị nhưng thuộc tính sai | Sai miền giá trị | Kiểm tra tên/kiểu, không dựa vào fallback để lọc kiểu |
| Part không có tác dụng | Nhầm host/tên/điều kiện | Đối chiếu từng lớp trước tăng specificity |
| Badge con không đổi | Thiếu ánh xạ | Kiểm tra `chip: badge` |
| CSS phụ thuộc class nội bộ | Trang biết quá nhiều cấu trúc | Chuyển nhu cầu sang token/part |
| Theme làm mất trạng thái | Tái tạo instance hoặc đặt lại dữ liệu | Chỉ đổi cấu hình trình bày |
| Ghi đè một thẻ ảnh hưởng cả hai | Token đặt trên ancestor | Ghi đúng host, dùng thẻ đối chứng |
| Reset không về mặc định | Đổi select nhưng chưa xóa inline | Gọi removeProperty đúng host |
| Không thấy focus | Tùy biến xóa hoặc làm chìm outline | Khôi phục chỉ báo, thử bàn phím |
| Chữ khó đọc | Thay nền, quên màu chữ | Đánh giá cặp màu thực |
| Nhận cú pháp nhưng màn hình sai | Nhầm parse với cascade/render | Quan sát matched/computed rules |
| Bản mới làm trang dùng hỏng | Đổi token/part công khai tùy tiện | Có hợp đồng và ca hồi quy |

Bảng là đường chẩn đoán, không kết luận mọi lỗi có một nguyên nhân. Với lỗi thật, ghi được đầu vào, node, declaration và thao tác tái hiện trước khi sửa.

## Bài thực hành

Các bài độc lập, làm trên bản sao mới của tệp lab với dữ liệu giả. Phần yêu cầu trình duyệt phải ghi rõ môi trường và những bước chưa chạy; không dùng kết quả mock thay cho computed style.

### Bài 1: Thêm token hẹp

Thêm `--lc-action-radius` cho độ bo nút nền. Thẻ đầu dùng `0.2rem`, thẻ hai không có declaration riêng.

Đầu ra: nêu fallback, không đổi ý nghĩa `--lc-radius`, thử khi kiểu part bật và tắt; giải thích vì sao declaration trực tiếp trên part có thể quyết định giá trị nhìn thấy. Ghi dự đoán tách riêng kết quả đã quan sát.

### Bài 2: Đổi cấu trúc nhưng giữ API

Trong bản sao, bọc heading bằng một node mới và đổi article thành section. Giữ tên part công khai, sửa selector nội bộ tương ứng.

Đầu ra: cung cấp mảnh template và CSS cần sửa, trong khi CSS trang dùng không sửa; lưu/reset còn hoạt động, heading còn ý nghĩa. Nêu một đổi nội bộ và một đổi có thể làm vỡ hợp đồng.

### Bài 3: Chuyển tiếp thêm tên

Thêm một bề mặt trang trí trong template hằng của theme-mark và xuất qua thẻ ngoài bằng tên mới. Giữ badge.

Đầu ra: mô tả hai ánh xạ, markup và CSS trang; trang chỉ biết tên ngoài, không lần qua hai shadow root. Có ca bỏ ánh xạ mới để xác định tùy biến nào mất mà badge vẫn giữ.

### Bài 4: Theme không đổi dữ liệu

Bắt đầu hai thẻ chưa lưu. Lưu thẻ hai, đổi palette hai lần, đổi khoảng đệm thẻ đầu, tắt kiểu part. Không gọi reset.

Đầu ra: bảng boolean của cả hai thẻ sau từng bước và vị trí cấu hình trình bày đã đổi. Nếu boolean đổi ở thao tác trình bày, chỉ ra ranh giới handler cần sửa; không đọc màu để khôi phục dữ liệu.

### Bài 5: Báo cáo lỗi có ích

Trong bản sao, cố ý chọn màu chữ nút khó đọc ở palette tím. Dùng dữ liệu giả.

Đầu ra: báo cáo gồm môi trường, bước tái hiện, token, màu computed của cặp nền/chữ, ảnh hoặc quan sát có vị trí, kết quả đo nếu đã đo, phạm vi sửa và ca hồi quy bàn phím. Phân biệt dự đoán với quan sát thật; chưa đo thì ghi chưa đo, không kết luận toàn bộ WCAG từ ca này.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

Trong quy tắc button của `cardTemplate`, thay riêng border-radius bằng:

```css
button {
  border-radius: var(--lc-action-radius, 0.35rem);
}
```

Giữ các declaration button khác. Trong stylesheet trang, thêm:

```css
#primary { --lc-action-radius: 0.2rem; }
```

Không sửa `--lc-radius` vì token cũ thuộc bề mặt thẻ, không phải nút. Khi tắt kiểu part và không có ghi đè khác, dự đoán nút thẻ đầu dùng 0.2rem, nút thẻ hai dùng 0.35rem. Khi bật lại kiểu part trong đúng lab, trang có declaration normal `border-radius: 999px` lên action, nên giá trị token không nhất thiết quyết định border-radius cuối. Nó vẫn tồn tại nhưng declaration tiêu thụ token không thắng.

Hai dự đoán này cần kiểm tra Matched Rules/Computed trên nút trong trình duyệt mục tiêu. Không được coi giá trị chuỗi đọc từ host là giá trị computed của nút.

### Đáp án Bài 2

Một mảnh thay thế cho phần markup trong `cardTemplate` là:

```html
<section class="panel" part="surface">
  <div class="heading-wrap"><h2 part="heading"></h2></div>
  <slot></slot>
  <div class="row">
    <button type="button" part="action" aria-pressed="false">Lưu bài</button>
    <theme-mark exportparts="chip: badge"></theme-mark>
  </div>
</section>
```

Chuyển toàn bộ declaration của quy tắc `article` trong cùng template sang `.panel`; giữ quy tắc h2, button và .row. Không sửa stylesheet trang: selector part không hỏi bề mặt là article hay section. Các truy vấn h2, button và theme-mark trong class vẫn tìm đúng một node mỗi loại, nên không cần đổi API.

Kiểm tra tên bài, slot, hai lần toggle và reset, rồi thử lại kiểu part. Đổi node bọc nhưng giữ trách nhiệm `surface` là đổi nội bộ. Bỏ part action hoặc gán action cho một node trang trí khác có thể làm hỏng bên sử dụng dù tên class trông “sạch” hơn. Phân cấp heading và cấu trúc section vẫn cần kiểm tra trong trang thật.

### Đáp án Bài 3

Trong template hằng của theme-mark, giữ span chip và thêm một node không mang nội dung thông tin riêng:

```html
<span part="chip"></span>
<i part="dot" aria-hidden="true"></i>
```

Trong template của theme-lesson-card, sửa host con thành:

```html
<theme-mark exportparts="chip: badge, dot: indicator"></theme-mark>
```

Trang dùng chỉ viết tên công khai trên thẻ ngoài:

```css
theme-lesson-card::part(indicator) {
  display: inline-block;
  inline-size: 0.45rem;
  block-size: 0.45rem;
  margin-inline-start: 0.3rem;
  border-radius: 50%;
  background: currentColor;
}
```

Ánh xạ thứ nhất giữ chip thành badge; ánh xạ thứ hai công bố dot thành indicator. Bỏ riêng `dot: indicator` phải làm mất đường tùy biến indicator từ trang, nhưng chip:badge và chữ “Đã lưu/Chưa lưu” vẫn còn. Node mới chỉ trang trí nên ẩn khỏi cây tiếp cận; trạng thái không được truyền chỉ bằng chấm hoặc màu.

Mã chọn span của ThemeMark vẫn đúng vì node mới là i. Không truy vấn vào shadow root để CSS hoạt động; việc kiểm tra selector/hiển thị cần trình duyệt thật.

### Đáp án Bài 4

| Bước | primary.saved | secondary.saved | Cấu hình trình bày thay đổi |
| --- | --- | --- | --- |
| Mở mới | false | false | Theme ocean, part bật, không có inline space |
| Bấm Lưu bài của thẻ hai | false | true | Không bắt buộc đổi theme |
| Chọn berry | false | true | data-theme trên main |
| Chọn ocean | false | true | data-theme trên main |
| Chọn khoảng đệm rộng thẻ đầu | false | true | Inline token trên primary |
| Tắt kiểu part | false | true | Bỏ data-part-style trên main |

Listener click nội bộ là nơi đổi saved ở hành trình này. Các handler palette/spacing/part chỉ thay cấu hình trình bày. Nếu dữ liệu đổi, kiểm tra có gọi reset, dựng lại instance hoặc gọi setter saved trong handler trình bày không. Sửa ranh giới đó thay vì suy boolean từ màu nền.

Khi kiểm tra bằng code có thể đọc property công khai sau từng bước; muốn kết luận màu/khoảng cách đúng vẫn cần quan sát CSS thực. Reset là ca riêng, có chủ ý đưa cả hai boolean về false.

### Đáp án Bài 5

Một báo cáo mẫu chưa thực thi cần ghi rõ là dự thảo kiểm thử:

- Phạm vi: bản sao lab, palette berry, chữ nút của hai thẻ.
- Chuẩn bị: đổi riêng token chữ trên main của berry thành cùng màu với token accent hiện tại; không đưa thay đổi này vào bản dùng thật.
- Bước tái hiện: mở mới, chọn berry, đi tới nút Lưu bài bằng bàn phím.
- Kỳ vọng thiết kế: chữ nút và chỉ báo focus có thể phân biệt trên nền; chức năng và boolean không bị đổi.
- Quan sát: **chưa chạy** cho đến khi có trình duyệt. Ghi màu foreground/background computed, declaration quyết định chúng, trạng thái hover/focus và ảnh khi thực hiện.
- Đo tương phản: **chưa đo**. Khi đo, ghi công cụ, hai màu thực, cỡ/chất chữ và trường hợp tiêu chí áp dụng; không tự điền tỷ lệ từ tên palette.
- Phạm vi sửa dự kiến: khôi phục token chữ berry của lab về `#ffffff`, rồi đo và thử lại; nếu có declaration khác thắng thì sửa đúng nguồn đó.
- Hồi quy: cả ocean/berry, part bật/tắt, hai trạng thái lưu, focus bàn phím, phóng to chữ. Kiểm tra AT riêng nếu phạm vi yêu cầu.

Báo cáo có ích vì phân biệt giá trị được khai báo, màu thực sau cascade và phép đo. Một ca được sửa không chứng minh toàn bộ trang đạt WCAG; mọi ô chưa chạy phải giữ là chưa chạy.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao đặt mặc định của mọi token công khai lên từng host có thể làm theme ancestor không đi tới component?
2. `var(--lc-space, 1rem)` có tự đổi sang 1rem khi `--lc-space` đang là `blue` không? Vì sao?
3. Tên part có phải class nội bộ hay một định danh duy nhất như id không? Điều gì xảy ra nếu đổi tên part đã công bố?
4. Vì sao trang chọn badge trên thẻ ngoài thay vì chip của component con? Cần thay gì nếu muốn công bố thêm một part con?
5. `CSS.supports("selector(theme-lesson-card::part(action))")` trả true có xác nhận nút đã có style đúng và dùng được bằng bàn phím không?
6. Vì sao chọn lại palette khác với reset, dù cuối cùng chúng có thể cùng đưa màu về ocean?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Custom properties chưa đăng ký thường kế thừa khi node không có giá trị cục bộ quyết định khác. Declaration mặc định trên mỗi host cung cấp giá trị ở chính node đó, nên nó có thể thay giá trị vốn được kế thừa từ ancestor. Đặt fallback ở nơi tiêu thụ giúp giữ kênh theme kế thừa của hợp đồng lab.
2. Không. Chuỗi blue có thể tồn tại như giá trị custom property nhưng không hợp lệ khi thay vào padding. Fallback trong var không phải bộ kiểm tra miền độ dài; phải bỏ/sửa declaration sai và kiểm tra computed style của thuộc tính đích.
3. Không. part là tên công khai cho việc chọn phần tử từ ngoài shadow tree; một phần tử có thể mang nhiều tên và nhiều phần tử có thể cùng tên. Đổi tên hoặc trách nhiệm part làm bên dùng có nguy cơ mất hoặc sai tùy biến nên cần coi như thay API.
4. Component ngoài chủ động ánh xạ chip thành badge qua exportparts. Trang chỉ dựa vào tên ngoài đã được hứa; muốn thêm bề mặt con cần khai báo part bên trong và công bố ánh xạ qua lớp ngoài tương ứng, rồi thêm ca hồi quy cho selector trang.
5. Không. Nó chỉ là tín hiệu bộ phân tích nhận cú pháp điều kiện. Khớp selector, thứ tự cascade, màu thực, layout, focus và AT là các câu hỏi khác, cần kiểm tra riêng trên môi trường thật.
6. Palette chỉ điều khiển trình bày nên phải giữ các boolean saved. Reset của lab có hợp đồng rộng hơn: đưa lựa chọn, declaration inline và trạng thái hai thẻ về ban đầu. Hình ảnh cuối giống nhau không có nghĩa tác dụng phụ giống nhau.

</details>

## Checklist trước khi xuất bản

- [ ] Phân loại từng yêu cầu thành token giá trị, part bề mặt hoặc API hành vi.
- [ ] Mỗi token ghi rõ miền giá trị, nơi tiêu thụ và fallback; không gọi fallback là bộ lọc kiểu.
- [ ] Theme ancestor không bị giá trị mặc định cục bộ trên host che ngoài hợp đồng.
- [ ] Selector trang chỉ dùng tên part công khai, không phụ thuộc class hoặc tag nội bộ.
- [ ] Mỗi lớp component lồng công bố đúng ánh xạ cần dùng; có ca bỏ riêng một ánh xạ.
- [ ] Ghi đè một host không đổi thẻ đối chứng ngoài ý muốn; xóa inline được kiểm tra riêng với kế thừa.
- [ ] Đổi palette/spacing/part không dựng lại instance và không đổi boolean saved.
- [ ] Nút toggle giữ nhãn ổn định, trạng thái có chữ và aria-pressed, không chỉ màu.
- [ ] Ghi Matched Rules/Computed khi xác nhận CSS; không dùng CSS.supports hoặc mock thay kết quả render.
- [ ] Kiểm tra cả part bật/tắt, fallback, reset và nối lại cùng instance trên trình duyệt mục tiêu.
- [ ] Ghi kết quả tương phản, focus bàn phím và tổ hợp AT thực tế; ca chưa chạy không đánh dấu đạt.
- [ ] Token/part công khai có ca hồi quy và danh sách thay đổi API trước khi xuất bản.

## 11. Điều cần mang theo

API giao diện tốt cho phép bên dùng thay đổi điều đã được hứa mà không phải biết cấu trúc nội bộ. Token là đầu vào giá trị; part là tên bề mặt; exportparts là quyết định công bố qua lớp lồng; property/sự kiện giữ trách nhiệm dữ liệu.

Khi thêm tùy biến, hỏi: đây là giá trị cần tên, bề mặt cần công bố hay hành vi cần API riêng? Sau đó có thẻ đối chứng và ca trạng thái để nhận ra thay đổi lan ngoài ý muốn.

## Tài liệu tham khảo

- [CSS Custom Properties Level 1](https://www.w3.org/TR/css-variables-1/): kế thừa, var và giá trị không hợp lệ.
- [CSS Shadow Parts Level 1](https://www.w3.org/TR/css-shadow-parts-1/): part và ::part; bản công bố là Working Draft.
- [CSS Shadow Module Level 1](https://drafts.csswg.org/css-shadow-1/): bản biên tập hợp nhất, có chuyển tiếp part.
- [CSS Cascade Level 6](https://drafts.csswg.org/css-cascade-6/#cascade-sort): ngữ cảnh đóng gói và thứ tự cascade.
- [CSSOM](https://drafts.csswg.org/cssom/#the-cssstyledeclaration-interface): ghi/xóa declaration từ JavaScript.
- [WHATWG Custom Elements](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance): constructor/callback.
- [WAI Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html) và [Contrast Minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html): mục tiêu kiểm tra giao diện.
- [WAI APG: Button Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/button/): nhãn ổn định và aria-pressed cho nút toggle.
