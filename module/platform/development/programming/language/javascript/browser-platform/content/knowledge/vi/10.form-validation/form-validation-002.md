# Đọc ValidityState và phân biệt các loại lỗi nhập liệu

> **Trọng tâm bài học:** Đọc các cờ ValidityState, khả năng tham gia kiểm tra và thông điệp tại cùng một lần quan sát để phân loại đúng lỗi nhập liệu. **Nguyên tắc cốt lõi:** Giữ đầy đủ dữ kiện trước khi chọn câu phản hồi; một snapshot chẩn đoán không xác nhận model hiện tại hay kết quả gửi dữ liệu.

## Mục tiêu học tập

- Phân biệt `willValidate`, `validity.valid`, các cờ lỗi và `validationMessage` bằng một record cụ thể.
- Đọc đồng thời nhiều cờ mà không ép chúng thành một mã lỗi duy nhất.
- Chép các Boolean thành snapshot độc lập và đối chiếu với đối tượng validity sống.
- Thiết kế thứ tự thông điệp rõ ràng mà vẫn giữ nguyên nguyên nhân nền tảng.
- Quản lý hai chiều đặt/xóa custom error, ranh giới composition và thời điểm trình bày lỗi.
- Kiểm chứng bộ đọc, hàm kiểm tra model và cleanup bằng đúng tầng bằng chứng.

Một phòng học cho phép chọn mã bài, số phút luyện tập và một ghi chú mẫu. Khi ô số chứa `7`, câu “Dữ liệu không hợp lệ” không giúp người học biết nên sửa gì. Khi ô mã đã đúng khuôn nhưng thuộc mã dành riêng, việc báo “Sai định dạng” lại chỉ sai nguyên nhân. Cần đọc trạng thái cụ thể của control, không đoán lỗi từ màu viền hoặc từ việc chuỗi có rỗng hay không.

Bài này nằm trong phần JavaScript chạy trong trình duyệt. Ta dùng DOM, sự kiện nhập liệu và Constraint Validation API để xây một bộ đọc trạng thái cục bộ. Mục tiêu là hiểu dữ kiện nền tảng trước khi thiết kế cách trình bày lỗi, phối hợp quy tắc riêng hoặc tích hợp bước xác thực ở máy chủ.

Bạn cần biết cách lấy một phần tử, đọc `value`, đăng ký listener và phân biệt giá trị hiện tại với thuộc tính HTML. Mọi giá trị trong ví dụ chỉ phục vụ học tập. Không nhập thông tin cá nhân; trang không gửi mạng, không lưu trữ và không cố thực hiện một lượt gửi thật.

## 1. Bốn câu hỏi phải tách trước khi đọc lỗi

Với một input, đừng gộp các câu hỏi sau thành một Boolean duy nhất:

| Câu hỏi | Dữ kiện phù hợp | Không được suy ra |
| --- | --- | --- |
| Control có đang là đối tượng tham gia constraint validation không? | `control.willValidate` | `true` không có nghĩa giá trị đã đúng |
| Những điều kiện lỗi nào đang tồn tại? | Các cờ trong `control.validity` | Một cờ không nhất thiết là lỗi duy nhất |
| Nền tảng có thông báo nào cho control này? | `control.validationMessage` | Không phải mã lỗi ổn định để phân nhánh nghiệp vụ |
| Ứng dụng có đủ dữ liệu đúng cho công việc tiếp theo không? | Kiểm tra model và quy tắc của ứng dụng | Không được kết luận chỉ từ `validity.valid` |

`ValidityState` cung cấp các cờ chỉ đọc. Mười cờ mô tả lỗi; `valid` có chiều ngược lại: nó đúng khi không có cờ lỗi nào đúng. Đó là trạng thái của một control, không phải kết quả lưu thành công của cả biểu mẫu. Xem [MDN: ValidityState](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState).

Một control có thể vẫn có trạng thái lỗi trong DOM trong khi không tham gia lượt kiểm tra. Vì vậy, bộ báo cáo nên giữ cả hai lớp: **trạng thái của control** và **việc control có được xét trong quy trình hiện tại hay không**. Không đổi nhãn “không xét” thành “đúng dữ liệu”. Mô hình này được nêu trong [HTML Standard: Constraints](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constraints).

Trong ví dụ bên dưới, input readonly và input disabled được giữ cố định để quan sát phạm vi API. Chúng không phải cách chữa lỗi nhập liệu. Thiết kế đúng phải giải thích vì sao một trường không thể sửa, có còn cần cho model không và giá trị đó được xác minh ở đâu.

## 2. Đọc đủ cờ, sau đó mới chọn điều cần nói

Bảng sau là bản đồ để phân loại, không phải một thứ tự bắt buộc của trình duyệt. Từng thuộc tính ràng buộc chỉ áp dụng cho các loại control mà nền tảng hỗ trợ.

| Cờ lỗi | Câu hỏi cần kiểm tra | Ví dụ học tập |
| --- | --- | --- |
| `valueMissing` | Đã đáp ứng quy tắc bắt buộc chưa? | Mã bài bắt buộc đang trống |
| `typeMismatch` | Chuỗi có phù hợp cú pháp của loại email hoặc URL không? | Email mẫu là `not-an-address` |
| `patternMismatch` | Giá trị khác rỗng có khớp toàn bộ pattern hợp lệ không? | Mã `BP-12` với khuôn `BP-[0-9]{3}` |
| `tooShort` | Một giá trị do người dùng sửa có ngắn hơn `minlength` theo điều kiện của nền tảng không? | Gõ `abc` vào textarea có `minlength="4"` |
| `tooLong` | Giá trị có vượt `maxlength` theo điều kiện áp dụng không? | Không giả định có thể gõ vượt giới hạn trên mọi trình duyệt |
| `rangeUnderflow` | Giá trị có nhỏ hơn cận dưới không? | Số phút là `0` khi `min="5"` |
| `rangeOverflow` | Giá trị có lớn hơn cận trên không? | Số phút là `30` khi `max="25"` |
| `stepMismatch` | Giá trị có nằm trên các mốc được tạo bởi step và step base không? | Số phút là `7` với min 5, step 5 |
| `badInput` | Nền tảng có chuyển được phần nhập hiện tại sang giá trị của loại control không? | Một trạng thái biên tập số chưa hoàn chỉnh, nếu UI cho phép |
| `customError` | Có thông báo riêng khác chuỗi rỗng do ứng dụng đặt không? | Mã đúng khuôn nhưng dành riêng cho phòng thử |

### Thiếu giá trị khác với sai loại

Một email không bắt buộc có thể để trống mà không mắc `typeMismatch`. Ngược lại, chuỗi khác rỗng có thể sai cú pháp email dù không hề có `required`. Cần đọc cả khai báo control và trạng thái hiện tại, không gán thông điệp “Bạn chưa nhập” cho mọi email không hợp lệ. [MDN: typeMismatch](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/typeMismatch)

Tương tự, `minlength` không thay cho `required`. Một textarea không bắt buộc được để trống; sau một lần người dùng sửa thành chuỗi ngắn khác rỗng, tình huống cần xem xét khác hẳn. `tooShort` và `tooLong` còn phụ thuộc điều kiện sửa của nền tảng; chúng không chỉ là so sánh `.length` với một số. [MDN: tooShort](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/tooShort)

### Sai pattern khác với sai độ dài

Pattern kiểm tra toàn bộ giá trị. Với mã `BP-[0-9]{3}`, `BP-12` và `XP-123` đều sai khuôn, nhưng cách sửa không hoàn toàn giống nhau. Giải thích mẫu mong đợi cạnh label hữu ích hơn một câu “Không khớp biểu thức chính quy”. Không đặt một pattern phức tạp rồi trông chờ người dùng tự hiểu nó. [MDN: patternMismatch](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/patternMismatch)

### Bad input không phải là “ô số đang có chuỗi chữ trong value”

UI của input số và giá trị đọc được qua JavaScript có thể không biểu diễn cùng một thứ ở thời điểm biên tập. Một trình duyệt có thể không cho nhập ký tự nào đó; trình duyệt khác cho tồn tại một trạng thái chưa chuyển được thành số. Đừng dựng lại ý định gõ chỉ từ `value === ""`, cũng đừng cam kết rằng gõ một chuỗi thử cụ thể luôn tạo `badInput` trên mọi bàn phím. [MDN: badInput](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/badInput)

Trong chính sách thông báo của bài này, `badInput` được xét trước `valueMissing`. Đó là lựa chọn của ứng dụng để người đang biên tập một số chưa hoàn chỉnh không nhận thông điệp thiếu dữ liệu quá chung chung. Toàn bộ cờ vẫn được giữ trong bảng; thông điệp ưu tiên không làm các cờ còn lại biến mất.

### Nhiều cờ có thể cùng đúng

Với số phút có min 5, max 25, step 5, giá trị `27` vừa vượt cận trên vừa không nằm trên các mốc 5, 10, 15, 20, 25. Hai cờ có ý nghĩa riêng. Việc giao diện chọn nói cận trên trước không biến `stepMismatch` thành false. Xem [MDN: rangeOverflow](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/rangeOverflow) và [stepMismatch](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/stepMismatch).

Đừng viết một decoder coi cờ như enum duy nhất. Một record nên lưu danh sách hoặc bộ Boolean. Nếu chỉ giữ `reason = "rangeOverflow"`, bạn đã lưu **quyết định trình bày**, không còn lưu đầy đủ dữ kiện nền tảng.

## 3. Chụp trạng thái bằng các giá trị nguyên thủy

`control.validity` là đối tượng sống. Giữ tham chiếu không tạo lịch sử. Nếu control đổi, đọc lại các thuộc tính trên đối tượng đó có thể cho trạng thái mới. HTML Standard xác định tính sống này trong [Constraint validation API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api).

Muốn ghi một mốc để đối chiếu, chép rõ từng Boolean. Không dựa vào spread hoặc stringify trực tiếp đối tượng nền tảng: các thuộc tính Web API không phải hợp đồng “một plain object có các own enumerable keys”.

```js
const FLAG_NAMES = [
  "valueMissing", "typeMismatch", "patternMismatch", "tooLong", "tooShort",
  "rangeUnderflow", "rangeOverflow", "stepMismatch", "badInput", "customError",
  "valid"
];

function copyValidity(control) {
  const current = control.validity;
  const flags = {};
  for (const name of FLAG_NAMES) {
    flags[name] = current[name];
  }
  return {
    id: control.id,
    willValidate: control.willValidate,
    flags
  };
}
```

Hàm này không gọi kiểm tra có phát sự kiện, không sửa `value` và không lưu object Event. Nó ghi dữ kiện lúc đọc. Nếu cần một lịch sử nhiều lần đọc, ứng dụng phải tự thêm mốc hoặc số phiên, giới hạn số record và quyết định dữ liệu nào thật sự cần giữ.

Một snapshot cũ không được dùng như quyền cho phép xử lý giá trị mới. Ví dụ người dùng chụp khi số phút là 10 rồi sửa thành 7: bản chụp vẫn mô tả lần trước. Muốn xử lý hiện tại phải đọc hiện tại. Trong một ứng dụng có tác vụ chậm, kết quả còn phải gắn với phiên và phiên bản dữ liệu; trạng thái valid ở một thời điểm không mang quyền cập nhật vô hạn.

Bộ phòng thử chỉ giữ **một snapshot gần nhất**, gồm nhãn trường mẫu, các cờ và khả năng tham gia. Snapshot không chép value hoặc validationMessage: một câu native có thể chứa một phần nội dung nhập. Chuỗi native chỉ được hiển thị trong bảng hiện tại, không đưa vào mốc chụp. Không có kho lịch sử ẩn.

## 4. Tách việc đọc khỏi việc yêu cầu kiểm tra hoặc báo lỗi

Ba đường dùng API không giống nhau:

| Thao tác | Vai trò trong bài | Điều cần dự đoán |
| --- | --- | --- |
| Đọc `validity`, `willValidate`, `validationMessage` | Quan sát trạng thái | Không tự yêu cầu tooltip hoặc phát `invalid` |
| Gọi `checkValidity()` | Yêu cầu kiểm tra theo quy trình API | Có thể phát `invalid` trên control không đạt và thuộc diện xét |
| Gọi `reportValidity()` | Yêu cầu kiểm tra và phản hồi nền tảng | Có thể trình bày vấn đề cho người dùng; không chỉ là đọc Boolean |

`checkValidity()` có tác động sự kiện. Vì thế không gọi nó trong một hàm tưởng là chỉ định dạng mỗi hàng, nhất là khi đang xử lý chính sự kiện `invalid`. Hãy giữ một lối đọc không làm phát sinh một lượt kiểm tra mới. [MDN: checkValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checkValidity)

`reportValidity()` phù hợp với hành động có chủ đích cần phản hồi native, nhưng không nên bị gọi sau mỗi phím chỉ vì muốn cập nhật một dòng chữ. Cách hiển thị thực tế phụ thuộc trình duyệt; trang vẫn cần nhãn và hướng dẫn rõ ràng. [MDN: reportValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/reportValidity)

Ví dụ nhỏ sau chỉ kiểm tra một input được tạo cho phép thử. Nó không gắn vào form thật, không gửi dữ liệu, không yêu cầu popup và không sửa control khác:

```js
const sample = document.createElement("input");
sample.type = "text";
sample.required = true;
let invalidCalls = 0;
sample.addEventListener("invalid", () => { invalidCalls += 1; });

const before = sample.validity.valueMissing;
const afterRead = invalidCalls;
const result = sample.checkValidity();

console.log({ before, afterRead, result, invalidCalls });
// Với control rỗng này: true, 0, false, 1.
```

Đây là hai loại bằng chứng khác nhau: biến `before` là dữ kiện đọc, còn `invalidCalls` cho biết lời gọi đã đi qua đường có sự kiện. Không nên thay phép thử bằng một mock rồi tuyên bố đã xác minh tooltip của trình duyệt.

### WillValidate không dự đoán tính đúng của dữ liệu

`willValidate` cho biết control có là ứng viên constraint validation không. Có nhiều điều kiện loại control khỏi diện xét, như một số type hoặc trạng thái disabled. Cần tra theo đúng loại phần tử, thay vì suy một quy tắc chung từ tên thuộc tính. [MDN: willValidate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/willValidate)

Bộ đọc bên dưới trả trạng thái “không tham gia” trước khi chọn thông điệp lỗi cho người dùng. Tuy nhiên, hàng chẩn đoán vẫn liệt kê cờ thô. Điều này tránh hai lỗi đối xứng: bắt người dùng sửa một trường không sửa được, hoặc coi trường đó là dữ liệu đã được xác minh.

### ValidationMessage không phải mã nghiệp vụ

Chuỗi thông báo có thể được bản địa hóa, rỗng khi không có lỗi thuộc diện trình bày, hoặc chứa thông báo riêng do ứng dụng đặt. Không so sánh với một câu tiếng Anh cụ thể để nhận diện `rangeOverflow`. Hãy đọc cờ, rồi chọn lời diễn đạt phù hợp. [MDN: validationMessage](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/validationMessage)

### Luồng đọc và quyền công bố của phòng thử

Sơ đồ mô tả mã ứng dụng, không thay cho thuật toán validation của nền tảng. Nhánh chụp có điều kiện chặt hơn việc bảng kỹ thuật đọc trạng thái trung gian.

```mermaid
flowchart TD
    A["input, change hoặc focusout của control đã biết"] --> B{"Instance còn sống?"}
    B -->|Không| X["Bỏ callback; không sửa bảng"]
    B -->|Có| C["Tính lại custom error do instance sở hữu"]
    C --> D["Chép willValidate, 11 cờ và thông điệp hiện tại"]
    D --> E{"Control thuộc diện xét?"}
    E -->|Không| F["Diễn giải không tham gia; vẫn giữ cờ thô"]
    E -->|Có| G["Chọn một câu theo chính sách ưu tiên"]
    F --> H["Render bảng bằng văn bản, không yêu cầu kiểm tra mới"]
    G --> H
    I["Người học bấm Chụp"] --> J{"Còn sống và không có composition?"}
    J -->|Không| K["Giữ snapshot trước"]
    J -->|Có| L["Đọc lại rồi chỉ chép nhãn, khả năng tham gia và cờ"]
    L --> M["Thay snapshot gần nhất và tăng số mốc"]
    N["Chủ sở hữu gỡ bộ đọc"] --> O["Đặt disposed, abort chín listener và xóa rule riêng"]
    O --> X
```

## 5. Ví dụ hoàn chỉnh: phòng đọc các cờ của một kế hoạch học

### Phạm vi và dữ kiện

Tạo file `validity-state-lab.html`, chép toàn bộ mã sau rồi mở bằng trình duyệt hiện đại có JavaScript. Ví dụ tự chứa, không có thư viện, không gọi mạng, không có lưu trữ hoặc upload. Chỉ dùng các giá trị mẫu.

Có sáu control được định danh cố định:

- Mã bài: bắt buộc, khuôn `BP-` và đúng ba chữ số. `BP-000` là mã dành riêng của phòng thử.
- Số phút: bắt buộc, từ 5 tới 25, mỗi bước 5 tính từ min 5.
- Email mẫu: không bắt buộc; chỉ thử chuỗi giả như `reader@example.test`.
- Ghi chú mẫu: không bắt buộc, từ 4 tới 20 đơn vị UTF-16 khi các ràng buộc độ dài áp dụng.
- Nhãn readonly: dùng để quan sát một control không cho sửa trong phòng thử.
- Nhãn disabled: dùng để quan sát một control không tham gia nhập liệu ở đây.

Đầu ra có ba lớp độc lập: bảng cờ hiện tại, lỗi ngắn cạnh trường sau khi bạn yêu cầu giải thích hoặc rời trường, và một snapshot chẩn đoán chỉ đổi khi bấm chụp. Không có nhãn “đã gửi thành công”.

### Hợp đồng đầu vào và đầu ra của ví dụ

Mỗi hàng dưới dùng một lần tải mới, trừ nơi ghi rõ chuỗi thao tác. Bảng hiện tại có sáu hàng; bộ đếm ban đầu có bốn ứng viên (mã, phút, email và ghi chú), trong đó chỉ mã rỗng có lỗi. Hai nhãn readonly/disabled không bị tính thành ứng viên cần sửa.

| Đầu vào hoặc thao tác | Đầu ra đủ để nghiệm thu |
| --- | --- |
| Vừa tải, mã rỗng, phút 10, email/ghi chú rỗng | Bảng thấy `valueMissing` ở mã; chưa hiện lỗi cạnh ô khi chưa yêu cầu; snapshot là “Chưa chụp.” |
| BP-123 và 27 phút rồi bấm Đọc | Dòng phút giữ cả `rangeOverflow` và `stepMismatch`; câu ứng dụng ưu tiên cận trên 25 |
| BP-000 rồi BP-123 | Lỗi custom được đặt rồi thu hồi; việc hết lỗi mã không xác nhận cả model |
| Chụp lúc mã rỗng rồi sửa BP-123 | Snapshot giữ cờ cũ, bảng đọc hiện tại đổi; số mốc chỉ tăng ở lệnh chụp |
| Gỡ bộ đọc rồi gọi một callback cũ trong fixture | Không có lần render hay mốc chụp mới; bảng được đánh nhãn là lần đọc trước khi gỡ |

**Biên composition:** Lệnh Chụp trong một phiên ghép chữ đã được ghi nhận không thay snapshot. Lúc đó bảng vẫn có thể trình bày cờ thô trung gian, nhưng không được biến thành lệnh sửa value hoặc gửi dữ liệu. **Biên nhiều cờ:** Đổi 27 thành 30 chỉ bỏ lỗi step; lỗi vượt 25 vẫn còn. Cần đối chiếu danh sách cờ thay vì đếm số lần câu chữ thay đổi. Ma trận sau mã đưa thêm các ca độc lập để tự kiểm tra.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Phòng đọc ValidityState</title>
<style>
  body { font: 1rem/1.55 system-ui, sans-serif; margin: 1.5rem auto;
    max-width: 76rem; padding: 0 1rem; color: #182333; }
  fieldset { border: 1px solid #9aa8ba; border-radius: .5rem; }
  .field { margin: 1rem 0; max-width: 36rem; }
  label { display: block; font-weight: 650; }
  input, textarea, button { font: inherit; }
  input, textarea { box-sizing: border-box; width: 100%; padding: .4rem; }
  .hint { display: block; color: #48576a; }
  .error { margin: .25rem 0; color: #9a261a; min-height: 1.5em; }
  [aria-invalid="true"] { border: 2px solid #9a261a; }
  :focus-visible { outline: 3px solid #1a66d1; outline-offset: 3px; }
  button { margin: .35rem .5rem .35rem 0; padding: .4rem .7rem; }
  .scroll { overflow-x: auto; }
  table { border-collapse: collapse; width: 100%; }
  caption { text-align: left; font-weight: 650; margin: .6rem 0; }
  th, td { border: 1px solid #a7b4c3; padding: .5rem;
    vertical-align: top; text-align: left; }
  pre { background: #eef2f6; padding: 1rem; white-space: pre-wrap;
    overflow-wrap: anywhere; max-height: 30rem; overflow: auto; }
</style>
<main id="lab">
  <h1>Đọc ValidityState của kế hoạch học mẫu</h1>
  <p>Chỉ nhập dữ liệu giả. Không có gửi mạng hoặc lưu bản nháp.</p>
  <form id="plan" method="dialog">
    <fieldset id="fields">
      <legend>Sáu control của phòng thử</legend>
      <div class="field">
        <label for="lesson">Mã bài mẫu (bắt buộc)</label>
        <input id="lesson" name="lesson" required pattern="BP-[0-9]{3}"
          aria-describedby="lesson-help lesson-error" autocomplete="off">
        <small id="lesson-help" class="hint">Ví dụ BP-123. BP-000 dành riêng.</small>
        <p id="lesson-error" class="error"></p>
      </div>
      <div class="field">
        <label for="minutes">Số phút mẫu (bắt buộc)</label>
        <input id="minutes" name="minutes" type="number" required
          min="5" max="25" step="5" value="10"
          aria-describedby="minutes-help minutes-error">
        <small id="minutes-help" class="hint">Các mốc: 5, 10, 15, 20, 25.</small>
        <p id="minutes-error" class="error"></p>
      </div>
      <div class="field">
        <label for="sample-mail">Email giả (không bắt buộc)</label>
        <input id="sample-mail" name="sampleMail" type="email"
          aria-describedby="mail-help mail-error" autocomplete="off">
        <small id="mail-help" class="hint">Chỉ dùng reader@example.test, không dùng địa chỉ riêng.</small>
        <p id="mail-error" class="error"></p>
      </div>
      <div class="field">
        <label for="note">Ghi chú giả (không bắt buộc)</label>
        <textarea id="note" name="note" minlength="4" maxlength="20" rows="2"
          aria-describedby="note-help note-error"></textarea>
        <small id="note-help" class="hint">Thử gõ abc, rồi abcd. Không tự sửa chữ đang ghép.</small>
        <p id="note-error" class="error"></p>
      </div>
      <div class="field">
        <label for="fixed-label">Nhãn readonly cố định</label>
        <input id="fixed-label" name="fixedLabel" value="Khu A" readonly required
          aria-describedby="fixed-error">
        <p id="fixed-error" class="error"></p>
      </div>
      <div class="field">
        <label for="unused-label">Nhãn disabled của phòng thử</label>
        <input id="unused-label" name="unusedLabel" disabled required
          aria-describedby="unused-error">
        <p id="unused-error" class="error"></p>
      </div>
    </fieldset>
  </form>
  <div>
    <button id="inspect" type="button">Đọc và giải thích hiện tại</button>
    <button id="capture" type="button">Chụp các cờ hiện tại</button>
    <button id="dispose" type="button">Gỡ bộ đọc</button>
  </div>
  <p id="status" role="status">Bộ đọc đang hoạt động; chưa gửi gì.</p>
  <p id="count"></p>
  <div class="scroll">
    <table>
      <caption id="table-caption">Lần đọc hiện tại, không phải lịch sử</caption>
      <thead><tr><th>Trường</th><th>Tham gia?</th><th>valid thô</th>
        <th>Cờ lỗi đang true</th><th>Diễn giải đã chọn</th>
        <th>validationMessage nền tảng</th></tr></thead>
      <tbody id="rows"></tbody>
    </table>
  </div>
  <h2>Snapshot gần nhất</h2>
  <p>Chỉ giữ các cờ và nhãn, không giữ giá trị các ô.</p>
  <pre id="snapshot">Chưa chụp.</pre>
</main>
<script>
(() => {
  "use strict";
  const root = document.getElementById("lab");
  const form = root.querySelector("#plan");
  const fieldset = root.querySelector("#fields");
  const rows = root.querySelector("#rows");
  const count = root.querySelector("#count");
  const status = root.querySelector("#status");
  const snapshot = root.querySelector("#snapshot");
  const caption = root.querySelector("#table-caption");
  const inspectButton = root.querySelector("#inspect");
  const captureButton = root.querySelector("#capture");
  const disposeButton = root.querySelector("#dispose");
  const specs = [
    ["lesson", "Mã bài", "lesson-error"],
    ["minutes", "Số phút", "minutes-error"],
    ["sample-mail", "Email giả", "mail-error"],
    ["note", "Ghi chú giả", "note-error"],
    ["fixed-label", "Nhãn readonly", "fixed-error"],
    ["unused-label", "Nhãn disabled", "unused-error"]
  ];
  const controls = specs.map(([id, label, errorId]) => {
    const element = root.querySelector(`#${id}`);
    if (!(element instanceof HTMLInputElement ||
          element instanceof HTMLTextAreaElement) || element.form !== form) {
      throw new Error("Cấu trúc phòng thử không đúng.");
    }
    return { element, label, error: root.querySelector(`#${errorId}`) };
  });
  const byElement = new Map(controls.map(item => [item.element, item]));
  const lesson = controls[0].element;
  const ERROR_FLAGS = [
    "valueMissing", "typeMismatch", "patternMismatch", "tooLong", "tooShort",
    "rangeUnderflow", "rangeOverflow", "stepMismatch", "badInput", "customError"
  ];
  const allFlags = [...ERROR_FLAGS, "valid"];
  const revealed = new Set();
  const composing = new Set();
  const owner = new AbortController();
  let disposed = false;
  let captureNumber = 0;

  function listen(target, type, callback) {
    target.addEventListener(type, callback, { signal: owner.signal });
  }

  function updateOwnRule() {
    // Ứng dụng chỉ sở hữu custom validity của ô mã bài trong ví dụ này.
    lesson.setCustomValidity("");
    if (!composing.has(lesson) && lesson.value === "BP-000") {
      lesson.setCustomValidity("BP-000 là mã dành riêng; thử BP-123.");
    }
  }

  function read(item) {
    const validity = item.element.validity;
    const flags = {};
    for (const name of allFlags) flags[name] = validity[name];
    return {
      id: item.element.id,
      label: item.label,
      willValidate: item.element.willValidate,
      flags,
      nativeMessage: item.element.validationMessage
    };
  }

  function explain(state) {
    if (!state.willValidate) return "Không tham gia constraint validation hiện tại.";
    const v = state.flags;
    if (v.valid) return "Không có cờ lỗi constraint hiện tại.";
    if (v.badInput) return "Chưa đọc được giá trị theo kiểu ô; hoàn tất hoặc sửa phần nhập.";
    if (v.valueMissing) return "Hãy cung cấp giá trị bắt buộc của trường này.";
    if (v.typeMismatch) return "Dùng email giả đúng cú pháp, ví dụ reader@example.test.";
    if (v.patternMismatch) return "Dùng mã BP- và đúng ba chữ số, ví dụ BP-123.";
    if (v.tooShort) return "Ghi chú mẫu khác rỗng cần ít nhất 4 đơn vị UTF-16.";
    if (v.tooLong) return "Ghi chú mẫu chỉ nhận tối đa 20 đơn vị UTF-16.";
    if (v.rangeUnderflow) return "Số phút mẫu phải từ 5 trở lên.";
    if (v.rangeOverflow) return "Số phút mẫu không quá 25.";
    if (v.stepMismatch) return "Chọn một mốc 5, 10, 15, 20 hoặc 25 phút.";
    if (v.customError) return state.nativeMessage || "Cần sửa quy tắc riêng của ô mã.";
    return "Chưa phân loại được; kiểm tra khai báo và các cờ của control.";
  }

  function render() {
    if (disposed) return [];
    updateOwnRule();
    const states = controls.map(read);
    const fragment = document.createDocumentFragment();
    for (let index = 0; index < controls.length; index += 1) {
      const item = controls[index];
      const state = states[index];
      const activeFlags = ERROR_FLAGS.filter(name => state.flags[name]);
      const message = explain(state);
      const inComposition = composing.has(item.element);
      const show = revealed.has(item.element) && !inComposition;
      const hasError = state.willValidate && !state.flags.valid;
      item.error.textContent = inComposition
        ? "Đang ghép chữ; chưa trình bày lỗi của lần sửa này."
        : show && hasError ? message : "";
      if (show && hasError) item.element.setAttribute("aria-invalid", "true");
      else item.element.removeAttribute("aria-invalid");
      const tr = document.createElement("tr");
      const values = [state.label, String(state.willValidate), String(state.flags.valid),
        activeFlags.join(", ") || "Không có", message,
        state.nativeMessage || "(chuỗi rỗng)"];
      for (const value of values) {
        const cell = document.createElement("td");
        cell.textContent = value;
        tr.append(cell);
      }
      fragment.append(tr);
    }
    rows.replaceChildren(fragment);
    const candidates = states.filter(state => state.willValidate);
    const failures = candidates.filter(state => !state.flags.valid);
    count.textContent = `${candidates.length} control tham gia; ` +
      `${failures.length} control có lỗi constraint lúc đọc. ` +
      "Đây không phải kết quả xác minh model hay lưu dữ liệu.";
    return states;
  }

  function onEdit(event) {
    if (disposed || !byElement.has(event.target)) return;
    render();
  }

  function onFocusOut(event) {
    if (disposed || !byElement.has(event.target)) return;
    if (!composing.has(event.target)) revealed.add(event.target);
    render();
  }

  function onCompositionStart(event) {
    if (disposed || !byElement.has(event.target)) return;
    composing.add(event.target);
    render();
  }

  function onCompositionEnd(event) {
    if (disposed || !byElement.has(event.target)) return;
    composing.delete(event.target);
    render();
  }

  function onSubmit(event) {
    // Phòng thử không có nghiệp vụ gửi; không biến Enter thành gửi mạng.
    event.preventDefault();
    if (!disposed) status.textContent = "Phòng thử chỉ đọc trạng thái; không gửi dữ liệu.";
  }

  function inspect() {
    if (disposed) return;
    if (composing.size > 0) {
      status.textContent = "Hoàn tất ghép chữ trước khi yêu cầu giải thích toàn bộ.";
      return;
    }
    for (const { element } of controls) revealed.add(element);
    render();
    status.textContent = "Đã đọc hiện tại, không gọi checkValidity hoặc reportValidity.";
  }

  function capture() {
    if (disposed) return;
    if (composing.size > 0) {
      status.textContent = "Chưa chụp khi một ô đang ghép chữ.";
      return;
    }
    const states = render();
    captureNumber += 1;
    const flagsOnly = states.map(({ id, label, willValidate, flags }) =>
      ({ id, label, willValidate, flags }));
    snapshot.textContent = JSON.stringify({ captureNumber, controls: flagsOnly }, null, 2);
    status.textContent = `Đã chụp mốc ${captureNumber}; snapshot không tự đổi theo input.`;
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    owner.abort();
    composing.clear();
    revealed.clear();
    // Xóa đúng quy tắc riêng mà bộ đọc này đã đặt, không đụng quy tắc nơi khác.
    lesson.setCustomValidity("");
    for (const item of controls) {
      item.element.removeAttribute("aria-invalid");
      item.error.textContent = "";
    }
    fieldset.disabled = true;
    inspectButton.disabled = true;
    captureButton.disabled = true;
    disposeButton.disabled = true;
    caption.textContent = "Bảng giữ lần đọc trước khi gỡ; không còn cập nhật.";
    count.textContent = "Bộ đọc đã gỡ; sáu control bị khóa cho phòng thử này.";
    status.textContent = "Đã gỡ listener và quy tắc riêng. Tải lại trang để có instance mới.";
  }

  listen(form, "input", onEdit);
  listen(form, "change", onEdit);
  listen(form, "focusout", onFocusOut);
  listen(form, "compositionstart", onCompositionStart);
  listen(form, "compositionend", onCompositionEnd);
  listen(form, "submit", onSubmit);
  listen(inspectButton, "click", inspect);
  listen(captureButton, "click", capture);
  listen(disposeButton, "click", dispose);
  render();
})();
</script>
</html>
```

### Những quyết định cần đọc từ mã

**Dữ kiện trước, câu chữ sau.** `read()` chép đủ 11 Boolean; `explain()` chọn đúng một câu theo chính sách của phòng thử. Bảng vẫn hiển thị tất cả cờ lỗi. Nhờ vậy, việc sửa thứ tự câu chữ không làm mất nguyên nhân thứ hai.

**Không đồng nhất việc không tham gia với việc đúng.** Hàm giải thích xét `willValidate` trước. Bộ đếm chỉ cộng lỗi của ứng viên, còn cột `valid thô` vẫn giữ trạng thái đọc trực tiếp. Hai cột có thể cần được xem cùng nhau; không sửa một cờ để làm chúng trông “hợp lý” hơn.

**Một chủ sở hữu cho custom validity.** Bộ đọc chỉ đặt chính sách `BP-000` trên ô mã bài của nó. Cứ mỗi lần đối chiếu, thông báo cũ của chính sách này được xóa rồi tính lại. Không gọi `setCustomValidity()` để dịch mọi lỗi native thành custom error; làm vậy sẽ che trách nhiệm của các loại cờ.

**Không sửa văn bản người đang ghép.** Các handler chỉ quan sát. Chúng không trim, viết hoa, cắt độ dài hoặc gán lại `value`. Khi đang composition, phần báo lỗi cạnh trường tạm không trình bày phán quyết. Bảng là công cụ chẩn đoán có thể hiển thị trạng thái trung gian; nó không được dùng để tự động gửi hay xóa bản nháp.

**Không tạo một lượt kiểm tra trong khi render.** `render()` không gọi `checkValidity()` hoặc `reportValidity()`. Bấm đọc không làm tooltip xuất hiện hoặc sinh invalid chỉ vì vòng lặp cần đếm. Nếu sau này có nút kiểm tra native, hãy đặt đường đó riêng và ghi rõ tác động sự kiện.

**Cleanup không xóa bài hoặc gửi dữ liệu.** `dispose()` thu hồi chín đăng ký thông qua signal, xóa chính thông báo custom mà nó sở hữu và khóa phòng thử. Bảng được ghi rõ là lần đọc trước khi gỡ. Snapshot vẫn là dữ kiện quá khứ, không giả làm trạng thái của các control vừa bị khóa.

Đối với giao diện phục vụ người dùng thật, nhãn, gợi ý và câu sửa lỗi nên có nghĩa khi không nhìn màu. Việc nêu chính xác phải sửa gì quan trọng hơn việc phô bày tên cờ. Demo giữ bảng kỹ thuật vì đây là phòng học, còn lỗi cạnh control được nối bằng `aria-describedby`. [W3C WAI: User Notification](https://www.w3.org/WAI/tutorials/forms/notifications/)

## 6. Ma trận thử: đối chiếu đầu ra, không chỉ nhìn viền đỏ

Mỗi hàng là một ca độc lập. Tải lại trang trước từng ca nếu không có chỉ dẫn khác. “Đọc” trong bảng là bấm **Đọc và giải thích hiện tại**. Không kỳ vọng câu native giống nhau giữa ngôn ngữ trình duyệt.

| Ca | Thao tác và dữ kiện | Kết quả cần quan sát |
| --- | --- | --- |
| Mã bắt buộc | Giữ mã trống, số phút mặc định 10; đọc | Hàng mã có `valueMissing`; câu riêng yêu cầu giá trị bắt buộc |
| Mã sai khuôn | Nhập `BP-12`; đọc | `patternMismatch` của mã; không báo thiếu mã |
| Mã dành riêng | Nhập `BP-000`; đọc | `customError=true`, pattern đúng; câu giải thích mã dành riêng |
| Hết lỗi riêng | Từ ca mã dành riêng đổi thành `BP-123` | `customError` trở về false; không cần tải lại để xóa lỗi cũ |
| Dưới khoảng | Mã BP-123, nhập số 0 | `rangeUnderflow=true`; với bộ mốc này 0 không lệch step tính từ 5 |
| Lệch mốc | Mã BP-123, nhập số 7 | `stepMismatch=true`, không underflow và không overflow |
| Hai cờ số | Mã BP-123, nhập số 27 | `rangeOverflow` và `stepMismatch` cùng true; lời ưu tiên nói giới hạn 25 |
| Email tùy chọn | Để email rỗng, các trường khác hợp lệ | Không có `typeMismatch` của email chỉ vì rỗng |
| Email sai cú pháp | Nhập `not-an-address` vào ô email giả | `typeMismatch=true`; chỉ là thử cú pháp, không gửi email |
| Ghi chú ngắn | Tự gõ `abc` vào ghi chú rồi rời ô | Kiểm tra `tooShort` theo lần người dùng sửa; nội dung không tự bị cắt hay sửa |
| Ghi chú đúng | Gõ `abcd` | Không còn lỗi độ dài tối thiểu của ghi chú |
| Snapshot | Mã rỗng: chụp, sau đó sửa mã BP-123 | Bảng hiện tại đổi; snapshot vẫn có cờ thiếu mã của mốc chụp |
| Gỡ | Bấm Gỡ bộ đọc | Listener không còn hoạt động; bảng ghi rõ là lần đọc trước khi gỡ |

Hai biên phải được thử có chủ đích:

- **Đang ghép chữ rồi yêu cầu chụp:** khi hệ điều hành/bộ gõ đang có một phiên composition thực, yêu cầu chụp bị từ chối và snapshot cũ được giữ. Không giả định mọi cách gõ tiếng Việt đều tạo cùng một chuỗi sự kiện; hãy ghi môi trường khi kiểm thử.
- **Nhiều lỗi mà chỉ sửa một điều:** với số 27, sửa thành 30 sẽ hết lệch step nhưng vẫn vượt max. Thông điệp cận trên có thể không đổi trong khi danh sách cờ đã đổi. Điều đó không có nghĩa UI bị kẹt.

`badInput` là ca phụ thuộc UI. Nếu input số của môi trường cho giữ trạng thái số chưa hoàn chỉnh, quan sát các cờ và giá trị đọc được ngay khi đó. Nếu môi trường chặn ký tự hoặc chuẩn hóa trước, ghi nhận “không tạo được trạng thái này bằng thao tác đã thử”; không ép kỳ vọng của một máy lên máy khác.

Với `tooLong`, maxlength thường ngăn thao tác vượt giới hạn. Không cố suy ra lỗi chỉ từ việc không gõ thêm được. Bài học cần phân biệt **ràng buộc đang ảnh hưởng UI** với **cờ lỗi hiện đang true**. Không phải mọi cờ đều dễ kích hoạt bằng một nút “nạp mẫu”.

## 7. Quy tắc riêng, thông báo cũ và model của ứng dụng

`setCustomValidity()` với chuỗi khác rỗng tạo trạng thái custom error. Khi điều kiện đó hết, ứng dụng phải đặt lại chuỗi rỗng. Điều này chỉ xóa lỗi custom; nó không bảo đảm các cờ native còn lại đều false. [MDN: setCustomValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity)

Cách đọc hợp đồng của demo:

1. Mã rỗng cần được diễn giải bằng yêu cầu bắt buộc, không phải bằng thông báo reserved của lần trước.
2. Mã `BP-000` đúng khuôn nhưng vi phạm chính sách phòng thử.
3. Mã `BP-123` không còn lỗi custom của chính sách đó.
4. Trường khác vẫn có thể sai; việc sửa mã không xác nhận toàn form.

Đừng lấy `validationMessage` của lần trước làm cờ cho lần sau. Đầu vào có thể thay đổi, control có thể đổi cấu hình, hoặc một rule khác có thể có chủ sở hữu khác. Nếu một ứng dụng có nhiều rule trên cùng control, hãy gom chúng thành một nơi tính thông báo, thay vì cho nhiều module liên tục ghi đè rồi xóa lỗi của nhau.

### Từ trạng thái control sang dữ liệu nghiệp vụ

Một số phút có cờ valid không tự trả về một model hoàn chỉnh. Ứng dụng còn cần biết đây có phải trường nó đang sở hữu, số có hữu hạn và thuộc quy tắc của bước hiện tại không, các trường liên quan có nhất quán không. Khi có máy chủ, máy chủ phải kiểm tra dữ liệu nhận được theo cùng hợp đồng nghiệp vụ; phản hồi phía trình duyệt là lớp hỗ trợ nhập liệu, không thay cho quyết định ở bên nhận.

Cần tách hai bản ghi:

- Bản chẩn đoán control: `willValidate`, các cờ, thời điểm đọc hoặc revision.
- Model được chấp nhận: các trường được phép, kiểu và giá trị đã kiểm tra cho thao tác cụ thể.

Ví dụ nhỏ dưới đây không đọc DOM. Nó kiểm tra một cấu hình lịch học giả đã được giải mã thành dữ liệu thuần. Nó cho thấy quy tắc ứng dụng có tên và miền riêng, không phải việc dò một câu tooltip:

```js
function checkPlanModel(model) {
  if (!model || typeof model !== "object" || Array.isArray(model)) {
    return { ok: false, reason: "shape" };
  }
  if (typeof model.lesson !== "string" || model.lesson.length !== 6 ||
      !/^BP-[0-9]{3}$/.test(model.lesson)) {
    return { ok: false, reason: "lesson-format" };
  }
  if (model.lesson === "BP-000") {
    return { ok: false, reason: "reserved-lesson" };
  }
  if (!Number.isInteger(model.minutes) || model.minutes < 5 ||
      model.minutes > 25 || (model.minutes - 5) % 5 !== 0) {
    return { ok: false, reason: "minutes-domain" };
  }
  return { ok: true, value: { lesson: model.lesson, minutes: model.minutes } };
}

console.log(checkPlanModel({ lesson: "BP-123", minutes: 15 }));
// { ok: true, value: { lesson: "BP-123", minutes: 15 } }
```

Bộ kiểm tra thuần này là một ví dụ giải thích miền dữ liệu, không tự xây model từ control, không đưa dữ liệu vào HTML và không gửi đi. Nó chỉ tạo object mới với hai trường cho phép. Khi tái dùng trong một hệ thống có bên nhận, cần giữ lại kiểm tra ở bên nhận, không dựa vào việc UI trước đó đã hiển thị “không có cờ lỗi”.

## 8. Kiểm thử đúng tầng, tránh bằng chứng đánh tráo

Tách ba loại thử nghiệm để biết kết luận nào có cơ sở:

| Tầng | Có thể kiểm tra | Không tự chứng minh |
| --- | --- | --- |
| Hàm thuần với record giả | Thứ tự chọn thông điệp, bảo toàn nhiều cờ, điều kiện lọc ứng viên | Native ValidityState của một trình duyệt |
| DOM thực với input được tạo riêng | Cờ hiện tại, sự kiện invalid, custom validity, snapshot | Hành vi IME/tooltip/nhập số trên mọi thiết bị |
| Tương tác trình duyệt thật | Gõ, dán, composition, focus, UI giới hạn độ dài và phản hồi native | Đã gửi hoặc lưu thành công ở một máy chủ không được gọi |

Record giả phải được gọi là record giả. Không gán vào `input.validity` để tạo một trạng thái native trong tưởng tượng. Đó là thuộc tính chỉ đọc. Một test cho `explain()` với `badInput=true` chứng minh nhánh thông báo được chọn đúng, không chứng minh bàn phím đã tạo trạng thái đó.

Với snapshot, hãy kiểm tra theo thứ tự rõ ràng: chụp mốc A, sửa control, xác nhận bảng đọc B, rồi đối chiếu snapshot còn A. Nếu chỉ mở console sau khi sửa và nhìn một object sống, bạn có thể đang xem trạng thái B hai lần.

Với lỗi custom, hãy kiểm tra cả chiều đặt và chiều gỡ. Một test chỉ chứng minh BP-000 có lỗi chưa đủ. Cần đi tiếp sang BP-123 và xác nhận thông báo đã hết; sau đó thử mã rỗng để kiểm tra lỗi required vẫn được phân loại riêng.

Với cleanup, việc nút bị disabled không tự chứng minh listener đã gỡ. Cần đối chiếu lệnh đăng ký với signal và điểm `abort()`, đồng thời thử một callback đã giữ tham chiếu trong bộ kiểm thử có kiểm soát: cờ disposed phải ngăn cập nhật. Demo không có timer hoặc yêu cầu chậm nên không phải hủy công việc mà nó không tạo.

Một bộ testcase hữu ích nên ghi cả dữ kiện, đường thao tác và kết quả. “Ô chuyển đỏ” quá yếu: CSS có thể đổi mà cờ không đổi, hoặc control đang không tham gia validation. Ghi `willValidate`, tên cờ true và câu ứng dụng đã chọn giúp tìm đúng lớp sai.

## Lỗi thường gặp và cách sửa

Giữ nguyên câu hỏi chẩn đoán, nhưng biến mỗi triệu chứng thành một phép sửa có thể kiểm chứng:

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Coi thông điệp rỗng là model hợp lệ | Control có thể không là ứng viên, hoặc model còn quy tắc riêng; chuỗi rỗng không xác nhận kết quả nghiệp vụ | Đọc cả willValidate/cờ; giải mã và kiểm tra model ở bước xử lý riêng, giữ kiểm tra tại bên nhận |
| Mong một record snapshot tự đổi theo lần nhập sau | Nhầm lịch sử đã chép với đối tượng validity sống; có thể dùng dữ kiện cũ để quyết định cho giá trị mới | Chép rõ Boolean khi chụp; gọi lại read khi cần hiện tại; hiển thị mốc snapshot thay vì sửa lịch sử |
| Đúng khuôn nhưng vẫn customError | Thông báo riêng chưa được thu hồi khi điều kiện hết; lần gán value bằng mã cũng không tự chạy mọi listener | Gom quyền sở hữu rule vào một nơi; xóa chuỗi custom cũ rồi tính lại; sau lệnh ghi gọi quy trình đối chiếu |
| Chỉ giữ rangeOverflow rồi bỏ stepMismatch | Ép các cờ thành enum làm mất nguyên nhân đồng thời; sửa cận trên chưa chắc sửa mốc bước | Giữ đủ bộ cờ; chỉ ưu tiên câu ở lớp trình bày; đối chiếu ca 27 rồi 30 |
| Đồng nhất tooShort với phép so sánh length cho mọi lần gán | Chưa xét chuỗi rỗng, loại control và nguồn sửa; test bằng script không chứng minh thao tác người dùng | Ghi rõ dữ kiện và đường sửa; thử gõ/dán bằng trình duyệt thật; dùng quy tắc model riêng nếu cần kiểm tra độc lập đường nhập |
| Mỗi lần render lại phát invalid | Renderer gọi checkValidity/reportValidity hoặc gọi lại chúng ngay trong handler invalid | Giữ read/render chỉ quan sát; đặt yêu cầu kiểm tra ở thao tác riêng và đếm invalid trong fixture độc lập |
| Công nghệ hỗ trợ đọc bảng lỗi dồn dập | Toàn bộ bảng kỹ thuật là live region hoặc phản hồi native được gọi trên mỗi lượt sửa; người học khó theo focus | Chỉ status thao tác có role=status như mẫu; gắn hướng sửa cạnh ô bằng aria-describedby; thử focus/thông báo ở môi trường mục tiêu |
| Lỗi hiện lúc ghép chữ rồi mã tự sửa control | Trộn quan sát trạng thái tạm với quyền chốt/chuẩn hóa; IME có thể mất nội dung hoặc vị trí sửa | Không ghi value trong listener quan sát; giữ cờ composition, hoãn lệnh chụp và thử bộ gõ thật; mock chỉ chứng minh logic gác cửa |

## Bài thực hành

Mỗi bài dùng bản sao phòng thử mới hoặc dữ kiện thuần được nêu. Không mang trạng thái revealed, composing hoặc snapshot của bài trước sang bài sau.

### Bài 1. Một câu hiển thị, hai cờ nguyên nhân

Nhập mã BP-123 và số phút 27, rồi đọc. Ghi danh sách cờ lỗi của số phút và câu đang hiển thị. Đổi số phút thành 30 rồi đọc lại.

Đầu ra cần nộp: bảng hai hàng gồm giá trị, cờ true và câu đã chọn. Giải thích vì sao câu có thể giữ nguyên trong khi số cờ giảm. Không kết luận lỗi step đã hết chỉ vì thông báo không nhắc step.

### Bài 2. Snapshot không phải object sống

Giữ mã rỗng, chụp snapshot đầu tiên. Nhập BP-123, bấm đọc nhưng chưa chụp lại. So sánh cờ valueMissing của hàng hiện tại với cờ trong snapshot.

Đầu ra cần nộp: hai Boolean và giải thích mốc của mỗi Boolean. Bấm chụp lần hai rồi xác nhận số mốc tăng, snapshot mới thay snapshot cũ, không tạo một lịch sử tăng không giới hạn.

### Bài 3. Quy tắc custom có hai chiều

Dùng một bản mới, lần lượt nhập BP-000, BP-123 và chuỗi rỗng. Sau mỗi bước ghi ba cờ valueMissing, patternMismatch, customError và câu của ứng dụng.

Đầu ra cần nộp: bảng ba hàng. Nêu lỗi nào thuộc khai báo HTML, lỗi nào do phòng thử đặt và điểm nào trong code thu hồi lỗi custom cũ. Không sửa pattern để “làm mất” một lỗi riêng.

### Bài 4. Kiểm thử chính sách bằng record thuần

Tách hàm `explain()` sang một bản thử riêng. Tạo record giả với willValidate false nhưng flags.customError true; record thứ hai có willValidate true, valid false, badInput true và valueMissing true. Các cờ khác của mỗi record là false, nativeMessage là chuỗi mẫu tự đặt.

Đầu ra cần nộp: câu cho mỗi record và lý do chọn nhánh. Ghi rõ đây là phép thử chính sách, không phải hai trạng thái đã tạo trong một input số thực. Bổ sung một test đọc record đã chụp sau khi source object đổi để chứng minh bạn hiểu ranh giới snapshot.

### Bài 5. Đường cập nhật bằng mã và độ dài

Trong một fixture DOM độc lập, tạo textarea có minlength 4, không required. So sánh ca để trống, ca người dùng gõ abc rồi blur và ca một lệnh ứng dụng gán mẫu `ab` bằng property value. Với ca bằng mã, kiểm tra model theo quy tắc bạn định nghĩa thay vì giả định lần gán property mô phỏng đầy đủ một thao tác người dùng.

Đầu ra cần nộp: ghi rõ loại bằng chứng của mỗi ca, cờ quan sát thực tế và quy tắc ứng dụng dùng để quyết định. Nếu chưa có trình duyệt thật, chỉ nộp dự đoán kèm kế hoạch thử; không đổi dự đoán thành kết quả đã kiểm thử.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

| Phút | Cờ lỗi true trong ca đã nêu | Câu của phòng thử |
| --- | --- | --- |
| 27 | rangeOverflow, stepMismatch | Số phút mẫu không quá 25. |
| 30 | rangeOverflow | Số phút mẫu không quá 25. |

Các mốc bước cách min 5 một bội của 5. Với 27, phần chênh là 22 nên không thuộc mốc; với 30, phần chênh là 25 nên thuộc mốc nhưng vẫn vượt max. Hàm explain ưu tiên rangeOverflow trước stepMismatch, do đó câu không đổi. Bảng cờ mới là bằng chứng lỗi thứ hai đã hết.

### Bài 2

Ở mốc đầu, valueMissing của mã trong snapshot là true. Sau khi nhập BP-123 và đọc, valueMissing ở bảng hiện tại là false, nhưng trong snapshot vẫn true. capture đã chép các Boolean vào object mới rồi đưa thành chuỗi JSON; không giữ validity để đọc muộn. Chụp lần hai tăng captureNumber thành 2 và thay nội dung của cùng vùng snapshot; không nối thêm một lịch sử.

Snapshot chỉ chứa id, label, willValidate và flags cho từng control, cùng số mốc ở cấp ngoài. Không đưa value hoặc nativeMessage vào snapshot khi mở rộng lời giải.

### Bài 3

| Mã sau khi đã đối chiếu | valueMissing | patternMismatch | customError | Diễn giải được chọn |
| --- | --- | --- | --- | --- |
| BP-000 | false | false | true | BP-000 là mã dành riêng; thử BP-123. |
| BP-123 | false | false | false | Không có cờ lỗi constraint hiện tại. |
| Chuỗi rỗng | true | false | false | Hãy cung cấp giá trị bắt buộc của trường này. |

Khuôn chỉ nhận BP- và ba chữ số nên hai mã đầy đủ cùng đúng định dạng. Custom error là chính sách riêng của phòng thử; updateOwnRule xóa thông báo trước, chỉ đặt lại khi giá trị đúng bằng BP-000 và không đang composition. Required là khai báo HTML của mã rỗng. Không đổi pattern để thay thế hoặc che một rule khác.

### Bài 4

Record thứ nhất cho “Không tham gia constraint validation hiện tại.” vì explain xét willValidate trước mọi cờ. Record thứ hai cho “Chưa đọc được giá trị theo kiểu ô; hoàn tất hoặc sửa phần nhập.” vì badInput được ưu tiên trước valueMissing. Cả hai là fixture dữ liệu, không phải tuyên bố đã tạo ra các trạng thái native đó.

Ví dụ kiểm chứng ranh giới copy bằng dữ liệu thuần, chạy độc lập và không đụng input thật:

```js
const names = [
  "valueMissing", "typeMismatch", "patternMismatch", "tooLong", "tooShort",
  "rangeUnderflow", "rangeOverflow", "stepMismatch", "badInput", "customError",
  "valid"
];
const source = Object.fromEntries(names.map(name => [name, false]));
source.valueMissing = true;
const atCapture = Object.fromEntries(names.map(name => [name, source[name]]));
source.valueMissing = false;
source.valid = true;
console.assert(atCapture.valueMissing === true);
console.assert(atCapture.valid === false);
console.assert(source.valueMissing === false);
```

Đổi source không đổi các Boolean đã chép. Với demo thật, capture còn chủ động chỉ chọn metadata/cờ, không chụp giá trị nhập.

### Bài 5

Dùng textarea minlength 4 không required và ba fixture riêng. Chuỗi rỗng không mắc tooShort chỉ vì ngắn hơn 4. Khi người dùng sửa thành abc, dự đoán tooShort là true theo điều kiện user-edit của nền tảng. Với fixture mới chỉ được gán mẫu ab bằng mã, dự đoán tooShort là false vì lần sửa cuối không phải thao tác người dùng. Đây chưa phải kết quả native đã chạy. Không dùng dự đoán đó để chấp nhận model: vẫn kiểm tra mô hình riêng nếu quy tắc yêu cầu mọi chuỗi khác rỗng đều dài ít nhất 4.

Một quy tắc thuần cho đúng yêu cầu bài là `typeof value === "string" && (value === "" || value.length >= 4)` (đơn vị UTF-16); khi đó ab và abc đều không được model chấp nhận, còn chuỗi rỗng được phép. Quy tắc này không giả lập ValidityState. Khi ghi kết quả native, nêu trình duyệt và đường thao tác thực sự; chưa chạy trình duyệt thì giữ nhãn “dự đoán/kế hoạch thử”, không ghi PASS native.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao valid là true không trả lời cùng câu hỏi với willValidate là true, và cần giữ cả hai trong một bản chẩn đoán?
2. Một control có hai cờ lỗi đúng nhưng chỉ hiển thị một câu. Điều gì được phép thay đổi khi đổi chính sách ưu tiên, điều gì phải được giữ?
3. Vì sao giữ biến trỏ tới control.validity khác với chép từng Boolean khi cần lịch sử?
4. Khi chỉ cần đếm các control đang có lỗi, vì sao gọi checkValidity trong map định dạng có thể tạo tác dụng phụ không mong muốn?
5. Xóa custom validity có bảo đảm hết mọi lỗi native không? Ai nên chịu trách nhiệm khi nhiều rule dùng cùng một control?
6. Một test record giả với badInput=true và một test gõ số trên thiết bị thật cho phép kết luận khác nhau thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. valid mô tả không có cờ lỗi nào đúng; willValidate nói control thuộc diện xét hay không. Khả năng tham gia không xác nhận giá trị, và việc không tham gia không thay cho quy tắc của model. Giữ cả hai để đọc đúng cột đếm và cờ thô.
2. Được đổi câu ưu tiên và thứ tự giải thích phù hợp tình huống, nhưng không được xóa cờ còn lại khỏi snapshot/bảng chỉ để khớp một câu. Hai cờ là dữ kiện; câu hiển thị là quyết định của ứng dụng.
3. Đối tượng validity sống phản ánh control khi đọc thuộc tính về sau. Chép Boolean tạo các giá trị tại mốc trước; do đó lịch sử cần copy tường minh và hành động hiện tại cần một lần đọc mới.
4. checkValidity là yêu cầu kiểm tra có thể phát invalid chứ không phải phép đọc thuần. Renderer có thể làm xuất hiện một luồng sự kiện phụ hoặc tái nhập handler; dùng thuộc tính khi chỉ quan sát và đặt lệnh kiểm tra ở đường riêng.
5. Chuỗi rỗng chỉ thu hồi lỗi custom. Required, pattern hoặc cận số vẫn có thể sai. Nên có một nơi tổng hợp/ghi lỗi riêng theo quyền sở hữu, tránh module này vô tình xóa lỗi module khác.
6. Test record giả xác minh nhánh chính sách thông điệp và bản sao; không xác minh việc UI thật tạo được badInput. Phép thử thiết bị cần ghi môi trường, thao tác và cờ đọc được; có thể không tạo được ca bằng cùng một chuỗi ký tự trên mọi máy.

</details>

## Checklist trước khi xuất bản

- [ ] Bộ đọc lấy đúng sáu control mẫu và xác nhận chúng thuộc form của instance.
- [ ] Record giữ riêng willValidate, mười cờ lỗi và valid; không coi cờ là enum.
- [ ] Bảng giữ cả overflow và step cho 27 phút, dù câu ưu tiên chỉ nói max.
- [ ] Bản snapshot không chứa value, nativeMessage, Event hoặc tham chiếu validity sống.
- [ ] Sau khi chụp mã rỗng rồi sửa BP-123, snapshot vẫn đúng mốc cũ và bảng hiện tại đổi.
- [ ] BP-000 → BP-123 → rỗng đặt và xóa customError đúng chiều, không làm mất required.
- [ ] Đọc/render không gọi checkValidity hoặc reportValidity để đếm hoặc định dạng.
- [ ] Control không tham gia có nhãn riêng, không bị tính thành ứng viên lỗi cần sửa.
- [ ] Composition không bị ghi lại value; lệnh chụp trong phiên đang biết giữ snapshot cũ.
- [ ] Lỗi cạnh trường có hướng sửa và liên kết mô tả; không dùng riêng màu hoặc bảng live dồn dập.
- [ ] Dispose abort đúng chín listener, thu hồi rule riêng và chặn callback cũ sửa báo cáo.
- [ ] Kết quả native/IME/tooltip được tách khỏi mock; ghi rõ ca chưa chạy trình duyệt thật.

## Kết luận

Đọc ValidityState hiệu quả là giữ đúng lớp dữ kiện: control có tham gia hay không, cờ nào đúng lúc đọc, thông điệp nào được chọn cho người dùng và model nào thật sự được phép đi tiếp. Sao chép cờ khi cần lịch sử; đọc lại hiện tại khi cần hành động. Giữ việc quan sát tách khỏi API có tác động sự kiện, và giữ validation phía trình duyệt tách khỏi kết quả nghiệp vụ của hệ thống.

## Tài liệu tham khảo

- [MDN: ValidityState](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState): giao diện và danh sách cờ; dùng để tra tên thuộc tính, không coi đối tượng nền tảng là plain object.
- [WHATWG HTML: Constraint validation API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api): nguồn chuẩn cho validity sống, willValidate và các bước kiểm tra; cùng trang có quy tắc độ dài và trạng thái control.
- [MDN: Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation): bối cảnh ràng buộc HTML, quy tắc riêng và trách nhiệm kiểm tra dữ liệu ở bên nhận.
- [MDN: badInput](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/badInput), [typeMismatch](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/typeMismatch) và [patternMismatch](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/patternMismatch): phân biệt chuyển đổi đầu vào, cú pháp loại và khuôn giá trị.
- [MDN: tooShort](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/tooShort) và [tooLong](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/tooLong): chú ý điều kiện áp dụng độ dài; không dùng lần gán property làm phép thử tương đương người dùng sửa.
- [MDN: rangeUnderflow](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/rangeUnderflow), [rangeOverflow](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/rangeOverflow) và [stepMismatch](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/stepMismatch): phân biệt khoảng giá trị với các mốc bước của control.
- [MDN: willValidate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/willValidate) và [validationMessage](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/validationMessage): tách diện tham gia với chuỗi phản hồi nền tảng.
- [MDN: checkValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checkValidity) và [reportValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/reportValidity): tác động của đường kiểm tra so với đường báo phản hồi.
- [MDN: setCustomValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity): vòng đời thông báo riêng và việc phải xóa thông báo khi điều kiện hết.
- [W3C WAI: User Notification](https://www.w3.org/WAI/tutorials/forms/notifications/): cách trình bày phản hồi dễ hiểu, có hướng sửa và gắn với control phù hợp.
