# Đọc kiểu đã tính toán với getComputedStyle

> **Trọng tâm:** Chọn đúng phần tử, property và mốc để đọc bằng chứng kiểu dáng, rồi giữ riêng khai báo, giá trị phân giải và hình học. Nguyên tắc cốt lõi là lưu các chuỗi và số cần đối chiếu, không coi object live hay một màu đang hiển thị là bản chụp của trạng thái ứng dụng.

## Mục tiêu học tập

- Phân biệt khai báo inline, resolved value, rule nguồn và số đo hình học khi chẩn đoán cùng một phần tử.
- Chọn tên property và xử lý chuỗi CSS theo hợp đồng, không tự coi từ khóa hoặc phần trăm là pixel.
- Thiết kế snapshot primitive để đối chiếu nhiều mốc mà không giữ nhầm object kiểu đang sống.
- Tính và kiểm chứng kích thước của fixture có box sizing, padding, border và transform đã xác định.
- Xử lý riêng đích không hợp lệ, lựa chọn ngoài hợp đồng và instance đã hết vòng đời trước khi công bố báo cáo.

Một thẻ bài học có màu xanh trên màn hình nhưng `card.style.color` lại là chuỗi rỗng. Sau khi đổi class, một object đã lưu trong Console hiện ra giá trị mới; người kiểm thử tưởng rằng bản chụp cũ đã bị ghi đè. Một phép đọc `width` cho kết quả khác hình chữ nhật đo được, dù không có exception nào. Ba tình huống này cần những loại bằng chứng khác nhau, không phải thêm một lần gán inline style để “sửa cho khớp”.

Trong chương **Kiểu dáng và bố cục** của JavaScript Browser Platform, bài này tập trung vào việc đọc một tập giá trị kiểu dáng tại đúng phần tử và đúng mốc. Ví dụ dùng DOM, nút HTML gốc và dữ liệu tại trang; không gọi dịch vụ ngoài, không lưu vào thiết bị và không yêu cầu quyền bên ngoài. Các dữ kiện và giới hạn của sản phẩm mẫu chỉ dành cho tình huống thử nghiệm được mô tả.

## 1. Chọn câu hỏi trước khi chọn nơi đọc

Có ít nhất ba câu hỏi dễ bị gộp thành “CSS của phần tử là gì?”:

| Câu hỏi cần trả lời | Bằng chứng nên đọc | Không được suy thêm |
| --- | --- | --- |
| JavaScript hoặc markup đã đặt inline gì? | `element.style` hoặc attribute `style` | Inline vắng không có nghĩa phần tử không được định kiểu. |
| Trình duyệt hiện phân giải một property thành giá trị nào? | `getComputedStyle(element)` và property cụ thể | Không chỉ ra rule nguồn hoặc toàn bộ các lý do thắng cascade. |
| Hộp đang chiếm hình học nào so với viewport? | API hình học như `getBoundingClientRect()` | Không đồng nhất với chuỗi `width` hoặc trạng thái nghiệp vụ. |
| Khai báo nào thắng, khai báo nào bị ghi đè? | Styles/Computed và dấu vết rule trong DevTools | Không thể khôi phục đầy đủ bằng việc xem một chuỗi kết quả. |

Ví dụ trên **một bản thử nghiệm** có phần tử `.lesson-card`:

```js
const card = document.querySelector(".lesson-card");
if (!card) {
  throw new Error("Thiếu thẻ bài học cần quan sát");
}

const view = card.ownerDocument.defaultView;
if (!view) {
  throw new Error("Tài liệu không có cửa sổ để quan sát");
}

const resolved = view.getComputedStyle(card);
const evidence = {
  inlineColor: card.style.getPropertyValue("color"),
  resolvedColor: resolved.getPropertyValue("color"),
  resolvedDisplay: resolved.getPropertyValue("display"),
  rectangleWidth: card.getBoundingClientRect().width
};
console.log(JSON.stringify(evidence, null, 2));
```

Đoạn mã không gửi selector vào `getComputedStyle()`. Nó truy vấn Element trước rồi mới đọc kiểu. `null`, Text node và một chuỗi `"#card"` không phải các đầu vào thay thế cho Element.

Đọc qua `ownerDocument.defaultView` làm quan hệ tài liệu rõ ràng. Nếu một trang có iframe, trước hết phải có quyền truy cập tài liệu và chọn đúng Element của tài liệu ấy; API kiểu dáng không tự đi tìm đúng khung hoặc cấp quyền truy cập chéo nguồn.

Trong ứng dụng, giữ class hoặc model làm nguồn của trạng thái như “đã hoàn thành”. Chỉ vì `color` là một chuỗi màu cụ thể không có nghĩa bản ghi đã hoàn thành: theme, chế độ màu, người dùng hoặc CSS mới có thể đổi cách trình bày. Dùng phép đọc kiểu để quan sát, kiểm thử hoặc thực hiện một yêu cầu tích hợp đã xác định, không biến mọi màu thành giao thức dữ liệu ngầm.

## 2. Đọc một property mà không nhầm dạng biểu diễn

`getComputedStyle()` trả về một giao diện kiểu dáng chỉ đọc, được cập nhật theo phần tử. Các property được đọc dưới dạng chuỗi CSS. Dùng tên kebab-case với `getPropertyValue()` để cùng cách viết cho property thường và custom property:

```js
const style = window.getComputedStyle(document.documentElement);
const values = {
  fontSize: style.getPropertyValue("font-size"),
  lineHeight: style.getPropertyValue("line-height"),
  textColor: style.getPropertyValue("color"),
  accentToken: style.getPropertyValue("--accent")
};
console.log(JSON.stringify(values));
```

Không lấy ví dụ này làm lời hứa `--accent` luôn tồn tại trên phần tử gốc. Trong một trang không khai báo nó, kết quả của trường đó có thể rỗng. Tên custom property có phân biệt hoa thường; `--accent` và `--Accent` là hai tên khác nhau.

Nhiều property thường cũng có cách truy cập camelCase như `style.fontSize`. Khi danh sách property đến từ một bảng cấu hình cố định, `getPropertyValue(name)` dễ rà soát hơn việc tự biến đổi tên bằng các thao tác chuỗi.

### Từ khóa, đơn vị và màu không có cùng hợp đồng

- `display` và `position` là các từ khóa; không có số để cộng hoặc trừ.
- `font-size` thường cho giá trị tuyệt đối như `20px` trong một fixture HTML thông thường, không giữ cách tác giả viết `1.25rem`.
- `line-height` có thể còn là `normal`. Không dùng `parseFloat()` rồi coi `NaN` là 0.
- Màu được serialize theo quy tắc CSS, không nhất thiết giữ chuỗi hex hoặc tên màu nguồn. Với màu sRGB thông thường trong ví dụ, có thể thấy dạng `rgb(...)`; đừng thiết kế bộ đọc mọi loại màu bằng cách chỉ tách theo dấu phẩy.
- Custom property chưa đăng ký có thể giữ một chuỗi token như `2rem` hoặc `calc(...)`. Đọc `--gap` không có nghĩa đã đo được khoảng cách hiển thị của một phần tử dùng token ấy.

[CSS Color](https://drafts.csswg.org/css-color-4/#serializing-color-values) mô tả serialization của màu. [CSS Custom Properties](https://drafts.csswg.org/css-variables/#using-variables) mô tả việc dùng `var()` và hợp đồng của custom property. Khi kiểm thử, so giá trị theo yêu cầu thực tế thay vì ép mọi kết quả trở về đúng văn bản trong stylesheet.

Nếu công việc của bản thử nghiệm chỉ nhận CSS pixel, hãy diễn đạt giới hạn đó:

```js
function readCssPixel(text) {
  const value = text.trim();
  if (!/^-?(?:\d+(?:\.\d*)?|\.\d+)px$/.test(value)) {
    return null;
  }
  const number = Number(value.slice(0, -2));
  return Number.isFinite(number) ? number : null;
}

console.log(readCssPixel("12.5px")); // 12.5
console.log(readCssPixel("normal")); // null
console.log(readCssPixel("50%")); // null
```

Đây không phải parser CSS tổng quát. Quy tắc từ chối `%`, `em` hoặc một biểu thức không đúng dạng bảo vệ ý nghĩa của phép tính, thay vì âm thầm biến `50%` thành 50 pixel bằng `parseFloat()`.

## 3. Tên API không có nghĩa mọi kết quả đều ở cùng giai đoạn

CSS đi qua việc chọn khai báo, xác định giá trị, giải các phụ thuộc và bố trí. “Giá trị được tác giả viết”, “computed value” trong định nghĩa property và kích thước dùng để bố trí không phải ba tên cho một chuỗi. [CSS Cascade: Value Processing](https://www.w3.org/TR/css-cascade-5/#value-stages) là nguồn chuẩn để phân biệt các giai đoạn.

Riêng `getComputedStyle()` được quy định theo **resolved value**. Với nhiều property, đó là computed value; với các trường hợp được quy định riêng như `width`, giá trị có thể phụ thuộc vào bố cục khi property áp dụng và phần tử có hộp thích hợp. Vì vậy:

```css
.lesson-card {
  width: 75%;
  padding: 16px;
  border: 2px solid currentColor;
  box-sizing: content-box;
}
```

Nếu khối chứa có chiều rộng nội dung 480 CSS pixel, card không bị giới hạn thêm và không có transform, ví dụ này có chiều rộng nội dung 360 pixel. Hộp bao gồm padding và border rộng 396 pixel. Chuỗi `width` và chiều rộng hình chữ nhật không cần bằng nhau để cùng đúng.

| Thành phần trong fixture | Giá trị suy ra từ dữ kiện |
| --- | ---: |
| Phần nội dung bằng 75% của 480 | 360 px |
| Padding trái và phải | 32 px |
| Border trái và phải | 4 px |
| Tổng border box chưa transform | 396 px |

Đây là phép tính của **fixture cụ thể**, không phải công thức tổng quát để dựng lại mọi hộp từ các chuỗi CSS. Thay `box-sizing`, đưa phần tử vào flex/grid, thêm thanh cuộn, giới hạn `min/max`, đổi writing mode hoặc có nhiều fragment sẽ cần một lập luận phù hợp khác. Khi không có hộp để đo, không tự áp kết quả của phần tử đang hiển thị cho nó.

Nếu thêm `transform: scale(1.1)`, giá trị kiểu về chiều rộng bố trí không trở thành con số hình chữ nhật sau biến đổi. API hình học phản ánh những khía cạnh khác của hình được trình bày. [CSS Transforms](https://www.w3.org/TR/css-transforms-1/#transform-rendering) và [CSSOM View](https://drafts.csswg.org/cssom-view/#dom-element-getboundingclientrect) là hai nguồn khác nhau để đối chiếu việc biến đổi và hình học.

Một kết luận như “card vừa rộng thêm nên API width sai” phải chỉ rõ đang so chiều rộng nội dung, border box trước transform hay hình chữ nhật sau transform. Đổi tên trường báo cáo cho đúng thường có ích hơn làm tròn cả hai giá trị rồi ép chúng bằng nhau.

### Luồng tạo một bằng chứng có ý nghĩa

Sơ đồ dưới đây mô tả trách nhiệm của một lượt quan sát, không phải các bước nội bộ mà trình duyệt luôn thực hiện theo cùng một lịch. Mốc hợp lệ phải do yêu cầu của phép thử quyết định.

```mermaid
flowchart TD
    Need["Ghi câu hỏi và mốc cần quan sát"] --> Target["Chọn Element hiện hành trong đúng tài liệu"]
    Target --> Own{"Đích còn thuộc instance?"}
    Own -->|Không| Stop["Dừng; không công bố báo cáo mới"]
    Own -->|Có| Read["Đọc tập property đã chọn"]
    Read --> Parse{"Phép tính nhận dạng giá trị này?"}
    Parse -->|Không| Raw["Giữ chuỗi gốc; ghi không áp dụng"]
    Parse -->|Có| Geometry["Đọc hình học nếu câu hỏi cần"]
    Raw --> Snapshot["Chụp chuỗi và số của lượt hiện tại"]
    Geometry --> Snapshot
    Snapshot --> Compare["Đối chiếu với mốc cũ và điều kiện fixture"]
    Compare --> Publish["Kết xuất báo cáo bằng văn bản"]
```

## 4. Object đang sống không phải bản chụp của một lượt đọc

Lưu object kiểu và lưu chuỗi property là hai thao tác khác nhau:

```js
const card = document.querySelector(".lesson-card");
if (!card) throw new Error("Thiếu card của bản thử nghiệm");

const live = window.getComputedStyle(card);
const before = {
  paddingLeft: live.getPropertyValue("padding-left"),
  color: live.getPropertyValue("color")
};

card.classList.add("is-compact");

const after = {
  paddingLeft: live.getPropertyValue("padding-left"),
  color: live.getPropertyValue("color")
};
console.log(JSON.stringify({ before, after }, null, 2));
```

Fixture cần có rule cho `.is-compact` thì thao tác thêm class mới có tác động tương ứng. `before` giữ các chuỗi đã lấy; `live` vẫn gắn với phần tử. Mở rộng một object đã log trong Console ở thời điểm khác không phải cách lưu bằng chứng đáng tin cậy cho một lượt cũ.

Nếu giao diện thay card bằng một node mới có cùng ID, `live` cũ vẫn không tự chuyển quyền sở hữu sang node mới. Đọc lại node hiện hành hoặc dừng instance cũ theo hợp đồng vòng đời. `const` chỉ giữ việc không gán lại biến, không đóng băng node, stylesheet hoặc viewport.

Đối tượng kết quả chỉ đọc. Đừng dùng nó để sửa giao diện. Việc viết thuộc về một đường riêng như `element.style.setProperty()` hoặc cập nhật class/model do tính năng sở hữu. Sau khi viết, đọc lại một tập property đã chọn để kiểm chứng, không sao chép toàn bộ kết quả trở lại `style` vì thao tác đó có thể cố định hóa những giá trị vốn cần theo CSS đáp ứng.

### Pseudo-element là một đích quan sát riêng

```js
const card = document.querySelector(".lesson-card");
if (!card) throw new Error("Thiếu card của bản thử nghiệm");
const badge = window.getComputedStyle(card, "::before");
console.log(JSON.stringify({
  content: badge.getPropertyValue("content"),
  display: badge.getPropertyValue("display")
}));
```

`::before` không trở thành một Element để truy vấn bằng `querySelector()`. Chuỗi `content` cũng không phải API lấy văn bản nghiệp vụ hoặc tên truy cập của một điều khiển. Chỉ dùng pseudo đã biết của component đang thử; không nhận một pseudo selector tùy ý từ form để đưa vào công cụ chung mà chưa thiết kế hợp đồng.

Trong bài, pseudo chỉ tạo nhãn trang trí cho mẫu. Thông báo quan trọng và tên nút vẫn nằm trong HTML. Có đọc được kiểu không có nghĩa đã kiểm thử khả năng dùng bàn phím hoặc cách công nghệ hỗ trợ đọc trang.

## 5. Sản phẩm mẫu: bàn đối chiếu khai báo, giá trị và hình học

### Dữ kiện và đầu ra

Tạo hai tệp dưới đây trong một thư mục thực hành riêng, phục vụ bằng máy chủ HTTP tĩnh của môi trường phát triển. Không cần package hoặc dịch vụ ngoài. Trang có một card và các lựa chọn cố định:

- Hai tone màu do CSS sở hữu.
- Hai mức padding thông qua custom property.
- Khối chứa được yêu cầu rộng 320 hoặc 480 pixel, nhưng không vượt vùng còn lại của trang.
- Một ghi đè inline chỉ cho padding trái 24 pixel.
- Một phép scale để cố ý tạo khác biệt giữa hình học và chiều rộng bố trí.

Đầu ra là một báo cáo JSON gồm cấu hình đã áp dụng, khai báo inline, các giá trị đọc được, hình chữ nhật và bản chụp đã ghim nếu có. Không gửi báo cáo ra mạng. Các lựa chọn trên form chỉ là bản dự định; phải bấm **Áp dụng** mới thay cấu hình của card.

### `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn đọc kiểu của thẻ bài học</title>
  <style>
    body {
      margin: 0;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      color: #17212b;
      background: #fff;
    }
    main {
      max-width: 54rem;
      margin-inline: auto;
    }
    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: .75rem;
      align-items: end;
      padding: 1rem;
      border: 1px solid #a8b3bf;
    }
    .controls label {
      display: grid;
      gap: .25rem;
    }
    button, select {
      font: inherit;
    }
    button {
      padding: .4rem .7rem;
    }
    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: .5rem;
      margin-block: .75rem;
    }
    #style-lab {
      --accent: #245a9b;
      --card-pad: 16px;
    }
    #style-lab[data-tone="alert"] {
      --accent: #a03b16;
    }
    #style-lab[data-spacing="compact"] {
      --card-pad: 8px;
    }
    .stage-wrap {
      overflow: auto;
      padding-block: 1rem 2rem;
    }
    #stage {
      width: min(var(--stage-width, 480px), 100%);
      color: var(--accent);
    }
    .lesson-card {
      box-sizing: content-box;
      width: 75%;
      padding: var(--card-pad);
      border: 2px solid currentColor;
      color: inherit;
      background-color: #f4f7fb;
      font-size: 20px;
      line-height: 1.5;
      transform-origin: top left;
    }
    .lesson-card.is-scaled {
      transform: scale(1.1);
    }
    .lesson-card::before {
      content: "Mẫu đo";
      display: block;
      font-size: 12px;
      font-weight: 700;
    }
    .lesson-card h2 {
      margin-block: .25em;
      font-size: 1.1em;
    }
    .lesson-card p {
      margin-block: .4em;
    }
    pre {
      max-height: 36rem;
      overflow: auto;
      padding: 1rem;
      background: #eef1f5;
      color: #17212b;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
    }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main id="style-lab" data-tone="calm" data-spacing="regular">
    <h1>Đọc kiểu tại một mốc</h1>
    <p>Đổi lựa chọn, bấm áp dụng rồi đối chiếu báo cáo. Dữ liệu chỉ ở trang này.</p>
    <div class="controls">
      <label>Tone
        <select id="tone">
          <option value="calm">Bình thường</option>
          <option value="alert">Nhấn mạnh</option>
        </select>
      </label>
      <label>Khoảng đệm
        <select id="spacing">
          <option value="regular">16 px</option>
          <option value="compact">8 px</option>
        </select>
      </label>
      <label>Rộng khối chứa
        <select id="stage-width">
          <option value="480">480 px</option>
          <option value="320">320 px</option>
        </select>
      </label>
      <label><input id="inline-padding" type="checkbox"> Padding trái inline 24 px</label>
      <label><input id="scale" type="checkbox"> Scale card 1.1</label>
      <button id="apply" type="button">Áp dụng</button>
    </div>
    <div class="actions">
      <button id="sample" type="button">Đọc lại</button>
      <button id="pin" type="button">Ghim mốc hiện tại</button>
      <button id="clear-pin" type="button">Bỏ mốc ghim</button>
    </div>
    <p id="status" role="status"></p>
    <div class="stage-wrap">
      <section id="stage" aria-label="Vùng bố trí thử nghiệm">
        <article id="card" class="lesson-card" aria-labelledby="card-title">
          <h2 id="card-title">Đọc đúng lớp bằng chứng</h2>
          <p>Màu được kế thừa; width dùng phần trăm; padding có nguồn riêng.</p>
        </article>
      </section>
    </div>
    <h2>Báo cáo</h2>
    <pre id="report"></pre>
  </main>
</body>
</html>
```

### `app.js`

```js
"use strict";

function mountStyleLab(root) {
  const doc = root.ownerDocument;
  const view = doc.defaultView;
  if (!view || typeof view.getComputedStyle !== "function") {
    throw new Error("Không có môi trường đọc kiểu của trang");
  }

  const spec = {
    tone: ["tone", "SELECT"],
    spacing: ["spacing", "SELECT"],
    stageWidth: ["stage-width", "SELECT"],
    inlinePadding: ["inline-padding", "INPUT"],
    scale: ["scale", "INPUT"],
    apply: ["apply", "BUTTON"],
    sample: ["sample", "BUTTON"],
    pin: ["pin", "BUTTON"],
    clearPin: ["clear-pin", "BUTTON"],
    status: ["status", "P"],
    stage: ["stage", "SECTION"],
    card: ["card", "ARTICLE"],
    report: ["report", "PRE"]
  };
  const refs = {};
  for (const [key, [id, tag]] of Object.entries(spec)) {
    const node = doc.getElementById(id);
    if (!node || node.tagName !== tag || !root.contains(node)) {
      throw new Error(`Thiếu hoặc sai loại phần tử: ${id}`);
    }
    refs[key] = node;
  }
  if (refs.inlinePadding.type !== "checkbox" || refs.scale.type !== "checkbox") {
    throw new Error("Hai cờ thử nghiệm phải là checkbox");
  }
  if (refs.card.parentElement !== refs.stage) {
    throw new Error("Card phải là con trực tiếp của stage");
  }

  let disposed = false;
  let sequence = 0;
  let baseline = null;
  let model = {
    tone: "calm",
    spacing: "regular",
    stageWidth: "480",
    inlinePadding: false,
    scale: false
  };
  const live = view.getComputedStyle(refs.card);

  function currentInstance() {
    return !disposed && root.isConnected &&
      doc.getElementById("style-lab") === root &&
      Object.values(refs).every(node => root.contains(node)) &&
      refs.card.parentElement === refs.stage;
  }

  function pixel(text) {
    const value = text.trim();
    if (!/^-?(?:\d+(?:\.\d*)?|\.\d+)px$/.test(value)) return null;
    const number = Number(value.slice(0, -2));
    return Number.isFinite(number) ? number : null;
  }

  function round(number) {
    return Math.round(number * 1000) / 1000;
  }

  function capture() {
    if (!currentInstance()) throw new Error("Instance không còn sở hữu vùng đo");
    const names = [
      "color", "background-color", "display", "font-size", "line-height",
      "width", "box-sizing", "padding-left", "padding-right",
      "border-left-width", "border-right-width", "transform", "--card-pad"
    ];
    const resolved = {};
    for (const name of names) {
      resolved[name] = live.getPropertyValue(name);
    }
    const before = view.getComputedStyle(refs.card, "::before");
    const pseudo = {
      content: before.getPropertyValue("content"),
      display: before.getPropertyValue("display")
    };
    const cardBox = refs.card.getBoundingClientRect();
    const stageBox = refs.stage.getBoundingClientRect();
    const pieces = [
      "width", "padding-left", "padding-right",
      "border-left-width", "border-right-width"
    ].map(name => pixel(resolved[name]));
    const comparable = resolved["box-sizing"] === "content-box" &&
      resolved.transform === "none" && pieces.every(value => value !== null);
    const expectedBorderBox = comparable
      ? pieces.reduce((total, value) => total + value, 0)
      : null;

    sequence += 1;
    return {
      sequence,
      applied: { ...model },
      inline: {
        color: refs.card.style.getPropertyValue("color"),
        paddingLeft: refs.card.style.getPropertyValue("padding-left")
      },
      resolved,
      pseudoBefore: pseudo,
      geometry: {
        stageWidth: round(stageBox.width),
        cardWidth: round(cardBox.width),
        cardHeight: round(cardBox.height)
      },
      fixtureCheck: {
        comparisonApplies: comparable,
        expectedBorderBox: expectedBorderBox === null ? null : round(expectedBorderBox),
        withinOnePixel: comparable
          ? Math.abs(cardBox.width - expectedBorderBox) <= 1
          : null
      }
    };
  }

  function publish(now, reason) {
    const compared = baseline ? {
      colorChanged: baseline.resolved.color !== now.resolved.color,
      paddingLeftChanged:
        baseline.resolved["padding-left"] !== now.resolved["padding-left"],
      rectangleWidthChanged:
        Math.abs(baseline.geometry.cardWidth - now.geometry.cardWidth) > 1
    } : null;
    refs.report.textContent = JSON.stringify({
      reason,
      baseline,
      current: now,
      compared
    }, null, 2);
    refs.status.textContent = `Đã đọc mẫu ${now.sequence}. ${reason}`;
  }

  function run(action) {
    if (!currentInstance()) return;
    try {
      action();
    } catch (error) {
      refs.status.textContent = "Không tạo được bản đọc mới; xem Console.";
      console.error("style-lab", error);
    }
  }

  function sample() {
    run(() => publish(capture(), "Đọc trạng thái hiện tại."));
  }

  function apply() {
    run(() => {
      const next = {
        tone: refs.tone.value,
        spacing: refs.spacing.value,
        stageWidth: refs.stageWidth.value,
        inlinePadding: refs.inlinePadding.checked,
        scale: refs.scale.checked
      };
      if (!["calm", "alert"].includes(next.tone) ||
          !["regular", "compact"].includes(next.spacing) ||
          !["320", "480"].includes(next.stageWidth)) {
        refs.status.textContent = "Lựa chọn ngoài hợp đồng; chưa áp dụng.";
        return;
      }
      root.dataset.tone = next.tone;
      root.dataset.spacing = next.spacing;
      refs.stage.style.setProperty("--stage-width", `${next.stageWidth}px`);
      if (next.inlinePadding) {
        refs.card.style.setProperty("padding-left", "24px");
      } else {
        refs.card.style.removeProperty("padding-left");
      }
      refs.card.classList.toggle("is-scaled", next.scale);
      model = next;
      publish(capture(), "Đã áp dụng lựa chọn hợp lệ.");
    });
  }

  function pin() {
    run(() => {
      const now = capture();
      baseline = now;
      publish(now, "Đã ghim các chuỗi và số của mốc này.");
    });
  }

  function clearPin() {
    run(() => {
      baseline = null;
      publish(capture(), "Đã bỏ mốc ghim.");
    });
  }

  const bindings = [
    [refs.apply, apply], [refs.sample, sample],
    [refs.pin, pin], [refs.clearPin, clearPin]
  ];
  for (const [node, handler] of bindings) node.addEventListener("click", handler);
  sample();

  return {
    sample,
    dispose() {
      if (disposed) return;
      disposed = true;
      for (const [node, handler] of bindings) {
        node.removeEventListener("click", handler);
      }
    }
  };
}

const labRoot = document.getElementById("style-lab");
try {
  if (!labRoot) throw new Error("Thiếu main#style-lab");
  mountStyleLab(labRoot);
} catch (error) {
  console.error("Không khởi tạo được bàn đọc kiểu", error);
}
```

### Đối chiếu một lượt chạy sạch

1. Mở trang ở viewport đủ rộng để stage đạt 480 pixel. Báo cáo đầu tiên có `inline.color` rỗng, trong khi `resolved.color` có giá trị. Màu đến từ CSS của vùng bao và sự kế thừa, không phải một lệnh JavaScript bị bỏ sót.
2. Với các dữ kiện ban đầu, `resolved.width` tương ứng 360 pixel, padding trái/phải 16 và border trái/phải 2. `fixtureCheck.withinOnePixel` phải đúng trong môi trường không có CSS khác làm đổi hợp đồng. Dung sai 1 CSS pixel chỉ dành cho phép đối chiếu nhỏ của ví dụ, không phải ngưỡng chất lượng mọi sản phẩm.
3. Bấm **Ghim mốc hiện tại**, chọn compact rồi **Áp dụng**. Padding trái/phải đổi thành 8. Những chuỗi trong `baseline` vẫn là 16; `current` phản ánh lần đọc mới qua cùng object `live`.
4. Bật ghi đè inline rồi áp dụng. Padding trái là 24, padding phải vẫn theo CSS compact. Bỏ cờ và áp dụng: `removeProperty()` bỏ phần ghi đè, không đặt một con số khác để giả làm giá trị nền.
5. Bật scale rồi áp dụng. `resolved.transform` không còn `none`, `comparisonApplies` là false và `withinOnePixel` là null. Báo cáo cố ý không đánh dấu “sai” cho một phép so sánh không còn phù hợp.
6. Thu viewport, bấm **Đọc lại**. Stage thực có thể nhỏ hơn yêu cầu của form. Chỉ so phép tính phần trăm từ kích thước thực, không từ chữ “480” trên option. Mẫu không có vòng đọc tự động theo resize; người học chủ động tạo từng mốc.

### Vì sao các ranh giới của ví dụ cần rõ

- **Một vùng và một danh tính:** giữ card cố định trong một instance và kiểm tra cha trực tiếp. Node mới cùng ID không được dùng thay âm thầm cho object kiểu cũ.
- **Một mẫu cấu hình đã áp dụng:** `model` chỉ đổi khi các lựa chọn thuộc tập cho phép. Đổi một select chưa bấm áp dụng không làm báo cáo tự nói rằng CSS đã đổi.
- **Một tập property có mục đích:** chỉ đọc những trường cần so sánh. Không dump hàng trăm property rồi tìm màu của trạng thái nghiệp vụ.
- **Hai loại bằng chứng đặt cạnh nhau:** API kiểu cho chuỗi, API hình học cho số; trường `fixtureCheck` chỉ nói về điều kiện của demo, không tuyên bố đã kiểm thử hình ảnh hoặc accessibility.
- **Bản ghim chứa giá trị:** không lưu `CSSStyleProperties` vào baseline. JSON giữ chuỗi/số đã đọc, còn object live ở trong phạm vi instance.
- **Không đọc sau mỗi lần viết output:** capture lấy đủ dữ kiện trước khi publish vào `pre`. Demo không lặp một chuỗi ghi style, đọc width, ghi style cho từng dòng của danh sách lớn.

**Nhánh biên cần thử trong một bản sao:** thêm một option tone có giá trị `unknown`, chọn nó và bấm áp dụng. Thông báo phải từ chối, cấu hình card và bản ghim không đổi. Không biến mọi chuỗi trên form thành tên class hoặc biểu thức CSS tùy ý.

Ở bản sao khác, đổi `id="report"` thành tên không khớp rồi tải lại. Console phải báo phần tử thiếu trước khi các listener được đăng ký. Đặt timer không sửa được một hợp đồng HTML đã sai. Giữ cấu trúc gốc trước khi làm lượt thử tiếp theo.

Hàm mount giả định được gọi một lần cho cây ban đầu. Khi mang cách tổ chức này vào một ứng dụng thay vùng, nơi quản lý phải giữ hàm `dispose()` và gọi nó trước khi tháo hoặc mount lại. Guard của demo không phải công cụ bảo vệ trước mã khác cố tình sửa toàn bộ trang; các phần tử có ID được giả định duy nhất trong tài liệu học tập.

## 6. Tách tính đúng của lần đọc khỏi thời điểm muốn quan sát

Một phép đọc sau khi đổi class có thể khiến trình duyệt cập nhật thông tin kiểu hoặc bố cục cần thiết. Không cần một khoảng chờ cố định để “đợi getComputedStyle hoạt động”. Tuy nhiên, đọc được một giá trị đúng của **hiện tại** khác với chờ một sự kiện tương lai mà ứng dụng thật sự cần.

Ví dụ, nếu thêm transition cho màu, mẫu chụp trong quá trình chuyển có thể khác mẫu khi đã kết thúc. Nếu font đang tải, việc đã thấy kích thước tại thời điểm đầu không chứng minh văn bản sẽ không được bố trí lại. Chỉ định mốc theo yêu cầu: “sau khi đổi lựa chọn”, “sau khi người dùng bấm đọc lại” hoặc “khi animation cần theo dõi đã kết thúc”. Không tuyên bố toàn bộ giao diện đã ổn định bằng một lần gọi API.

[CSS Transitions](https://drafts.csswg.org/css-transitions/#starting) mô tả trạng thái chuyển tiếp theo thời gian. Ví dụ chính không có transition để lượt đối chiếu dữ kiện dễ tái hiện, không phải vì ứng dụng nào cũng nên tắt hiệu ứng.

Với nhiều phần tử, tách các lượt đọc cần thiết khỏi lượt ghi khi thiết kế thuật toán. Không dùng `getComputedStyle()` trong từng vòng để đo rồi gán lại chiều rộng vừa đo nếu CSS tự bố trí được. Chi phí thật phụ thuộc trạng thái tài liệu và property; cần dùng Performance panel trên tình huống tái hiện, không khẳng định mọi lần gọi đều gây một full layout hoặc đều miễn phí.

Một cache giá trị chuỗi chỉ đúng cho mốc nó được chụp. Class của tổ tiên, stylesheet, viewport và trạng thái tương tác có thể đổi mà node vẫn là cùng đối tượng. Nếu cache phục vụ thuật toán thật, phải xác định những điều kiện làm nó hết hạn. Bản ghim trong demo được gọi là mốc đối chiếu, không là “giá trị mới nhất”.

## 7. Chẩn đoán theo property, cây và điều kiện thử

Khi nhận một báo lỗi “kiểu tính ra không đúng”, hãy thu thập đủ bốn nhóm dữ kiện trước khi thay CSS:

1. **Đích:** tài liệu, Element, pseudo nếu có và kiểm tra nó còn là instance hiện hành.
2. **Câu hỏi:** đang so khai báo nguồn, giá trị phân giải, hình học hay dấu hiệu nghiệp vụ.
3. **Mốc:** sau thao tác nào, có transition/animation/font hoặc thay viewport giữa hai lần không.
4. **Đầu ra thực:** lưu một object nhỏ gồm chuỗi property và số hình học, không chỉ ảnh Console đang mở rộng object live.

Có thể không đọc được nội dung các rule của một stylesheet bên ngoài do chính sách truy cập, trong khi một số thông tin kiểu được áp dụng vẫn quan sát được trên phần tử. Đừng dùng việc không duyệt được `cssRules` làm bằng chứng rằng style không áp dụng. Không dùng công cụ kiểu dáng để suy lịch sử duyệt hay thông tin riêng tư: trình duyệt có các giới hạn và điều chỉnh giá trị nhằm bảo vệ dữ liệu ấy.

## Lỗi thường gặp và cách sửa

Mỗi hàng cần một fixture sạch và một mốc đọc đã biết. Ghi cả chuỗi thô lẫn điều kiện của phép so trước khi đổi CSS; một bảng không báo exception chưa chứng minh đã đo đúng yêu cầu.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Thấy `card.style.color === ""` rồi gán một màu inline cho giống ảnh. | Inline không liệt kê rule stylesheet hoặc kế thừa; bản sửa có thể che nguồn CSS thật. | Đặt inline và resolved cạnh nhau, xem rule thắng trong DevTools; đổi màu tổ tiên và xác nhận phần tử con vẫn nhận kiểu mà không cần inline. |
| So chuỗi hex nguồn với mọi chuỗi màu trả về bằng dấu bằng. | Serialization có thể dùng một biểu diễn khác; hai chuỗi khác chưa chứng minh màu khác. | Chọn hợp đồng so phù hợp loại màu. Trong fixture sRGB cố định, so các chuỗi snapshot cùng đường đọc hoặc kiểm tra bằng công cụ màu; không viết parser chỉ tách dấu phẩy cho mọi CSS color. |
| Dùng `parseFloat("50%")` hoặc đổi `NaN` từ `normal` thành 0 để cộng kích thước. | Đơn vị hoặc từ khóa bị mất, khiến kết quả có vẻ hợp lệ nhưng sai ý nghĩa. | Dùng helper nhận đúng dạng pixel, giữ chuỗi thô và trả `null` khi không thuộc hợp đồng; thử cả `12.5px`, `50%`, `normal`. |
| So `width` trực tiếp với rectangle rồi cộng thêm CSS để ép bằng nhau. | Hai số có thể đại diện content box, border box hoặc hình sau transform. | Ghi rõ box sizing, padding/border và transform; chỉ dùng tổng của fixture khi điều kiện so còn đúng. Bật scale để xác nhận báo cáo chuyển sang “không áp dụng”. |
| Ghim object từ `getComputedStyle()` làm bằng chứng “trước”. | Object live được đọc theo trạng thái mới; Console mở rộng muộn không giữ mốc cũ. | Ghim các chuỗi/số vào object riêng; đổi compact và xác nhận baseline giữ padding 16 trong khi mẫu mới đọc 8. |
| Giữ node hoặc object kiểu cũ sau khi giao diện được thay bằng node khác cùng ID. | Biến còn tồn tại không chứng minh nó đại diện instance hiện hành; kết quả có thể không còn ý nghĩa cho widget mới. | So danh tính, root và quan hệ sở hữu tại lúc đọc; dispose instance cũ rồi mount lại theo hợp đồng. Không tự chuyển object kiểu sang một Element mới. |
| Dùng kiểu của `::before` hay một màu đúng để xác nhận văn bản nghiệp vụ và khả năng tương tác. | Pseudo và màu chỉ là một phần trình bày; kết quả không chứng minh tên truy cập, nguồn dữ liệu hoặc đường bàn phím. | Giữ tên nút/thông báo trong HTML, kiểm thử thao tác thực và inspector accessibility riêng; đối chiếu kiểu chỉ cho yêu cầu kiểu dáng đã nêu. |

## Bài thực hành

Mỗi bài dùng một trang thử nghiệm hoặc lần tải sạch. Các màu, kích thước và lựa chọn dưới đây là dữ kiện của fixture; không thay stylesheet của ứng dụng thật. Nộp kết quả cùng lý do trước khi mở đáp án.

1. **Tách inline và kế thừa.** Tạo một div cha có `color: #245a9b`, chứa p không có khai báo màu riêng. Chụp `p.style.color` và màu phân giải, đổi riêng màu cha thành `#a03b16`, rồi chụp lại. Nộp hai object chỉ chứa hai chuỗi, kèm kết luận biến Element có cần đổi để màu đổi hay không.
2. **Đối chiếu hộp có điều kiện.** Trong bản sao sản phẩm mẫu, giữ regular, tắt scale và inline padding, stage có chiều rộng nội dung thực 320 CSS pixel, không thêm CSS khác. Tính width của card và border box với content-box. Đổi riêng card thành border-box rồi ghi lại width, chiều rộng nội dung và rectangle. Nộp bảng hai hàng cùng điều kiện `fixtureCheck` phải thay đổi, không sửa JSON để giả đạt.
3. **Ghim đúng mốc.** Dùng stage 480, regular, calm, không ghi đè inline và không scale. Ghim mốc; lần lượt áp dụng compact rồi alert. Nộp bảng baseline/current cho padding trái và màu sau mỗi lần áp dụng. Thu viewport rồi bấm đọc lại: chỉ rõ vì sao phải đọc kích thước stage thực, và trường nào không được tự suy là đã đổi vì viewport đổi.
4. **Từ chối đơn vị ngoài hợp đồng.** Dùng `readCssPixel()` của bài với `"12.5px"`, `"normal"`, `"50%"`, `""` và `"0px"`. Nộp năm kết quả. Trên p có `line-height: normal`, lưu cả chuỗi phân giải và kết quả helper; viết quy tắc hiển thị “không áp dụng” nếu helper không nhận được số, thay vì biến nó thành 0.
5. **Giữ cấu hình khi dữ liệu sai và kết thúc vòng đời.** Trong một bản sao, giữ baseline đã ghim rồi thêm option tone `unknown` và bấm áp dụng. Nộp ba khẳng định về model đã áp dụng, khai báo card và baseline. Ở lượt độc lập, gọi `const api = mountStyleLab(root)` trên fixture chưa mount, ghi report hiện tại, gọi `api.dispose()` hai lần rồi bấm Đọc lại và gọi `api.sample()`. Nộp kết quả mong đợi của report và lý do không được mount thêm một instance song song để thử ca này.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Inline màu của p là chuỗi rỗng ở cả hai mốc vì chỉ cha có khai báo. Với hai màu sRGB thông thường của fixture, màu phân giải tương ứng giá trị màu xanh rồi nâu; không yêu cầu nó giữ nguyên ký pháp hex của nguồn. Tạo từng object bằng cách đọc hai chuỗi ngay tại mốc; cùng Element vẫn nhận giá trị mới qua kế thừa nên không cần thay tham chiếu p.
2. Content-box: width là 240 px, nội dung 240 px và border box 276 px, do `320 × 0.75 + 16 + 16 + 2 + 2`. Border-box: width và border box là 240 px; phần nội dung còn 204 px. Những số này giả định đúng fixture đã nêu, không có transform hoặc giới hạn khác. Mã demo chỉ đối chiếu công thức content-box, nên sau đổi box sizing, `comparisonApplies` là false và `withinOnePixel` là null; không phải FAIL của một phép so còn áp dụng.
3. Baseline giữ padding trái 16 px và màu calm ở mọi lượt sau. Current sau compact có padding 8 px, màu calm; current sau alert vẫn padding 8 px và chuyển màu alert. Bảng lưu chuỗi cùng đường đọc, không giữ object live làm baseline. Sau resize, chiều rộng bố trí có thể đổi nếu stage bị giới hạn bởi vùng còn lại, nhưng không kết luận màu hay padding cố định tự đổi; phải đọc lại đúng property và stage thực. Giá trị select 480 là yêu cầu, không chứng minh hộp hiện rộng 480.
4. Năm kết quả lần lượt là `12.5`, `null`, `null`, `null`, `0`. Helper cố ý chỉ nhận dạng pixel. Khi đọc line-height, giữ chuỗi thật mà trình duyệt trả về: nếu còn `normal` thì kết quả null và nhãn “không áp dụng”; nếu là chuỗi pixel thì dùng số đã parse theo hợp đồng. Không mặc định mọi font hoặc mọi môi trường có cùng chiều cao dòng. Số 0 hợp lệ cần được phân biệt với null bằng phép so rõ ràng, không bằng truthiness.
5. Lượt tone sai bị từ chối trước các lệnh ghi: model đã áp dụng và cấu hình card giữ nguyên; baseline cũng giữ giá trị ghim cũ. Report không có một mẫu áp dụng thành công mới, còn status báo lựa chọn ngoài hợp đồng. Với fixture chưa mount, dispose lần đầu gỡ bốn listener và đặt disposed; lần hai không làm thêm. Cả bấm nút lẫn api.sample sau đó không thay report, vì listener đã bị gỡ và guard dừng instance. Mount hai lần trên cùng root sẽ tạo hai bộ listener và hai sổ trạng thái, trái với điều kiện thử một instance của demo.

</details>

## Câu hỏi tự kiểm tra

Các câu hỏi sau kiểm tra mô hình và giới hạn của kết luận, không yêu cầu lặp lại bảng số của bài thực hành.

1. Vì sao tên `getComputedStyle` không có nghĩa mọi property trả đúng cùng một giai đoạn giá trị CSS, và cần tra phần nào khi diễn giải một property cụ thể?
2. Gọi `getComputedStyle("#card")` khác gì việc gọi với kết quả query là null? Cả hai có phải cách hợp lệ để biểu diễn “chưa có phần tử” không?
3. Vì sao giữ object chỉ đọc vẫn không tạo ra một snapshot bất biến? Hai tính chất ấy trả lời những câu hỏi nào?
4. Khi stylesheet bên ngoài áp dụng được nhưng đọc `cssRules` bị chặn, có được kết luận rằng màu trả về không tính stylesheet đó không?
5. Vì sao báo cáo `content` của `::before` không thay được nguồn văn bản nghiệp vụ hoặc phép kiểm tra tên truy cập của nút?
6. Sau đổi class có transition hoặc sau khi font mới tải, một mẫu đọc hợp lệ có chứng minh giao diện đã đạt trạng thái cuối không? Mốc cần chờ phải được chọn từ đâu?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Hợp đồng lịch sử dùng resolved values, có quy tắc riêng cho từng nhóm property; tên phương thức không đồng nhất các giai đoạn của mô hình CSS. Tra CSSOM Resolved Values cùng định nghĩa của property và điều kiện bố cục, thay vì coi mọi chuỗi là văn bản tác giả đã viết.
2. Cả chuỗi selector và null đều không phải Element được phương thức yêu cầu. Query trước, kiểm tra kết quả rồi quyết định dừng, báo cấu trúc thiếu hoặc xử lý nhánh tùy chọn; không đưa hai giá trị ấy vào API như một tín hiệu dữ liệu hợp lệ.
3. Chỉ đọc nói về quyền sửa qua object đó; live nói về cách nó phản ánh đối tượng liên quan theo thời gian. Muốn bằng chứng mốc cũ, đọc chuỗi/số vào dữ liệu riêng ngay tại mốc, không suy snapshot từ việc không được gọi setter.
4. Không. Quyền duyệt rule nguồn và việc stylesheet tham gia kiểu được áp dụng là hai hợp đồng khác nhau. Dùng DevTools và các giá trị cần quan sát cho mục đích hợp lệ; không nới quyền hoặc bỏ chính sách chỉ để làm một phép so thuận tiện.
5. Đó là thông tin trình bày của một pseudo cụ thể, không phải model nội dung và cũng không mô tả đầy đủ ánh xạ accessibility. Giữ thông báo quan trọng trong HTML, kiểm tra hành vi và ngữ nghĩa bằng đường riêng; không lấy một chuỗi CSS làm bằng chứng duy nhất.
6. Không. Mẫu có thể đúng cho trạng thái chuyển tiếp hiện tại hoặc bố cục trước khi font cần dùng sẵn sàng. Yêu cầu của tính năng phải xác định đang kiểm tra ngay sau thao tác hay sau một điều kiện thực sự hoàn tất; timer cố định và tên API không quyết định mốc thay cho yêu cầu ấy.

</details>

## Checklist nghiệm thu

- [ ] Đích của mỗi lượt đọc là Element hiện hành của đúng tài liệu, không phải selector hoặc null.
- [ ] Báo cáo gọi tên riêng inline, resolved, rule nguồn và hình học thay vì dùng một trường “CSS” chung.
- [ ] Tập property được chọn theo câu hỏi, dùng đúng tên CSS và giữ chuỗi thô để đối chiếu.
- [ ] Bộ đọc số từ chối từ khóa, phần trăm và đơn vị ngoài hợp đồng mà không đổi chúng thành 0.
- [ ] Baseline chỉ giữ dữ liệu primitive đã chụp, không giữ object kiểu live làm bằng chứng quá khứ.
- [ ] Phép so hộp được thử cả nhánh content-box hợp lệ và nhánh scale hoặc box sizing không áp dụng.
- [ ] Lựa chọn ngoài tập cho phép bị từ chối trước khi ghi style, class, dataset hoặc model đã áp dụng.
- [ ] Ca thiếu report hoặc card sai cha được báo trước khi đăng ký hành vi; instance cũ không ghi vào widget mới.
- [ ] Pseudo và màu không thay cho model nghiệp vụ, thử bàn phím hoặc kiểm tra tên truy cập.
- [ ] Dispose lặp không gây lỗi; sau dispose, nút và lời gọi sample không tạo báo cáo mới.

## Ghi nhớ

Đọc đúng kiểu bắt đầu từ đúng câu hỏi và đúng node. Lưu những giá trị cần làm bằng chứng tại một mốc, giữ riêng khai báo, giá trị phân giải và hình học; khi kết quả khác dự đoán, xem lại điều kiện của phép so trước khi gán thêm CSS.

## Tài liệu tham khảo

- [CSSOM: getComputedStyle và Resolved Values](https://drafts.csswg.org/cssom/#dom-window-getcomputedstyle) — tra hợp đồng Element/pseudo, kết quả live chỉ đọc và các ngoại lệ theo property trong mục Resolved Values của cùng đặc tả.
- [CSS Cascading and Inheritance Level 5: Value Processing](https://www.w3.org/TR/css-cascade-5/#value-stages) — phân biệt khai báo, computed, used và actual value trước khi diễn giải báo cáo.
- [CSS Color Level 4: Serializing color values](https://drafts.csswg.org/css-color-4/#serializing-color-values) — tra dạng chuỗi màu thay vì mặc định kết quả giữ nguyên cách viết nguồn.
- [CSS Custom Properties Level 1](https://drafts.csswg.org/css-variables/#using-variables) — tra token custom property và việc dùng `var()` trong property tiêu thụ.
- [CSSOM View: getBoundingClientRect](https://drafts.csswg.org/cssom-view/#dom-element-getboundingclientrect) và [CSS Transforms: Rendering model](https://www.w3.org/TR/css-transforms-1/#transform-rendering) — đối chiếu số hình học với tác động của transform, không thay bằng chuỗi width.
- [CSS Transitions Level 1](https://drafts.csswg.org/css-transitions/#starting) — tra trạng thái chuyển tiếp khi yêu cầu quan sát phụ thuộc thời gian.
