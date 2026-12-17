# Thuộc tính HTML và thuộc tính đối tượng DOM

> **Trọng tâm:** Chọn cách đọc và ghi theo hợp đồng của phần tử, không theo việc attribute và property tình cờ có cùng tên. Nguyên tắc cốt lõi là tách chuỗi khai báo, giá trị mặc định và trạng thái hiện hành rồi kiểm chứng đúng lớp sau từng thao tác.

## Mục tiêu học tập

- Phân biệt content attribute, property phản chiếu và property tự thêm trên cùng một phần tử.
- Dự đoán kết quả của `hasAttribute()`, `getAttribute()` và property trong các trạng thái vắng mặt, chuỗi rỗng và Boolean.
- Chọn đúng `.value`, `.defaultValue` hoặc attribute `value` cho thao tác nhập, đặt mặc định và reset text input.
- Giải thích vì sao property URL hoặc giá trị liệt kê có thể khác chuỗi attribute đã lưu.
- Thiết kế một lượt kiểm thử ghi rõ lịch sử thao tác và đối chiếu control với phần hiển thị của ứng dụng.

Một nút bị vô hiệu hóa dù mã vừa ghi `disabled="false"`. Một ô nhập đang hiển thị “Sự kiện”, nhưng `getAttribute("value")` vẫn trả về “DOM”. Hai hiện tượng này không phải trình duyệt đồng bộ chậm. Chúng xuất phát từ việc dùng cùng từ “thuộc tính” cho hai cơ chế khác nhau.

Bài học thuộc chương **Cấu trúc DOM**, tập trung vào cách chọn giao diện đọc, ghi phù hợp khi xây dựng và kiểm thử ứng dụng JavaScript trong trình duyệt. Mục tiêu là giải thích được dữ liệu đang nằm ở đâu, không phải ghi nhớ một quy tắc “luôn dùng property” hoặc “luôn dùng attribute”.

## 1. Hai lớp dữ liệu có liên hệ, nhưng không đồng nhất

Xét phần tử:

```html
<button id="save" class="primary" disabled>Lưu</button>
```

Trong cây DOM, phần tử có danh sách thuộc tính nội dung (*content attributes*), ở đây là `id`, `class`, `disabled`. JavaScript thao tác danh sách đó qua các phương thức như `getAttribute()`, `setAttribute()`, `hasAttribute()` và `removeAttribute()`.

Cùng phần tử ấy được biểu diễn bằng một đối tượng JavaScript có giao diện DOM. Khi viết `button.disabled`, `button.className` hay `button.textContent`, ta đang truy cập **property của đối tượng**. Tài liệu chuẩn thường gọi các thành viên giao diện được khai báo bằng Web IDL là *IDL attributes*. Trong mã JavaScript, chúng được sử dụng như property; getter và setter của nền tảng có thể thực hiện thêm công việc khi đọc hoặc gán.

| Câu hỏi cần trả lời | Giao diện thường dùng | Kiểu kết quả hoặc ý nghĩa |
| --- | --- | --- |
| Phần tử có khai báo thuộc tính `disabled` không? | `hasAttribute("disabled")` | Boolean về sự hiện diện |
| Nội dung chuỗi của thuộc tính `id` hiện là gì? | `getAttribute("id")` | Chuỗi, hoặc `null` nếu không có |
| Nút có cờ `disabled` riêng được đặt không? | `.disabled` | Boolean do giao diện nút cung cấp |
| Nội dung văn bản hiện tại của vùng kết quả là gì? | `.textContent` | Văn bản trong cây con, không phải attribute tên `textContent` |
| Nút thuộc lớp CSS nào? | `.className` hoặc `.classList` | Chuỗi lớp hoặc giao diện thao tác token |

Các attribute trong DOM **không phải bản lưu bất biến của HTML nguồn**. Sau `setAttribute()`, danh sách attribute đã thay đổi. View Source có thể vẫn cho thấy phản hồi ban đầu, còn Elements cho thấy cây hiện tại. Khi so sánh hai màn hình ấy, phải ghi rõ đang kiểm tra nguồn ban đầu hay trạng thái sau tương tác.

[DOM Standard: Element](https://dom.spec.whatwg.org/#interface-element) là nguồn chuẩn cho các phương thức thao tác attribute. Web IDL mô tả giao diện được đưa vào JavaScript, không biến mọi property thành một mẩu cú pháp HTML.

Sơ đồ sau dùng một phần tử đã xác định để chọn giao diện phù hợp. Việc tra hợp đồng là một bước thực sự: setter của property không có một quy tắc đồng bộ chung cho mọi tên.

```mermaid
flowchart TD
    A["Chọn đúng phần tử và thao tác"] --> B{"Cần quan sát dữ liệu nào?"}
    B -->|"Hiện diện hoặc chuỗi khai báo"| C["hasAttribute hoặc getAttribute"]
    B -->|"Giá trị hiện hành của control"| D["Property value hoặc checked"]
    B -->|"Mặc định khi reset"| E["Property defaultValue hoặc defaultChecked"]
    B -->|"Giao diện khác"| F["Tra hợp đồng của đúng member"]
    F --> G{"Có quy tắc reflection?"}
    G -->|"Có"| H["Kiểm tra kiểu và cách phản chiếu"]
    G -->|"Không"| I["Không suy ra attribute cùng tên"]
    C --> J["Ghi ảnh chụp trước và sau thao tác"]
    D --> J
    E --> J
    H --> J
    I --> J
```

## 2. Reflection là hợp đồng của từng property

Một số property được đặc tả là **phản chiếu** (*reflect*) attribute tương ứng. Khi đó, getter và setter của property liên hệ với attribute theo quy tắc đã định nghĩa. Quan hệ ấy có thể đổi tên, đổi kiểu hoặc chuẩn hóa giá trị; đừng hiểu “phản chiếu” là lúc nào hai phép đọc cũng trả về chuỗi giống hệt.

Ví dụ với `id`:

```js
const element = document.createElement("div");
element.id = "lesson-card";
console.log(element.getAttribute("id")); // "lesson-card"

element.setAttribute("id", "course-card");
console.log(element.id); // "course-card"
```

Người gọi chọn cách viết phù hợp với mục đích. Khi đã biết đang thao tác một HTML element và tên property chuẩn, `.id` dễ đọc. Khi công cụ cần duyệt một bộ tên attribute dạng chuỗi, phương thức attribute phù hợp hơn.

Không có phép đổi tên tổng quát từ HTML sang JavaScript:

| Attribute HTML | Giao diện JavaScript thường dùng | Điều cần chú ý |
| --- | --- | --- |
| `id` | `.id` | Property phản chiếu chuỗi |
| `class` | `.className`, `.classList` | Không viết `.class` để điều khiển danh sách lớp của HTML element |
| `for` trên `label` | `.htmlFor` | Chỉ đúng với giao diện phần tử phù hợp |
| `data-course-id` | `.dataset.courseId` | Tên được ánh xạ; giá trị vẫn là chuỗi |
| `disabled` trên `button` | `.disabled` | Boolean dựa trên sự hiện diện của attribute tương ứng |
| `value` trên text input | `.defaultValue` và `.value` | Một bên liên quan giá trị mặc định; một bên là giá trị hiện hành |

Bảng này dành cho **HTML element trong HTML document**. Không mang nguyên giả định `className` dạng chuỗi hoặc quy tắc chữ hoa/chữ thường sang mọi giao diện SVG/XML.

Ngược lại, `.children`, `.parentElement` và `.textContent` không được hiểu là các attribute cùng tên. `getAttribute("textContent")` không phải cách đọc chữ đang hiển thị.

Đặc tả [HTML: Reflecting content attributes in IDL attributes](https://html.spec.whatwg.org/multipage/common-dom-interfaces.html#reflecting-content-attributes-in-idl-attributes) quy định các dạng phản chiếu. Cần tra đúng member và đúng loại phần tử trước khi suy từ một ví dụ sang mọi property.

### Property tự thêm không tự trở thành attribute

```js
const element = document.createElement("div");
element.lessonState = { attempts: 2 };
console.log(element.getAttribute("lessonState")); // null
```

Phép gán trên tạo dữ liệu JavaScript gắn với đối tượng; nó không khai báo một cơ chế phản chiếu mới. Vì vậy, đừng dùng `outerHTML` làm cách sao lưu các object, listener hoặc toàn bộ trạng thái ứng dụng. Khi thiết kế dữ liệu nghiệp vụ, ưu tiên một object trạng thái có chủ sở hữu rõ ràng. `data-*` thích hợp cho dữ liệu chuỗi nhỏ gắn với markup, không thay cho một kho trạng thái có schema.

## 3. Chuỗi, sự vắng mặt và Boolean là ba việc khác nhau

### `null` khác chuỗi rỗng

Với một `div` mới:

```js
const box = document.createElement("div");
console.log(box.getAttribute("title")); // null
console.log(box.hasAttribute("title")); // false
console.log(box.title); // ""

box.setAttribute("title", "");
console.log(box.getAttribute("title")); // ""
console.log(box.hasAttribute("title")); // true

box.removeAttribute("title");
console.log(box.hasAttribute("title")); // false
```

Nếu ứng dụng cần phân biệt “chưa cấu hình” với “cố ý đặt chuỗi rỗng”, phải kiểm tra sự vắng mặt. Biểu thức `if (box.getAttribute("title"))` gộp hai trường hợp vào cùng nhánh falsy.

`setAttribute()` nhận nội dung dạng chuỗi sau bước chuyển đổi của giao diện. `setAttribute("data-count", 3)` cho attribute chứa `"3"`, không phải số. Tương tự, đừng dùng `setAttribute(name, null)` với ý định xóa attribute. Dùng `removeAttribute(name)` để thể hiện đúng yêu cầu.

### Attribute Boolean xét sự hiện diện

Với các attribute Boolean như `disabled`, phần tử có attribute nghĩa là bật cờ tương ứng; không phân tích từ `"false"` theo quy tắc Boolean của ứng dụng.

```js
const button = document.createElement("button");
button.setAttribute("disabled", "false");
console.log(button.hasAttribute("disabled")); // true
console.log(button.disabled); // true

button.disabled = false;
console.log(button.hasAttribute("disabled")); // false
```

`disabled="false"` không phải cách biểu diễn false đúng trong HTML. Hai lựa chọn rõ ý hơn là `button.disabled = false` hoặc `button.removeAttribute("disabled")`. Để điều khiển sự hiện diện bằng điều kiện Boolean, có thể dùng `button.toggleAttribute("disabled", shouldDisable)`.

Phải phân biệt cờ riêng với trạng thái hiệu lực. Ví dụ, một nút nằm trong một `fieldset` bị vô hiệu hóa có thể không hoạt động dù `.disabled` riêng của nút là `false`. Khi chẩn đoán biểu mẫu, xem cả tổ tiên và quy tắc của phần tử; không kết luận chỉ từ một property.

Định nghĩa và cú pháp chuẩn nằm ở [HTML: Boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes).

### Không phải attribute có chữ “false” nào cũng là Boolean

`aria-expanded="false"` truyền tải trạng thái thu gọn. Nó không có ý nghĩa “cứ xuất hiện là true” như `disabled`. `data-enabled="false"` chỉ là dữ liệu chuỗi do ứng dụng quy ước. `contenteditable` là attribute dạng liệt kê, không áp dụng máy móc quy tắc Boolean.

Ví dụ khi ứng dụng đã có một Boolean `expanded`:

```js
function setExpanded(button, panel, expanded) {
  button.setAttribute("aria-expanded", String(expanded));
  panel.hidden = !expanded;
}
```

Đây là hai thao tác cho hai hợp đồng: trạng thái tiếp cận và việc hiển thị panel. Ghi `aria-expanded` không tự thực hiện hành vi mở panel. Theo [WAI-ARIA: aria-expanded](https://w3c.github.io/aria/#aria-expanded), giá trị này mô tả trạng thái mở rộng của phần tử được điều khiển; ứng dụng vẫn phải thực hiện hành vi tương ứng.

## 4. Property có thể cho giá trị đã diễn giải

### URL của liên kết

Cho một tài liệu được phục vụ ở `https://learn.example/course/index.html`, không có `base` thay đổi mốc:

```html
<a id="lesson-link" href="lessons/dom.html">Học DOM</a>
```

`link.getAttribute("href")` cho chuỗi `"lessons/dom.html"`. Với URL hợp lệ trong tình huống này, `link.href` cho URL đầy đủ `https://learn.example/course/lessons/dom.html`.

Chuỗi khai báo và đích đã phân giải trả lời hai câu hỏi khác nhau. Khi kiểm thử liên kết triển khai dưới một thư mục con, nên ghi cả hai cùng `document.baseURI`:

```js
function inspectLink(link) {
  return {
    declared: link.getAttribute("href"),
    resolved: link.href,
    documentBase: link.ownerDocument.baseURI
  };
}
```

Đừng yêu cầu hai chuỗi phải bằng nhau rồi coi khác biệt là lỗi. Từ URL đầy đủ cũng chưa suy ra tài nguyên tồn tại hoặc người dùng có quyền đọc nó. Giao diện URL của `a` và `area` được quy định ở [HTML: API for a and area elements](https://html.spec.whatwg.org/multipage/links.html#api-for-a-and-area-elements).

### Giá trị liệt kê có thể được chuẩn hóa

```js
const input = document.createElement("input");
input.setAttribute("type", "not-a-real-input-type");
console.log(input.getAttribute("type")); // "not-a-real-input-type"
console.log(input.type); // "text"
```

Attribute vẫn chứa chuỗi đã ghi, nhưng property phản ánh cách giao diện diễn giải loại input. Kiểm thử nên phân biệt “nội dung đã lưu” với “trạng thái được chọn theo đặc tả”. Không tự dựng một quy tắc chuẩn hóa chung cho mọi property dựa trên ví dụ `type`.

## 5. Form control có trạng thái hiện hành

Ô text input có `value` trong markup, nhưng người học có thể sửa nội dung sau khi trang mở. Trình duyệt cần giữ giá trị hiện hành mà không liên tục ghi ngược mọi thao tác gõ vào attribute.

Một thí nghiệm tách biệt, không dùng lại input của ứng dụng đang chạy:

```js
const form = document.createElement("form");
const input = document.createElement("input");
input.type = "text";
input.setAttribute("value", "DOM");
form.append(input);

console.log(input.value); // "DOM"
console.log(input.defaultValue); // "DOM"

input.value = "Sự kiện";
input.setAttribute("value", "Biểu mẫu");
console.log(input.value); // "Sự kiện"
console.log(input.defaultValue); // "Biểu mẫu"
console.log(input.getAttribute("value")); // "Biểu mẫu"

form.reset();
console.log(input.value); // "Biểu mẫu"
```

Bước gán `.value` làm giá trị hiện hành độc lập với việc đổi giá trị mặc định trong thí nghiệm. Sau reset, trình duyệt đưa text input về giá trị mặc định theo mô hình của control. Checkbox có cặp `.checked` và `.defaultChecked` với sự phân biệt tương tự về hiện hành và mặc định, nhưng không nên suy mọi chi tiết từ text input sang loại control khác.

Đây là lý do khi xử lý tên bài người dùng vừa nhập, ta đọc `.value`, không đọc `getAttribute("value")`. Gán `.value` bằng mã cũng không tự phát sự kiện `input` như một thao tác gõ; nếu ứng dụng cần vẽ lại sau phép gán, hãy gọi hàm cập nhật mà ứng dụng sở hữu. Không tự phát sự kiện để che một thiết kế cập nhật trạng thái chưa rõ.

[HTML: The input element](https://html.spec.whatwg.org/multipage/input.html#the-input-element) quy định giá trị, các cờ dirty và quá trình reset. Bài này chỉ cần nhận diện rằng **không phải mọi property đều là cửa sổ đọc trực tiếp một attribute**.

## 6. Sản phẩm mẫu: bảng quan sát attribute và property

Ta xây một trang thử nghiệm chỉnh tên bài. Nó không gửi dữ liệu, không lưu vào bộ nhớ và không điều hướng sang trang khác. Đầu ra gồm tên đã áp dụng và một bản chụp JSON để đối chiếu các cách đọc.

Tạo hai tệp dưới đây trong một thư mục học tập riêng, phục vụ bằng máy chủ HTTP tĩnh của môi trường phát triển. Bản mẫu dùng tiếng Việt và JavaScript thuần; không cần thư viện.

`index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát attribute và property</title>
  <script src="app.js" defer></script>
</head>
<body>
  <h1>Bảng tên bài học</h1>
  <form id="lesson-editor">
    <p>
      <label for="lesson-name">Tên đang sửa</label>
      <input id="lesson-name" type="text" value="DOM" maxlength="80">
    </p>
    <p>
      <label>
        <input id="lock-update" type="checkbox">
        Khóa nút áp dụng
      </label>
    </p>
    <button id="apply" type="button">Áp dụng tên hiện hành</button>
    <button id="change-default" type="button">Đặt mặc định thành Sự kiện</button>
    <button type="reset">Reset biểu mẫu</button>
    <button id="inspect" type="button">Chụp trạng thái</button>
  </form>

  <section id="lesson-card" data-state="initial">
    <h2>Tên đã áp dụng</h2>
    <p id="applied-name">DOM</p>
  </section>
  <p id="message" role="status"></p>
  <h2>Ảnh chụp dữ liệu</h2>
  <pre id="snapshot"></pre>
</body>
</html>
```

`app.js`:

```js
"use strict";

(() => {
  const selectors = [
    "#lesson-editor", "#lesson-name", "#lock-update", "#apply",
    "#change-default", "#inspect", "#lesson-card", "#applied-name",
    "#message", "#snapshot"
  ];
  const elements = selectors.map((selector) => document.querySelector(selector));
  if (elements.some((element) => element === null)) {
    console.error("Không khởi tạo: thiếu phần tử của bảng tên bài học.");
    return;
  }

  const [form, field, lock, applyButton, defaultButton, inspectButton,
    card, appliedName, message, snapshot] = elements;

  function inspect(reason) {
    snapshot.textContent = JSON.stringify({
      reason,
      input: {
        currentValue: field.value,
        defaultValue: field.defaultValue,
        valueAttribute: field.getAttribute("value")
      },
      checkbox: {
        currentChecked: lock.checked,
        defaultChecked: lock.defaultChecked,
        hasCheckedAttribute: lock.hasAttribute("checked")
      },
      applyButton: {
        disabledProperty: applyButton.disabled,
        hasDisabledAttribute: applyButton.hasAttribute("disabled"),
        disabledAttribute: applyButton.getAttribute("disabled")
      },
      card: {
        stateFromDataset: card.dataset.state,
        stateFromAttribute: card.getAttribute("data-state"),
        titleProperty: card.title,
        titleAttribute: card.getAttribute("title"),
        appliedText: appliedName.textContent
      }
    }, null, 2);
  }

  function syncLock() {
    applyButton.disabled = lock.checked;
  }

  function renderName(name, state) {
    appliedName.textContent = name;
    card.title = `Tên đã áp dụng: ${name}`;
    card.dataset.state = state;
  }

  applyButton.addEventListener("click", () => {
    if (lock.checked) {
      message.textContent = "Đang khóa áp dụng. Bỏ chọn khóa trước khi sửa tên.";
      inspect("Từ chối áp dụng khi khóa");
      return;
    }
    const name = field.value.trim();
    if (name.length === 0 || name.length > 80) {
      message.textContent = "Tên phải có 1–80 đơn vị UTF-16 sau khi bỏ khoảng trắng ngoài.";
      inspect("Dữ liệu không hợp lệ");
      return;
    }
    renderName(name, "applied");
    message.textContent = "Đã áp dụng giá trị hiện hành; không đổi mặc định của ô nhập.";
    inspect("Sau áp dụng");
  });

  defaultButton.addEventListener("click", () => {
    field.defaultValue = "Sự kiện";
    message.textContent = "Mặc định hiện là Sự kiện. Quan sát cả giá trị hiện hành và attribute.";
    inspect("Sau đổi mặc định");
  });

  lock.addEventListener("change", () => {
    syncLock();
    message.textContent = lock.checked ? "Đã khóa áp dụng." : "Đã mở khóa áp dụng.";
    inspect("Sau đổi checkbox");
  });

  inspectButton.addEventListener("click", () => inspect("Người học yêu cầu"));

  form.addEventListener("submit", (event) => event.preventDefault());
  form.addEventListener("reset", (event) => {
    setTimeout(() => {
      // Tác vụ sau lượt reset; không đồng bộ nếu reset đã bị hủy.
      if (event.defaultPrevented) return;
      syncLock();
      const name = field.value.trim() || "Chưa có tên";
      renderName(name, "reset");
      message.textContent = "Đã reset control và đồng bộ lại phần hiển thị của ứng dụng.";
      inspect("Sau reset");
    }, 0);
  });

  syncLock();
  renderName(field.value, "initial");
  inspect("Sau khởi tạo");
})();
```

### Đọc kết quả theo một lượt thử xác định

1. Tải lại trang gốc. JSON cho `currentValue`, `defaultValue`, `valueAttribute` đều là `"DOM"`. Card có `data-state="initial"`; phép gán `.title` của mã khởi tạo đã tạo attribute `title` tương ứng.
2. Gõ “Fetch cơ bản” rồi bấm áp dụng. Tên trong card và `currentValue` đổi, nhưng `defaultValue` và `valueAttribute` còn là `"DOM"`. Đây là kết quả cần kiểm chứng, không phải lỗi bỏ sót một lệnh đồng bộ.
3. Bấm đặt mặc định. Hai phép đọc mặc định đổi thành `"Sự kiện"`; nội dung đã sửa của text input vẫn giữ. Tên đã áp dụng cũng chưa đổi vì nút đặt mặc định không gọi `renderName()`.
4. Chọn khóa. `currentChecked` thành `true`, còn `defaultChecked` và `hasCheckedAttribute` vẫn `false`. Nút áp dụng có `.disabled === true` và attribute `disabled` hiện diện. JSON không yêu cầu chuỗi attribute phải là `"true"`.
5. Bấm reset. Trong trang mẫu không có handler hủy reset. Sau hành vi reset, input về “Sự kiện”, checkbox về không chọn; mã ứng dụng mở khóa và dựng lại card. Tổng hợp JSON phải phù hợp với cả control lẫn card.

Nếu bấm đặt mặc định **trước khi gõ hoặc gán `.value`**, text input chưa có thay đổi hiện hành riêng có thể cập nhật cùng giá trị mặc định. Vì vậy, hãy giữ đúng thứ tự khi tái hiện thí nghiệm thay vì so hai lượt thử có lịch sử khác nhau.

### Vì sao chọn thiết kế này?

- **Tách ba loại dữ liệu.** Giá trị đang sửa ở control; giá trị đã áp dụng ở card; giá trị mặc định do giao diện control giữ. Một nút không âm thầm làm cả ba nhiệm vụ.
- **Đọc property cho trạng thái người dùng.** Handler lấy `.value` và `.checked`; phần chụp thêm attribute chỉ dùng để quan sát. Nếu handler đọc `getAttribute("value")`, bấm áp dụng sau khi gõ sẽ cho tên cũ.
- **Ghi Boolean bằng Boolean.** `syncLock()` gán `.disabled`, không tạo chuỗi `"false"`. Khi checkbox thay đổi, hàm cũng được gọi rõ ràng; không trông chờ việc chụp JSON sẽ sửa giao diện.
- **Dùng chuỗi có mục đích.** `data-state` là nhãn kiểm thử nhỏ; tên do người học nhập được ghi bằng `textContent`. Không diễn giải tên bài như markup.
- **Reset control chưa đủ cho ứng dụng.** Trình duyệt không biết tên đã áp dụng của card phải theo input. Sự kiện `reset` được gửi trước khi control được reset, nên handler không đọc ngay trạng thái cuối. Mã lên lịch một tác vụ qua `setTimeout()` rồi kiểm tra `event.defaultPrevented` để không dựng lại card theo một lượt reset đã bị hủy. Tham số `0` không hứa thời gian chạy chính xác; mục đích ở đây là đọc sau lượt reset, không đo một khoảng chờ cho mạng hay DOM.

### Thử trường hợp biên có đầu ra rõ ràng

Trong một bản sao, nhập toàn khoảng trắng rồi bấm áp dụng. Card phải giữ tên cũ, thông báo yêu cầu dữ liệu hợp lệ xuất hiện. `maxlength` chỉ hỗ trợ thao tác nhập; kiểm tra JavaScript vẫn cần thiết vì giá trị có thể được gán bằng mã.

Tiếp theo, đổi `id="snapshot"` thành `id="wrong-snapshot"` trong bản sao HTML rồi tải lại. Mã phải báo thiếu phần tử và dừng trước khi đăng ký các handler. Khôi phục id trước khi thử tiếp. Đây là lỗi hợp đồng DOM, không nên chữa bằng cách đặt thêm một attribute bất kỳ.

Giới hạn 80 trong ví dụ được tính bằng `.length`, tức đơn vị UTF-16, không phải số ký tự mà người dùng cảm nhận. Tên có emoji có thể chiếm nhiều đơn vị. Đây là quy tắc cố định của bản thử nghiệm, không phải đề xuất giới hạn tên cho mọi sản phẩm.

## 7. Chẩn đoán bằng ảnh chụp đúng lớp

Khi kết quả khác dự đoán, ghi lại các giá trị nguyên thủy ngay lúc xảy ra. Chỉ mở rộng một object DOM đã log từ trước có thể khiến ta nhìn trạng thái mới hơn thời điểm gọi `console.log()`.

Một ảnh chụp nhỏ có ích hơn câu “DOM không cập nhật”:

```js
function captureField(field) {
  return {
    tag: field.localName,
    type: field.type,
    attributePresent: field.hasAttribute("value"),
    attributeValue: field.getAttribute("value"),
    defaultValue: field.defaultValue,
    currentValue: field.value
  };
}
```

Thực hiện theo chuỗi kiểm tra:

1. Xác định đúng phần tử, document và loại control. Một `div` không có hợp đồng `.value` giống `input` chỉ vì vừa được gán property cùng tên.
2. Phân biệt getter của property với phép đọc attribute. Viết tên API thật trong báo cáo kiểm thử.
3. Ghi trước và sau từng thao tác: gõ, gán property, ghi attribute, reset. Lịch sử thao tác có thể ảnh hưởng state của control.
4. Nếu là Boolean, kiểm tra hiện diện và kiểu dữ liệu, không chỉ nhìn chữ `false` trong Elements.
5. Nếu là URL hoặc giá trị liệt kê, so cả chuỗi khai báo với giá trị diễn giải; tra đặc tả của member tương ứng.
6. Nếu dữ liệu đổi mà giao diện chưa đổi, tìm chủ sở hữu bước render. Gán một property không phải lúc nào cũng tự tạo sự kiện mà ứng dụng đang nghe.

Không tìm cách sửa bằng việc ghi cả attribute lẫn property ở mọi nơi. Cách đó có thể tình cờ che lỗi trong một lượt thử rồi phá giá trị mặc định hoặc quá trình reset ở lượt sau.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Ghi `disabled="false"` rồi chờ nút được mở. | Boolean HTML xét sự hiện diện; nút vẫn có cờ khóa riêng. | Gán `.disabled = false` hoặc bỏ attribute. Kiểm tra cả property `false` và `hasAttribute("disabled") === false`. |
| Đọc `getAttribute("value")` để lấy tên người dùng vừa gõ. | Chuỗi khai báo có thể còn là mặc định; tên được áp dụng bị cũ. | Đọc `.value` ở lúc xử lý thao tác; chụp thêm `.defaultValue` để giải thích khác biệt, không ghi đè người dùng chỉ để hai bên giống nhau. |
| Dùng `if (getAttribute("title"))` để kiểm tra đã cấu hình title. | Attribute vắng và attribute rỗng cùng đi vào nhánh falsy, dù ý nghĩa cấu hình khác nhau. | Dùng `hasAttribute()` nếu câu hỏi là hiện diện; dùng `getAttribute() === null` nếu cần nhận diện sự vắng mặt. |
| Gọi `setAttribute("title", null)` để xóa title. | Đối số được chuyển thành chuỗi `"null"`; tooltip có thể hiện chữ không mong muốn. | Dùng `removeAttribute("title")`, rồi kiểm tra `getAttribute()` trả `null`, không phải chuỗi `"null"`. |
| Sao lưu `outerHTML` rồi chờ object tự thêm và listener được khôi phục. | Serialization markup không lưu toàn bộ trạng thái JavaScript; dữ liệu nghiệp vụ hoặc hành vi bị mất. | Lưu dữ liệu trong state object có schema, dựng lại phần hiển thị và đăng ký listener qua hàm khởi tạo. Kiểm thử vòng lưu–đọc bằng dữ liệu, không chỉ ảnh HTML. |
| Kết luận URL bị sửa vì `.href` khác `getAttribute("href")`. | Property có thể trả URL đã phân giải; sửa thử path làm sai triển khai dưới thư mục con. | Ghi cả hai giá trị cùng `ownerDocument.baseURI`; tính URL đích và đối chiếu Network riêng với việc phân giải. |
| Đọc input và dựng lại card ngay trong listener `reset`. | Listener chạy trước việc reset control; card có thể nhận giá trị cũ, hoặc đổi dù reset bị hủy. | Đọc ở tác vụ sau lượt reset và bỏ qua khi `event.defaultPrevented`. Thử cả reset được thực hiện và reset bị hủy; card chỉ đổi theo quy tắc đã chọn. |

Không tìm cách chữa mọi lỗi bằng việc ghi cả attribute lẫn property. Hãy ghi tên giao diện và kết quả trước/sau để chứng minh đang sửa đúng lớp.

## Bài thực hành

Mỗi bài dùng phần tử hoặc bản sao trang thử nghiệm riêng, không thay đổi dữ liệu thật. Ghi dự đoán trước khi chạy, rồi nộp bảng hoặc hàm với kết quả đối chiếu.

1. **Phân biệt ba trạng thái title.** Tạo `div` mới. Chụp lần A khi chưa đặt title; lần B sau `setAttribute("title", "")`; lần C sau `.title = "DOM"`. Lập bảng ba cột `hasAttribute("title")`, `getAttribute("title")`, `.title`. Sau đó bỏ title và xác nhận trở về A. Đầu ra phải phân biệt rõ `null` với `""`.
2. **Khóa bằng điều kiện có kiểu rõ ràng.** Cho một `button` mới và ba giá trị Boolean lần lượt `true`, `false`, `true`. Viết `setOwnLock(button, shouldLock)` chỉ đổi cờ khóa riêng. Nộp ba cặp kết quả `.disabled`/`hasAttribute("disabled")`. Trong một bản sao thứ hai, dùng `setAttribute("disabled", false)` để giải thích vì sao lần false không đạt cùng kết quả.
3. **Theo dõi lịch sử của text input.** Tạo form mới chứa text input có attribute `value="DOM"`. Với A, gán `.value = "Sự kiện"` rồi `.defaultValue = "Biểu mẫu"`. Với B, dùng form và input mới, gán `.defaultValue = "Biểu mẫu"` rồi `.value = "Sự kiện"`. Chụp ba phép đọc trước reset và sau `form.reset()` ở mỗi lượt; ghi thêm ảnh trung gian ngay sau thao tác đầu tiên. Đầu ra là bảng có thứ tự thao tác, không chỉ ảnh cuối.
4. **Chọn nguồn chuẩn cho bộ đếm.** Một `div` mới có `lessonState = { attempts: 2 }` và `data-attempts="2"`. Tăng riêng `lessonState.attempts` lên 3, rồi đổi riêng `data-attempts` thành `"9"`; nộp hai cặp giá trị chứng minh chúng không tự liên kết. Sau đó thiết kế `recordAttempt(state, card)` với state ban đầu `{ attempts: 2 }`: mỗi lần gọi tăng state đúng một lần và đồng bộ nhãn `data-attempts` cùng văn bản trên card. Gọi hai lần phải cho số 4 ở state và chuỗi `"4"` ở hai nơi hiển thị. Nêu cách xử lý nếu state ban đầu không phải số nguyên không âm.

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

1. A cho `false`, `null`, `""`; B cho `true`, `""`, `""`; C cho `true`, `"DOM"`, `"DOM"`. Sau `removeAttribute("title")` trở lại A. `.title` đơn lẻ không phân biệt A với B vì getter phản chiếu chuỗi cho giá trị rỗng khi attribute vắng.
2. Có thể viết `function setOwnLock(button, shouldLock) { button.disabled = shouldLock; }` với hợp đồng đầu vào đã là Boolean. Kết quả là `(true, true)`, `(false, false)`, `(true, true)`. Trong bản dùng `setAttribute`, `false` được chuyển thành chuỗi `"false"` và attribute vẫn hiện diện, nên không mở cờ khóa. Đây là cờ riêng của nút; việc nằm trong fieldset khóa là một điều kiện hiệu lực khác.
3. Với A, ngay sau gán `.value`, bộ ba hiện hành/mặc định/attribute là `Sự kiện`/`DOM`/`DOM`; trước reset là `Sự kiện`/`Biểu mẫu`/`Biểu mẫu`. Với B, sau thao tác đầu là `Biểu mẫu`/`Biểu mẫu`/`Biểu mẫu` vì input mới chưa có giá trị hiện hành riêng; trước reset cũng thành `Sự kiện`/`Biểu mẫu`/`Biểu mẫu`. Sau reset, cả A và B cho `Biểu mẫu` ở cả ba phép đọc. Ảnh trung gian khác nhau vì lịch sử cờ dirty khác, dù ảnh cuối trước reset giống nhau.
4. Sau tăng object: `3` và `"2"`; sau ghi attribute: `3` và `"9"`. Property tự thêm không có hợp đồng phản chiếu. Hàm sau chọn state làm nguồn chuẩn; nó kiểm tra trước khi tăng để dữ liệu lỗi không âm thầm lan sang giao diện:

```js
function recordAttempt(state, card) {
  if (!Number.isSafeInteger(state.attempts) || state.attempts < 0 ||
      state.attempts === Number.MAX_SAFE_INTEGER) {
    throw new RangeError("Số lượt không thể tăng an toàn");
  }
  state.attempts += 1;
  const label = String(state.attempts);
  card.dataset.attempts = label;
  card.textContent = label;
}
```

Hàm nhận đúng `card` đã xác minh tồn tại. Với `{ attempts: 2 }`, hai lần gọi cho 4; `dataset` lưu chuỗi. Một đầu vào `"2"`, số âm hoặc giá trị ở giới hạn không được tự đoán hay tăng; bắt lỗi ở nơi gọi và giữ trạng thái cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một property có cùng tên attribute không đủ chứng minh hai bên có quy tắc phản chiếu?
2. Nút có `.disabled === false` nhưng nằm trong `fieldset` bị vô hiệu hóa thì có thể kết luận nó tương tác được không?
3. `aria-expanded="false"` và `disabled="false"` có được diễn giải theo cùng quy tắc không? Ứng dụng còn phải làm gì để panel thật sự thu gọn?
4. Sau khi gán `.value` bằng JavaScript, một listener `input` không chạy. Vì sao đây không tự là lỗi đồng bộ attribute/property?
5. Text input vừa có dữ liệu mới nhưng một bản log object DOM mở ra sau đó cho giá trị khác dự đoán. Cần thay cách ghi bằng chứng thế nào?
6. Khi `.type` trả `"text"` còn `getAttribute("type")` trả một tên loại không hợp lệ, nên xóa dữ liệu nào để “đồng bộ” ngay không? Cần tra và kiểm tra điều gì trước?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. Reflection là hợp đồng của member trên một giao diện cụ thể, không phải quy tắc tự suy từ tên. Property tự thêm có thể chỉ giữ một object; property nền tảng có thể chuẩn hóa giá trị. Tra đúng loại phần tử và member trước khi chọn getter/setter.
2. Không. Property nói về cờ riêng của nút; trạng thái bị vô hiệu hóa hiệu lực có thể do tổ tiên và quy tắc HTML quyết định. Kiểm tra cấu trúc fieldset, vị trí của nút và hành vi thực tế thay vì ghi thêm `disabled="false"`.
3. Không. ARIA dùng giá trị trạng thái `"false"`; Boolean HTML `disabled` xét hiện diện. Ghi ARIA chỉ mô tả trạng thái tiếp cận, nên ứng dụng vẫn phải thay đổi phần hiển thị phù hợp, ví dụ `.hidden`, và giữ hai tín hiệu nhất quán.
4. Setter `.value` đổi state nhưng không mô phỏng toàn bộ hành vi người dùng hay tự phát `input`. Gọi hàm render thuộc ứng dụng khi cần cập nhật sau phép gán; không suy rằng phải chép ngược giá trị vào attribute mới làm listener chạy.
5. Chụp các giá trị nguyên thủy như `.value`, `.defaultValue`, `getAttribute("value")` và thời điểm ngay tại thao tác. Một object có thể tiếp tục đổi trước khi được mở rộng trong công cụ; ảnh dữ liệu có mục đích giúp tách thời điểm quan sát khỏi lịch sử trạng thái.
6. Không cần xóa để buộc hai chuỗi giống nhau. Getter có thể diễn giải giá trị liệt kê không hợp lệ theo fallback của input. Tra quy tắc `type`, ghi cả chuỗi lưu và loại hiệu lực, rồi sửa dữ liệu cấu hình nếu loại hiệu lực không phải ý định sản phẩm.

</details>

## Checklist nghiệm thu

- [ ] Đã xác định đúng loại phần tử và document trước khi dùng property.
- [ ] Ảnh kiểm thử phân biệt attribute vắng (`null`) với attribute rỗng (`""`).
- [ ] Cờ Boolean được mở bằng bỏ attribute hoặc setter Boolean, không bằng chuỗi `"false"`.
- [ ] Thao tác áp dụng tên đọc `.value` hiện hành, không lấy attribute mặc định.
- [ ] Thử riêng thay đổi mặc định trước và sau khi input đã có thay đổi hiện hành.
- [ ] Reset được kiểm tra sau hành vi mặc định và không dựng lại card nếu sự kiện đã bị hủy.
- [ ] Nút khóa và trạng thái hiệu lực do tổ tiên không bị nhập làm một kết luận.
- [ ] URL liên kết được đối chiếu cả dạng khai báo, base và URL đã phân giải.
- [ ] Dữ liệu object, dữ liệu chuỗi `data-*` và nơi render có nguồn chuẩn rõ ràng.
- [ ] Nhập trống, tên vượt 80 đơn vị UTF-16 và thiếu phần tử bắt buộc đều có kết quả kiểm thử cụ thể.

## Ghi nhớ

- Attribute là dữ liệu trong danh sách thuộc tính của phần tử; property là giao diện hoặc dữ liệu trên đối tượng JavaScript.
- Reflection là hợp đồng được quy định riêng, có thể đổi tên, kiểu và cách diễn giải.
- Boolean HTML không dùng chuỗi `"false"` để biểu diễn sự vắng mặt.
- Với form control, giá trị mặc định và trạng thái hiện hành có thể khác nhau; đọc đúng bên theo mục đích.
- Không dùng markup đã serialize làm bản sao của toàn bộ trạng thái JavaScript.

## Tài liệu tham khảo

- [DOM Standard: Element](https://dom.spec.whatwg.org/#interface-element) — tra danh sách attribute và các phương thức `getAttribute`, `setAttribute`, `hasAttribute`, `removeAttribute`, `toggleAttribute`.
- [HTML Standard: Reflecting content attributes in IDL attributes](https://html.spec.whatwg.org/multipage/common-dom-interfaces.html#reflecting-content-attributes-in-idl-attributes) — tra cơ chế phản chiếu và các kiểu dữ liệu của giao diện.
- [HTML Standard: Boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes) — tra cú pháp và ý nghĩa hiện diện/vắng mặt của attribute Boolean.
- [HTML Standard: Global attributes](https://html.spec.whatwg.org/multipage/dom.html#global-attributes) — tra các attribute toàn cục và quan hệ với giao diện HTMLElement.
- [HTML Standard: The input element](https://html.spec.whatwg.org/multipage/input.html#the-input-element) — tra `value`, `defaultValue`, `checked`, `defaultChecked`, trạng thái dirty và reset của input.
- [HTML Standard: API for a and area elements](https://html.spec.whatwg.org/multipage/links.html#api-for-a-and-area-elements) — tra giao diện phân giải URL của liên kết.
- [WAI-ARIA: aria-expanded](https://w3c.github.io/aria/#aria-expanded) — tra trạng thái mở rộng, phân biệt với attribute Boolean của HTML.
- [Web IDL Standard: DOMString](https://webidl.spec.whatwg.org/#idl-DOMString) — tra kiểu chuỗi và quy tắc chuyển đổi ở biên JavaScript/nền tảng.
