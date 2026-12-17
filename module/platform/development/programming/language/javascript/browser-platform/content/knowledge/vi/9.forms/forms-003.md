# Giá trị checkbox, radio, trường nhiều lựa chọn và nhóm trường

> **Trọng tâm bài học:** Đọc và cập nhật checkbox, radio và select nhiều lựa chọn theo đúng hình dạng Boolean, một mã hoặc mảng mã. **Nguyên tắc cốt lõi:** Trạng thái DOM, dữ liệu khả dụng theo chính sách và entry list là ba lớp khác nhau; vô hiệu hóa một lựa chọn không đồng nghĩa xóa trạng thái đã chọn.

## Mục tiêu học tập

- Phân biệt checked/value/defaultChecked và selected/defaultSelected bằng đầu ra trước, sau cập nhật và reset.
- Chụp mảng checkbox hoặc option theo thứ tự control mà không làm mất tên lặp.
- Xác định đúng nhóm radio từ name, form owner và cây, không suy từ fieldset.
- Tính trạng thái master từ tập checkbox khả dụng, kể cả khi tập đó rỗng.
- Đối chiếu trạng thái DOM với hiệu lực disabled và các mảng entry của FormData.
- Thiết kế đường refresh và cleanup để bản đọc không bị cũ hoặc cập nhật sau khi gỡ view.

Một trang chọn cách học có thể trông rất đơn giản: vài dấu tích, một nhóm tốc độ và một danh sách buổi học. Nhưng câu hỏi “giá trị của nhóm này là gì?” không có chung một đáp án cho mọi loại control. Một checkbox có **trạng thái Boolean** và **chuỗi value** riêng. Một nhóm radio biểu diễn một lựa chọn trong tập giá trị. Một select nhiều lựa chọn trả về một tập option đang chọn. Một fieldset gom ngữ nghĩa và có thể vô hiệu hóa control, nhưng không tự biến chúng thành một object dữ liệu.

Bài này dùng JavaScript trong trình duyệt để chuyển đúng các trạng thái ấy thành dữ liệu phục vụ giao diện. Ví dụ là một bảng tùy chọn học tập cục bộ, không gửi biểu mẫu, không lưu vào thiết bị và không cần tài khoản. Kiến thức nền cần có là tìm phần tử DOM, mảng, hàm, sự kiện `change` và cú pháp HTML của form. Khi đọc bài, luôn giữ riêng ba câu hỏi: **đang được chọn gì, đang được phép tham gia gì, và danh sách entry của form chứa gì?**

## 1. Chọn hình dạng dữ liệu trước khi đọc control

Với một control duy nhất, dùng `.value` thường có vẻ đủ. Với các nhóm lựa chọn, cách đọc đó rất dễ làm mất dữ liệu hoặc đổi sai ý nghĩa.

| Ý định trong ví dụ | Control | Dữ liệu ứng dụng phù hợp | Điều không nên suy ra |
| --- | --- | --- | --- |
| Có bật phụ đề hay không | Một checkbox | `true` hoặc `false` | Chuỗi `"yes"` không chứng minh đang bật |
| Chọn các chủ đề muốn xem | Nhiều checkbox cùng tên | Mảng mã, có thể rỗng | Cùng `name` không làm checkbox loại trừ nhau |
| Chọn một nhịp học | Radio cùng nhóm | Một mã hoặc trạng thái chưa chọn | Đọc `.value` của radio đầu tiên không tìm ra nút đang chọn |
| Chọn nhiều buổi | `select multiple` | Mảng mã option theo thứ tự option | `.value` của select không trả về toàn bộ mảng |
| Bật/tắt nhóm tài liệu bổ sung | `fieldset disabled` | Chính sách nhóm cộng với trạng thái từng control | Disabled không đồng nghĩa dữ liệu cũ đã bị xóa |
| Hiển thị “chọn một phần” | Checkbox tổng hợp | Dữ kiện dẫn xuất từ các checkbox con | `indeterminate` không phải một giá trị thứ ba được gửi thay `checked` |

Trong ứng dụng học tập của bài, thứ tự các mã chủ đề và buổi học là thứ tự control trong tài liệu, không phải thứ tự người học bấm. Nếu nghiệp vụ cần xếp hạng ưu tiên theo thứ tự chọn, phải có một cấu trúc thứ tự riêng và một cách để người dùng xem, sửa thứ tự đó. Không thể khôi phục lịch sử thao tác chỉ từ tập dấu tích hiện tại.

Một hợp đồng tốt cũng quyết định cách biểu diễn “không chọn”: phụ đề là `false`, chủ đề là `[]`, radio chưa chọn là `null`. Các giá trị này khác nhau về kiểu và mục đích. Đừng để chúng vô tình cùng trở thành chuỗi rỗng rồi buộc phần còn lại của chương trình đoán nghĩa.

### Luồng đọc ba lớp trong một lần refresh

Sơ đồ mô tả chính sách của phòng thử: gate quyết định khả năng dùng nhóm bổ sung; master là kết quả dẫn xuất, không phải nguồn dữ liệu của các ô con. Hai nguồn gọi refresh cùng hội tụ về một lần đọc hiện tại.

```mermaid
flowchart TD
    A["Người dùng đổi lựa chọn native"] --> C["Yêu cầu refresh của instance"]
    B["Nạp mẫu bằng property rồi gọi refresh"] --> C
    C --> D{"Instance còn hoạt động?"}
    D -->|Không| X["Không đọc hoặc ghi báo cáo"]
    D -->|Có| E["Tính extra.disabled từ gate"]
    E --> F["Lấy mới tập checkbox chủ đề khả dụng"]
    F --> G["Tính checked, indeterminate và disabled của master"]
    G --> H["Chụp trạng thái DOM thành Boolean, mã và mảng"]
    H --> I["Áp dụng điều kiện khả dụng vào bản eligible"]
    I --> J["Dựng FormData và lấy đủ entry trùng tên"]
    J --> K["Hiển thị ba lớp bằng textContent"]
    R["Yêu cầu reset"] --> S["Xếp một lần đọc trạng thái thực sau reset"]
    S --> C
    T["Chủ sở hữu dispose"] --> U["Đặt disposed và gỡ bảy listener"]
    U --> X
```

## 2. Checkbox: phân biệt checked, value và mặc định

### Trạng thái hiện tại khác với giá trị đi kèm

Xét một checkbox phụ đề có `value="yes"`. Khi bỏ tích, `.value` vẫn là `"yes"`; điều thay đổi là `.checked`. Dùng `Boolean(box.value)` sẽ cho `true` cho cả hai trạng thái, vì chuỗi đó không rỗng.

```html
<label>
  <input id="caption-example" type="checkbox" name="captions" value="yes" checked>
  Bật phụ đề
</label>
```

```js
const box = document.querySelector("#caption-example");

const enabled = box.checked;
const payloadWhenChecked = box.value;

box.checked = false;
console.log(box.checked); // false
console.log(box.value);   // "yes"
```

Đối với một nhóm checkbox chủ đề, value nên là mã ổn định như `dom` hoặc `events`, còn nhãn tiếng Việt phục vụ người đọc. Đổi nhãn “Sự kiện” thành “Hệ thống sự kiện” không nên làm mã dữ liệu đổi theo. Luôn ghi value một cách có chủ đích: checkbox và radio không có thuộc tính value thường mang chuỗi mặc định `"on"`, không phải mã của nhãn. [MDN: checkbox](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/checkbox)

### Thuộc tính checked trong HTML không theo dõi từng lần bấm

`.checked` biểu diễn hiện tại. `.defaultChecked` phản ánh thuộc tính nội dung `checked` và tham gia xác định mặc định khi reset. Sau khi người dùng đổi trạng thái, đọc `getAttribute("checked")` không phải cách hỏi ô còn đang được chọn không.

Khi chỉ muốn cập nhật lựa chọn hiện tại, gán `.checked`. Khi thật sự muốn thay mặc định cho những lần reset sau, đó là quyết định khác, cần ghi rõ trong thiết kế. Ví dụ chính bên dưới giữ nguyên các mặc định HTML; nút nạp mẫu chỉ đổi trạng thái hiện tại. [MDN: checked](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checked)

Gán `.checked` bằng JavaScript không có nghĩa một sự kiện `change` của người dùng đã xảy ra. Hàm nạp mẫu phải gọi đường đồng bộ giao diện dùng chung sau khi ghi. Không phát giả một loạt click để mô phỏng việc nạp trạng thái: click còn có hợp đồng kích hoạt và có thể gọi các handler khác không thuộc mục đích này.

### Indeterminate là trạng thái tổng hợp, không phải phép suy ra tự động

Một checkbox “Chọn mọi chủ đề khả dụng” có thể có ba cách trình bày:

- Không ô khả dụng nào được chọn: `checked=false`, `indeterminate=false`.
- Chọn một phần: `checked=false`, `indeterminate=true`.
- Chọn hết: `checked=true`, `indeterminate=false`.

Ứng dụng phải tự tính lại hai property đó sau thay đổi của các ô con. Không có liên kết tự động chỉ vì checkbox tổng nằm trong legend hay có nhãn “tất cả”. `indeterminate` độc lập với `checked`; một ô có thể đồng thời mang cả hai property là true, dù chính sách của ví dụ không dùng tổ hợp ấy. Việc có xuất hiện trong entry list vẫn phụ thuộc checkedness và các điều kiện của control, không phụ thuộc nét gạch ở checkbox. [MDN: indeterminate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/indeterminate)

Quan trọng hơn công thức là **vũ trụ được đếm**. Bài mẫu chỉ đếm các checkbox chủ đề hiện còn khả dụng. Ô `forms` được chọn sẵn nhưng disabled sẽ được giữ nguyên khi bấm chọn tất cả; nó không làm mẫu tổng hợp báo “chưa đủ” khi tất cả ô được phép sửa đã chọn.

## 3. Radio: một lựa chọn trong một nhóm được xác định đúng

Checkbox cùng tên vẫn độc lập. Radio cùng nhóm thì loại trừ nhau. Nhóm radio không được quyết định chỉ bằng khung fieldset bao quanh. Các điều kiện nền tảng gồm cùng cây, cùng form owner hoặc đều không có form owner, và tên không rỗng khớp nhau. Vì vậy hai fieldset trong cùng form vẫn có thể vô tình dùng chung một nhóm nếu đặt cùng tên radio. Ngược lại, cùng tên ở hai form owner khác nhau không tự thành một nhóm chung. [WHATWG: radio button state](https://html.spec.whatwg.org/multipage/input.html#radio-button-state-(type=radio))

Ví dụ chọn nhịp học có các mã `slow`, `steady`, `fast`. Việc một radio đầu tiên có value `slow` chỉ cho biết mã của lựa chọn ấy. Để biết đang chọn gì, tìm nút có `.checked`, rồi mới lấy value của nút đó. Nếu hợp đồng cho phép chưa chọn, giữ `null` thay vì chọn đại nút đầu.

Một collection nhiều control trùng tên có thể là `RadioNodeList`. `.value` của nó hỗ trợ việc đọc radio đang chọn và gán một value để chọn radio tương ứng. Nó **không phải** phép gom value của các checkbox cùng tên. Với collection không có radio được chọn, kết quả có thể là chuỗi rỗng; nếu mã hợp lệ của hệ thống cũng có chuỗi rỗng, cách đọc ấy không đủ phân biệt các trường hợp. [MDN: RadioNodeList.value](https://developer.mozilla.org/en-US/docs/Web/API/RadioNodeList/value)

`form.elements.namedItem(name)` cũng không luôn trả cùng một hình dạng: có thể không tìm thấy, tìm một phần tử, hoặc tìm nhiều phần tử. Đoạn đọc trong ví dụ chính không giả định mọi nhóm đều có đúng hai nút; nó duyệt collection của form và lọc theo kiểu, name và owner. [MDN: namedItem()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormControlsCollection/namedItem)

Radio có thể đang checked nhưng không còn khả dụng. Đối với bản mô tả đầy đủ trạng thái, ta vẫn muốn thấy mã của nó. Đối với lựa chọn đang được phép dùng, ta cần thêm chính sách disabled. Hai đầu ra đó không nên lẫn nhau. Cũng không nên tự chọn một radio khác chỉ để che việc cấu hình hiện tại không còn phù hợp; hãy quyết định rõ là giữ để giải thích, yêu cầu chọn lại, hay chọn mặc định mới có thông báo.

## 4. Select nhiều lựa chọn: đọc mảng, không đọc một chuỗi

`select.value` cho value của option được chọn đầu tiên theo thứ tự option, hoặc chuỗi rỗng nếu không có. Điều đó vẫn đúng khi select có `multiple`; nó không đổi kiểu thành mảng. Đọc đủ lựa chọn bằng `selectedOptions`, sau đó chuyển thành mảng dữ liệu tại thời điểm cần dùng. [WHATWG: select](https://html.spec.whatwg.org/multipage/form-elements.html#the-select-element)

```js
function snapshotSelectedValues(select) {
  return Array.from(select.selectedOptions, option => option.value);
}

function setSelectedValues(select, values) {
  const wanted = new Set(values);
  for (const option of select.options) {
    option.selected = wanted.has(option.value);
  }
}
```

Hai hàm trên chỉ đọc/ghi selectedness; chúng chưa áp dụng chính sách “khả dụng” hay kiểm tra mã đầu vào. Trong ví dụ thực tế, bộ mã cho phép phải được xác định trước khi cập nhật. Nếu đang xử lý select đơn, không dùng hàm đặt nhiều lựa chọn này rồi kỳ vọng nó giữ được một tập.

`selectedOptions` là một collection các option đang chọn, không chứa các node `optgroup`. Việc `Array.from(..., option => option.value)` hoàn tất ngay tạo snapshot chuỗi; giữ nguyên collection để đọc sau sẽ không có cùng ý nghĩa. Nếu vừa bỏ chọn vừa duyệt chính một collection sống đang co lại, có thể bỏ sót phần tử. Khi cần bỏ hết, duyệt `select.options` và ghi `option.selected=false`, hoặc chụp mảng option trước. [MDN: selectedOptions](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/selectedOptions)

Tương tự checkbox, `option.selected` là hiện tại, còn `defaultSelected` liên quan thuộc tính selected mặc định. Nạp một bộ mã lựa chọn không nên âm thầm sửa mặc định reset. [MDN: option.selected](https://developer.mozilla.org/en-US/docs/Web/API/HTMLOptionElement/selected)

Một option đang selected không nhất thiết là option sẽ được đưa vào entry list: option disabled hoặc nằm trong optgroup disabled có quy tắc riêng. Bản snapshot DOM có thể cần giữ dấu vết đó để giải thích vì sao giá trị bị loại. Đừng dùng `selectedOptions.length > 0` như bằng chứng đã có ít nhất một lựa chọn nghiệp vụ hợp lệ.

## 5. Nhóm ngữ nghĩa, nhóm loại trừ và nhóm dữ liệu là ba lớp

### Fieldset và legend giúp người đọc hiểu câu hỏi chung

Các checkbox cùng trả lời “Muốn xem những chủ đề nào?” nên có caption nhóm rõ ràng và label cho từng checkbox. Radio trả lời câu hỏi khác nên ở nhóm ngữ nghĩa khác. `fieldset`/`legend` mang ý nghĩa nhóm cho người sử dụng và công nghệ hỗ trợ; không thay thế tên riêng của từng điều khiển. [W3C WAI: Grouping Controls](https://www.w3.org/WAI/tutorials/forms/grouping/)

Không đặt mọi nhãn vào một legend dài rồi bỏ label của các ô. Người dùng cần biết cả câu hỏi nhóm lẫn lựa chọn hiện tại. Cũng không cần tự mô phỏng radio bằng div và bàn phím khi control native đã phù hợp yêu cầu.

### Disabled giữ dữ liệu, nhưng thay khả năng tham gia

Khi fieldset disabled, các control hậu duệ chịu ảnh hưởng, với ngoại lệ cho các control thuộc legend con đầu tiên. `.disabled` trên input phản ánh thuộc tính disabled riêng của input; nó có thể là false trong khi input vẫn bị vô hiệu hóa do fieldset. Với input trong bài, `input.matches(":disabled")` diễn tả câu hỏi hiệu lực tốt hơn việc chỉ nhìn `.disabled`. Đây không phải lời khuyên thay mọi kiểm tra option bằng cùng một selector: option và optgroup có quan hệ disabled riêng cần xét. [WHATWG: fieldset](https://html.spec.whatwg.org/multipage/form-elements.html#the-fieldset-element)

Trong phòng thử, checkbox tài liệu ghi chú vẫn checked khi nhóm bổ sung bị tắt. Phần đọc trạng thái phải thấy điều này, trong khi phần dữ liệu được phép dùng và entry list không nhận nó. Nếu bật lại nhóm, lựa chọn cũ hiện lại. Đây là chính sách **tạm ngừng nhưng giữ lựa chọn**, không phải xóa lựa chọn.

CSS `display:none` hoặc thuộc tính `hidden` không tự có cùng hợp đồng với disabled. Nếu một nhóm bị ẩn nhưng control còn được phép tham gia form, dữ liệu của nó có thể vẫn nằm trong entry list. Hãy chọn chính sách theo nghiệp vụ, không dựa vào việc mắt có nhìn thấy hay không.

### FormData là danh sách entry, không phải model hoàn chỉnh

`new FormData(form)` dựng một snapshot entry list theo quy tắc form. Checkbox/radio không checked và control disabled bị loại; một select có thể tạo nhiều entry trùng tên. Cách đọc đó hữu ích để đối chiếu, nhưng không thể từ sự vắng mặt mà kết luận duy nhất là người dùng chọn false. Có thể control disabled, thiếu name, hoặc không tham gia theo quy tắc khác. [WHATWG: constructing the entry list](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constructing-the-entry-list)

Dùng `getAll("topic")` để giữ nhiều giá trị cùng tên. `get("topic")` chỉ trả một giá trị, còn biến toàn bộ entry thành object thông thường có thể làm mất khóa lặp. `getAll()` trả mảng rỗng nếu không có entry tương ứng; đó không phải lỗi API. [MDN: FormData.getAll()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/getAll)

Để cập nhật một model cục bộ có Boolean và mảng rõ ràng, đọc theo schema của ứng dụng. Để đối chiếu entry list, dùng FormData. Không trộn hai việc rồi gắn nhãn chung là “JSON của form”.

## 6. Ví dụ hoàn chỉnh: phòng thử giá trị nhóm lựa chọn

Tạo một file `group-values.html` với toàn bộ mã sau và mở trong trình duyệt hiện đại. Trang không tải thư viện, không gọi mạng, không lưu dữ liệu. Chỉ dùng các mã chủ đề và buổi học giả có sẵn. Mọi nút lệnh đều có type rõ ràng; không có nút gửi form.

Dữ kiện ban đầu:

- Chủ đề `dom` checked và khả dụng; `events` chưa chọn; `forms` checked nhưng disabled.
- Nhịp học là `steady`; phụ đề được bật.
- Hai buổi `mon`, `wed` được chọn. Buổi `fri` nằm trong optgroup disabled.
- Nhóm bổ sung đang disabled, nhưng checkbox `notes` bên trong vẫn checked.
- Checkbox tổng hợp chỉ quản lý `dom` và `events`; nó phải hiện trạng thái chọn một phần.

Kết quả để đối chiếu là ba phần riêng: trạng thái DOM, dữ liệu đang khả dụng theo chính sách mẫu, và các mảng entry của FormData. Nhãn có thể khác giữa nền tảng, nhưng những giá trị dữ liệu này không phụ thuộc cách vẽ checkbox.

### Hợp đồng đầu ra để nghiệm thu

Từ trang mới, các hàng dưới là những ca độc lập, trừ hàng có chuỗi thao tác được nêu rõ. JSON là snapshot ở thời điểm refresh, không phải lịch sử lựa chọn hay bằng chứng biểu mẫu đã được gửi.

| Đầu vào hoặc thao tác | Đầu ra cụ thể |
| --- | --- |
| Khởi tạo với dữ kiện HTML gốc | dom.topicChecked là ["dom", "forms"]; eligible.topics và entries.topic là ["dom"]; master checked false, indeterminate true |
| Bỏ tích phụ đề từ trạng thái đầu | captionsValue vẫn "yes"; captionsChecked và eligible.captions false; entries.captions là [] |
| Bật gate từ trang mới | notesChecked true; notesEffectivelyDisabled false; entries.notes là ["summary"] |
| Nạp mẫu từ trang mới | DOM chủ đề là ["events", "forms"], eligible/entry chủ đề là ["events"]; pace fast; captions false; slots ["mon", "wed"]; notes khả dụng và checked |
| Nạp mẫu rồi yêu cầu reset không bị hủy | Sau lần đọc muộn, các lựa chọn trở về mặc định HTML; gate false và nhóm ghi chú bị vô hiệu hóa |
| Gỡ rồi đổi radio bằng thao tác native | Control còn đổi nhưng JSON giữ snapshot cuối; không có refresh đến muộn |

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử giá trị nhóm</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; max-width: 60rem;
      margin: 2rem auto; padding: 0 1rem; color: #16283b; }
    fieldset { margin-block: 1rem; border: 1px solid #7b8ea5; }
    legend { font-weight: 650; }
    label { display: block; margin-block: .45rem; }
    button, select { font: inherit; }
    button { padding: .5rem .75rem; margin: .25rem; }
    select { min-width: 16rem; max-width: 100%; }
    :focus-visible { outline: 3px solid #005fbe; outline-offset: 3px; }
    pre { padding: 1rem; background: #eef3f8; white-space: pre-wrap;
      overflow-wrap: anywhere; }
    .hint { color: #354c65; }
  </style>
</head>
<body>
<section id="lab" aria-labelledby="lab-title">
  <h1 id="lab-title">Giá trị nhóm lựa chọn</h1>
  <p>Phòng thử cục bộ. Không nhập thông tin cá nhân; trang không gửi dữ liệu.</p>
  <form id="choice-form">
    <fieldset>
      <legend>Chủ đề muốn xem</legend>
      <label><input id="all-topics" type="checkbox"> Chọn mọi chủ đề khả dụng</label>
      <label><input type="checkbox" name="topic" value="dom" checked> DOM</label>
      <label><input type="checkbox" name="topic" value="events"> Sự kiện</label>
      <label><input type="checkbox" name="topic" value="forms" checked disabled>
        Biểu mẫu, lựa chọn được giữ nhưng hiện chưa khả dụng</label>
    </fieldset>
    <fieldset>
      <legend>Nhịp học</legend>
      <label><input type="radio" name="pace" value="slow"> Chậm</label>
      <label><input type="radio" name="pace" value="steady" checked> Vừa</label>
      <label><input type="radio" name="pace" value="fast"> Nhanh</label>
    </fieldset>
    <label><input id="captions" type="checkbox" name="captions" value="yes" checked>
      Bật phụ đề</label>
    <label for="slots">Buổi học, có thể chọn nhiều</label>
    <p id="slots-help" class="hint">Dùng cách chọn nhiều của nền tảng, hoặc nút Nạp mẫu.
      Không xem thứ tự bấm là thứ tự ưu tiên.</p>
    <select id="slots" name="slot" multiple size="4" aria-describedby="slots-help">
      <option value="mon" selected>Thứ hai</option>
      <option value="tue">Thứ ba</option>
      <option value="wed" selected>Thứ tư</option>
      <optgroup label="Chưa mở" disabled>
        <option value="fri">Thứ sáu</option>
      </optgroup>
    </select>
    <label><input id="use-extra" type="checkbox"> Cho phép nhóm bổ sung</label>
    <fieldset id="extra-group" disabled>
      <legend>Tài liệu bổ sung</legend>
      <label><input id="notes" type="checkbox" name="notes" value="summary" checked>
        Ghi chú tóm tắt</label>
    </fieldset>
    <div>
      <button id="preset" type="button">Nạp mẫu sự kiện</button>
      <button id="restore" type="button">Về mặc định HTML</button>
      <button id="read" type="button">Đọc lại hiện tại</button>
    </div>
  </form>
  <p id="notice" role="status"></p>
  <h2>Ba cách nhìn, không gọi mạng</h2>
  <pre id="snapshot"></pre>
  <button id="stop" type="button">Gỡ hành vi của phòng thử</button>
</section>
<script type="module">
function mountChoiceLab(root) {
  const find = selector => {
    const node = root.querySelector(selector);
    if (!node) throw new Error(`Thiếu phần tử: ${selector}`);
    return node;
  };
  const form = find("#choice-form");
  const master = find("#all-topics");
  const captions = find("#captions");
  const slots = find("#slots");
  const gate = find("#use-extra");
  const extra = find("#extra-group");
  const notes = find("#notes");
  const preset = find("#preset");
  const restore = find("#restore");
  const read = find("#read");
  const stop = find("#stop");
  const notice = find("#notice");
  const output = find("#snapshot");
  const registrations = [];
  let disposed = false;
  let refreshQueued = false;

  function listen(target, type, callback) {
    target.addEventListener(type, callback);
    registrations.push([target, type, callback]);
  }

  function inputs(name, type) {
    return Array.from(form.elements).filter(element =>
      element instanceof HTMLInputElement &&
      element.form === form && element.name === name && element.type === type
    );
  }

  function availableTopics() {
    return inputs("topic", "checkbox").filter(element => !element.matches(":disabled"));
  }

  function enabledOption(option) {
    return !option.disabled && !option.closest("optgroup[disabled]");
  }

  function syncMaster() {
    const members = availableTopics();
    const count = members.filter(element => element.checked).length;
    master.disabled = members.length === 0;
    master.checked = members.length > 0 && count === members.length;
    master.indeterminate = count > 0 && count < members.length;
  }

  function readState() {
    const topics = inputs("topic", "checkbox");
    const paces = inputs("pace", "radio");
    const chosenPace = paces.find(element => element.checked);
    const selected = Array.from(slots.selectedOptions);
    const data = new FormData(form);
    return {
      dom: {
        topicChecked: topics.filter(element => element.checked).map(element => element.value),
        paceChecked: chosenPace ? chosenPace.value : null,
        captionsChecked: captions.checked,
        captionsValue: captions.value,
        slotSelected: selected.map(option => option.value),
        notesChecked: notes.checked,
        notesOwnDisabled: notes.disabled,
        notesEffectivelyDisabled: notes.matches(":disabled"),
        master: { checked: master.checked, indeterminate: master.indeterminate }
      },
      eligible: {
        topics: availableTopics().filter(element => element.checked).map(element => element.value),
        pace: chosenPace && !chosenPace.matches(":disabled") ? chosenPace.value : null,
        captions: !captions.matches(":disabled") && captions.checked,
        slots: slots.matches(":disabled") ? [] :
          selected.filter(enabledOption).map(option => option.value),
        notes: !notes.matches(":disabled") && notes.checked
      },
      entries: {
        topic: data.getAll("topic"),
        pace: data.getAll("pace"),
        captions: data.getAll("captions"),
        slot: data.getAll("slot"),
        notes: data.getAll("notes")
      }
    };
  }

  function refresh(reason) {
    if (disposed) return;
    extra.disabled = !gate.checked;
    syncMaster();
    output.textContent = JSON.stringify(readState(), null, 2);
    notice.textContent = reason;
  }

  function onChange(event) {
    if (disposed) return;
    if (event.target === master) {
      for (const member of availableTopics()) member.checked = master.checked;
    }
    refresh("Đã đọc trạng thái hiện tại. Không gửi dữ liệu.");
  }

  function applyPreset() {
    if (disposed) return;
    for (const member of availableTopics()) member.checked = member.value === "events";
    for (const member of inputs("pace", "radio")) member.checked = member.value === "fast";
    captions.checked = false;
    const wanted = new Set(["mon", "wed"]);
    for (const option of slots.options) {
      option.selected = enabledOption(option) && wanted.has(option.value);
    }
    gate.checked = true;
    notes.checked = true;
    refresh("Đã nạp mẫu: Sự kiện, Nhanh, hai buổi và ghi chú. Mặc định HTML không đổi.");
  }

  function onReset() {
    if (disposed || refreshQueued) return;
    refreshQueued = true;
    queueMicrotask(() => {
      refreshQueued = false;
      if (!disposed) refresh("Đã đọc lại sau yêu cầu reset.");
    });
  }

  function onSubmit(event) {
    event.preventDefault();
    if (!disposed) notice.textContent = "Phòng thử không gửi biểu mẫu.";
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    for (const [target, type, callback] of registrations) {
      target.removeEventListener(type, callback);
    }
    registrations.length = 0;
    for (const control of [master, gate, preset, restore, read, stop]) control.disabled = true;
    notice.textContent = "Đã gỡ hành vi. Bản đọc giữ nguyên; các lựa chọn native còn sửa được.";
  }

  listen(form, "change", onChange);
  listen(form, "reset", onReset);
  listen(form, "submit", onSubmit);
  listen(preset, "click", applyPreset);
  listen(restore, "click", () => { if (!disposed) form.reset(); });
  listen(read, "click", () => refresh("Đã đọc lại theo yêu cầu."));
  listen(stop, "click", dispose);
  refresh("Đã khởi tạo bản đọc cục bộ.");
  return Object.freeze({ refresh, dispose });
}

mountChoiceLab(document.querySelector("#lab"));
</script>
</body>
</html>
```

### Các quyết định thiết kế và nhánh biên

1. **Tách bản đọc khỏi chính sách lọc:** readState giữ trạng thái đang có, eligible chỉ lấy phần được phép dùng, FormData đối chiếu entry list. Vì vậy người học nhìn thấy lựa chọn bị loại thay vì mất dấu nó.
2. **Đếm tập khả dụng trước khi tính master:** ô forms đang khóa không bị master sửa. Tập rỗng có nghĩa master bị vô hiệu hóa, không có nghĩa đã “chọn hết” thành công.
3. **Một đường refresh cho mọi lệnh:** native change và nạp bằng mã dùng chung bộ đọc; không cần tạo click giả, không ghi lại các mặc định reset.
4. **Giữ node và chỉ thay văn bản báo cáo:** không dựng lại form để đồng bộ dữ liệu. Điều này tránh phá lựa chọn/focus chỉ vì cần nhìn JSON.
5. **Đóng quyền trước khi gỡ đăng ký:** dispose đặt cờ trước khi tháo listener; callback reset đã xếp cũng không còn quyền ghi khi chạy sau đó.

**Biên tập khả dụng rỗng:** trong một bản sao HTML, vô hiệu hóa cả dom và events, giữ forms checked/disabled. Khởi tạo phải cho master disabled true, checked false, indeterminate false; dom.topicChecked vẫn có dom/forms theo mặc định gốc, còn eligible.topics và entries.topic rỗng.

**Biên option bị khóa nhưng selected:** trong bản sao khác, cho fri selected bằng mã rồi gọi đường đọc. dom.slotSelected có thể chứa fri, nhưng eligible.slots và entries.slot không nhận fri vì optgroup của nó disabled. Đặt selected bằng script không tự thay đổi điều kiện tham gia của option.

### Đọc đầu ra ban đầu theo từng lớp

Ở `dom`, `topicChecked` là `["dom", "forms"]`, vì cả hai checkbox đều checked. Ở `eligible.topics` và `entries.topic` chỉ còn `["dom"]`, vì `forms` không khả dụng. Không có mâu thuẫn: ba phần trả lời ba câu hỏi khác nhau.

`dom.captionsValue` luôn là `"yes"`, kể cả khi bỏ tích phụ đề. Khi bỏ tích, `dom.captionsChecked` và `eligible.captions` thành false, còn `entries.captions` là mảng rỗng. Các trường ấy làm rõ sự khác nhau giữa Boolean ứng dụng và entry có điều kiện.

`notesOwnDisabled` ban đầu là false, nhưng `notesEffectivelyDisabled` là true. Checkbox ghi chú không có thuộc tính disabled riêng; fieldset đang gây ảnh hưởng. `dom.notesChecked` vẫn true trong khi `eligible.notes` false và `entries.notes` rỗng.

Trong bài mẫu, tên các control đều cố định và các giá trị là mã học tập. Hàm đọc không phải bộ giải mã cho HTML bất kỳ. Nếu trang được phép thêm nhóm mới, quy tắc đọc phải có schema và kiểm tra hình dạng tương ứng, chứ không chỉ thêm một `Object.fromEntries()` rồi coi mọi tên là dữ liệu hợp lệ.

### Vì sao chỉ một nơi cập nhật báo cáo?

Mọi lệnh của phòng thử đều đi qua `refresh()`. Khi người dùng đổi checkbox native, handler đọc trạng thái **sau thay đổi**. Khi nạp mẫu bằng mã, `applyPreset()` ghi các property, sau đó gọi refresh một lần. Không cần mỗi lần gán `.checked` lại phát một change tổng hợp.

`refresh()` không ghi ngược toàn bộ checkbox từ một model cũ. Nó chỉ đồng bộ fieldset bổ sung theo gate và checkbox tổng hợp theo các ô con. Đây là hai quan hệ dẫn xuất được chỉ rõ; các lựa chọn còn lại do control native giữ. Cách chia này giúp tránh vòng lặp trong đó người dùng vừa chọn thì lần render lại khôi phục lựa chọn cũ.

Mẫu không thay `innerHTML` của form. Các node đang giữ focus còn nguyên. Một bản đọc JSON bằng `textContent` không cần diễn giải các mã thành HTML và cũng không giữ tham chiếu DOM trong lịch sử. Trang không có lịch sử thao tác, chỉ có snapshot gần nhất.

### Nạp mẫu không sửa quyền của ô bị khóa

Nút Nạp mẫu chỉ đổi các checkbox chủ đề khả dụng. Vì thế `forms` bị khóa vẫn checked, không bị xóa vì không có trong mẫu `events`. Đây là chính sách cụ thể, không phải hành vi mặc định của API. Nếu mục tiêu sản phẩm là thay toàn bộ cấu hình kể cả dữ liệu tạm khóa, phải dùng một lệnh khác, mô tả khác và tiêu chí kiểm thử khác.

Nạp mẫu bật gate và đặt notes.checked = true trước khi refresh đồng bộ fieldset. Từ lúc nhóm khả dụng, ghi chú được đưa vào `eligible.notes` và `entries.notes`. Không có phép “gửi lại” nào: báo cáo mới chỉ là dữ liệu cục bộ ở thời điểm đọc.

### Reset cần đọc lại sau khi thao tác native hoàn tất

Sự kiện reset được phát trong quy trình reset trước khi mọi giá trị mặc định đã được phục hồi. Nếu đọc đồng bộ ngay trong listener rồi coi đó là bản cuối, giao diện tổng hợp có thể giữ dữ kiện trước reset. Mẫu xếp một microtask để đọc trạng thái sau lời gọi reset đồng bộ. Nó không khẳng định yêu cầu reset luôn thành công: một listener khác có thể hủy reset; bản đọc muộn vẫn phải đọc thực tế chứ không đoán giá trị. [WHATWG: Resetting a form](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#resetting-a-form), [MDN: reset event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset_event)

`fieldset.disabled` không được “reset hộ” theo gate của ứng dụng; `refresh()` chịu trách nhiệm tính lại nó. Tương tự, trạng thái indeterminate của checkbox tổng hợp được tính từ các ô con sau reset, không dựa vào việc trình duyệt có xóa nét gạch hay không.

Trong phòng thử không có listener khác hủy reset. Bấm Về mặc định HTML phải đưa `dom` và `forms` về checked, `events` về chưa chọn, radio về `steady`, phụ đề về bật, buổi về `mon`/`wed`, gate về false và nhóm ghi chú về disabled sau khi báo cáo được đọc lại.

### Gỡ hành vi khác với xóa control

`dispose()` thu hồi bảy đăng ký do lần mount này tạo, đặt cờ disposed trước khi gỡ, rồi khóa các nút lệnh của phòng thử. Các checkbox/radio/select native vẫn là HTML và còn có thể đổi bằng người dùng. Bản JSON giữ snapshot cuối, không còn là bản đang theo dõi. Dòng trạng thái nói rõ điều đó để không gây hiểu nhầm.

Một microtask reset đã xếp không thể bị xóa khỏi hàng đợi bằng `removeEventListener()`, nhưng cờ disposed ngăn nó ghi báo cáo đến muộn. Gọi dispose nhiều lần không tạo thêm thay đổi. Trong ứng dụng một trang, chủ sở hữu view cần gọi thao tác tương đương khi tháo view, không đợi cả tài liệu bị đóng.

## 7. Tự kiểm thử bằng các ca độc lập

Tải mới trang cho từng ca, trừ khi ca ghi rõ thao tác tiếp nối. Không cộng dồn state giữa các hàng. Các bước dưới là hướng dẫn chạy thử, không phải tuyên bố đã kiểm thử trên mọi trình duyệt hoặc công nghệ hỗ trợ.

| Ca | Thao tác | Đầu ra cần quan sát |
| --- | --- | --- |
| Mặc định | Không bấm gì | Chủ đề DOM: `dom, forms`; khả dụng và entry: `dom`; master indeterminate |
| Chọn hết khả dụng | Bấm checkbox tổng từ trạng thái ban đầu | `dom` và `events` checked; `forms` giữ nguyên; master checked, không indeterminate |
| Bỏ hết khả dụng | Sau ca trên, bấm master lần nữa | DOM chỉ còn `forms`; mảng chủ đề khả dụng và entry rỗng; master không checked |
| Đổi radio | Từ trang mới, chọn Nhanh | `paceChecked` và `entries.pace` cho `fast`; không có hai radio cùng checked |
| Bỏ phụ đề | Từ trang mới, bỏ tích Bật phụ đề | `.value` vẫn `yes`; Boolean false; mảng entry phụ đề rỗng |
| Bật nhóm | Từ trang mới, bật gate | Ghi chú giữ checked; hiệu lực disabled thành false; entry notes là `summary` |
| Tắt lại nhóm | Sau ca trên, tắt gate | Ghi chú vẫn checked, entry bị loại; bật lại không cần chọn lại ghi chú |
| Nạp rồi reset | Bấm Nạp mẫu, sau đó Về mặc định HTML | Báo cáo sau reset khớp dữ kiện mặc định, không còn nhóm ghi chú đang khả dụng |
| Gỡ | Bấm Gỡ hành vi rồi đổi radio native | Radio còn đổi; bản JSON không đổi và dòng trạng thái không nói đang theo dõi |

Với select multiple, dùng cơ chế của hệ điều hành để chọn `tue` và `wed`, bỏ `mon`, rồi quan sát mảng `slot`. Nếu tương tác đa chọn của nền tảng khác với bạn dự đoán, trước hết nhìn trạng thái option thật. Bài không cài lại cơ chế chọn nhiều bằng tổ hợp phím tự chế. Nút nạp mẫu cung cấp một đầu vào xác định để đối chiếu khi chưa quen cách chọn native.

Thêm một ca biên bằng bản sao trang: đặt tất cả checkbox chủ đề thành disabled trong HTML. Master phải disabled và không mang trạng thái chọn hết một tập rỗng. Bản đọc DOM vẫn có thể chứa những ô checked sẵn, còn phần eligible và entry chủ đề phải rỗng. Điều kiện `members.length > 0` trong `syncMaster()` tồn tại chính để nói rõ nghĩa này.

Với fixture logic, có thể kiểm tra hàm ánh xạ mảng và công thức trạng thái tổng hợp mà không dùng thiết bị nhập thật. Tuy nhiên mock không chứng minh được trình duyệt đã áp dụng loại trừ radio, thứ tự sự kiện reset, cách chọn native hay cách trình đọc màn hình thông báo legend. Các kết luận đó cần kiểm tra ở môi trường chạy thật thích hợp.

## 8. Quy tắc nghiệp vụ không tự mọc ra từ markup

### “Chọn ít nhất một” không đồng nghĩa required trên mọi checkbox

Với checkbox khả dụng và thuộc diện kiểm tra hợp lệ, required kiểm tra chính checkbox đó. Đặt required trên cả ba checkbox khả dụng có thể diễn đạt “cả ba phải được tích”, không phải “ít nhất một trong ba”. Nếu cần quy tắc nhóm, hãy đếm các lựa chọn được phép dùng theo schema rồi đưa thông báo lỗi có liên kết rõ tới nhóm. Với radio, required có ý nghĩa ở nhóm theo mô hình radio của nền tảng; đừng bê nguyên cách đó sang checkbox.

Bài mẫu chỉ quan sát giá trị, không bắt buộc người học chọn chủ đề nào. Không tự thêm required để làm JSON có vẻ đầy đủ hơn. Dữ liệu rỗng là một đầu vào cần giải thích được, không nhất thiết là một lỗi.

### Chọn hết phải có chính sách với thành viên mới

Master được tính lại từ `form.elements` mỗi lần refresh nên dữ kiện thành viên được đọc mới. Nhưng điều đó không tự phát hiện mọi thay đổi DOM. Nếu một đoạn mã khác thêm checkbox khả dụng sau khi người dùng đã chọn hết, nó phải gọi đường refresh phù hợp. Cần quyết định ô mới mặc định chưa chọn hay kế thừa ý định “chọn mọi mục”. Ví dụ này không tự thêm thành viên và không nhận một lịch sử ý định như vậy.

Cũng đừng coi `.checked` của master là nguồn duy nhất cho toàn bộ model. Nguồn là các ô thành viên; master là kết quả dẫn xuất và là một nút lệnh để áp dụng thay đổi cho tập khả dụng ở thời điểm bấm.

### Mảng trùng tên cần xử lý theo schema

Nếu hai checkbox có cùng value do lỗi cấu hình, mảng đọc được có thể chứa hai chuỗi giống nhau. `Set` có thể làm hết trùng nhưng cũng có thể che lỗi mô hình. Với ví dụ chủ đề, mỗi mã phải là duy nhất trong nhóm. Nếu hệ thống cho phép nhiều dòng cùng loại, cần thêm định danh dòng thay vì ép tất cả thành một tập không có danh tính.

Không diễn dịch những mã này thành quyền truy cập. Giao diện cho phép chọn `forms` hay không chỉ là chính sách của phòng thử. Trong ứng dụng thật, nơi xử lý dữ liệu phải kiểm tra riêng các mã, số lượng và quyền phù hợp với hợp đồng của nó. Báo cáo DOM chỉ giúp người viết ứng dụng thấy chính xác đầu vào đang đọc.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Bỏ tích nhưng model vẫn là true | Đổi chuỗi value thành Boolean; "yes" vẫn không rỗng | Đọc checked cho bật/tắt, giữ value riêng làm mã entry |
| Chỉ còn một chủ đề dù đã chọn nhiều | Dùng get hoặc ép tên lặp thành một thuộc tính object | Dùng getAll hoặc lọc đúng nhóm thành mảng, kiểm tra schema |
| Hai câu hỏi radio ảnh hưởng nhau | Cùng name/cây/form owner tạo một nhóm dù ở hai fieldset | Đặt tên riêng cho từng câu hỏi; để nền tảng quản lý loại trừ |
| Ghi chú có disabled riêng false nên được nhận nhầm | Bỏ qua disabled có hiệu lực từ fieldset | Với input, kiểm tra :disabled; với option, xét cả option và optgroup |
| Bật lại nhóm thì lựa chọn cũ biến mất | Mã xóa checked khi chỉ định tạm vô hiệu hóa | Chỉ đổi khả năng tham gia nếu chính sách đã hứa giữ lựa chọn |
| Master luôn chọn một phần hoặc chọn hết tập rỗng | Đếm cả ô khóa hoặc thiếu điều kiện tập không rỗng | Chốt tập khả dụng, tính lại ba cờ; không sửa ô forms để khớp đếm |
| Nạp mẫu đúng control mà JSON vẫn cũ | Gán property không tự tạo change của người dùng | Gọi refresh dùng chung sau khi hoàn tất lệnh cập nhật |
| Reset đã xong nhưng báo cáo còn dữ liệu cũ | Đọc quá sớm hoặc quên tính lại gate/master | Đọc trạng thái thực sau lời gọi reset và tính lại quan hệ dẫn xuất; kể cả khi reset bị hủy |
| Đã gỡ view nhưng báo cáo còn nhảy | Callback đã xếp vẫn tồn tại sau removeEventListener | Đặt disposed trước cleanup và kiểm tra nó ở callback muộn |

Khi gỡ lỗi, ghi rõ loại control, name, form owner, checked/selected hiện tại và điều kiện disabled có hiệu lực. Không cần ghi các giá trị người dùng nhập trên cả trang. Một fixture nhỏ dùng mã giả của bài thường đủ phân biệt sai API với sai chính sách.

## Bài thực hành

Năm bài độc lập, tăng từ cách đọc một control tới nhóm, snapshot và vòng đời. Mỗi bài dùng bản mới hoặc fixture riêng theo đúng dữ kiện; không cộng dồn các trạng thái giữa bài.

### Bài 1. Tách Boolean khỏi chuỗi value

Dùng một checkbox có `name="captions"`, `value="yes"`, checked ban đầu. Ghi ba kết quả trước và sau khi người dùng bỏ tích: property value, property checked và `new FormData(form).getAll("captions")`. Viết thêm một hàm đọc trả về Boolean cho model. Giải thích vì sao lấy `Boolean(value)` không thỏa đề.

### Bài 2. Tính lại master theo tập khả dụng

Có ba checkbox chủ đề theo thứ tự `dom`, `events`, `forms`. `forms` disabled và checked; hai ô còn lại khả dụng. Xét riêng bốn đầu vào: không ô khả dụng nào checked, chỉ dom checked, cả dom/events checked, và cả ba đều disabled. Với mỗi đầu vào, xác định master.checked, master.indeterminate và master.disabled. Không thay trạng thái của ô forms để đạt đầu ra.

### Bài 3. Phân biệt fieldset với nhóm radio

Tạo một form có hai fieldset, mỗi fieldset có một câu hỏi nhịp học gồm hai radio. Bản A cố ý dùng cùng name `pace` cho cả bốn radio; bản B dùng `reviewPace` và `practicePace`. Chọn một radio ở mỗi fieldset, rồi ghi số lựa chọn giữ được trong mỗi bản. Sửa bản A bằng tên theo câu hỏi, không dùng handler tự bỏ tích các nút khác. Giải thích thêm vì sao chuyển fieldset bằng CSS không thay điều kiện nhóm.

### Bài 4. Snapshot nhiều lựa chọn và reset

Dùng một select multiple có ba option khả dụng theo thứ tự `mon`, `tue`, `wed`; mặc định mon và wed selected. Nạp mẫu chỉ chọn tue bằng property selected, không sửa defaultSelected. Chụp mảng chuỗi ở thời điểm đó, rồi reset form và chụp mảng mới sau khi reset hoàn tất. Hai mảng cũ/mới phải còn mang ý nghĩa riêng khi nhìn lại. Ghi thêm `.value` của select tại mỗi mốc để chỉ ra vì sao một chuỗi không thay mảng.

### Bài 5. Đọc hai lớp mà không xóa dấu vết

Từ phòng thử gốc, bật nhóm bổ sung, bỏ tích ghi chú, rồi tắt nhóm. Sau đó nạp mẫu. Xác định trạng thái checked và hiệu lực disabled của ghi chú sau từng bước, cùng entry notes. Trong một bản khác, gỡ phòng thử ngay sau yêu cầu reset trong cùng một lượt chương trình rồi cho microtask chạy. Nêu điều kiện nào ngăn báo cáo được cập nhật muộn và vì sao removeEventListener một mình không trả lời câu hỏi đó.

Các bài thực hành này tách riêng việc hiểu control, chính sách nhóm và vòng đời. Khi tự đối chiếu, cần giải thích được đường dữ liệu, không chỉ chụp một ảnh giao diện cuối.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

Trước khi bỏ tích: value là "yes", checked là true và getAll trả ["yes"]. Sau khi bỏ tích: value vẫn "yes", checked false, getAll trả []. Chuỗi mã mô tả entry khi control tham gia, không phải trạng thái bật/tắt.

```js
function readCaptions(checkbox) {
  return checkbox.checked;
}
```

Hàm trả Boolean của trạng thái DOM. Nếu model muốn hỏi “phụ đề đang được phép dùng”, bổ sung điều kiện không disabled theo chính sách, không thay checked bằng Boolean(value).

### Đáp án Bài 2

| Ca độc lập | master.checked | master.indeterminate | master.disabled |
| --- | --- | --- | --- |
| dom/events đều chưa chọn | false | false | false |
| Chỉ dom checked | false | true | false |
| dom/events đều checked | true | false | false |
| Cả ba chủ đề disabled | false | false | true |

Ô forms không thuộc tập khả dụng trong ba ca đầu; ca cuối tập đó rỗng. Có thể tách công thức để kiểm tra:

```js
function masterState(members) {
  const selected = members.filter(member => member.checked).length;
  return {
    checked: members.length > 0 && selected === members.length,
    indeterminate: selected > 0 && selected < members.length,
    disabled: members.length === 0
  };
}
```

Hàm nhận **tập đã lọc khả dụng**, không phải mọi checkbox trong form. Nó không ghi lại các ô con.

### Đáp án Bài 3

Bản A chỉ giữ một radio checked trong cả bốn radio: lần chọn ở fieldset thứ hai thay lựa chọn trước trong cùng nhóm. Bản B giữ hai radio checked, mỗi câu hỏi một lựa chọn. Fieldset thêm tên nhóm ngữ nghĩa; name riêng tạo hai nhóm radio khi các điều kiện cây và form owner vẫn như đề.

Sửa name của cả hai lựa chọn trong câu hỏi thứ nhất thành reviewPace, cả hai trong câu hỏi thứ hai thành practicePace. Đổi vị trí bằng CSS không đổi các điều kiện nhóm của DOM; không thêm handler tự bỏ tích để che tên nhóm sai.

### Đáp án Bài 4

Sau nạp: snapshot cũ là ["tue"], select.value là "tue". Sau reset không bị hủy: snapshot mới là ["mon", "wed"], select.value là "mon". Hai mảng chuỗi phải độc lập; không giữ collection sống làm “ảnh cũ”.

Trong bản fixture riêng, form là form chỉ chứa select multiple theo đề và không có control tên reset. Chụp mảng ngay tại mỗi mốc:

```js
const form = document.querySelector("#exercise-form");
const select = form.querySelector('select[name="slot"]');
for (const option of select.options) {
  option.selected = option.value === "tue";
}
const before = Array.from(select.selectedOptions, option => option.value);
const beforeValue = select.value;
form.reset();
const after = Array.from(select.selectedOptions, option => option.value);
const afterValue = select.value;
console.log({ before, beforeValue, after, afterValue });
```

Mã đọc sau khi form.reset() trả về, không ở bên trong listener reset. Thay selected không sửa defaultSelected nên hai lựa chọn mặc định được phục hồi. Nếu một listener hủy reset, phải báo snapshot thực tế còn tue; không gán sẵn đáp án mặc định.

### Đáp án Bài 5

Các bước trong **cùng ca đầu**:

| Mốc | notes.checked | notes có hiệu lực disabled | entries.notes |
| --- | --- | --- | --- |
| Vừa tải trang | true | true | [] |
| Bật nhóm | true | false | ["summary"] |
| Bỏ tích ghi chú | false | false | [] |
| Tắt nhóm | false | true | [] |
| Nạp mẫu | true | false | ["summary"] |

Chỉ bật/tắt gate giữ checked. Nút Nạp mẫu là lệnh khác: nó ghi notes.checked = true một cách tường minh, nên không giữ false ở bước trước.

Ở **bản riêng cho cleanup**, thay dòng mount cuối HTML bằng đoạn dưới, không thêm một lần mount thứ hai cạnh dòng gốc:

```js
const root = document.querySelector("#lab");
const lab = mountChoiceLab(root);
const form = root.querySelector("#choice-form");
form.reset();
lab.dispose();
```

Listener reset xếp một microtask trong lúc form.reset() chạy. dispose thu hồi quyền trước khi lượt chương trình kết thúc; khi microtask chạy, nhánh kiểm tra disposed không gọi refresh. Vì thế snapshot cuối giữ nguyên và notice vẫn thông báo đã gỡ. Gỡ listener chỉ chặn lần phát tiếp theo, không lấy callback đã xếp ra khỏi hàng đợi. Kiểm tra cả mã remove của bảy đăng ký để không nhầm “cờ đã chặn đầu ra” với “đã gỡ hết listener”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao checkbox không có value riêng thường đưa ra mã "on", nhưng vẫn có thể tạo model Boolean chính xác?
2. Indeterminate có tự chọn các ô con hoặc thêm một giá trị thứ ba vào FormData không? Vì sao?
3. Nếu selectedOptions đang có option trong optgroup disabled, collection đó và entries của FormData có buộc giống nhau không?
4. Vì sao một RadioNodeList có thể chứa nhiều checkbox nhưng value không phải mảng tất cả checkbox đã chọn?
5. Fieldset/legend và name giải quyết hai trách nhiệm nhóm khác nhau nào? Điều gì còn phải kiểm tra khi radio cùng name?
6. Vì sao đọc thực tế sau reset tốt hơn ghi cứng dữ liệu mặc định, và vì sao vẫn cần cờ disposed cho lần đọc muộn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. "on" là mã mặc định của entry cho checkbox/radio không có thuộc tính value, không phải Boolean. Đọc checked cho biết đang tích; đặt value rõ ràng khi cần phân biệt các mã trong mảng.
2. Không. Indeterminate là trạng thái trình bày độc lập với checked. Ứng dụng tính nó từ các ô con; checkedness và các quy tắc tham gia mới quyết định entry.
3. Không. Collection trả trạng thái selected hiện tại; entry list loại option không đủ điều kiện, gồm option bị vô hiệu hóa theo optgroup. Cần biết đang đọc lớp DOM hay lớp dữ liệu tham gia.
4. Tên kiểu collection không bảo đảm mọi thành viên là radio. Getter value phục vụ radio checked, không gom checkbox; hãy lọc theo kiểu/name/owner rồi ánh xạ checked thành mảng.
5. Fieldset/legend giải thích câu hỏi chung và có thể ảnh hưởng disabled; name là một điều kiện nhóm radio. Còn cần xét cùng cây và cùng form owner, hoặc đều không có owner. Chỉ nhìn khung trên màn hình không đủ.
6. Listener khác có thể hủy reset, và các trạng thái dẫn xuất không tự được khôi phục theo chính sách ứng dụng. Lần đọc phải lấy thực tế; nếu view đã gỡ trước lúc callback chạy, disposed chặn nó ghi snapshot hoặc notice cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Tách Boolean checked, mã value và mặc định reset trong model lẫn lời giải thích.
- [ ] Mỗi nhóm có fieldset/legend phù hợp và từng control có nhãn native đọc được.
- [ ] Các câu hỏi radio độc lập dùng name độc lập; kiểm tra cả cây và form owner.
- [ ] Checkbox cùng tên và select multiple được đọc thành mảng, giữ thứ tự control đã công bố.
- [ ] Mảng snapshot chứa chuỗi tại thời điểm đọc, không giữ collection sống làm lịch sử.
- [ ] Phân biệt disabled riêng với hiệu lực fieldset và option/optgroup trong đúng loại control.
- [ ] Tập master chỉ chứa thành viên khả dụng; ca tập rỗng cho disabled true, hai cờ chọn false.
- [ ] Nạp mẫu giữ các mặc định HTML và không sửa ô chủ đề bị khóa ngoài chính sách.
- [ ] Gate chỉ tạm vô hiệu hóa; lệnh Nạp mẫu được mô tả rõ là có đặt lại checked của ghi chú.
- [ ] Bản đọc DOM, eligible và entry list có nhãn riêng; không làm mất tên lặp bằng object.
- [ ] Reset bị hủy và reset rồi dispose trong cùng lượt đều đọc/chặn đúng, không báo mặc định giả.
- [ ] Cleanup gỡ đúng bảy listener; các thử nghiệm dùng mã giả cục bộ, không gửi/lưu thông tin người dùng.

## Kết luận

Đừng hỏi mọi control bằng cùng một `.value`. Với checkbox, đọc checked cho Boolean và value cho mã đi kèm. Với radio, xác định đúng nhóm rồi tìm phần tử đang chọn. Với multi-select, chụp mảng option đang chọn. Với fieldset, giữ riêng nhóm ngữ nghĩa, hiệu lực disabled và chính sách dữ liệu.

Một bộ đọc đáng tin cậy nói rõ nó đang trả trạng thái DOM, dữ liệu được phép dùng hay entry list. Một bộ cập nhật đáng tin cậy cũng nói rõ nó đổi hiện tại hay mặc định, có giữ lựa chọn tạm khóa không, và ai còn được phép cập nhật sau khi view kết thúc. Khi những ranh giới đó rõ, các dấu tích mới trở thành dữ liệu mà phần còn lại của ứng dụng có thể hiểu đúng.

## Tài liệu tham khảo

- [WHATWG HTML: Checkbox và radio](https://html.spec.whatwg.org/multipage/input.html#checkbox-state-(type=checkbox)): hợp đồng checkedness, value và trạng thái control; phần radio kế tiếp xác định các điều kiện nhóm.
- [MDN: HTMLInputElement.checked](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checked) và [indeterminate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/indeterminate): phân biệt hiện tại, mặc định và trạng thái tổng hợp.
- [MDN: RadioNodeList.value](https://developer.mozilla.org/en-US/docs/Web/API/RadioNodeList/value) và [namedItem()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormControlsCollection/namedItem): đọc đúng hình dạng kết quả khi nhiều control cùng tên.
- [WHATWG HTML: select](https://html.spec.whatwg.org/multipage/form-elements.html#the-select-element), [MDN: selectedOptions](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/selectedOptions) và [option.selected](https://developer.mozilla.org/en-US/docs/Web/API/HTMLOptionElement/selected): lựa chọn hiện tại, collection và giá trị đơn so với mảng.
- [WHATWG HTML: fieldset](https://html.spec.whatwg.org/multipage/form-elements.html#the-fieldset-element) và [MDN: fieldset](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/fieldset): disabled theo nhóm và ngoại lệ legend đầu tiên.
- [WHATWG HTML: constructing the entry list](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constructing-the-entry-list) và [MDN: FormData.getAll()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/getAll): dữ liệu tham gia form và tên lặp.
- [W3C WAI: Grouping Controls](https://www.w3.org/WAI/tutorials/forms/grouping/): tổ chức câu hỏi chung bằng fieldset/legend và nhãn của từng lựa chọn.
- [MDN: reset event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset_event): sự kiện reset và liên hệ với đường đặt lại trạng thái native.
