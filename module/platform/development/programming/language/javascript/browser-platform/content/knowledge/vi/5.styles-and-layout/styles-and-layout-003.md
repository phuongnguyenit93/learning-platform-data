# Điều khiển CSS custom properties từ JavaScript

> **Trọng tâm:** Ghi tham số lên đúng instance rồi đối chiếu riêng khai báo inline, token tính được và property đang tiêu thụ nó. Nguyên tắc cốt lõi là xác thực cả lượt trước khi ghi và giữ phạm vi sở hữu nhỏ; một token có giá trị chưa chứng minh giao diện đã đạt yêu cầu.

## Mục tiêu học tập

- Thiết kế tên và miền giá trị của custom property như một hợp đồng giữa JavaScript và CSS.
- Ghi, đọc và gỡ đúng khai báo inline mà không xóa style ngoài quyền sở hữu.
- Dự đoán sự khác nhau giữa kế thừa từ cha, override trên card và khai báo riêng ở con.
- Chẩn đoán riêng token, fallback, cascade và property tiêu thụ bằng bằng chứng của cùng một lượt.
- Kiểm chứng lượt áp dụng, từ chối dữ liệu và cleanup trên một thành phần có hai instance.

Một bảng bài học có thể cho phép người dùng đổi khoảng cách, màu nhấn và độ bo góc mà không cần JavaScript biết mọi selector đang trình bày bảng ấy. CSS giữ công thức hiển thị; JavaScript cung cấp một vài tham số có tên và có hợp đồng. CSS custom properties nối hai phần này, nhưng chúng vẫn tham gia cascade và kế thừa chứ không biến thành một kho trạng thái JavaScript độc lập.

Trong chương **Kiểu dáng và bố cục** của JavaScript Browser Platform, bài này tập trung vào cách ghi, đọc và gỡ tham số trên đúng phần tử; kiểm tra giá trị trước khi ghi; và xác minh phần tử tiêu thụ tham số. Ví dụ chỉ thay giao diện trong trang thử nghiệm, không gọi API, không lưu dữ liệu và không thay cấu hình trình duyệt.

## 1. Chọn một hợp đồng nhỏ giữa JavaScript và CSS

Custom property có tên bắt đầu bằng hai dấu gạch nối. Tên phân biệt chữ hoa và chữ thường: `--lesson-gap` và `--Lesson-gap` là hai tên khác nhau. Hãy đặt tên theo thành phần và trách nhiệm, không dựa vào vị trí ngẫu nhiên của phần tử.

```css
.lesson-board {
  --lesson-gap: 16px;
  --lesson-accent: #2563eb;
}

.lesson-board__items {
  display: grid;
  gap: var(--lesson-gap);
}

.lesson-board__heading {
  border-inline-start: 4px solid var(--lesson-accent);
}
```

Ở đây có hai loại hợp đồng:

- `--lesson-gap` là tham số mà thành phần sở hữu. Ứng dụng quy định nó phải là số pixel chẵn từ 8 đến 32.
- `gap` là CSS property thực sự sử dụng tham số ấy. Trình duyệt vẫn phải xét giá trị sau thay thế và cách bố cục của `.lesson-board__items`.

Gán `--lesson-gap` không tự làm mọi phần tử có khoảng cách. Nếu không có nơi dùng `var(--lesson-gap)`, thay tham số có thể không tạo khác biệt nhìn thấy. Ngược lại, một tham số được dùng ở nhiều khai báo có thể ảnh hưởng nhiều nơi trong subtree.

[CSS Custom Properties Level 1](https://www.w3.org/TR/css-variables-1/) là nguồn chuẩn cho tên, kế thừa và phép thay thế `var()`. Hợp đồng miền giá trị 8–32 trong bài là quy tắc của ví dụ, không phải giới hạn của CSS.

Đừng dùng custom property như tín hiệu quyền hạn hoặc trạng thái đã lưu. Ví dụ, màu thẻ đổi sang xanh không chứng minh bài đã được lưu lên máy chủ. Với tiến độ hoặc lựa chọn có ý nghĩa nghiệp vụ, ứng dụng vẫn cần model rõ ràng và cập nhật chữ, control hay ngữ nghĩa tiếp cận tương ứng; CSS chỉ là một đầu ra trình bày.

## 2. Ghi và gỡ một khai báo, không thay cả style của phần tử

`element.style` đại diện cho các khai báo inline của chính phần tử. Dùng nhóm phương thức CSSOM để thao tác tên có dấu gạch nối:

```javascript
const board = document.querySelector(".lesson-board");
if (!board) {
  throw new Error("Thiếu bảng bài học");
}

board.style.setProperty("--lesson-gap", "20px");
board.style.setProperty("--lesson-accent", "#0f766e");

console.log(board.style.getPropertyValue("--lesson-gap"));
console.log(board.style.getPropertyPriority("--lesson-gap"));

board.style.removeProperty("--lesson-gap");
```

Các giá trị là chuỗi CSS. `20` không tự mang đơn vị pixel; chương trình có thể cố ý dùng một biến số không đơn vị, nhưng nơi tiêu thụ phải được viết cho hợp đồng ấy. Một ví dụ khác là giữ số rồi ghép đơn vị ở CSS:

```css
.lesson-board {
  --lesson-step: 5;
  padding: calc(var(--lesson-step) * 4px);
}
```

```javascript
board.style.setProperty("--lesson-step", String(6));
```

Hai thiết kế đều dùng được. Chọn một kiểu cho từng token rồi ghi rõ nó, tránh lúc ghi `6`, lúc ghi `6px` cho cùng tên nhưng công thức không đổi. Các phép toán trong `calc()` tuân theo kiểu giá trị CSS; xem [CSS Values and Units](https://drafts.csswg.org/css-values-4/#calc-syntax) khi thiết kế công thức, không nối các đoạn chữ rồi mong CSS tự hiểu đơn vị.

`setProperty()` không trả về phần tử hay xác nhận đã vẽ xong. `removeProperty()` trả về giá trị khai báo bị bỏ, không phải giá trị có hiệu lực mới. Gỡ khai báo inline có thể làm lộ quy tắc stylesheet hoặc giá trị được kế thừa; nó không có nghĩa token biến mất khỏi mọi tầng của cascade.

Nếu thực sự cần cờ ưu tiên, truyền `"important"` ở đối số thứ ba:

```javascript
board.style.setProperty("--lesson-gap", "20px", "important");
```

Đây không phải cách sửa mặc định khi giao diện chưa đổi. Một thuộc tính thực tiêu thụ token có thể đã bị một khai báo khác thắng, và tăng ưu tiên của token không giải quyết mọi xung đột ấy. Tránh viết `"20px !important"` làm chuỗi giá trị; ưu tiên là thành phần riêng của API. [CSSOM: CSSStyleDeclaration](https://drafts.csswg.org/cssom/#the-cssstyledeclaration-interface) mô tả các phép ghi, đọc, ưu tiên và xóa.

Không gán lại `style.cssText` hoặc xóa cả attribute `style` chỉ để bỏ một token. Những cách đó có thể xóa kích thước, biến của widget khác hoặc trạng thái mà đoạn mã này không sở hữu. Trong ví dụ, nơi quản lý chỉ được ghi ba tên cố định và gỡ đúng ba tên ấy.

## 3. Đặt tham số ở phạm vi mà tính năng thực sự sở hữu

Với custom property chưa đăng ký, một khai báo trên tổ tiên có thể cung cấp giá trị cho hậu duệ. Một khai báo riêng trên con có thể thay giá trị con dùng. Hai thẻ cùng cha có thể vì vậy dùng tham số khác nhau:

```css
.lab {
  --lesson-gap: 16px;
}

.local-note {
  --lesson-gap: 8px;
}
```

```javascript
const firstCard = document.querySelector('[data-card="a"]');
if (!firstCard) {
  throw new Error("Thiếu thẻ A");
}
firstCard.style.setProperty("--lesson-gap", "24px");
```

Nếu A nằm dưới `.lab`, các phần bên trong A kế thừa theo cây và các khai báo liên quan; thẻ B cùng cấp không nhận inline style của A. Một con trong A có giá trị riêng vẫn cần được quan sát riêng. Đừng quy mọi trường hợp khác màu thành lỗi của setter.

Chỉ đặt lên `document.documentElement` khi đó thật sự là tham số chung của toàn trang. Với một hộp cài đặt của từng thẻ, ghi lên `:root` làm phạm vi thay đổi rộng hơn ý định. Cũng không nên sửa một rule chung trong stylesheet chỉ để thay một instance; điều đó có thể đổi mọi thành phần đang khớp selector.

Cascade và kế thừa không phải cùng một phép so độ ưu tiên giữa cha và con. Trước hết mỗi phần tử có quá trình xác định giá trị của chính nó; kế thừa cung cấp giá trị theo quy tắc khi áp dụng. Đọc [CSS Cascading and Inheritance](https://drafts.csswg.org/css-cascade-5/) để đối chiếu thứ tự lựa chọn, defaulting và inheritance. Khi debug, hãy ghi phần tử nào có khai báo, phần tử nào đọc giá trị và property nào đang tiêu thụ nó.

Sơ đồ một lượt cập nhật giữ riêng bước ghi và bước kiểm chứng:

```mermaid
flowchart TD
    Input["Đọc thẻ đích và giá trị form"] --> Own{"Thẻ còn thuộc instance?"}
    Own -->|Không| Stop["Báo lỗi; không ghi"]
    Own -->|Có| Validate["Xác thực toàn bộ miền đầu vào"]
    Validate --> Valid{"Cả lượt hợp lệ?"}
    Valid -->|Không| Stop
    Valid -->|Có| Capture["Chụp đúng ba khai báo inline"]
    Capture --> Write["Ghi token lên thẻ đã chọn"]
    Write --> Check{"Readback và hợp đồng token đạt?"}
    Check -->|Không| Restore["Khôi phục đúng ba khai báo đã chụp"]
    Check -->|Có| Consume["Đối chiếu property tiêu thụ và phạm vi"]
    Consume --> Report["Công bố snapshot của cả A và B"]
    Restore --> Stop
```

Đây không phải sự kiện CSS tự lưu model hoặc một hợp đồng xuyên mọi shadow root. Nếu thành phần dùng Shadow DOM, nơi định nghĩa và nơi tiêu thụ token cần được thiết kế cùng API của thành phần, không suy từ một selector ở light DOM.

## 4. Đọc đúng lớp và đừng biến fallback thành bộ xác thực

Có ba câu hỏi nên tách riêng:

| Câu hỏi | Bằng chứng phù hợp |
| --- | --- |
| Mã này đã ghi khai báo inline gì? | `element.style.getPropertyValue(name)` và priority |
| Trình duyệt tính token của đúng phần tử thành gì? | `getComputedStyle(element).getPropertyValue(name)` |
| Nơi tiêu thụ thực tế nhận giá trị gì? | Đọc property tiêu thụ, rule thắng và quan sát đầu ra |

Ví dụ token đến từ stylesheet có thể cho chuỗi inline rỗng nhưng vẫn có hiệu lực:

```javascript
const inlineGap = board.style.getPropertyValue("--lesson-gap");
const computed = getComputedStyle(board);
const effectiveGap = computed.getPropertyValue("--lesson-gap").trim();

console.log({ inlineGap, effectiveGap });
```

Chuỗi trả về không nhất thiết có cùng biểu diễn với đầu vào ở mọi API hoặc mọi loại property. Giá trị màu của một property thực có thể được serialize theo dạng khác. `getComputedStyle()` là phép đọc, không phải bản khai báo có thể sửa; cần chụp chuỗi hoặc số cụ thể nếu muốn giữ bằng chứng tại một thời điểm. [CSSOM: getComputedStyle](https://drafts.csswg.org/cssom/#dom-window-getcomputedstyle) mô tả API này.

Không dùng `parseFloat()` tùy tiện để chuyển mọi token thành pixel. Ví dụ `calc(8px + 1rem)` không phải chuỗi số pixel đơn giản. Với hợp đồng hẹp của bản thử nghiệm, mã chỉ chấp nhận dạng số nguyên theo sau bằng `px`, rồi kiểm tra miền giá trị. Với công thức tổng quát, giữ token theo đúng ngữ pháp CSS hoặc đọc property/đo lường phù hợp; đừng lấy tiền tố số rồi đánh mất đơn vị.

`var(--name, fallback)` xử lý trường hợp biến không cung cấp giá trị sử dụng được theo cơ chế custom properties. Nó không đảm bảo rằng bất kỳ chuỗi đã có nào cũng hợp lệ đối với property tiêu thụ. Thí nghiệm vô hại sau chỉ dùng cây học tập:

```css
.sample {
  --sample-space: red;
  padding: var(--sample-space, 12px);
}
```

`red` có thể tồn tại như token của custom property chưa đăng ký nhưng không trở thành padding hợp lệ. Không nên chờ fallback `12px` tự biến thành bộ kiểm tra kiểu. Bài thử cần xem giá trị padding thực và rule trong DevTools, không chỉ tìm chuỗi `red` trong custom property. Cơ chế lỗi sau thay thế khác việc một khai báo bị loại ngay khi phân tích cú pháp.

Tương tự, một phép `CSS.supports("--lesson-gap", candidate)` không xác nhận candidate là độ dài hợp lệ, càng không xác nhận nó nằm trong giới hạn 8–32 của ứng dụng. Có thể kiểm tra property tiêu thụ, chẳng hạn `CSS.supports("gap", "20px")`, nhưng điều đó vẫn không xác minh dữ liệu nghiệp vụ, giá trị `var()` phụ thuộc hay kết quả bố cục của thành phần. [CSS Conditional Rules](https://drafts.csswg.org/css-conditional-3/) là nguồn chuẩn cho `CSS.supports()`.

## 5. Sản phẩm mẫu: đổi giao diện của đúng thẻ bài học

### Dữ kiện và cách chạy

Tạo hai file sau trong một thư mục thử nghiệm riêng và mở qua máy chủ HTTP tĩnh của môi trường phát triển. Không cần thư viện, mạng ngoài hoặc quyền thiết bị.

- Hai thẻ A và B bắt đầu với màu xanh `#2563eb`, gap `16px` và radius `12px` từ `.lab`.
- Mỗi lần áp dụng chỉ ghi token lên thẻ đang chọn.
- Màu chỉ nhận một trong ba mã cố định; gap là số chẵn 8–32; radius là số chẵn 0–24.
- “Bỏ override” gỡ đúng ba khai báo inline của thẻ đang chọn và đọc lại giá trị từ CSS.
- Một ghi chú tím bên trong mỗi thẻ có khai báo màu riêng, cố ý không theo màu nhấn của thẻ.

Không ghi tên custom property do người học nhập. Đầu vào form chỉ chọn giá trị thuộc một hợp đồng đã biết. Tên file, ID và các token trong ví dụ phải được giữ nhất quán.

### `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn thử custom properties</title>
  <style>
    body {
      margin: 0;
      padding: 24px;
      font-family: system-ui, sans-serif;
      color: #172033;
      background: #f1f5f9;
    }
    .lab {
      --lesson-accent: #2563eb;
      --lesson-gap: 16px;
      --lesson-radius: 12px;
      max-inline-size: 920px;
      margin-inline: auto;
    }
    form, .cards {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      margin-block: 20px;
    }
    label { display: grid; gap: 6px; }
    input, select, button { font: inherit; padding: 8px; }
    .card {
      flex: 1 1 260px;
      display: grid;
      align-content: start;
      gap: var(--lesson-gap, 16px);
      border: 2px solid var(--lesson-accent, #2563eb);
      border-radius: var(--lesson-radius, 12px);
      padding: 20px;
      background: white;
    }
    .card h2, .card p { margin: 0; }
    .card h2 { color: var(--lesson-accent, #2563eb); }
    .local-note {
      --lesson-accent: #7c3aed;
      color: var(--lesson-accent);
    }
    pre {
      padding: 16px;
      background: white;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
    }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main id="lab" class="lab">
    <h1>Đổi tham số của một thẻ</h1>
    <form id="settings" novalidate>
      <label>Thẻ đang chỉnh
        <select id="target">
          <option value="a">Thẻ A</option>
          <option value="b">Thẻ B</option>
        </select>
      </label>
      <label>Màu nhấn
        <select id="accent">
          <option value="#2563eb">Xanh dương</option>
          <option value="#0f766e">Xanh lục</option>
          <option value="#b45309">Nâu cam</option>
        </select>
      </label>
      <label>Gap, số pixel chẵn từ 8 đến 32
        <input id="gap" type="number" min="8" max="32" step="2">
      </label>
      <label>Radius, số pixel chẵn từ 0 đến 24
        <input id="radius" type="number" min="0" max="24" step="2">
      </label>
      <button type="submit">Áp dụng cho thẻ đã chọn</button>
      <button id="clear" type="button">Bỏ override của thẻ này</button>
    </form>
    <p id="status" role="status"></p>
    <section class="cards" aria-label="Hai bản xem trước">
      <article class="card" data-card="a">
        <h2>Thẻ A: Cây DOM</h2>
        <p>Khoảng cách, viền và góc thuộc thẻ này.</p>
        <p class="local-note">Ghi chú giữ màu tím riêng.</p>
      </article>
      <article class="card" data-card="b">
        <h2>Thẻ B: Sự kiện</h2>
        <p>Thay thẻ A không tự ghi lên thẻ B.</p>
        <p class="local-note">Ghi chú giữ màu tím riêng.</p>
      </article>
    </section>
    <h2>Bản chụp giá trị của cả hai thẻ</h2>
    <pre id="report"></pre>
  </main>
</body>
</html>
```

`novalidate` giúp các nhánh kiểm thử của JavaScript có đầu ra thống nhất ngay cả khi dữ liệu được gán bằng mã. Ràng buộc HTML vẫn là gợi ý cho người nhập, không thay cho bước xác thực trong handler.

### `app.js`

```javascript
"use strict";

function mountCustomPropertyLab(root, view) {
  const doc = root.ownerDocument;
  const ids = ["settings", "target", "accent", "gap", "radius",
               "clear", "status", "report"];
  const refs = Object.fromEntries(ids.map((id) => [id, doc.getElementById(id)]));
  const missing = ids.filter((id) => !refs[id] || !root.contains(refs[id]));
  if (missing.length) {
    throw new Error(`Thiếu phần tử của lab: ${missing.join(", ")}`);
  }
  const cards = new Map();
  for (const key of ["a", "b"]) {
    const found = root.querySelectorAll(`.card[data-card="${key}"]`);
    if (found.length !== 1) {
      throw new Error(`Cần đúng một thẻ ${key}`);
    }
    cards.set(key, found[0]);
  }
  const names = ["--lesson-accent", "--lesson-gap", "--lesson-radius"];
  const colors = new Set(["#2563eb", "#0f766e", "#b45309"]);
  for (const card of cards.values()) {
    if (names.some((name) => card.style.getPropertyValue(name) !== "")) {
      throw new Error("Demo yêu cầu ba token inline ban đầu đều vắng");
    }
  }
  let active = true;
  const removers = [];

  function currentCard() {
    const card = cards.get(refs.target.value);
    if (!card || !root.contains(card) || doc.getElementById("lab") !== root) {
      throw new Error("Thẻ hoặc root không còn thuộc instance này");
    }
    return card;
  }

  function integer(raw, min, max, label) {
    const value = String(raw).trim();
    if (!/^(0|[1-9]\d*)$/.test(value)) {
      throw new Error(`${label} phải là số nguyên không âm`);
    }
    const number = Number(value);
    if (!Number.isSafeInteger(number) || number < min || number > max || number % 2) {
      throw new Error(`${label} phải là số chẵn trong ${min}–${max}`);
    }
    return number;
  }

  function validate(accent, gap, radius) {
    if (!colors.has(accent)) {
      throw new Error("Màu nhấn không thuộc danh sách cho phép");
    }
    return {
      accent,
      gap: integer(gap, 8, 32, "Gap"),
      radius: integer(radius, 0, 24, "Radius")
    };
  }

  function readEffective(card) {
    const style = view.getComputedStyle(card);
    const accent = style.getPropertyValue(names[0]).trim();
    const gap = style.getPropertyValue(names[1]).trim();
    const radius = style.getPropertyValue(names[2]).trim();
    if (!/^(0|[1-9]\d*)px$/.test(gap) || !/^(0|[1-9]\d*)px$/.test(radius)) {
      throw new Error("Token CSS của demo phải là số nguyên có đơn vị px");
    }
    return validate(accent, gap.slice(0, -2), radius.slice(0, -2));
  }

  function fill(config) {
    refs.accent.value = config.accent;
    refs.gap.value = String(config.gap);
    refs.radius.value = String(config.radius);
  }

  function captureInline(card) {
    return names.map((name) => ({
      name,
      value: card.style.getPropertyValue(name),
      priority: card.style.getPropertyPriority(name)
    }));
  }

  function restoreInline(card, declarations) {
    for (const entry of declarations) {
      if (entry.value === "") {
        card.style.removeProperty(entry.name);
      } else {
        card.style.setProperty(entry.name, entry.value, entry.priority);
      }
    }
  }

  function report() {
    const rows = [...cards].map(([key, card]) => {
      const style = view.getComputedStyle(card);
      return {
        card: key,
        inline: captureInline(card),
        token: Object.fromEntries(names.map((name) => [
          name, style.getPropertyValue(name).trim()
        ])),
        consumers: {
          gap: style.gap,
          borderTopColor: style.borderTopColor,
          borderRadius: style.borderRadius
        }
      };
    });
    refs.report.textContent = JSON.stringify(rows, null, 2);
  }

  function run(action) {
    if (!active) return;
    try {
      const card = currentCard();
      action(card);
    } catch (error) {
      refs.status.textContent = error.message;
    }
  }

  function apply(event) {
    event.preventDefault();
    run((card) => {
      const config = validate(refs.accent.value, refs.gap.value, refs.radius.value);
      const values = [config.accent, `${config.gap}px`, `${config.radius}px`];
      const before = captureInline(card);
      try {
        names.forEach((name, index) => card.style.setProperty(name, values[index]));
        if (names.some((name, index) => card.style.getPropertyValue(name).trim() !== values[index])) {
          throw new Error("Khai báo inline chưa khớp lượt ghi");
        }
        readEffective(card);
        report();
      } catch (error) {
        restoreInline(card, before);
        throw error;
      }
      refs.status.textContent = `Đã ghi tham số lên thẻ ${refs.target.value.toUpperCase()}.`;
    });
  }

  function clear() {
    run((card) => {
      const before = captureInline(card);
      try {
        names.forEach((name) => card.style.removeProperty(name));
        fill(readEffective(card));
        report();
      } catch (error) {
        restoreInline(card, before);
        throw error;
      }
      refs.status.textContent = "Đã bỏ ba override inline; hãy đối chiếu giá trị từ CSS.";
    });
  }

  function select() {
    run((card) => {
      fill(readEffective(card));
      report();
      refs.status.textContent = `Đang chỉnh thẻ ${refs.target.value.toUpperCase()}.`;
    });
  }

  function on(element, type, handler) {
    element.addEventListener(type, handler);
    removers.push(() => element.removeEventListener(type, handler));
  }

  for (const card of cards.values()) readEffective(card);
  fill(readEffective(currentCard()));
  report();
  on(refs.settings, "submit", apply);
  on(refs.clear, "click", clear);
  on(refs.target, "change", select);

  return {
    dispose() {
      if (!active) return;
      active = false;
      removers.forEach((remove) => remove());
    }
  };
}

const root = document.getElementById("lab");
if (!root) {
  console.error("Thiếu main#lab");
} else {
  try {
    mountCustomPropertyLab(root, window);
  } catch (error) {
    console.error(error.message);
  }
}
```

### Lượt chạy có kết quả cần đối chiếu

1. Mở trang sạch. Báo cáo của A và B có ba khai báo inline rỗng nhưng token từ CSS vẫn có giá trị. Gap là `16px`; trình duyệt có thể serialize màu của viền theo dạng `rgb(...)`.
2. Giữ A, chọn xanh lục, gap 24, radius 20 rồi bấm áp dụng. Ba token inline của A đổi, B không có thêm override. Các khối trong A giãn theo gap; ghi chú vẫn tím vì nó có token riêng.
3. Chuyển sang B. Form đọc token của B, không dùng lại các số đang nằm trong form từ lượt A. Áp dụng nâu cam, gap 8, radius 0; A giữ thiết lập trước.
4. Quay lại A và bấm bỏ override. A trở lại giá trị từ `.lab`; B giữ override. Mã không xóa cả `style`, không sửa B và không xóa rule `.lab`.
5. Trong một bản sao, nhập gap `17`. Lượt ghi phải bị từ chối toàn bộ, radius và màu cũ cùng được giữ. Nhập lại 18 để xác nhận giao diện vẫn dùng được.

Báo cáo token không thay phép kiểm tra nơi tiêu thụ. Trong ví dụ, `gap` được đọc trên card vì chính card là grid. Nếu selector CSS được đổi để gap nằm trên một phần tử khác, báo cáo cũng phải theo đúng đối tượng ấy. Giá trị số hoặc chuỗi có mặt không tự chứng minh khoảng cách dễ dùng hay màu đủ tương phản.

### Vì sao thiết kế như vậy?

- **Giữ phạm vi instance.** Các biến được viết trên card đã đăng ký trong Map; điều khiển form không tự tìm một card khác khi root bị thay. `.lab` chỉ cung cấp mặc định.
- **Đầu vào có miền hẹp.** Màu là ba giá trị cố định; số phải qua kiểm tra đầy đủ trước khi ghép đơn vị. Không nhận `url()`, tên property hay biểu thức CSS tùy ý từ form.
- **Đọc lại sau khi gỡ.** Gỡ inline không trả cho chương trình cấu hình có hiệu lực mới. `readEffective()` đọc lại đúng card; dạng token của thí nghiệm được kiểm tra, không dùng `parseFloat()` để đoán.
- **Không hủy style khác.** Snapshot và restore chỉ xử lý ba token được sở hữu. Mã không serialize rồi gán lại toàn bộ attribute style.
- **Tách ghi khỏi quan sát.** Lượt áp dụng ghi xong nhóm nhỏ rồi mới chụp cả hai card. Đây là hành động rời rạc của người dùng, không phải vòng lặp vừa đọc layout vừa ghi hàng trăm phần tử.

Mã rollback giữ khai báo đã chụp khi bước ghi hoặc đọc hợp đồng bị lỗi; đó không phải giao dịch bao trùm mọi stylesheet, observer hay đoạn mã khác trên trang. Demo giả định chỉ một lần mount và không có writer khác cùng quản ba token trong lúc handler chạy. Nếu đưa vào ứng dụng có mount/unmount, nơi quản lý giữ đối tượng trả về và gọi `dispose()` trước khi bỏ instance. Hàm này gỡ handler, không âm thầm đổi lại giao diện đã áp dụng.

Một nhánh cấu trúc cần thử: đổi `id="report"` trong bản sao rồi tải lại. Khởi tạo phải báo thiếu report và chưa đăng ký handler. Thêm token lên `:root` hoặc đợi `load` không sửa được ID sai.

## 6. Khi cần kiểu dữ liệu thật, xem xét đăng ký property

Ví dụ chính dùng custom properties chưa đăng ký và chủ động kiểm tra miền giá trị ở JavaScript. Có thể đăng ký một tên riêng bằng `@property` hoặc `CSS.registerProperty()` để khai báo kiểu, giá trị ban đầu và cách kế thừa. Đây là bước thay đổi hợp đồng của tên, không phải một phiên bản khác của `setProperty()`.

Ví dụ CSS độc lập, không thêm vào demo chính khi chưa sửa hợp đồng đọc:

```css
@property --lesson-local-radius {
  syntax: "<length>";
  inherits: false;
  initial-value: 0px;
}

.sample {
  border-radius: var(--lesson-local-radius);
}
```

Với khai báo này, đặt `--lesson-local-radius` ở một cha không có nghĩa con tự dùng giá trị cha, vì lựa chọn `inherits: false` là có chủ đích. `initial-value` của tên đã đăng ký cũng làm hành vi khác trường hợp một biến chưa đăng ký đang thiếu.

Dạng JavaScript tương ứng cho một thí nghiệm riêng:

```javascript
if (typeof CSS !== "undefined" && typeof CSS.registerProperty === "function") {
  CSS.registerProperty({
    name: "--lesson-demo-radius",
    syntax: "<length>",
    inherits: false,
    initialValue: "0px"
  });
}
```

Đăng ký bằng JavaScript có hiệu lực theo document, không theo một card. Đừng đặt lời gọi này trong render của mọi instance: gọi lại cùng tên có thể ném `InvalidModificationError`. Không có phép unregister đối xứng để `dispose()` của từng card dùng. Việc kiểm tra API có mặt cũng không cấp quyền chiếm một tên đã do thành phần khác quản lý.

Trong sản phẩm, hãy quyết định chủ sở hữu đăng ký ở tầng tích hợp và có tên đủ riêng. Không bắt mọi exception rồi coi như “đã đăng ký đúng”, vì lỗi có thể do cú pháp hoặc cấu hình chứ không chỉ trùng tên. [CSS Properties and Values API](https://drafts.css-houdini.org/css-properties-values-api-1/) mô tả hai cơ chế này; bản đang liên kết là tài liệu biên tập có thể thay đổi.

Đăng ký `<length>` không thay kiểm tra nghiệp vụ “số chẵn từ 8 đến 32”, không cập nhật nhãn và không tự tạo điều khiển dễ dùng. Nó bổ sung một hợp đồng CSS, không làm phần còn lại của ứng dụng biến mất. Nếu cần animation, phải xét cả kiểu đã đăng ký, property tiêu thụ, khả năng hỗ trợ và lựa chọn giảm chuyển động của người dùng; không suy mọi custom property đều nội suy giống một số.

## 7. Chẩn đoán bằng một chuỗi bằng chứng nhỏ

Khi người học báo “setProperty chạy rồi mà thẻ không đổi”, hãy giữ một fixture sạch và đi từ ý định tới đầu ra:

| Bước | Cần ghi lại | Điều cần phân biệt |
| --- | --- | --- |
| 1. Đích | Document, root instance, card đang chọn | Có đang sửa card cũ đã bị thay không? |
| 2. Lượt ghi | Tên chính xác, chuỗi giá trị, priority | Có nhầm hoa/thường, mất đơn vị hoặc sai miền không? |
| 3. Inline | Giá trị và priority của đúng token | Khai báo đã tồn tại trên đích chưa? |
| 4. Token tính được | Giá trị trên card và trên con cần quan sát | Có khai báo riêng hoặc quy tắc kế thừa khác không? |
| 5. Nơi tiêu thụ | Selector, property thực và rule thắng | Có dùng đúng tên var hay bị rule khác thay property không? |
| 6. Đầu ra | Gap/viền/góc và chữ báo cáo của đúng lượt | Giao diện có đáp ứng yêu cầu sử dụng không? |

Không chèn `!important` ngay sau bước 2. Nó có thể làm che nguyên nhân và thay hợp đồng cascade của trang. Cũng không dùng việc Console không có exception làm bằng chứng rằng property tiêu thụ đã nhận một giá trị hợp lệ.

Khi thử trên nhiều node, giữ dữ liệu cần ghi trong model, gom nhóm cập nhật rồi mới đọc những gì thực sự cần đo. `getComputedStyle()` có thể yêu cầu trình duyệt cập nhật trạng thái style, và một số phép đọc còn liên quan layout. Bài này không đưa ra con số hiệu năng cố định; cần đo trong ứng dụng và trình duyệt mục tiêu thay vì suy từ số lần gọi một API.

## Lỗi thường gặp và cách sửa

Thử mỗi ca trên một bản sao sạch. Ghi tên token, phần tử nhận lệnh và giá trị nơi tiêu thụ trước khi đổi mã; không dùng một lần setter chạy không lỗi làm kết luận cho toàn bộ giao diện.

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Ghi `--Lesson-gap` trong khi CSS đọc `--lesson-gap`. | Hai tên phân biệt hoa/thường; token mới tồn tại nhưng không cấp dữ liệu cho chỗ dùng cũ. | Giữ tên trong một danh sách cố định và đọc lại chính xác tên CSS tiêu thụ; không đổi selector để che tên sai. |
| Gán mọi lựa chọn của card lên `document.documentElement`. | Phạm vi ghi rộng hơn instance; các hậu duệ khác có thể đổi ngoài ý định. | Ghi lên card đã đăng ký và kiểm tra báo cáo B không đổi khi chỉ áp dụng A. |
| Thấy inline rỗng sau `removeProperty()` rồi báo token không còn. | Inline chỉ là một nguồn khai báo; giá trị stylesheet hoặc kế thừa có thể xuất hiện lại. | Đọc lại token và property tiêu thụ trên cùng card sau khi gỡ; đối chiếu với rule nguồn trong DevTools. |
| Chấp nhận `parseFloat("18abc")` hoặc lấy `CSS.supports("--lesson-gap", value)` làm xác thực miền số chẵn. | Một tiền tố số hoặc khả năng nhận cú pháp custom property không bảo đảm dữ liệu 8–32 đúng hợp đồng. | Kiểm tra toàn chuỗi và miền trước khi thêm `px`; thử 17, chuỗi rỗng và 34 rồi xác nhận cả ba token cũ được giữ. |
| Mong `var(--space, 12px)` dùng 12px khi `--space: red`. | Token có thể hiện diện nhưng làm khai báo padding sai sau thay thế; fallback không phải bộ kiểm tra kiểu của consumer. | Sửa nơi cấp giá trị hoặc thiết kế đăng ký phù hợp; kiểm tra padding thực, không chỉ đọc token. |
| Xóa cả `style` để bỏ ba override của demo. | Lệnh còn xóa opacity hoặc khai báo mà thành phần khác sở hữu. | Chỉ `removeProperty()` cho ba tên được cho phép; dùng ca opacity để chứng minh không có thay đổi ngoài phạm vi. |
| Gọi `CSS.registerProperty()` trong mỗi lần render rồi bỏ qua mọi exception. | Đăng ký có phạm vi document, không phải từng card; lỗi trùng tên hoặc cấu hình sai bị che. | Đặt quyền đăng ký ở tầng tích hợp, kiểm tra API và cấu hình theo một giao thức rõ ràng; không coi mọi lần lỗi là thành công. |

## Bài thực hành

Mỗi bài dùng fixture hoặc lần tải mới riêng, không nối các override của lượt trước vào ca sau. Những con số dưới đây là hợp đồng học tập; không sửa style của trang sản phẩm.

1. **Thừa kế và override.** Bắt đầu A/B chưa có inline. Qua DevTools, đổi `--lesson-gap` trên `.lab` thành `20px`; áp dụng gap 24 riêng cho A; đổi `.lab` thành `18px`; cuối cùng gỡ override A. Nộp bảng bốn mốc, gồm inline A/B và gap thực A/B. Giữ CSS consumer nguyên như demo.
2. **Tên có phân biệt hoa/thường.** Trong tài liệu thử nghiệm, tạo một div grid có CSS `--lesson-gap: 16px; gap: var(--lesson-gap)`. Gán inline `--Lesson-gap: 24px`. Nộp hai tên token cùng giá trị inline tương ứng và gap thực; sau đó sửa đúng tên để gap đạt 24px mà không đổi selector.
3. **Token có mặt nhưng sai hợp đồng.** Trên A sạch, dùng Elements đặt `--lesson-gap: red`, chuyển target sang B rồi quay lại A. Ghi thông báo đọc, chuỗi token và lý do không thể suy gap thực từ chuỗi đó. Sau khi khôi phục trang, thử form với gap 17 và radius 20; nộp trạng thái ba token trước/sau và giải thích vì sao không được ghi riêng radius.
4. **Writer có phạm vi nhỏ.** Thêm `opacity: 0.9` inline cho A trong bản sao. Áp dụng xanh lục, gap 24, radius 20 cho A rồi bỏ override. Nộp bản chụp tên, value, priority của ba token, giá trị opacity và bản chụp B trước/sau. Tiêu chí đạt: chỉ các khai báo được sở hữu bị gỡ.
5. **Nhìn token và nhìn nơi tiêu thụ.** Trên A sạch, thêm rule nằm sau rule card: `.card[data-card="a"] { gap: 4px; }`. Áp dụng gap 24 cho A qua form. Nộp ba bằng chứng: token inline, token tính được và property gap thực; giải thích thông báo đã ghi có ý nghĩa gì. Bỏ rule đối chứng rồi ghi kết quả gap mới mà không ghi lại token.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Sau đổi cha: inline A/B đều rỗng, gap thực 20/20px. Sau áp dụng A: inline A là 24px, B rỗng, gap thực 24/20px. Sau đổi cha lần nữa: A vẫn 24px, B thành 18px. Sau gỡ A: inline cả hai rỗng, gap thực 18/18px. Mỗi lần đọc dùng chính card; khai báo trên A ngăn nó tiếp tục lấy gap từ cha cho tên ấy.
2. Trước khi sửa, inline `--Lesson-gap` là 24px nhưng inline `--lesson-gap` rỗng; giá trị 16px của tên đúng đến từ rule và gap thực vẫn 16px. Gọi `element.style.setProperty("--lesson-gap", "24px")` rồi đọc lại để đạt 24px. Hai tên có thể cùng tồn tại; gỡ tên viết nhầm nếu bài thử không còn cần nó.
3. Đọc lại A phải báo token không đúng dạng số nguyên có đơn vị px; token có thể vẫn là red vì đây là custom property chưa đăng ký. Cần đọc property tiêu thụ và cascade để biết trạng thái trình bày, không tự thay bằng 0. Trong ca form sạch, 17 là số lẻ nên validate dừng trước nhóm setter: cả màu, gap và radius inline cũ giữ nguyên. Ghi radius riêng sẽ công bố một cấu hình mà cả lượt đã bị từ chối.
4. Sau áp dụng, ba token inline của A có giá trị đã chọn; sau gỡ, ba value và priority đều rỗng trong fixture mặc định, còn opacity vẫn là 0.9. B không có override mới; giá trị mặc định của A/B lấy lại từ CSS. Việc giữ opacity chứng minh lệnh gỡ không thay cả attribute style. Không dùng thử nghiệm này để suy opacity là một cờ nghiệp vụ.
5. Cả inline và token tính được của A là 24px nhưng gap thực là 4px do rule đối chứng thắng ở property tiêu thụ. Handler chỉ xác nhận lượt ghi cùng hợp đồng token và xuất báo cáo; nó không xác nhận mọi điều kiện giao diện. Khi bỏ rule đối chứng, gap thực trở lại 24px mà không cần setter lần nữa, vì token trên A vẫn còn và khai báo consumer gốc được dùng lại.

</details>

## Câu hỏi tự kiểm tra

Trả lời theo tầng dữ liệu và quyền sở hữu, không chỉ bằng tên phương thức. Những câu này kiểm tra mô hình, tách khỏi các bước thực hành trên A/B.

1. Vì sao một biến JavaScript giữ chuỗi `"20px"` không tự trở thành custom property, và một custom property cũng không tự trở thành trạng thái đã lưu của ứng dụng?
2. Đọc `element.style.getPropertyValue(name)` được chuỗi rỗng có đủ kết luận mọi hậu duệ không dùng được token ấy không? Cần thêm những bằng chứng nào?
3. Một heading con khai báo riêng màu nhấn. Tăng ưu tiên cho token trên cha có tự buộc heading dùng token cha không? Nên xem phần tử nào trước?
4. Vì sao không nên so raw custom-property color với chuỗi màu serialize của `borderTopColor` bằng một quy tắc chung cho mọi loại property?
5. Đăng ký `syntax: "<length>"` có bảo đảm chỉ nhận số pixel chẵn 8–32 và có thể gỡ khi dispose một card không?
6. Sau `dispose()`, người học thấy màu đã áp dụng vẫn còn. Đó có tự chứng minh cleanup thất bại không, và cần kiểm tra điều gì để xác nhận tài nguyên đã kết thúc?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Biến JavaScript chỉ nằm trong luồng dữ liệu của mã; cần một thao tác CSSOM hoặc khai báo CSS để cấp dữ liệu cho style. Custom property lại tham gia cascade của tài liệu, không chứng minh có bước lưu hay xác nhận từ hệ thống dữ liệu. Ứng dụng phải gọi đúng tên từng trạng thái.
2. Không. Nó chỉ nói về khai báo inline đọc được ở tên ấy. Cần kiểm tra rule stylesheet, token tính được ở phần tử tiêu thụ và property dùng `var()`; hậu duệ cũng có thể có khai báo riêng. Ghi rõ phần tử và thời điểm của mỗi phép đọc.
3. Không tự buộc. Con có khai báo riêng được xét ở chính con; kế thừa không phải một cuộc so ưu tiên trực tiếp giữa khai báo cha và con. Trước hết xem token tính được và rule trên heading, rồi kiểm tra cha nếu heading thật sự lấy giá trị từ cha.
4. Unregistered custom property giữ chuỗi token theo cơ chế của nó, còn CSS property thực có quy tắc tính và serialize riêng, ví dụ màu có thể thành rgb. Hãy xác định đang so cùng loại dữ liệu hay chỉ đối chiếu giá trị với cùng ý nghĩa; không gọi mọi khác biệt chuỗi là lỗi ghi.
5. Không. Length là kiểu CSS, còn chẵn và 8–32 là giới hạn ứng dụng phải tự kiểm tra. Đăng ký JavaScript thuộc document và không có unregister theo card; lifecycle của card không cấp quyền xóa đăng ký chung.
6. Không. Demo quy định dispose gỡ handler và làm instance không nhận công việc nữa, không tự hoàn tác giao diện. Kiểm tra submit, clear và change không còn đổi DOM do instance ấy, kể cả callback cũ bị gọi từ harness; giữ hay khôi phục giao diện là một chính sách khác cần được chỉ rõ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi token có tên cố định, phân biệt hoa/thường và có chủ sở hữu ở đúng cấp cây.
- [ ] Hợp đồng màu, số nguyên chẵn, miền và đơn vị được kiểm tra trước bất kỳ setter nào của lượt áp dụng.
- [ ] Thay A không ghi override lên B hoặc lên root chung ngoài ý định.
- [ ] Đọc inline, token tính được và property tiêu thụ được gắn với phần tử cùng mốc quan sát cụ thể.
- [ ] Gỡ override đọc lại giá trị từ CSS thay vì dùng giá trị trả về của removeProperty như cấu hình mới.
- [ ] Thử gap lẻ, chuỗi trống và ngoài miền; toàn bộ cấu hình hợp lệ cũ được giữ khi từ chối.
- [ ] Một khai báo ngoài phạm vi như opacity vẫn nguyên sau áp dụng, rollback và bỏ override.
- [ ] Ca rule consumer thắng và ca con có override riêng cho kết quả được giải thích bằng đúng tầng cascade.
- [ ] Thiếu phần tử bắt buộc dừng trước khi đăng ký handler; dispose không để instance cũ tiếp tục công bố kết quả.
- [ ] Đăng ký kiểu nếu có nằm ở tầng tích hợp với tên được quản lý; không bị gọi lại trong render hay âm thầm bỏ qua lỗi.

## Ghi nhớ

Custom property là tham số trong hệ thống style, không phải lời cam kết rằng giao diện hay trạng thái nghiệp vụ đã đúng. Viết ở phạm vi nhỏ, kiểm tra dữ liệu cả lượt và đọc nơi tiêu thụ giúp tách lỗi tên, kế thừa, kiểu và cascade thành những nguyên nhân có thể đối chiếu.

## Tài liệu tham khảo

- [CSS Custom Properties for Cascading Variables Level 1](https://www.w3.org/TR/css-variables-1/) — tra tên, kế thừa, `var()`, lỗi sau thay thế và hành vi custom property chưa đăng ký.
- [CSSOM: CSSStyleDeclaration](https://drafts.csswg.org/cssom/#the-cssstyledeclaration-interface) — tra `setProperty()`, `getPropertyValue()`, priority và `removeProperty()`; [getComputedStyle()](https://drafts.csswg.org/cssom/#dom-window-getcomputedstyle) dùng để đối chiếu tầng giá trị được tính.
- [CSS Cascading and Inheritance Level 5](https://drafts.csswg.org/css-cascade-5/) — tra cascade, inheritance và defaulting; không dùng độ ưu tiên của tổ tiên để suy trực tiếp kết quả trên con.
- [CSS Values and Units Level 4](https://drafts.csswg.org/css-values-4/#calc-syntax) — tra kiểu và đơn vị trong các công thức CSS như `calc()`.
- [CSS Conditional Rules Level 3: CSS interface](https://drafts.csswg.org/css-conditional-3/) — tra phạm vi của `CSS.supports()`, không nhầm kiểm tra khả năng CSS với xác thực dữ liệu ứng dụng.
- [CSS Properties and Values API Level 1](https://drafts.css-houdini.org/css-properties-values-api-1/) — tra `@property`, `registerProperty()`, kiểu, initial value, inheritance và phạm vi đăng ký; đây là bản biên tập cần đọc theo trạng thái hiện hành.
