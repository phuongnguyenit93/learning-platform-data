# Các ràng buộc required, pattern, minlength, maxlength, min, max và step

> **Trọng tâm bài học:** Chọn đúng loại control và bảy thuộc tính ràng buộc để kiểm tra sự hiện diện, định dạng, độ dài và lưới số của một kế hoạch học thử. **Nguyên tắc cốt lõi:** Ràng buộc báo điều kiện chưa đạt chứ không tự sửa bản nháp; chỉ công bố snapshot sau khi cả kiểm tra native và quy tắc model của lượt nhận đều thành công.

## Mục tiêu học tập

- Phân loại yêu cầu thành bắt buộc, định dạng, độ dài, miền số hoặc lưới số.
- Chọn thuộc tính áp dụng đúng cho text, textarea, number, select và checkbox.
- Tính các giá trị hợp lệ từ min, max và mốc step, không mặc định mốc luôn bằng 0.
- Đối chiếu độ dài UTF-16, thao tác sửa thật và giá trị model mà không làm hỏng văn bản đang composition.
- Kiểm chứng đường từ chối giữ nguyên snapshot và đường chốt mới chỉ nhận dữ kiện hiện tại.
- Rà soát hướng dẫn nhập, phản hồi có thể truy cập và cleanup theo tuổi thọ của phòng thử.

Một biểu mẫu chọn bài học có thể yêu cầu mã bài đúng dạng, tiêu đề đủ dài và thời lượng nằm trên một lưới số xác định. Đó là những điều kiện nên diễn đạt ngay trong HTML thay vì chờ một hàm JavaScript tự đoán lại toàn bộ.

Bài này xây dựng một phòng thử **chỉ chạy cục bộ**. Bạn quan sát ràng buộc của trình duyệt, thay một tham số và xem vì sao giá trị trước đó không còn phù hợp. Sau đó một nút chốt riêng đọc các control thành model. Không có tài khoản, thông tin cá nhân, tải tệp, lưu trữ hay yêu cầu mạng.

Cần biết cách lấy phần tử DOM, đọc property, thêm/gỡ listener và phân biệt chuỗi với số. Mục tiêu ở đây là thiết kế đúng hợp đồng ràng buộc; việc thay toàn bộ giao diện báo lỗi native không thuộc phạm vi bài.

## 1. Chọn đúng loại ràng buộc trước khi viết điều kiện

Có ba câu hỏi khác nhau:

1. **Có bắt buộc cung cấp không?** Ví dụ, mã bài không được bỏ trống.
2. **Nếu đã có, hình dạng và miền giá trị nào được chấp nhận?** Ví dụ, mã gồm hai chữ hoa và ba chữ số, thời lượng từ 10 đến 50.
3. **Giá trị đó có đủ ý nghĩa cho nghiệp vụ không?** Ví dụ, tiêu đề chỉ chứa khoảng trắng không phải một tên bài hữu ích.

HTML giải quyết nhiều điều kiện ở hai câu đầu. Câu thứ ba vẫn cần quy tắc model, và ứng dụng có máy chủ cần kiểm tra tương ứng ở nơi nhận. Một giao diện báo “hợp lệ” không phải giấy xác nhận quyền hay bằng chứng đã lưu.

Bảng dưới là bản đồ dùng trong bài, không phải danh sách mọi loại input:

| Thuộc tính | Câu hỏi trực tiếp | Control minh họa | Cờ thường liên quan |
| --- | --- | --- | --- |
| required | Có thiếu giá trị bắt buộc? | text, number, textarea, select, checkbox | valueMissing |
| pattern | Chuỗi không rỗng có khớp định dạng? | input type=text | patternMismatch |
| minlength | Văn bản người dùng nhập có quá ngắn? | text, textarea | tooShort |
| maxlength | Văn bản có vượt giới hạn độ dài? | text, textarea | tooLong |
| min | Giá trị có nhỏ hơn cận dưới? | number, date | rangeUnderflow |
| max | Giá trị có lớn hơn cận trên? | number, date | rangeOverflow |
| step | Giá trị có nằm đúng lưới được phép? | number, time | stepMismatch |

Kiểu control quyết định thuộc tính nào có tác dụng. `maxlength` không giới hạn độ lớn của một số; `pattern` không phải cách khai báo định dạng cho textarea hay input number. Muốn giới hạn số, dùng đúng type cùng min/max/step. Muốn một mã có thể bắt đầu bằng số 0, thường nên giữ nó là chuỗi thay vì đổi thành số.

Nguồn đối chiếu: [bảng thuộc tính theo trạng thái input của HTML Standard](https://html.spec.whatwg.org/multipage/input.html#the-input-element), [MDN: Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation).

### Trạng thái hợp lệ không phải hành động gửi

Đọc `control.validity` là quan sát trạng thái. `reportValidity()` yêu cầu trình duyệt kiểm tra và trình bày vấn đề nếu có. Không phương thức nào trong hai điều đó tự hoàn thành nghiệp vụ “nhận kế hoạch”.

Phòng thử dùng nút type=button để tách việc xem cờ khỏi việc chốt model. Form có `method="dialog"` làm đường mặc định không gửi mạng; script còn ngăn submit trong phạm vi form này. Không có nút gửi đi một dịch vụ thật.

## 2. required kiểm tra thiếu, không tự hiểu ý nghĩa

`required` là thuộc tính Boolean: sự **có mặt** của thuộc tính mới là điều quan trọng. Không diễn đạt “không bắt buộc” bằng một chuỗi false trong HTML. Khi cấu hình bằng JavaScript, property `control.required` nhận Boolean rõ ràng.

Trong text/textarea, một chuỗi khoảng trắng vẫn là chuỗi không rỗng. Nếu tên bài không được chỉ gồm dấu cách, cần một quy tắc model nêu riêng, không hứa rằng required sẽ làm việc đó.

Với checkbox, required áp dụng cho việc phải được đánh dấu. Với radio, cần hiểu đúng nhóm cùng tên và form owner; đây không phải quy tắc “phải đánh dấu mọi radio”. Với select một lựa chọn, một option đầu có value rỗng là cách phù hợp để biểu diễn “chưa chọn” trong mẫu có required. Phòng thử dùng option rỗng nằm trực tiếp trong select, không dùng nhãn nhìn thấy để suy giá trị.

`aria-required` có thể truyền đạt ngữ nghĩa trợ năng ở những trường hợp thích hợp, nhưng không tạo cơ chế constraint validation của HTML. Đánh dấu “bắt buộc” trong label và khai báo required giải quyết hai nhu cầu bổ sung cho nhau.

[MDN: required](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/required), [WAI: Validating Input](https://www.w3.org/WAI/tutorials/forms/validation/).

## 3. pattern là hợp đồng chuỗi toàn phần

Phòng thử quy định mã bài có dạng `AB123`: hai chữ hoa ASCII, tiếp theo ba chữ số ASCII.

```html
<label for="example-code">Mã bài, ví dụ AB123</label>
<input id="example-code" type="text"
       required pattern="[A-Z]{2}[0-9]{3}"
       title="Hai chữ hoa A đến Z, tiếp theo ba chữ số 0 đến 9">
```

Không đặt dấu gạch chéo bao quanh pattern như một biểu thức literal trong JavaScript. Nền tảng xét toàn bộ chuỗi chứ không chỉ tìm một đoạn phù hợp ở giữa. `AB123X` và `xAB123` vì vậy không đạt hợp đồng này.

Pattern không thay thế required: ô để trống cần được xử lý bởi chính sách bắt buộc. Pattern cũng không thay cho cú pháp sẵn có của type, chẳng hạn email. Một control có thể phải thỏa nhiều lớp điều kiện.

Chuẩn hiện hành dùng chế độ Unicode `v` khi biên dịch pattern. Với những lớp ký tự phức tạp, dấu có ý nghĩa đặc biệt cần được xử lý theo cú pháp tương ứng. Mẫu ở đây cố ý đơn giản, không nhận biểu thức từ người dùng. Kiểm tra pattern của ứng dụng ngay khi phát triển; biểu thức viết sai không phải một ràng buộc đáng tin cậy. Đừng tự thay một lỗi cấu hình bằng thông báo “bạn nhập sai”.

Luôn viết định dạng bằng lời cạnh control. Người đọc không cần giải regex để biết phải nhập gì; title là phần hỗ trợ, không phải nguồn hướng dẫn duy nhất.

Nguồn: [HTML Standard: pattern](https://html.spec.whatwg.org/multipage/input.html#the-pattern-attribute), [MDN: pattern](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/pattern).

## 4. minlength và maxlength có đơn vị, thời điểm và phạm vi

Hai thuộc tính này đo độ dài theo **đơn vị mã UTF-16**, không phải số byte và không luôn bằng số ký tự người đọc cảm nhận. JavaScript `text.length` phù hợp đơn vị đó cho chuỗi value trong mẫu. Một ký tự ngoài BMP có thể chiếm hai đơn vị; chữ tiếng Việt với dấu kết hợp có thể dài khác dạng dựng sẵn dù nhìn giống nhau.

Vì vậy nhãn “tối đa 12 ký tự” có thể thiếu chính xác khi sản phẩm hỗ trợ nhiều ngôn ngữ. Trong bài, label và bộ đếm nói rõ đơn vị. Ứng dụng cần giới hạn theo cụm ký tự hiển thị phải thiết kế một quy tắc khác và giải thích nó, không giả định maxlength đã thực hiện cùng phép đếm.

`minlength` không tự làm ô trở thành bắt buộc. Ghi chú tùy chọn có thể rỗng; nếu người dùng điền, bài yêu cầu độ dài từ 8 đến 60. Đây là khác biệt giữa “không có ghi chú” và “có một ghi chú quá ngắn”.

Cờ tooShort/tooLong của nền tảng có điều kiện liên quan đến việc người dùng đã chỉnh sửa giá trị. Dữ liệu được khôi phục bằng mã vẫn cần đi qua bộ kiểm tra model rõ ràng. Không dùng một phép gán value làm phép thử thay thế cho thao tác nhập thật khi đang kiểm tra hành vi native.

Trình duyệt thường chặn hoặc giới hạn thao tác nhập vượt maxlength. Vì vậy không thấy tooLong trong một ca gõ không có nghĩa thuộc tính bị hỏng. Hãy quan sát cả value thực tế sau thao tác; đừng đòi giao diện phải tạo ra giá trị mà nó đã không cho nhập.

Với textarea, quy tắc độ dài xử lý xuống dòng theo API value; không đếm cặp xuống dòng của một body truyền mạng để suy lại độ dài trên control.

Nguồn: [MDN: minlength](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/minlength), [MDN: maxlength](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/maxlength), [HTML Standard: giới hạn độ dài control](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#attr-fe-maxlength).

## 5. min, max và step tạo miền giá trị, không tự sửa giá trị

### 5.1. Cận dưới và cận trên được tính cả hai đầu

Với `type="number" min="10" max="50"`, 10 và 50 thuộc miền; 9 ở dưới cận, 51 ở trên cận. Một ô number không bắt buộc có thể rỗng. Nếu bắt buộc nhập một số, vẫn cần required.

Đọc số bằng `valueAsNumber` giúp tách giá trị số khỏi chuỗi hiển thị; trường rỗng hoặc không chuyển được có thể cho NaN. Không dùng `Number("")` rồi vô tình biến thiếu dữ liệu thành 0. Phòng thử xét chuỗi rỗng trước khi đọc một trường số tùy chọn.

`min` và `max` phải có cú pháp đúng với type. Với date, giá trị HTML dùng dạng năm-tháng-ngày; giao diện lịch có thể hiển thị theo ngôn ngữ khác. Bài không thực hiện quy đổi múi giờ hay quy tắc lịch nghiệp vụ. Không sao chép một cận số sang một cận ngày chỉ vì hai control nhìn tương tự.

[MDN: min](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/min), [MDN: max](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/max).

### 5.2. Step được tính từ mốc, không phải từ số 0 trong mọi trường hợp

Với number trong phòng thử:

```html
<input type="number" min="10" max="50" step="5" required>
```

Các số 10, 15, 20, ..., 50 thỏa lưới. 12 nằm trong khoảng nhưng lệch bước. Nếu đổi step thành 10, miền trở thành 10, 20, 30, 40, 50; giá trị 25 đang có trong ô không tự biến thành 20 hoặc 30 chỉ vì bạn sửa thuộc tính.

Mốc tính bước lấy từ min hợp lệ nếu có; nếu không, có thể lấy từ value **trong thuộc tính HTML**, rồi mới đến mốc mặc định theo type. Không nhầm thuộc tính value ban đầu với property value mà người dùng đang sửa.

Ví dụ độc lập: min=0.5, max=2.5, step=0.5 cho phép 0.5, 1, 1.5, 2, 2.5. 0.75 ở trong khoảng nhưng không nằm đúng lưới.

Step không ghi rõ có giá trị mặc định theo type: number mặc định bước 1; time mặc định độ chia tương ứng 60 giây. Step của time dùng giây, không phải số phút hiển thị. Giá trị `any` bỏ điều kiện lệch bước nhưng không bỏ min/max hoặc required. Step bằng 0 không có nghĩa “mọi số”.

Chọn những đơn vị nguyên phù hợp nghiệp vụ khi có thể. Không viết một phép chia số thực tùy tiện rồi coi nó luôn mô phỏng đúng mọi thuật toán chuyển đổi của control.

Nguồn: [MDN: step](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/step), [HTML Standard: step](https://html.spec.whatwg.org/multipage/input.html#the-step-attribute).

### Luồng chốt của chính phòng thử

Sơ đồ chỉ mô tả nút Chốt cục bộ. Đọc cờ là đường quan sát riêng, không tự gọi bước công bố; submit cũng không được dùng làm lệnh gửi mạng.

```mermaid
flowchart TD
    A["Kích hoạt Chốt cục bộ"] --> B{"Instance còn sống và không composition?"}
    B -->|Không| X["Không nhận lệnh và giữ snapshot"]
    B -->|Có| C["Render cờ của các control hiện tại"]
    C --> D["Gọi reportValidity trên đúng form"]
    D --> E{"Nền tảng báo đạt?"}
    E -->|Không| F["Báo sửa control; không tăng acceptedCount"]
    E -->|Có| G["Chụp chuỗi, số, Boolean và null"]
    G --> H["Kiểm tra model và cấu hình step được phép"]
    H --> I{"Model có vấn đề?"}
    I -->|Có| J["Báo lý do; giữ nguyên snapshot cũ"]
    I -->|Không| K["Tăng acceptedCount và công bố snapshot mới"]
    L["Sửa control hoặc đổi step"] --> M["Chỉ cập nhật trạng thái bản nháp"]
    M --> N["Snapshot đã chốt không tự đổi"]
    O["Chủ sở hữu gỡ phòng thử"] --> P["Đặt disposed, gỡ mười listener và khóa control"]
    P --> X
```

## 6. Ví dụ hoàn chỉnh: một kế hoạch học thử có hai lớp kiểm tra

### Dữ kiện và đường sử dụng

Tạo file `constraint-lab.html`, chép toàn bộ mã dưới đây rồi mở bằng trình duyệt hiện đại có JavaScript. Đây là bài thử cục bộ, không gửi dữ liệu. Chỉ nhập tên bài và ghi chú giả dùng cho học tập.

Mẫu ban đầu hợp lệ có mã AB123, tiêu đề “Học DOM”, ghi chú rỗng, 20 phút, phần ôn tập 1, chế độ solo và checkbox đã chọn. “Chốt cục bộ” tạo một snapshot trong bộ nhớ và hiển thị nó; sửa form sau đó không thay snapshot đã chốt.

Nút Nạp mẫu hợp lệ đưa lưới phút về 5 cùng các giá trị mẫu. Nút đổi step chỉ sửa lưới của trường phút. Nó không xóa value, không sửa model đã chốt và không tự nhận dữ liệu mới. Nút gỡ kết thúc mười listener của instance, khóa các control của mẫu nhưng giữ nội dung đang hiển thị.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử ràng buộc HTML</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 2rem auto;
      padding: 0 1rem; max-width: 54rem; color: #17202a; }
    fieldset { border: 1px solid #87929a; padding: 1rem; }
    .field { margin-block: 1rem; }
    label, .hint { display: block; }
    .hint { color: #46535d; margin: .2rem 0; }
    input:not([type="checkbox"]), textarea, select {
      font: inherit; box-sizing: border-box; max-width: 100%;
      padding: .35rem; border: 2px solid #707d85;
    }
    textarea { width: 100%; }
    button { font: inherit; margin: .25rem; padding: .4rem .7rem; }
    :focus-visible { outline: 3px solid #155eac; outline-offset: 3px; }
    .show-state input:invalid, .show-state textarea:invalid,
    .show-state select:invalid { border-color: #a32222; }
    table { border-collapse: collapse; width: 100%; margin-block: 1rem; }
    th, td { text-align: left; vertical-align: top; border: 1px solid #a4afb6;
      padding: .4rem; overflow-wrap: anywhere; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      padding: 1rem; background: #f0f3f5; }
  </style>
</head>
<body>
<main id="lab">
  <h1>Ràng buộc của kế hoạch học thử</h1>
  <p>Chỉ dùng dữ kiện giả. Không lưu, không gửi mạng.
    Ô bắt buộc được ghi ngay trong nhãn.</p>

  <form id="plan" method="dialog" autocomplete="off">
    <fieldset id="controls">
      <legend>Các dữ kiện của bản nháp</legend>

      <div class="field">
        <label for="code">Mã bài, bắt buộc</label>
        <p id="code-help" class="hint">Hai chữ hoa A–Z rồi ba chữ số 0–9,
          ví dụ AB123. Không thêm dấu cách.</p>
        <input id="code" name="lessonCode" type="text" required
          pattern="[A-Z]{2}[0-9]{3}" aria-describedby="code-help"
          title="Hai chữ hoa A đến Z và ba chữ số 0 đến 9">
      </div>

      <div class="field">
        <label for="title">Tiêu đề giả, bắt buộc</label>
        <p id="title-help" class="hint">Từ 4 đến 12 đơn vị mã UTF-16;
          không chỉ gồm dấu cách. Không tự cắt văn bản khi đang nhập.</p>
        <input id="title" name="lessonTitle" type="text" required
          minlength="4" maxlength="12" aria-describedby="title-help">
      </div>

      <div class="field">
        <label for="note">Ghi chú giả, tùy chọn</label>
        <p id="note-help" class="hint">Để rỗng hoặc nhập từ 8 đến 60
          đơn vị mã UTF-16.</p>
        <textarea id="note" name="note" rows="3" minlength="8"
          maxlength="60" aria-describedby="note-help"></textarea>
      </div>

      <div class="field">
        <label for="minutes">Thời lượng, bắt buộc</label>
        <p id="minutes-help" class="hint">Từ 10 đến 50 phút;
          mốc bước là 10, bước hiện tại 5.</p>
        <input id="minutes" name="minutes" type="number"
          required min="10" max="50" step="5"
          aria-describedby="minutes-help">
      </div>

      <div class="field">
        <label for="portion">Phần ôn tập, tùy chọn</label>
        <p id="portion-help" class="hint">Để rỗng hoặc chọn từ 0.5 đến 2.5,
          bước 0.5 tính từ 0.5. Giá trị chỉ là đơn vị giả của mẫu.</p>
        <input id="portion" name="portion" type="number"
          min="0.5" max="2.5" step="0.5" aria-describedby="portion-help">
      </div>

      <div class="field">
        <label for="mode">Chế độ thử, bắt buộc</label>
        <select id="mode" name="mode" required>
          <option value="">Chưa chọn</option>
          <option value="solo">Tự học</option>
          <option value="pair">Cùng một bạn</option>
        </select>
      </div>

      <div class="field">
        <label><input id="agree" name="acknowledged" type="checkbox" required>
          Tôi đang dùng dữ kiện giả, bắt buộc đánh dấu</label>
      </div>

      <button id="inspect" type="button">Đọc cờ hiện tại</button>
      <button id="fill" type="button">Nạp mẫu hợp lệ</button>
      <button id="grid" type="button">Đổi bước phút 5 ↔ 10</button>
      <button id="accept" type="button">Chốt cục bộ</button>
    </fieldset>
  </form>

  <p id="status" role="status">Chưa chốt model.</p>
  <h2>Trạng thái hiện tại, không phải lịch sử nhập</h2>
  <table>
    <thead><tr><th>Control</th><th>Tham gia</th><th>Cờ lỗi đang bật</th></tr></thead>
    <tbody id="report"></tbody>
  </table>
  <p id="lengths"></p>

  <h2>Snapshot đã chốt gần nhất</h2>
  <pre id="accepted">Chưa có.</pre>
  <button id="dispose" type="button">Gỡ hành vi phòng thử</button>
</main>

<script>
(() => {
  "use strict";
  const lab = document.getElementById("lab");
  const form = document.getElementById("plan");
  const fieldset = document.getElementById("controls");
  const code = document.getElementById("code");
  const title = document.getElementById("title");
  const note = document.getElementById("note");
  const minutes = document.getElementById("minutes");
  const portion = document.getElementById("portion");
  const mode = document.getElementById("mode");
  const agree = document.getElementById("agree");
  const inspect = document.getElementById("inspect");
  const fill = document.getElementById("fill");
  const grid = document.getElementById("grid");
  const accept = document.getElementById("accept");
  const disposeButton = document.getElementById("dispose");
  const status = document.getElementById("status");
  const report = document.getElementById("report");
  const lengths = document.getElementById("lengths");
  const accepted = document.getElementById("accepted");
  const minuteHelp = document.getElementById("minutes-help");

  const fields = [
    [code, "Mã bài"], [title, "Tiêu đề"], [note, "Ghi chú"],
    [minutes, "Phút"], [portion, "Phần ôn"],
    [mode, "Chế độ"], [agree, "Xác nhận dữ kiện giả"]
  ];
  const fieldSet = new Set(fields.map(([control]) => control));
  const textFields = new Set([code, title, note]);
  const flags = [
    "valueMissing", "typeMismatch", "patternMismatch",
    "tooShort", "tooLong", "rangeUnderflow", "rangeOverflow",
    "stepMismatch", "badInput", "customError"
  ];
  const composing = new Set();
  const removers = [];
  let disposed = false;
  let acceptedCount = 0;

  function listen(target, type, callback, capture = false) {
    target.addEventListener(type, callback, capture);
    removers.push(() => target.removeEventListener(type, callback, capture));
  }

  function render() {
    if (disposed) return;
    const rows = fields.map(([control, label]) => {
      const row = document.createElement("tr");
      const activeFlags = flags.filter(flag => control.validity[flag]);
      const cells = [
        label,
        control.willValidate ? "Có" : "Không",
        activeFlags.length ? activeFlags.join(", ") : "Không có cờ lỗi"
      ];
      for (const value of cells) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      }
      return row;
    });
    report.replaceChildren(...rows);
    lengths.textContent = "Độ dài UTF-16: tiêu đề " + title.value.length +
      "; ghi chú " + note.value.length + ".";
    minuteHelp.textContent = "Từ 10 đến 50 phút; mốc bước là 10, bước hiện tại " +
      minutes.step + ".";
  }

  function readSnapshot() {
    return {
      lessonCode: code.value,
      lessonTitle: title.value,
      note: note.value,
      minutes: minutes.valueAsNumber,
      portion: portion.value === "" ? null : portion.valueAsNumber,
      mode: mode.value,
      acknowledged: agree.checked,
      minuteStep: minutes.step
    };
  }

  function modelProblem(data) {
    if (!/^[A-Z]{2}[0-9]{3}$/.test(data.lessonCode))
      return "Mã bài phải gồm hai chữ hoa và ba chữ số.";
    if (data.lessonTitle.length < 4 || data.lessonTitle.length > 12)
      return "Tiêu đề phải dài từ 4 đến 12 đơn vị mã UTF-16.";
    if (data.lessonTitle.trim() === "")
      return "Tiêu đề cần có nội dung khác dấu cách.";
    if (data.note !== "" && (data.note.length < 8 || data.note.length > 60))
      return "Ghi chú phải rỗng hoặc dài từ 8 đến 60 đơn vị mã UTF-16.";
    if (data.minuteStep !== "5" && data.minuteStep !== "10")
      return "Cấu hình bước phút không thuộc hợp đồng của phòng thử.";
    const step = Number(data.minuteStep);
    if (!Number.isInteger(data.minutes) || data.minutes < 10 ||
        data.minutes > 50 || (data.minutes - 10) % step !== 0)
      return "Thời lượng chưa đúng miền và lưới phút đang chọn.";
    if (data.portion !== null &&
        (!Number.isFinite(data.portion) || data.portion < 0.5 ||
         data.portion > 2.5 || (data.portion - 0.5) * 2 % 1 !== 0))
      return "Phần ôn tập phải rỗng hoặc đúng lưới 0.5 đến 2.5.";
    if (data.mode !== "solo" && data.mode !== "pair")
      return "Cần chọn một chế độ thử có trong danh sách.";
    if (!data.acknowledged)
      return "Cần xác nhận chỉ dùng dữ kiện giả.";
    return "";
  }

  function onEdit(event) {
    if (disposed || !fieldSet.has(event.target)) return;
    render();
  }

  function onCompositionStart(event) {
    if (disposed || !textFields.has(event.target)) return;
    composing.add(event.target);
    status.textContent = "Đang dùng bộ gõ; chưa nhận lệnh thay hoặc chốt.";
  }

  function onCompositionEnd(event) {
    if (disposed || !textFields.has(event.target)) return;
    composing.delete(event.target);
    render();
    status.textContent = "Đã kết thúc phiên bộ gõ; bản nháp vẫn chưa được chốt.";
  }

  function canTakeCommand() {
    if (disposed) return false;
    if (composing.size > 0) {
      status.textContent = "Hoàn tất bộ gõ trước khi nhận lệnh này.";
      return false;
    }
    return true;
  }

  function fillValid() {
    if (!canTakeCommand()) return;
    code.value = "AB123";
    title.value = "Học DOM";
    note.value = "";
    minutes.step = "5";
    minutes.value = "20";
    portion.value = "1";
    mode.value = "solo";
    agree.checked = true;
    render();
    status.textContent = "Đã nạp mẫu hợp lệ; snapshot đã chốt không thay đổi.";
  }

  function onInspect() {
    if (disposed) return;
    lab.classList.add("show-state");
    render();
    status.textContent = "Đã đọc cờ hiện tại; chưa chốt dữ liệu.";
  }

  function onGrid() {
    if (!canTakeCommand()) return;
    minutes.step = minutes.step === "5" ? "10" : "5";
    render();
    status.textContent = "Đã đổi lưới; value đang có không được tự sửa.";
  }

  function onAccept() {
    if (!canTakeCommand()) return;
    lab.classList.add("show-state");
    render();
    if (!form.reportValidity()) {
      status.textContent = "Chưa chốt: hãy sửa control được trình duyệt báo.";
      return;
    }
    const data = readSnapshot();
    const problem = modelProblem(data);
    if (problem) {
      status.textContent = "Chưa chốt: " + problem;
      return;
    }
    acceptedCount += 1;
    accepted.textContent = JSON.stringify({ acceptedCount, plan: data }, null, 2);
    status.textContent = "Đã chốt snapshot cục bộ số " + acceptedCount +
      "; không có dữ liệu được gửi đi.";
  }

  function preventSubmission(event) {
    event.preventDefault();
    if (!disposed)
      status.textContent = "Phòng thử không gửi form. Dùng nút Chốt cục bộ.";
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    composing.clear();
    for (const remove of removers.splice(0)) remove();
    fieldset.disabled = true;
    disposeButton.disabled = true;
    status.textContent = "Đã gỡ mười listener; giữ nội dung tĩnh và snapshot.";
  }

  listen(form, "input", onEdit);
  listen(form, "change", onEdit);
  listen(form, "compositionstart", onCompositionStart);
  listen(form, "compositionend", onCompositionEnd);
  listen(form, "submit", preventSubmission);
  listen(inspect, "click", onInspect);
  listen(fill, "click", fillValid);
  listen(grid, "click", onGrid);
  listen(accept, "click", onAccept);
  listen(disposeButton, "click", dispose);

  fillValid();
})();
</script>
</body>
</html>
```

### Hợp đồng đầu vào và đầu ra của case

Các số sau là dữ kiện của ví dụ, không phải số liệu hiệu năng. Mỗi hàng độc lập bắt đầu từ trang mới, trừ chuỗi chốt được nêu rõ.

| Đầu vào / lệnh | Đầu ra có thể kiểm chứng |
| --- | --- |
| Mở trang | Bản nháp là AB123, Học DOM, ghi chú rỗng, 20 phút, phần ôn 1, solo, đã đánh dấu; vùng snapshot vẫn “Chưa có.” |
| Chốt lần đầu ngay từ mẫu | acceptedCount bằng 1; plan giữ đúng bảy dữ kiện cùng minuteStep là chuỗi “5” |
| Sau lần chốt đầu, đổi phút thành 12 rồi chốt | Có stepMismatch; bản nháp vẫn 12, snapshot vẫn chứa 20 và acceptedCount vẫn 1 |
| Nạp lại mẫu, xóa phần ôn rồi chốt | Nếu các trường khác hợp lệ, snapshot mới có portion là null chứ không phải 0 hoặc chuỗi rỗng |
| Thay tiêu đề thành bốn dấu cách rồi chốt | Không công bố snapshot mới: quy tắc model từ chối tiêu đề không có nội dung |
| Chốt 20, đổi phút thành 25 rồi đổi step sang 10 | Cờ phản ánh lưới mới, value vẫn 25; snapshot đã chốt giữ 20 và minuteStep “5” |
| Gỡ hành vi sau một lần chốt | Các control của mẫu bị khóa; snapshot và nội dung tĩnh còn đọc được; không nhận lệnh mới |

**Biên từ chối không phá dữ liệu:** Sau một lần chốt hợp lệ, cả lỗi native lẫn lỗi model đều không ghi lại vùng accepted. Không dùng việc nạp mẫu hoặc render làm hành động xác nhận ngầm.

**Biên bộ gõ:** Khi composition đang được ghi nhận trên một text control của phòng thử, Nạp mẫu, Đổi bước và Chốt trả về mà không thay bản nháp hoặc snapshot. Nút Đọc cờ chỉ quan sát; kết thúc composition không tự chốt. Khi thử bằng bộ gõ thật, đánh giá giá trị cuối và khả năng tiếp tục sửa, không áp đặt số lượng hay thứ tự mọi event giống nhau giữa các môi trường.

### Vì sao có cả reportValidity và modelProblem?

Phòng thử không gán customError. Nó giữ nguyên lớp native để quan sát, rồi kiểm tra model theo hợp đồng cụ thể. Hai lớp không phải hai bộ luật đối nghịch:

- Native cung cấp phản hồi phù hợp với control và thuộc tính HTML.
- Model xác nhận chính những dữ kiện sẽ được nhận, kể cả quy tắc “không chỉ có dấu cách” và hình dạng số đã chọn.
- Snapshot chỉ được công bố sau khi cả đường tiếp nhận thành công. Một lần từ chối giữ nguyên snapshot trước đó.

`modelProblem` không phải thư viện validation tổng quát. Nó dùng lưới số nhỏ, biểu thức cố định và miền dữ liệu của bài. Khi thay cấu hình, cần đổi quy tắc tương ứng có chủ đích. Không đọc một chuỗi min bất kỳ rồi tự biến nó thành chính sách nghiệp vụ mà chưa xét ý nghĩa.

### Ba điểm thiết kế cần giữ khi chuyển mẫu

**Không viết ngược bản nháp trong input.** Render chỉ đọc value và dựng bảng bằng textContent. Nó không trim, đổi chữ hoa hoặc cắt chuỗi trong lúc người dùng đang soạn. Quy tắc không đạt được báo ở đường chốt.

**Lưu dữ liệu nguyên thủy ở đúng thời điểm.** Snapshot chứa chuỗi, số, Boolean và null, không giữ các control hoặc ValidityState làm lịch sử. Thay đổi DOM sau đó không làm snapshot tự biến đổi.

**Gỡ theo chủ sở hữu, không theo tên sự kiện toàn trang.** Registry chỉ giữ mười đăng ký của instance. Gỡ demo không tác động listener của ứng dụng khác. Trường disabled sau khi gỡ không còn là ứng viên validation, nhưng đó không phải kết quả “kế hoạch đã hợp lệ”; instance đã kết thúc nên không nhận thêm lệnh.

[MDN: reportValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reportValidity), [MDN: validity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/validity), [MDN: willValidate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/willValidate).

## 7. Ma trận tự thử: giữ riêng đầu vào, cờ và model

Mỗi hàng bắt đầu từ trang mới hoặc nút Nạp mẫu hợp lệ, với step phút 5. Không cộng dồn kết quả giữa các ca. Mẫu nạp bằng mã chỉ dùng để thiết lập dữ kiện hợp lệ; phép thử tooShort phải thực sự sửa bằng thao tác người dùng.

| Ca | Thao tác | Điều cần quan sát |
| --- | --- | --- |
| Ban đầu | Mở trang, bấm Đọc cờ | Không có cờ lỗi ở bảy control; chưa có snapshot |
| Thiếu mã | Xóa hết mã bài | valueMissing; Chốt không tăng số snapshot |
| Mã đúng độ dài, sai dạng | Gõ ab123 | patternMismatch; hướng dẫn vẫn nhìn thấy cạnh ô |
| Dư một ký tự mã | Gõ AB123X | patternMismatch dù có một đoạn AB123 đúng |
| Tiêu đề quá ngắn | Chọn hết tiêu đề rồi gõ DOM | tooShort sau chỉnh sửa người dùng; chưa chốt |
| Tiêu đề chỉ dấu cách | Nhập bốn dấu cách | Lớp native có thể đạt; model từ chối vì không có nội dung |
| Ghi chú tùy chọn | Để ghi chú rỗng | Không tooShort chỉ vì minlength=8 |
| Ghi chú ngắn | Gõ “Ôn DOM” | Sáu đơn vị UTF-16, chưa đủ 8 sau chỉnh sửa |
| Dư maxlength | Thử gõ/dán chuỗi dài vào tiêu đề | Đọc lại value thực tế; môi trường có thể giới hạn đầu vào |
| Dưới cận | Nhập 5 phút | rangeUnderflow; có thể có cờ khác tùy giá trị |
| Trong khoảng, sai lưới | Nhập 12 phút | stepMismatch, không cần rangeUnderflow/Overflow |
| Đúng cận trên | Nhập 50 phút | Đạt min/max/step=5 |
| Đổi lưới | Nhập 25 phút, đổi step sang 10 | Value vẫn 25; stepMismatch, snapshot cũ không đổi |
| Số tùy chọn | Xóa phần ôn tập | Model nhận null, không tự đổi thành 0 |
| Lệch nửa bước | Nhập phần ôn 0.75 | stepMismatch trong miền 0.5..2.5 |
| Chưa chọn | Chọn option Chưa chọn | valueMissing của select |
| Chưa xác nhận | Bỏ checkbox | valueMissing của checkbox |
| Gỡ demo | Bấm Gỡ rồi thử control | Không nhận lệnh; snapshot và chữ vẫn đọc được |

Đừng đồng nhất một cờ với “lỗi duy nhất”. Một giá trị có thể đồng thời sai miền và sai bước. Bảng cờ giữ đủ tên lỗi thay vì dùng chuỗi if/else để giấu các cờ còn lại.

Các phép nhập số không hợp lệ có thể cho UI khác nhau giữa trình duyệt và phương thức nhập. Quan sát badInput, value và valueAsNumber trong đúng môi trường cần hỗ trợ; không buộc mọi trình duyệt phải hiện cùng chuỗi trung gian.

### Một ca có hai lần chốt

1. Với mẫu hợp lệ, bấm Chốt: acceptedCount thành 1.
2. Đổi phút thành 12 rồi bấm Chốt: snapshot vẫn là lần 1.
3. Đổi phút thành 30, giữ các control khác hợp lệ rồi bấm Chốt: acceptedCount thành 2.
4. Sửa tiêu đề nhưng chưa chốt: snapshot lần 2 giữ nguyên.

Đầu ra này chứng minh đường **công bố model** tách khỏi đường **chỉnh sửa control**. Nó không chứng minh dữ liệu đã đến máy chủ, bởi ví dụ không có máy chủ.

## 8. Ranh giới cần giữ khi đưa vào ứng dụng

### Control tham gia validation khác với mọi phần tử nhìn thấy

`willValidate` cho biết control có là ứng viên kiểm tra của nền tảng ở thời điểm hiện tại. Control bị disabled, kiểu không phù hợp hoặc một số trạng thái khác không được diễn dịch như control text/number đang sửa bình thường. Không dùng màu xanh hoặc một cờ valid riêng lẻ làm bằng chứng rằng tất cả trường bắt buộc nghiệp vụ đều đã được đọc.

Ứng dụng có bước ẩn/hiện cần xác định trường nào thuộc bước hiện tại, trường nào có dữ kiện được giữ, và khi nào được nhận model. “Không tham gia ở bước này” không tự tương đương “không cần trường đó ở mọi bước”.

### Không dựng cùng một luật ở nhiều chỗ mà không có chủ sở hữu

Nếu thiết kế đổi miền phút từ 10..50 sang 15..60, cần xét cả nhãn, HTML, model, ca thử và phía nhận. Chỉ đổi max rồi để thông báo cũ là một lỗi hợp đồng, không phải lỗi của trình duyệt.

Với những trường hợp chia lưới cố định, tài liệu yêu cầu nên liệt kê một vài giá trị biên và giá trị nằm trong khoảng nhưng lệch bước. Nó giúp phát hiện sớm việc hai nhóm đang hiểu “bội số của 5” và “cách mốc 12 mỗi 5 đơn vị” như cùng một quy tắc.

### Trợ năng không đến từ màu viền

Nói rõ bắt buộc/tùy chọn, định dạng, đơn vị và giới hạn trước khi nhập. Label phải gắn đúng control. Thông báo nên cho biết sửa ở đâu và sửa theo quy tắc nào; không xóa nội dung để ép nhập lại. Đừng cho một vùng live đọc lại cả bảng mỗi lần gõ.

Phòng thử chỉ dùng status để thông báo lệnh, bảng để tra cứu và phản hồi native khi chốt. Một sản phẩm thật cần kiểm tra với trình đọc màn hình, bàn phím, mức phóng to và ngôn ngữ của môi trường triển khai; sự có mặt của role=status không tự chứng minh trải nghiệm đã đạt yêu cầu.

Nguồn hướng dẫn: [WAI: Validating Input](https://www.w3.org/WAI/tutorials/forms/validation/).

### Phía nhận vẫn chịu trách nhiệm với dữ liệu nhận được

HTML validation là phản hồi ở phía giao diện. Hệ thống có dịch vụ cần kiểm tra schema, độ dài, miền và quyền nghiệp vụ tại dịch vụ, thống nhất cách xử lý Unicode và số. Không lưu dữ liệu nhạy cảm trong nhật ký chỉ để chẩn đoán một lỗi pattern.

Bài không hướng dẫn tạo yêu cầu ngoài quy trình hay thay đổi ràng buộc để tiếp nhận dữ liệu sai. Mục tiêu là có các lớp bảo vệ và thông báo cùng nói một hợp đồng.

## Lỗi thường gặp và cách sửa

Trước tiên xác định lớp bị sai: khai báo HTML, cách đọc value, quy tắc model hay thời điểm công bố. Mỗi hàng dưới có một thao tác đối chiếu cụ thể, không dùng một mẹo chung cho mọi control.

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Mã đủ năm ký tự vẫn không đạt; chỉ kiểm tra có đoạn AB123 | Độ dài không bảo đảm hai chữ hoa rồi ba chữ số; pattern xét toàn bộ value | Giữ pattern đơn giản của bài, ghi hướng dẫn cạnh ô; thử riêng AB123, ab123 và AB123X |
| Đặt maxlength cho number rồi mong chặn số lớn | Giới hạn độ dài text không mô tả miền đại lượng của number | Dùng min/max/step cho phút; giữ text và pattern cho mã có số 0 đầu |
| Ghi chú tùy chọn rỗng bị ứng dụng chặn | Ghép minlength với “phải có” khiến model khác hợp đồng HTML | Chấp nhận chuỗi rỗng trước; chỉ kiểm tra 8..60 khi note không rỗng |
| Số trong khoảng vẫn bị từ chối | Bỏ qua mốc step hoặc tính lưới từ 0 cho mọi trường | Viết điều kiện miền và điều kiện bước riêng; với min=12, step=5, đối chiếu 12 và 17 thay vì chỉ thử 15 |
| Đếm số “chữ” nhìn thấy rồi cho rằng maxlength sai | UTF-16 khác code point hoặc cụm ký tự; dấu kết hợp có thể đổi độ dài | Ghi đúng đơn vị trong nhãn/bộ đếm; dùng value.length cho hợp đồng này, không tự cắt hay chuẩn hóa trong input |
| Đổi step rồi tự làm tròn value hoặc mong trình duyệt sửa hộ | Trộn validation với chính sách sửa bản nháp; người học mất quyền chọn số mới | Chỉ đổi cấu hình rồi render cờ như onGrid; giữ value và snapshot cũ, để người dùng sửa trước lần chốt tiếp |
| Nạp bằng mã rồi chỉ nhìn tooShort để quyết định nhận model | Cờ độ dài native có điều kiện chỉnh sửa người dùng; phép gán không phải phép thử nhập thật | Kiểm tra model ở đường chốt như ví dụ; dùng thao tác nhập thật khi kiểm thử UI, không diễn giải mock như bằng chứng native |
| Tiếp tục gõ làm “lịch sử đã nhận” đổi theo | Lưu control hoặc object trạng thái sống thay vì bản dữ liệu của lượt nhận | Chụp chuỗi, số, Boolean/null bằng readSnapshot rồi hiển thị snapshot; sửa 20 thành 12 phải giữ bản đã nhận 20 |
| Gỡ view rồi lệnh cũ vẫn được xử lý, hoặc coi disabled là dữ liệu hợp lệ | Chưa thu hồi đúng callback/target; nhầm kết thúc instance với hoàn tất validation | Gọi dispose của chính instance, gỡ đủ mười đăng ký và chặn lệnh; giữ kết quả đã chốt, không phát thêm “đã hợp lệ” |

ReportValidity hỗ trợ phản hồi của nền tảng, không tự kiểm tra các quy tắc riêng như tiêu đề không toàn dấu cách. Dùng nhãn, hướng dẫn và trạng thái bằng văn bản cùng với native feedback; không chữa mọi hàng bằng đổi màu viền.

## Bài thực hành

Làm từng bài từ dữ kiện mới. Viết dự đoán trước khi chạy và ghi rõ kết quả nào đến từ phép tính của bạn, kết quả nào đã được trình duyệt thật xác nhận.

### Bài 1. Miền và lưới không phải một điều kiện

Một trường number có min=12, max=32, step=5. Xét các giá trị 12, 15, 17, 30, 32. Không có giá trị rỗng.

Yêu cầu: liệt kê số đạt cả miền lẫn lưới, rồi phân loại vì sao các số còn lại không đạt. Đầu ra cần giải thích mốc bước, không chỉ ghi true/false.

### Bài 2. Hai chuỗi nhìn gần giống nhau

Một tiêu đề giới hạn 4..12 đơn vị UTF-16 và không được toàn khoảng trắng. Dùng ba dữ kiện độc lập: “DOM”, bốn dấu cách và “Học DOM”.

Yêu cầu: dự đoán lớp native sau khi **người dùng nhập**, rồi dự đoán kết quả model của mẫu. Giải thích vì sao không nên thay mọi trường hợp bằng một regex “tên người” hay tự xóa khoảng trắng trong input.

### Bài 3. Thiết kế mã có số 0 ở đầu

Mã nhóm giả gồm đúng bốn chữ số, ví dụ 0017. Đây là định danh, không phải đại lượng tính toán.

Yêu cầu: đề xuất type, required và pattern đơn giản. Nêu ba ca thử, gồm đúng dữ liệu, thiếu dữ liệu và có ký tự ngoài hợp đồng. Không chuyển định danh thành number để lưu.

### Bài 4. Thay lưới nhưng không làm mất bản nháp

Dùng bản mới của phòng thử. Chốt mẫu 20 phút trước, rồi nhập 25 và đổi bước sang 10.

Yêu cầu: giữ nguyên 25 để người dùng tự quyết định, không chốt mới. Viết đầu ra mong đợi của bảng cờ và snapshot. Sau đó chọn một giá trị hợp lệ để chốt lần tiếp theo. Không sửa code để tự làm tròn.

### Bài 5. Một quy tắc thống nhất qua ba lớp

Thiết kế trường số “số thẻ ôn” cho dữ kiện giả: bắt buộc, 3..15, bước 3 tính từ 3.

Yêu cầu: viết HTML và một hàm kiểm tra model thuần nhận một giá trị number. Kiểm tra 3, 6, 4, 15, 18 và NaN. Ghi rõ hàm thuần không chứng minh UI native hoạt động; hai lớp cần hai loại phép thử.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1. Miền và lưới

Tập đạt là **12, 17, 32**. Từ mốc 12, các giá trị được phép trong miền là 12, 17, 22, 27 và 32. Hai giá trị 15 và 30 đều nằm trong cận nhưng không có hiệu với 12 chia hết cho 5, nên lệch bước. Không trường hợp nào trong năm dữ kiện bị thiếu hoặc ở ngoài miền; vì vậy không cần gán sai mọi trường hợp cho min/max.

### Bài 2. Chuỗi và ý nghĩa

| Dữ kiện độc lập | Độ dài UTF-16 của dữ kiện nêu trong đề | Lớp native sau người dùng nhập | Model của bài |
| --- | --- | --- | --- |
| DOM | 3 | Quá ngắn so với minlength=4 | Từ chối do độ dài |
| Bốn dấu cách | 4 | Required và độ dài có thể đạt | Từ chối do trim cho chuỗi rỗng |
| Học DOM | 7 với chuỗi dựng sẵn trong đề | Đạt điều kiện độ dài và required | Đạt nếu các trường khác giữ mẫu hợp lệ |

Model không cần sửa lại value để biết nó không đạt. Giữ bản nháp cho người dùng tự sửa tránh nhảy vị trí nhập và đứt phiên bộ gõ. Đây là tiêu đề giả có quy tắc đã công bố, không phải căn cứ áp đặt một mẫu “tên người” cho mọi ngôn ngữ.

### Bài 3. Định danh giữ số 0 đầu

Một khai báo phù hợp cho control riêng của bài:

```html
<label for="group-code">Mã nhóm giả, bốn chữ số, bắt buộc</label>
<p id="group-code-help">Nhập đúng bốn chữ số 0–9, ví dụ 0017.</p>
<input id="group-code" name="groupCode" type="text" required
  pattern="[0-9]{4}" inputmode="numeric" aria-describedby="group-code-help">
```

Đọc value như chuỗi. 0017 đạt; rỗng là thiếu giá trị; 01A7 sai định dạng. Inputmode gợi ý bàn phím, không thay pattern hoặc required. Chuyển mã thành số sẽ làm mất thông tin về số 0 đầu và không còn giữ hợp đồng định danh.

### Bài 4. Đổi lưới

Sau lần chốt đầu, acceptedCount bằng 1 và plan.minutes bằng 20, minuteStep là “5”. Đổi bản nháp thành 25 rồi bấm đổi bước: bảng Phút báo stepMismatch cho step hiện tại “10”; bản nháp không tự đổi và snapshot lần 1 cũng không đổi.

Bấm Chốt ở trạng thái ấy không tạo lần 2. Sau khi tự chọn 30 với các trường còn lại hợp lệ, Chốt tạo acceptedCount bằng 2, plan.minutes bằng 30 và minuteStep bằng “10”. Hai mốc “cấu hình hiện tại” và “cấu hình trong snapshot” khác nhau có chủ đích.

### Bài 5. Một hợp đồng qua HTML, model và ca thử

```html
<label for="review-count">Số thẻ ôn giả, bắt buộc</label>
<p id="review-count-help">Từ 3 đến 15 thẻ, bước 3 tính từ 3.</p>
<input id="review-count" type="number" required min="3" max="15" step="3"
  aria-describedby="review-count-help">
```

Hàm sau chỉ nhận giá trị number theo đề, không tự chuyển chuỗi hay sửa dữ liệu:

```js
function acceptsReviewCount(value) {
  return Number.isInteger(value) &&
    value >= 3 && value <= 15 &&
    (value - 3) % 3 === 0;
}

const values = [3, 6, 4, 15, 18, NaN];
const result = values.map(value => acceptsReviewCount(value));
// result: [true, true, false, true, false, false]
```

4 sai lưới, 18 vượt max và NaN không phải số nguyên hợp lệ. Number.isInteger cũng từ chối Infinity và giá trị không phải number. Hàm thuần kiểm tra model; nhập, thông báo validation và khả năng thao tác control phải được thử riêng trong trình duyệt thực cần hỗ trợ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đặt maxlength trên number không thay được max, còn mã 0017 nên giữ dưới dạng text?
2. Pattern của mã không rỗng và required phân chia trách nhiệm thế nào? Tại sao hướng dẫn không nên chỉ nằm trong title?
3. Một ghi chú không required nhưng có minlength=8 có được rỗng không? Đơn vị nào dùng để đếm khi có nội dung?
4. Step lấy mốc ở đâu? Value người dùng vừa sửa có tự trở thành mốc mới không?
5. Đọc validity, gọi reportValidity và công bố model khác nhau thế nào? Vì sao một màu viền không chứng minh dữ liệu đã được nhận?
6. Vì sao snapshot phải giữ dữ liệu nguyên thủy, và gỡ demo không được hiểu là vừa chốt một bản hợp lệ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Number biểu diễn đại lượng nên max giới hạn giá trị; maxlength phục vụ độ dài ở các control text thích hợp. 0017 là định danh, cần giữ đủ bốn chữ số chứ không tính như số 17.
2. Required xử lý thiếu giá trị, pattern xử lý hình dạng khi có chuỗi. Dùng mô tả nhìn thấy cạnh ô vì title không phải lúc nào cũng được phơi bày thuận tiện cho bàn phím/cảm ứng và không nên là hướng dẫn duy nhất.
3. Có thể rỗng; minlength không tự làm trường bắt buộc. Khi có nội dung, hợp đồng của bài dùng đơn vị mã UTF-16, không phải byte hay số cụm chữ nhìn thấy.
4. Với control áp dụng step, ưu tiên min hợp lệ, rồi value trong thuộc tính HTML, sau đó mốc theo type hoặc 0. Property value đang sửa không tự thay cấu hình mốc đó.
5. Validity là quan sát cờ; reportValidity kiểm tra và yêu cầu nền tảng báo vấn đề; ứng dụng còn phải quyết định có nhận model của lượt này không. Màu viền không phản ánh nơi nhận, quy tắc riêng hoặc kết quả lưu.
6. Chuỗi/số/Boolean/null giữ dữ kiện của đúng lần chốt; node và đối tượng sống có thể phản ánh trạng thái mới. Dispose kết thúc quyền xử lý và gỡ đăng ký; không chạy đường chốt hoặc tăng acceptedCount.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi yêu cầu được ánh xạ sang đúng loại control và thuộc tính thực sự áp dụng.
- [ ] Control bắt buộc có required và nhãn rõ; control tùy chọn rỗng không bị ép thành giá trị khác.
- [ ] Mã AB123 được nhận; ab123 và AB123X bị từ chối theo toàn bộ định dạng.
- [ ] Ghi rõ UTF-16 trong giới hạn/bộ đếm và có phép nhập thật để kiểm tra quá ngắn.
- [ ] Gõ hoặc dán vượt maxlength được đánh giá từ value thực tế, không từ chuỗi định đưa vào.
- [ ] Miền và lưới có ca biên riêng; min=12, step=5 nhận đúng 12 và 17, không nhận 15.
- [ ] Đổi bước phút giữ nguyên bản nháp và snapshot đã chốt cho tới lần nhận mới hợp lệ.
- [ ] Số tùy chọn rỗng thành null, không vô tình thành 0; NaN không được công bố là số hợp lệ.
- [ ] Render không ghi ngược value hoặc cắt văn bản; lệnh thay/chốt được chặn trong phiên composition đã ghi nhận.
- [ ] Từ chối native hoặc model không tăng acceptedCount và không ghi đè snapshot thành công trước đó.
- [ ] Label, hướng dẫn, phản hồi bằng chữ và đường bàn phím được kiểm tra thực tế; không chỉ dựa màu hoặc role=status.
- [ ] Dispose gỡ đúng mười đăng ký của instance; không có lưu trữ, dữ liệu nhạy cảm hoặc yêu cầu mạng trong demo.

## Kết luận

Bảy thuộc tính không phải bảy lệnh sửa dữ liệu. Chúng mô tả khi nào một control phù hợp hợp đồng của nền tảng. Cần chọn đúng type, nói rõ đơn vị, tính lưới từ đúng mốc và tách trạng thái của bản nháp khỏi snapshot đã được nhận. Phản hồi sớm giúp người học sửa đúng, còn kiểm tra model và nơi nhận giữ cho toàn bộ đường dữ liệu cùng tuân thủ một quy tắc.

## Tài liệu tham khảo

- [WHATWG HTML: input và bảng thuộc tính theo type](https://html.spec.whatwg.org/multipage/input.html#the-input-element): đối chiếu nơi pattern, độ dài và miền số thực sự áp dụng.
- [WHATWG HTML: pattern](https://html.spec.whatwg.org/multipage/input.html#the-pattern-attribute): thuật toán biểu thức toàn phần và chế độ Unicode.
- [WHATWG HTML: step](https://html.spec.whatwg.org/multipage/input.html#the-step-attribute): mốc bước, bước mặc định và điều kiện lệch lưới.
- [WHATWG HTML: giới hạn độ dài control](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#attr-fe-maxlength): điều kiện chỉnh sửa người dùng và API value của textarea.
- [MDN: required](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/required): thuộc tính Boolean và ngữ nghĩa thiếu theo loại control.
- [MDN: pattern](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/pattern): cú pháp và hướng dẫn mô tả định dạng cho người nhập.
- [MDN: minlength](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/minlength), [maxlength](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/maxlength): đơn vị đo và quan hệ giữa giới hạn dưới/trên.
- [MDN: min](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/min), [max](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/max), [step](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/step): cú pháp theo type và ràng buộc miền/lưới.
- [MDN: Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation): bối cảnh phản hồi native và giới hạn phía giao diện.
- [MDN: validity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/validity), [willValidate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/willValidate): phân biệt cờ trạng thái với việc tham gia kiểm tra.
- [MDN: reportValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reportValidity): phản hồi kiểm tra của form, không phải thao tác gửi.
- [WAI: Validating Input](https://www.w3.org/WAI/tutorials/forms/validation/): hướng dẫn ràng buộc, phản hồi và khả năng tiếp cận.
