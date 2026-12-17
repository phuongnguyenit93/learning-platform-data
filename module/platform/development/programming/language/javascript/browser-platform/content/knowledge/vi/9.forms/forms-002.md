# Đọc và cập nhật input, textarea, select và option

> **Trọng tâm bài học:** Đọc và cập nhật đúng lớp giá trị của input, textarea, select và option rồi kiểm chứng trạng thái thực sau mỗi lệnh ghi. **Nguyên tắc cốt lõi:** Giá trị hiện tại, mốc mặc định và snapshot ứng dụng là ba trách nhiệm riêng; đồng bộ phần tóm tắt không được âm thầm ghi đè bản đang chỉnh sửa.

## Mục tiêu học tập

- Phân biệt value hiện tại, defaultValue và thuộc tính HTML trong một chuỗi thao tác xác định.
- Đọc số mà vẫn giữ riêng trạng thái trống, không chuyển đổi được và ngoài miền nghiệp vụ.
- Đối chiếu value, selectedIndex và selectedOptions để nhận ra placeholder với không có lựa chọn.
- Thay danh sách option theo mã ổn định, có chính sách cho mã biến mất và nhãn thay đổi.
- Thiết kế một đường readback chung cho nhập native và lệnh ghi bằng JavaScript.
- Kiểm chứng snapshot, composition và cleanup bằng đầu ra cụ thể, không suy từ số sự kiện.

## Bối cảnh và kiến thức nền

Một màn hình chỉnh sửa kế hoạch học có thể trông rất đơn giản: tên kế hoạch, ghi chú, số buổi và chủ đề. Tuy nhiên, bốn câu hỏi sau không tương đương:

- Người dùng đang thấy và có thể sửa giá trị nào?
- HTML khai báo giá trị mặc định nào?
- Ứng dụng đang giữ bản dữ liệu nào?
- Sau khi JavaScript ghi một giá trị, phần tóm tắt đã được đồng bộ chưa?

Bài này tập trung vào hợp đồng đọc và ghi của các control native trong trình duyệt. Bạn cần biết cách lấy một phần tử DOM, đăng ký listener và phân biệt chuỗi với số. Ví dụ chỉ dùng dữ liệu học tập giả trên trang; không gửi biểu mẫu, lưu trữ hay đọc dữ liệu từ dịch vụ ngoài.

## 1. Chọn thuộc tính theo câu hỏi, không theo hình dáng control

Trong JavaScript, phần tử HTML được biểu diễn bằng object có giao diện cụ thể:

| Phần tử | Giao diện thường gặp | Đọc trạng thái hiện tại |
| --- | --- | --- |
| `input` văn bản | `HTMLInputElement` | `value` |
| `input type="number"` | `HTMLInputElement` | `value`, và `valueAsNumber` khi cần diễn giải số |
| `textarea` | `HTMLTextAreaElement` | `value` |
| `select` | `HTMLSelectElement` | `value`, `selectedIndex`, `selectedOptions` |
| `option` | `HTMLOptionElement` | `value`, `text` hoặc `label`, `selected` |

Tên `value` giống nhau không có nghĩa mọi phần tử có cùng cơ chế. `input` số vẫn cho bạn chuỗi qua `value`; `select.value` được suy ra từ lựa chọn; còn nội dung con của `textarea` đóng vai trò mốc mặc định, không phải phép đọc bản người dùng đang sửa.

Một phép đọc không nên tự ý sửa giá trị. Tách hàm thu thập dữ kiện khỏi hàm cập nhật giao diện giúp bạn quan sát mà không làm con trỏ nhập liệu nhảy, không thay lựa chọn và không biến một bước kiểm tra thành một lệnh ghi.

Đối chiếu giao diện tại [MDN: HTMLInputElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/value), [HTMLTextAreaElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/value) và [HTMLSelectElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/value).

## 2. Input: giá trị hiện tại khác với mốc trong HTML

### Hai tầng cần nhìn riêng

Xét một control độc lập:

```html
<label for="plan-title">Tên kế hoạch mẫu</label>
<input id="plan-title" type="text" value="Học DOM">
```

Ngay sau khi tạo trang, ba cách đọc có thể cùng cho `"Học DOM"`:

```js
const title = document.querySelector("#plan-title");

console.log(title.value);
console.log(title.defaultValue);
console.log(title.getAttribute("value"));

title.value = "Học sự kiện";

console.log(title.value);                 // "Học sự kiện"
console.log(title.defaultValue);          // "Học DOM"
console.log(title.getAttribute("value")); // "Học DOM"
```

Ở input văn bản này:

- `value` là giá trị hiện tại mà mã muốn đọc hoặc thay.
- `defaultValue` phản ánh mốc mặc định gắn với thuộc tính HTML `value`.
- `getAttribute("value")` hỏi về thuộc tính trong cây DOM; nếu không có thuộc tính, kết quả có thể là `null`, không phải chuỗi rỗng.

Việc người dùng sửa ô nhập không buộc trình duyệt sửa lại thuộc tính HTML. Vì thế, nhìn thẻ trong bảng Elements hoặc gọi `getAttribute()` rồi kết luận “form vẫn có dữ liệu cũ” là đang nhìn sai tầng. [MDN: defaultValue](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/defaultValue)

### Đổi giá trị hiện tại và đổi mốc khôi phục là hai ý định

Muốn điền bản nháp đang chỉnh sửa, dùng `title.value = ...`. Muốn thay mốc mà một lần reset native sẽ dùng, thay `defaultValue` có chủ đích. Nếu yêu cầu là “bản mới này trở thành cả giá trị hiện tại lẫn mốc mặc định”, hãy thực hiện rõ cả hai thay vì dựa vào một hiệu ứng phụ.

Trình duyệt có cơ chế nội bộ thường được gọi là dirty value flag: trước và sau khi control đã được sửa, thay thuộc tính mặc định có thể tác động khác nhau lên giá trị hiện tại. Đây không phải field nghiệp vụ để bạn đọc hoặc gán. Hệ quả thực hành là không dùng `setAttribute("value", ...)` như một lệnh chung để điền bản nháp. Mối quan hệ được định nghĩa trong [HTML Standard: input](https://html.spec.whatwg.org/multipage/input.html#the-input-element).

Đừng nhầm dirty flag đó với yêu cầu “người dùng có thay đổi chưa lưu hay không”. Ứng dụng cần tự so sánh bản nháp với mốc lưu của mình; hai khái niệm phục vụ hai mục đích khác nhau.

### Số: giữ riêng trạng thái trống, số và tính hợp lệ

Với `type="number"`, `value` vẫn là chuỗi. `valueAsNumber` trả số hoặc `NaN` khi không đọc được số. Không dùng `Number(control.value)` rồi coi `0` là chắc chắn do người dùng nhập, vì `Number("")` là `0`.

Ví dụ độc lập sau định nghĩa một quy tắc học tập: số buổi phải là số nguyên từ 1 đến 8.

```js
function readSessions(control) {
  const raw = control.value;
  const numeric = control.valueAsNumber;

  if (control.validity.badInput) {
    return { ok: false, reason: "Trình duyệt chưa đọc được số." };
  }

  if (raw === "") {
    return { ok: false, reason: "Chưa nhập số buổi." };
  }

  if (!Number.isFinite(numeric)) {
    return { ok: false, reason: "Không có giá trị số hữu hạn." };
  }

  if (
    !control.validity.valid ||
    !Number.isInteger(numeric) ||
    numeric < 1 ||
    numeric > 8
  ) {
    return { ok: false, reason: "Cần số nguyên từ 1 đến 8." };
  }

  return { ok: true, value: numeric };
}
```

`min`, `max` và `step` hỗ trợ control native, nhưng gán `value = "12"` không phải lời hứa trình duyệt sẽ tự sửa thành `8`. Hãy đọc lại và đánh giá theo hợp đồng. Cách hiển thị một trạng thái số đang nhập dở phụ thuộc trình duyệt; không yêu cầu mọi môi trường phải giữ cùng một chuỗi ký tự không hợp lệ. [MDN: input number](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/number)

`valueAsNumber` không áp dụng như một bộ chuyển đổi chung cho mọi `input`. Bài dùng đúng `type="number"`, không suy rộng sang ngày tháng, file hay các loại khác. [MDN: valueAsNumber](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/valueAsNumber)

## 3. Textarea: đọc bản đang sửa qua value

Nội dung mặc định của `textarea` nằm giữa hai thẻ:

```html
<label for="plan-note">Ghi chú mẫu</label>
<textarea id="plan-note" rows="4">Đọc phần DOM trước.</textarea>
```

Phép đọc bản hiện tại là `note.value`. Mốc mặc định được cung cấp qua `note.defaultValue`; với `textarea`, nó gắn với nội dung văn bản con, tương ứng với `textContent`. Sau khi người dùng hoặc script thay `value`, đọc `textContent` không phải cách lấy bản nháp mới. [MDN: textarea.defaultValue](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/defaultValue)

Dùng `note.value = "Dòng một\nDòng hai"` để thay bản hiện tại. Đừng dùng `note.innerHTML` cho một chuỗi văn bản nhập liệu. Bên hiển thị tóm tắt cũng dùng `textContent`, để chuỗi được giữ là văn bản chứ không được diễn giải như markup.

Một số ranh giới cần giữ:

- Thuộc tính HTML `value="..."` trên `textarea` không đóng vai trò giá trị mặc định như ở input văn bản.
- Khoảng trắng và xuống dòng có thể là nội dung thật. Viết thụt lề đẹp bên trong `textarea` có thể đưa thêm khoảng trắng vào mốc mặc định.
- Giá trị đọc qua API chuẩn hóa xuống dòng theo quy tắc của textarea. Không dùng nó như một bản sao byte nguyên vẹn của một file bất kỳ.
- `.length` của chuỗi JavaScript tính theo UTF-16 code unit. Nếu hiển thị số đó, gọi đúng đơn vị; không hứa rằng nó bằng số “chữ” người dùng nhìn thấy.
- Không viết lại `value` trong mỗi callback chỉ để render phần tóm tắt. Việc đó có thể can thiệp vào lựa chọn văn bản hoặc bộ gõ.

Trong ví dụ chính, đọc và hiển thị vẫn diễn ra khi người dùng dùng bộ gõ; những lệnh thay nguyên nội dung được chặn trong phiên composition đang biết. Đây là chính sách của demo nhằm không ghi đè một bản đang ghép, không phải một bộ chuẩn hóa văn bản tự động. Hợp đồng sâu hơn của textarea nằm tại [HTML Standard: textarea](https://html.spec.whatwg.org/multipage/form-elements.html#the-textarea-element).

## 4. Select và option: mã, nhãn và lựa chọn không phải một thứ

### Mã ổn định, nhãn có thể đổi

```html
<label for="topic">Chủ đề mẫu</label>
<select id="topic">
  <option value="">Chưa chọn chủ đề</option>
  <option value="dom" selected>DOM</option>
  <option value="events">Sự kiện</option>
</select>
```

Với dữ kiện trên, chọn “Sự kiện” cho `select.value === "events"`. Chuỗi “Sự kiện” là nhãn trình bày, không phải mã bắt buộc phải lưu trong model.

Nếu không khai báo `value` cho một option, văn bản của nó tham gia xác định giá trị. Đó có thể là chủ ý cho ví dụ nhỏ, nhưng không phù hợp khi mã nghiệp vụ cần đứng yên trong lúc dịch hoặc đổi nhãn. Khai báo `value` rõ ràng giúp một lần đổi chữ hiển thị không vô tình đổi định danh. [MDN: option.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLOptionElement/value)

`option.text` cho văn bản của option; `option.label` liên quan nhãn hiển thị, có thể được khai báo riêng. Ví dụ chính không đặt thuộc tính `label` riêng, nên việc đổi `text` cũng thay nhãn đọc được mà không đổi mã `value`. [MDN: option.label](https://developer.mozilla.org/en-US/docs/Web/API/HTMLOptionElement/label)

### Ba cách hỏi trạng thái hiện tại

- `select.value`: giá trị của option được chọn đầu tiên, hoặc `""` khi không có lựa chọn.
- `select.selectedIndex`: chỉ số option được chọn đầu tiên trong danh sách options, hoặc `-1`.
- `select.selectedOptions`: collection các option đang được chọn.

Không suy từ `value === ""` rằng chắc chắn không có option nào được chọn. Một option hợp lệ trong cây có thể chủ ý mang giá trị rỗng. Trong mẫu trên, option “Chưa chọn chủ đề” có index `0`; còn khi không có lựa chọn, index là `-1`. Muốn phân biệt, đọc thêm chỉ số hoặc số lượng option được chọn.

`selectedIndex` là vị trí, không phải định danh. Khi thay danh sách hoặc chèn option ở đầu, cùng index có thể chỉ một chủ đề khác. Với chọn nhiều, `value` chỉ là giá trị đầu tiên, không phải toàn bộ lựa chọn; cần đọc `selectedOptions` và chuyển thành các chuỗi độc lập nếu muốn snapshot dữ liệu. [MDN: selectedIndex](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/selectedIndex), [selectedOptions](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/selectedOptions)

### selected khác với selected trong markup

`option.selected` là boolean cho trạng thái hiện tại. Thuộc tính HTML `selected` cùng property `defaultSelected` nói về trạng thái mặc định. Một lần người dùng chọn option khác không bắt buộc thay thuộc tính trong HTML.

Vì vậy, `select.querySelector("[selected]")` không phải cách lấy lựa chọn hiện tại. Trong select đơn, có thể lấy `select.selectedOptions.item(0)` và xét `null`, hoặc dùng `selectedIndex` có kiểm tra. [MDN: option.selected](https://developer.mozilla.org/en-US/docs/Web/API/HTMLOptionElement/selected)

### Ghi một mã không có trong danh sách

Gán `select.value` là yêu cầu chọn option phù hợp, không phải yêu cầu tạo option mới. Nếu không tìm thấy giá trị phù hợp, lựa chọn có thể trở thành rỗng: trong phép gán trực tiếp dùng ở demo, `selectedIndex` trở thành `-1` và `value` đọc lại là `""`.

Điều này khác với tự động chọn option placeholder. Ứng dụng cần một chính sách rõ: giữ lựa chọn cũ, báo lỗi, hoặc chọn placeholder nếu mã yêu cầu không tồn tại. Không dùng một phép gán rồi mặc định rằng chuỗi đã ghi chắc chắn là chuỗi đọc lại. Thuật toán select được quy định tại [HTML Standard: select](https://html.spec.whatwg.org/multipage/form-elements.html#the-select-element).

### Luồng đọc và ghi có chủ sở hữu

Sơ đồ mô tả phòng thử phía dưới. Hai nguồn cập nhật gặp nhau ở phép đọc hiện tại, không phải ở việc tự tạo lại input event.

```mermaid
flowchart TD
    A["input hoặc change từ control đã được nhận diện"] --> B{"Instance còn sống?"}
    B -->|Không| X["Không nhận công việc từ phiên đã gỡ"]
    B -->|Có| C["Đọc value, số, lựa chọn và mốc riêng"]
    D["Người dùng gọi lệnh ghi bằng nút"] --> E{"Còn sống và không composition?"}
    E -->|Không| X
    E -->|Có| F["Kiểm tra dữ kiện trước khi thay control"]
    F --> G["Gán property hoặc thay danh sách theo mã"]
    G --> H["Tăng bộ đếm lệnh, không giả làm input"]
    H --> C
    C --> I["Tạo record nguyên thủy của trạng thái hiện tại"]
    I --> J["Render bằng textContent, không sửa ngược value"]
    K["compositionstart hoặc compositionend"] --> L["Cập nhật quyền ghi, giữ control native"]
    L --> C
    M["Chủ sở hữu dispose"] --> N["Thu hồi quyền, abort listener và khóa fieldset"]
    N --> X
```

## 5. Ví dụ hoàn chỉnh: phòng thử giá trị và danh sách lựa chọn

### Bài toán và dữ kiện

Tạo một file `control-values.html` bằng toàn bộ mã dưới đây và mở qua máy chủ phát triển HTTP/HTTPS của bạn. Trang không tải thư viện; mọi mã bài và văn bản đều là dữ kiện mẫu trong file.

Bốn control ban đầu là:

| Control | Giá trị hiện tại ban đầu | Mốc mặc định ban đầu |
| --- | --- | --- |
| Tên kế hoạch | `Học DOM` | `Học DOM` |
| Ghi chú | `Thử giá trị hiện tại.` | Cùng chuỗi |
| Số buổi | Chuỗi `"2"`, đọc số `2` | Chuỗi `"2"` |
| Chủ đề | `dom`, index `1` | Option `dom` mang defaultSelected |

Phòng thử phải cập nhật snapshot khi người dùng sửa control; lệnh điền bằng mã cũng phải cập nhật ngay dù không có input event do phép gán đó tự phát. Thay danh sách sẽ giữ mã cũ nếu mã vẫn còn, nếu không sẽ chọn placeholder. Lệnh “Chọn mã không có” cố ý dùng hợp đồng cấp thấp để bạn nhìn thấy trạng thái không có option được chọn.

Các control nằm trong fieldset, không nằm trong form; bấm Enter ở đây không có nghiệp vụ gửi dữ liệu. Fieldset ban đầu bị khóa để trang không cho thao tác một phòng thử chưa được khởi tạo. Nút gỡ kết thúc listener của đúng instance, giữ snapshot cuối và khóa lại các control.

### Hợp đồng nghiệm thu của sản phẩm mẫu

Đầu ra của sản phẩm là một snapshot JSON trên trang, không phải payload đã gửi hay bản đã lưu. Khi vừa khởi tạo, name.current và name.default cùng là “Học DOM”, sessions có raw “2”, numberOrNull 2 và validForDemo true; topic có value dom, selectedIndex 1 và selectedCount 1. Các bộ đếm đều bắt đầu bằng 0.

Ba đường thử giúp phân biệt trách nhiệm:

| Đầu vào độc lập | Đầu ra bắt buộc | Điều không được suy thêm |
| --- | --- | --- |
| Bấm Điền mẫu bằng mã một lần từ trạng thái đầu | Tên “Học sự kiện”, số 3, mã events; scriptCommands bằng 1, inputEvents/changeEvents vẫn 0 | Setter không phải một lượt gõ hay một change native |
| Bấm Chọn mã không có từ bản mới | Value rỗng, selectedIndex -1, selectedCount 0, label null | Không được gọi trạng thái đó là đã chọn placeholder |
| Điền mẫu rồi thay danh sách ngắn | Events bị loại; placeholder được chọn, index 0 và selectedCount 1 | Không được báo vẫn giữ lựa chọn chỉ vì chuỗi value rỗng |

**Phân tích thiết kế:**

1. **Đọc không ghi:** snapshot và renderSnapshot chỉ quan sát control rồi thay vùng kết quả. Người đang đặt con trỏ trong textarea không bị một vòng render chủ động gán lại value.
2. **Một đường đồng bộ sau lệnh:** perform bao lệnh ghi và gọi lại phép đọc. Vì vậy dữ liệu không cũ chỉ vì setter không phát input, đồng thời bộ đếm giữ đúng ý nghĩa của nó.
3. **Khóa dữ liệu tách nhãn và index:** replaceTopics dùng mã, kiểm tra trùng trước khi thay cây và có placeholder xác định. Đổi nhãn hoặc thứ tự không được tự đổi bản ghi nghiệp vụ.
4. **Mặc định không bị sửa ngầm:** mẫu giữ defaultValue riêng, và lệnh khôi phục chủ động dựng lại danh sách gốc. Đây không phải lời hứa reset mọi trạng thái của ứng dụng.
5. **Quyền ghi có giới hạn:** các nút thay control bị khóa trong phiên composition đang biết; dispose thu hồi listener bằng controller chung. Nút Đọc ngay chỉ quan sát nên có thể còn dùng khi đang ghép chữ.

**Biên cần thử:** khi số trống, snapshot phải có raw rỗng, numberOrNull null và validForDemo false; không biến trống thành 0. Khi đang composition ở tên hoặc ghi chú, lệnh ghi không được tăng scriptCommands hoặc thay nội dung. Kết thúc composition mở lại lệnh khi view còn sống; dispose trong phiên phải để toàn bộ control khóa. Mô phỏng các nhánh này chỉ xác nhận logic, không chứng minh hành vi của một bộ gõ thật.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử giá trị control</title>
  <style>
    body {
      font: 1rem/1.55 system-ui, sans-serif;
      max-width: 58rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }
    label { display: block; margin-top: 1rem; }
    input, textarea, select, button { font: inherit; }
    input, textarea, select {
      box-sizing: border-box;
      width: 100%;
      max-width: 38rem;
      padding: .45rem;
    }
    textarea { display: block; }
    fieldset { border: 1px solid #697386; padding: 1rem; }
    .actions { display: flex; flex-wrap: wrap; gap: .5rem; margin-top: 1rem; }
    button { padding: .5rem .7rem; }
    :focus-visible { outline: 3px solid #1047b9; outline-offset: 3px; }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      background: #f2f5fa;
      padding: 1rem;
    }
  </style>
</head>
<body>
  <main>
    <h1>Giá trị hiện tại và mốc mặc định</h1>
    <p>Chỉ dùng câu mẫu. Dữ liệu không được lưu hoặc gửi đi.</p>

    <section id="control-lab" aria-labelledby="lab-title">
      <h2 id="lab-title">Bản kế hoạch thử nghiệm</h2>
      <fieldset id="lab-fields" disabled>
        <legend>Các control và lệnh của phòng thử</legend>

        <label for="lab-name">Tên kế hoạch mẫu</label>
        <input id="lab-name" type="text" value="Học DOM">

        <label for="lab-note">Ghi chú mẫu</label>
        <textarea id="lab-note" rows="3">Thử giá trị hiện tại.</textarea>

        <label for="lab-count">Số buổi mẫu, số nguyên từ 1 đến 8</label>
        <input id="lab-count" type="number" value="2" min="1" max="8" step="1">

        <label for="lab-topic">Chủ đề mẫu</label>
        <select id="lab-topic">
          <option value="">Chưa chọn chủ đề</option>
          <option value="dom" selected>DOM</option>
          <option value="events">Sự kiện</option>
        </select>

        <div class="actions">
          <button id="lab-fill" type="button">Điền mẫu bằng mã</button>
          <button id="lab-missing" type="button">Chọn mã không có</button>
          <button id="lab-rename" type="button">Đổi nhãn DOM</button>
          <button id="lab-list" type="button">Thay danh sách ngắn</button>
          <button id="lab-restore" type="button">Khôi phục mốc và danh sách gốc</button>
          <button id="lab-read" type="button">Đọc ngay</button>
          <button id="lab-dispose" type="button">Gỡ bộ điều khiển</button>
        </div>
      </fieldset>

      <p id="lab-status" role="status">Cần JavaScript để mở phòng thử.</p>
      <p>Lý do lần đọc gần nhất: <span id="lab-reason">chưa khởi tạo</span></p>
      <h3>Snapshot hiện tại</h3>
      <p>numberOrNull là null khi không đọc được số hữu hạn.</p>
      <pre id="lab-output">Chưa có snapshot.</pre>
    </section>
  </main>

  <script type="module">
    const root = document.querySelector("#control-lab");
    const get = (selector) => root.querySelector(selector);

    const fields = get("#lab-fields");
    const name = get("#lab-name");
    const note = get("#lab-note");
    const count = get("#lab-count");
    const topic = get("#lab-topic");
    const output = get("#lab-output");
    const reason = get("#lab-reason");
    const status = get("#lab-status");

    const fill = get("#lab-fill");
    const missing = get("#lab-missing");
    const rename = get("#lab-rename");
    const list = get("#lab-list");
    const restore = get("#lab-restore");
    const read = get("#lab-read");
    const stop = get("#lab-dispose");

    const ORIGINAL = [
      { id: "", label: "Chưa chọn chủ đề" },
      { id: "dom", label: "DOM" },
      { id: "events", label: "Sự kiện" }
    ];
    const SHORT = [
      { id: "", label: "Chưa chọn chủ đề" },
      { id: "dom", label: "DOM" },
      { id: "storage", label: "Lưu trữ cục bộ" }
    ];
    const knownIds = new Set(["dom", "events", "storage"]);
    const editableText = new Set([name, note]);
    const controls = new Set([name, note, count, topic]);
    const writeButtons = [fill, missing, rename, list, restore];
    const composing = new Set();
    const controller = new AbortController();

    let disposed = false;
    let inputEvents = 0;
    let changeEvents = 0;
    let scriptCommands = 0;

    function listen(target, type, callback) {
      target.addEventListener(type, callback, {
        signal: controller.signal
      });
    }

    function readCount() {
      const numeric = count.valueAsNumber;
      const ok =
        !count.validity.badInput &&
        count.value !== "" &&
        count.validity.valid &&
        Number.isFinite(numeric) &&
        Number.isInteger(numeric) &&
        numeric >= 1 &&
        numeric <= 8;

      return {
        raw: count.value,
        numberOrNull: Number.isFinite(numeric) ? numeric : null,
        validForDemo: ok
      };
    }

    function snapshot() {
      const chosen = topic.selectedOptions.item(0);

      return {
        name: {
          current: name.value,
          default: name.defaultValue,
          valueAttribute: name.getAttribute("value")
        },
        note: {
          current: note.value,
          default: note.defaultValue,
          utf16Units: note.value.length
        },
        sessions: readCount(),
        topic: {
          value: topic.value,
          selectedIndex: topic.selectedIndex,
          selectedCount: topic.selectedOptions.length,
          label: chosen ? chosen.label : null,
          validForDemo: Boolean(
            chosen && !chosen.disabled && knownIds.has(chosen.value)
          ),
          options: Array.from(topic.options, (option) => ({
            value: option.value,
            label: option.label,
            selected: option.selected,
            defaultSelected: option.defaultSelected
          }))
        },
        observations: {
          inputEvents,
          changeEvents,
          scriptCommands,
          textCompositionActive: composing.size > 0
        }
      };
    }

    function renderSnapshot(source) {
      if (disposed) return;
      const data = snapshot();
      output.textContent = JSON.stringify(data, null, 2);
      reason.textContent = source;
    }

    function updateWriteButtons() {
      const locked = disposed || composing.size > 0;
      for (const button of writeButtons) button.disabled = locked;
    }

    function replaceTopics(records, wanted) {
      const ids = new Set();

      for (const record of records) {
        if (
          typeof record.id !== "string" ||
          typeof record.label !== "string" ||
          ids.has(record.id)
        ) {
          throw new TypeError("Danh sách mẫu cần mã chuỗi duy nhất.");
        }
        ids.add(record.id);
      }

      if (!ids.has("")) {
        throw new TypeError("Danh sách mẫu cần một placeholder rỗng.");
      }

      const nodes = records.map((record) =>
        new Option(record.label, record.id, record.id === "dom", false)
      );

      topic.replaceChildren(...nodes);
      topic.value = ids.has(wanted) ? wanted : "";
    }

    function perform(label, action) {
      if (disposed) return;
      if (composing.size > 0) {
        status.textContent = "Chờ kết thúc ghép chữ trước khi thay nội dung.";
        return;
      }

      action();
      scriptCommands += 1;
      renderSnapshot(label);
      status.textContent = label + ". Không gửi dữ liệu.";
    }

    function onInput(event) {
      if (disposed || !controls.has(event.target)) return;
      inputEvents += 1;
      renderSnapshot("input từ control của phòng thử");
    }

    function onChange(event) {
      if (disposed || !controls.has(event.target)) return;
      changeEvents += 1;
      renderSnapshot("change từ control của phòng thử");
    }

    function onCompositionStart(event) {
      if (disposed || !editableText.has(event.target)) return;
      composing.add(event.target);
      updateWriteButtons();
      renderSnapshot("bắt đầu ghép chữ, không ghi lại value");
    }

    function onCompositionEnd(event) {
      if (disposed || !editableText.has(event.target)) return;
      composing.delete(event.target);
      updateWriteButtons();
      renderSnapshot("kết thúc ghép chữ, đọc value hiện tại");
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      controller.abort();
      composing.clear();
      fields.disabled = true;
      status.textContent = "Đã gỡ bộ điều khiển; giữ snapshot cuối, khóa control.";
    }

    listen(root, "input", onInput);
    listen(root, "change", onChange);
    listen(root, "compositionstart", onCompositionStart);
    listen(root, "compositionend", onCompositionEnd);

    listen(fill, "click", () => perform("Đã điền mẫu bằng mã", () => {
      name.value = "Học sự kiện";
      note.value = ["Ghi chú mẫu.", "Không có dữ liệu gửi đi."].join("\n");
      count.value = "3";
      replaceTopics(ORIGINAL, "events");
    }));

    listen(missing, "click", () => perform("Đã thử chọn mã không có", () => {
      topic.value = "missing-topic";
    }));

    listen(rename, "click", () => perform("Đã đổi nhãn DOM", () => {
      const option = Array.from(topic.options).find((item) => item.value === "dom");
      if (option) option.text = "DOM và cây tài liệu";
    }));

    listen(list, "click", () => perform("Đã thay danh sách theo mã hiện tại", () => {
      const wanted = topic.value;
      replaceTopics(SHORT, wanted);
    }));

    listen(restore, "click", () => perform("Đã khôi phục mốc và danh sách gốc", () => {
      name.value = name.defaultValue;
      note.value = note.defaultValue;
      count.value = count.defaultValue;
      replaceTopics(ORIGINAL, "dom");
    }));

    listen(read, "click", () => {
      if (disposed) return;
      renderSnapshot("đọc theo yêu cầu, không thay control");
      status.textContent = "Đã đọc lại trạng thái hiện tại.";
    });

    listen(stop, "click", dispose);

    fields.disabled = false;
    updateWriteButtons();
    renderSnapshot("khởi tạo");
    status.textContent = "Phòng thử đã sẵn sàng, chỉ dùng dữ liệu mẫu.";
  </script>
</body>
</html>
```

### Đọc luồng thay vì chỉ nhìn ô nhập

Khi người dùng sửa control, listener ở `root` kiểm tra đúng object nằm trong tập `controls`, rồi đọc trạng thái mới. Khi một lệnh bằng mã thay dữ liệu, `perform()` gọi render trực tiếp sau lệnh. Hai đường có chung phép đọc, không có vòng “gán value để kích hoạt input, input lại gán value”.

`scriptCommands` đếm lệnh đã thực thi, không đếm số property setter hoặc số giá trị thực sự khác trước. Gọi khôi phục hai lần có thể tăng bộ đếm hai lần dù nội dung lần hai không đổi. `inputEvents` và `changeEvents` là quan sát về loại sự kiện nhận được, không phải số ký tự hay số ý định của người dùng.

`replaceTopics()` chuẩn bị node mới sau khi kiểm tra các record giả, thay danh sách, rồi chọn lại theo mã. Không dùng vị trí của option cũ làm lựa chọn mới. Constructor `Option(text, value, defaultSelected, selected)` có hai tham số cuối độc lập; mã đặt trạng thái hiện tại rõ ràng bằng `topic.value` sau khi lắp node. [MDN: Option()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLOptionElement/Option)

### Các ca thử độc lập

Mỗi hàng dưới bắt đầu từ lần tải trang mới, trừ chuỗi thao tác được nêu ngay trong hàng.

| Ca | Thao tác | Đầu ra cần kiểm tra |
| --- | --- | --- |
| Đọc ban đầu | Chưa sửa gì | Tên `Học DOM`, số `2`, chủ đề `dom`, index `1`; ba bộ đếm bằng `0` |
| Sửa văn bản | Thay tên thành `Kế hoạch mới` | current đổi; default và valueAttribute vẫn `Học DOM` |
| Điền bằng mã | Bấm nút điền | Tên `Học sự kiện`, số `3`, chủ đề `events`; scriptCommands tăng `1`, hai bộ đếm event không tăng chỉ vì các phép gán |
| Mã không tồn tại | Bấm “Chọn mã không có” | value `""`, selectedIndex `-1`, selectedCount `0`, label `null` |
| Giữ mã còn tồn tại | Đang chọn `dom`, thay danh sách ngắn | Vẫn `dom`; không giữ máy móc một vị trí cũ |
| Mã bị loại khỏi danh sách | Điền mẫu bằng mã, rồi thay danh sách ngắn | `events` không còn; chọn placeholder, value `""`, index `0`, selectedCount `1` |
| Đổi nhãn | Bấm “Đổi nhãn DOM” | Nhãn DOM thay; mã `dom` không thay |
| Số trống | Xóa hết số buổi | validForDemo false; không nhận `0` chỉ vì chuỗi trống |
| Số ngoài quy tắc | Nhập `9` hoặc `2.5` | validForDemo false; không tự cắt thành một số hợp lệ khác |
| Khôi phục | Điền mẫu, đổi nhãn, rồi khôi phục | Trở lại các mốc văn bản và danh sách gốc; bộ đếm lệnh vẫn phản ánh các lệnh đã chạy |
| Gỡ | Bấm nút gỡ | Control khóa, snapshot cuối giữ nguyên; callback của instance không còn được đăng ký |

Với số, gõ một ký tự mà trình duyệt không cho nhập không phải cùng đầu vào với một fixture có chuỗi đó. Với `change`, thời điểm xác nhận còn tùy loại control và cách tương tác; không đặt nghiệm thu “mỗi phím đúng một change”.

Với bộ gõ tiếng Việt, thử nhập một câu mẫu, quan sát và kết thúc phiên. Mẫu không đặt lại `value` khi render. Kiểm tra thêm thao tác dán cùng câu để thấy model không được xây bằng số phím. Một lần kiểm tra bằng object mô phỏng không chứng minh bộ gõ hoặc con trỏ nhập liệu của trình duyệt thật hoạt động đúng.

## 6. Cập nhật bằng mã không tự tạo một luồng sự kiện người dùng

Đọc lại sau setter là một phần của lệnh ghi, không phải bước trang trí:

1. Xác định control và ý định.
2. Kiểm tra dữ kiện trước khi ghi.
3. Ghi các property phù hợp.
4. Đọc lại trạng thái thực của control.
5. Cập nhật model hoặc tóm tắt theo kết quả đã đọc.

Gán `input.value`, `textarea.value`, `select.value` hay đổi danh sách bằng mã không tự phát `input` như một lần người dùng biên tập. Nếu phần tóm tắt chỉ cập nhật trong listener, nó sẽ cũ sau đường ghi bằng mã. [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event)

Trong demo, giải pháp là gọi chung hàm render. Không cần phát một sự kiện giả rồi mong trình duyệt thực hiện trọn hành động native. Ở ứng dụng có hợp đồng thông báo cho thành phần khác, hãy mô tả rõ bên phát, loại dữ liệu và thời điểm; đừng để mọi property setter tùy tiện phát event có thể bị hiểu nhầm là thao tác người dùng.

`change` cũng không phải tên khác của input liên tục. Với văn bản, nó thường gắn với một bước xác nhận thay đổi, chẳng hạn rời control; với select, người dùng xác nhận lựa chọn theo UI native. Đọc `value` hiện tại từ target đã kiểm tra, không suy dữ liệu từ số callback. [MDN: change event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/change_event)

### Reset không phải khôi phục toàn bộ ứng dụng

`form.reset()` khôi phục các giá trị mặc định của control theo cơ chế form; nó không tự quay lại model ban đầu của ứng dụng, không dựng lại danh sách option đã bị bạn thay và không tự đặt lại bộ đếm riêng. Đổi thuộc tính mặc định cũng đổi điều mà reset sẽ dùng. [MDN: HTMLFormElement.reset()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset)

Nút khôi phục trong ví dụ chính là một lệnh của ứng dụng, không phải reset native: nó gán lại mốc hiện có của ba control và chủ động dựng lại danh sách gốc. Tên gọi và bảng nghiệm thu phải nói đúng sự khác biệt này.

Nếu bổ sung một form có nút reset native vào bản thử riêng, đừng đọc snapshot quá sớm ngay trong handler `reset` rồi coi đó là trạng thái sau reset. Handler được gọi trong quá trình mà hành vi mặc định còn có thể bị hủy; cần một bước đồng bộ sau hành vi, có xét vòng đời và trạng thái thực. Không nên biến bài đọc control thành một framework reset ngầm. Xem thứ tự tại [HTML Standard: resetting a form](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#resetting-a-form).

## 7. Danh sách động: snapshot theo giá trị, không giữ một collection như lịch sử

`select.options` cung cấp collection của các option. Dữ liệu lựa chọn cũng được cung cấp dưới dạng collection, không phải một mảng record độc lập dùng để lưu lịch sử. Khi cần giữ một snapshot, map ngay những giá trị nguyên thủy cần thiết. [MDN: select.options](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/options)

Phân biệt ba tình huống:

- Giữ `select.options`: bạn đang giữ một lối truy cập danh sách DOM hiện tại.
- `Array.from(select.options)`: có mảng phần tử, nhưng mỗi phần tử vẫn là object DOM có thể đổi.
- `Array.from(select.options, option => ({ value: option.value, selected: option.selected }))`: có những record dữ liệu vừa chụp cho các field đó.

Trong mẫu, snapshot dùng cách thứ ba. Việc đổi nhãn ngày mai không làm chuỗi nhãn trong record hôm nay tự cập nhật. Nếu thêm một hệ thống lịch sử, giới hạn dung lượng và chỉ lưu dữ kiện mẫu cần thiết; không lưu Event, cả cây DOM hay nội dung người dùng thật vào nhật ký không có lý do.

Thay danh sách còn cần chính sách xử lý bản đang chỉnh sửa. Nếu một yêu cầu bất đồng bộ tải danh sách hoàn tất muộn, không nên ghi đè lựa chọn mới chỉ vì callback mang một mã cũ. Gắn kết quả với phiên và phiên bản dữ liệu mà yêu cầu đã bắt đầu; kết quả hết quyền phải được bỏ. Demo dùng hằng cục bộ nên không có lỗi mạng, nhưng ranh giới sở hữu đó vẫn quan trọng khi tích hợp.

## 8. Những sai lệch nên chẩn đoán trước khi sửa

### Đọc đúng node nhưng sai lớp dữ liệu

Khi tên hiển thị mới mà log báo cũ, kiểm tra đang đọc `value` hay `getAttribute("value")`. Khi textarea bị tương tự, kiểm tra có đọc `textContent` thay bản nháp không. Đừng vội thêm `setAttribute()` vào mỗi input event; cách đó thay thêm mốc mặc định và làm khó giải thích reset.

### Chuyển kiểu quá sớm

Dùng `parseInt()` để “cứ lấy phần đầu” có thể biến một đầu vào không đáp ứng quy tắc thành một số có vẻ hợp lệ. Trong mẫu số buổi, yêu cầu là số nguyên trong miền xác định, không phải “mọi chuỗi có tiền tố số”. Giữ trạng thái chưa nhập và chưa hợp lệ đủ lâu để UI giải thích được.

Cũng đừng dùng `if (value)` như một bộ kiểm tra phù hợp cho mọi loại dữ liệu. Chuỗi `"0"`, số `0`, chuỗi rỗng và không có option được chọn là những trường hợp khác nhau.

### Dùng nhãn hoặc chỉ số như khóa dữ liệu

Nếu “DOM” đổi thành “Cây tài liệu”, nghiệp vụ vẫn có thể cần mã `dom`. Nếu thêm placeholder vào đầu danh sách, index của mọi option cũ có thể đổi. So sánh bằng mã đã thiết kế, kiểm tra mã thuộc danh sách được phép và đọc lại sau lần thay danh sách.

Đặt nhiều option cùng `value` khiến lệnh chọn theo mã trở nên không đủ để phân biệt. Trong select đơn của phòng thử, helper từ chối record trùng trước khi sửa cây. Đây là quy tắc dữ liệu của mẫu; không dùng việc trình duyệt vẫn hiển thị được làm bằng chứng schema tốt.

### Sửa nội dung đang ghép hoặc sửa UI để ép model theo kịp

Render một dòng tóm tắt không cần gán lại value của input. Khi tự động nạp bản ghi, xác định trước có cho thay bản nháp hiện tại không và lúc nào được phép làm việc đó. Với view có bộ gõ, cần bảo vệ phiên biên tập; với view có tải dữ liệu, cần bảo vệ cả kết quả đến muộn.

### Trộn disabled với không còn dữ liệu

Một control bị disabled vẫn là một object có thể có `value`; khóa tương tác không tương đương xóa dữ liệu. Khi tạo dữ liệu để gửi, quy tắc thành viên của biểu mẫu là một câu hỏi riêng. Bài này chỉ kiểm kê trạng thái control, không coi snapshot của demo là một payload gửi lên máy chủ.

Tương tự, property readonly của một số control và property disabled không hoán đổi cho nhau. Trong ví dụ, fieldset bị khóa sau dispose để người học không tiếp tục tương tác với bộ điều khiển đã gỡ; đó là chính sách vòng đời được công bố, không phải một kỹ thuật xác thực dữ liệu.

## Lỗi thường gặp và cách sửa

Bảng là điểm rà soát nhanh cho phần phân tích phía trên. Mỗi phép sửa phải giữ đúng câu hỏi mà ứng dụng đang trả lời.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Tên vừa sửa nhưng kết quả vẫn là mốc HTML | Đọc getAttribute thay vì value hiện tại | Đọc control.value; chỉ dùng defaultValue/attribute khi so mốc |
| Textarea mới vẫn hiện nội dung gốc trong báo cáo | Đọc textContent của control để lấy bản nháp | Đọc textarea.value và render ra một node kết quả riêng |
| Số trống được nhận là 0 hoặc số thập phân bị cắt | Chuyển kiểu trước khi xét trống hoặc dùng parseInt để chữa dữ liệu | Giữ raw, đọc valueAsNumber, xét finite/integer/validity và miền 1–8 |
| Value rỗng bị coi luôn là chưa chọn option nào | Placeholder rỗng và tập lựa chọn rỗng có cùng value | Ghi thêm selectedIndex và selectedOptions.length, kiểm tra cả hai ca |
| Đổi nhãn hay chèn option làm chọn sai bài | Lưu nhãn hoặc index như mã ổn định | Khai báo value rõ, chọn lại theo mã và xử lý mã đã biến mất |
| Nút điền đổi control nhưng snapshot không đổi | Chỉ render trong input listener dù setter không phát input | Cho lệnh ghi đi qua perform rồi readback trực tiếp, không tăng giả bộ đếm event |
| Snapshot cũ tự đổi hoặc văn bản đang ghép bị ghi đè | Giữ DOM node như lịch sử; render ngược lại value | Map record nguyên thủy khi chụp, chỉ render vùng kết quả và chặn lệnh ghi trong composition |
| Sau khi gỡ, callback còn cập nhật hoặc khôi phục làm mất lịch sử đếm | Nhầm khóa control với cleanup; nhầm reset control với reset ứng dụng | Thu hồi listener và cờ vòng đời; quy định riêng dữ liệu nào được khôi phục, bộ đếm nào được giữ |

## Bài thực hành

Các bài độc lập. Mỗi bài bắt đầu từ bản demo gốc hoặc một fixture DOM mới; không giữ bộ đếm và danh sách đã sửa từ bài trước.

### Bài 1. Đổi mốc mà không đánh mất bản đang sửa

Tạo input văn bản có `value="Bản gốc"`. Gán property hiện tại thành `"Bản nháp"`, sau đó đổi `defaultValue` thành `"Mốc mới"`.

Ghi bảng ba cột `value`, `defaultValue`, `getAttribute("value")` trước và sau từng lệnh. Không dùng property hiện tại để cập nhật lại mốc. Kết quả cần giải thích được tại sao bản nháp vẫn là bản nháp sau khi đổi mốc trong ca đã nêu. Nếu đặt control vào một form thử riêng và reset, phân biệt phép thử reset với một lần gán thông thường.

### Bài 2. Phân biệt placeholder với không có lựa chọn

Dùng select gốc có ba option. Ca A chọn option giá trị rỗng bằng `select.value = ""`. Ca B bắt đầu lại và gán `select.value = "not-present"`.

In bộ `{ value, selectedIndex, selectedCount }` ở mỗi ca. Yêu cầu: hai value đều có thể là chuỗi rỗng nhưng kết quả không được coi là cùng một trạng thái lựa chọn. Không thêm option để “sửa” dữ kiện của ca B.

### Bài 3. Thay danh sách theo định danh

Danh sách cũ gồm `dom`, `events`; danh sách mới có placeholder rỗng, `events`, `storage`. Mỗi option có mã và nhãn riêng.

Viết helper chọn lại theo mã cũ nếu mã còn tồn tại, nếu không chọn placeholder. Chạy độc lập hai ca: mã cũ `events` và mã cũ `dom`. Chứng minh kết quả không phụ thuộc vào index cũ; thay nhãn của `events` cũng không được đổi mã đã chọn.

### Bài 4. Một lệnh ghi phải có đường đồng bộ riêng

Trong bản demo gốc, thêm một nút type button đặt tên thành `"Ôn DOM"`, số buổi thành `"4"` và chủ đề thành `"dom"`.

Dùng chung đường `perform()`, không tự phát input event. Snapshot phải cập nhật ngay; bộ đếm lệnh tăng đúng một, bộ đếm input/change không tăng chỉ vì ba phép gán. Bảo vệ lệnh khi đã dispose hoặc đang composition theo chính sách của phòng thử.

### Bài 5. Số và bản nháp textarea không được ép thành một kiểu “hợp lệ”

Dùng input số theo quy tắc 1–8 và textarea có mốc `"Dòng gốc"`. Chạy các ca số độc lập `""`, `"0"`, `"2"`, `"2.5"`, `"9"`; ghi raw, giá trị số đọc được và kết luận của quy tắc.

Sau đó đặt textarea.value thành hai dòng mới. In current, default và số UTF-16 code unit của current; không cập nhật default để che sự khác biệt. Kết quả phải giữ chuỗi hiện tại nguyên vẹn, không tự trim hoặc đổi dấu của người dùng. Nếu kiểm thử bằng bộ gõ thật, ghi rõ trình duyệt và cách nhập; fixture JavaScript không thay thế được bằng chứng đó.

<details>
<summary>Đáp án gợi ý cho năm bài thực hành</summary>

### Đáp án Bài 1. Ba lớp sau từng lệnh

| Thời điểm của ca đã cho | value | defaultValue | getAttribute("value") |
| --- | --- | --- | --- |
| Input mới | Bản gốc | Bản gốc | Bản gốc |
| Sau gán value | Bản nháp | Bản gốc | Bản gốc |
| Sau gán defaultValue | Bản nháp | Mốc mới | Mốc mới |

Lần gán value đặt trạng thái hiện tại vào nhánh đã sửa; đổi mốc sau đó không lấy bản nháp làm nguồn và không đổi bản nháp trong ca này. Nếu sau đó reset trong form thử riêng, giá trị hiện tại trở về “Mốc mới”. Không suy kết quả ở hàng cuối cho một input chưa từng bị sửa; đó là ca nội bộ khác được phần lý thuyết tách riêng.

### Đáp án Bài 2. Cùng chuỗi rỗng, khác lựa chọn

Ca A cho bộ { value: "", selectedIndex: 0, selectedCount: 1 }. Ca B cho { value: "", selectedIndex: -1, selectedCount: 0 }. Ca A thật sự chọn option placeholder có value rỗng; ca B không tìm được option khớp. Chọn thêm một option ở ca B sẽ thay đề bài chứ không giải thích được kết quả của setter ban đầu.

### Đáp án Bài 3. Chọn lại theo mã

Dùng helper tương đương replaceTopics của demo: kiểm tra các mã chuỗi duy nhất và sự tồn tại của placeholder trước khi thay cây, tạo Option bằng nhãn và mã, sau đó gán select.value bằng mã cũ nếu còn, nếu không bằng chuỗi rỗng. Mọi mã trong bài là hằng mẫu, không lấy từ nội dung trang khác.

Với danh sách mới có thứ tự placeholder, events, storage, mã cũ events cho value events và index 1; mã cũ dom cho placeholder, value rỗng và index 0. Đổi nhãn events thành “Bài sự kiện” chỉ đổi label; mã vẫn events. Có thể dùng chính replaceTopics với các record { id, label } đã nêu rồi snapshot để đối chiếu. Điều quyết định là phép kiểm tra mã sau khi đổi tập option, không phải chép lại index cũ.

### Đáp án Bài 4. Lệnh mới dùng chung ranh giới

Thêm nút type button có id lab-review vào fieldset của một bản demo mới. Trong cùng module, lấy tham chiếu bằng get, thêm nó vào writeButtons trước lần updateWriteButtons khởi tạo và đăng ký bằng listen như các nút khác. Callback gọi perform đúng một lần; action gán name.value thành “Ôn DOM”, count.value thành “4” và topic.value thành “dom”.

Snapshot ngay sau callback phải báo ba current tương ứng; trên bản mới, scriptCommands bằng 1, inputEvents và changeEvents vẫn 0. Dùng cùng controller làm đăng ký mới cũng bị abort khi dispose; thêm vào writeButtons làm nút khóa trong composition. Không gán defaultValue trong action vì yêu cầu chỉ thay giá trị hiện tại. Không phát thêm input giả để “buộc render”: perform đã chịu trách nhiệm đó.

### Đáp án Bài 5. Số hợp lệ và bản nháp nguyên vẹn

Với number control có min 1, max 8, step 1 trong fixture:

| Raw sau phép gán hợp lệ về cú pháp | valueAsNumber | numberOrNull của snapshot | validForDemo |
| --- | --- | --- | --- |
| Chuỗi rỗng | NaN | null | false |
| 0 | 0 | 0 | false |
| 2 | 2 | 2 | true |
| 2.5 | 2.5 | 2.5 | false |
| 9 | 9 | 9 | false |

NumberOrNull chỉ biểu diễn khả năng đọc số hữu hạn, không tự xác nhận quy tắc. Chẳng hạn 9 đọc được nhưng ngoài miền; 2.5 đọc được nhưng không là số nguyên theo yêu cầu. Trong JSON, chủ động dùng null cho nhánh không đọc được để nhãn dữ liệu không hứa có một số.

Với textarea mới có default “Dòng gốc”, chọn hai dòng cụ thể “A”, “B” và gán current bằng chuỗi có một LF ở giữa. Current là hai dòng đó; default vẫn “Dòng gốc”; current.length bằng 3 UTF-16 code unit. Không thay default, trim hay chuẩn hóa dấu để làm current trông giống mốc. Nếu thay bằng một câu tiếng Việt khác, phải tính từ chuỗi thực của ca đó chứ không tái dùng số 3. IME, paste và lựa chọn văn bản cần được thử riêng trong trình duyệt thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao dirty value flag của nền tảng không đủ trả lời “bản nháp đã lưu chưa” của ứng dụng?
2. Sau khi gán một giá trị số ngoài max, vì sao cần đọc lại cả raw, số và tính hợp lệ thay vì giả định trình duyệt đã kẹp miền?
3. Chọn option đang mang thuộc tính selected trong markup có luôn lấy đúng lựa chọn hiện tại không? Vì sao?
4. Array.from(select.options) khác snapshot record nguyên thủy ở điểm nào khi option sau đó đổi nhãn?
5. Vì sao snapshot nên có lý do lần đọc và bộ đếm lệnh riêng, thay vì một tổng “số thay đổi” dùng chung?
6. Khóa fieldset sau dispose có thay thế việc gỡ listener và thu hồi quyền cập nhật không? Lệnh khôi phục của demo có phải reset toàn bộ ứng dụng không?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Cờ nền tảng điều khiển mối liên hệ giữa giá trị hiện tại với thuộc tính mặc định, không biết đích lưu hay kết quả máy chủ. Ứng dụng phải giữ mốc đã lưu phù hợp và so sánh theo quy tắc riêng.
2. Setter và value sanitization không phải hợp đồng tự chữa mọi lỗi miền. Một số như 9 có thể đọc lại được nhưng invalid theo max; giữ ba lớp dữ kiện giúp báo lỗi mà không bịa nội dung người dùng.
3. Không. Thuộc tính selected phản ánh mặc định qua defaultSelected, còn option.selected phản ánh hiện tại; người dùng đổi lựa chọn không buộc markup đổi theo. Hỏi selectedOptions hoặc selectedIndex đã kiểm tra.
4. Mảng thứ nhất chỉ chụp danh sách tham chiếu; các node vẫn có thể đổi. Record chứa chuỗi và boolean đã map giữ giá trị của các field ở lần đọc đó, phù hợp lịch sử dữ liệu.
5. Các đường cập nhật có ý nghĩa khác nhau: một lệnh có nhiều setter, input không đếm ký tự và change phụ thuộc bước xác nhận. Lý do đọc giúp giải thích snapshot mà không trộn quan sát với số lệnh đã chạy.
6. Không: disabled là chính sách tương tác, còn listener/công việc có vòng đời riêng. Demo abort và kiểm tra disposed; khôi phục dựng lại dữ liệu được công bố nhưng vẫn giữ lịch sử bộ đếm, không khẳng định quay ngược toàn bộ ứng dụng.

</details>

## Checklist trước khi xuất bản

- [ ] Phép đọc current dùng property phù hợp, không lấy thuộc tính HTML làm bản nháp.
- [ ] Mốc default được đổi bằng ý định riêng, không bị mỗi lần render sửa ngầm.
- [ ] Số trống, 0, 2, 2.5 và 9 cho kết luận đúng theo miền 1–8.
- [ ] Placeholder rỗng và không có lựa chọn được phân biệt bằng index cùng số option chọn.
- [ ] Mã option được khai báo ổn định; đổi nhãn không đổi mã nghiệp vụ.
- [ ] Danh sách thay theo mã, từ chối mã trùng và xử lý mã đã biến mất rõ ràng.
- [ ] Đường ghi bằng mã readback ngay; không giả tăng input/change để đồng bộ UI.
- [ ] Snapshot cần giữ là record nguyên thủy, không Event hoặc mảng node sống.
- [ ] Composition không bị nút ghi đè; đã thử IME và dán cùng câu mẫu trên môi trường thật nếu cần kết luận về IME.
- [ ] Nội dung tóm tắt được hiển thị bằng textContent, không sửa ngược control để render.
- [ ] Dispose thu hồi mọi đăng ký của instance, khóa control và giữ snapshot cuối theo hợp đồng.
- [ ] Bảng nghiệm thu phân biệt khôi phục dữ liệu demo, reset native và kiểm thử mô phỏng; không có dữ liệu lưu hoặc gửi đi.

## Kết luận

Một cách làm nhất quán là đọc trạng thái hiện tại bằng property phù hợp, giữ mốc mặc định như một quyết định riêng và coi mỗi lần ghi bằng mã là một lệnh cần readback.

Với select, cần thêm câu hỏi về lựa chọn và danh sách: mã nào đang được chọn, option nào tồn tại, và chính sách nào áp dụng khi mã cũ biến mất. Với văn bản và số, đừng hy sinh bản nháp chỉ để có một model trông luôn hợp lệ. Khi hai đường nhập của người dùng và cập nhật bằng mã cùng đi qua một phép đồng bộ rõ ràng, UI dễ kiểm tra và dễ giải thích hơn.

## Tài liệu tham khảo

- [WHATWG HTML: input](https://html.spec.whatwg.org/multipage/input.html#the-input-element): cơ chế value, mặc định và trạng thái nội bộ của control.
- [WHATWG HTML: select, option và textarea](https://html.spec.whatwg.org/multipage/form-elements.html): nguồn chuẩn cho chọn lựa và chỉnh sửa nhiều dòng.
- [MDN: input.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/value) và [input.defaultValue](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/defaultValue): đối chiếu bản hiện tại với mốc từ thuộc tính HTML.
- [MDN: valueAsNumber](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/valueAsNumber): đọc số và trường hợp NaN, không nhầm với kiểm tra miền nghiệp vụ.
- [MDN: textarea.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/value) và [textarea.defaultValue](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/defaultValue): hai lớp nội dung của control nhiều dòng.
- [MDN: select.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/value), [selectedIndex](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/selectedIndex) và [selectedOptions](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/selectedOptions): phân biệt mã, vị trí và tập option hiện tại.
- [MDN: option.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLOptionElement/value), [option.selected](https://developer.mozilla.org/en-US/docs/Web/API/HTMLOptionElement/selected) và [Option()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLOptionElement/Option): mã ổn định, lựa chọn hiện tại và dựng option bằng API DOM.
- [MDN: select.options](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/options): collection option của select, dùng đúng khi tạo snapshot.
- [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event) và [change event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/change_event): chọn thời điểm đọc thay vì đoán từ số phím.
- [MDN: form.reset()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset): hiểu phạm vi khôi phục mặc định, không coi là reset toàn bộ ứng dụng.
