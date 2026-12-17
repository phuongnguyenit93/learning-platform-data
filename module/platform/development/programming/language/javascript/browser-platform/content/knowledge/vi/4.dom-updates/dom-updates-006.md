# Điều khiển trạng thái checked, selected, disabled và hidden

> **Trọng tâm:** Đọc đúng trạng thái hiện hành rồi phối hợp riêng cách trình bày, khả năng tương tác và dữ liệu biểu mẫu. Nguyên tắc cốt lõi là tính lại các cờ phụ thuộc từ một nguồn trạng thái và kiểm chứng entry list, không suy dữ liệu từ dấu tick hay việc một vùng đang bị ẩn.

## Mục tiêu học tập

- Phân biệt checkedness/selectedness hiện hành với các mốc mặc định dùng khi reset.
- Chọn property phù hợp để cập nhật một lựa chọn, nhóm nhiều lựa chọn hoặc cờ riêng của control.
- Kiểm chứng trạng thái disabled áp dụng, constraint validation và entry list trong nhóm fieldset.
- Thiết kế một hàm đồng bộ hidden/disabled chạy sau thao tác người dùng, gán bằng mã và reset không bị hủy.
- Đối chiếu model có kiểu với các entry name–value, giữ đủ lựa chọn trùng tên mà không gửi dữ liệu ra ngoài.

Một biểu mẫu có thể đồng thời chứa một lựa chọn đã đánh dấu, một tùy chọn đang được chọn, một nhóm không nhận tương tác và một vùng không còn liên quan tới bước hiện tại. Bốn trạng thái này không thay thế cho nhau. Nếu chỉ đổi màu hoặc ẩn một vùng, dữ liệu mà mã đọc và dữ liệu biểu mẫu tạo ra có thể vẫn giữ hành vi cũ.

Bài học thuộc chương **Cập nhật DOM**, tập trung vào điều khiển HTML gốc trong một trang JavaScript. Ta sẽ đọc trạng thái hiện hành, thay đổi nó bằng property thích hợp và đối chiếu riêng ba kết quả: giao diện, khả năng tương tác và tập dữ liệu biểu mẫu. Không có yêu cầu tài khoản, quyền thiết bị hoặc kết nối máy chủ trong các thí nghiệm dưới đây.

## 1. Bốn câu hỏi trước khi thay trạng thái

| Nhu cầu của tính năng | Điểm đọc/ghi thường dùng | Điều không được suy ra chỉ từ giá trị ấy |
| --- | --- | --- |
| Checkbox hoặc radio hiện được đánh dấu không? | `input.checked` | Không xác nhận attribute `checked` đã đổi hay dữ liệu đã được gửi. |
| Option này hiện được chọn không? | `option.selected`; đọc thêm `select.value`, `selectedOptions` | Không chứng minh toàn bộ lựa chọn đã được chấp nhận hoặc option có tham gia dữ liệu biểu mẫu. |
| Control có thuộc diện bị vô hiệu hóa không? | Property `disabled` để đặt cờ riêng; `matches(":disabled")` để kiểm tra trạng thái áp dụng | `.disabled === false` trên một input chưa đủ nếu một fieldset tổ tiên đang bị vô hiệu hóa. |
| Vùng còn liên quan để trình bày không? | `element.hidden` trong cách dùng thông thường | Không xác nhận control con bị vô hiệu hóa, giá trị bị xóa hay tác vụ JavaScript đã dừng. |

Trước một yêu cầu như “tắt phần nâng cao”, cần hỏi **tắt cái gì**. Nếu người học không chọn học phần mở rộng, ứng dụng có thể vừa không trình bày phần đó, vừa loại control của nó khỏi dữ liệu form. Đó là hai quyết định được phối hợp, không phải hai cách viết cho cùng một quyết định.

Ba thuộc tính nội dung `checked`, `selected` và `disabled` dùng quy tắc Boolean HTML: sự hiện diện mới là điểm quyết định, không phải chuỗi `"true"` hoặc `"false"`. Ví dụ `disabled="false"` vẫn có thuộc tính `disabled`. Với trạng thái hiện hành, dùng property nhận Boolean giúp ý định rõ hơn:

```js
checkbox.checked = false;
button.disabled = false;
```

Không viết `checkbox.checked = "false"`. Chuỗi không rỗng bị chuyển thành `true` khi gán vào property Boolean. Quy tắc của `hidden` cần được đọc riêng vì thuộc tính này còn có trạng thái `until-found`; đừng gom cả bốn vào một hàm “set Boolean attribute” mà chưa phân loại.

### Luồng đồng bộ của form trong bài

```mermaid
flowchart TD
    Edit["Thao tác người dùng hoặc cấu hình bằng mã"] --> Current["Đọc checked và selected hiện hành"]
    Current --> Applicable{"Nhóm bổ sung có áp dụng?"}
    Applicable -->|Không| Off["Ẩn fieldset và vô hiệu hóa nhóm"]
    Applicable -->|Có| On["Hiện nhóm; tính riêng cờ email"]
    Off --> Snapshot["Kết xuất snapshot hiện hành"]
    On --> Snapshot
    Snapshot --> Submit["Người học yêu cầu xem dữ liệu"]
    Submit --> Valid{"Control đang áp dụng và model hợp lệ?"}
    Valid -->|Không| Error["Giữ dữ liệu nhập; thông báo cần sửa"]
    Valid -->|Có| Output["Tạo model và entry list tại trang"]
    Reset["Reset không bị hủy đã hoàn tất"] --> Current
```

Sơ đồ mô tả chính sách của ví dụ, không phải một thuật toán gửi form lên máy chủ. Nhóm bị tắt vẫn giữ các giá trị con, nhưng cả model và cơ chế dựng entries đều phải diễn đạt rằng nhóm ấy chưa áp dụng.

## 2. checked: trạng thái hiện hành khác mốc mặc định

### Đọc điều đang được người học chọn

Với một checkbox đã tìm đúng trong form:

```js
const checkbox = document.querySelector("#practice");
if (!(checkbox instanceof HTMLInputElement) || checkbox.type !== "checkbox") {
  throw new Error("Cần checkbox #practice");
}
console.log(checkbox.checked);
```

`checked` là trạng thái hiện hành. `defaultChecked` phản chiếu attribute `checked`, đóng vai trò mốc mặc định. Sau thao tác người dùng hoặc gán trạng thái bằng mã, hai giá trị có thể khác nhau. Khi đang xử lý một lượt cấu hình, đọc `.checked`; không dùng `hasAttribute("checked")` để quyết định người học vừa bỏ đánh dấu hay chưa.

Trên một checkbox thử nghiệm ban đầu có `checked`, thực hiện trong Console:

```js
checkbox.checked = false;
console.table({
  checked: checkbox.checked,
  defaultChecked: checkbox.defaultChecked,
  attributePresent: checkbox.hasAttribute("checked")
});
```

Kết quả hiện hành là `false`, nhưng mốc mặc định và sự hiện diện của attribute vẫn là `true`. Gán `defaultChecked` chỉ khi tính năng có chủ đích đổi mốc reset, không phải mỗi lần người học bấm. Các cờ nội bộ liên kết mặc định với hiện hành khiến việc dùng attribute như lệnh cập nhật hiện hành không đáng tin trong mọi thời điểm.

### value không phải cờ đánh dấu

Checkbox có `name="practice" value="yes"` sẽ đóng góp giá trị đó khi được chọn và đáp ứng các điều kiện dựng dữ liệu form. Bỏ đánh dấu thường có nghĩa **không có entry mang name này**, không có nghĩa gửi chuỗi `"false"`. Nếu model API cần một Boolean, chuyển trạng thái thành Boolean trong model của ứng dụng; đừng chờ FormData tự tạo cả hai nhánh true/false.

Radio cũng dùng `.checked`, nhưng chọn một radio trong cùng nhóm có thể làm radio khác mất chọn. Trên form có hai radio cùng name `pace`, thao tác này biểu đạt lựa chọn hiện hành:

```js
const intensive = document.querySelector('input[name="pace"][value="intensive"]');
if (!(intensive instanceof HTMLInputElement) || intensive.type !== "radio") {
  throw new Error("Thiếu radio intensive");
}
intensive.checked = true;
```

Không cần tự đặt tất cả thành `false` rồi mới đặt một radio thành `true` nếu đã dùng đúng nhóm HTML. Ngược lại, đừng vô tình dùng chung `name` cho hai nhóm mà tính năng mong muốn độc lập. Kiểm tra form sở hữu và cây liên quan khi chẩn đoán nhóm radio.

### indeterminate là một trục riêng

Một checkbox tổng có thể diễn đạt “một phần đã chọn” bằng `indeterminate`. Nó không phải một giá trị thứ ba của `.checked` và không thay cho model các mục con:

```js
const total = 3;
const selectedCount = 1;
checkbox.checked = selectedCount === total;
checkbox.indeterminate = selectedCount > 0 && selectedCount < total;
```

Đây là dữ kiện mô phỏng, không phải phép đếm DOM. Trong sản phẩm, tính lại hai property từ các mục con mà tính năng sở hữu sau mỗi lượt đổi. Nếu vẫn đặt `checked = true`, việc hiện dấu trung gian không tự làm checkbox mất checkedness khi dựng dữ liệu biểu mẫu. Không dùng ảnh chụp dấu tick thay cho kiểm tra `.checked` và tập entry.

Gán property không tự phát một lượt `input` hoặc `change` tương đương thao tác người dùng. Nếu ứng dụng cần cập nhật phần phụ thuộc sau khi thay bằng mã, gọi hàm đồng bộ rõ ràng. Không tạo sự kiện giả chỉ để che việc chưa có nơi sở hữu cập nhật trạng thái.

## 3. selected: chọn option theo hợp đồng của select

`selected` thuộc về `option`, không phải cờ Boolean chung của `select`. Với select một lựa chọn, thường đặt giá trị của select để chọn một mã đã biết:

```js
const pace = document.querySelector("#pace");
if (!(pace instanceof HTMLSelectElement)) {
  throw new Error("Thiếu select #pace");
}
const targetValue = "intensive";
if (!Array.from(pace.options).some(option => option.value === targetValue)) {
  throw new Error("Không có lựa chọn intensive");
}
pace.value = targetValue;
```

Kiểm tra trước giúp phân biệt “chọn một mã hợp lệ” với “gán mã không tồn tại rồi tình cờ không còn lựa chọn”. Một select một lựa chọn có quy tắc điều hòa selectedness của các option. Không mô hình hóa nó như mảng checkbox tùy ý mà cho rằng mọi phép gán độc lập giữ nguyên.

Với select nhiều lựa chọn, lấy đầy đủ các option hiện được chọn:

```js
const topics = document.querySelector("#topics");
if (!(topics instanceof HTMLSelectElement) || !topics.multiple) {
  throw new Error("Cần select multiple #topics");
}
const values = Array.from(topics.selectedOptions, option => option.value);
console.log(values);
```

`.value` chỉ trả một giá trị theo hợp đồng của select, không thay cho toàn bộ nhóm trong chế độ nhiều lựa chọn. Tập `selectedOptions` có thể tiếp tục thay đổi; mảng chuỗi vừa tạo là dữ kiện tại mốc đọc, dễ dùng cho kiểm tra và báo cáo.

Khi gán một nhóm chọn mới, chốt nhóm đích trước rồi duyệt `options`, không duyệt và sửa chính nhóm selectedOptions đang co giãn:

```js
const wanted = new Set(["events", "forms"]);
for (const option of topics.options) {
  option.selected = wanted.has(option.value);
}
```

Ở đây danh sách option không bị thêm hoặc tháo trong vòng lặp. Nếu nguồn cấu hình là dữ liệu ngoài, cần kiểm tra các mã đích theo tập mã mà tính năng cho phép trước khi ghi. Không âm thầm bỏ một mã sai rồi công bố “đã áp dụng đủ cấu hình”.

`defaultSelected` phản chiếu attribute `selected`; `.selected` là hiện hành. Tách hai lớp này tương tự checked/defaultChecked. Ngoài ra, một option được chọn có thể nằm trong nhóm bị vô hiệu hóa. Snapshot lựa chọn và entry thực của form cần được đối chiếu riêng; không mặc định mọi option trong `selectedOptions` sẽ trở thành dữ liệu gửi.

## 4. disabled: quyền tương tác không chỉ nằm trên chính node

Đặt property khi cần thay cờ của một control:

```js
const submit = document.querySelector("#preview");
if (!(submit instanceof HTMLButtonElement)) {
  throw new Error("Thiếu nút xem dữ liệu");
}
submit.disabled = true;
submit.disabled = false;
```

Property trên một input phản ánh cờ riêng của chính nó. Với các control được vô hiệu hóa do fieldset, phép kiểm tra nên biểu đạt trạng thái áp dụng:

```js
const form = document.querySelector("#session-form");
const input = form?.querySelector('input[name="reminder"]');
if (!(input instanceof HTMLInputElement)) {
  throw new Error("Thiếu input reminder trong form");
}
console.table({
  ownDisabled: input.disabled,
  effectivelyDisabled: input.matches(":disabled"),
  willValidate: input.willValidate
});
```

Một fieldset có `disabled` ảnh hưởng các control hậu duệ theo quy tắc HTML; vùng hậu duệ của **legend con đầu tiên** là ngoại lệ quan trọng. Vì vậy trong demo bên dưới, legend chỉ có chữ, còn checkbox mở nhóm nằm ngoài fieldset. Người học luôn có chỗ bật lại nhóm mà không trông chờ một control đang bị khóa tự hoạt động.

Disabled không xóa value, checkedness hay danh tính node. Mã JavaScript vẫn có thể đọc và đổi những giá trị ấy. Việc mở lại một fieldset không đồng nghĩa đã có một cấu hình mới hoặc đã xác thực dữ liệu. Đừng dùng disabled như điều kiện cấp quyền phía máy chủ: nó là trạng thái giao diện của control được trình duyệt hỗ trợ, không phải bằng chứng ủy quyền.

Trong cơ chế form gốc, control bị vô hiệu hóa không tham gia constraint validation và bị bỏ qua khi dựng entry list. Nếu dùng `readonly` trên loại control có hỗ trợ, hành vi khác: người dùng không sửa theo đường tương tác đó nhưng giá trị vẫn có thể tham gia dữ liệu. Checkbox và select không có cơ chế readonly tương đương input text; không gán một property tùy ý rồi mong có hành vi gốc.

`aria-disabled="true"` cũng không tự tạo hành vi disabled gốc cho một button hoặc div. Khi dùng control HTML sẵn có, ưu tiên đúng property gốc. Nếu thiết kế thực sự cần một điều khiển tùy chỉnh vẫn giữ trong thứ tự focus, đó là một hợp đồng bàn phím, ngữ nghĩa và hành vi riêng, không thuộc bài thử này.

## 5. hidden: thay sự liên quan của vùng, không tự loại dữ liệu

Với cách dùng thông thường:

```js
const panel = document.querySelector("#extra-fields");
if (!(panel instanceof HTMLFieldSetElement)) {
  throw new Error("Thiếu fieldset mở rộng");
}
panel.hidden = true;
panel.hidden = false;
```

`hidden="false"` không diễn đạt “hiện”: chuỗi đó không phải từ khóa mở vùng. Muốn hiện bằng mã, đặt `.hidden = false` hoặc bỏ attribute theo đúng mục đích. `hidden="until-found"` là chế độ riêng để nội dung có thể được phát hiện và bộc lộ qua các cơ chế tìm trong trang hoặc điều hướng fragment ở môi trường hỗ trợ. Không dùng nó cho một nhánh biểu mẫu đang không áp dụng vì chính hành vi tự bộc lộ có thể trái ý định nghiệp vụ.

Không dùng `Boolean(panel.hidden)` để thay cho phép đo “người học đang nhìn thấy vùng”. Một tổ tiên có thể ẩn, CSS có thể thay cách trình bày, hoặc panel nằm ngoài viewport. Các khai báo CSS cũng có thể làm tác dụng hidden không như dự kiến; cần kiểm thử cách trình bày thực tế. Trong demo ta dành một quy tắc cho trạng thái hidden thông thường, không tái dùng nó để đánh giá chế độ until-found.

Khi một vùng không còn áp dụng, các control bên trong **không tự bị vô hiệu hóa chỉ vì hidden**. Chúng vẫn tồn tại và có thể tham gia dữ liệu form theo các điều kiện của chúng. Vì vậy chính sách của ví dụ là:

```js
const applicable = true; // Dữ kiện minh họa của ứng dụng.
panel.hidden = !applicable;
panel.disabled = !applicable;
```

Hai phép gán giữ riêng hai ý nghĩa. Dữ liệu con được giữ trong phiên để người học có thể bật lại; việc không dùng nó lúc nhóm bị tắt được thực hiện qua disabled và model của ứng dụng. Nếu yêu cầu là xóa dữ liệu ngay khi đóng nhóm, cần thêm một quyết định xóa rõ ràng. Không coi hidden là một thao tác hủy timer, gỡ listener, ngừng Fetch hoặc xóa thông tin nhạy cảm.

Trước khi ẩn một vùng đang có focus, hãy chọn nơi focus hợp lý còn hiện, ví dụ control dùng để bật/tắt vùng. Trong demo, thao tác tắt do checkbox bên ngoài thực hiện nên điểm điều khiển vẫn tồn tại. Dùng bàn phím kiểm thử thêm; giá trị `.hidden` không tự chứng minh toàn bộ trải nghiệm focus đúng.

## 6. Sản phẩm mẫu: cấu hình phiên học và xem entry thực của form

### Dữ kiện và đầu ra mong đợi

Tạo hai tệp dưới đây trong một thư mục thử nghiệm riêng, phục vụ qua máy chủ HTTP tĩnh của môi trường học tập. Không cần thư viện và không gửi yêu cầu mạng. Dữ liệu chỉ sống trong tab hiện tại.

Cấu hình ban đầu: nhịp học `steady`, chưa mở học phần bổ sung, chưa xác nhận điều kiện. Trong phần bổ sung, ta giữ sẵn DOM và Biểu mẫu được chọn; bài thực hành được đánh dấu, còn nhắc ôn chưa bật. Những giá trị đó chỉ tham gia model khi phần bổ sung áp dụng. Email thử nghiệm dùng miền `.test`, không phải địa chỉ cần gửi thư.

Đầu ra có hai vùng: snapshot hiện hành cập nhật khi sửa, và bản model/entries được tạo khi bấm “Xem dữ liệu”. Cả hai chỉ là báo cáo trong trang; không có bước lưu máy chủ.

### Tệp index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trạng thái cấu hình phiên học</title>
  <style>
    body { max-width: 52rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.55 system-ui, sans-serif; }
    fieldset { margin: 1rem 0; }
    label { display: block; margin: .6rem 0; }
    fieldset[hidden] { display: none; }
    select, input, button { font: inherit; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      padding: 1rem; background: #f1f4f8; }
    button { margin: .3rem; }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <h1>Cấu hình phiên học</h1>
  <p>Chỉ xem dữ liệu tại trang này, không lưu hoặc gửi ra ngoài.</p>
  <form id="session-form" novalidate>
    <label for="pace">Nhịp học</label>
    <select id="pace" name="pace" required>
      <option value="steady" selected>Đều đặn</option>
      <option value="intensive">Tập trung</option>
    </select>

    <label><input id="extras" name="extras" type="checkbox" value="yes">
      Thêm học phần bổ sung</label>

    <fieldset id="extra-fields" hidden disabled>
      <legend>Học phần bổ sung đang áp dụng</legend>
      <label for="topics">Chủ đề: có thể chọn nhiều mục</label>
      <select id="topics" name="topic" multiple size="3" required>
        <option value="dom" selected>DOM</option>
        <option value="events">Sự kiện</option>
        <option value="forms" selected>Biểu mẫu</option>
      </select>
      <label><input id="practice" name="practice" type="checkbox"
        value="yes" checked> Kèm bài thực hành</label>
      <label><input id="reminder" name="reminder" type="checkbox"
        value="yes"> Nhắc ôn bằng email trong bản cấu hình</label>
      <label for="email">Email thử nghiệm khi bật nhắc ôn</label>
      <input id="email" name="email" type="email" required disabled>
      <p>Demo không gửi email. Tắt nhóm giữ lại giá trị đã nhập trong phiên.</p>
    </fieldset>

    <label><input id="agree" name="agree" type="checkbox" value="yes" required>
      Tôi đã kiểm tra cấu hình trước khi xem dữ liệu</label>
    <button id="preview" type="submit">Xem dữ liệu</button>
    <button id="fill-demo" type="button">Áp dụng ví dụ bằng mã</button>
    <button type="reset">Khôi phục mặc định</button>
  </form>

  <p id="status" role="status">Đang khởi tạo.</p>
  <h2>Snapshot hiện hành</h2>
  <pre id="snapshot"></pre>
  <h2>Bản dữ liệu đã yêu cầu</h2>
  <pre id="result">Chưa có bản dữ liệu.</pre>
</body>
</html>
```

### Tệp app.js

```js
"use strict";

function mountSessionForm(doc) {
  const view = doc.defaultView;
  if (!view) throw new Error("Tài liệu không có Window để mount");

  const refs = Object.fromEntries([
    "session-form", "pace", "extras", "extra-fields", "topics", "practice",
    "reminder", "email", "agree", "preview", "fill-demo", "status",
    "snapshot", "result"
  ].map(id => [id, doc.getElementById(id)]));
  if (Object.values(refs).some(node => !node)) {
    throw new Error("Thiếu phần tử bắt buộc trong cấu hình phiên học");
  }

  const form = refs["session-form"];
  const extrasFields = refs["extra-fields"];
  const fillDemo = refs["fill-demo"];
  if (!(form instanceof view.HTMLFormElement) ||
      !(extrasFields instanceof view.HTMLFieldSetElement) ||
      !(refs.pace instanceof view.HTMLSelectElement) ||
      !(refs.topics instanceof view.HTMLSelectElement) || !refs.topics.multiple ||
      !(fillDemo instanceof view.HTMLButtonElement)) {
    throw new Error("Sai loại phần tử của cấu hình phiên học");
  }
  for (const id of ["extras", "practice", "reminder", "agree"]) {
    if (!(refs[id] instanceof view.HTMLInputElement) ||
        refs[id].type !== "checkbox" || refs[id].form !== form) {
      throw new Error(`Cần checkbox ${id} thuộc đúng form`);
    }
  }
  if (!(refs.email instanceof view.HTMLInputElement) ||
      refs.email.type !== "email" || refs.email.form !== form ||
      refs.pace.form !== form || refs.topics.form !== form) {
    throw new Error("Sai hợp đồng các control của form");
  }

  const allowedPaces = new Set(["steady", "intensive"]);
  const allowedTopics = new Set(["dom", "events", "forms"]);
  let disposed = false;
  let resetTask = null;

  function syncAvailability() {
    const useExtras = refs.extras.checked;
    if (!useExtras && extrasFields.contains(doc.activeElement)) {
      refs.extras.focus();
    }
    extrasFields.hidden = !useExtras;
    extrasFields.disabled = !useExtras;
    refs.email.disabled = !useExtras || !refs.reminder.checked;
  }

  function selectedTopics() {
    return Array.from(refs.topics.selectedOptions, option => option.value);
  }

  function renderSnapshot() {
    refs.snapshot.textContent = JSON.stringify({
      pace: refs.pace.value,
      extraGroup: {
        checked: refs.extras.checked,
        defaultChecked: refs.extras.defaultChecked,
        hidden: extrasFields.hidden,
        disabled: extrasFields.disabled
      },
      topicsCurrent: selectedTopics(),
      practiceChecked: refs.practice.checked,
      reminderChecked: refs.reminder.checked,
      emailOwnDisabled: refs.email.disabled,
      emailEffectiveDisabled: refs.email.matches(":disabled"),
      emailWillValidate: refs.email.willValidate,
      agreed: refs.agree.checked
    }, null, 2);
  }

  function refresh(message) {
    if (disposed) return;
    syncAvailability();
    renderSnapshot();
    refs.result.textContent = "Chưa tạo bản dữ liệu cho trạng thái hiện tại.";
    refs.status.textContent = message;
  }

  function readModel() {
    const pace = refs.pace.value;
    if (!allowedPaces.has(pace)) throw new Error("Nhịp học không hợp lệ");
    if (!refs.agree.checked) throw new Error("Cần xác nhận đã kiểm tra");

    let extras = null;
    if (refs.extras.checked) {
      const topics = selectedTopics();
      if (topics.length === 0 || new Set(topics).size !== topics.length ||
          topics.some(value => !allowedTopics.has(value))) {
        throw new Error("Chọn ít nhất một chủ đề hợp lệ, không trùng mã");
      }
      extras = {
        topics,
        practice: refs.practice.checked,
        reminder: refs.reminder.checked,
        email: refs.reminder.checked ? refs.email.value : null
      };
    }
    return { pace, extras };
  }

  function onEdit() {
    refresh("Cấu hình đã đổi; bấm Xem dữ liệu để kiểm tra bản mới.");
  }

  function onSubmit(event) {
    event.preventDefault();
    if (disposed) return;
    syncAvailability();
    renderSnapshot();
    refs.result.textContent = "Chưa tạo được bản dữ liệu của lượt này.";
    if (!form.reportValidity()) {
      refs.status.textContent = "Kiểm tra các trường đang áp dụng.";
      return;
    }
    try {
      const model = readModel();
      const entries = Array.from(new view.FormData(form).entries());
      refs.result.textContent = JSON.stringify({ model, entries }, null, 2);
      refs.status.textContent = "Đã tạo bản xem tại trang; chưa lưu hay gửi.";
    } catch (error) {
      refs.status.textContent = error instanceof Error ? error.message : "Lỗi cấu hình";
    }
  }

  function onFillDemo() {
    refs.pace.value = "intensive";
    refs.extras.checked = true;
    for (const option of refs.topics.options) {
      option.selected = option.value === "events";
    }
    refs.practice.checked = false;
    refs.reminder.checked = true;
    refs.email.value = "learner@example.test";
    refs.agree.checked = true;
    refresh("Đã áp dụng ví dụ bằng property; chưa tạo bản dữ liệu.");
  }

  function onReset(event) {
    if (resetTask !== null) view.clearTimeout(resetTask);
    resetTask = view.setTimeout(() => {
      resetTask = null;
      if (!disposed && !event.defaultPrevented) {
        refresh("Đã khôi phục các mặc định và tính lại trạng thái phụ thuộc.");
      }
    }, 0);
  }

  form.addEventListener("input", onEdit);
  form.addEventListener("change", onEdit);
  form.addEventListener("submit", onSubmit);
  form.addEventListener("reset", onReset);
  fillDemo.addEventListener("click", onFillDemo);
  refresh("Chọn cấu hình và xác nhận trước khi xem dữ liệu.");

  return {
    dispose() {
      disposed = true;
      if (resetTask !== null) view.clearTimeout(resetTask);
      resetTask = null;
      form.removeEventListener("input", onEdit);
      form.removeEventListener("change", onEdit);
      form.removeEventListener("submit", onSubmit);
      form.removeEventListener("reset", onReset);
      fillDemo.removeEventListener("click", onFillDemo);
    }
  };
}

mountSessionForm(document);
```

### Kiểm chứng lượt chạy đầu-cuối

Mở Console và Snapshot sau khi trang tải. `topicsCurrent` là `dom`, `forms`, nhưng nhóm có `hidden: true` và `disabled: true`. Điều đó không mâu thuẫn: đang giữ lựa chọn con để có thể bật lại, không dùng chúng trong phiên hiện hành.

Đánh dấu xác nhận rồi bấm Xem dữ liệu khi phần bổ sung còn tắt. Model có `extras: null`; entries gồm `pace` và `agree`, không có `topic`, `practice`, `reminder`, `email`. Checkbox extras không chọn nên bản thân nó cũng không tạo entry. Model Boolean/null và entry name–value phục vụ hai hợp đồng khác nhau.

Bật phần bổ sung. Fieldset hiện và mở tương tác; `email` vẫn bị vô hiệu hóa vì chưa chọn nhắc ôn. Bấm xem: có hai entry cùng tên `topic`, một entry practice, nhưng chưa có email. **Không chuyển entries thành `Object.fromEntries()` rồi coi đó là đủ tất cả dữ liệu:** các tên trùng sẽ không còn được giữ như danh sách hai lựa chọn.

Bật nhắc ôn, để email rỗng rồi bấm xem. Lượt tạo dữ liệu phải bị chặn bởi kiểm tra hợp lệ và có thông báo yêu cầu kiểm tra. Nhập `learner@example.test`, xem lại để nhận model và entries mới. Không có thư nào được gửi.

Bấm Áp dụng ví dụ bằng mã. Snapshot phải đổi ngay dù các property gán không tự phát change: handler gọi refresh một cách tường minh. Khi xem dữ liệu, chỉ `events` được chọn, practice là false và không có entry practice; reminder và email có mặt.

Cuối cùng bấm Khôi phục mặc định. Chờ lượt sự kiện kết thúc, snapshot trở về nhịp steady, nhóm bổ sung tắt và chưa xác nhận. Trạng thái hidden/disabled không được coi là tự reset theo cùng quy tắc checked/selected: refresh chủ động tính lại chúng từ checkbox extras/reminder sau khi form reset các control. Sự kiện reset được phát trước bước reset các control. Demo lên một task bằng setTimeout với thời gian tối thiểu 0 để đọc lại sau lượt thuật toán đồng bộ; không dùng microtask như một bảo đảm rằng mọi default action đã xong. Callback kiểm tra defaultPrevented và disposed trước khi ghi. Con số 0 không hứa chạy đúng sau 0 ms hay là phép đo thời gian của reset; nó chọn một lượt task sau, không trì hoãn vài trăm ms để đoán trạng thái.

### Vì sao chọn thiết kế này?

- **Một nơi tính trạng thái phụ thuộc:** `syncAvailability()` được gọi cả sau thao tác người dùng, thao tác bằng mã và reset. Không cần giữ thêm một Boolean ngoài DOM mà có thể lệch với checkedness.
- **Giữ lựa chọn không có nghĩa đang dùng lựa chọn:** fieldset tắt không bị xóa node hoặc xóa giá trị; model và entry list thể hiện rõ chính sách không áp dụng nhóm trong lượt đó.
- **Mã dữ liệu được kiểm tra riêng:** nhịp và chủ đề phải thuộc tập mã cho phép. HTML validation hỗ trợ required/email, không thay cho mọi quy tắc model.
- **Giữ đủ thông tin nhiều lựa chọn:** dùng mảng chuỗi và mảng entries, không biến nhiều entry cùng name thành một giá trị cuối.
- **Báo cáo không giả làm lưu trữ:** mọi kết quả đi qua textContent và chỉ tồn tại trong tab. Không gọi bản xem là cấu hình đã được máy chủ chấp nhận.

Nhánh biên nên thử trong bản sao: mở phần bổ sung, bỏ chọn cả ba chủ đề và xác nhận rồi bấm xem. Select required đang áp dụng nên bản mới không được tạo. Tắt phần bổ sung và thử lại: nhóm bị vô hiệu hóa, nên việc không có chủ đề không còn là lỗi của phiên hiện tại. Không tự chọn hộ một chủ đề chỉ để làm biến mất lỗi.

Một nhánh cấu trúc khác: đổi `id="snapshot"` trong HTML rồi tải lại bản sao. Mã phải báo thiếu phần tử và dừng trước khi đăng ký listener. Thêm hidden hoặc disabled vào một node khác không sửa được hợp đồng bị thiếu. Khôi phục file gốc trước lượt kiểm thử tiếp theo.

Demo giả định một lần mount cho tài liệu mẫu và không có mã khác thay cấu trúc/control hoặc tự quản cùng các cờ phụ thuộc. Nếu nhúng vào ứng dụng thay vùng thường xuyên, nơi quản lý gọi dispose trước khi tháo hoặc mount lại. Bài này chưa xử lý lưu từ xa, hủy tác vụ mạng hay đồng bộ nhiều tab.

## Lỗi thường gặp và cách sửa

Khi có báo lỗi “tick đã bỏ nhưng dữ liệu vẫn còn”, chốt control, form sở hữu và cùng một lượt đọc trước khi sửa. Mỗi hàng tách cách làm sai khỏi hệ quả và phép kiểm chứng; dùng fixture sạch, không sửa ngẫu nhiên cờ form để chữa lỗi CSS.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Đọc `hasAttribute("checked")` để tạo model sau khi người học bỏ dấu. | Attribute giữ mốc mặc định; model có thể ghi true dù checkedness hiện hành là false. | Đọc `.checked` tại lượt xem; đối chiếu `.defaultChecked` riêng và xác nhận checkbox bỏ chọn không tạo entry. |
| Gán `.checked` hoặc `.selected` rồi chờ panel tự cập nhật qua change. | Phép gán không tự phát sự kiện tương tác; snapshot và trạng thái phụ thuộc vẫn là lượt cũ. | Gọi hàm refresh sau phép gán bằng mã; thử nút áp dụng ví dụ và xem snapshot đổi trước lần submit. |
| Liên tục đặt `email.disabled = false` vì email vẫn không dùng được. | Fieldset tổ tiên có thể đang disabled; cờ riêng không xóa trạng thái bị vô hiệu hóa do nhóm. | Chụp `.disabled`, `matches(":disabled")` và `.willValidate`; chỉ mở nhóm khi chính sách của extras cho phép. |
| Chỉ đặt hidden rồi coi mọi control con đã ra khỏi dữ liệu. | Ẩn không tự vô hiệu hóa control có name; entry và validation có thể vẫn dùng dữ liệu không còn áp dụng. | Tách cờ hiển thị khỏi cờ tham gia dữ liệu; trong demo đồng bộ cả hidden và disabled rồi kiểm tra FormData ở hai nhánh. |
| Dùng `.value` hoặc `Object.fromEntries(entries)` làm toàn bộ kết quả của select multiple. | Một giá trị hoặc một property không giữ mọi entry cùng name; một chủ đề đang chọn bị mất trong báo cáo. | Dùng mảng selectedOptions cho model và `getAll("topic")` hoặc entry list cho dữ liệu; xác nhận đủ dom/forms ban đầu khi nhóm mở. |
| Render ngay trong reset listener hoặc mặc định một microtask luôn chạy sau toàn bộ reset. | Sự kiện reset được phát trước bước reset các control; callback hoặc microtask có thể quan sát cờ cũ và cả lượt reset có thể bị hủy. | Lên một task sau lượt đồng bộ, kiểm tra `defaultPrevented` và vòng đời trước khi refresh; thử reset được phép và bị hủy riêng. |
| Suy `.hidden === false` nghĩa là phần tử đang nhìn thấy và nhận focus đúng. | Tổ tiên, CSS hoặc bố cục còn chi phối hiển thị; cờ form không phải phép đo mọi lớp giao diện. | Đọc computed style và tổ tiên, thử bàn phím trên trang; khi ẩn vùng đang có focus, chuyển về điều khiển bật/tắt còn hiện. |

Một snapshot JSON chứa primitive dễ đối chiếu hơn việc mở node trong Console sau khi nó đã đổi. Với disabled, chụp cả cờ riêng và trạng thái áp dụng; với select, ghi chế độ một/nhiều lựa chọn và danh sách mã. Nếu thử một mã option không có trong tập cho phép, gọi đó là dữ kiện kiểm thử sai, không kết luận trình duyệt làm mất dữ liệu.

## Bài thực hành

Mỗi bài dùng form hoặc bản sao mới, không cộng dồn lượt thay đổi từ bài trước. Đầu vào dưới đây là dữ liệu học tập; nộp bảng giá trị và entry list trước khi mở gợi ý. Không cần gửi form, email hay dữ liệu thiết bị.

1. **Checkbox hiện hành và mặc định.** Tạo form mới chỉ có `<input type="checkbox" name="practice" value="yes" checked>`. Gán `.checked = false`. Nộp checked, defaultChecked, sự hiện diện của attribute checked và toàn bộ FormData entries. Giải thích vì sao không có chuỗi `"false"` được tạo tự động.
2. **Select nhiều lựa chọn.** Form mới chứa select multiple có `name="topic"` với mã a, b, c; a và c có attribute selected. Không option nào disabled. Dùng vòng duyệt options để chỉ chọn b. Nộp `.value`, mảng selectedOptions, `getAll("topic")`; reset form không bị hủy rồi nộp ba kết quả sau khi reset hoàn tất.
3. **Cờ riêng và trạng thái nhóm.** Form mới chỉ chứa fieldset disabled, legend đầu chỉ có chữ, và input text con có `name="note" value="DOM" required`, không có disabled riêng. Nộp `.disabled`, `matches(":disabled")`, `.willValidate` và entries trước/sau khi đặt fieldset.disabled thành false. Không di chuyển input vào legend.
4. **Chính sách nhóm mở rộng.** Từ demo sạch, bật extras và reminder, giữ hai chủ đề dom/forms, nhập `learner@example.test`, đánh dấu agree rồi xem dữ liệu. Tắt extras, xem lại, sau đó bật extras và xem lần nữa. Nộp model extras và các entry topic/email ở ba mốc, cùng kết luận có hay không thao tác lưu từ xa.
5. **Reset bị hủy và cleanup.** Từ cấu hình do nút áp dụng ví dụ tạo ra, thêm một reset listener chỉ gọi `preventDefault()`. Bấm reset và chờ task báo cáo. Nộp pace, extras.checked, trạng thái nhóm và kết luận về thông báo “đã khôi phục”. Trong test harness riêng, lên lịch reset rồi gọi dispose trước khi task chạy; chỉ rõ các cập nhật nào không được phép xảy ra.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Kết quả lần lượt false, true, true và mảng entries rỗng. Gán checked làm đổi trạng thái hiện hành, không sửa attribute mặc định. Checkbox không chọn bị bỏ qua khi dựng entry list, nên Boolean false nếu API cần phải do model của ứng dụng tạo.
2. Trước reset, value là b, selectedOptions là `["b"]` và getAll cũng là `["b"]`. Sau reset không bị hủy, value là a, còn hai mảng là `["a", "c"]` theo thứ tự option trong cây. Mốc mặc định nằm ở các option; phép gán selected để chọn b không tự thay các attribute selected.
3. Khi fieldset tắt: own disabled false, matches true, willValidate false và entries rỗng. Khi mở: own disabled vẫn false, matches false, willValidate true và entries là `[["note", "DOM"]]`. Required được đáp ứng bởi DOM; cờ nhóm chi phối khả năng tham gia mà không xóa value.
4. Mốc đầu: extras chứa topics `["dom", "forms"]`, practice true, reminder true và email đã nhập; hai entry topic và một email có mặt. Khi tắt, model extras là null và không có topic/email; trạng thái con vẫn giữ trong DOM. Khi bật lại, các giá trị cũ trở lại model và entries sau xác thực. Không có bước lưu hay gửi vì demo chỉ dựng báo cáo trong tab.
5. Reset bị hủy giữ intensive, extras true và nhóm đang mở; task kiểm tra defaultPrevented rồi không refresh hoặc báo đã khôi phục. Trong harness cleanup, dispose hủy task đang chờ và bỏ listener; nếu callback đã được lấy ra để mô phỏng, guard disposed vẫn không cho ghi snapshot, result hay status. Sự kiện bị hủy không phải một lượt reset thành công.

</details>

## Câu hỏi tự kiểm tra

1. Checkbox tổng vừa có checked true vừa có indeterminate true. Trạng thái trung gian có tự loại entry checkbox khỏi FormData không? Vì sao?
2. Khi hai radio cùng nhóm đang nối vào cùng form, gán checked true cho radio thứ hai khác gì việc đổi defaultChecked của nó?
3. Một option nằm trong optgroup disabled vẫn có selected true. Selectedness đó đã đủ chứng minh option trở thành entry chưa?
4. Fieldset disabled có một control trong legend con đầu tiên và một control ngoài legend. Vì sao không được xem mọi hậu duệ như có cùng trạng thái áp dụng?
5. Bản `new FormData(form)` đã tạo được có tự đổi khi người học sửa form sau đó không? Cần làm gì để báo cáo chính lượt mới?
6. `hidden`, `disabled` và `aria-disabled` có thay thế cho xác thực hoặc quyền trên máy chủ không? Nêu ranh giới của chúng trong ứng dụng thực.

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Không. Indeterminate thể hiện trạng thái trình bày riêng; checkedness vẫn true. Nếu các điều kiện khác như name và enabled đều đạt, checkbox vẫn đóng góp entry theo checkedness. Model các mục con phải được tính riêng.
2. Checked true chọn hiện hành trong nhóm và có thể làm radio khác mất chọn. DefaultChecked phản chiếu mốc mặc định; tác động lên hiện hành còn phụ thuộc trạng thái nội bộ. Chọn cấu hình đang dùng bằng checked, đổi default chỉ khi chủ đích đổi mốc reset.
3. Chưa. Khi dựng dữ liệu select, các option được chọn nhưng disabled bị bỏ qua. Vì vậy mảng selectedOptions mô tả lựa chọn, còn entry list phải kiểm tra thêm trạng thái áp dụng theo hợp đồng form.
4. Quy tắc fieldset chừa ngoại lệ cho control thuộc legend con đầu tiên. Với fixture không có nhóm vô hiệu hóa nào khác, control trong legend có thể còn hoạt động trong khi control còn lại bị ảnh hưởng. Demo đặt checkbox mở nhóm ở ngoài fieldset để ý định rõ ràng.
5. Không. FormData là tập entries đã được dựng, không phải một góc nhìn sống tự truy vấn lại DOM. Tạo một instance mới tại lượt xem cần dùng và vẫn giữ đầy đủ nhiều entry cùng tên.
6. Không. Hidden quản lý cách nội dung được trình bày; disabled là trạng thái control; ARIA mô tả ngữ nghĩa nhưng không tự cung cấp mọi hành vi. Dữ liệu hoặc yêu cầu gửi tới máy chủ vẫn cần xác thực và kiểm tra quyền độc lập, không dựa vào các cờ mà client có thể thay.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phép đọc checked/selected lấy trạng thái hiện hành, không lấy attribute mặc định thay cho tương tác.
- [ ] Nhóm chọn nhiều được giữ thành mảng mã đầy đủ theo thứ tự đã quy định.
- [ ] Cờ riêng disabled và trạng thái áp dụng do fieldset được kiểm tra riêng.
- [ ] Nhóm không áp dụng vừa được ẩn vừa bị loại khỏi model/entries theo chính sách đã nêu.
- [ ] Mã gán cấu hình chủ động gọi đồng bộ, không chờ input/change tự phát.
- [ ] Reset được phép được thử sau khi thuật toán reset kết thúc, kể cả reset bị hủy.
- [ ] Task sau reset và listener được dọn hoặc vô hiệu hóa khi dispose.
- [ ] Kiểm tra required/email chỉ áp dụng với control đang tham gia; mã nhịp/chủ đề còn được xác thực riêng.
- [ ] Bản xem dùng FormData mới tại lượt yêu cầu và không làm mất nhiều entry cùng name.
- [ ] Thử bàn phím, focus và nhánh thiếu DOM trên trình duyệt đích trước khi dùng mẫu trong sản phẩm.


## Ghi nhớ

Dùng checked/selected để đọc lựa chọn hiện hành; đổi default chỉ khi chủ đích đổi mốc reset. Dùng disabled cho trạng thái của control và kiểm tra tác động của nhóm tổ tiên. Dùng hidden cho mức liên quan của vùng trình bày, không coi đó là xóa dữ liệu hoặc hủy tác vụ. Cuối cùng, xác minh model và entry list ở chính lượt cần dùng, vì giao diện nhìn đúng chưa chứng minh dữ liệu đã đúng.

## Tài liệu tham khảo

- [HTML Standard: Common microsyntaxes — Boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes) — tra quy tắc sự hiện diện, sự vắng mặt và cách viết các attribute Boolean.
- [HTML Standard: The input element](https://html.spec.whatwg.org/multipage/input.html) — tra checkedness, defaultChecked, indeterminate, checkbox và nhóm radio.
- [HTML Standard: Form elements](https://html.spec.whatwg.org/multipage/form-elements.html) — tra select/option, selected/defaultSelected, selectedOptions và fieldset/legend.
- [HTML Standard: Form control infrastructure](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html) — tra disabled, constraint validation, dựng entry list và reset form; đọc thêm [HTML Standard: Script processing model](https://html.spec.whatwg.org/multipage/webappapis.html#clean-up-after-running-script) để phân biệt task với microtask sau callback.
- [HTML Standard, Edition for Web Developers: The hidden attribute](https://html.spec.whatwg.org/dev/interaction.html#the-hidden-attribute) — tra trạng thái hidden, until-found và giới hạn của việc thay cách trình bày.
- [XMLHttpRequest Standard: FormData](https://xhr.spec.whatwg.org/#interface-formdata) — tra việc tạo và đọc tập entries, đặc biệt khi nhiều entry có cùng tên.
