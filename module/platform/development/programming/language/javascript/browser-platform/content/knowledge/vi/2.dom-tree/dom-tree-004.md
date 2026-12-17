# Phân biệt nội dung thuộc tính, giá trị mặc định và trạng thái hiện tại

> **Trọng tâm:** Đọc đúng lớp dữ liệu mà thao tác cần: attribute để kiểm tra cấu hình trong DOM, default để xác định mốc reset và current để xử lý bản đang sửa. Nguyên tắc cốt lõi là thay đổi current không tự có nghĩa thay mặc định, còn thay mặc định không phải một thao tác lưu dữ liệu ra ngoài trang.

## Mục tiêu học tập

- Phân loại attribute, default và current của input text, checkbox, textarea và option ở một thời điểm cụ thể.
- Dự đoán kết quả đổi mặc định trước hoặc sau khi control bị sửa, rồi đối chiếu bằng snapshot primitive.
- Chọn API đọc dữ liệu hiện hành mà không nhầm giá trị checkbox với trạng thái chọn.
- Thiết kế lệnh nạp bản sửa, đặt mốc reset và hoàn tác với các tác dụng riêng có thể kiểm thử.
- Kiểm chứng nhánh dữ liệu trống, control thiếu và reset về mặc định mới mà không làm mất cấu trúc giao diện.


Một biểu mẫu chỉnh sửa bài học có thể hiện “Sự kiện DOM” trong ô nhập, trong khi Elements vẫn cho thấy `value="DOM cơ bản"`. Hai bằng chứng này không nhất thiết mâu thuẫn: một bên là giá trị đang dùng, bên kia là thuộc tính nội dung trong cây DOM. Nếu đọc nhầm lớp, chương trình có thể gửi lại dữ liệu cũ hoặc làm nút “Hoàn tác” quay về một mốc không mong muốn.

Bài học thuộc chương **Cấu trúc DOM** của JavaScript Browser Platform. Ta tập trung vào input văn bản, checkbox, textarea và select thường gặp khi xây giao diện trình duyệt. Không cần framework, API mạng hay tài khoản; mọi dữ liệu trong ví dụ là dữ liệu học tập giả định.

## 1. Ba lớp cần gọi đúng tên

Xét phần tử:

```html
<input id="lesson-title" type="text" value="DOM cơ bản">
```

Có ba câu hỏi độc lập:

| Câu hỏi | Cách đọc cho input văn bản này | Điều cần diễn giải |
| --- | --- | --- |
| Thuộc tính `value` đang có trong cây DOM là gì? | `input.getAttribute("value")` | Chuỗi của thuộc tính nội dung; nếu không có thuộc tính thì trả `null`. |
| Giá trị mặc định hiện tại của control là gì? | `input.defaultValue` | Mặc định dùng cho control; ở input này nó phản chiếu thuộc tính `value`. |
| Giá trị mà ứng dụng cần xử lý lúc này là gì? | `input.value` | Giá trị hiện hành của control, có thể đã được người dùng hoặc mã thay đổi. |

“Thuộc tính nội dung” là cách gọi để phân biệt HTML content attribute với thuộc tính đối tượng JavaScript, thường được tài liệu chuẩn mô tả bằng IDL attribute. Trong mã ứng dụng, `input.value` là một property có getter/setter với hành vi riêng, không phải một cách viết ngắn mặc định cho `getAttribute("value")`.

Cũng không nên đồng nhất **thuộc tính nội dung hiện tại** với **văn bản HTML gốc**. Mã có thể gọi `setAttribute()` để sửa cây DOM sau khi tải. Khi đó `getAttribute()` đọc bản trong DOM đã thay đổi, không đọc lại phản hồi HTML từ máy chủ. View Source, phản hồi Document trong Network và Elements là những góc nhìn khác nhau.

Hai thao tác DOM nền tảng được định nghĩa tại [DOM Standard: thuộc tính của Element](https://dom.spec.whatwg.org/#interface-element). Chúng truy cập attribute; việc control sử dụng attribute ấy thế nào do HTML quy định thêm.

Thử trực tiếp trên một input mới, tách khỏi biểu mẫu sản phẩm:

```javascript
const titleProbe = document.createElement("input");
titleProbe.type = "text";
titleProbe.setAttribute("value", "DOM cơ bản");

console.table({
  attribute: titleProbe.getAttribute("value"),
  defaultValue: titleProbe.defaultValue,
  currentValue: titleProbe.value
});
```

Ba dòng đều là `DOM cơ bản` ở thời điểm này. Điều đó cho thấy chúng đang đồng thuận, không chứng minh chúng là cùng một kho dữ liệu trong mọi tình huống.

## 2. Theo dõi một input qua các lần thay đổi

Với input văn bản, trình duyệt theo dõi nội bộ việc giá trị hiện hành đã tách khỏi mặc định hay chưa. Tài liệu chuẩn gọi cơ chế này là **dirty value flag**. “Dirty” ở đây là trạng thái của control, không kết luận dữ liệu sai, không chứng minh có thay đổi chưa lưu lên máy chủ và cũng không phải property công khai để ứng dụng đọc.

Hãy chạy toàn bộ đoạn sau một lần để mỗi lượt đều bắt đầu từ phần tử mới:

```javascript
const probe = document.createElement("input");
probe.type = "text";
probe.defaultValue = "Mốc A";

function snapshot(label) {
  console.log(label, {
    attribute: probe.getAttribute("value"),
    baseline: probe.defaultValue,
    current: probe.value
  });
}

snapshot("1. Tạo mặc định");
probe.defaultValue = "Mốc B";
snapshot("2. Đổi mặc định trước khi sửa current");
probe.value = "Bản đang sửa";
snapshot("3. Gán current");
probe.defaultValue = "Mốc C";
snapshot("4. Đổi mặc định sau khi sửa current");
```

Bảng kết quả dự kiến:

| Mốc | `getAttribute("value")` | `defaultValue` | `value` |
| --- | --- | --- | --- |
| 1 | `Mốc A` | `Mốc A` | `Mốc A` |
| 2 | `Mốc B` | `Mốc B` | `Mốc B` |
| 3 | `Mốc B` | `Mốc B` | `Bản đang sửa` |
| 4 | `Mốc C` | `Mốc C` | `Bản đang sửa` |

Cách đọc chuỗi này:

- Khi control còn theo mặc định, đổi mặc định có thể đổi luôn giá trị hiện hành.
- Gán `value` cho input văn bản đặt giá trị hiện hành theo ý chương trình và đánh dấu cơ chế dirty tương ứng.
- Sau đó đổi mặc định không có nghĩa được phép ghi đè bản đang sửa.

Nhập bằng bàn phím cũng có thể làm giá trị hiện hành tách khỏi mặc định. Nếu người dùng gõ rồi gõ lại đúng chuỗi ban đầu, nhìn hai chuỗi bằng nhau không có nghĩa cơ chế dirty nội bộ đã được xóa. Ngược lại, muốn biết **có khác dữ liệu đã lưu hay không**, ứng dụng nên so sánh với một bản baseline do chính nó quản lý.

Phạm vi nhận xét trên là input văn bản của ví dụ. `input.value` có các chế độ khác nhau tùy `type`; file input, checkbox hay hidden input không thể được suy toàn bộ hành vi từ một ô text. Xem [HTML Standard: input và các API giá trị](https://html.spec.whatwg.org/multipage/input.html) khi chuyển loại control.


### Sơ đồ thay đổi của input văn bản

Sơ đồ dưới đây mô tả đường đi theo thao tác, không khẳng định cơ chế dirty là một biến ứng dụng đọc được. Với checkbox hoặc option, phải thay bằng quy tắc của chính loại control đó.

```mermaid
flowchart TD
    Start["Current theo mặc định; dirty false"] --> Intent{"Thao tác tiếp theo?"}
    Intent -->|"Đổi default khi chưa dirty"| Follow["Attribute và default đổi; current theo mặc định"]
    Intent -->|"Người dùng hoặc mã sửa value"| Edited["Current thay đổi; cơ chế dirty được đặt"]
    Follow --> Edited
    Edited --> ChangeDefault["Đổi default ở lượt sau"]
    ChangeDefault --> Keep["Mặc định mới; giữ current đang sửa"]
    Keep --> Read["Xem trước đọc current"]
    Read --> Decision{"Có reset không bị hủy?"}
    Decision -->|"Không"| Continue["Tiếp tục bản đang sửa"]
    Decision -->|"Có"| Reset["Current lấy mặc định mới; xóa dirty tương ứng"]
    Reset --> Start
```

Nếu chỉ so sánh hai chuỗi bằng nhau, ta chưa biết control có đang theo cơ chế mặc định hay không. Khi ứng dụng cần quyết định có thay đổi chưa lưu, hãy dùng baseline riêng thay vì suy cờ nội bộ từ giao diện.

Một ca lỗi thực tế là dùng:

```javascript
const valueToSend = document.querySelector("#lesson-title")
  .getAttribute("value");
```

Nếu người học đã sửa tiêu đề, biến này vẫn có thể là mặc định cũ. Với dữ liệu hiện hành của input text, điểm đọc cần là:

```javascript
const valueToSend = document.querySelector("#lesson-title").value;
```

Sau đó vẫn phải xác thực theo hợp đồng ứng dụng; đọc đúng lớp không tự bảo đảm tiêu đề hợp lệ.

## 3. Checkbox: chuỗi của thuộc tính không phải boolean hiện hành

Xét markup:

```html
<label>
  <input id="reminders" type="checkbox" value="yes" checked>
  Nhắc ôn bài
</label>
```

Cần tách cả tên và kiểu dữ liệu:

| Biểu thức | Ví dụ lúc đầu | Ý nghĩa |
| --- | --- | --- |
| `box.hasAttribute("checked")` | `true` | Attribute có mặt hay không. |
| `box.getAttribute("checked")` | `""` | Chuỗi của attribute, không phải trạng thái hiện hành. |
| `box.defaultChecked` | `true` | Trạng thái mặc định, phản chiếu sự hiện diện của `checked`. |
| `box.checked` | `true` | Checkbox hiện đang được chọn hay không. |
| `box.value` | `"yes"` | Giá trị dữ liệu của checkbox, không phải việc ô có đang được chọn. |

Người học bỏ dấu chọn: `checked` property trở thành `false`, nhưng `defaultChecked` vẫn có thể là `true`, và attribute `checked` vẫn có mặt. Để kiểm tra lựa chọn lúc này, đọc `box.checked`.

`checked` trong HTML là **boolean attribute**. Có mặt là bật mặc định; chuỗi `"false"` không phải một cách biểu đạt tắt hợp lệ. Thí nghiệm sau cần một checkbox mới, chưa tương tác:

```javascript
const boxProbe = document.createElement("input");
boxProbe.type = "checkbox";
boxProbe.setAttribute("checked", "false");
console.log(boxProbe.defaultChecked, boxProbe.checked); // true, true
boxProbe.removeAttribute("checked");
console.log(boxProbe.defaultChecked, boxProbe.checked); // false, false
```

Để thay đổi **current**, dùng `box.checked = false`. Để thay đổi **default**, dùng `box.defaultChecked = false`. Hai ý định không nên bị gộp vào một hàm chỉ có tên mơ hồ như `setCheckedData()`.

Quy tắc boolean attribute có thể tra ở [HTML Standard: Boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes). Nó không áp dụng bằng cách đoán cho mọi thuộc tính có giá trị chuỗi `"true"` hoặc `"false"`; ví dụ các thuộc tính ARIA có cú pháp và ý nghĩa riêng.

## 4. Textarea và select dùng mô hình phù hợp với loại control

### Textarea lấy mặc định từ nội dung, không từ attribute value

```html
<textarea id="notes">Ôn cây DOM</textarea>
```

Với textarea này:

- `getAttribute("value")` trả `null` vì markup không có attribute đó.
- `defaultValue` đọc giá trị mặc định từ phần văn bản con.
- `value` đọc giá trị hiện hành để xử lý dữ liệu người học đang soạn.

Gán `notes.setAttribute("value", "Một ghi chú khác")` tạo một attribute trong DOM, nhưng không phải API đặt giá trị của textarea. Khi cần sửa current, dùng `notes.value`; khi muốn đổi default, dùng `notes.defaultValue`.

Không dùng `textContent` để lấy bản đang gõ trong textarea. Người dùng sửa nội dung hiển thị không có nghĩa các text node bên trong phần tử được cập nhật thành bản ấy. Ngược lại, thay `textContent` là sửa nội dung nền của phần tử và có thể ảnh hưởng default. Việc đó có thể là chủ ý khi tạo control, nhưng là lựa chọn dễ nhầm trong một trình biên tập đang hoạt động.

### Select phân biệt lựa chọn hiện hành và mặc định của từng option

```html
<select id="pace">
  <option value="steady" selected>Đều đặn</option>
  <option value="intensive">Tập trung</option>
</select>
```

Đọc `select.value` để biết giá trị của lựa chọn hiện hành trong select đơn của ví dụ. Ở từng option:

- `defaultSelected` phản chiếu attribute `selected`.
- `selected` phản ánh option hiện có đang được chọn.

Sau `select.value = "intensive"`, option “Tập trung” được chọn hiện hành. Điều đó không tự chuyển attribute `selected` từ option “Đều đặn” sang option kia. Muốn xem đủ hai lớp, kiểm tra từng option thay vì chỉ chụp `outerHTML` của select.

Khi gán một giá trị không khớp option nào, select đơn có thể không còn option được chọn và `value` là chuỗi rỗng. Đừng biến chuỗi ấy thành “đã chọn mặc định” mà không kiểm tra hợp đồng. Ví dụ bên dưới chỉ nạp một giá trị có sẵn; khi mở rộng thành dữ liệu mạng, cần xác thực trước khi ghi control.

[HTML Standard: các phần tử form](https://html.spec.whatwg.org/multipage/form-elements.html) mô tả các API của textarea, select và option. Cách dùng default/current phải theo đúng interface, không theo một quy tắc tự đặt cho mọi thẻ.

## 5. Reset là quay về mặc định hiện tại

Nút reset và `form.reset()` không phải hệ thống undo cho mọi thay đổi DOM. Nếu chương trình đã đổi `defaultValue`, `defaultChecked` hoặc các mặc định option, mốc mà reset sử dụng đã khác. Reset không tự tải lại HTML gốc hay khôi phục dữ liệu đã lưu trên máy chủ.

Ví dụ độc lập:

```javascript
const resetProbeForm = document.createElement("form");
const resetProbeInput = document.createElement("input");
resetProbeInput.type = "text";
resetProbeInput.defaultValue = "Mặc định đầu";
resetProbeForm.append(resetProbeInput);

resetProbeInput.value = "Bản sửa";
resetProbeInput.defaultValue = "Mặc định mới";
resetProbeForm.reset();

console.log(resetProbeInput.value); // Mặc định mới
```

Reset còn khôi phục cơ chế dirty tương ứng của các control có quy định đó. Sau reset, nếu chưa có lần sửa current mới, đổi default lại có thể tác động current. Dù vậy, đây không phải một API chung để khôi phục mọi cấu hình: thay `disabled` hay thêm phần tử mới vào biểu mẫu không được tự hoàn tác về mã HTML đầu trang.

Sự kiện `reset` là tín hiệu trước khi thao tác reset mặc định hoàn thành và có thể bị hủy. Nếu đọc ngay trong listener `reset`, cần biết mình đang quan sát trước hay sau thuật toán control. Sản phẩm mẫu dùng một nút `type="button"` gọi `form.reset()` rồi đọc lại khi lời gọi kết thúc; ví dụ không cài listener hủy reset.

Xem [HTML Standard: Resetting a form](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#resetting-a-form) để đối chiếu luồng reset. Không đặt tên một control là `reset` nếu sau đó muốn gọi trực tiếp `form.reset()`; việc truy cập control qua tên có thể che khuất phương thức mong đợi.

## 6. Sản phẩm mẫu: bảng quan sát bản đang sửa và mốc hoàn tác

### Yêu cầu và đầu vào

Tạo một trang chỉnh sửa kế hoạch học với bốn control:

- Tiêu đề ban đầu `DOM cơ bản`.
- Ghi chú ban đầu `Ôn cây DOM`.
- Nhắc ôn bài ban đầu được chọn.
- Nhịp học ban đầu là `steady`.

Trang có ba lệnh rõ nghĩa: **Nạp bản sửa mẫu** chỉ thay current, **Lấy bản đang sửa làm mặc định** thay mốc reset trong trang, và **Hoàn tác về mặc định** gọi reset. Bảng JSON cho thấy attribute, default và current cùng lúc. Nút submit chỉ xem trước dữ liệu hiện hành; không gửi mạng hay lưu vào bộ nhớ lâu dài.

Tạo hai tệp dưới đây trong thư mục thử nghiệm riêng, phục vụ qua máy chủ HTTP phát file tĩnh của môi trường học tập.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát mặc định và current</title>
  <script src="./app.js" defer></script>
  <style>
    body { max-width: 58rem; margin: 2rem auto; padding: 0 1rem;
           font: 1rem/1.5 system-ui, sans-serif; }
    label { display: block; margin-block: 0.7rem; }
    input[type="text"], textarea, select { display: block; width: 100%;
                                          box-sizing: border-box; }
    button { margin: 0.25rem; padding: 0.5rem; }
    pre { padding: 1rem; background: #f1f4f8; overflow: auto;
          white-space: pre-wrap; overflow-wrap: anywhere; }
  </style>
</head>
<body>
  <h1>Bản sửa và mặc định của kế hoạch học</h1>
  <form id="plan-form">
    <label for="lesson-title">Tên bài
      <input id="lesson-title" name="lessonTitle" type="text"
             value="DOM cơ bản">
    </label>
    <label for="notes">Ghi chú
      <textarea id="notes" name="notes" rows="3">Ôn cây DOM</textarea>
    </label>
    <label for="reminders">
      <input id="reminders" name="reminders" type="checkbox"
             value="yes" checked>
      Nhắc ôn bài
    </label>
    <label for="pace">Nhịp học
      <select id="pace" name="pace">
        <option value="steady" selected>Đều đặn</option>
        <option value="intensive">Tập trung</option>
      </select>
    </label>
    <button id="load-draft" type="button">Nạp bản sửa mẫu</button>
    <button id="use-baseline" type="button">Lấy bản đang sửa làm mặc định</button>
    <button id="restore-defaults" type="button">Hoàn tác về mặc định</button>
    <button type="submit">Xem dữ liệu hiện hành</button>
  </form>
  <p id="message" role="status"></p>
  <h2>Ba lớp đang quan sát</h2>
  <pre id="state"></pre>
  <h2>Dữ liệu xem trước</h2>
  <pre id="preview"></pre>
</body>
</html>
```

File `app.js`:

```javascript
"use strict";

(() => {
  const nodes = {
    form: document.querySelector("#plan-form"),
    title: document.querySelector("#lesson-title"),
    notes: document.querySelector("#notes"),
    reminders: document.querySelector("#reminders"),
    pace: document.querySelector("#pace"),
    loadDraft: document.querySelector("#load-draft"),
    useBaseline: document.querySelector("#use-baseline"),
    restoreDefaults: document.querySelector("#restore-defaults"),
    message: document.querySelector("#message"),
    state: document.querySelector("#state"),
    preview: document.querySelector("#preview")
  };

  const missing = Object.entries(nodes)
    .filter(([, element]) => element === null)
    .map(([name]) => name);

  if (missing.length > 0) {
    console.error("Thiếu phần tử bắt buộc:", missing.join(", "));
    return;
  }

  function readCurrent() {
    return {
      lessonTitle: nodes.title.value,
      notes: nodes.notes.value,
      reminders: nodes.reminders.checked,
      pace: nodes.pace.value
    };
  }

  function inspectState() {
    return {
      title: {
        attribute: nodes.title.getAttribute("value"),
        defaultValue: nodes.title.defaultValue,
        currentValue: nodes.title.value
      },
      notes: {
        valueAttribute: nodes.notes.getAttribute("value"),
        defaultValue: nodes.notes.defaultValue,
        currentValue: nodes.notes.value
      },
      reminders: {
        checkedAttribute: nodes.reminders.getAttribute("checked"),
        defaultChecked: nodes.reminders.defaultChecked,
        currentChecked: nodes.reminders.checked,
        dataValue: nodes.reminders.value
      },
      pace: {
        currentValue: nodes.pace.value,
        options: Array.from(nodes.pace.options, option => ({
          value: option.value,
          selectedAttribute: option.getAttribute("selected"),
          defaultSelected: option.defaultSelected,
          currentSelected: option.selected
        }))
      }
    };
  }

  function render(message) {
    nodes.state.textContent = JSON.stringify(inspectState(), null, 2);
    nodes.message.textContent = message;
  }

  function renderUserEdit() {
    nodes.preview.textContent = "";
    render("Đang sửa current; chưa đổi mặc định bằng lệnh của trang.");
  }

  nodes.form.addEventListener("input", renderUserEdit);
  nodes.form.addEventListener("change", renderUserEdit);

  nodes.loadDraft.addEventListener("click", () => {
    nodes.title.value = "Sự kiện DOM";
    nodes.notes.value = "Luyện phân phối sự kiện";
    nodes.reminders.checked = false;
    nodes.pace.value = "intensive";
    nodes.preview.textContent = "";
    render("Đã nạp bản sửa mẫu. Mốc reset chưa được thay đổi.");
  });

  nodes.useBaseline.addEventListener("click", () => {
    const current = readCurrent();
    nodes.title.defaultValue = current.lessonTitle;
    nodes.notes.defaultValue = current.notes;
    nodes.reminders.defaultChecked = current.reminders;
    for (const option of nodes.pace.options) {
      option.defaultSelected = option.value === current.pace;
    }
    // Ghi rõ lựa chọn current sau khi thay các mặc định option.
    nodes.pace.value = current.pace;
    nodes.preview.textContent = "";
    render("Đã đổi mốc reset trong trang; không có thao tác lưu lên máy chủ.");
  });

  nodes.restoreDefaults.addEventListener("click", () => {
    nodes.form.reset();
    nodes.preview.textContent = "";
    render("Đã reset về mặc định hiện tại của các control.");
  });

  nodes.form.addEventListener("submit", event => {
    event.preventDefault();
    const data = readCurrent();
    if (data.lessonTitle.trim() === "") {
      nodes.preview.textContent = "";
      render("Tên bài không được chỉ có khoảng trắng.");
      nodes.title.focus();
      return;
    }
    nodes.preview.textContent = JSON.stringify(data, null, 2);
    render("Đang xem trước current; không đổi mặc định và không gửi dữ liệu.");
  });

  render("Sẵn sàng. Hãy so sánh default và current trước khi thay đổi.");
})();
```

### Đọc đầu ra theo một chuỗi cố định

1. Mở trang mới. Tiêu đề có attribute/default/current đều là `DOM cơ bản`; checkbox có default/current đều `true`.
2. Bấm **Nạp bản sửa mẫu**. Tiêu đề current thành `Sự kiện DOM`, nhưng default và attribute vẫn `DOM cơ bản`. Checkbox current là `false`, default vẫn `true` và `dataValue` vẫn `yes`.
3. Bấm **Xem dữ liệu hiện hành**. JSON xem trước có `reminders: false`, không suy từ chuỗi attribute và không suy từ `value="yes"`.
4. Bấm **Hoàn tác về mặc định**. Các control trở lại bốn giá trị đầu vào ban đầu.
5. Nạp mẫu lần nữa, rồi bấm **Lấy bản đang sửa làm mặc định**. Lúc này attribute/default của input và mặc định của checkbox đã được đổi chủ ý.
6. Gõ tiêu đề khác, chọn lại checkbox và đổi nhịp học. Bấm **Hoàn tác về mặc định**: trang quay về bản mẫu ở bước 5, không quay về HTML ban đầu.

Giá trị `null` của `notes.valueAttribute` ở toàn bộ chuỗi là bình thường. Textarea của ví dụ không dựa vào attribute `value` để giữ default hay current.

### Vì sao chia lệnh và hàm theo cách này?

- **Ý định được ghi vào tên lệnh.** Nạp current không âm thầm dời mốc reset. Việc đổi mặc định là một hành động riêng do người học bấm.
- **Điểm đọc dữ liệu thống nhất.** `readCurrent()` không lấy một phần từ attribute, một phần từ property; các thao tác xem trước và đặt baseline dùng cùng cách hiểu dữ liệu.
- **Quan sát không phá control.** JSON được ghi vào `pre` bằng `textContent`, không thay nội dung của form. Các tham chiếu input và listener vẫn được giữ.
- **Không trông chờ sự kiện được phát hộ.** Gán property bằng JavaScript không tự tạo lần nhập tương đương người dùng. Các handler cập nhật bằng mã gọi `render()` trực tiếp.
- **Không gọi thay đổi mặc định là lưu dữ liệu.** Mọi thao tác chỉ sống trong trang đang mở. Tải lại trang sẽ nhận markup ban đầu; sản phẩm thật cần xác nhận từ nơi lưu trữ rồi mới quyết định mốc hoàn tác.

**Thử nhánh biên:** nhập toàn dấu cách vào tên bài rồi bấm xem trước. Trang báo thiếu nội dung, xóa preview cũ và đưa focus về ô nhập; nó không tự thay current bằng một mặc định để che lỗi. Trong bản sao khác, đổi `id="notes"` sang tên không khớp: khởi tạo phải báo phần tử thiếu trong Console rồi dừng, không đăng ký một nửa các nút.

## 7. Phản chiếu thuộc tính không phải quy tắc “mọi property là current”

Đối lập default/current ở form control không có nghĩa property nào cũng lưu một lớp current tách biệt. Một property phản chiếu attribute theo hợp đồng được HTML định nghĩa. Ví dụ:

```javascript
const actionProbe = document.createElement("button");
actionProbe.disabled = true;
console.log(actionProbe.hasAttribute("disabled")); // true

actionProbe.disabled = false;
console.log(actionProbe.hasAttribute("disabled")); // false
```

Với trường hợp này, `disabled` property trực tiếp biểu đạt sự có mặt của boolean attribute. Không có cặp `defaultDisabled` và `disabled` giống cặp `defaultChecked`/`checked` của checkbox.

Cũng phải phân biệt **attribute trực tiếp** với **trạng thái bị ảnh hưởng bởi ngữ cảnh**. Một control nằm trong fieldset bị vô hiệu hóa có thể không thao tác được dù chính nó không có attribute `disabled`. Quan sát `control.disabled` không thay cho mọi phép kiểm tra trạng thái khả dụng theo cây form.

Một cặp khác là `class`/`className`: chúng liên hệ qua API được quy định, nhưng tên attribute và property thậm chí không cần giống hệt nhau. Vì vậy quy trình đọc tài liệu nên là:

1. Xác định đúng loại phần tử và property cần dùng.
2. Kiểm tra property có phản chiếu attribute hay mô tả trạng thái nội bộ.
3. Tìm quy tắc thay đổi, reset và ảnh hưởng của phần tử cha nếu có.
4. Chạy phép thử bắt đầu từ control mới thay vì tái dùng phần tử đã thao tác nhiều lần.

Nguồn nền tảng là [HTML Standard: Reflecting content attributes in IDL attributes](https://html.spec.whatwg.org/multipage/common-dom-interfaces.html#reflecting-content-attributes-in-idl-attributes). Không suy một API không được mô tả bằng cơ chế reflect chỉ vì hai tên trông giống nhau.

## 8. Chẩn đoán một lỗi “DOM có giá trị nhưng ứng dụng đọc sai”

Tách bằng chứng thành những câu hỏi nhỏ:

| Hiện tượng | Bằng chứng nên ghi | Hướng kiểm tra |
| --- | --- | --- |
| Ô text hiện bản mới nhưng payload vẫn cũ | Cùng lúc ghi `value`, `defaultValue`, `getAttribute("value")` | Điểm đọc đang dùng attribute/default thay vì current. |
| Bỏ chọn nhưng chương trình vẫn hiểu đang bật | `checked`, `defaultChecked`, `hasAttribute("checked")`, `value` | Có đang kiểm tra chuỗi `value` hoặc sự hiện diện attribute không? |
| Reset về bản vừa nạp, không về bản đầu | Mặc định trước và sau thao tác nạp | Mã có đổi default khi chỉ định đổi current không? |
| Gán `value` xong mà panel phụ chưa đổi | Giá trị property, đường gọi render và listener | Mã cập nhật có dựa vào việc phát `input`/`change` tự động không? |
| Elements có `checked="false"` nhưng default vẫn bật | Kết quả `hasAttribute("checked")` | Giá trị chuỗi không tắt boolean attribute. |
| Textarea hiện bản gõ mới nhưng snapshot cũ | So sánh `value`, `defaultValue`, `textContent` | Snapshot có đang đọc lớp văn bản mặc định không? |

Gán property và cập nhật giao diện nên gọi chung một hàm ứng dụng có trách nhiệm rõ ràng. Không mặc định dùng `dispatchEvent(new Event("input"))` như bước bắt buộc sau mọi setter. Sự kiện tổng hợp không phải thao tác người dùng thật và có thể làm các subscriber khác thực hiện thêm tác vụ. Hãy gọi nó chỉ khi hợp đồng giữa các thành phần thực sự quy định điều đó.

Khi kiểm tra trên DevTools, chụp các giá trị primitive tại cùng một thời điểm. Một đối tượng DOM được log rồi mở rộng sau có thể phản ánh trạng thái đã khác khi bạn tương tác tiếp. `console.log({ current: field.value, baseline: field.defaultValue })` tạo bằng chứng dễ đọc hơn chỉ log `field` rồi suy rằng toàn bộ giá trị thuộc thời điểm cũ.

## Lỗi thường gặp và cách sửa

Mỗi hàng dưới đây chỉ ra cả lớp đọc sai và phép kiểm tra sau khi sửa. Các ca liên quan dirty cần bắt đầu bằng control mới hoặc trạng thái reset đã biết, không nối thử nghiệm tùy ý.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Payload lấy từ `getAttribute("value")` dù người học đã gõ tên mới. | Attribute vẫn có thể giữ mặc định, nên dữ liệu gửi hoặc xem trước là bản cũ. | Với input text, đọc `value` rồi xác thực; thử default `A`, current `B` và yêu cầu payload bằng `B`. |
| Dùng `box.value` để kết luận checkbox đang bật. | `"yes"` vẫn có thể tồn tại khi bỏ chọn; chuỗi dữ liệu không biểu đạt checkedness. | Đọc `box.checked` cho boolean; giữ `value` riêng nếu hợp đồng cần mã dữ liệu. Bỏ chọn rồi xác nhận payload có `false`. |
| Gán `checked="false"` để tắt mặc định. | Đây vẫn là attribute có mặt; checkbox mới vẫn có mặc định được chọn. | Bỏ attribute hoặc đặt `defaultChecked = false` nếu đổi default; dùng `checked = false` nếu chỉ đổi current. Kiểm tra cả hai property sau thao tác. |
| Hàm “Nạp bản sửa” ghi đồng thời `value` và `defaultValue` mà không có yêu cầu đổi mốc. | Reset trở về bản mới nạp thay vì bản mặc định mà người học mong muốn. | Chỉ ghi current ở lệnh nạp; tách lệnh đổi default. Thử nạp `B` từ default `A` rồi reset: phải về `A`. |
| Đọc `textarea.textContent` làm ghi chú đang sửa hoặc đặt attribute `value` để nạp ghi chú. | Văn bản con biểu đạt default; attribute `value` không phải API trạng thái textarea. Bản gõ mới có thể không được xử lý. | Đọc/ghi `textarea.value` cho current. Gõ `B` trên default `A` rồi kiểm tra payload `B` và default vẫn `A`. |
| Gán property bằng mã rồi chờ listener `input` tự cập nhật panel. | Setter không tự mô phỏng thao tác người dùng; panel giữ snapshot cũ dù control đã đổi. | Gọi hàm render từ chính đường cập nhật bằng mã; kiểm tra panel ngay sau lệnh nạp, không cần một lần gõ bổ sung. |
| Coi `form.reset()` là undo toàn bộ DOM hoặc trạng thái đã lưu. | Reset dùng mặc định control hiện tại, không tải lại nguồn và không xóa control được thêm; dữ liệu ngoài trang cũng không được hoàn tác. | Ghi rõ phạm vi nút; nếu cần undo nghiệp vụ, giữ baseline ứng dụng riêng. Thử đổi default thành `C` trước reset và xác nhận current về `C`. |

## Bài thực hành

Dùng control mới cho từng bài. Mọi chữ cái và nhãn dưới đây là dữ kiện thử nghiệm, không phải dữ liệu đã lưu thật.

1. **Lập bảng input text.** Một form chứa input text mới chưa có attribute `value`. Lần lượt thực hiện: đọc trạng thái đầu; đặt `defaultValue = "A"`; đặt `value = "B"`; đặt `defaultValue = "C"`; gọi `form.reset()`. Nộp bảng năm hàng gồm attribute/default/current và ghi lệnh nào làm current tách khỏi mặc định. Không thêm listener hủy reset.
2. **Sửa payload checkbox.** Một checkbox mới có `value="yes" checked`. Người học bỏ chọn, nhưng mã tạo payload bằng `{ reminders: box.value }`. Viết phép đọc để đầu ra có `{ reminders: false, reminderCode: "yes" }`. Nộp thêm trạng thái `defaultChecked` và sự hiện diện attribute trước và sau một lần reset không bị hủy; giải thích vì sao không đặt `checked="false"`.
3. **Theo dõi textarea.** Form mới có `<textarea id="memo">A</textarea>`. Thực hiện `memo.value = "B"`, rồi `memo.setAttribute("value", "X")`, rồi `memo.defaultValue = "C"` và cuối cùng reset form. Nộp bốn snapshot sau từng thao tác, mỗi snapshot có `getAttribute("value")`, `defaultValue` và `value`; chỉ rõ API để lấy ghi chú đang soạn trước reset.
4. **Thiết kế mốc hoàn tác cho select.** Một select đơn có hai option `steady` và `intensive`; ban đầu option `steady` có `selected`. Sau khi chọn `intensive`, cần đặt nó làm mặc định mới mà vẫn giữ current; lần sau chọn `steady` rồi reset phải về `intensive`. Viết hàm `setBaseline(select, next)`: chỉ chấp nhận giá trị có trong options, nếu không có thì trả `false` và không thay gì; nếu hợp lệ thì cập nhật mặc định từng option, giữ current bằng `next` và trả `true`. Nộp bảng kiểm tra cho `intensive` hợp lệ, `missing` không hợp lệ và lần reset kế tiếp.

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

1. Bảng ba lớp cho input text:

   | Sau thao tác | Attribute | Default | Current |
   | --- | --- | --- | --- |
   | Trạng thái đầu | `null` | `""` | `""` |
   | Đặt default A | `"A"` | `"A"` | `"A"` |
   | Gán current B | `"A"` | `"A"` | `"B"` |
   | Đặt default C | `"C"` | `"C"` | `"B"` |
   | Reset | `"C"` | `"C"` | `"C"` |

   Lệnh gán `value = "B"` làm current theo ý mã và đặt dirty tương ứng. Đổi default sau đó không đè current; reset mới dùng default C. Chuỗi rỗng của property không đồng nghĩa với attribute chưa tồn tại khi cần chẩn đoán cấu hình.

2. Dùng `{ reminders: box.checked, reminderCode: box.value }`. Sau bỏ chọn, current checked là `false`, `defaultChecked` vẫn `true`, attribute `checked` còn có mặt và mã dữ liệu vẫn `"yes"`. Reset đưa current checked về `true`; default và attribute vẫn giữ nguyên. Chuỗi `"false"` không làm boolean attribute vắng mặt, nên không biểu đạt ý định tắt default.
3. Các snapshot theo thứ tự:

   | Sau thao tác | Attribute value | Default | Current |
   | --- | --- | --- | --- |
   | Gán current B | `null` | `"A"` | `"B"` |
   | Đặt attribute X | `"X"` | `"A"` | `"B"` |
   | Đặt default C | `"X"` | `"C"` | `"B"` |
   | Reset | `"X"` | `"C"` | `"C"` |

   `memo.value` cho bản đang soạn trước reset là B. Attribute value được tạo nhưng không trở thành nguồn default/current của textarea; default C thay văn bản nền và reset dùng C.
4. Kiểm tra tính hợp lệ trước khi ghi bất kỳ option nào:

   ```javascript
   function setBaseline(select, next) {
     const options = Array.from(select.options);
     if (!options.some(option => option.value === next)) {
       return false;
     }
     for (const option of options) {
       option.defaultSelected = option.value === next;
     }
     select.value = next;
     return true;
   }
   ```

   Với dữ kiện có hai value duy nhất, `setBaseline(pace, "intensive")` trả true; defaultSelected của steady/intensive thành false/true và current là intensive. Lượt `"missing"` trả false, không đổi ba giá trị đó. Chọn current steady rồi reset đưa current về intensive vì default mới thuộc option ấy. Gán lại current sau khi sửa toàn bộ default giúp ý định rõ, không phụ thuộc tác động trung gian khi đổi từng option. Nếu sản phẩm cho phép các option trùng value, cần quy định khóa chọn khác; bài này không có dữ kiện ấy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao Elements vẫn hiện `value="A"` khi một input text đang hiển thị B, và bằng chứng nào cần dùng để tạo preview hiện hành?
2. Nếu người dùng gõ rồi trả lại đúng chuỗi mặc định, có thể suy rằng dirty nội bộ đã được xóa hay rằng dữ liệu đã được lưu không?
3. Với checkbox, `defaultChecked`, `checked` và `value` trả lời ba câu hỏi khác nhau nào?
4. Vì sao gọi reset sau khi đổi default không tương đương tải lại trang gốc? Hãy nêu một thay đổi DOM mà reset không hủy.
5. Một textarea đang sửa có `value` khác `textContent`. Có nên tự ghi `textContent = value` chỉ để hai lớp “đồng bộ” không? Tác dụng lên mốc reset là gì?
6. Sau khi mã gán current nhưng panel chưa thay đổi, cần kiểm tra gì trước khi tự phát một sự kiện `input` tổng hợp?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. Elements thể hiện attribute trong DOM, còn current của input có thể đã tách khỏi default. Preview đọc `input.value` tại lúc cần dùng và xác thực nó; không dùng attribute hoặc một đối tượng được log ở thời điểm khác làm thay thế.
2. Không. Dirty là cơ chế nội bộ của control và phép so sánh chuỗi không đủ suy ra lịch sử ấy. Trạng thái đã lưu là hợp đồng ứng dụng khác; so với baseline đã xác nhận từ nơi lưu trữ thay vì đoán từ dirty hoặc từ việc chuỗi vừa bằng nhau.
3. `defaultChecked` cho mặc định chọn, `checked` cho lựa chọn hiện hành, còn `value` cho chuỗi dữ liệu của checkbox. Chúng có thể không thay cùng nhau, nên payload boolean cần lấy từ checked.
4. Reset dùng default hiện tại của từng control, không lấy lại phản hồi HTML ban đầu. Ví dụ phần tử mới được thêm vào form hoặc attribute disabled vừa sửa không tự bị xóa/khôi phục chỉ vì reset; nghiệp vụ undo cần quy tắc riêng.
5. Không làm tự động khi chưa chọn ý định. Thay văn bản con có thể đổi default của textarea, khiến lần reset về mốc mới; bản đang gõ phải lấy bằng value. Chỉ đổi default khi thật sự muốn thay baseline của control.
6. Kiểm tra đường setter có gọi render chung và snapshot có được đọc lại không. Setter không tự tạo lượt nhập người dùng. Chỉ phát sự kiện tổng hợp nếu hợp đồng thành phần yêu cầu; nếu không, có thể gây tác vụ thừa cho listener khác mà vẫn không sửa đúng trách nhiệm render.

</details>

## Checklist nghiệm thu

- [ ] Snapshot luôn đặt cạnh nhau attribute, default và current cho đúng loại control.
- [ ] Preview input/textarea đọc value tại thời điểm xem trước, không đọc attribute hoặc textContent thay cho bản đang sửa.
- [ ] Payload checkbox dùng checked cho boolean và giữ mã value tách biệt nếu cần.
- [ ] Lệnh nạp bản sửa chỉ đổi current; mặc định trước và sau lệnh được đối chiếu bằng giá trị cụ thể.
- [ ] Lệnh đặt baseline thay đúng defaultValue/defaultChecked/defaultSelected và có phép kiểm tra reset sau đó.
- [ ] Các phép thử dirty bắt đầu từ control mới hoặc một trạng thái reset được ghi rõ.
- [ ] Mã cập nhật property tự gọi đường render đã thiết kế, không trông chờ input/change được phát tự động.
- [ ] Select chỉ nhận dữ liệu hợp lệ theo danh sách lựa chọn; nhánh không khớp không bị coi là mặc định thành công.
- [ ] Tên trống và phần tử thiếu có đầu ra lỗi cụ thể, không giữ preview cũ hoặc gắn một nửa listener.
- [ ] Nhãn thao tác phân biệt đổi mặc định trong trang với lưu bên ngoài và không hứa reset sẽ undo toàn bộ DOM.

## Ghi nhớ

Đọc theo ý định, không theo thói quen: lấy bản đang sửa bằng API current, đổi default khi muốn dời mốc reset và đọc attribute khi kiểm tra cấu hình nội dung. Ba lớp có lúc trùng nhau, nhưng một sự trùng khớp không biến chúng thành các API thay thế cho nhau.

## Tài liệu tham khảo

- [DOM Standard: Element](https://dom.spec.whatwg.org/#interface-element) — tra `getAttribute`, `setAttribute`, `hasAttribute` và thao tác thuộc tính trong cây DOM.
- [HTML Standard: The input element](https://html.spec.whatwg.org/multipage/input.html) — tra các chế độ `value`, `defaultValue`, `checked`, dirty flags và reset của từng loại input.
- [HTML Standard: Form elements](https://html.spec.whatwg.org/multipage/form-elements.html) — tra `textarea.value`, `textarea.defaultValue`, select và `option.selected`/`defaultSelected`.
- [HTML Standard: Resetting a form](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#resetting-a-form) — tra thứ tự sự kiện và thuật toán reset form/control.
- [HTML Standard: Boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes) — tra cú pháp biểu diễn có mặt/vắng mặt thay vì dùng chuỗi `"false"`.
- [HTML Standard: Reflection](https://html.spec.whatwg.org/multipage/common-dom-interfaces.html#reflecting-content-attributes-in-idl-attributes) — tra quan hệ được quy định giữa content attribute và property trên interface.
