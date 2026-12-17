# Đọc và ghi dữ liệu qua dataset

> **Trọng tâm:** Đọc và ghi đúng khóa dữ liệu của phần tử, rồi chuyển chuỗi thành model trước khi tính toán hoặc đổi giao diện. **Nguyên tắc cốt lõi:** phân biệt thiếu, rỗng và sai định dạng; chỉ ghi sau khi toàn bộ đầu vào liên quan đã hợp lệ.

## Mục tiêu học tập

- Ánh xạ tên `data-*` sang khóa camelCase hoặc khóa cần dấu ngoặc vuông mà không đoán sai tên.
- Phân biệt thuộc tính vắng, chuỗi rỗng và chuỗi có nội dung bằng phép kiểm tra sự hiện diện phù hợp.
- Xác thực thời lượng và trạng thái ghim trước khi tạo model có kiểu số hoặc boolean.
- Thiết kế luồng cập nhật không ghi dở dang và xóa đúng một khóa dữ liệu tùy chọn.
- Kiểm chứng riêng dữ liệu DOM, nội dung hiển thị, trạng thái nút và khả năng khôi phục của ví dụ.

Một thẻ bài học có thể mang mã bài, thời lượng và trạng thái ghim dưới dạng `data-*`. JavaScript cần đọc những giá trị ấy để tính toán, nhưng DOM không tự biến chuỗi `"25"` thành số hay chuỗi `"false"` thành boolean. Bài học này xây một hợp đồng nhỏ giữa HTML và mã xử lý: biết tên nào được ánh xạ, kiểm tra dữ liệu ở đâu và khi nào giao diện phải được cập nhật.

Phạm vi là JavaScript chạy trong trình duyệt, dùng phần tử HTML làm điểm gắn dữ liệu cho giao diện. Không có yêu cầu mạng, cơ sở dữ liệu hay lưu trữ bền vững trong ví dụ. Mọi mã và dữ kiện dưới đây là dữ liệu thử nghiệm cho một trang học tập.

## 1. dataset là lối truy cập thuộc tính, không phải kho dữ liệu riêng

Xét phần tử:

```html
<article id="lesson" data-lesson-id="dom-08" data-minutes="25">
  <h2>Thực hành DOM</h2>
</article>
```

Hai cách đọc sau nhìn vào cùng dữ liệu của phần tử:

```js
const lesson = document.querySelector("#lesson");

if (!lesson) {
  throw new Error("Thiếu phần tử #lesson");
}

console.log(lesson.getAttribute("data-lesson-id")); // "dom-08"
console.log(lesson.dataset.lessonId);              // "dom-08"
console.log(lesson.dataset.minutes);               // "25"
console.log(typeof lesson.dataset.minutes);        // "string"
```

`dataset` trả một `DOMStringMap` gắn với phần tử. Ghi vào một khóa của map làm thay đổi thuộc tính `data-*` tương ứng; sửa thuộc tính ấy bằng `setAttribute()` cũng được nhìn thấy qua map. Nó không phải bản sao được chụp tại lần truy cập đầu tiên. Hợp đồng nền tảng được định nghĩa trong [HTML Standard: custom data attributes và dataset](https://html.spec.whatwg.org/multipage/dom.html#dom-dataset).

Ví dụ, trong một bản sao thử nghiệm có phần tử ở trên:

```js
const card = document.querySelector("#lesson");

if (!card) {
  throw new Error("Thiếu #lesson");
}

const map = card.dataset;
card.setAttribute("data-minutes", "30");
console.log(map.minutes);                     // "30"

map.minutes = "40";
console.log(card.getAttribute("data-minutes")); // "40"
```

Gán một property của `dataset` khác với thay toàn bộ `dataset`. Viết `card.dataset = { minutes: "40" }` không phải thao tác thay các thuộc tính dữ liệu; hãy viết `card.dataset.minutes = "40"`. Cũng đừng dùng `card.minutes = 40` để mong có `data-minutes`: đó là một property JavaScript khác, không có hợp đồng tự phản chiếu vào thuộc tính này.

Quy tắc thiết kế của ví dụ: `data-lesson-id` là mã liên kết với bài; `data-minutes` là giá trị cấu hình nhỏ; JavaScript chuyển nó sang kiểu số trước khi tính. Nếu ứng dụng có hàng nghìn bản ghi hoặc trạng thái phức tạp, hãy giữ model trong bộ nhớ hoặc nguồn dữ liệu phù hợp và chỉ đặt mã cần liên kết lên phần tử.

## 2. Tên HTML và tên JavaScript không luôn giống hệt nhau

Với cách đặt tên phổ biến, viết tên thuộc tính bằng chữ thường và dấu gạch nối; đọc bằng khóa camelCase:

| Thuộc tính HTML | Khóa của dataset | Cách đọc |
| --- | --- | --- |
| `data-lesson-id` | `lessonId` | `card.dataset.lessonId` |
| `data-estimated-minutes` | `estimatedMinutes` | `card.dataset.estimatedMinutes` |
| `data-pinned` | `pinned` | `card.dataset.pinned` |
| `data-app-version` | `appVersion` | `card.dataset.appVersion` |

Đừng suy rằng mọi dấu gạch nối đều biến mất. Phép đổi tên chỉ xử lý dấu `-` đứng ngay trước chữ ASCII thường theo quy tắc của nền tảng. Một tên như `data-part-2` giữ khóa `part-2`; phải dùng dấu ngoặc vuông để đọc. Để đội phát triển ít nhầm, bộ dữ liệu của bài học chỉ dùng các tên thông thường ở bảng trên, không khai thác các trường hợp tên khó đọc.

```js
const piece = document.createElement("div");
piece.setAttribute("data-part-2", "bổ sung");

console.log(piece.dataset["part-2"]); // "bổ sung"

const key = "lessonId";
piece.dataset[key] = "dom-08";
console.log(piece.getAttribute("data-lesson-id")); // "dom-08"
```

Ở chiều ghi, dùng khóa camelCase tương ứng. `piece.dataset["lesson-id"] = "dom-08"` không phải cách thay thế cho `piece.dataset.lessonId`; khóa chứa dấu gạch nối trước chữ thường bị từ chối. Dấu ngoặc vuông chỉ cho phép truyền tên khóa bằng chuỗi, không bỏ các quy tắc của `DOMStringMap`.

Tên cũng cần có chủ sở hữu. Một widget có thể dùng `data-course-card-id` thay vì một tên quá chung như `data-id` nếu trang ghép nhiều thư viện. Chọn một quy ước, ghi rõ bên nào được thay từng khóa và không lấy các attribute dành cho browser như `disabled` hay `aria-pressed` làm tên tùy ý.

## 3. Tách chuỗi, giá trị rỗng, sự vắng mặt và giá trị đã kiểm tra

Thử ba phần tử độc lập:

```html
<div id="a"></div>
<div id="b" data-note=""></div>
<div id="c" data-note="Nhớ kiểm tra biên"></div>
```

Đối chiếu bằng Console:

```js
for (const id of ["a", "b", "c"]) {
  const node = document.getElementById(id);
  if (!node) throw new Error(`Thiếu #${id}`);

  console.log({
    id,
    hasAttribute: node.hasAttribute("data-note"),
    attribute: node.getAttribute("data-note"),
    ownKey: Object.hasOwn(node.dataset, "note"),
    value: node.dataset.note
  });
}
```

Kết quả cần phân biệt:

| Phần tử | hasAttribute / ownKey | getAttribute | dataset.note |
| --- | --- | --- | --- |
| a | `false` / `false` | `null` | `undefined` |
| b | `true` / `true` | `""` | `""` |
| c | `true` / `true` | chuỗi ghi chú | chuỗi ghi chú |

Với dữ liệu tùy chọn, sự vắng mặt có thể nghĩa là “không cung cấp”. Chuỗi rỗng lại có thể là một giá trị được cung cấp nhưng chưa có nội dung. Hợp đồng ứng dụng phải quyết định có chấp nhận cả hai hay chuẩn hóa về một trường hợp. Trong sản phẩm mẫu, ghi chú sau khi trim rỗng sẽ được xóa hẳn bằng `delete`.

Không kiểm tra sự hiện diện bằng `if (card.dataset.note)`: cả khóa vắng và khóa rỗng đều đi vào nhánh false. Khi cần biết khóa riêng có tồn tại, dùng `Object.hasOwn(card.dataset, "note")`, không gọi `card.dataset.hasOwnProperty()` vì tên đó có thể trùng với dữ liệu. Toán tử `in` còn xét chuỗi prototype; nó không chỉ hỏi một thuộc tính dữ liệu của chính phần tử. [ECMAScript: Object.hasOwn](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.hasown) là nguồn tra cứu phép kiểm tra own property.

### Số và boolean phải có hợp đồng riêng

Ví dụ này cho thấy ba lỗi khác nhau:

```js
const data = document.createElement("div");
data.dataset.minutes = "25";
data.dataset.pinned = "false";

console.log(data.dataset.minutes + 5); // "255", không phải 30
console.log(Boolean(data.dataset.pinned)); // true: chuỗi không rỗng
console.log(Number(""));             // 0, chưa chứng minh là đầu vào hợp lệ
```

Nếu thời lượng phải là số nguyên từ 1 đến 240, không chỉ gọi `Number()` rồi xem kết quả có “trông giống số” hay không. Đầu tiên kiểm tra rằng chuỗi có đúng định dạng, sau đó chuyển kiểu và kiểm tra miền. Đây là quy tắc của ứng dụng học tập, không phải giới hạn của `dataset`.

```js
function parseMinutes(raw) {
  if (typeof raw !== "string" || !/^[1-9]\d{0,2}$/.test(raw)) {
    throw new Error("Thời lượng phải là chuỗi số nguyên từ 1 đến 240.");
  }

  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value > 240) {
    throw new Error("Thời lượng phải từ 1 đến 240 phút.");
  }
  return value;
}

function parsePinned(raw) {
  if (raw === "true") return true;
  if (raw === "false") return false;
  throw new Error('data-pinned phải là "true" hoặc "false".');
}

console.log(parseMinutes("25") + 5); // 30
console.log(parsePinned("false"));   // false
```

Hàm cố ý từ chối `"025"`, `"2.5"`, `"25 phút"`, `""` và `" 25 "`. Nó không tự sửa dữ liệu sai. Với input người dùng, caller có thể trim trước khi gọi, nhưng giá trị trong thuộc tính cấu hình phải đúng hợp đồng như đã viết. `parseInt("25 phút", 10)` có thể cho `25`, nên không thích hợp nếu yêu cầu là từ chối cả chuỗi có hậu tố. [ECMAScript: parseInt](https://tc39.es/ecma262/multipage/global-object.html#sec-parseint-string-radix) và [Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger) giúp đối chiếu hai trách nhiệm khác nhau ấy.

## 4. Ghi, xóa và đồng bộ giao diện có chủ đích

Ghi giá trị vào `dataset` không lưu nguyên kiểu JavaScript. Chẳng hạn gán `false`, `null` hoặc `undefined` tạo các giá trị chuỗi tương ứng. Nếu muốn bỏ thuộc tính, phải xóa khóa thay vì gán một “giá trị rỗng” khác:

```js
const card = document.createElement("article");
card.dataset.pinned = false;
console.log(card.getAttribute("data-pinned")); // "false"

card.dataset.note = null;
console.log(card.dataset.note); // "null"
console.log(typeof card.dataset.note); // "string"

delete card.dataset.note;
console.log(card.hasAttribute("data-note")); // false
```

Có thể ghi rõ `String(minutes)` và `String(pinned)` để người đọc biết đang chuyển kiểu. Không trông chờ phép gán giữ object hay array. Nếu thật sự chọn nhúng một cấu hình nhỏ dạng JSON, cần `JSON.stringify()` khi ghi, `JSON.parse()` trong `try/catch` khi đọc và một bước xác thực cấu trúc sau parse. Với object thay đổi thường xuyên, giữ model bên ngoài DOM thường rõ ràng hơn việc tuần tự hóa qua attribute sau mỗi lượt sửa.

Thuộc tính dữ liệu không tự phát sinh hành vi nghiệp vụ. `card.dataset.pinned = "true"` có thể làm selector CSS `[data-pinned="true"]` khớp, nhưng không tự đổi nội dung nút hay trạng thái hỗ trợ tiếp cận. Mã của ứng dụng phải cập nhật văn bản và `aria-pressed` đúng lúc. Selector thuộc tính được mô tả tại [Selectors Level 4: attribute selectors](https://www.w3.org/TR/selectors-4/#attribute-selectors).

Cũng không có sự kiện `change` tự động chỉ vì mã đổi một khóa `dataset`. Khi cần thông báo, dùng một luồng cập nhật rõ ràng hoặc một sự kiện tùy chỉnh có hợp đồng; khi cần quan sát thay đổi bên ngoài, có thể dùng `MutationObserver` theo thiết kế riêng. Không đặt một observer và một hàm render liên tục ghi qua lại cùng attribute mà chưa có quy tắc tránh vòng lặp.

### Luồng cập nhật có một ranh giới ghi

Trong sản phẩm dưới đây, DOM là đầu vào cần đọc lại; model đã xác thực là dữ kiện cho một lượt cập nhật. Hai cổng kiểm tra nằm trước writer để một lỗi ở ghi chú không làm thời lượng bị đổi trước.

```mermaid
flowchart TD
    A["Đọc data-* của đúng phần tử"] --> B["Giữ chuỗi gốc và sự hiện diện"]
    B --> C["Parse và kiểm tra model hiện tại"]
    C --> D{"Model hiện tại hợp lệ?"}
    D -->|Không| E["Báo lỗi; không ghi"]
    D -->|Có| F["Đọc và kiểm tra toàn bộ input mới"]
    F --> G{"Input mới hợp lệ?"}
    G -->|Không| E
    G -->|Có| H["Ghi dataset; xóa khóa tùy chọn vắng"]
    H --> I["Render văn bản, nút và aria-pressed"]
    I --> J["Chụp giá trị để đối chiếu"]
```

Đây là ranh giới cập nhật do ứng dụng quy định, không phải một giao dịch lưu trữ của trình duyệt. Luồng không gửi mạng và không hứa giữ dữ liệu sau khi tải lại trang.

## 5. Sản phẩm mẫu: thẻ bài học có thời lượng và ghi chú tùy chọn

Ta xây một thẻ bài học cho phép thay thời lượng, ghi chú, ghim và khôi phục dữ liệu ban đầu của phiên. Đầu vào ban đầu là `dom-08`, `25` phút và chưa ghim. Mỗi lần áp dụng phải xác thực toàn bộ dữ liệu liên quan trước khi thay đổi DOM.

Tạo hai tệp sau trong một thư mục thử nghiệm riêng. Mở `index.html` qua máy chủ HTTP tĩnh đang dùng trong môi trường học tập. Không cần thư viện ngoài, dữ liệu thật hay kết nối tài khoản.

### File index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát dataset của thẻ bài</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 48rem; margin: 2rem auto; padding: 1rem; }
    article { border: 1px solid #888; border-left: 0.5rem solid #888; padding: 1rem; }
    article[data-pinned="true"] { border-left-color: #176c39; }
    label { display: block; margin-top: 1rem; }
    input { display: block; max-width: 100%; }
    button { margin: 0.75rem 0.5rem 0 0; }
    pre { overflow: auto; padding: 1rem; background: #f2f2f2; }
  </style>
  <script src="app.js" defer></script>
</head>
<body>
  <h1>Quan sát dữ liệu của thẻ bài học</h1>
  <article id="lesson-card"
           data-lesson-id="dom-08"
           data-minutes="25"
           data-pinned="false">
    <h2>Đọc và ghi dữ liệu qua dataset</h2>
    <p id="card-summary"></p>
    <p id="card-note"></p>
    <button id="pin-button" type="button" aria-pressed="false">Ghim bài</button>
  </article>

  <form id="editor" novalidate>
    <label for="minutes-input">Thời lượng, từ 1 đến 240 phút</label>
    <input id="minutes-input" type="text" inputmode="numeric" value="25">
    <label for="note-input">Ghi chú, tối đa 80 đơn vị UTF-16; để trống để bỏ</label>
    <input id="note-input" type="text" maxlength="80">
    <button type="submit">Áp dụng chỉnh sửa</button>
    <button id="reset-button" type="button">Khôi phục đầu phiên</button>
    <button id="inspect-button" type="button">Đọc lại dataset</button>
  </form>

  <p id="message" role="status"></p>
  <pre id="snapshot" aria-label="Bản chụp dữ liệu"></pre>
</body>
</html>
```

### File app.js

```js
(() => {
  "use strict";

  const ids = [
    "lesson-card", "card-summary", "card-note", "pin-button",
    "editor", "minutes-input", "note-input", "reset-button",
    "inspect-button", "message", "snapshot"
  ];
  const nodes = Object.fromEntries(ids.map(id => [id, document.getElementById(id)]));
  const missing = ids.filter(id => !nodes[id]);
  if (missing.length > 0) {
    console.error("Thiếu phần tử bắt buộc:", missing.join(", "));
    return;
  }

  const card = nodes["lesson-card"];
  const form = nodes.editor;
  const minutesInput = nodes["minutes-input"];
  const noteInput = nodes["note-input"];
  const pinButton = nodes["pin-button"];
  const resetButton = nodes["reset-button"];
  const inspectButton = nodes["inspect-button"];
  const message = nodes.message;

  function parseMinutes(raw) {
    if (typeof raw !== "string" || !/^[1-9]\d{0,2}$/.test(raw)) {
      throw new Error("Thời lượng phải là số nguyên từ 1 đến 240.");
    }
    const value = Number(raw);
    if (!Number.isSafeInteger(value) || value > 240) {
      throw new Error("Thời lượng phải từ 1 đến 240 phút.");
    }
    return value;
  }

  function readCard() {
    const id = card.dataset.lessonId;
    if (typeof id !== "string" || !/^[a-z][a-z0-9-]{0,31}$/.test(id)) {
      throw new Error("data-lesson-id thiếu hoặc sai định dạng.");
    }
    const minutes = parseMinutes(card.dataset.minutes);
    const rawPinned = card.dataset.pinned;
    if (rawPinned !== "true" && rawPinned !== "false") {
      throw new Error('data-pinned phải là "true" hoặc "false".');
    }
    let note = null;
    if (Object.hasOwn(card.dataset, "note")) {
      const rawNote = card.dataset.note;
      if (rawNote.length > 80 || rawNote.trim() === "") {
        throw new Error("data-note hiện diện phải có nội dung, tối đa 80 đơn vị UTF-16.");
      }
      note = rawNote.trim();
    }
    return { id, minutes, pinned: rawPinned === "true", note };
  }

  function writeCard(model) {
    card.dataset.lessonId = model.id;
    card.dataset.minutes = String(model.minutes);
    card.dataset.pinned = String(model.pinned);
    if (model.note === null) {
      delete card.dataset.note;
    } else {
      card.dataset.note = model.note;
    }
  }

  function render(model, refillInputs) {
    nodes["card-summary"].textContent =
      `${model.id}: ${model.minutes} phút; ${model.pinned ? "đã ghim" : "chưa ghim"}.`;
    nodes["card-note"].textContent = model.note === null
      ? "Không có ghi chú."
      : `Ghi chú: ${model.note}`;
    pinButton.setAttribute("aria-pressed", String(model.pinned));
    pinButton.textContent = model.pinned ? "Bỏ ghim bài" : "Ghim bài";
    if (refillInputs) {
      minutesInput.value = String(model.minutes);
      noteInput.value = model.note ?? "";
    }
    nodes.snapshot.textContent = JSON.stringify({
      raw: {
        lessonId: card.dataset.lessonId,
        minutes: card.dataset.minutes,
        pinned: card.dataset.pinned,
        hasNote: Object.hasOwn(card.dataset, "note"),
        note: card.dataset.note ?? null
      },
      parsed: model
    }, null, 2);
  }

  function report(error) {
    message.textContent = error instanceof Error ? error.message : "Không xử lý được dữ liệu.";
  }

  let initial;
  try {
    initial = readCard();
    render(initial, true);
    message.textContent = "Sẵn sàng. Dữ liệu chỉ sống trong trang đang mở.";
  } catch (error) {
    report(error);
    return;
  }

  form.addEventListener("submit", event => {
    event.preventDefault();
    try {
      const current = readCard();
      const minutes = parseMinutes(minutesInput.value.trim());
      const note = noteInput.value.trim();
      if (note.length > 80) {
        throw new Error("Ghi chú tối đa 80 đơn vị UTF-16.");
      }
      const next = { ...current, minutes, note: note === "" ? null : note };
      writeCard(next);
      render(next, true);
      message.textContent = "Đã áp dụng và đọc lại dữ liệu của thẻ.";
    } catch (error) {
      report(error);
    }
  });

  pinButton.addEventListener("click", () => {
    try {
      const current = readCard();
      const next = { ...current, pinned: !current.pinned };
      writeCard(next);
      render(next, false);
      message.textContent = next.pinned ? "Đã ghim bài." : "Đã bỏ ghim bài.";
    } catch (error) {
      report(error);
    }
  });

  inspectButton.addEventListener("click", () => {
    try {
      const current = readCard();
      render(current, true);
      message.textContent = "Đã đọc lại các thuộc tính hiện tại.";
    } catch (error) {
      report(error);
    }
  });

  resetButton.addEventListener("click", () => {
    writeCard(initial);
    render(initial, true);
    message.textContent = "Đã khôi phục dữ liệu hợp lệ ở đầu phiên.";
  });
})();
```

### Đối chiếu kết quả và phạm vi của ví dụ

Ngay khi tải đúng hai tệp, thẻ hiển thị `dom-08: 25 phút; chưa ghim.`. Trong snapshot, `raw.minutes` là chuỗi còn `parsed.minutes` là số. `raw.hasNote` là false; giá trị null trong snapshot dùng để biểu diễn không có ghi chú, không phải một chuỗi được gán vào attribute.

Nhập `40`, ghi chú `Ôn lại phép đổi tên`, rồi áp dụng. Elements phải thấy `data-minutes="40"` và `data-note="Ôn lại phép đổi tên"`. Bấm ghim: `data-pinned` đổi thành `"true"`, viền trái chuyển xanh, nhãn nút đổi và `aria-pressed` là `"true"`. Chỉ đổi attribute không tự tạo ba kết quả còn lại; hàm render làm phần đó.

Xóa nội dung input ghi chú và áp dụng. Kiểm tra rằng `data-note` không còn, thay vì tồn tại dưới dạng `data-note=""` hay `data-note="null"`. Khôi phục đầu phiên phải đưa về 25 phút, chưa ghim, không ghi chú. Đây là nút khôi phục do ứng dụng viết, không phải một lời hứa rằng mọi thay đổi DOM tự được undo.

Các lựa chọn thiết kế có mục đích:

1. **Một chỗ chuyển từ chuỗi sang model.** `readCard()` trả về số và boolean chỉ khi dữ liệu hợp lệ. Phép nối chuỗi không lọt vào công thức, chuỗi `"false"` không bị diễn giải bằng truthiness.
2. **Kiểm tra trước khi ghi.** Submit kiểm tra dữ liệu hiện tại, thời lượng mới và ghi chú rồi mới gọi `writeCard()`. Một ghi chú sai không để lại thời lượng đã đổi nhưng phần còn lại chưa đổi.
3. **Thể hiện khóa tùy chọn bằng thao tác xóa.** Model dùng `null` nội bộ cho không có ghi chú; writer dùng `delete`, không đẩy null vào map chuỗi.
4. **Tách dữ liệu ra khỏi cách hiển thị.** `writeCard()` cập nhật attribute, `render()` cập nhật văn bản, trạng thái nút và snapshot. CSS chỉ tô viền, không thay nội dung cần người học đọc.
5. **Có đường phục hồi rõ ràng.** Mỗi thao tác thông thường đọc lại DOM, nên chỉnh sửa trong DevTools có thể bị phát hiện. Nút khôi phục dùng bản model hợp lệ đã chụp ở đầu phiên, không phụ thuộc trạng thái đang sai.

Thử nhánh biên bằng cách nhập `241` vào thời lượng. Ứng dụng phải báo lỗi và không thay `data-minutes` đang hợp lệ. Tiếp theo, chỉ trong bản thử nghiệm, dùng Elements đổi `data-pinned` thành `yes`, rồi bấm “Đọc lại dataset”. Nó phải báo lỗi hợp đồng, không tự coi `yes` là true. Bấm khôi phục để quay lại trạng thái có thể tiếp tục thử.

Cũng thử bỏ `#snapshot` khỏi một bản sao HTML rồi tải lại. Mã báo thiếu phần tử trước khi gắn handler; việc thêm một `data-*` mới không sửa được lỗi cấu trúc ấy. Không dùng timer để che một id bị viết sai.

Giới hạn 80 được tính bằng độ dài chuỗi JavaScript, tức đơn vị UTF-16, không phải số ký tự người dùng nhìn thấy. Giá trị này là quy tắc thử nghiệm đã nêu, không phải khuyến nghị về độ dài ghi chú cho mọi sản phẩm. Không có thao tác nào ghi Local Storage hoặc gửi Fetch; tải lại trang lấy dữ liệu từ HTML ban đầu, không giữ kết quả vừa sửa.

## 6. Biết đâu là dữ liệu, đâu là quyền và đâu là nội dung cần hiển thị

Một phần tử có `data-can-edit="true"` chỉ mang một chuỗi để mã giao diện sử dụng. Nó không cấp quyền sửa ở máy chủ và không phải bằng chứng tin cậy về danh tính người dùng. Bất kỳ ai có quyền thao tác trên trang đang mở cũng có thể đổi các thuộc tính của bản DOM đó. Quyền và dữ liệu nhạy cảm phải được kiểm tra ở nơi có thẩm quyền, không quyết định từ một cờ của giao diện.

Đừng đặt token bí mật hay thông tin riêng tư vào `data-*` với lý do nó không hiển thị bằng chữ trên trang. “Không phải nội dung hiển thị mặc định” khác với “không thể đọc”. Nếu giá trị cần người dùng đọc, hãy thể hiện nó qua văn bản hoặc control phù hợp, không chỉ giữ trong dataset hoặc CSS generated content.

Tương tự, `data-disabled="true"` không tự làm một button bị vô hiệu hóa. Muốn hành vi của button thay đổi, dùng hợp đồng của button, chẳng hạn `.disabled`. Muốn biểu đạt trạng thái bật/tắt của nút ghim, cập nhật `aria-pressed` và nội dung nút như sản phẩm mẫu. Data attribute nên bổ trợ mối liên kết của ứng dụng, không thay các semantics có sẵn.

Khi tích hợp một framework hoặc thư viện có API “data” riêng, kiểm tra nó có cache, parse kiểu hay lưu model ngoài DOM hay không. `element.dataset` là API nền tảng; một hàm mang tên gần giống không được giả định có cùng hành vi. Không trộn hai nguồn state mà không biết bên nào là nguồn chuẩn.

## 7. Chẩn đoán theo đúng tên, đúng giá trị và đúng luồng ghi

Khi dữ liệu không như mong đợi, ghi lại phần tử và một ảnh chụp rõ ràng:

```js
const node = document.querySelector("#lesson-card");
if (!node) throw new Error("Thiếu #lesson-card");

console.log({
  attribute: node.getAttribute("data-lesson-id"),
  datasetValue: node.dataset.lessonId,
  ownKey: Object.hasOwn(node.dataset, "lessonId"),
  hasNote: node.hasAttribute("data-note"),
  note: node.dataset.note
});
```

Sau đó lần theo bốn câu hỏi:

- **Đúng phần tử chưa?** Hai thẻ khác nhau có thể mang cùng khóa dữ liệu. Đọc thẻ đang chọn thay vì luôn dùng một selector toàn trang bắt phần tử đầu tiên.
- **Đúng tên chưa?** So sánh `data-lesson-id` trong Elements với `lessonId` trong JavaScript. Không lấy `lesson-id` làm khóa ghi.
- **Đúng kiểu nghiệp vụ chưa?** In cả chuỗi gốc và giá trị parse. `"false"`, `false` và không có khóa là các đầu vào khác nhau.
- **Ai là bên ghi cuối?** Tìm những nơi gán dataset, gọi `setAttribute()` hoặc render lại phần tử. Một thay đổi bằng tay có thể bị vòng render tiếp theo thay lại, không có nghĩa dataset cache sai.

Khi cần giữ bằng chứng của một thời điểm, tạo object các chuỗi nguyên thủy như ví dụ trên rồi ghi JSON. Đừng chỉ mở rộng một đối tượng DOM trong Console sau nhiều thao tác và suy đó chính là ảnh chụp của thời điểm log. Snapshot trong sản phẩm mẫu cố ý chứa cả dạng raw lẫn parsed để hai tầng không bị trộn lẫn.

## Lỗi thường gặp và cách sửa

Mỗi lỗi cần đối chiếu cả tên thuộc tính, chuỗi gốc và kết quả sau khi sửa. Thử trên phần tử hoặc bản sao có dữ kiện ban đầu đã biết.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Đọc `dataset["lesson-id"]` để lấy `data-lesson-id` hoặc dùng khóa ấy để ghi. | Khóa đọc đúng là `lessonId`; khóa ghi chứa dấu gạch nối trước chữ thường bị từ chối. | Đổi sang `dataset.lessonId`; so sánh lại với `getAttribute("data-lesson-id")`. Với `data-part-2`, dùng đúng `dataset["part-2"]`. |
| Viết `if (card.dataset.pinned)` rồi thấy cả `"false"` cũng là bật. | Chuỗi không rỗng có truthiness là true; chưa có bước parse trạng thái nghiệp vụ. | Chỉ chấp nhận hai chuỗi `"true"` và `"false"`, rồi so sánh chính xác để tạo boolean; từ chối `"yes"`. |
| Gọi `Number(raw)` hoặc `parseInt(raw, 10)` rồi nhận cả đầu vào ngoài hợp đồng. | Chuỗi rỗng có thể thành 0; parse tiền tố có thể bỏ qua hậu tố. Tính toán vẫn chạy dù dữ liệu sai. | Kiểm tra sự hiện diện, định dạng toàn chuỗi và miền 1–240 trước khi tính; kiểm thử riêng `""`, `"025"`, `"25 phút"` và `"241"`. |
| Gán `dataset.note = null` để xóa ghi chú. | Thuộc tính vẫn tồn tại với chuỗi `"null"`, không phải trạng thái vắng. | Dùng `delete card.dataset.note`; xác nhận `hasAttribute("data-note") === false` và `Object.hasOwn(card.dataset, "note") === false`. |
| Ghi thời lượng trước, sau đó mới kiểm tra ghi chú và phát hiện quá dài. | DOM bị đổi một phần dù giao diện báo lỗi; dữ liệu sau lỗi không còn là bản hợp lệ trước đó. | Tạo `next` và xác thực tất cả dữ liệu trước `writeCard()`; đối chiếu snapshot trước/sau một lần submit lỗi. |
| Chỉ đổi `data-pinned` nhưng mong nhãn nút, `aria-pressed` và listener khác tự cập nhật. | Data attribute chỉ là dữ liệu; CSS có thể khớp lại nhưng không thực hiện các bước render hoặc phát `change` hộ ứng dụng. | Tập trung render văn bản và trạng thái nút sau lượt ghi; thử cả ghim và bỏ ghim, không thêm timer để chờ một sự kiện không được phát. |
| Dùng `data-can-edit` làm quyền sửa, hoặc tưởng giá trị đã được lưu bền vững. | DOM của trang có thể bị thay đổi và không phải nơi có thẩm quyền xác nhận quyền; tải lại cũng không giữ các lần ghi của ví dụ. | Giữ dữ liệu công khai tối thiểu trong DOM, kiểm tra quyền ở nơi có thẩm quyền và tách thao tác lưu thật khỏi cập nhật giao diện. |

## Bài thực hành

Dùng fixture hoặc bản sao riêng cho mỗi bài. Ghi dự đoán trước khi kiểm tra bằng Console và Elements; không sửa dữ liệu sản phẩm.

1. **Đổi tên và kiểm tra sự hiện diện.** Tạo một div có `data-course-id="web-01"`, `data-part-2="extra"` và `data-note=""`, không có `data-spare`. Nộp bảng gồm khóa dataset, giá trị đọc và `Object.hasOwn()` cho cả bốn thuộc tính. Giải thích vì sao note và spare không phải một trạng thái.
2. **Chốt hợp đồng thời lượng.** Với `parseMinutes()` ở phần lý thuyết, lập bảng kết quả cho `"1"`, `"240"`, `"241"`, `"25 phút"`, `""`, `"025"` và `" 25 "`. Nộp thêm vị trí đặt `trim()` nếu chỉ input người dùng được phép có khoảng trắng; không nới quy tắc của attribute cấu hình.
3. **Chứng minh không ghi một phần.** Bắt đầu bằng bản sản phẩm mẫu sạch. Lượt A nhập 40 phút và ghi chú `Ôn`, rồi áp dụng. Lượt B nhập 241 phút và ghi chú `Mới`, rồi áp dụng. Lượt C nhập 20 phút, gán cho input ghi chú chuỗi `"x".repeat(81)` bằng Console, rồi áp dụng. Nộp ba cặp giá trị attribute thời lượng/ghi chú và chỉ ra bước nào ngăn writer ở B, C.
4. **Viết writer cho một khóa tùy chọn.** Viết `applyOptionalNote(card, raw)`: chỉ nhận raw là chuỗi, trim trước khi kiểm tra giới hạn 80 đơn vị UTF-16, xóa `data-note` khi kết quả rỗng và giữ nguyên DOM nếu đầu vào không hợp lệ. Không sửa khóa khác và không render giao diện trong hàm này. Thử ba ca độc lập, mỗi ca bắt đầu có `data-note="Cũ"`: raw là `" null "`, ba dấu cách và `"x".repeat(81)`. Nộp mã cùng giá trị và sự hiện diện của attribute sau mỗi ca.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Bảng đúng như dưới đây. Tên có dấu gạch nối trước chữ số giữ dấu gạch nối đó; chuỗi rỗng vẫn là giá trị của một khóa hiện diện.

   | Thuộc tính | Khóa đọc | Giá trị | Own key |
   | --- | --- | --- | --- |
   | `data-course-id` | `dataset.courseId` | `"web-01"` | `true` |
   | `data-part-2` | `dataset["part-2"]` | `"extra"` | `true` |
   | `data-note` | `dataset.note` | `""` | `true` |
   | `data-spare` vắng | `dataset.spare` | `undefined` | `false` |

2. Parser trả số 1 và 240 cho hai đầu vào đầu. Nó từ chối 241 vì vượt miền; `"25 phút"`, chuỗi rỗng, `"025"` và `" 25 "` vì sai định dạng. Ở submit của sản phẩm mẫu, caller dùng `parseMinutes(minutesInput.value.trim())`, nên chuỗi nhập `" 25 "` được chuẩn hóa thành `"25"` ở ranh giới input. `readCard()` không trim `data-minutes`: thuộc tính cấu hình viết sai cần được phát hiện, không tự sửa âm thầm.

3. Sau A, hai attribute lần lượt là `"40"` và `"Ôn"`. Sau B và C, cả hai vẫn là `"40"` và `"Ôn"`. Ở B, `parseMinutes()` ném lỗi trước khi tạo và ghi model tiếp theo. Ở C, thời lượng hợp lệ nhưng độ dài ghi chú làm handler ném lỗi trước `writeCard()`. `maxlength` không thay cho kiểm tra bằng mã vì phép gán property vẫn có thể đưa vào 81 đơn vị. Thông báo lỗi đổi không có nghĩa dữ liệu hợp lệ phải đổi theo.

4. Một cách triển khai giữ ranh giới xác thực trước phép ghi:

   ```js
   function applyOptionalNote(card, raw) {
     if (typeof raw !== "string") {
       throw new TypeError("Ghi chú phải là chuỗi.");
     }
     const note = raw.trim();
     if (note.length > 80) {
       throw new RangeError("Ghi chú tối đa 80 đơn vị UTF-16.");
     }
     if (note === "") {
       delete card.dataset.note;
     } else {
       card.dataset.note = note;
     }
   }
   ```

   Với `" null "`, thuộc tính vẫn hiện diện và có chuỗi `"null"`; cách viết tên chuỗi không biến nó thành null. Với ba dấu cách, thuộc tính bị xóa. Với 81 chữ x, hàm ném lỗi và thuộc tính giữ `"Cũ"`. Hàm chỉ lo dữ liệu của đúng khóa; caller quyết định render hoặc báo lỗi sau đó.

</details>

## Câu hỏi tự kiểm tra

1. Giữ `const map = card.dataset` và `const before = map.minutes`, rồi đổi `data-minutes` từ 25 sang 40 bằng `setAttribute()`. Vì sao hai lần đọc sau có thể khác nhau: `map.minutes` và `before`?
2. Vì sao phép kiểm tra `"note" in card.dataset` không diễn đạt đúng bằng `Object.hasOwn(card.dataset, "note")` khi cần hỏi khóa dữ liệu của chính phần tử? Vì sao không nên gọi trực tiếp `dataset.hasOwnProperty()`?
3. `Boolean("false")` trả về gì, và vì sao chỉ đổi nó thành so sánh `!== "false"` vẫn chưa đủ để xác thực mọi giá trị của cờ ghim?
4. Vì sao `card.minutes = 40` không thay `data-minutes`, và gán một object vào `card.dataset` không phải cách thay toàn bộ cấu hình dữ liệu?
5. Sau khi ghi `card.dataset.pinned = "true"`, có thể kết luận rằng chữ trên nút, `aria-pressed` và các listener của `change` đã được cập nhật không?
6. Nếu `data-can-edit="true"` không hiển thị trực tiếp trên trang và vẫn thấy trong Console sau một lần ghim, có thể kết luận nó bí mật, có thẩm quyền cấp quyền hay được giữ sau khi tải lại không?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. `map.minutes` cho chuỗi `"40"` vì map tiếp tục truy cập thuộc tính hiện tại. `before` giữ chuỗi primitive `"25"` đã đọc trước đó; nó không phải một liên kết tự cập nhật theo DOM. Khi cần bằng chứng một thời điểm, chụp các giá trị primitive.
2. `in` còn xét property trên chuỗi prototype, trong khi `Object.hasOwn()` chỉ kiểm tra own property. Tên `hasOwnProperty` cũng có thể bị một khóa dữ liệu cùng tên che; gọi hàm chuẩn từ `Object` tránh phụ thuộc vào member trên map.
3. Kết quả là true vì đó là chuỗi không rỗng. So sánh `!== "false"` sẽ nhận cả `"yes"` hoặc khóa vắng như bật, dù không hợp đồng nào cho phép. Trước hết chỉ chấp nhận hai chuỗi đã quy định, sau đó mới chuyển sang boolean.
4. `minutes` tự thêm là property JavaScript riêng, không có quy tắc phản chiếu sang data attribute. `dataset` cung cấp map để sửa từng entry, không có setter thay toàn map bằng object cấu hình. Đọc và ghi qua đúng khóa của map hoặc qua API attribute tương ứng.
5. Không. Selector CSS theo attribute có thể khớp trạng thái mới, nhưng chữ và ARIA phải do mã render cập nhật; việc ghi dataset không tự phát `change`. Ứng dụng cần một luồng cập nhật hoặc sự kiện riêng có hợp đồng nếu các thành phần khác phải nhận biết.
6. Không có kết luận nào trong ba kết luận đó đúng. DOM có thể đọc được và bị thay đổi trong trang; quyền phải được xác nhận ở nơi có thẩm quyền. Ví dụ không lưu bền vững, nên tải lại nhận dữ liệu HTML ban đầu, không nhận các lần sửa trong phiên.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu từng tên `data-*` với đúng khóa dataset, có ca chứa gạch nối trước chữ số.
- [ ] Kiểm tra riêng thuộc tính vắng, chuỗi rỗng và chuỗi có nội dung trên các fixture đã biết.
- [ ] Không dùng truthiness để parse cờ; chỉ chấp nhận đúng các chuỗi trạng thái đã định.
- [ ] Thử cả biên 1, 240 và ca sai định dạng hoặc vượt miền cho thời lượng.
- [ ] Xác thực tất cả input liên quan trước khi ghi model tiếp theo; submit lỗi giữ dữ liệu hợp lệ cũ.
- [ ] Dùng `delete` cho ghi chú vắng và xác nhận attribute thực sự không còn.
- [ ] Kiểm thử giới hạn ghi chú bằng phép gán 81 đơn vị UTF-16, không chỉ bằng nhập tay.
- [ ] Kiểm tra chữ, `aria-pressed` và kiểu dáng sau cả ghim lẫn bỏ ghim, không chỉ nhìn raw dataset.
- [ ] Thử dữ liệu sửa sai trong DevTools và nút khôi phục; thử thiếu phần tử trước lúc khởi tạo.
- [ ] Không đưa bí mật, quyền có thẩm quyền hoặc lời hứa lưu bền vững vào hợp đồng của data attribute.

## Ghi nhớ

Chọn tên dữ liệu nhỏ và ổn định; đọc chuỗi có xác thực; ghi bằng khóa đúng; xóa thuộc tính tùy chọn bằng `delete`; render hành vi và nội dung theo hợp đồng riêng. `dataset` giúp nối HTML với JavaScript, nhưng không thay model có kiểu, cơ chế lưu trữ hay kiểm tra quyền.

## Tài liệu tham khảo

- [WHATWG HTML Standard: Custom data attributes và dataset](https://html.spec.whatwg.org/multipage/dom.html#dom-dataset) — tra cứu `DOMStringMap`, chuyển tên và liên kết với thuộc tính `data-*`.
- [WHATWG DOM Standard: Element](https://dom.spec.whatwg.org/#interface-element) — tra cứu các thao tác đọc, ghi, kiểm tra và xóa thuộc tính của phần tử.
- [ECMAScript: Object.hasOwn](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.hasown) — tra phép kiểm tra property thuộc chính đối tượng, không đi qua prototype.
- [ECMAScript: parseInt](https://tc39.es/ecma262/multipage/global-object.html#sec-parseint-string-radix) — tra hành vi phân tích tiền tố và vì sao cần kiểm tra toàn chuỗi riêng.
- [ECMAScript: Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger) — tra phép xác thực số nguyên trong miền an toàn sau khi chuyển kiểu.
- [W3C Selectors Level 4: Attribute selectors](https://www.w3.org/TR/selectors-4/#attribute-selectors) — tra cú pháp selector theo sự hiện diện hoặc giá trị của attribute.
