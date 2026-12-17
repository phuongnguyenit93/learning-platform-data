# Đọc và cập nhật inline style qua style và CSSStyleDeclaration

> **Trọng tâm:** Đọc đúng khối khai báo inline và chỉ thay những property mà thành phần sở hữu, rồi đối chiếu value cùng priority sau khi ghi. Nguyên tắc cốt lõi là tách khai báo khỏi kết quả cascade và giao diện; setter không lỗi không tự chứng minh kiểu dáng đã đúng.

## Mục tiêu học tập

- Phân biệt khai báo inline, kiểu được phân giải và bằng chứng bố cục trong một lượt kiểm tra.
- Chọn tên CSS hoặc tên JavaScript cùng đơn vị, value và priority phù hợp để cập nhật property cố định.
- Chụp và phục hồi riêng nhóm khai báo được sở hữu mà không xóa kiểu do thành phần khác quản lý.
- Xác thực cả bản nháp trước khi ghi và dùng readback để phát hiện khai báo không được chấp nhận.
- Chẩn đoán trường hợp inline rỗng, cascade thắng khác dự kiến hoặc instance đã bị thay mà không tăng priority theo phản xạ.


Một thẻ bài học có thể nhận kiểu dáng từ stylesheet chung, từ các class trạng thái và từ một vài giá trị riêng do JavaScript tính ra. Khi muốn thay cỡ chữ của đúng thẻ ấy, câu hỏi đầu tiên không phải “ghi CSS bằng cách nào”, mà là “thành phần này sở hữu những khai báo nào, và cần đọc lớp thông tin nào để xác minh?”.

Bài này thuộc chương **Kiểu dáng và bố cục** của JavaScript Browser Platform. Ta làm việc với khối khai báo inline của một phần tử, đọc lại giá trị đã khai báo và cập nhật có giới hạn. Việc tính cascade, đo hình học hay kiểm thử khả năng tiếp cận là những bước liên quan nhưng không được thay thế bằng một lần đọc `element.style`.

## 1. style cho biết điều gì và không cho biết điều gì?

### Một đối tượng gắn với khối khai báo inline

Với phần tử HTML dưới đây:

```html
<p id="lesson" class="lesson" style="line-height: 1.6;">Ôn cây DOM</p>
```

Ta có thể giữ một tham chiếu tới khối inline:

```js
const lesson = document.getElementById("lesson");
if (!lesson) throw new Error("Thiếu #lesson");

const inline = lesson.style;
console.log(inline.getPropertyValue("line-height")); // "1.6"
console.log(inline.getPropertyValue("font-size"));   // ""
```

Chuỗi rỗng ở `font-size` không có nghĩa văn bản không có cỡ chữ. Nó cho biết phép đọc này không tìm được giá trị inline tương ứng. Stylesheet hoặc cơ chế kế thừa vẫn có thể cung cấp kiểu dáng.

Trong tài liệu API hiện hành, `style` được mô tả là một `CSSStyleProperties`, kế thừa `CSSStyleDeclaration`; tài liệu và mã cũ thường dùng tên lớp nền `CSSStyleDeclaration`. Các phương thức cần dùng ở đây là `getPropertyValue()`, `setProperty()`, `removeProperty()` và `getPropertyPriority()`. Không cần rẽ nhánh theo tên constructor để dùng chúng. Xem [tài liệu style của HTMLElement](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/style).

Tham chiếu `inline` là một góc nhìn đang sống, không phải bản sao tại lúc khai báo `const`. Nếu mã sau đó thay inline của chính phần tử này, đọc lại qua `inline` thấy dữ liệu mới. Ngược lại, một chuỗi lấy ra trước đó vẫn chỉ là chuỗi của lần đọc ấy:

```js
const item = document.createElement("p");
const declaration = item.style;
const before = declaration.getPropertyValue("font-size");

declaration.fontSize = "20px";
console.log(before);                                  // ""
console.log(declaration.getPropertyValue("font-size")); // "20px"
```

Đối tượng vừa tạo còn tách rời vẫn có thể mang khai báo inline. Ghi được `font-size` không chứng minh `item` đã xuất hiện trong tài liệu, càng không chứng minh người dùng đã thấy thay đổi.

### Ba lớp bằng chứng phải tách riêng

| Câu hỏi của tính năng | Bằng chứng nên dùng | Không nên suy ra |
| --- | --- | --- |
| JavaScript đã đặt khai báo inline nào? | `element.style`, giá trị và priority của property cụ thể | Mọi khai báo ấy đều thắng cascade |
| Trình duyệt đang phân giải kiểu gì cho phần tử? | Computed panel, hoặc API đọc resolved style đúng mục đích | Giá trị đó nhất thiết được đặt trực tiếp trong `style` |
| Kết quả có bố cục, khả năng đọc và thao tác đúng không? | Kiểm thử trình duyệt, viewport, zoom và tương tác cụ thể | Chỉ cần setter chạy không lỗi là đạt |

Ví dụ `.lesson { font-size: 18px; }` nằm trong stylesheet. Nếu `lesson.style.fontSize` là `""`, hãy mở phần quy tắc của thẻ trong DevTools thay vì tự thêm `18px` chỉ để làm log “đủ giá trị”. Thêm inline là thay đổi đầu vào của cascade, không phải một phép quan sát vô hại.

## 2. Chọn cách ghi theo tên property và giá trị CSS

### Tên JavaScript và tên CSS

Với property quen thuộc, dạng camelCase thuận tiện khi tên đã cố định trong mã:

```js
const preview = document.createElement("p");
preview.style.fontSize = "20px";
preview.style.letterSpacing = "0.5px";

console.log(preview.style.fontSize); // "20px"
console.log(preview.style.getPropertyValue("letter-spacing")); // "0.5px"
```

Với nhóm phương thức, dùng tên CSS có gạch nối:

```js
const preview = document.createElement("p");
preview.style.setProperty("font-size", "20px");
preview.style.setProperty("line-height", "1.6");
preview.style.setProperty("letter-spacing", "0.5px");
```

Không đổi thành `setProperty("fontSize", "20px")` theo thói quen truy cập property JavaScript. Một hàm cập nhật dùng danh sách tên CSS cố định dễ đi cùng `getPropertyValue()` và `removeProperty()` hơn việc tự chuyển đổi tên ở nhiều chỗ. Hợp đồng tên và priority của phương thức được mô tả tại [setProperty()](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/setProperty).

### Đơn vị thuộc về giá trị, không được tự thêm cho mọi số

`font-size` có thể nhận một độ dài như `20px`; `line-height` có thể nhận số không đơn vị như `1.6`. Đây là hai hợp đồng CSS khác nhau.

Nếu form cho nhập số `20`, mã phải kiểm tra miền giá trị của ứng dụng rồi tạo chuỗi phù hợp. Không dùng cùng quy tắc “cứ số là thêm px” cho mọi property. Cũng không dùng `parseFloat("20phut")` để hợp thức hóa dữ kiện sai: kết quả số 20 không chứng minh chuỗi nhập đáp ứng hợp đồng của trường.

Một phép gán CSS không hợp lệ có thể không thay đổi khai báo cũ mà không tạo exception. Đừng dùng sự im lặng của Console làm xác nhận thành công. Trong bản thử riêng, đối chiếu lần đọc trước và sau:

```js
const test = document.createElement("p");
test.style.fontSize = "18px";
test.style.fontSize = "khong-phai-co-chu";

console.log(test.style.getPropertyValue("font-size")); // vẫn "18px"
```

Dữ liệu nghiệp vụ và hỗ trợ CSS cũng là hai việc riêng. Một giá trị có thể được parser CSS chấp nhận nhưng không được phép trong ứng dụng, chẳng hạn cỡ chữ 200px trong một thẻ nhỏ. Ví dụ hoàn chỉnh ở dưới chỉ cho số nguyên 14–24; đó là quy tắc thí nghiệm, không phải giới hạn của CSS.

### Priority không nằm trong chuỗi value

Khi thật sự có hợp đồng dùng priority, truyền nó ở đối số riêng:

```js
const test = document.createElement("p");
test.style.setProperty("font-size", "20px", "important");

console.log(test.style.getPropertyValue("font-size"));    // "20px"
console.log(test.style.getPropertyPriority("font-size")); // "important"

test.style.setProperty("font-size", "18px", "");
console.log(test.style.getPropertyPriority("font-size")); // ""
```

Không đưa `!important` vào value, không dùng boolean `true` làm priority. Với lệnh thông thường, `setProperty()` không trả một cờ thành công để nối tiếp như chuỗi thao tác. Khi cần kiểm chứng, đọc giá trị và priority sau khi ghi. [getPropertyPriority()](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/getPropertyPriority) trả về phần priority riêng, giúp tránh nhầm nó với giá trị.

Không dùng `important` làm bước chữa mặc định khi giao diện chưa đổi. Inline thường có sức ưu tiên cao trong các khai báo author thông thường, nhưng cascade còn xét origin, importance và các cơ chế khác. Một quy tắc quan trọng ở stylesheet có thể thắng inline thường. Hãy lần theo quy tắc đang thắng và nguyên nhân trước khi tăng ưu tiên; tham khảo [CSS Cascading and Inheritance](https://drafts.csswg.org/css-cascade/#cascading).

## 3. Xóa một khai báo khác với đặt giá trị mặc định

Muốn nhường lại quyết định cho cascade, xóa property inline cụ thể:

```js
const test = document.createElement("p");
test.style.fontSize = "20px";
const oldValue = test.style.removeProperty("font-size");

console.log(oldValue); // "20px"
console.log(test.style.getPropertyValue("font-size")); // ""
```

`removeProperty()` trả chuỗi giá trị trước khi xóa, không trả cả metadata hoàn tác. Nếu cần phục hồi priority, phải chụp priority trước. Xóa inline cũng không có nghĩa làm giao diện trống hay cỡ chữ bằng 0; stylesheet, kế thừa và defaulting lại được xét. Đây là khác biệt quan trọng giữa:

- `removeProperty("font-size")`: bỏ khai báo do vùng inline ấy cung cấp.
- Đặt một giá trị cụ thể như `18px`: tiếp tục sở hữu quyết định ở inline.
- Đặt `initial`, `inherit` hay `unset`: thêm một chỉ dẫn CSS có ý nghĩa riêng, không phải xóa property.

Xem hợp đồng trả về tại [removeProperty()](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/removeProperty).

### cssText là thay khối, không phải vá một trường

Ở bản thử độc lập:

```js
const test = document.createElement("p");
test.style.setProperty("outline-offset", "4px");
test.style.setProperty("font-size", "20px");
test.style.cssText = "letter-spacing: 1px;";

console.log(test.style.getPropertyValue("letter-spacing")); // "1px"
console.log(test.style.getPropertyValue("font-size"));      // ""
console.log(test.style.getPropertyValue("outline-offset")); // ""
```

Lệnh đó thay nội dung khối inline. `setAttribute("style", ...)` và gán chuỗi trực tiếp cho `element.style` cũng không nên bị hiểu là “chỉ thêm vài dòng”. Một thành phần chỉ sở hữu `font-size` không có quyền xóa `outline-offset` mà phần khác đã đặt. [cssText](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/cssText) hữu ích khi chủ sở hữu thật sự quản lý toàn bộ khối; nó không phải lựa chọn an toàn mặc định cho widget dùng chung phần tử.

`Object.assign(element.style, ...)` không biến nhiều setter thành một giao dịch. Nếu cần kiểm tra toàn bộ dữ liệu trước khi thay đổi, hãy lập kế hoạch giá trị trước; đừng ghi trường đầu rồi mới phát hiện trường sau sai.

## 4. Chụp khai báo để đối chiếu, không chụp nhầm “ảnh giao diện”

### Giá trị đã serialize có thể khác cách viết ban đầu

`getPropertyValue()` trả biểu diễn CSS của khai báo, không cam kết giữ nguyên khoảng trắng, cách viết tắt hay cú pháp màu của chuỗi nguồn. Một shorthand cũng có thể không cho chuỗi mong muốn khi các longhand không biểu đạt được một shorthand thống nhất. Không so toàn bộ `style` với chuỗi HTML ban đầu để xác nhận một thay đổi cỡ chữ. Nguồn tra cứu cho việc serialize là [getPropertyValue()](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/getPropertyValue).

Với những property mà tính năng sở hữu, chụp dữ kiện nhỏ, rõ nghĩa:

```js
function captureProperties(style, names) {
  return names.map((name) => ({
    name,
    value: style.getPropertyValue(name),
    priority: style.getPropertyPriority(name),
  }));
}

const test = document.createElement("p");
test.style.setProperty("line-height", "1.6", "important");
const saved = captureProperties(test.style, ["font-size", "line-height"]);

test.style.setProperty("line-height", "1.8");
console.log(saved[1].value);    // "1.6"
console.log(saved[1].priority); // "important"
```

Đây là bản sao các chuỗi của lần chụp. Nó không lưu font đã tải, viewport, kết quả cascade hay việc phần tử còn nối với document. Nếu định phục hồi, hợp đồng cần nói rõ danh sách property được sở hữu; không suy rằng chụp ba property cho phép thay mọi inline sau này.

### Liệt kê khối inline khi cần chẩn đoán

Dùng `length` và `item()` để lấy tên các khai báo được liệt kê trong khối. Đừng dùng `for...in` rồi xem mọi khóa và phương thức trên đối tượng style là khai báo của tác giả.

```js
function listInline(style) {
  const rows = [];
  for (let index = 0; index < style.length; index += 1) {
    const name = style.item(index);
    rows.push({
      name,
      value: style.getPropertyValue(name),
      priority: style.getPropertyPriority(name),
    });
  }
  return rows;
}
```

Danh sách này phục vụ báo cáo; không dùng một thứ tự serialize cụ thể làm khóa nghiệp vụ. Nếu định xóa hoặc thay chính các khai báo đang liệt kê, chốt danh sách tên trước để không vừa tăng chỉ số vừa làm tập đang duyệt thay đổi. Hợp đồng liệt kê được ghi tại [item()](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/item).

Shorthand có thể tác động một nhóm longhand. Nếu thành phần A sở hữu `padding` nhưng B lại ghi riêng `padding-left`, hai bên đã có vùng ghi chồng nhau dù tên khác nhau. Viết hợp đồng bằng nhóm tác động, không chỉ đếm số tên property trong mã.

Custom property như `--lesson-gap` dùng `setProperty()` và giữ đúng chữ hoa–thường của tên. Nó có thể tham gia kế thừa và được `var()` sử dụng ở nơi khác; đặt được chuỗi không xác nhận nơi tiêu thụ cuối cùng có giá trị hợp lệ. Bài này không xây pipeline tùy chỉnh biến; xem [CSS Custom Properties](https://www.w3.org/TR/css-variables-1/) khi cần hợp đồng đó.

## 5. Sản phẩm mẫu: bàn chỉnh inline cho đoạn giới thiệu bài học

### Dữ kiện và phạm vi sở hữu

Tạo hai tệp thử nghiệm bên dưới trong cùng thư mục, phục vụ bằng máy chủ HTTP tĩnh đang dùng cho môi trường học tập. Không có Fetch, tài khoản, thư viện hoặc lưu trữ sau khi tải lại.

Bàn chỉnh chỉ sở hữu ba property trên `p#preview`:

- `font-size`: số nguyên 14–24, được ghi thành px.
- `line-height`: số hữu hạn từ 1.2 đến 2, được ghi không đơn vị.
- `letter-spacing`: số hữu hạn từ 0 đến 2, được ghi thành px.

Đầu vào là bản nháp trong form; đầu ra là ba khai báo đã đọc lại và danh sách inline hiện tại. Bản đầu có `line-height: 1.6` cùng `outline-offset: 4px`. Property outline không thuộc quyền sửa của bàn chỉnh. CSS chung còn định nghĩa cỡ chữ 18px, line-height 1.5 và letter-spacing 0px để quan sát việc xóa override.

Các nút có ý nghĩa riêng:

1. **Áp dụng bản nháp:** xác thực cả ba trường, chuẩn bị khai báo bằng một phần tử tách rời, rồi ghi vào đích.
2. **Bỏ ba override:** chỉ xóa ba property do tính năng sở hữu; không biến thành “reset toàn bộ CSS”.
3. **Khôi phục mốc inline đầu:** phục hồi ba cặp value/priority đã chụp khi mount. Những property khác vẫn giữ nguyên trạng thái hiện tại.
4. **Đọc lại:** cập nhật báo cáo khai báo, không tự ghi style để làm dữ liệu đẹp hơn.

### Tệp index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn chỉnh inline cho bài học</title>
  <style>
    body {
      max-width: 56rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font-family: system-ui, sans-serif;
      color: #17212b;
      background: #f5f7fa;
    }
    form { display: grid; gap: 0.75rem; }
    label { display: grid; gap: 0.25rem; }
    input { max-width: 12rem; font: inherit; padding: 0.4rem; }
    button { font: inherit; padding: 0.5rem 0.75rem; }
    .actions { display: flex; flex-wrap: wrap; gap: 0.5rem; }
    .preview {
      padding: 1rem;
      border: 2px solid #4b6178;
      border-radius: 0.5rem;
      background: #fff;
      font-size: 18px;
      line-height: 1.5;
      letter-spacing: 0px;
    }
    #status { min-height: 3em; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main id="style-lab">
    <h1>Bàn chỉnh inline cho đoạn giới thiệu</h1>
    <p>Chỉ chỉnh ba khai báo của đoạn xem trước. Báo cáo không phải computed style.</p>
    <form id="style-form" novalidate>
      <label for="size-input">Cỡ chữ, số nguyên 14–24 px</label>
      <input id="size-input" type="number" min="14" max="24" step="1" value="18" required>
      <label for="height-input">Line-height, số 1.2–2 không đơn vị</label>
      <input id="height-input" type="number" min="1.2" max="2" step="any" value="1.6" required>
      <label for="spacing-input">Khoảng chữ, số 0–2 px</label>
      <input id="spacing-input" type="number" min="0" max="2" step="any" value="0" required>
      <div class="actions">
        <button type="submit">Áp dụng bản nháp</button>
        <button id="clear-owned" type="button">Bỏ ba override</button>
        <button id="restore-initial" type="button">Khôi phục mốc inline đầu</button>
        <button id="inspect-inline" type="button">Đọc lại</button>
      </div>
    </form>
    <h2>Đoạn xem trước</h2>
    <p id="preview" class="preview" style="line-height: 1.6; outline-offset: 4px;">JavaScript giúp cập nhật giao diện. Hãy đọc đúng khai báo, chọn đúng phạm vi và kiểm tra kết quả trước khi kết luận.</p>
    <p id="status" role="status" aria-live="polite"></p>
    <h2>Khai báo inline hiện tại</h2>
    <pre id="report"></pre>
  </main>
</body>
</html>
```

Form có `novalidate` để thông báo và kiểm tra của JavaScript nhất quán trong thí nghiệm. `min`, `max`, `step` và nhãn vẫn diễn đạt hợp đồng cho người đọc; chúng không thay thế xác thực khi giá trị được gán bằng mã.

### Tệp app.js

```js
"use strict";

const OWNED = Object.freeze(["font-size", "line-height", "letter-spacing"]);

function captureOwned(style) {
  return OWNED.map((name) => ({
    name,
    value: style.getPropertyValue(name),
    priority: style.getPropertyPriority(name),
  }));
}

function inventory(style) {
  const result = [];
  for (let i = 0; i < style.length; i += 1) {
    const name = style.item(i);
    result.push({
      name,
      value: style.getPropertyValue(name),
      priority: style.getPropertyPriority(name),
    });
  }
  return result;
}

function numberInRange(input, label, min, max, integer = false) {
  const raw = input.value.trim();
  if (raw === "") throw new Error(`${label}: cần nhập một số.`);
  const value = Number(raw);
  if (!Number.isFinite(value) || value < min || value > max) {
    throw new Error(`${label}: cần số hữu hạn từ ${min} đến ${max}.`);
  }
  if (integer && !Number.isInteger(value)) {
    throw new Error(`${label}: cần số nguyên.`);
  }
  return value;
}

function readDraft(refs) {
  return {
    size: numberInRange(refs.size, "Cỡ chữ", 14, 24, true),
    height: numberInRange(refs.height, "Line-height", 1.2, 2),
    spacing: numberInRange(refs.spacing, "Khoảng chữ", 0, 2),
  };
}

function writeDraft(style, model) {
  style.fontSize = `${model.size}px`;
  style.setProperty("line-height", String(model.height), "");
  style.setProperty("letter-spacing", `${model.spacing}px`, "");
}

function preparePlan(doc, model) {
  const probe = doc.createElement("span");
  writeDraft(probe.style, model);
  const plan = captureOwned(probe.style);
  if (plan.some((row) => row.value === "")) {
    throw new Error("Môi trường không chấp nhận đủ ba khai báo của bản thử.");
  }
  return plan;
}

function sameDeclarations(actual, expected) {
  return actual.length === expected.length && actual.every((row, index) => {
    const other = expected[index];
    return row.name === other.name && row.value === other.value &&
      row.priority === other.priority;
  });
}

function restoreOwned(style, snapshot) {
  for (const row of snapshot) {
    if (row.value === "") style.removeProperty(row.name);
    else style.setProperty(row.name, row.value, row.priority);
  }
}

function mountInlineStyleLab(doc) {
  const root = doc.getElementById("style-lab");
  const schema = {
    form: ["style-form", "FORM"],
    size: ["size-input", "INPUT"],
    height: ["height-input", "INPUT"],
    spacing: ["spacing-input", "INPUT"],
    clear: ["clear-owned", "BUTTON"],
    restore: ["restore-initial", "BUTTON"],
    inspect: ["inspect-inline", "BUTTON"],
    preview: ["preview", "P"],
    status: ["status", "P"],
    report: ["report", "PRE"],
  };
  const refs = {};
  const errors = [];
  if (!root || doc.querySelectorAll("#style-lab").length !== 1) {
    console.error("Cần đúng một #style-lab.");
    return null;
  }
  for (const [key, [id, tag]] of Object.entries(schema)) {
    const node = doc.getElementById(id);
    if (!node || node.tagName !== tag || !root.contains(node) ||
        doc.querySelectorAll(`#${id}`).length !== 1) {
      errors.push(id);
    } else refs[key] = node;
  }
  if (errors.length > 0) {
    console.error("Sai hoặc thiếu phần tử:", errors.join(", "));
    return null;
  }

  const inline = refs.preview.style;
  const initial = captureOwned(inline);
  let disposed = false;

  function isCurrent() {
    return !disposed && root.isConnected &&
      doc.getElementById("style-lab") === root &&
      Object.entries(schema).every(([key, [id]]) =>
        doc.getElementById(id) === refs[key] && root.contains(refs[key]));
  }

  function report(message) {
    if (!isCurrent()) return;
    refs.status.textContent = message;
    refs.report.textContent = JSON.stringify({
      scope: "Chỉ khai báo inline, không phải kết quả cascade hay bố cục",
      owned: captureOwned(inline),
      allInline: inventory(inline),
    }, null, 2);
  }

  function action(work) {
    if (!isCurrent()) return;
    try {
      report(work());
    } catch (error) {
      report(`Không hoàn tất: ${error.message} Xem bản chụp hiện tại bên dưới.`);
    }
  }

  function onSubmit(event) {
    event.preventDefault();
    action(() => {
      const model = readDraft(refs);
      const expected = preparePlan(doc, model);
      writeDraft(inline, model);
      if (!sameDeclarations(captureOwned(inline), expected)) {
        throw new Error("Khai báo đọc lại không khớp kế hoạch đã phân tích.");
      }
      return "Đã ghi và đọc lại ba khai báo inline. Hãy kiểm tra cascade và khả năng đọc trong trình duyệt.";
    });
  }

  function onClear() {
    action(() => {
      for (const name of OWNED) inline.removeProperty(name);
      if (captureOwned(inline).some((row) => row.value !== "")) {
        throw new Error("Chưa bỏ được hết ba override.");
      }
      return "Đã bỏ ba override; các ô vẫn là bản nháp. Stylesheet và cascade quyết định kiểu dáng tiếp theo.";
    });
  }

  function onRestore() {
    action(() => {
      restoreOwned(inline, initial);
      if (!sameDeclarations(captureOwned(inline), initial)) {
        throw new Error("Chưa phục hồi đúng mốc inline đầu.");
      }
      for (const input of [refs.size, refs.height, refs.spacing]) {
        input.value = input.defaultValue;
      }
      return "Đã khôi phục ba property về mốc mount; các property khác không bị thay khối.";
    });
  }

  function onInspect() {
    action(() => "Đã chụp các khai báo inline hiện tại; không tự sửa stylesheet.");
  }

  const bindings = [
    [refs.form, "submit", onSubmit],
    [refs.clear, "click", onClear],
    [refs.restore, "click", onRestore],
    [refs.inspect, "click", onInspect],
  ];
  for (const [node, type, handler] of bindings) {
    node.addEventListener(type, handler);
  }
  report("Sẵn sàng. Bản đầu chỉ có line-height trong ba property được quản lý.");

  return {
    dispose() {
      if (disposed) return;
      disposed = true;
      for (const [node, type, handler] of bindings) {
        node.removeEventListener(type, handler);
      }
    },
  };
}

const styleDemo = mountInlineStyleLab(document);
```

### Quan sát một lượt đúng và các nhánh khác nhau

Khi mở trang gốc, `owned` có `font-size` và `letter-spacing` rỗng, còn `line-height` là `1.6`. `allInline` còn cho thấy `outline-offset: 4px`. Những giá trị stylesheet như 18px không tự được điền vào bảng `owned`.

Nhập lần lượt `20`, `1.8`, `0.5`, bấm áp dụng. Báo cáo phải có ba khai báo tương ứng, priority thường rỗng, còn outline-offset vẫn là 4px. Đoạn xem trước có thể đổi hình thức theo CSS hiện hành; trạng thái thành công của ứng dụng chỉ khẳng định đã ghi và đọc lại inline như kế hoạch.

Bấm **Bỏ ba override**. Ba value quản lý trở về rỗng, outline-offset vẫn còn. Trên fixture không có quy tắc khác, CSS chung của preview lại quyết định các giá trị kiểu chữ. Các ô không tự trở thành bản sao của computed style: chúng vẫn là bản nháp để người học áp dụng lần sau.

Bấm **Khôi phục mốc inline đầu**. Font-size và letter-spacing vẫn vắng ở inline, line-height trở lại 1.6. Đây không phải một lệnh “mọi thứ quay về như chưa chạy”: chỉ ba property được phục hồi; không xóa property ngoài phạm vi đã được thêm trong phiên.

Năm lựa chọn thiết kế đáng chú ý:

- **Chủ sở hữu chỉ có ba tên cố định.** Người nhập không tự chọn một tên CSS hoặc chuỗi `cssText`. Quy tắc số của form không trở thành một trình sửa CSS tùy ý.
- **Xác thực cả lượt trước khi ghi đích.** `readDraft()` phải thành công đủ ba trường. Probe kiểm tra biểu diễn CSS trong môi trường hiện tại nhưng không đo giao diện. Cách này không tạo bảo đảm giao dịch cho mọi CSSOM; nó chỉ giảm lỗi đầu vào trước các setter đồng bộ của bản thử.
- **Đối chiếu biểu diễn đã phân tích.** Cả plan và đích được đọc bằng cùng API, thay vì so chuỗi người nhập với `style` nguyên khối.
- **Reset theo value và priority.** Chụp trước khi sửa, phục hồi chỉ phần được sở hữu. Gán lại toàn bộ cssText ban đầu sẽ xóa thay đổi hợp lệ của phần khác.
- **Báo cáo bằng chữ và có vòng đời.** `textContent` hiển thị JSON; cập nhật báo cáo không làm thay đổi preview đang đo. `dispose()` gỡ listener nhưng không tự hoàn tác kiểu dáng. Trong ứng dụng mount/unmount, nơi sở hữu cần chọn rõ có phục hồi trước khi tháo hay giữ kiểu hiện tại.

Thử nhánh dữ liệu trong một bản sao: nhập `25` vào cỡ chữ, hoặc để trống line-height, rồi áp dụng. Không property đích nào được ghi bởi lượt sai ấy vì việc đọc và kiểm tra dừng trước `writeDraft(inline, model)`. Khôi phục ba số hợp lệ để xác nhận có thể tiếp tục mà không tải lại.

Thử nhánh cấu trúc riêng: đổi `id="report"` trong HTML nhưng không sửa mã. Console phải báo thiếu report và các listener không được gắn một phần. Không chữa bằng một timer: chờ thêm không tạo ra ID đã viết sai.

## 6. Chẩn đoán theo đúng lớp và giữ ranh giới ghi

Với lỗi “set rồi mà không đổi”, ghi lại Element đích, property, chuỗi value, priority, thời điểm đọc và quy tắc đang thắng. Sau đó lần theo thứ tự:

```mermaid
flowchart TD
    A["Xác nhận đúng Element và instance"] --> B["Đọc value và priority trước thao tác"]
    B --> C["Kiểm tra dữ liệu và tên CSS"]
    C --> D["Ghi đúng property được sở hữu"]
    D --> E{"Inline đọc lại đúng chưa?"}
    E -->|Không| F["Đối chiếu parser, dữ liệu và vùng ghi"]
    E -->|Có| G["Kiểm tra quy tắc cascade trong DevTools"]
    G --> H["Thử viewport, zoom và khả năng đọc"]
```

Một vài tình huống cần phân loại riêng:

- **Inline rỗng nhưng có giao diện:** xem stylesheet và kế thừa; không ghi thêm chỉ để lấp dữ liệu báo cáo.
- **Inline đúng nhưng quy tắc khác thắng:** xem priority và nguồn quy tắc. Đừng thêm important ở mọi nơi.
- **Property được ghi nhưng không có tác dụng mong muốn:** kiểm tra ngữ cảnh CSS của property, loại phần tử và những điều kiện như kích thước vùng chứa. API ghi khai báo không hiểu yêu cầu thiết kế của ứng dụng.
- **Một tùy chỉnh mất sau lần render khác:** xem mã nào thay toàn cssText, đặt lại style attribute hoặc dựng Element mới. Cùng ID trên màn hình không có nghĩa cùng đối tượng đã lưu.
- **Khôi phục làm mất kiểu của widget khác:** hợp đồng sở hữu đang quá rộng hoặc snapshot toàn khối đã được áp lại. Chuyển về phục hồi các tên không chồng nhau.
- **Chữ quá nhỏ, vỡ khi zoom hoặc cản focus:** kiểm thử kết quả trực quan và tương tác, không chỉ báo cáo CSSOM. Giới hạn của bản thử không thay cho chính sách accessibility của sản phẩm.

Khi nhiều thay đổi cùng lượt, đọc dữ liệu đầu vào trước, ghi nhóm property cần thiết rồi tạo báo cáo sau. Không xen đo kích thước giữa từng setter chỉ để lấy số “đã cập nhật”; việc đo layout và tối ưu lịch đọc/ghi cần một mục tiêu kiểm thử riêng. Bài này không cam kết số lần render hay hiệu năng từ số setter.

## Lỗi thường gặp và cách sửa

Mỗi ca cần một fixture sạch. Đọc đúng Element, tên property, value, priority và mốc thời gian trước khi đổi API; một log mở rộng sau đó không thay cho bản chụp của lượt lỗi.

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Inline rỗng nên ghi lại mọi giá trị đang thấy trong Computed. | Đã trộn quan sát với cập nhật; mã tạo thêm override và làm thay đổi cascade của thẻ. | Giữ riêng bảng khai báo và bảng kiểu phân giải. Với p do stylesheet đặt 18px, xác nhận inline vẫn rỗng nếu chưa có yêu cầu sửa. |
| Truyền tên fontSize vào setProperty hoặc gán số 20 rồi chờ font-size nhận 20px. | Tên phương thức nhận là tên CSS; giá trị độ dài không tự nhận đơn vị nghiệp vụ. Khai báo có thể bị bỏ qua. | Dùng tên cố định font-size và chuỗi 20px sau xác thực; đọc lại đúng property thay vì chỉ nhìn Console không lỗi. |
| Chèn !important trong value hoặc dùng true làm priority. | Value và priority có hai hợp đồng riêng; đầu vào sai có thể làm thao tác không được áp dụng. | Truyền important hoặc chuỗi rỗng ở đối số thứ ba; đối chiếu getPropertyValue và getPropertyPriority độc lập. |
| Dùng cssText hoặc style attribute để đổi riêng line-height. | Cả khối inline bị thay; outline-offset hay giá trị của widget khác có thể mất. | Sửa một tên qua setProperty; kiểm kê trước và sau để xác nhận property ngoài quyền sở hữu còn nguyên. |
| Chỉ giữ chuỗi do removeProperty trả về rồi báo đã lưu đủ dữ liệu hoàn tác. | Chuỗi không giữ priority hay việc những tên khác đã đổi; phục hồi có thể mất important. | Chụp value và priority trước khi xóa. Phục hồi từng tên có phạm vi rõ, rồi so cả hai trường. |
| Sửa trường đầu rồi mới kiểm tra trường sau, hoặc tự coi các setter là transaction. | Một bản nháp sai có thể đã ghi một phần. Kiểm tra CSS chấp nhận cũng không thay cho giới hạn của ứng dụng. | Đọc đủ ba trường và chuẩn bị plan trước setter đích. Với cỡ 25px của demo, xác nhận không có khai báo đích nào bị thay. |
| Ghi đúng inline rồi liên tục tăng priority để làm giao diện giống dự đoán. | Lỗi có thể nằm ở cascade, sai Element, instance đã thay hoặc điều kiện trình bày. Nới priority che nguyên nhân và tăng xung đột. | Xác minh đối tượng trước, mở quy tắc đang thắng trong DevTools, rồi kiểm tra viewport và tương tác; sửa đúng nơi sở hữu thay vì thêm important đại trà. |

## Bài thực hành

Mỗi bài dùng một Element thử mới hoặc một bản sao tải lại riêng, không sửa trang sản phẩm. Các số và giới hạn sau là dữ kiện học tập. Nộp bảng hoặc kết quả đọc được cùng một câu giải thích trước khi mở gợi ý.

1. **Tách khai báo với kiểu phân giải.** Tạo p không có style attribute, class sample, với quy tắc duy nhất liên quan cỡ chữ là .sample đặt font-size 18px. Ghi giá trị p.style.fontSize và cỡ chữ trong Computed; nộp hai cột và giải thích vì sao không cần tự điền 18px vào inline.
2. **Đọc lại sau dữ liệu sai.** Tạo p mới, đặt inline font-size 18px rồi gán chuỗi khong-phai-co-chu vào property fontSize. Ở bản demo riêng, đặt ba ô là 25, 1.8, 0.5 rồi submit. Nộp giá trị font-size của p và ba khai báo đích trước/sau submit, chỉ rõ lớp nào bỏ qua CSS sai và lớp nào chủ động từ chối bản nháp.
3. **Khôi phục đủ priority.** Trên p mới có outline-offset 4px, đặt line-height 1.6 với priority important. Chụp riêng line-height, đổi sang 1.8 thường rồi phục hồi từ snapshot. Nộp value và priority sau từng bước cùng outline-offset cuối; phần phục hồi không được gán cssText.
4. **Giữ phần ngoài quyền sở hữu.** Từ demo gốc, áp dụng 20, 1.8, 0.5. Trên đúng preview, thêm outline-color blue bằng setProperty, rồi bấm Bỏ ba override và Khôi phục mốc inline đầu. Nộp bảng của font-size, line-height, letter-spacing, outline-offset và outline-color sau hai nút; bảng phải cho thấy ranh giới hoàn tác.
5. **So sánh hai vùng ghi.** Tạo hai p A và B cùng có outline-offset 4px, line-height 1.6. Với A, gán cssText chỉ chứa font-size 20px; với B, chỉ setProperty font-size 20px. Nộp bảng hiện diện và giá trị của ba tên trên từng p; chọn cách phù hợp nếu mã chỉ được sở hữu cỡ chữ và giải thích bằng dữ liệu.
6. **Điều tra cascade trước khi sửa.** Trong một bản sao demo, thêm quy tắc .preview đặt font-size 22px với important vào stylesheet; không có quy tắc cỡ chữ nào khác có priority cao hơn. Áp dụng bản nháp 18, 1.6, 0. Nộp value và priority inline, quy tắc cỡ chữ đang thắng trong DevTools và giá trị phân giải. Kết luận đây có phải lỗi ghi inline không; đừng tăng priority chỉ để làm phép thử biến mất.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Inline là chuỗi rỗng; Computed cho 18px trong fixture đã nêu. Stylesheet cấp cỡ chữ mà không tạo khai báo inline. Gán thêm 18px sẽ sửa đầu vào cascade, không chỉ ghi nhận kết quả quan sát.
2. p vẫn đọc 18px vì chuỗi gán không phải giá trị font-size hợp lệ. Ở demo gốc, đích vẫn có font-size rỗng, line-height 1.6 và letter-spacing rỗng: readDraft từ chối 25 trước preparePlan và writeDraft đích. Hai kiểu từ chối cần được phân loại riêng; không dùng cả hai để suy rằng ứng dụng đã thành công.
3. Snapshot gồm value 1.6, priority important. Sau đổi, cặp là 1.8 và chuỗi rỗng; sau phục hồi qua setProperty với cặp đã chụp, cặp lại là 1.6 và important. Outline-offset vẫn 4px vì không nằm trong tên được phục hồi. Chỉ giữ giá trị trả về của removeProperty không đủ để tái lập priority.
4. Sau Bỏ ba override, cả ba value sở hữu đều rỗng; outline-offset vẫn 4px và outline-color vẫn là màu blue đã được CSSOM serialize. Sau Khôi phục, chỉ line-height về 1.6, còn font-size và letter-spacing rỗng; hai property outline vẫn giữ. Không đòi outline-color phải có đúng cách viết đầu vào: đối chiếu một biểu diễn CSSOM ổn định của cùng màu, không nhầm việc serialize với mất khai báo.
5. A có font-size 20px nhưng outline-offset và line-height rỗng vì cả khối cũ bị thay. B có font-size 20px, outline-offset 4px và line-height 1.6. Chọn setter theo tên trên B cho quyền sở hữu hẹp; đối chiếu property chứ không giả định một thứ tự cssText cụ thể.
6. Inline font-size là 18px, priority rỗng; quy tắc stylesheet important 22px thắng khai báo author thường ấy nên kiểu phân giải là 22px trong fixture. Readback inline đúng không có nghĩa nó thắng cascade. Nếu yêu cầu sản phẩm muốn 18px, trước hết cần quyết định tại chủ sở hữu stylesheet hoặc hợp đồng priority, không âm thầm tăng quyền ghi của widget.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ const inline = preview.style không chụp được kiểu dáng tại thời điểm khai báo, nhưng giữ một chuỗi từ getPropertyValue thì có thể lưu lại giá trị của lần đọc?
2. setProperty trả undefined và Console không có exception. Những bằng chứng nào còn cần trước khi báo cập nhật đúng yêu cầu giao diện?
3. Xóa font-size inline, đặt font-size initial và đặt 18px có cùng ý nghĩa đối với cascade không? Nêu điểm khác biệt quyết định.
4. Hai thành phần nói rằng chúng chỉ sửa hai tên khác nhau: padding và padding-left. Điều đó đã đủ chứng minh vùng ghi không chồng nhau chưa?
5. getPropertyValue serialize giá trị khác chuỗi nhập ban đầu. Vì sao điều này không tự chứng minh ghi thất bại, và nên thiết kế phép đối chiếu nhỏ thế nào?
6. dispose đã gỡ listener của demo. Có thể kết luận ba khai báo inline đã quay về mốc mount hoặc vùng preview hiện vẫn là đúng Element ban đầu không?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. inline tham chiếu đối tượng liên kết với khối khai báo đang sống; lần đọc sau thấy thay đổi của cùng phần tử. Chuỗi đã lấy là dữ liệu của lần đọc ấy và không tự biến đổi cùng CSSOM.
2. Cần đọc đúng property và priority trên đúng Element, đối chiếu dữ liệu đã xác thực, rồi kiểm tra cascade cùng kết quả trình bày/tương tác theo yêu cầu. Không có exception chỉ là một tín hiệu của lời gọi, không phải gate cho mọi tầng.
3. Xóa bỏ nguồn khai báo inline để các nguồn còn lại được xét. initial vẫn là một chỉ dẫn CSS tại vị trí inline; 18px lại cố định một độ dài. Những cách này có thể tình cờ cho cùng giao diện nhưng thể hiện các hợp đồng khác nhau.
4. Chưa. Shorthand padding có thể ghi các longhand, gồm padding-left. Phải chia quyền theo nhóm tác động thực tế hoặc thiết kế một nơi điều phối, không chỉ kiểm tra hai chuỗi tên khác nhau.
5. CSSOM có biểu diễn serialize chuẩn hóa. Hãy đọc value và priority của đúng nhóm tên; nếu cần, chuẩn bị cùng giá trị qua một khối thử để so biểu diễn đã phân tích. Phép đối chiếu này vẫn không thay kiểm tra computed style hay hình học.
6. Không. dispose chỉ kết thúc hành vi do instance đăng ký; nó không tự phục hồi style. Tham chiếu còn tồn tại cũng không chứng minh phần tử vẫn nối vào đúng root hiện hành: quyền sở hữu và chính sách hoàn tác cần được kiểm tra riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phép đọc ghi rõ đang quan sát inline, kiểu phân giải hay kết quả trình bày.
- [ ] Element đích và instance được xác minh trước mỗi hành động, không chỉ dùng lại ID đã lưu từ lần mount cũ.
- [ ] Tên có gạch nối dùng đúng cho các phương thức CSSOM, không trộn với tên camelCase của JavaScript.
- [ ] Ba số của bản nháp được kiểm tra đầy đủ về rỗng, hữu hạn, miền và điều kiện số nguyên trước khi ghi đích.
- [ ] Đơn vị và priority đi đúng hợp đồng; ca priority rỗng và important được đối chiếu riêng.
- [ ] Kết quả đọc lại khớp plan đã phân tích và lỗi không bị biến thành thông báo thành công.
- [ ] Clear/restore chỉ tác động ba property đã nhận quyền, giữ được các property outline nằm ngoài phạm vi.
- [ ] Có ca dữ liệu sai và thiếu phần tử HTML, không gắn handler hoặc cập nhật một phần để che lỗi.
- [ ] Đã thử quy tắc cascade cạnh tranh, zoom, viewport và khả năng đọc bằng trình duyệt mục tiêu trước khi dùng mẫu tương tự trong sản phẩm.
- [ ] Gọi dispose khi kết thúc instance và phân biệt rõ cleanup listener với hoàn tác khai báo.

## Ghi nhớ

Chọn đúng khối khai báo, xác thực trước khi ghi và đọc lại theo đúng lớp. Một giá trị inline rỗng không chứng minh giao diện thiếu kiểu, còn một setter thành công không thay cho nghiệm thu cascade và tương tác.

## Tài liệu tham khảo

- [CSSOM: CSSStyleDeclaration và ElementCSSInlineStyle](https://drafts.csswg.org/cssom/) — nguồn chuẩn đang được phát triển cho khối khai báo, các phương thức đọc/ghi và liên kết style của phần tử; đối chiếu với hành vi của trình duyệt mục tiêu.
- [MDN: HTMLElement.style](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/style) — tra đối tượng inline đang sống, quan hệ CSSStyleProperties/CSSStyleDeclaration và truy cập tên JavaScript.
- [MDN: setProperty()](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/setProperty) và [getPropertyPriority()](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/getPropertyPriority) — tra tên CSS, value, priority và cách đọc cờ important riêng.
- [MDN: getPropertyValue()](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/getPropertyValue), [removeProperty()](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/removeProperty) và [item()](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/item) — đối chiếu serialize giá trị, kết quả xóa và liệt kê khai báo.
- [MDN: cssText](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/cssText) — phân biệt thay khối inline với cập nhật một property.
- [CSS Cascading and Inheritance](https://drafts.csswg.org/css-cascade/#cascading) — tra quy trình xét khai báo, importance, origin và defaulting khi inline không phải nguồn quyết định cuối.
- [CSS Custom Properties Level 1](https://www.w3.org/TR/css-variables-1/) — tra tên custom property, kế thừa và thay thế biến; không suy hỗ trợ giá trị cuối từ một lần setProperty.
